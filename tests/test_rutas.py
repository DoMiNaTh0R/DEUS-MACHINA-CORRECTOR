"""La carpeta de datos y la mudanza de los datos viejos, en una carpeta temporal.

    .venv\\Scripts\\python.exe -m unittest tests.test_rutas
"""
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from corrector.rutas import dir_datos, mudar_datos


class PruebasMudanza(unittest.TestCase):
    def setUp(self):
        self.local = Path(tempfile.mkdtemp(prefix="prueba_rutas_"))
        self.addCleanup(shutil.rmtree, self.local, True)
        entorno = {k: v for k, v in os.environ.items() if k != "CORRECTOR_DATOS"} | {"LOCALAPPDATA": str(self.local)}
        parche = mock.patch.dict(os.environ, entorno, clear=True)
        parche.start()
        self.addCleanup(parche.stop)
        self.vieja = self.local / "CorrectorTextosLocal"
        self.editor = self.local / "DEUS MACHINA"
        self.nueva = self.editor / "CorrectorTextosLocal"
        self._crear(self.editor / "OtraApp" / "config.json", "de otra app")

    def tearDown(self):                              # pase lo que pase, lo de las otras apps no se toca
        self.assertEqual((self.editor / "OtraApp" / "config.json").read_text("utf-8"), "de otra app")

    @staticmethod
    def _crear(ruta: Path, texto: str):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, "utf-8")

    def _datos_viejos(self):
        self._crear(self.vieja / "config.json", "ajustes viejos")
        self._crear(self.vieja / "ignoradas" / "General.txt", "tianguis")
        self._crear(self.vieja / "ignoradas" / "Escuela.txt", "chamba")
        self._crear(self.vieja / "motores" / "hunspell" / "1.7.5" / "version.json", "{}")
        self._crear(self.vieja / "logs" / "app.log", "registro")
        self._crear(self.vieja / "cache" / "qss" / "flecha.svg", "<svg/>")

    def _leer(self, *partes) -> str:
        return self.nueva.joinpath(*partes).read_text("utf-8")

    def _todo_mudado(self):
        self.assertEqual(self._leer("config.json"), "ajustes viejos")
        self.assertEqual(self._leer("ignoradas", "General.txt"), "tianguis")
        self.assertEqual(self._leer("ignoradas", "Escuela.txt"), "chamba")
        self.assertTrue((self.nueva / "motores" / "hunspell" / "1.7.5" / "version.json").exists())

    def test_sin_datos_viejos(self):
        self.assertEqual(mudar_datos(), "")
        self.assertEqual(dir_datos(), self.nueva)
        self.assertFalse(self.vieja.exists())

    def test_muda_todo(self):
        self._datos_viejos()
        self.assertIn("se pasaron", mudar_datos())
        self._todo_mudado()
        self.assertFalse(self.vieja.exists())
        self.assertEqual(mudar_datos(), "")          # la segunda vez no hay nada que hacer

    def test_carpeta_nueva_vacia(self):
        self._datos_viejos()
        self.nueva.mkdir()
        mudar_datos()
        self._todo_mudado()
        self.assertFalse(self.vieja.exists())

    def test_no_pisa_lo_nuevo(self):
        self._datos_viejos()
        self._crear(self.nueva / "config.json", "ajustes nuevos")
        self._crear(self.nueva / "ignoradas" / "General.txt", "chilaquiles")
        self.assertIn("quedó", mudar_datos())
        self.assertEqual(self._leer("config.json"), "ajustes nuevos")
        self.assertEqual(self._leer("ignoradas", "General.txt"), "chilaquiles")
        self.assertEqual(self._leer("ignoradas", "Escuela.txt"), "chamba")          # lo que faltaba, sí pasa
        self.assertEqual((self.vieja / "config.json").read_text("utf-8"), "ajustes viejos")
        self.assertEqual((self.vieja / "ignoradas" / "General.txt").read_text("utf-8"), "tianguis")

    def test_con_la_version_anterior_abierta(self):
        self._datos_viejos()
        with open(self.vieja / "logs" / "app.log", "a", encoding="utf-8"):
            mudar_datos()
            self._todo_mudado()

    def test_carpeta_propia(self):
        self._datos_viejos()
        with mock.patch.dict(os.environ, {"CORRECTOR_DATOS": str(self.local / "otra")}):
            self.assertEqual(mudar_datos(), "")
            self.assertEqual(dir_datos(), self.local / "otra")
        self.assertEqual((self.vieja / "config.json").read_text("utf-8"), "ajustes viejos")


if __name__ == "__main__":
    unittest.main()
