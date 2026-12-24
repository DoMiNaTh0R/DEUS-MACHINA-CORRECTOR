"""Regresión con el texto de prueba de 70 mil palabras (tests\\3texto_con_errores_70k.txt y su .csv):
las reglas propias deben seguir detectando lo que detectan hoy y casi no marcar nada en el mismo
texto ya corregido. Solo usan Hunspell, el léxico y las reglas de contexto (sin LanguageTool),
así que tardan unos segundos.

    .venv\\Scripts\\python.exe -m unittest tests.test_textos_usuario

La medición completa, con LanguageTool y los tres textos: tools\\evaluar_textos.py
"""
import bisect
import csv
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from corrector import rutas
from corrector.motores.contexto import OpcionesContexto, ReglasContexto
from corrector.motores.hunspell import CorrectorOrtografico
from corrector.motores.morfologia import Morfologia
from corrector.texto import MapaUTF16

CARPETA = Path(__file__).resolve().parent
TEXTO = CARPETA / "3texto_con_errores_70k.txt"
CSV = CARPETA / "3errores_70k.csv"

# Mínimo de errores detectados por tipo (solo reglas propias). Medido el 2026-11-13 y redondeado
# hacia abajo: si una regla nueva baja de aquí, algo se rompió.
MINIMOS = {
    "gramática: concordancia de número": 0.55,
    "gramática: concordancia de género": 0.45,
    "mayúsculas/minúsculas: palabra en mayúsculas sostenidas": 0.90,
    "mayúsculas/minúsculas: mayúscula indebida": 0.35,
    "informal (estilo SMS): abreviatura estilo SMS": 0.80,
    'puntuación: coma innecesaria (antes de "que")': 0.95,
    "acentuación: tilde diacrítica indebida": 0.70,
    "puntuación: punto final omitido": 0.50,
    "léxico (homófonos y parónimos): confusión hora / ora": 0.80,
}
# Reglas que en el texto corregido marcan cosas discutibles o errores que el .csv no anotó
TOLERADAS = {"CTX_COMA_CONJUNCION", "CTX_PRECIO_CARO", "CTX_NUMERO_LETRA", "CTX_CONCORDANCIA_ADJETIVO"}
MAX_FALSAS = 25

_orto = CorrectorOrtografico(rutas.dir_motores())
_LISTO = _orto.cargar("es_MX") and TEXTO.exists() and CSV.exists()
_morfo = Morfologia(rutas.dir_motores())


def _marcas(reglas, texto):
    salida, pos = [], 0
    for linea in texto.split("\n"):
        if linea.strip():
            mapa = MapaUTF16(linea)
            for h in reglas.revisar(linea, OpcionesContexto()):
                salida.append((pos + mapa.a_py(h.inicio), pos + mapa.a_py(h.fin), h))
        pos += len(linea) + 1
    return sorted(salida, key=lambda m: m[0])


def _nucleo(inicio, error, correcto):
    p = 0
    while p < min(len(error), len(correcto)) and error[p] == correcto[p]:
        p += 1
    s = 0
    while s < min(len(error), len(correcto)) - p and error[-1 - s] == correcto[-1 - s]:
        s += 1
    a, b = p, len(error) - s
    if a >= b:
        a, b = max(0, a - 1), min(len(error), a + 1)
    return inicio + a, inicio + b


@unittest.skipUnless(_LISTO and _morfo.disponible, "faltan los motores o el léxico (engines\\)")
class PruebasTextoUsuario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reglas = ReglasContexto(_orto.es_correcta, _orto.nombres_propios, _morfo)
        cls.texto = TEXTO.read_text(encoding="utf-8")
        with open(CSV, encoding="utf-8-sig") as f:
            cls.errores = list(csv.DictReader(f))

    def test_detecta_lo_de_siempre(self):
        marcas = _marcas(self.reglas, self.texto)
        inicios = [m[0] for m in marcas]
        total, detectados = Counter(), Counter()
        for e in self.errores:
            tipo = f"{e['categoria']}: {e['tipo']}"
            if tipo not in MINIMOS:
                continue
            a, b = _nucleo(int(e["pos_inicio"]), e["error"], e["correccion"])
            total[tipo] += 1
            i = bisect.bisect_left(inicios, a - 60)
            while i < len(marcas) and marcas[i][0] <= b + 1:
                if marcas[i][0] < b + 1 and a - 1 < marcas[i][1]:
                    detectados[tipo] += 1
                    break
                i += 1
        for tipo, minimo in MINIMOS.items():
            with self.subTest(tipo=tipo):
                self.assertGreater(total[tipo], 0)
                self.assertGreaterEqual(detectados[tipo] / total[tipo], minimo,
                                        f"{tipo}: {detectados[tipo]} de {total[tipo]}")

    def test_casi_nada_en_el_texto_corregido(self):
        cambios = sorted(((int(e["pos_inicio"]), int(e["pos_fin"]), e["correccion"]) for e in self.errores))
        partes, pos = [], 0
        for a, b, correccion in cambios:
            if a < pos:
                continue
            partes += [self.texto[pos:a], correccion]
            pos = b
        partes.append(self.texto[pos:])
        corregido = "".join(partes)
        por_regla = defaultdict(list)
        for a, b, h in _marcas(self.reglas, corregido):
            if h.regla not in TOLERADAS:
                por_regla[h.regla].append(corregido[max(0, a - 40):b + 40])
        falsas = sum(len(v) for v in por_regla.values())
        self.assertLessEqual(falsas, MAX_FALSAS, {r: v[:3] for r, v in por_regla.items()})


if __name__ == "__main__":
    unittest.main()
