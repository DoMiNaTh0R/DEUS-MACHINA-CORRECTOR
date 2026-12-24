"""Que nada rompa el corrector: entradas raras, textos enormes y varios análisis a la vez.

    .venv\\Scripts\\python.exe -m unittest tests.test_robustez

No mira si las marcas son buenas (eso lo miden tools\\medir_banco.py y las demás pruebas), sino que cada
marca caiga donde dice, que no haya errores y que el tiempo crezca con el texto y no se dispare.
"""
import random
import threading
import time
import unicodedata
import unittest

from corrector import rutas
from corrector.motores.analizador import MOTORES_LT, Analizador, OpcionesAnalisis, _Trabajo
from corrector.motores.contexto import ReglasContexto
from corrector.motores.estilo import AnalizadorEstilo
from corrector.motores.hunspell import CorrectorOrtografico
from corrector.motores.morfologia import Morfologia
from corrector.texto import largo_utf16

_orto = CorrectorOrtografico(rutas.dir_motores())
_LISTO = _orto.cargar("es_MX")


class _SinIgnoradas:
    @staticmethod
    def contiene(_palabra):
        return False


class _LTFalso:
    """Contesta lo que se le diga, como si fuera LanguageTool."""
    estado, listo = "listo", True

    def __init__(self):
        self.respuesta = lambda texto: []

    def revisar(self, texto, *_):
        return self.respuesta(texto)


def _montar():
    morfo = Morfologia(rutas.dir_motores())
    an = Analizador(_orto, _LTFalso(), AnalizadorEstilo(_orto.es_correcta), _SinIgnoradas(),
                    ReglasContexto(_orto.es_correcta, _orto.nombres_propios, morfo))
    an.morfologia = morfo
    return an


_an = _montar() if _LISTO else None
_op = OpcionesAnalisis()

FRASES = [
    "Ayer fui a la tienda y compre un kilo de tortiyas, pero no me alcanzo el dinero.",
    "¿Qué paso con el libro que te preste? Mi hermano dice que no lo a visto.",
    "Los niño juega en el parque; haiga sido como haiga sido, aveces llueve.",
    "La doctora Pérez llegó a Hungria el 15 de Septiembre de 1998 a las 10:30 am.",
    "«Se me olvido la tarea», dijo Juan. Nosotros fuimos al cine con ellas.",
]

