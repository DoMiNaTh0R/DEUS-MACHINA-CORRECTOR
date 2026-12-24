"""
Busca, descarga, comprueba e instala versiones nuevas de la propia app, publicadas en GitHub.

- Qué se busca: las versiones publicadas en APP_REPO (etiquetas «v1.0.1», «v3.0»…; no cuentan los
  borradores ni las versiones de prueba). Se ofrece la de número más alto, si supera a la instalada.
- Qué se descarga: su instalador, DeusMachinaCorrector_Setup_v<versión>.exe, y solo desde GitHub.
- Qué se comprueba antes de abrirlo:
    1. el tamaño y el SHA-256 que publica GitHub de ese archivo;
    2. que esté firmado con uno de los certificados del autor (APP_CERTIFICADOS) y no se haya alterado
       después de firmarlo;
    3. que por dentro sea de verdad la versión anunciada.
  Si algo falla, el archivo se borra y no se instala nada.
- Cómo se instala: en modo silencioso (sin preguntas) o normal (con el asistente). La app se cierra y un
  PowerShell sin ventana espera a que termine de cerrarse, vuelve a comprobar el SHA-256, abre el
  instalador y al acabar abre otra vez la app.

Solo se conecta a internet cuando se busca o se descarga una versión, y nunca envía texto.
"""
import ctypes
import hashlib
import json
import logging
import os
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from ctypes import wintypes
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlparse

from . import APP_CERTIFICADOS, APP_EXE, APP_REPO, APP_VERSION
from .rutas import dir_ejecutable

log = logging.getLogger(__name__)

REPO = APP_REPO.split("github.com/", 1)[-1].strip("/")            # «dueño/repositorio»
API = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
PAGINA = f"{APP_REPO}/releases"
_DESCARGAS = f"/{REPO}/releases/download/".lower()
_CABECERAS = {"User-Agent": f"{APP_EXE}/{APP_VERSION}", "Accept": "application/vnd.github+json"}
RE_ETIQUETA = re.compile(r"v?(\d+(?:\.\d+){0,3})", re.I)
RE_INSTALADOR = re.compile(rf"{re.escape(APP_EXE)}_Setup_v?(\d+(?:\.\d+){{0,3}})\.exe", re.I)
ARGUMENTO = "--actualizacion="          # «--actualizacion=1.4.0:0»: así se vuelve a abrir la app tras instalar

# Cómo terminó: códigos de salida de Inno Setup y los del ayudante («hash», «falta», «inicio»)
CODIGOS = {
    "1": "el instalador no pudo arrancar o no se dio el permiso de administrador",
    "2": "se canceló antes de instalar",
    "3": "el instalador falló al prepararse",
    "4": "el instalador falló a mitad de la instalación",
    "5": "se canceló a mitad de la instalación",
    "7": "algún programa tenía en uso los archivos de la app",
    "8": "Windows necesita reiniciarse antes de instalar",
    "hash": "el instalador cambió después de comprobarlo, así que no se abrió",
    "falta": "el instalador descargado ya no estaba (¿lo puso en cuarentena el antivirus?)",
    "inicio": "no se dio el permiso de administrador, o Windows o el antivirus no dejaron abrir el instalador",
}


class ErrorActualizacion(Exception):
    pass


class Cancelada(Exception):
    pass


@dataclass
class Instalador:
    nombre: str
    url: str
    tamano: int
    sha256: str                         # el que publica GitHub; «» si no lo da


@dataclass
class Publicada:
    version: str                        # sin la «v»: «1.4.0»
    pagina: str
    fecha: str = ""                     # «2026-12-24»
    instalador: Instalador | None = None


# ----------------------------------------------------------------------------
# Buscar
# ----------------------------------------------------------------------------
def version_de_etiqueta(etiqueta: str) -> str:
    """«v1.0.1» → «1.0.1»; «» si no es una versión estable («v2.0-beta», «pruebas»…)."""
    m = RE_ETIQUETA.fullmatch((etiqueta or "").strip())
    return m.group(1) if m else ""


def _numeros(version: str) -> tuple[int, ...]:
    partes = [int(x) for x in re.findall(r"\d+", version)][:4]
    return tuple(partes + [0] * (4 - len(partes)))


def comparar(a: str, b: str) -> int:
    """-1, 0 o 1 según «a» sea menor, igual o mayor que «b» (3.0 = 3.0.0)."""
    x, y = _numeros(a), _numeros(b)
    return (x > y) - (x < y)


