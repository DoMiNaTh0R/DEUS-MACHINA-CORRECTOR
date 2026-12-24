"""Frases de uso diario: la falta queda bien corregida y lo que está bien no se toca.

    .venv\\Scripts\\python.exe -m unittest tests.test_frases

    tests\\frases\\con_faltas.tsv    frase con faltas <tabulador> cómo queda al aceptar la primera sugerencia
    tests\\frases\\correctas.txt     frases correctas que no deben llevar ningún aviso de error

Usa solo la parte rápida de la app (Hunspell y las reglas propias), sin arrancar LanguageTool. Para añadir un
caso basta con escribir otra línea en el archivo.
"""
import unittest
from pathlib import Path

from corrector import rutas
from corrector.motores.analizador import Analizador, OpcionesAnalisis
from corrector.motores.contexto import ReglasContexto
from corrector.motores.estilo import AnalizadorEstilo
from corrector.motores.hunspell import CorrectorOrtografico
from corrector.motores.morfologia import Morfologia
from corrector.texto import MapaUTF16

FRASES = Path(__file__).resolve().parent / "frases"
_orto = CorrectorOrtografico(rutas.dir_motores())
_LISTO = _orto.cargar("es_MX")


class _SinIgnoradas:
    @staticmethod
    def contiene(_palabra):
        return False


class _SinLT:
    estado, listo = "apagado", False


def _montar():
    morfo = Morfologia(rutas.dir_motores())
    an = Analizador(_orto, _SinLT(), AnalizadorEstilo(_orto.es_correcta), _SinIgnoradas(),
                    ReglasContexto(_orto.es_correcta, _orto.nombres_propios, morfo))
    an.morfologia = morfo
    return an


_an = _montar() if _LISTO else None
_op = OpcionesAnalisis()


def marcas(frase: str) -> list:
    """Los avisos de error, uno por falta: si coinciden Hunspell y las reglas propias, valen las reglas."""
    hallazgos = [h for h in _an.revisar_rapido(frase, _op) if h.motor in ("contexto", "hunspell") and h.categoria != "estilo"]
    quedan = []
    for h in sorted(hallazgos, key=lambda h: h.motor != "contexto"):
        if not any(h.inicio < o.inicio + o.largo and o.inicio < h.inicio + h.largo for o in quedan):
            quedan.append(h)
    return sorted(quedan, key=lambda h: h.inicio)


def arreglada(frase: str) -> str:
    mapa, texto = MapaUTF16(frase), frase
    for h in reversed(marcas(frase)):
        if h.sugerencias:
            texto = texto[:mapa.a_py(h.inicio)] + h.sugerencias[0] + texto[mapa.a_py(h.fin):]
    return texto


@unittest.skipUnless(_LISTO, "faltan los diccionarios de engines\\")
class PruebasFrases(unittest.TestCase):
    def test_con_faltas(self):
        for linea in (FRASES / "con_faltas.tsv").read_text(encoding="utf-8").splitlines():
            mal, bien = linea.split("\t")
            with self.subTest(frase=mal):
                self.assertEqual(arreglada(mal), bien)

    def test_arregladas_no_se_tocan(self):
        for linea in (FRASES / "con_faltas.tsv").read_text(encoding="utf-8").splitlines():
            bien = linea.split("\t")[1]
            with self.subTest(frase=bien):
                self.assertEqual([(h.texto, h.regla) for h in marcas(bien)], [])

    def test_correctas(self):
        for frase in (FRASES / "correctas.txt").read_text(encoding="utf-8").splitlines():
            with self.subTest(frase=frase):
                self.assertEqual([(h.texto, h.regla) for h in marcas(frase)], [])

    def test_ejemplos_de_la_tarjeta(self):
        """Lo que la app presume en «Acerca de» tiene que ser verdad."""
        from corrector.ui.comparacion import AGREGA
        for *_, ejemplos in AGREGA:
            for frase, mal, bien in ejemplos:
                with self.subTest(frase=frase):
                    self.assertIn(mal, frase)
                    self.assertEqual(arreglada(frase + "."), frase.replace(mal, bien, 1) + ".")


if __name__ == "__main__":
    unittest.main()