RARAS = {
    "vacío": "",
    "espacios": "   \t  ",
    "salto de línea": "\n",
    "salto manual de Qt": "Hola\u2028como estas\u2028\u2028",
    "un signo": "¿",
    "solo signos": "¿?¡!...,,;;::--––——''\"\"«»()[]{}<>/\\|@#$%^&*_+=~`",
    "solo números": "1 22 333 4.444,55 -7 1/2 3º 4ª 50% 1990-2000 192.168.0.1",
    "una letra": "a",
    "emojis": "Hola 😀 como estas 👩‍👩‍👧‍👦 e perdido mi telefono 📱🇲🇽 haiga sido 👍🏽 como haiga sido",
    "emojis pegados": "😀😀Haiga😀sido😀 aveces😀",
    "letras fuera del plano básico": "𝐇𝐨𝐥𝐚 𝕒 𝓽𝓸𝓭𝓸𝓼, aveces 𝟙𝟚𝟛 fallo",
    "tildes separadas (NFD)": unicodedata.normalize("NFD", "La canción que cantó mamá está así, aveces también"),
    "invisibles": "La\u200bcasa\u00ad es gran\u00adde\ufeff y\u200e aveces\u200b fea\u2060.",
    "espacios raros": "La\u00a0casa\u2009es\u202fgrande\u3000y aveces\u00a0fea",
    "control": "Hola\x00 mundo\x07 aveces\x1b[31m rojo\x7f",
    "sustituto suelto": "Hola \ud83d mundo \udc00 aveces",
    "derecha a izquierda": "שלום עולם مرحبا بالعالم y aveces español",
    "chino y japonés": "你好世界 こんにちは aveces 안녕하세요",
    "cirílico que parece latino": "Lа саsа еs grаndе aveces",
    "combinantes apilados": "h̸̡̪̯ͨ͊̽̅̾̎o̶̧̨̱̹̭̯ͧ̾ͬl̷̫̦̳ͥ̐ͤa aveces",
    "direcciones": "Ve a https://www.ejemplo.com/ruta?a=1&b=aveces#x o escribe a juan.perez+haiga@correo.com.mx, @usuario #aveces",
    "rutas": r"Está en C:\Users\Juan\Documentos\haiga.txt o en /usr/local/bin/aveces",
    "HTML": '<p class="haiga">Aveces <b>me</b> &nbsp; <a href="x">gusta</a></p><!-- nota -->',
    "Markdown": "# Título\n**Aveces** _me_ `haiga()` [enlace](http://x.y)\n- uno\n- dos\n> cita",
    "código": 'for (int i = 0; i < n; i++) { printf("haiga %d\\n", v[i]); } // aveces',
    "JSON": '{"nombre": "Haiga", "lista": [1, 2, {"a": null}], "aveces": true}',
    "LaTeX": r"\begin{equation} E = mc^2 \frac{a}{b} \end{equation} aveces",
    "base64": "SG9sYSBtdW5kbyBoYWlnYSBhdmVjZXM=" * 20,
    "todo en mayúsculas": "AVECES HAIGA SIDO COMO HAIGA SIDO, LA NIÑO JUEGAN EN LA PARQUE",
    "alternadas": "aVeCeS hAiGa SiDo CoMo HaIgA sIdO",
    "inglés": "The quick brown fox jumps over the lazy dog, and she has never been there before.",
    "francés": "Je ne sais pas pourquoi elle n'est jamais venue à l'école avec ses amis.",
    "lista": "- uno\t2\n* dos\n1) tres\na. cuatro\n• cinco",
    "guiones al final": "La casa es gran-\nde y bo-\nnita",
    "palabra enorme": "a" * 20_000,
    "palabra enorme con tildes": "áéíóú" * 3_000,
    "risa enorme": "ja" * 5_000,
    "signos enormes": "." * 20_000 + "¿" * 5_000 + "(" * 5_000 + "«" * 5_000 + '"' * 5_001,
    "letras sueltas": "a b c d e " * 2_000,
    "números sueltos": "1 2 3 " * 3_000,
    "comas seguidas": "uno, dos, tres, " * 2_000,
    "la misma palabra": "que " * 5_000,
    "sin espacios": "hola,como,estas,yo,bien,y,tu," * 500,
    "espacios enormes": "hola" + " " * 50_000 + "aveces",
    "se se se": "se me te le lo la los las nos les " * 800,
}


def _comprobar(prueba, texto, hallazgos, motores=("hunspell", "estilo", "contexto", "languagetool")):
    """Cada marca está dentro del texto, dice lo que hay debajo y propone algo distinto."""
    u16 = texto.encode("utf-16-le", "surrogatepass")
    for h in hallazgos:
        donde = f"{h.regla} en {texto[:60]!r}: {h}"
        prueba.assertGreaterEqual(h.inicio, 0, donde)
        prueba.assertGreater(h.largo, 0, donde)
        prueba.assertLessEqual(h.fin * 2, len(u16), donde)
        debajo = u16[h.inicio * 2:h.fin * 2].decode("utf-16-le", "surrogatepass")
        prueba.assertEqual(h.texto, debajo, donde)
        prueba.assertIn(h.motor, motores, donde)
        prueba.assertTrue(h.mensaje and h.categoria and (h.regla or h.motor == "languagetool"), donde)
        prueba.assertTrue(all(isinstance(s, str) for s in h.sugerencias), donde)
        prueba.assertEqual(len(h.sugerencias), len(set(h.sugerencias)), donde)
        prueba.assertNotIn(h.texto, h.sugerencias, donde)