def mas_reciente(publicaciones) -> Publicada | None:
    """La versión estable de número más alto de la lista que da GitHub."""
    mejor = None
    for p in publicaciones if isinstance(publicaciones, list) else []:
        if not isinstance(p, dict) or p.get("draft") or p.get("prerelease"):
            continue
        version = version_de_etiqueta(str(p.get("tag_name") or ""))
        if not version or (mejor and comparar(version, mejor.version) <= 0):
            continue
        instalador = None
        for a in p.get("assets") or []:
            m = RE_INSTALADOR.fullmatch(str(a.get("name") or ""))
            if m and comparar(m.group(1), version) == 0:
                sha = str(a.get("digest") or "").lower().removeprefix("sha256:")
                instalador = Instalador(a["name"], str(a.get("browser_download_url") or ""), int(a.get("size") or 0),
                                        sha if re.fullmatch(r"[0-9a-f]{64}", sha) else "")
        mejor = Publicada(version, f"{PAGINA}/tag/{p['tag_name']}", str(p.get("published_at") or "")[:10], instalador)
    return mejor


def _explicar(e: Exception) -> str:
    if isinstance(e, urllib.error.HTTPError):
        if e.code in (403, 429):
            return "GitHub limitó las consultas desde tu conexión; prueba dentro de una hora"
        return f"GitHub respondió con el error {e.code}"
    if isinstance(e, (urllib.error.URLError, OSError)):
        return "no hay conexión con GitHub (¿hay internet?)"
    return f"GitHub dio una respuesta que no se entiende ({type(e).__name__})"


def buscar(espera: float = 20) -> Publicada | None:
    """La versión más reciente publicada (sea o no más nueva que esta), o None si aún no hay ninguna."""
    try:
        with urllib.request.urlopen(urllib.request.Request(API, headers=_CABECERAS), timeout=espera) as r:
            return mas_reciente(json.loads(r.read().decode("utf-8")))
    except urllib.error.HTTPError as e:
        e.close()
        if e.code == 404:                               # el repositorio todavía no es público
            return None
        raise ErrorActualizacion(_explicar(e)) from e
    except Exception as e:
        raise ErrorActualizacion(_explicar(e)) from e


def instalada() -> bool:
    """La app corre desde donde la dejó su instalador (Inno Setup pone ahí unins000.exe)."""
    return bool(getattr(sys, "frozen", False)) and (dir_ejecutable() / "unins000.exe").is_file()


def impedimento(publicada: Publicada) -> str:
    """Por qué esta copia no puede instalar sola esa versión («» si puede)."""
    if not instalada():
        return "Esta copia no se instaló con el instalador"
    if publicada.instalador is None:
        return "Esa versión aún no trae su instalador"
    if not publicada.instalador.sha256:
        return "GitHub no publicó el SHA-256 de su instalador"
    return ""


# ----------------------------------------------------------------------------
# Descargar y comprobar
# ----------------------------------------------------------------------------
def enlace_propio(url: str) -> bool:
    """Un archivo publicado en el repositorio de la app."""
    p = urlparse(url)
    return p.scheme == "https" and p.netloc.lower() == "github.com" and p.path.lower().startswith(_DESCARGAS)


def servidor_de_github(url: str) -> bool:
    """A dónde puede llevar la descarga: GitHub guarda los archivos en *.githubusercontent.com."""
    p = urlparse(url)
    host = (p.hostname or "").lower()
    return p.scheme == "https" and (host == "github.com" or host.endswith(".githubusercontent.com"))


