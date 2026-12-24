"""La actualización de la propia app, contra un GitHub de mentira: no usa internet ni instala nada.

    .venv\\Scripts\\python.exe -m unittest tests.test_actualizador_app

Las pruebas de la firma crean un certificado de usar y tirar (no se guarda en Windows) y firman con él
una copia de un .exe de engines\\java, para comprobar lo que pasa con otro firmante o con un archivo alterado.
"""
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from corrector import APP_CERTIFICADOS, APP_EXE, APP_REPO, APP_VERSION, rutas  # noqa: E402
from corrector import actualizador_app as m  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
CONTENIDO = os.urandom(700_000)


def publicacion(etiqueta, **cambios):
    version = etiqueta.lstrip("vV")
    nombre = f"{APP_EXE}_Setup_v{version}.exe"
    return {"tag_name": etiqueta, "draft": False, "prerelease": False, "published_at": "2027-01-05T10:00:00Z",
            "assets": [{"name": nombre, "size": len(CONTENIDO),
                        "digest": "sha256:" + hashlib.sha256(CONTENIDO).hexdigest(),
                        "browser_download_url": f"{APP_REPO}/releases/download/{etiqueta}/{nombre}"}]} | cambios


class PruebasVersiones(unittest.TestCase):
    def test_etiquetas(self):
        for etiqueta, version in (("v1.0.1", "1.0.1"), ("v3.0", "3.0"), ("V2", "2"), ("1.4.0", "1.4.0"),
                                  ("v2.0-beta", ""), ("pruebas", ""), ("v1.2.3.4.5", ""), ("", "")):
            self.assertEqual(m.version_de_etiqueta(etiqueta), version, etiqueta)

    def test_comparar(self):
        self.assertEqual(m.comparar("1.10.0", "1.9.9"), 1)
        self.assertEqual(m.comparar("3.0", "3.0.0"), 0)
        self.assertEqual(m.comparar("1.4.0", "1.4.0.0"), 0)
        self.assertEqual(m.comparar("1.0.1", "1.1"), -1)

    def test_elige_la_mas_alta(self):
        """No la última que se publicó: un arreglo de la 1.x puede salir después de la 3.0."""
        lista = [publicacion("v1.4.1"), publicacion("v4.0", prerelease=True), publicacion("v5.0", draft=True),
                 publicacion("v3.0"), publicacion("v6.0-beta"), publicacion("v2.9.9")]
        p = m.mas_reciente(lista)
        self.assertEqual((p.version, p.fecha, p.pagina), ("3.0", "2027-01-05", f"{APP_REPO}/releases/tag/v3.0"))
        self.assertEqual(p.instalador.nombre, f"{APP_EXE}_Setup_v3.0.exe")
        self.assertRegex(p.instalador.sha256, r"^[0-9a-f]{64}$")
        self.assertIsNone(m.mas_reciente([]))
        self.assertIsNone(m.mas_reciente({"message": "Not Found"}))

    def test_instalador_ausente_o_de_otra_version(self):
        self.assertIsNone(m.mas_reciente([publicacion("v2.0", assets=[])]).instalador)
        otro = publicacion("v1.9")["assets"]
        self.assertIsNone(m.mas_reciente([publicacion("v2.0", assets=otro)]).instalador)
        sin_sha = publicacion("v2.0")
        sin_sha["assets"][0]["digest"] = None
        p = m.mas_reciente([sin_sha])
        self.assertEqual(p.instalador.sha256, "")
        with mock.patch.object(m, "instalada", return_value=True):
            self.assertIn("SHA-256", m.impedimento(p))
        self.assertIn("instalador", m.impedimento(p))            # desde el código fuente no se instala sola

    def test_solo_desde_github(self):
        bueno = publicacion("v2.0")["assets"][0]["browser_download_url"]
        self.assertTrue(m.enlace_propio(bueno))
        for malo in (bueno.replace("https:", "http:"), bueno.replace("github.com", "github.com.ejemplo.mx"),
                     bueno.replace("github.com", "github.com@ejemplo.mx"),
                     bueno.replace(m.REPO, "otro/repositorio"), "file:///C:/Windows/explorer.exe"):
            self.assertFalse(m.enlace_propio(malo), malo)
        self.assertTrue(m.servidor_de_github("https://release-assets.githubusercontent.com/x"))
        self.assertFalse(m.servidor_de_github("https://malgithubusercontent.com/x"))
        self.assertFalse(m.servidor_de_github("http://github.com/x"))

    @unittest.skipUnless((RAIZ / "Instalador" / "innoF.iss").is_file(), "sin la carpeta Instalador")
    def test_instalador_de_inno(self):
        """El nombre, la versión y las opciones de innoF.iss son los que espera el actualizador."""
        iss = (RAIZ / "Instalador" / "innoF.iss").read_text(encoding="utf-8-sig")
        self.assertIn(f'#define MyAppVersion "{APP_VERSION}"', iss)
        nombre = re.search(r"(?m)^OutputBaseFilename=(.+)$", iss)[1].strip().replace("{#MyAppVersion}", APP_VERSION)
        self.assertEqual(m.RE_INSTALADOR.fullmatch(nombre + ".exe")[1], APP_VERSION)
        self.assertRegex(iss, r"(?m)^VersionInfoProductVersion=\{#MyAppVersion\}")
        for entrada in re.findall(r"(?ms)^Filename:.*?Flags:([^\n]*)", iss.split("[Run]", 1)[1]):
            self.assertIn("skipifsilent", entrada)               # en silencio la vuelve a abrir el ayudante


    @unittest.skipUnless((RAIZ / "Instalador" / "EULA.txt").is_file(), "sin la carpeta Instalador")
    def test_eula_igual_en_los_dos_sitios(self):
        self.assertEqual((RAIZ / "EULA.txt").read_bytes(), (RAIZ / "Instalador" / "EULA.txt").read_bytes())


