"""Búsqueda y descarga de versiones nuevas de Hunspell, con un MSYS2 y un GitHub de mentira (sin internet)."""
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from corrector import actualizador_hunspell as ah

UCRT, CLANG, MINGW = (prefijo for _, prefijo in ah.RAMAS)


def _tar(archivos: dict[str, bytes]) -> bytes:
    memoria = io.BytesIO()
    with tarfile.open(fileobj=memoria, mode="w:gz") as tar:
        for nombre, datos in archivos.items():
            info = tarfile.TarInfo(nombre)
            info.size = len(datos)
            tar.addfile(info, io.BytesIO(datos))
    return memoria.getvalue()


def _indice(*paquetes: tuple) -> bytes:
    """Índice de pacman con (nombre, versión, dependencias, contenido del paquete)."""
    return _tar({f"{nombre}-{version}/desc": (
        f"%FILENAME%\n{nombre}.tar\n\n%NAME%\n{nombre}\n\n%VERSION%\n{version}\n\n"
        f"%SHA256SUM%\n{hashlib.sha256(datos).hexdigest()}\n\n%DEPENDS%\n" + "\n".join(depende) + "\n").encode()
        for nombre, version, depende, datos in paquetes})


VACIO = _indice(("otro", "1-1", [], b""))


class PruebasHunspell(unittest.TestCase):
    def red(self, respuestas: dict, publicada: str = "v1.7.6"):
        """Sustituye la red: final de la dirección → datos, o número de error HTTP."""
        respuestas = {ah.GITHUB: json.dumps({"tag_name": publicada}).encode(), **respuestas}

        def descargar(url, espera=30):
            for final, r in respuestas.items():
                if url.endswith(final):
                    if isinstance(r, bytes):
                        return r
                    raise urllib.error.HTTPError(url, r, "error de prueba", {}, None)
            raise AssertionError(f"dirección inesperada: {url}")
        parche = mock.patch.object(ah, "_descargar", descargar)
        parche.start()
        self.addCleanup(parche.stop)

    def test_primera_rama(self):
        self.red({"ucrt64.db": _indice((UCRT + "hunspell", "1.7.6-1", [], b""))})
        d = ah.buscar()
        self.assertEqual((d.version, d.paquete, d.publicada, d.rama, d.prefijo),
                         ("1.7.6", "1.7.6-1", "1.7.6", "ucrt64", UCRT))

    def test_si_una_rama_ya_no_lo_tiene_se_mira_la_siguiente(self):
        for primera in (VACIO, 404, 500):
            with self.subTest(primera=primera if isinstance(primera, int) else "sin Hunspell"):
                self.red({"ucrt64.db": primera, "clang64.db": _indice((CLANG + "hunspell", "1.7.6-1", [], b""))})
                self.assertEqual(ah.buscar().rama, "clang64")

    def test_ninguna_rama_lo_tiene(self):
        self.red({"ucrt64.db": VACIO, "clang64.db": VACIO, "mingw64.db": 404}, publicada="v1.8.0")
        with self.assertRaises(ah.SinCompilar) as error:
            ah.buscar()
        self.assertIn("1.8.0", str(error.exception))

    def test_servidor_caido_no_es_que_no_exista(self):
        self.red({"ucrt64.db": 503, "clang64.db": VACIO, "mingw64.db": 404})
        with self.assertRaises(ah.ErrorActualizacion) as error:
            ah.buscar()
        self.assertNotIsInstance(error.exception, ah.SinCompilar)

    def test_instala_dll_y_dependencias_de_su_rama(self):
        # Hunspell importa una DLL que solo se alcanza por el árbol de dependencias
        for rama, prefijo in ah.RAMAS:
            with self.subTest(rama=rama), tempfile.TemporaryDirectory() as base:
                hunspell = _tar({f"{rama}/bin/libhunspell-1.7-0.dll": b"H", f"{rama}/bin/hunspell.exe": b"no"})
                extra = _tar({f"{rama}/bin/libextra-1.dll": b"E", f"{rama}/lib/libextra.a": b"no"})
                indice = _indice((prefijo + "hunspell", "1.7.6-1", [prefijo + "cc-libs"], hunspell),
                                 (prefijo + "cc-libs", "1-1", [prefijo + "extra=1"], _tar({})),
                                 (prefijo + "extra", "1-1", [], extra))
                self.red({**{f"{r}.db": VACIO for r, _ in ah.RAMAS}, f"{rama}.db": indice,
                          f"/{rama}/{prefijo}hunspell.tar": hunspell, f"/{rama}/{prefijo}extra.tar": extra,
                          f"/{rama}/{prefijo}cc-libs.tar": _tar({})})
                importa = {b"H": ["KERNEL32.dll", "api-ms-win-crt-heap-l1-1-0.dll", "libextra-1.dll"], b"E": []}
                with mock.patch.object(ah, "importaciones_pe", importa.__getitem__):
                    carpeta = ah.instalar(ah.buscar(), Path(base))
                self.assertEqual(sorted(p.name for p in carpeta.iterdir()),
                                 ["libextra-1.dll", "libhunspell-1.7-0.dll", "version.json"])
                datos = json.loads((carpeta / "version.json").read_text(encoding="utf-8"))
                self.assertTrue(datos["origen"].endswith(f"/{rama}/"))
                self.assertFalse(datos["probada"])

    def test_paquete_alterado_no_se_instala(self):
        bueno = _tar({"ucrt64/bin/libhunspell-1.7-0.dll": b"H"})
        self.red({"ucrt64.db": _indice((UCRT + "hunspell", "1.7.6-1", [], bueno)),
                  f"{UCRT}hunspell.tar": bueno + b"x"})
        with tempfile.TemporaryDirectory() as base:
            with self.assertRaisesRegex(ah.ErrorActualizacion, "SHA-256"):
                ah.instalar(ah.buscar(), Path(base))
            self.assertEqual(list(Path(base).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