def _sha256(ruta: Path) -> str:
    with open(ruta, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _borrar(ruta: Path):
    try:
        ruta.unlink(missing_ok=True)
    except OSError:                                     # en uso: se quitará la próxima vez
        pass


def descargar(publicada: Publicada, carpeta: Path, avance=lambda hecho, total: None,
              cancelada=lambda: False) -> Path:
    """Descarga el instalador en «carpeta» y lo comprueba. Si algo no cuadra, lo borra y lanza ErrorActualizacion."""
    archivo = publicada.instalador
    if archivo is None or not archivo.sha256:
        raise ErrorActualizacion("GitHub no publicó el SHA-256 del instalador: sin él no se puede comprobar")
    if not enlace_propio(archivo.url):
        raise ErrorActualizacion("el enlace del instalador no es del repositorio de la app")
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / archivo.nombre
    for viejo in carpeta.iterdir():
        if viejo.is_file() and viejo != destino:
            _borrar(viejo)
    try:
        if not (destino.is_file() and _sha256(destino) == archivo.sha256):      # ya estaba, de un intento anterior
            _bajar(archivo, destino, avance, cancelada)
        comprobar_instalador(destino, publicada.version)
    except OSError as e:
        raise ErrorActualizacion(f"no se pudo guardar el instalador ({e.strerror or e})") from e
    except ErrorActualizacion:
        _borrar(destino)
        raise
    return destino


def _bajar(archivo: Instalador, destino: Path, avance, cancelada):
    parcial = destino.with_name(destino.name + ".part")
    resumen, hecho = hashlib.sha256(), 0
    try:
        pedido = urllib.request.Request(archivo.url, headers={"User-Agent": _CABECERAS["User-Agent"]})
        try:
            with urllib.request.urlopen(pedido, timeout=30) as r, open(parcial, "wb") as f:
                if not servidor_de_github(r.geturl()):
                    raise ErrorActualizacion("la descarga se desvió a un sitio que no es de GitHub")
                while hecho < archivo.tamano and (bloque := r.read(min(1 << 18, archivo.tamano - hecho))):
                    if cancelada():
                        raise Cancelada()
                    hecho += len(bloque)
                    f.write(bloque)
                    resumen.update(bloque)
                    avance(hecho, archivo.tamano)
        except urllib.error.URLError as e:
            if isinstance(e, urllib.error.HTTPError):
                e.close()
            raise ErrorActualizacion(_explicar(e)) from e
        except (TimeoutError, ConnectionError, ssl.SSLError, HTTPException) as e:
            raise ErrorActualizacion("se cortó la conexión con GitHub") from e
        if hecho != archivo.tamano:
            raise ErrorActualizacion("la descarga no tiene el tamaño que publica GitHub")
        if resumen.hexdigest() != archivo.sha256:
            raise ErrorActualizacion("el SHA-256 de la descarga no coincide con el que publica GitHub")
        os.replace(parcial, destino)
    finally:
        _borrar(parcial)


def comprobar_instalador(ruta: Path, version: str):
    """Que lo haya firmado el autor, que nadie lo haya alterado y que sea la versión anunciada."""
    estado, certificado = firma(ruta)
    if estado == "alterada":
        raise ErrorActualizacion("el instalador se modificó después de firmarlo")
    if estado == "sin firma":
        raise ErrorActualizacion("el instalador no está firmado")
    if certificado not in APP_CERTIFICADOS:
        raise ErrorActualizacion("el instalador no está firmado por el autor de la app")
    if estado != "valida":
        raise ErrorActualizacion(f"Windows no pudo comprobar la firma del instalador ({estado})")
    propia = version_de_archivo(ruta)
    if comparar(propia or "0", version) != 0:
        raise ErrorActualizacion(f"el instalador dice ser la versión {propia or 'desconocida'}, no la {version}")


# --- Firma digital (Authenticode), con la función de Windows que la comprueba ---
class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _Archivo(ctypes.Structure):                       # WINTRUST_FILE_INFO
    _fields_ = [("tam", wintypes.DWORD), ("ruta", wintypes.LPCWSTR), ("manejador", wintypes.HANDLE),
                ("conocido", ctypes.c_void_p)]


class _Datos(ctypes.Structure):                         # WINTRUST_DATA
    _fields_ = [("tam", wintypes.DWORD), ("politica", ctypes.c_void_p), ("sip", ctypes.c_void_p),
                ("interfaz", wintypes.DWORD), ("revocacion", wintypes.DWORD), ("tipo", wintypes.DWORD),
                ("archivo", ctypes.POINTER(_Archivo)), ("accion", wintypes.DWORD), ("estado", wintypes.HANDLE),
                ("url", wintypes.LPCWSTR), ("opciones", wintypes.DWORD), ("contexto", wintypes.DWORD),
                ("firmas", ctypes.c_void_p)]


class _Certificado(ctypes.Structure):                   # CERT_CONTEXT
    _fields_ = [("codificacion", wintypes.DWORD), ("datos", ctypes.POINTER(ctypes.c_ubyte)),
                ("largo", wintypes.DWORD), ("info", ctypes.c_void_p), ("almacen", ctypes.c_void_p)]


class _CertificadoProveedor(ctypes.Structure):          # CRYPT_PROVIDER_CERT (solo el principio)
    _fields_ = [("tam", wintypes.DWORD), ("certificado", ctypes.POINTER(_Certificado))]


_VERIFICAR = _Guid(0x00AAC56B, 0xCD44, 0x11D0, (ctypes.c_ubyte * 8)(0x8C, 0xC2, 0x00, 0xC0, 0x4F, 0xC2, 0x95, 0xEE))
_ESTADOS = {
    0: "valida",
    # El certificado del autor es propio, no de una entidad reconocida: en las demás PC Windows llega hasta
    # aquí, con el contenido y la firma ya comprobados, y solo dice que no conoce a quien lo emitió. Por eso
    # se compara además con APP_CERTIFICADOS.
    0x800B0109: "valida",                               # CERT_E_UNTRUSTEDROOT
    0x80096010: "alterada",                             # TRUST_E_BAD_DIGEST
    0x800B0100: "sin firma",                            # TRUST_E_NOSIGNATURE
    0x800B0003: "sin firma", 0x800B0001: "sin firma",   # no es un formato que se pueda firmar
}


def firma(ruta: Path) -> tuple[str, str]:
    """(estado, SHA-256 del certificado que firmó). Estado: «valida», «alterada», «sin firma» o el código de Windows."""
    wintrust = ctypes.WinDLL("wintrust")
    wintrust.WinVerifyTrust.argtypes = [wintypes.HWND, ctypes.POINTER(_Guid), ctypes.POINTER(_Datos)]
    wintrust.WinVerifyTrust.restype = ctypes.c_long
    wintrust.WTHelperProvDataFromStateData.argtypes = [wintypes.HANDLE]
    wintrust.WTHelperProvDataFromStateData.restype = ctypes.c_void_p
    wintrust.WTHelperGetProvSignerFromChain.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    wintrust.WTHelperGetProvSignerFromChain.restype = ctypes.c_void_p
    wintrust.WTHelperGetProvCertFromChain.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    wintrust.WTHelperGetProvCertFromChain.restype = ctypes.POINTER(_CertificadoProveedor)

    archivo = _Archivo(ctypes.sizeof(_Archivo), str(ruta), None, None)
    datos = _Datos(tam=ctypes.sizeof(_Datos), interfaz=2, revocacion=0, tipo=1, archivo=ctypes.pointer(archivo),
                   accion=1, opciones=0x10 | 0x1000)     # sin ventanas, sin consultar revocaciones ni usar la red
    nadie = wintypes.HWND(-1)                            # INVALID_HANDLE_VALUE: no hay nadie a quien preguntar
    codigo = wintrust.WinVerifyTrust(nadie, ctypes.byref(_VERIFICAR), ctypes.byref(datos)) & 0xFFFFFFFF
    huella = ""
    try:
        proveedor = wintrust.WTHelperProvDataFromStateData(datos.estado) if datos.estado else None
        firmante = wintrust.WTHelperGetProvSignerFromChain(proveedor, 0, False, 0) if proveedor else None
        cert = wintrust.WTHelperGetProvCertFromChain(firmante, 0) if firmante else None
        if cert and cert.contents.certificado:
            c = cert.contents.certificado.contents
            huella = hashlib.sha256(ctypes.string_at(c.datos, c.largo)).hexdigest()
    finally:
        datos.accion = 2                                 # soltar lo que abrió la comprobación
        wintrust.WinVerifyTrust(nadie, ctypes.byref(_VERIFICAR), ctypes.byref(datos))
    return _ESTADOS.get(codigo, f"0x{codigo:08X}"), huella


def version_de_archivo(ruta: Path) -> str:
    """La versión de producto que un .exe lleva en sus propiedades («1.4.0.0»), o «»."""
    v = ctypes.WinDLL("version")
    v.GetFileVersionInfoSizeW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p]
    v.GetFileVersionInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    v.VerQueryValueW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p),
                                 ctypes.POINTER(wintypes.UINT)]
    tam = v.GetFileVersionInfoSizeW(str(ruta), None)
    if not tam:
        return ""
    bloque = ctypes.create_string_buffer(tam)
    donde, largo = ctypes.c_void_p(), wintypes.UINT()
    if not v.GetFileVersionInfoW(str(ruta), 0, tam, bloque) or \
            not v.VerQueryValueW(bloque, "\\", ctypes.byref(donde), ctypes.byref(largo)) or largo.value < 52:
        return ""
    alto, bajo = (wintypes.DWORD * 13).from_address(donde.value)[4:6]     # VS_FIXEDFILEINFO.dwProductVersion
    return f"{alto >> 16}.{alto & 0xFFFF}.{bajo >> 16}.{bajo & 0xFFFF}"