class _GitHub(BaseHTTPRequestHandler):
    def do_GET(self):
        estado, cuerpo, largo = self.server.respuesta
        self.send_response(estado)
        self.send_header("Content-Length", str(largo if largo is not None else len(cuerpo)))
        self.end_headers()
        self.server.pedidos.append((self.path, dict(self.headers)))
        try:
            self.wfile.write(cuerpo)
            # Cerrar nada más contestar hace que Windows (o el antivirus) pierda el final: cierra antes el cliente
            self.connection.settimeout(3)
            while self.connection.recv(4096):
                pass
        except OSError:
            pass

    def log_message(self, *_):
        pass


class PruebasDescarga(unittest.TestCase):
    def setUp(self):
        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), _GitHub)
        self.servidor.pedidos, self.servidor.respuesta = [], (200, CONTENIDO, None)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.addCleanup(self.servidor.server_close)
        self.addCleanup(self.servidor.shutdown)
        self.base = f"http://127.0.0.1:{self.servidor.server_port}"
        self.carpeta = Path(tempfile.mkdtemp(prefix="prueba_app_")) / "actualizacion"
        self.addCleanup(shutil.rmtree, self.carpeta.parent, True)
        self.publicada = m.mas_reciente([publicacion("v9.0")])
        self.publicada.instalador.url = f"{self.base}/v9.0.exe"
        for nombre, valor in (("API", self.base), ("enlace_propio", lambda u: True),
                              ("servidor_de_github", lambda u: True), ("comprobar_instalador", mock.Mock())):
            parche = mock.patch.object(m, nombre, valor)
            parche.start()
            self.addCleanup(parche.stop)

    def test_buscar(self):
        self.servidor.respuesta = (200, json.dumps([publicacion("v9.0"), publicacion("v8.0")]).encode(), None)
        self.assertEqual(m.buscar().version, "9.0")
        cabeceras = self.servidor.pedidos[0][1]
        self.assertEqual(cabeceras["User-Agent"], f"{APP_EXE}/{APP_VERSION}")     # nada del usuario ni de la PC
        self.assertLessEqual(set(cabeceras), {"User-Agent", "Accept", "Accept-Encoding", "Host", "Connection"})

    def test_buscar_falla(self):
        self.servidor.respuesta = (404, b"{}", None)
        self.assertIsNone(m.buscar())
        for estado, cuerpo, texto in ((403, b"{}", "limit"), (500, b"", "500"), (200, b"<html>", "no se entiende")):
            self.servidor.respuesta = (estado, cuerpo, None)
            with self.assertRaisesRegex(m.ErrorActualizacion, texto):
                m.buscar()
        with mock.patch.object(m, "API", "http://127.0.0.1:9/"), self.assertRaisesRegex(m.ErrorActualizacion, "conexión"):
            m.buscar()

    def test_descarga_buena_y_no_la_repite(self):
        avances = []
        ruta = m.descargar(self.publicada, self.carpeta, lambda h, t: avances.append((h, t)))
        self.assertEqual(ruta.read_bytes(), CONTENIDO)
        self.assertEqual(avances[-1], (len(CONTENIDO), len(CONTENIDO)))
        self.assertEqual([f.name for f in self.carpeta.iterdir()], [ruta.name])
        m.descargar(self.publicada, self.carpeta)
        self.assertEqual(len(self.servidor.pedidos), 1)
        self.assertEqual(m.comprobar_instalador.call_count, 2)       # la firma sí se vuelve a comprobar

    def no_se_descarga(self, texto):
        with self.assertRaisesRegex(m.ErrorActualizacion, texto):
            m.descargar(self.publicada, self.carpeta)
        self.assertEqual(list(self.carpeta.iterdir()) if self.carpeta.is_dir() else [], [])

    def test_descargas_malas(self):
        self.servidor.respuesta = (200, CONTENIDO[:-1] + bytes([CONTENIDO[-1] ^ 1]), None)
        self.no_se_descarga("SHA-256")
        self.servidor.respuesta = (200, CONTENIDO[:-1], None)
        self.no_se_descarga("tamaño")
        self.servidor.respuesta = (200, CONTENIDO[:1000], len(CONTENIDO))
        with mock.patch.object(m.urllib.request, "urlopen", side_effect=lambda p, timeout, _u=m.urllib.request.urlopen:
                               _u(p, timeout=1)):
            self.no_se_descarga("tamaño|conexión")
        self.servidor.respuesta = (404, b"", None)
        self.no_se_descarga("404")
        self.servidor.respuesta = (200, CONTENIDO, None)
        with mock.patch.object(m, "servidor_de_github", lambda u: False):
            self.no_se_descarga("no es de GitHub")
        with mock.patch.object(m, "enlace_propio", lambda u: False):
            self.no_se_descarga("no es del repositorio")
        m.comprobar_instalador.side_effect = m.ErrorActualizacion("sin firmar")
        self.no_se_descarga("sin firmar")

    def test_cancelar(self):
        with self.assertRaises(m.Cancelada):
            m.descargar(self.publicada, self.carpeta, cancelada=lambda: True)
        self.assertEqual(list(self.carpeta.iterdir()), [])

    def test_limpiar(self):
        self.carpeta.mkdir()
        nombres = [f"{APP_EXE}_Setup_v{APP_VERSION}.exe", f"{APP_EXE}_Setup_v99.0.exe", f"{APP_EXE}_Setup_v99.0.exe.part"]
        for n in nombres:
            (self.carpeta / n).write_bytes(b"x")
        m.limpiar(self.carpeta)
        self.assertEqual([f.name for f in self.carpeta.iterdir()], [nombres[1]])
        (self.carpeta / nombres[1]).unlink()
        m.limpiar(self.carpeta)
        self.assertFalse(self.carpeta.exists())
        m.limpiar(self.carpeta)