@unittest.skipUnless(_LISTO, "faltan los motores")
class EntradasRaras(unittest.TestCase):
    def test_raras(self):
        for nombre, texto in RARAS.items():
            with self.subTest(nombre):
                inicio = time.perf_counter()
                hallazgos = _an.revisar_rapido(texto, _op)
                tardo = time.perf_counter() - inicio
                _comprobar(self, texto, hallazgos)
                self.assertLess(tardo, 1 + len(texto) / 5_000, f"{nombre}: {tardo:.1f} s")

    def test_al_azar(self):
        """Miles de textos estropeados al azar (siempre los mismos: la semilla es fija)."""
        azar = random.Random(20261223)
        extra = "áéíóúñüÁÑ¿¡«»“”\"'()[]—–-.,;:!?…0123456789 \t\u00a0\u200b\u2028😀🇲𝐇ß中שe\u0301@#/\\"
        for n in range(1_500):
            texto = list(" ".join(azar.sample(FRASES, azar.randint(1, 3))))
            for _ in range(azar.choice((1, 3, 10, 40))):
                i, que = azar.randrange(len(texto) + 1), azar.random()
                if que < 0.35:
                    texto[i:i] = azar.choice(extra)
                elif que < 0.6:
                    del texto[i:i + azar.randint(1, 4)]
                elif que < 0.75:
                    texto[i:i] = texto[i:i + azar.randint(1, 12)]
                elif texto:
                    j = azar.randrange(len(texto))
                    texto[j] = azar.choice((texto[j].upper(), texto[j].lower(), " ", texto[azar.randrange(len(texto))]))
            texto = "".join(texto)
            _comprobar(self, texto, _an.revisar_rapido(texto, _op))

    def test_siempre_lo_mismo(self):
        for f in FRASES:
            uno, dos = _an.revisar_rapido(f, _op), _an.revisar_rapido(f, _op)
            self.assertEqual(uno, dos)
            self.assertTrue(uno, f"no marcó nada en {f!r}")

    def test_respuestas_raras_de_languagetool(self):
        """Posiciones fuera del texto, entre dos párrafos, vacías, sin sugerencias…"""
        azar = random.Random(7)
        reglas = ["MORFOLOGIK_RULE_ES", "PRONOMBRE_SIN_VERBO", "AGREEMENT_ADJ_NOUN_AREA", "COMMA_PERO", "OTRA", ""]
        parrafos = [(i, f) for i, f in enumerate(FRASES + ["Hola 😀 aveces 👩‍👩‍👧‍👦 fallo", "x", "La\u200bcasa grandde"])]

        def respuesta(texto):
            salida = []
            for _ in range(12):
                regla = azar.choice(reglas)
                a = azar.randint(0, len(texto))
                b = a + azar.choice((0, 1, 3, 7, 25, 400))
                salida.append({"offset": largo_utf16(texto[:a]) + azar.choice((0,) * 9 + (-1_000, 1_000)),
                               "length": largo_utf16(texto[a:b]) + (b > len(texto)) * 5,
                               "message": "Prueba", "shortMessage": "", "sentence": "",
                               "replacements": [{"value": v} for v in azar.sample(
                                   ["", " ", "a", "casa", "Casa", "aveces", "a veces", "😀", "dos palabras más"],
                                   azar.randint(0, 6))],
                               "rule": {"id": regla, "description": "", "issueType": azar.choice(("misspelling", "grammar", "")),
                                        "category": {"id": azar.choice(("TYPOS", "GRAMMAR", "PUNCTUATION", "")), "name": ""}}})
            return salida
        _an._lt.respuesta = respuesta
        try:
            for _ in range(150):
                salida = _an._revisar_trozo(_Trabajo(1, _an.epoca, parrafos, _op, True), parrafos)
                self.assertEqual([x[0] for x in salida], [n for n, _ in parrafos])
                for (_, texto), (_, original, _, hallazgos) in zip(parrafos, salida):
                    self.assertEqual(texto, original)
                    _comprobar(self, texto, hallazgos)
        finally:
            _an._lt.respuesta = lambda texto: []


@unittest.skipUnless(_LISTO, "faltan los motores")
class TextosGrandes(unittest.TestCase):
    def test_un_solo_parrafo_enorme(self):
        """El tiempo crece como el texto: el doble de largo no puede tardar mucho más del doble."""
        base = " ".join(FRASES)
        tiempos = []
        for veces in (20, 80):
            texto = " ".join([base] * veces)
            inicio = time.perf_counter()
            hallazgos = _an.revisar_rapido(texto, _op)
            tiempos.append(time.perf_counter() - inicio)
            _comprobar(self, texto, hallazgos)
        self.assertLess(tiempos[1], 10 * max(tiempos[0], 0.05), tiempos)

    def test_sin_puntos(self):
        texto = " ".join(FRASES).replace(".", "").replace("?", "").replace(";", "").replace(",", "") * 40
        inicio = time.perf_counter()
        _comprobar(self, texto, _an.revisar_rapido(texto, _op))
        self.assertLess(time.perf_counter() - inicio, 15)