# ----------------------------------------------------------------------------
# Instalar
# ----------------------------------------------------------------------------
def argumentos_instalador(silencioso: bool, registro: Path) -> str:
    """
    Parámetros de Inno Setup. Silencioso: sin preguntas, solo la ventana de avance, en la misma carpeta y con
    las opciones de la instalación anterior. /NORESTARTAPPLICATIONS porque la app la vuelve a abrir el ayudante.
    """
    silencio = ["/SILENT", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS", "/NORESTARTAPPLICATIONS"] if silencioso else []
    return " ".join(silencio + ["/SP-", "/NORESTART", f'/LOG="{registro}"'])


def _ps(valor) -> str:
    """Cadena literal de PowerShell: entre comillas simples nada se interpreta."""
    return "'" + str(valor).replace("'", "''") + "'"


def guion_ayudante(instalador: Path, sha256: str, argumentos: str, pid: int, app: str, version: str,
                   silencioso: bool) -> str:
    """
    Lo que hace el PowerShell que sigue vivo cuando la app se cierra. Mantiene abierto el instalador solo para
    lectura desde que comprueba su SHA-256 hasta que termina: así nadie puede cambiarlo entre la comprobación
    y el momento en que Windows pide el permiso de administrador. Con el asistente, si todo fue bien, es el
    propio instalador quien ofrece abrir la app.
    """
    return (
        f"try {{ Wait-Process -Id {int(pid)} -Timeout 60 -ErrorAction Stop }} catch {{ }}; "
        f"$f = {_ps(instalador)}; $codigo = 'inicio'; $fs = $null; "
        "try { if (-not (Test-Path -LiteralPath $f)) { $codigo = 'falta' } else { "
        "$fs = [IO.File]::Open($f, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read); "
        "$h = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($fs)).Replace('-', ''); "
        f"if ($h -ne {_ps(sha256)}) {{ $codigo = 'hash' }} else {{ "
        f"$p = Start-Process -FilePath $f -ArgumentList {_ps(argumentos)} -PassThru; "
        # Sin -Wait: también esperaría a la app, si la abre el instalador al terminar
        "$null = $p.Handle; $p.WaitForExit(); $codigo = [string]$p.ExitCode } } } "
        "catch { } finally { if ($fs) { $fs.Dispose() } }; "
        f"if ({'$true' if silencioso else '$false'} -or $codigo -ne '0') {{ "
        f"Start-Process -FilePath {_ps(app)} -ArgumentList ({_ps(f'{ARGUMENTO}{version}:')} + $codigo) }}")


def instalar_al_cerrar(instalador: Path, publicada: Publicada, silencioso: bool, carpeta_datos: Path,
                       app: str = "") -> subprocess.Popen:
    """Deja al ayudante esperando a que esta app se cierre para abrir el instalador."""
    registros = carpeta_datos / "logs"
    registros.mkdir(parents=True, exist_ok=True)
    guion = guion_ayudante(instalador, publicada.instalador.sha256,
                           argumentos_instalador(silencioso, registros / "instalacion.log"),
                           os.getpid(), app or sys.executable, publicada.version, silencioso)
    powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    # Sin las variables de PyInstaller (la app se abre de cero) ni los módulos de PowerShell 7
    entorno = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH" and not k.upper().startswith("_PYI")}
    try:
        # En la carpeta de datos, no en la de la app: el instalador la reemplaza
        return subprocess.Popen([str(powershell), "-NoProfile", "-NonInteractive", "-Command", guion],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
                                env=entorno, cwd=str(carpeta_datos))
    except OSError as e:
        raise ErrorActualizacion(f"no se pudo abrir el instalador ({e})") from e


def resultado(argv: list[str]) -> tuple[str, str] | None:
    """(versión, código) si la app se volvió a abrir después de instalar («0» = salió bien)."""
    for a in argv:
        if a.startswith(ARGUMENTO):
            version, _, codigo = a[len(ARGUMENTO):].partition(":")
            return version, codigo
    return None


def limpiar(carpeta: Path):
    """Borra los instaladores que ya no hacen falta: los de esta versión o anteriores y las descargas a medias."""
    if not carpeta.is_dir():
        return
    for archivo in carpeta.iterdir():
        m = RE_INSTALADOR.fullmatch(archivo.name)
        if archivo.is_file() and not (m and comparar(m.group(1), APP_VERSION) > 0):
            _borrar(archivo)
    try:
        carpeta.rmdir()                                  # solo si quedó vacía
    except OSError:
        pass