FIRMAR = r"""
$ErrorActionPreference = 'Stop'
$rsa = [Security.Cryptography.RSA]::Create(2048)
$pedido = [Security.Cryptography.X509Certificates.CertificateRequest]::new('CN=Kevin González', $rsa,
    [Security.Cryptography.HashAlgorithmName]::SHA256, [Security.Cryptography.RSASignaturePadding]::Pkcs1)
$usos = [Security.Cryptography.OidCollection]::new(); [void]$usos.Add([Security.Cryptography.Oid]::new('1.3.6.1.5.5.7.3.3'))
$pedido.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509EnhancedKeyUsageExtension]::new($usos, $true))
$c = $pedido.CreateSelfSigned([DateTimeOffset]::Now.AddDays(-1), [DateTimeOffset]::Now.AddDays(2))
$c = [Security.Cryptography.X509Certificates.X509Certificate2]::new($c.Export('Pfx', 'prueba'), 'prueba', 'Exportable')
$r = Set-AuthenticodeSignature -LiteralPath $env:PRUEBA_ARCHIVO -Certificate $c -HashAlgorithm SHA256
if (-not $r.SignerCertificate) { throw $r.StatusMessage }
[BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($c.RawData)).Replace('-', '').ToLower()
"""


def _powershell(guion, **entorno):
    limpio = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"} | entorno
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", guion], capture_output=True,
                          text=True, timeout=90, env=limpio, creationflags=subprocess.CREATE_NO_WINDOW)