@unittest.skipUnless(_LISTO, "faltan los motores")
class LoRapidoYLaGramatica(unittest.TestCase):
    """El análisis de la app: marcas rápidas y respuestas de LanguageTool, cada una en su hilo."""

    def analizar(self, parrafos, respuesta=lambda texto: [], parar=None):
        """Lo que recibe la ventana, en orden: [(«rápida» o «gramática», números de párrafo)], y el aviso final."""
        from PySide6.QtCore import Qt
        llegadas, avisos, fin = [], [], threading.Event()

        def resultados(_epoca, _id, lote):
            llegadas.append(("gramática" if lote[0][2] == MOTORES_LT else "rápida", [x[0] for x in lote]))
            if parar and len(llegadas) >= parar:
                _an.cancelar_todo()

        def terminado(_epoca, _id, _segundos, aviso, _completo):
            avisos.append(aviso)
            fin.set()
        directa = Qt.ConnectionType.DirectConnection
        c1, c2 = _an.resultados.connect(resultados, directa), _an.terminado.connect(terminado, directa)
        _an._lt.respuesta = respuesta
        try:
            _an.analizar(parrafos, _op, True)
            fin.wait(3 if parar else 60)
        finally:
            _an._lt.respuesta = lambda texto: []
            _an.resultados.disconnect(c1)
            _an.terminado.disconnect(c2)
        return llegadas, avisos

    def test_la_gramatica_no_espera_al_final(self):
        parrafos = [(3 * i, f"{FRASES[i % len(FRASES)]} Va el número {i}.") for i in range(400)]
        llegadas, avisos = self.analizar(parrafos)
        self.assertEqual(avisos, [""])
        vistos, revisados = [], []
        for tipo, numeros in llegadas:
            if tipo == "gramática":
                self.assertTrue(set(numeros) <= set(vistos), "gramática de un párrafo que aún no se había enseñado")
                revisados += numeros
            else:
                vistos += numeros
        self.assertEqual(vistos, [n for n, _ in parrafos])                      # todos, una vez y en orden
        self.assertEqual(sorted(revisados), [n for n, _ in parrafos])
        tipos = [tipo for tipo, _ in llegadas]
        self.assertLess(tipos.index("gramática"), len(tipos) - 1 - tipos[::-1].index("rápida"))

    def test_si_languagetool_falla_en_una_parte(self):
        parrafos = [(i, FRASES[i % len(FRASES)]) for i in range(200)]

        def respuesta(texto):
            if respuesta.veces == 0:
                respuesta.veces += 1
                raise OSError("se cortó")
            return []
        respuesta.veces = 0
        llegadas, avisos = self.analizar(parrafos, respuesta)
        self.assertRegex(avisos[0], r"no pudo revisar 1 de \d+ partes")
        self.assertEqual(sum(len(n) for tipo, n in llegadas if tipo == "rápida"), len(parrafos))

    def test_cancelar_a_medias(self):
        parrafos = [(i, FRASES[i % len(FRASES)]) for i in range(400)]
        llegadas, avisos = self.analizar(parrafos, parar=2)
        self.assertEqual(avisos, [])                                            # un análisis cancelado no avisa
        self.assertLess(sum(len(n) for tipo, n in llegadas if tipo == "rápida"), len(parrafos))

    def test_texto_vacio(self):
        self.assertEqual(self.analizar([(0, "  "), (1, "")]), ([], [""]))


@unittest.skipUnless(_LISTO, "faltan los motores")
class VariosALaVez(unittest.TestCase):
    def test_no_se_mezclan(self):
        """Mientras se analiza todo el texto se revisa también el párrafo que se está escribiendo."""
        textos = [f"{a} {b}" for a in FRASES for b in FRASES if a != b] + \
                 ["El proyecto se convirtió a el mejor de todos.", "Vamos a el cine y de el parque a la casa."] * 4
        solos = [_an.revisar_rapido(t, _op) for t in textos]
        fallos = []

        def trabajar(semilla):
            orden = list(range(len(textos)))
            random.Random(semilla).shuffle(orden)
            for i in orden:
                try:
                    if _an.revisar_rapido(textos[i], _op) != solos[i]:
                        fallos.append(textos[i])
                except Exception as e:                       # noqa: BLE001
                    fallos.append(repr(e))
        hilos = [threading.Thread(target=trabajar, args=(s,)) for s in range(4)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(fallos, [])


if __name__ == "__main__":
    unittest.main()