def _tabla_de_firma(datos: bytes) -> tuple[int, int]:
    """(posición, tamaño) de la firma dentro de un .exe de 64 bits."""
    pe = struct.unpack_from("<I", datos, 0x3C)[0]
    return struct.unpack_from("<II", datos, pe + 24 + 112 + 4 * 8)


@unittest.skipUnless(rutas.dir_motores() is not None, "faltan los motores de engines\\")
class PruebasFirma(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.carpeta = Path(tempfile.mkdtemp(prefix="prueba_firma_"))
        cls.addClassCleanup(shutil.rmtree, cls.carpeta, True)
        cls.original = min((rutas.dir_motores() / "java" / "bin").glob("*.exe"), key=lambda f: f.stat().st_size)
        cls.version = m.version_de_archivo(cls.original)
        cls.ajeno = cls.carpeta / "ajeno.exe"
        shutil.copy2(cls.original, cls.ajeno)
        r = _powershell(FIRMAR, PRUEBA_ARCHIVO=str(cls.ajeno))
        if r.returncode:
            raise unittest.SkipTest(f"no se pudo firmar el archivo de prueba: {r.stderr[-400:]}")
        cls.huella = r.stdout.strip()

    def rechaza(self, ruta, texto, version=None):
        with self.assertRaisesRegex(m.ErrorActualizacion, texto):
            m.comprobar_instalador(ruta, version or self.version)

    def test_certificado_propio_en_otra_pc(self):
        """Windows no conoce este certificado, igual que el del autor en la PC de cualquier otra persona."""
        self.assertEqual(m.firma(self.ajeno), ("valida", self.huella))
        with mock.patch.object(m, "APP_CERTIFICADOS", (self.huella,)):
            m.comprobar_instalador(self.ajeno, self.version)
            self.rechaza(self.ajeno, "dice ser la versión", "9.9.9")

    def test_otro_firmante_con_el_mismo_nombre(self):
        self.rechaza(self.ajeno, "por el autor")

    def test_firmado_por_microsoft(self):
        self.assertEqual(m.firma(self.original)[0], "valida")
        self.rechaza(self.original, "por el autor")

    def test_sin_firma(self):
        datos = bytearray(self.ajeno.read_bytes())
        donde, _ = _tabla_de_firma(datos)
        pe = struct.unpack_from("<I", datos, 0x3C)[0]
        struct.pack_into("<II", datos, pe + 24 + 112 + 4 * 8, 0, 0)
        ruta = self.carpeta / "sin_firma.exe"
        ruta.write_bytes(datos[:donde])
        self.rechaza(ruta, "no está firmado")

    def test_alterado(self):
        """Con el contenido o la propia firma cambiados no pasa, aunque el certificado sea el bueno."""
        original = self.ajeno.read_bytes()
        donde, tam = _tabla_de_firma(original)
        largo = struct.unpack_from("<I", original, donde)[0]
        with mock.patch.object(m, "APP_CERTIFICADOS", (self.huella,)):
            for nombre, posicion in (("contenido", donde // 2), ("firma", donde + largo - 40)):
                datos = bytearray(original)
                datos[posicion] ^= 0xFF
                ruta = self.carpeta / f"{nombre}.exe"
                ruta.write_bytes(datos)
                with self.subTest(alterado=nombre):
                    self.assertNotEqual(m.firma(ruta)[0], "valida")
                    self.rechaza(ruta, "modificó|no pudo comprobar|no está firmado")

    def test_instaladores_del_autor(self):
        hechos = sorted((RAIZ / "Instalador" / "Output").glob("*.exe"))
        if not hechos:
            self.skipTest("no hay instaladores compilados")
        ruta = hechos[-1]
        version = re.search(r"_v([\d.]+)\.exe$", ruta.name)[1]
        self.assertIn(m.firma(ruta)[1], APP_CERTIFICADOS)
        m.comprobar_instalador(ruta, version)


class PruebasAyudante(unittest.TestCase):
    """El PowerShell que instala con la app ya cerrada, con un «instalador» que solo termina con un código."""

    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="prueba d'ayudante "))        # con espacio y comilla
        self.addCleanup(shutil.rmtree, self.carpeta, True)
        self.instalador = self.carpeta / "instalador.exe"
        shutil.copy2(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe", self.instalador)
        self.abierta = self.carpeta / "abierta.txt"
        self.app = self.carpeta / "app.cmd"
        self.app.write_text('@echo %* > "%~dp0abierta.txt"\n', encoding="ascii")
        self.sha = hashlib.sha256(self.instalador.read_bytes()).hexdigest()

    def correr(self, codigo="0", silencioso=True, sha=None, pid=0):
        guion = m.guion_ayudante(self.instalador, sha or self.sha, f"/c exit {codigo}", pid, str(self.app), "9.0", silencioso)
        r = _powershell(guion)
        self.assertEqual(r.stderr.strip(), "")
        limite = time.time() + 5
        while (silencioso or codigo != "0") and not self.abierta.exists() and time.time() < limite:
            time.sleep(0.05)
        time.sleep(0.3)
        return m.resultado(self.abierta.read_text().split()) if self.abierta.exists() else None

    def test_silencioso(self):
        self.assertEqual(self.correr("0"), ("9.0", "0"))

    def test_silencioso_cancelado(self):
        self.assertEqual(self.correr("2"), ("9.0", "2"))
        self.assertIn("canceló", m.CODIGOS["2"])

    def test_asistente(self):
        self.assertIsNone(self.correr("0", silencioso=False))    # la abre el propio instalador, si lo eliges

    def test_asistente_cancelado(self):
        self.assertEqual(self.correr("5", silencioso=False), ("9.0", "5"))

    def test_cambiado_o_ausente(self):
        self.assertEqual(self.correr(sha="0" * 64), ("9.0", "hash"))
        self.abierta.unlink()
        self.instalador.unlink()
        self.assertEqual(self.correr(sha=self.sha), ("9.0", "falta"))

    def test_espera_a_que_se_cierre_la_app(self):
        app = subprocess.Popen(["ping", "-n", "4", "127.0.0.1"], stdout=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(self.correr("0", pid=app.pid), ("9.0", "0"))
        self.assertIsNotNone(app.poll())

    def test_argumentos(self):
        registro = Path(r"C:\Mis datos\logs\instalacion.log")
        silencioso, normal = m.argumentos_instalador(True, registro), m.argumentos_instalador(False, registro)
        for a in ("/SILENT", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS", "/NORESTARTAPPLICATIONS"):
            self.assertIn(a, silencioso.split())
            self.assertNotIn(a, normal)
        self.assertIn(f'/LOG="{registro}"', normal)


@unittest.skipUnless(rutas.dir_motores() is not None, "faltan los motores de engines\\")
class PruebasSeccion(unittest.TestCase):
    """La sección «Actualizaciones de la app» de Ajustes."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        from corrector.ui.ventana import VentanaPrincipal
        cls.datos = Path(tempfile.mkdtemp(prefix="prueba_seccion_"))
        cls.addClassCleanup(shutil.rmtree, cls.datos, True)
        (cls.datos / "config.json").write_text(json.dumps({"usar_languagetool": False}), encoding="utf-8")
        cls.ventana = VentanaPrincipal(cls.app, cls.datos)
        cls.ventana.show()
        cls.ventana._ir_a(2)
        cls.addClassCleanup(cls.ventana.close)

    def esperar(self, condicion, segundos=5):
        limite = time.time() + segundos
        while time.time() < limite and not condicion():
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(condicion())

    def test_buscar_descargar_e_instalar(self):
        pagina, control = self.ventana.p_ajustes, self.ventana.actualizacion
        nueva = m.mas_reciente([publicacion("v99.0")])
        archivo = self.datos / "instalador.exe"
        lanzado = []
        with mock.patch.object(m, "buscar", lambda: nueva), mock.patch.object(m, "instalada", lambda: True), \
                mock.patch.object(m, "descargar", lambda p, c, avance, cancelada: (avance(5, 10), avance(10, 10), archivo)[2]), \
                mock.patch.object(m, "instalar_al_cerrar", lambda *a: lanzado.append(a)), \
                mock.patch.object(self.ventana, "close", lambda: lanzado.append("cerrada")), \
                mock.patch.object(control, "_confirmar", side_effect=[False, True]) as confirmar:
            pagina.b_buscar_app.click()
            self.assertFalse(pagina.b_buscar_app.isEnabled())
            self.esperar(lambda: pagina.b_instalar_app.isVisible())
            self.assertIn("99.0", pagina.estado_app.text())
            pagina.b_instalar_app.click()
            self.assertTrue(pagina.b_cancelar_app.isVisible())
            self.esperar(lambda: control.instalador is not None)
            self.assertEqual(lanzado, [])                        # «Ahora no»: se queda lista para después
            self.assertEqual(pagina.b_instalar_app.text(), "Instalar")
            pagina.instalacion.setCurrentIndex(pagina.instalacion.findData("normal"))
            pagina.b_instalar_app.click()
            confirmar.assert_called_with(False)
            self.assertEqual(lanzado, [(archivo, nueva, False, self.datos), "cerrada"])
        control.instalador = None

    def test_sin_novedades_y_errores(self):
        pagina, control = self.ventana.p_ajustes, self.ventana.actualizacion
        for resultado, texto, boton in (
                (None, "Todavía no hay", pagina.b_buscar_app),
                (m.mas_reciente([publicacion("v" + APP_VERSION)]), "Es la más reciente", pagina.b_buscar_app),
                (m.mas_reciente([publicacion("v0.1")]), "más nueva que", pagina.b_buscar_app),
                (m.ErrorActualizacion("no hay conexión"), "no hay conexión", pagina.b_buscar_app),
                (m.mas_reciente([publicacion("v99.0")]), "descárgala", pagina.b_ver_version)):
            control._buscada(resultado, True)
            self.assertIn(texto, pagina.estado_app.text())
            self.assertTrue(boton.isVisible())
            self.assertFalse(pagina.b_instalar_app.isVisible())


if __name__ == "__main__":
    unittest.main()
