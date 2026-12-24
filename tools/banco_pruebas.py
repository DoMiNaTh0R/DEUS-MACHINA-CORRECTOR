"""
Arma el banco de pruebas del corrector (tests\\banco\\) a partir de texto real.

    .venv\\Scripts\\python.exe -I -X utf8 tools\\descargar_corpus.py     (una vez: los textos públicos)
    .venv\\Scripts\\python.exe -I -X utf8 tools\\banco_pruebas.py

Dos mitades que no comparten ningún documento:
    desarrollo   se mira y se usa para ajustar reglas
    prueba       apartada: solo se mide al final, con la versión vieja y la nueva

En cada mitad:
    correctos    párrafos reales sin errores a propósito: lo que el corrector marque ahí sobra
    errores      oraciones reales con UN error metido por programa y su respuesta correcta
    reales       textos con errores de verdad y la corrección que hizo una persona (COWS-L2H y
                 ediciones de Wikipedia)

Todo sale de una semilla fija: con los mismos textos da siempre el mismo banco.
"""
import bz2
import csv
import difflib
import gzip
import itertools
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from corrector import rutas  # noqa: E402
from corrector.motores.hunspell import CorrectorOrtografico, _Hunspell  # noqa: E402
from corrector.motores.morfologia import Morfologia  # noqa: E402

CORPUS = RAIZ / "tools" / "descargas" / "corpus"
BANCO = RAIZ / "tests" / "banco"
SEMILLA = 20261223
POR_TIPO = 130                          # errores de cada tipo en cada mitad
SIN_TILDE = str.maketrans("áéíóúÁÉÍÓÚ", "aeiouAEIOU")
VECINAS = {"a": "sqz", "b": "vn", "c": "xv", "d": "sf", "e": "wr", "f": "dg", "g": "fh", "h": "gj", "i": "uo",
           "j": "hk", "k": "jl", "l": "kñ", "m": "n", "n": "bm", "o": "ip", "p": "o", "q": "wa", "r": "et",
           "s": "ad", "t": "ry", "u": "yi", "v": "cb", "w": "qe", "x": "zc", "y": "tu", "z": "x"}
# Con y sin tilde son válidas: quitarla no es un error
DOBLE_ACENTUACION = set("""
solo sólo este éste esta ésta estos éstos estas éstas ese ése esa ésa esos ésos esas ésas aquel aquél aquella
aquélla aquellos aquéllos aquellas aquéllas guion guión periodo período periodos períodos video vídeo videos
vídeos icono ícono iconos íconos futbol fútbol beisbol béisbol chofer chófer zodiaco zodíaco cardiaco cardíaco
cardiaca cardíaca policiaco policíaco policiaca policíaca maniaco maníaco austriaco austríaco austriaca austríaca
amoniaco amoníaco ibero íbero iberos íberos olimpiada olimpíada olimpiadas olimpíadas reuma reúma coctel cóctel
mama mamá papa papá porque aun aún quizá quizás ruinas cuan cuán
""".split())


# --------------------------------------------------------------------------
# Lectura de los textos
# --------------------------------------------------------------------------
class Palabra:
    __slots__ = ("id", "forma", "lema", "pos", "rasgos", "cabeza", "rel", "a", "b")

    def __init__(self, campos, a, b):
        self.id, self.forma, self.lema, self.pos = int(campos[0]), campos[1], campos[2], campos[3]
        self.rasgos = dict(x.split("=", 1) for x in campos[5].split("|") if "=" in x)
        self.cabeza, self.rel = int(campos[6]) if campos[6].isdigit() else 0, campos[7]
        self.a, self.b = a, b


class Oracion:
    def __init__(self, texto, fuente, palabras=None):
        self.texto, self.fuente, self.palabras = texto, fuente, palabras or []


def leer_ud(ruta: Path, fuente: str) -> list[Oracion]:
    salida = []
    for bloque in ruta.read_text(encoding="utf-8").split("\n\n"):
        m = re.search(r"^# text = (.*)$", bloque, re.M)
        if not m:
            continue
        texto, palabras, pos, rango = m.group(1), [], 0, None
        for linea in bloque.splitlines():
            c = linea.split("\t")
            if len(c) != 10 or "." in c[0]:
                continue
            if "-" in c[0]:                                  # «del» = de + el: comparten posición
                i = texto.find(c[1], pos)
                if i < 0:
                    break
                fin = int(c[0].split("-")[1])
                rango, pos = (i, i + len(c[1]), fin), i + len(c[1])
                continue
            if rango and int(c[0]) <= rango[2]:
                palabras.append(Palabra(c, rango[0], rango[1]))
                continue
            i = texto.find(c[1], pos)
            if i < 0:
                break
            palabras.append(Palabra(c, i, i + len(c[1])))
            pos = i + len(c[1])
        else:
            salida.append(Oracion(texto, fuente, palabras))
    return salida


def bien_puntuada(t: str) -> bool:
    """Descarta las oraciones que el corpus dejó con comillas sin pareja o signos separados."""
    return (6 <= len(t.split()) <= 60 and t[:1].isupper() and t[-1:] in ".?!" and t.count('"') % 2 == 0
            and not re.search(r"- -| [,.;:)?!]|\( |\.\.\.\.|\w \"(?:[\s,.;:]|$)|(?:^|\s)\" \w|\w-\s|\s'\s", t))


def leer_novela(ruta: Path) -> list[str]:
    """Párrafos de una novela de Gutenberg, con la ortografía puesta al día (fué → fue)."""
    t = ruta.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    t = t.split("*** START", 1)[-1].split("*** END", 1)[0]
    parrafos = []
    for p in re.split(r"\n\s*\n", t):
        p = " ".join(p.split()).replace("_", "")
        p = re.sub(r"\.{4,}", "...", p.replace("--", "—"))
        for viejo, nuevo in (("fué", "fue"), ("Fué", "Fue"), ("fuí", "fui"), ("Fuí", "Fui"), ("dió", "dio"),
                             ("Dió", "Dio"), ("vió", "vio"), ("Vió", "Vio"), ("ví", "vi"), ("dí", "di"),
                             ("rió", "rio"), ("pié", "pie"), ("fé", "fe")):
            p = re.sub(rf"\b{viejo}\b", nuevo, p)
        if len(p.split()) >= 12 and p[-1] in ".!?…»" and not re.search(r"\b(the|and|of|with|chapter)\b", p, re.I):
            parrafos.append(p)
    return parrafos


def leer_wikipedia() -> list[tuple[str, list[str]]]:
    salida = []
    for art in _leer_json("destacados.json"):
        parrafos = []
        cuerpo = re.split(r"\n==\s*(?:Véase también|Referencias|Notas|Bibliografía|Enlaces externos)", art["texto"])[0]
        for p in cuerpo.split("\n"):
            p = p.strip()
            if len(p.split()) >= 25 and p[-1:] == "." and not p.startswith("=") and "{\\" not in p:
                parrafos.append(re.sub(r"\s*\[\d+\]", "", p))
        if parrafos:
            salida.append((art["titulo"], parrafos))
    return salida


def _leer_json(nombre: str) -> list:
    ruta = CORPUS / "wikipedia" / nombre
    if not ruta.exists():
        print(f"AVISO: falta {ruta.name}; ejecuta tools\\descargar_corpus.py", file=sys.stderr)
        return []
    return json.loads(ruta.read_text(encoding="utf-8"))


def leer_tatoeba(azar: random.Random, n: int) -> list[str]:
    with bz2.open(CORPUS / "tatoeba" / "spa_sentences.tsv.bz2", "rt", encoding="utf-8") as f:
        frases = [x.rstrip("\n").split("\t")[2] for x in f]
    frases = [f for f in dict.fromkeys(frases) if 5 <= len(f.split()) <= 30 and f[0] in "¿¡\"«" or
              5 <= len(f.split()) <= 30 and f[:1].isupper() and f[-1:] in ".!?"]
    return azar.sample(sorted(frases), n)


# --------------------------------------------------------------------------
# Errores: cada función recibe una oración y devuelve (inicio, fin, mal, bien) o None. Las de
# concordancia añaden [zonas donde también vale marcar] y [otras oraciones que serían correctas]
# --------------------------------------------------------------------------
class Fabrica:
    def __init__(self):
        motores = rutas.dir_motores()
        self.orto = CorrectorOrtografico(motores)
        self.orto.cargar("es_MX")
        self.morfo = Morfologia(motores)
        self.nombres = self.orto.nombres_propios()
        self._ar = None

    def rioplatense(self, texto: str) -> bool:
        """¿Usa voseo? («podés», «mirá»): es correcto, pero no en el español de México."""
        if self._ar is None:
            carpeta = rutas.dir_motores() / "diccionarios"
            self._ar = _Hunspell(_Hunspell.carpeta, carpeta / "es_AR.aff", carpeta / "es_AR.dic")
        return any(p[-1] in "áéís" and not self.orto.es_correcta(p) and self._ar.correcta(p)
                   for p in re.findall(r"[^\W\d_]{3,}", texto)) or bool(re.search(r"\b(?:vos|sos)\b", texto, re.I))

    def existe(self, p: str) -> bool:
        return self.orto.es_correcta(p) or self.morfo.conocida(p)

    # ---- ayudas
    @staticmethod
    def comunes(texto, minimo=4):
        """Palabras en minúscula (no nombres propios) con su posición."""
        return [(m.group(), m.start(), m.end()) for m in re.finditer(r"[^\W\d_]+", texto)
                if len(m.group()) >= minimo and m.group().islower()]

    def _cambiar(self, azar, o, variantes, minimo=4, real=False):
        """Cambia una palabra común por una variante que no existe (o que sí, si real)."""
        candidatas = self.comunes(o.texto, minimo)
        azar.shuffle(candidatas)
        for p, a, b in candidatas:
            if not self.existe(p) or p in DOBLE_ACENTUACION:
                continue
            opciones = [v for v in dict.fromkeys(variantes(p)) if v != p and v not in DOBLE_ACENTUACION
                        and self.existe(v) == real]
            if opciones:
                return a, b, azar.choice(opciones), p
        return None

    def _patron(self, azar, o, pares):
        """Aplica una sustitución (expresión regular → texto) sacada de una lista."""
        orden = list(pares)
        azar.shuffle(orden)
        for patron, nuevo in orden:
            m = re.search(patron, o.texto)
            if m:
                g = 1 if m.re.groups else 0
                mal = azar.choice(nuevo) if isinstance(nuevo, (list, tuple)) else nuevo
                bien = m.group(g)
                if bien[:1].isupper():
                    mal = mal[:1].upper() + mal[1:]
                if mal != bien:
                    return m.start(g), m.end(g), mal, bien
        return None

    # ---- ortografía: tecleo
    def letra_omitida(self, z, o):
        return self._cambiar(z, o, lambda p: [p[:i] + p[i + 1:] for i in range(1, len(p))], 5)

    def letra_repetida(self, z, o):
        return self._cambiar(z, o, lambda p: [p[:i] + p[i] + p[i:] for i in range(len(p))], 5)

    def letras_invertidas(self, z, o):
        return self._cambiar(z, o, lambda p: [p[:i] + p[i + 1] + p[i] + p[i + 2:] for i in range(1, len(p) - 1)], 5)

    def tecla_vecina(self, z, o):
        return self._cambiar(z, o, lambda p: [p[:i] + v + p[i + 1:] for i, c in enumerate(p) for v in VECINAS.get(c, "")], 5)

    def tecleo_palabra_real(self, z, o):
        """La errata da otra palabra que existe («casa» → «cama»): solo se ve por el sentido."""
        def v(p):
            yield from (p[:i] + p[i + 1:] for i in range(1, len(p)))
            yield from (p[:i] + x + p[i + 1:] for i, c in enumerate(p) for x in VECINAS.get(c, ""))
        r = self._cambiar(z, o, v, 5, real=True)
        return r if r and self.morfo.frecuencia(r[2]) >= 9 else None

    # ---- ortografía: letras que suenan igual
    @staticmethod
    def _reemplazos(p, pares):
        for a, b in pares:
            i = p.find(a)
            while i >= 0:
                yield p[:i] + b + p[i + len(a):]
                i = p.find(a, i + 1)

    def b_v(self, z, o):
        return self._cambiar(z, o, lambda p: self._reemplazos(p, (("b", "v"), ("v", "b"))))

    def s_c_z(self, z, o):
        def v(p):
            for x in self._reemplazos(p, (("ce", "se"), ("ci", "si"), ("cé", "sé"), ("cí", "sí"), ("z", "s"),
                                          ("se", "ce"), ("si", "ci"), ("ción", "sión"), ("sión", "ción"), ("s", "z"))):
                yield x
        return self._cambiar(z, o, v)

    def h_muda(self, z, o):
        def v(p):
            for i, c in enumerate(p):
                if c == "h" and (i == 0 or p[i - 1] != "c"):
                    yield p[:i] + p[i + 1:]
            if p[0] in "aeiouáéíóú":
                yield "h" + p
        return self._cambiar(z, o, v)

    def ll_y(self, z, o):
        return self._cambiar(z, o, lambda p: self._reemplazos(p, (("ll", "y"), ("ye", "lle"), ("ya", "lla"), ("yo", "llo"))))

    def g_j(self, z, o):
        return self._cambiar(z, o, lambda p: self._reemplazos(p, (("ge", "je"), ("gi", "ji"), ("je", "ge"), ("ji", "gi"))))

    def x_s_cc(self, z, o):
        def v(p):
            yield from self._reemplazos(p, (("ex", "es"), ("xc", "x"), ("cc", "c"), ("xp", "sp")))
            if p.startswith("es"):
                yield "ex" + p[2:]
        return self._cambiar(z, o, v, 5)

    def m_n_r(self, z, o):
        return self._cambiar(z, o, lambda p: self._reemplazos(p, (("mb", "nb"), ("mp", "np"), ("nv", "mv"), ("rr", "r"))))

    def qu_k(self, z, o):
        return self._cambiar(z, o, lambda p: self._reemplazos(p, (("que", "ke"), ("qui", "ki"), ("qué", "ké"), ("qui", "ci"),
                                                                  ("gue", "ge"), ("gui", "gi"))))

    # ---- ortografía: la otra palabra existe
    HOMOFONOS = [(r"\b(tuvo)\b", "tubo"), (r"\b(hecho)\b", "echo"), (r"\b(hechos)\b", "echos"), (r"\b(echar)\b", "hechar"),
                 (r"\b(echó)\b", "hechó"), (r"\b(hola)\b", "ola"), (r"\b(hora)\b", "ora"), (r"\b(horas)\b", "oras"),
                 (r"\b(hasta)\b", "asta"), (r"\b(hacia)\b", "asia"), (r"\b(vaya)\b", ["valla", "baya"]),
                 (r"\b(haya)\b", ["halla", "aya"]), (r"\b(hayan)\b", "hallan"), (r"\b(allá)\b", "haya"),
                 (r"\b(halla)\b", "haya"), (r"\b(vez)\b", "ves"), (r"\b(ves)\b", "vez"), (r"\b(voz)\b", "vos"),
                 (r"\b(cayó)\b", "calló"), (r"\b(calló)\b", "cayó"), (r"\b(tasa)\b", "taza"), (r"\b(tasas)\b", "tazas"),
                 (r"\b(taza)\b", "tasa"), (r"\b(cima)\b", "sima"), (r"\b(siento)\b", "ciento"), (r"\b(cientos)\b", "sientos"),
                 (r"\b(casa)\b", "caza"), (r"\b(casado)\b", "cazado"), (r"\b(casarse)\b", "cazarse"),
                 (r"\b(bienes)\b", "vienes"), (r"\b(vienes)\b", "bienes"), (r"\b(basta)\b", "vasta"), (r"\b(vasto)\b", "basto"),
                 (r"\b(votar)\b", "botar"), (r"\b(votos)\b", "botos"), (r"\b(botar)\b", "votar"), (r"\b(grabar)\b", "gravar"),
                 (r"\b(grabó)\b", "gravó"), (r"\b(grabado)\b", "gravado"), (r"\b(grave)\b", "grabe"),
                 (r"\b(cocinar|coser)\b", "cocer"), (r"\b(cocer)\b", "coser"), (r"\b(revelar)\b", "rebelar"),
                 (r"\b(reveló)\b", "rebeló"), (r"\b(rebelión)\b", "revelión"), (r"\b(habría)\b", "abría"),
                 (r"\b(habrá)\b", "abrá"), (r"\b(hablando)\b", "ablando"), (r"\b(arroyo)\b", "arrollo"),
                 (r"\b(onda)\b", "honda"), (r"\b(ondas)\b", "hondas"), (r"\b(cede)\b", "sede"), (r"\b(sede)\b", "cede"),
                 (r"\b(hay)\b(?! que)", ["ahí", "ay"]), (r"\b(ahí)\b", ["hay", "ay"]), (r"\b(he)\b(?= \w+[aeií]do\b)", "e"),
                 (r"\b(ha)\b(?= \w+[aeií]do\b)", "a"), (r"\b(a)\b(?= (?:ver|hacer|comer|salir|decir|trabajar|jugar)\b)", "ha"),
                 (r"\b(a ver)\b", "haber"), (r"\b(haber)\b", "a ver"), (r"\b(rayo)\b", "rallo"), (r"\b(pollo)\b", "poyo"),
                 (r"\b(consejo)\b", "concejo"), (r"\b(abrazar|abrazó)\b", "abrasó"), (r"\b(errar)\b", "herrar"),
                 (r"\b(baca)\b", "vaca"), (r"\b(vaca)\b", "baca"), (r"\b(vello)\b", "bello"), (r"\b(bello)\b", "vello"),
                 (r"\b(bella)\b", "vella"), (r"\b(varón)\b", "barón"), (r"\b(barón)\b", "varón"), (r"\b(hojear)\b", "ojear"),
                 (r"\b(huso)\b", "uso"), (r"\b(uso)\b", "huso"), (r"\b(cavo|cabo)\b", "cavo"), (r"\b(gira)\b", "jira"),
                 (r"\b(masa)\b", "maza"), (r"\b(abría)\b", "habría"), (r"\b(cesión|sesión)\b", "sección")]

    def homofonos(self, z, o):
        r = self._patron(z, o, self.HOMOFONOS)
        return r if r and self.existe(r[2].split()[-1]) else None

    # ---- tildes
    def tilde_omitida(self, z, o):
        return self._cambiar(z, o, lambda p: [p.translate(SIN_TILDE)], 3)

    def tilde_omitida_palabra_real(self, z, o):
        return self._cambiar(z, o, lambda p: [p.translate(SIN_TILDE)], 2, real=True)

    def tilde_de_mas(self, z, o):
        return self._cambiar(z, o, lambda p: [p[:i] + c.translate(str.maketrans("aeiou", "áéíóú")) + p[i + 1:]
                                              for i, c in enumerate(p) if c in "aeiou" and p == p.translate(SIN_TILDE)], 4)

    def tilde_de_mas_palabra_real(self, z, o):
        return self._cambiar(z, o, lambda p: [p[:i] + c.translate(str.maketrans("aeiou", "áéíóú")) + p[i + 1:]
                                              for i, c in enumerate(p) if c in "aeiou" and p == p.translate(SIN_TILDE)], 2, real=True)

    # ---- palabras con mayúscula: nombres conocidos y la primera de la oración
    def _erratas(self, p):
        """La palabra con una errata común (y que ya no existe)."""
        b = p.lower()
        salida = [b[:i] + b[i + 1:] for i in range(1, len(b))]
        salida += [b[:i] + b[i + 1] + b[i] + b[i + 2:] for i in range(1, len(b) - 1)]
        salida += [b[:i] + v + b[i + 1:] for i, c in enumerate(b) if i for v in VECINAS.get(c, "")]
        salida += list(self._reemplazos(b, (("b", "v"), ("v", "b"), ("s", "c"), ("c", "s"), ("z", "s"), ("ll", "y"), ("g", "j"))))
        return [x for x in ((v[:1].upper() + v[1:]) if p[0].isupper() else v for v in salida)
                if x != p and not self.existe(x) and not self.existe(x.lower())]

    def _nombres_en(self, o, minimo):
        return [m for m in re.finditer(r"(?<=[a-záéíóúñ,] )[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+\b", o.texto)
                if len(m.group()) >= minimo and self.orto.es_correcta(m.group()) and not self.existe(m.group().lower())]

    def nombre_sin_tilde(self, z, o):
        opciones = [m for m in self._nombres_en(o, 4) if m.group() != m.group().translate(SIN_TILDE)
                    and not self.orto.es_correcta(m.group().translate(SIN_TILDE))]
        if not opciones:
            return None
        m = z.choice(opciones)
        return m.start(), m.end(), m.group().translate(SIN_TILDE), m.group()

    def nombre_con_errata(self, z, o):
        opciones = self._nombres_en(o, 5)
        z.shuffle(opciones)
        for m in opciones:
            v = self._erratas(m.group())
            if v:
                return m.start(), m.end(), z.choice(v), m.group()
        return None

    def errata_inicial(self, z, o):
        m = re.match(r"[¿¡\"«—]*([A-ZÁÉÍÓÚÑ][a-záéíóúñü]{3,})\b", o.texto)
        if not m or m.group(1) in self.nombres or not self.existe(m.group(1).lower()):
            return None
        v = self._erratas(m.group(1))
        return (m.start(1), m.end(1), z.choice(v), m.group(1)) if v else None

    # ---- juntas y separadas
    def pegadas(self, z, o):
        fijas = [(r"\b(por favor)\b", "porfavor"), (r"\b(a veces)\b", "aveces"), (r"\b(o sea)\b", "osea"),
                 (r"\b(a lo mejor)\b", "alomejor"), (r"\b(en serio)\b", "enserio"), (r"\b(a pesar)\b", "apesar"),
                 (r"\b(de repente)\b", "derrepente"), (r"\b(sin embargo)\b", "sinembargo"), (r"\b(al menos)\b", "almenos"),
                 (r"\b(sobre todo)\b", "sobretodo"), (r"\b(a través)\b", "através"), (r"\b(por supuesto)\b", "porsupuesto"),
                 (r"\b(así que)\b", "asique"), (r"\b(es que)\b", "esque"), (r"\b(más o menos)\b", "masomenos")]
        r = self._patron(z, o, fijas)
        if r and z.random() < 0.5:
            return r
        pares = [m for m in re.finditer(r"(?<=\s)([a-záéíóúñ]+) ([a-záéíóúñ]{3,})", o.texto)]
        z.shuffle(pares)
        for m in pares:
            junta = m.group(1) + m.group(2)
            if not self.existe(junta):
                return m.start(), m.end(), junta, m.group()
        return r

    def separadas(self, z, o):
        fijas = [(r"\b(también)\b", "tan bien"), (r"\b(tampoco)\b", "tan poco"), (r"\b(además)\b", "a demás"),
                 (r"\b(aunque)\b", "aun que"), (r"\b(alrededor)\b", "al rededor"), (r"\b(apenas)\b", "a penas"),
                 (r"\b(acerca)\b", "a cerca"), (r"\b(conmigo)\b", "con migo"), (r"\b(contigo)\b", "con tigo"),
                 (r"\b(debajo)\b", "de bajo"), (r"\b(dentro)\b", "den tro"), (r"\b(aparte)\b", "a parte")]
        r = self._patron(z, o, fijas)
        if r and z.random() < 0.5:
            return r
        largas = self.comunes(o.texto, 7)
        z.shuffle(largas)
        for p, a, b in largas:
            i = z.randint(2, len(p) - 3)
            if not (self.existe(p[:i]) and self.existe(p[i:])):
                return a, b, p[:i] + " " + p[i:], p
        return r

    def porque_por_que(self, z, o):
        return self._patron(z, o, [(r"(?<=\w )(porque)\b(?!\?)", ["por que", "por qué", "porqué"]),
                                   (r"\b([Pp]or qué)\b", ["porque", "por que", "porqué"])])

    def sino_si_no(self, z, o):
        return self._patron(z, o, [(r"\b(sino)\b", "si no"), (r"\b(si no)\b(?= (?:me|te|se|lo|la|nos|hay|es|tiene|quier|pued|v))", "sino"),
                                   (r"\b(Si no)\b(?=,? \w)", "Sino")])

    # ---- concordancia (con el análisis de UD)
    def _numero(self, forma, clave_numero):
        """El verbo en tercera persona con el otro número."""
        for v in self.morfo.verbos(forma):
            if v.persona == "3" and v.numero != clave_numero:
                nueva = self.morfo.flexionar(v.lema, v.clave[:5] + clave_numero + v.clave[6:])
                if nueva and nueva != forma:
                    return nueva
        return None

    def _sujeto_verbo(self, z, o, lejos):
        por_id = {p.id: p for p in o.palabras}
        opciones = []
        for s in o.palabras:
            if s.rel not in ("nsubj", "nsubj:pass") or s.pos not in ("NOUN", "PROPN") or s.cabeza not in por_id:
                continue
            v = por_id[s.cabeza]
            if v.pos not in ("VERB", "AUX") or v.rasgos.get("VerbForm") != "Fin":
                aux = [p for p in o.palabras if p.cabeza == v.id and p.rel in ("aux", "cop", "aux:pass")
                       and p.rasgos.get("VerbForm") == "Fin"]
                if not aux:
                    continue
                v = aux[0]
            if v.rasgos.get("Person") != "3" or v.a < s.b or any(p.cabeza == s.id and p.rel == "conj" for p in o.palabras):
                continue
            if s.rasgos.get("Number") != v.rasgos.get("Number") or not v.rasgos.get("Number"):
                continue
            distancia = len(re.findall(r"\w+", o.texto[s.b:v.a]))
            if lejos != (distancia >= 3) or re.search(r"[:;()]", o.texto[s.b:v.a]):
                continue
            nueva = self._numero(v.forma.lower(), "P" if v.rasgos["Number"] == "Sing" else "S")
            if nueva and not self._colectivo(s, o):
                opciones.append((v.a, v.b, nueva, v.forma, [(s.a, s.b)], []))
        return z.choice(opciones) if opciones else None

    @staticmethod
    def _colectivo(s, o):
        return s.lema.lower() in {"mayoría", "mitad", "parte", "resto", "grupo", "conjunto", "serie", "total", "número",
                                  "cantidad", "par", "tercio", "porcentaje", "minoría", "multitud", "decena", "docena",
                                  "centenar", "millar", "millón", "causa", "problema"}

    def concordancia_sujeto_cerca(self, z, o):
        return self._sujeto_verbo(z, o, False)

    def concordancia_sujeto_lejos(self, z, o):
        return self._sujeto_verbo(z, o, True)

    DETS = {"el": ("la", "los"), "la": ("el", "las"), "los": ("las", "el"), "las": ("los", "la"), "un": ("una",),
            "una": ("un",), "unos": ("unas",), "unas": ("unos",), "este": ("esta", "estos"), "esta": ("este", "estas"),
            "estos": ("estas", "este"), "estas": ("estos", "esta"), "ese": ("esa",), "esa": ("ese",), "esos": ("esas",),
            "esas": ("esos",), "nuestro": ("nuestra",), "nuestra": ("nuestro",), "su": ("sus",), "sus": ("su",),
            "muchos": ("muchas", "mucho"), "muchas": ("muchos", "mucha"), "otro": ("otra",), "otra": ("otro",)}

    def concordancia_determinante(self, z, o):
        por_id = {p.id: p for p in o.palabras}
        opciones = []
        for d in o.palabras:
            n = por_id.get(d.cabeza)
            if d.rel != "det" or n is None or n.pos != "NOUN" or d.forma.lower() not in self.DETS or d.b - d.a != len(d.forma):
                continue
            generos = {g for g, _ in self.morfo.sustantivo(n.forma)}
            if len(generos) != 1 or "C" in generos or n.id - d.id > 2:
                continue
            mal = z.choice(self.DETS[d.forma.lower()])
            mal = mal.capitalize() if d.forma[0].isupper() else mal
            otras = []
            if self._numero_det(mal.lower()) != self._numero_det(d.forma.lower()):
                # «los perro» también se arregla con «los perros»
                genero = next(iter(generos))
                otro = self.plural(n.forma) if self._numero_det(mal.lower()) == "P" else self.singular(n.forma, genero)
                if otro:
                    otras.append(o.texto[:d.a] + mal + o.texto[d.b:n.a] + otro + o.texto[n.b:])
            opciones.append((d.a, d.b, mal, d.forma, [(n.a, n.b)], otras))
        return z.choice(opciones) if opciones else None

    @staticmethod
    def _numero_det(d):
        return "P" if d.endswith("s") else "S"

    def plural(self, n):
        for f in ((n + "s",) if n[-1] in "aeiouáéó" else (n + "es", n[:-1] + "ces")):
            f = f if f in self._nombres_lexico(f) else f.translate(SIN_TILDE)
            if any(num == "P" for _, num in self.morfo.sustantivo(f)):
                return f
        return None

    def singular(self, n, genero):
        for f in (n[:-1], n[:-2], n[:-3] + "z"):
            if n.endswith("s") and (genero, "S") in self.morfo.sustantivo(f):
                return f
        return None

    def _nombres_lexico(self, f):
        return {f} if self.morfo.conocida(f) else set()

    def _otro_adjetivo(self, z, a):
        lecturas = [x for x in self.morfo.adjetivo(a.forma.lower()) if x[0] in "MF" and x[1] in "SP"]
        if not lecturas:
            return None
        g, n, lema = lecturas[0]
        cambios = [("F" if g == "M" else "M", n), (g, "P" if n == "S" else "S")]
        z.shuffle(cambios)
        for g2, n2 in cambios:
            forma = self.morfo.flexionar(lema, ("P" if lema.startswith("P:") else "A") + g2 + n2)
            if forma and forma != a.forma.lower():
                return forma
        return None

    def concordancia_adjetivo(self, z, o):
        por_id = {p.id: p for p in o.palabras}
        opciones = []
        for a in o.palabras:
            n = por_id.get(a.cabeza)
            if a.rel != "amod" or a.pos != "ADJ" or n is None or n.pos != "NOUN" or not a.forma.islower():
                continue
            if a.rasgos.get("Number") != n.rasgos.get("Number") or abs(a.id - n.id) > 2:
                continue
            forma = self._otro_adjetivo(z, a)
            if forma:
                opciones.append((a.a, a.b, forma, a.forma, [(n.a, n.b)], []))
        return z.choice(opciones) if opciones else None

    def concordancia_atributo(self, z, o):
        por_id = {p.id: p for p in o.palabras}
        opciones = []
        for a in o.palabras:
            if a.pos != "ADJ" or not a.forma.islower() or not any(p.cabeza == a.id and p.rel == "cop" for p in o.palabras):
                continue
            s = next((p for p in o.palabras if p.cabeza == a.id and p.rel == "nsubj" and p.pos == "NOUN" and p.b < a.a), None)
            if s is None or s.rasgos.get("Number") != a.rasgos.get("Number") or por_id.get(a.cabeza) is s:
                continue
            forma = self._otro_adjetivo(z, a)
            if forma:
                opciones.append((a.a, a.b, forma, a.forma, [(s.a, s.b)], []))
        return z.choice(opciones) if opciones else None

    # ---- verbos
    CONJUGACION = [(r"\b(puesto)\b", "ponido"), (r"\b(roto)\b", "rompido"), (r"\b(escrito)\b", "escribido"),
                   (r"\b(abierto)\b", "abrido"), (r"\b(vuelto)\b", "volvido"), (r"\b(muerto)\b", "morido"),
                   (r"\b(resuelto)\b", "resolvido"), (r"\b(cubierto)\b", "cubrido"), (r"\b(descubierto)\b", "descubrido"),
                   (r"\b(anduvo)\b", "andó"), (r"\b(anduve)\b", "andé"), (r"\b(condujo)\b", "conducio"), (r"\b(condujo)\b", "condució"),
                   (r"\b(produjo)\b", "produció"), (r"\b(produjeron)\b", "producieron"), (r"\b(tradujo)\b", "tradució"),
                   (r"\b(redujo)\b", "redució"), (r"\b(redujeron)\b", "reducieron"), (r"\b(introdujo)\b", "introdució"),
                   (r"\b(trajeron)\b", "trajieron"), (r"\b(dijeron)\b", "dijieron"), (r"\b(satisfizo)\b", "satisfació"),
                   (r"\b(haya)\b(?= \w+[aeií]do\b)", "haiga"), (r"\b(\w{2,}[ai]ste)\b", None), (r"\b(quepa)\b", "caba"),
                   (r"\b(cupo)\b", "cabió"), (r"\b(tuvieron)\b", "tenieron"), (r"\b(quisieron)\b", "querieron"),
                   (r"\b(supieron)\b", "sabieron"), (r"\b(pudieron)\b", "podieron"), (r"\b(vinieron)\b", "venieron"),
                   (r"\b(hicieron)\b", "hacieron"), (r"\b(siguió)\b", "seguió"), (r"\b(pidió)\b", "pedió"),
                   (r"\b(murió)\b", "morió"), (r"\b(durmió)\b", "dormió"), (r"\b(sintió)\b", "sentió"),
                   (r"\b(prefirió)\b", "preferió"), (r"\b(consiguió)\b", "conseguió"), (r"\b(muestra)\b", "mostra"),
                   (r"\b(cuenta)\b", "conta"), (r"\b(encuentra)\b", "encontra"), (r"\b(comienza)\b", "comenza"),
                   (r"\b(tenido)\b", "tuvido"), (r"\b(conozco)\b", "conoco"), (r"\b(parezco)\b", "pareco")]

    def conjugacion(self, z, o):
        orden = list(self.CONJUGACION)
        z.shuffle(orden)
        for patron, nuevo in orden:
            m = re.search(patron, o.texto)
            if m and nuevo:
                return m.start(1), m.end(1), nuevo, m.group(1)
            if m and any(v.persona == "2" for v in self.morfo.verbos(m.group(1))):
                return m.start(1), m.end(1), m.group(1) + "s", m.group(1)          # «dijiste» → «dijistes»
        return None

    PIDE_SUBJUNTIVO = (r"(?:quier\w+|esper\w+|dese\w+|dud\w+|prefier\w+|necesit\w+|permit\w+|pid\w+|para|antes de|sin|"
                       r"con tal de|a fin de|ojalá|(?:es|era|sería) (?:necesario|posible|importante|probable|mejor|raro)|"
                       r"no cre\w+|no piens\w+|evit\w+|hac\w+|dej\w+) que (?:\w+ ){0,2}?")

    def modo_verbal(self, z, o):
        """Indicativo donde va subjuntivo: «quiero que vienes», «si tendría dinero»."""
        opciones = []
        for m in re.finditer(r"[^\W\d_]+", o.texto):
            p = m.group()
            verbos = [v for v in self.morfo.verbos(p) if v.persona == "3" and p.islower()]
            if not verbos or any(v.clave[2] == "I" for v in verbos):
                continue
            antes = o.texto[max(0, m.start() - 60):m.start()].lower()
            for v in verbos:
                if v.clave[2:4] == "SP" and re.search(r"\b" + self.PIDE_SUBJUNTIVO + r"$", antes):
                    f = self.morfo.flexionar(v.lema, "VMIP3" + v.numero + "0") or \
                        self.morfo.flexionar(v.lema, v.clave[:2] + "IP3" + v.numero + "0")
                elif v.clave[2:4] == "SI" and re.search(r"\bsi (?:\w+ ){0,2}?$", antes):
                    f = self.morfo.flexionar(v.lema, v.clave[:2] + "IC3" + v.numero + "0")
                else:
                    continue
                if f and f != p:
                    opciones.append((m.start(), m.end(), f, p))
                    break
        return z.choice(opciones) if opciones else None

    def haber_impersonal(self, z, o):
        return self._patron(z, o, [(r"\b(había)\b(?= (?:muchos|muchas|varios|varias|dos|tres|cuatro|unos|unas|algunos|algunas|pocos|pocas|otros|otras|\d+) )", "habían"),
                                   (r"\b(hubo)\b(?= (?:\w+s) )", "hubieron"), (r"\b(habrá)\b(?= (?:\w+s) )", "habrán"),
                                   (r"\b(Hubo)\b(?= (?:\w+s) )", "Hubieron"), (r"\b(Había)\b(?= (?:\w+s) )", "Habían")])

    # ---- preposiciones y «que»
    REGIMEN = [(r"\bconsist\w+ (en)\b", ["de", "con"]), (r"\binsist\w+ (en)\b", ["a", "con", "de"]),
               (r"\bdepend\w+ (de|del)\b", ["en", "a"]), (r"\bs[eo]ñ\w+ (con)\b", ["de", "a"]),
               (r"\benamor\w+ (de)\b", ["con", "a"]), (r"\bcas(?:ó|arse|ado|ada|aron) (con)\b", ["a", "de"]),
               (r"\bconf[ií]\w+ (en)\b", ["a", "de"]), (r"\bbas(?:a|ada|ado|aba|an|arse|ó) (en)\b", ["a", "de"]),
               (r"\brenunci\w+ (a)\b", ["de", "en"]), (r"\bacostumbr\w+ (a)\b", ["de", "en"]),
               (r"\bdedic\w+ (a)\b", ["en", "de"]), (r"\bconvirti\w+ (en)\b", ["a", "de"]),
               (r"\bcapaz (de)\b", ["a", "en", "para"]), (r"\bparticip\w+ (en)\b", ["a", "de"]),
               (r"\binteresad\w+ (en)\b", ["a", "de"]), (r"\bgracias (a)\b", ["de"]), (r"\bfrente (a)\b", ["de", "con"]),
               (r"\bdebido (a|al)\b", ["de", "por"]), (r"\bjunto (a|con)\b", ["de", "en"]), (r"\bempez\w+ (a)\b", ["de", "en"]),
               (r"\bcomenz\w+ (a)\b", ["de", "en"]), (r"\bacab(?:a|o|ó|aba|an) (de)\b", ["a"]), (r"\btrata (de)\b", ["a", "en"]),
               (r"\bdej(?:ó|a|ar|o|aron) (de)\b(?= \w+r\b)", ["a", "en"]), (r"\bobjetiv\w+ (de)\b", ["a", "en"])]

    def preposicion(self, z, o):
        return self._patron(z, o, self.REGIMEN)

    def falta_preposicion(self, z, o):
        """«voy comprar», «acabo llegar», «empezó llover»."""
        m = re.search(r"\b(?:v[oa]y?|vas|vamos|van|iba|iban|empez\w+|comenz\w+|volvi\w+|ayud\w+|aprend\w+|acab(?:o|a|ó)|"
                      r"trat\w+|dej(?:ó|a|ar)) (a |de )(?=\w+(?:ar|er|ir)(?:l[oae]s?|se|me|te|nos)?\b)", o.texto)
        return (m.start(1), m.end(1), "", m.group(1)) if m else None

    def queismo(self, z, o):
        m = re.search(r"\b(?:cuenta|pesar|caso|hecho|segur[oa]s?|convencid[oa]s?|posibilidad|duda|miedo|esperanza|acuerd\w+|"
                      r"sensación|ganas|alegr\w+|probabilidad|condición) (de )que\b", o.texto)
        return (m.start(1), m.end(1), "", "de ") if m else None

    def dequeismo(self, z, o):
        m = re.search(r"\b(?:cre\w{1,4}|piens\w+|dij\w+|dic\w+|afirm\w+|consider\w+|esper\w+|parec\w+|result\w+|supon\w+|"
                      r"posible|probable|asegur\w+|sab\w{1,4}|opin\w+|necesario|declar\w+|indic\w+|sostien\w+|señal\w+) ()que\b", o.texto)
        return (m.start(1), m.start(1), "de ", "") if m else None

    def palabra_omitida(self, z, o):
        opciones = [m for m in re.finditer(r"(?<= )(el|la|los|las|de|un|una|en|que|con) (?=[a-záéíóúñ]{3,})", o.texto)]
        if not opciones:
            return None
        m = z.choice(opciones)
        return m.start(), m.end(), "", m.group()

    def palabra_repetida(self, z, o):
        opciones = [m for m in re.finditer(r"(?<= )([a-záéíóúñ]+) (?=\w)", o.texto)]
        if not opciones:
            return None
        m = z.choice(opciones)
        return m.end(), m.end(), m.group(), ""

    # ---- puntuación
    def coma_antes_de_pero(self, z, o):
        return self._patron(z, o, [(r"(?<=\w)(,)(?= (?:pero|aunque|sino que|así que) )", "")]) if re.search(
            r"\w, (?:pero|aunque|sino que|así que) ", o.texto) else None

    def coma_tras_conector(self, z, o):
        m = re.search(r"^(?:Sin embargo|Además|Por lo tanto|En cambio|Es decir|Por ejemplo|Por otro lado|Por otra parte|"
                      r"No obstante|Finalmente|Así pues|De hecho|En realidad|Por último|Asimismo|Actualmente|Posteriormente|"
                      r"Mientras tanto|En conclusión|Por supuesto|Bueno|Claro)(,)(?= )", o.texto)
        return (m.start(1), m.end(1), "", ",") if m else None

    def coma_vocativo(self, z, o):
        m = re.search(r"(?<=[a-záéíóúñ])(,)(?= (?:Tom|María|Mary|Juan|Ana|señor|señora|amigo|amiga|hijo|hija|mamá|papá|doctor|chicos|muchachos)[.!?]$)", o.texto)
        m = m or re.search(r"^[¡¿]?(?:Hola|Gracias|Adiós|Perdón|Oye|Tom|María|Señor|Mamá|Papá)(,)(?= )", o.texto)
        return (m.start(1), m.end(1), "", ",") if m else None

    def coma_sujeto_verbo(self, z, o):
        """Una coma entre el sujeto y su verbo: «Los estudiantes de física, realizan…»."""
        por_id = {p.id: p for p in o.palabras}
        for s in o.palabras:
            v = por_id.get(s.cabeza)
            if s.rel != "nsubj" or s.pos != "NOUN" or v is None or v.pos != "VERB" or v.a <= s.b:
                continue
            tramo = o.texto[s.b:v.a]
            if "," in tramo or len(tramo.split()) > 6:
                continue
            previa = max((p for p in o.palabras if p.b <= v.a), key=lambda p: p.b, default=None)
            while previa and previa.cabeza == v.id and previa.pos in ("PRON", "ADV", "AUX", "PART"):
                previa = max((p for p in o.palabras if p.b <= previa.a), key=lambda p: p.b, default=None)
            if previa and previa.b >= s.b:
                return previa.b, previa.b, ",", ""
        return None

    def coma_enumeracion(self, z, o):
        m = re.search(r"\b[a-záéíóúñ]+(,) [a-záéíóúñ]+(?:, [a-záéíóúñ]+)* [ye] [a-záéíóúñ]+\b", o.texto)
        return (m.start(1), m.end(1), "", ",") if m else None

    def signo_apertura(self, z, o):
        m = re.match(r"([¿¡])", o.texto)
        return (0, 1, "", m.group(1)) if m and o.texto[-1] in "?!" else None

    def signo_cierre(self, z, o):
        return (len(o.texto) - 1, len(o.texto), ".", o.texto[-1]) if o.texto[0] in "¿¡" and o.texto[-1] in "?!" else None

    def espacio_antes_de_coma(self, z, o):
        m = re.search(r"(?<=\w)(?=, \w)", o.texto)
        return (m.start(), m.start(), " ", "") if m else None

    def falta_espacio(self, z, o):
        m = re.search(r"(?<=[a-záéíóúñ],)( )(?=[a-záéíóúñ])", o.texto)
        return (m.start(1), m.end(1), "", " ") if m else None

    def espacio_doble(self, z, o):
        huecos = [m.start() for m in re.finditer(r"(?<=\w) (?=\w)", o.texto)]
        i = z.choice(huecos) if huecos else None
        return (i, i, " ", "") if i is not None else None

    # ---- mayúsculas
    def minuscula_inicial(self, z, o):
        m = re.match(r"[¿¡\"«]*([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)\b", o.texto)
        if not m or m.group(1) in self.nombres or not self.existe(m.group(1).lower()):
            return None
        return m.start(1), m.end(1), m.group(1).lower(), m.group(1)

    def nombre_en_minuscula(self, z, o):
        opciones = [m for m in re.finditer(r"(?<=[a-záéíóúñ,] )([A-ZÁÉÍÓÚÑ][a-záéíóúñ]{3,})\b", o.texto)
                    if m.group(1) in self.nombres and not self.existe(m.group(1).lower())]
        if not opciones:
            return None
        m = z.choice(opciones)
        return m.start(1), m.end(1), m.group(1).lower(), m.group(1)

    def mayuscula_de_mas(self, z, o):
        dias = re.search(r"(?<= )(lunes|martes|miércoles|jueves|viernes|sábado|domingo|enero|febrero|marzo|abril|mayo|junio|"
                         r"julio|agosto|septiembre|octubre|noviembre|diciembre|español|inglés|francés|mexicano|mexicana)\b", o.texto)
        if dias and z.random() < 0.6:
            return dias.start(1), dias.end(1), dias.group(1).capitalize(), dias.group(1)
        opciones = [(p, a, b) for p, a, b in self.comunes(o.texto, 4) if a > 0 and self.morfo.sustantivo(p)
                    and p.capitalize() not in self.nombres and o.texto[a - 1] == " "]
        if not opciones:
            return None
        p, a, b = z.choice(opciones)
        return a, b, p.capitalize(), p


# tipo: (categoría, dificultad, ¿necesita el análisis de UD?)
TIPOS = {
    "letra_omitida": ("Ortografía", "fácil", False), "letra_repetida": ("Ortografía", "fácil", False),
    "letras_invertidas": ("Ortografía", "fácil", False), "tecla_vecina": ("Ortografía", "fácil", False),
    "b_v": ("Ortografía", "fácil", False), "s_c_z": ("Ortografía", "fácil", False), "h_muda": ("Ortografía", "fácil", False),
    "ll_y": ("Ortografía", "fácil", False), "g_j": ("Ortografía", "fácil", False), "x_s_cc": ("Ortografía", "fácil", False),
    "m_n_r": ("Ortografía", "fácil", False), "qu_k": ("Ortografía", "fácil", False),
    "nombre_con_errata": ("Ortografía", "media", False), "errata_inicial": ("Ortografía", "media", False),
    "nombre_sin_tilde": ("Acentuación", "media", False),
    "pegadas": ("Ortografía", "media", False), "separadas": ("Ortografía", "media", False),
    "tilde_omitida": ("Acentuación", "fácil", False), "tilde_de_mas": ("Acentuación", "fácil", False),
    "tilde_omitida_palabra_real": ("Acentuación", "difícil", False),
    "tilde_de_mas_palabra_real": ("Acentuación", "difícil", False),
    "homofonos": ("Contexto", "difícil", False), "porque_por_que": ("Contexto", "difícil", False),
    "sino_si_no": ("Contexto", "difícil", False), "tecleo_palabra_real": ("Contexto", "muy difícil", False),
    "concordancia_determinante": ("Concordancia", "media", True), "concordancia_adjetivo": ("Concordancia", "media", True),
    "concordancia_atributo": ("Concordancia", "difícil", True), "concordancia_sujeto_cerca": ("Concordancia", "media", True),
    "concordancia_sujeto_lejos": ("Concordancia", "muy difícil", True),
    "conjugacion": ("Verbos", "media", False), "modo_verbal": ("Verbos", "difícil", False),
    "haber_impersonal": ("Verbos", "media", False),
    "preposicion": ("Sintaxis", "difícil", False), "falta_preposicion": ("Sintaxis", "media", False),
    "queismo": ("Sintaxis", "media", False), "dequeismo": ("Sintaxis", "media", False),
    "palabra_omitida": ("Sintaxis", "muy difícil", False), "palabra_repetida": ("Sintaxis", "fácil", False),
    "coma_antes_de_pero": ("Puntuación", "media", False), "coma_tras_conector": ("Puntuación", "media", False),
    "coma_vocativo": ("Puntuación", "difícil", False), "coma_sujeto_verbo": ("Puntuación", "difícil", True),
    "coma_enumeracion": ("Puntuación", "difícil", False), "signo_apertura": ("Puntuación", "fácil", False),
    "signo_cierre": ("Puntuación", "media", False), "espacio_antes_de_coma": ("Puntuación", "fácil", False),
    "falta_espacio": ("Puntuación", "fácil", False), "espacio_doble": ("Puntuación", "fácil", False),
    "minuscula_inicial": ("Mayúsculas", "media", False), "nombre_en_minuscula": ("Mayúsculas", "fácil", False),
    "mayuscula_de_mas": ("Mayúsculas", "difícil", False),
}


def fabricar_errores(fabrica: Fabrica, oraciones: list[Oracion], semilla: str, reserva=(), reserva_ud=()) -> list[dict]:
    con_ud = [o for o in oraciones if o.palabras]
    salida = []
    for tipo, (categoria, dificultad, necesita_ud) in TIPOS.items():
        azar = random.Random(f"{SEMILLA}-{semilla}-{tipo}")
        fuente = list(con_ud if necesita_ud else oraciones)
        azar.shuffle(fuente)
        funcion, hechos = getattr(fabrica, tipo), 0
        for o in itertools.chain(fuente, reserva_ud if necesita_ud else reserva):
            r = funcion(azar, o)
            if r is None:
                continue
            a, b, mal, bien = r[:4]
            texto = o.texto[:a] + mal + o.texto[b:]
            if texto == o.texto:
                continue
            corre = len(mal) - (b - a)                       # cuánto se movió lo que va detrás del error
            zonas = [[x + corre, y + corre] if x >= b else [x, y] for x, y in (r[4] if len(r) > 4 else ())]
            if tipo == "signo_apertura":
                zonas.append([len(texto) - 1, len(texto)])   # marcar el «?» del final también vale
            elif tipo == "signo_cierre":
                zonas.append([0, 1])
            salida.append({"id": f"{tipo}-{hechos}", "tipo": tipo, "categoria": categoria, "dificultad": dificultad,
                           "fuente": o.fuente, "texto": texto, "correcto": o.texto,
                           "inicio": a, "fin": a + len(mal), "mal": mal, "bien": bien,
                           "zonas": zonas, "otras": r[5] if len(r) > 5 else []})
            hechos += 1
            if hechos >= POR_TIPO:
                break
    return salida


# --------------------------------------------------------------------------
# Errores reales corregidos por personas
# --------------------------------------------------------------------------
_FICHA = re.compile(r"\w+|[^\w\s]")


def cambios(antes: str, despues: str) -> list[tuple[int, int, str]]:
    """(inicio, fin, texto nuevo) de cada cambio entre dos versiones, por palabras."""
    fa = [(m.group(), m.start(), m.end()) for m in _FICHA.finditer(antes)]
    fb = [(m.group(), m.start(), m.end()) for m in _FICHA.finditer(despues)]
    salida = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [x[0] for x in fa], [x[0] for x in fb], autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "replace" and i2 - i1 == j2 - j1:           # palabra por palabra
            salida += [(x[1], x[2], y[0]) for x, y in zip(fa[i1:i2], fb[j1:j2])]
            continue
        a = fa[i1][1] if i1 < len(fa) else len(antes)
        b = fa[i2 - 1][2] if i2 > i1 else a
        nuevo = despues[fb[j1][1]:fb[j2 - 1][2]] if j2 > j1 else ""
        salida.append((a, b, nuevo))
    return salida


def leer_cows() -> list[dict]:
    csv.field_size_limit(10 ** 9)
    salida, vistos = [], set()
    for ruta in sorted((CORPUS / "cows").glob("*.csv")):
        with open(ruta, encoding="utf-8-sig", newline="") as f:
            for x in csv.DictReader(f):
                curso = (x.get("course") or "").upper().replace("SPA ", "").strip()
                texto = (x.get("essay") or "").strip()
                refs = [r.strip() for r in (x.get("corrected1") or "", x.get("corrected2") or "") if r.strip()]
                m = re.match(r"(\d+)", curso)
                nivel = int(m.group(1)) if m else 0
                if not refs or not 40 <= len(texto.split()) <= 700 or nivel < 21 or texto in vistos or "*" in texto[:200]:
                    continue
                vistos.add(texto)
                grupo = "herencia" if 31 <= nivel <= 33 else "aprendiz avanzado"
                parecido = difflib.SequenceMatcher(None, texto.split(), refs[0].split(), autojunk=False).ratio()
                if parecido < 0.75:
                    continue                                 # reescrita entera, no corregida
                salida.append({"grupo": grupo, "texto": re.sub(r"[ \t]+", " ", texto),
                               "referencias": [re.sub(r"[ \t]+", " ", r) for r in refs]})
    return salida


def leer_ediciones() -> list[dict]:
    """Líneas de Wikipedia antes y después de una edición que dice corregir ortografía, si el
    cambio es pequeño (de una a cuatro palabras) y no toca enlaces ni plantillas."""
    salida, vistos = [], set()

    def limpiar(t):
        t = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<ref.*$|\{\{[^{}]*\}\}|<!--.*?-->|<[^>]+>", "", t)
        t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)
        t = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", t).replace("'''", "").replace("''", "")
        return " ".join(re.sub(r"^[*#:;]+\s*", "", t).split())
    for ed in _leer_json("ediciones_ortografia.json"):
        for antes, despues in ed["pares"]:
            a, d = limpiar(antes), limpiar(despues)
            if a == d or a in vistos or not 8 <= len(a.split()) <= 260 or re.search(r"[{}\[\]|=]|https?:", a + d):
                continue
            c = cambios(a, d)
            if 1 <= len(c) <= 6 and all(len(x[2].split()) <= 4 and len(a[x[0]:x[1]].split()) <= 4 for x in c):
                vistos.add(a)
                salida.append({"grupo": "wikipedia", "texto": a, "referencias": [d]})
    return salida


# --------------------------------------------------------------------------
def escribir(nombre: str, filas: list[dict]):
    BANCO.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(BANCO / f"{nombre}.jsonl.gz", "wb", mtime=0) as f:
        for fila in filas:
            f.write((json.dumps(fila, ensure_ascii=False) + "\n").encode("utf-8"))


def leer(nombre: str) -> list[dict]:
    with gzip.open(BANCO / f"{nombre}.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def segunda_muestra(fabrica, azar, arts, reserva, cows):
    """«desarrollo2»: más material para ajustar, con textos que no están en ninguna de las dos mitades (de
    Wikipedia, otros párrafos de los artículos de «desarrollo»). Sirve para ver si las reglas cubren
    más que las palabras de «desarrollo», sin mirar «prueba»."""
    ya = {x["texto"] for x in leer("correctos_desarrollo")}
    correctos = [{"fuente": "frases cotidianas", "texto": f} for f in reserva[0::2][:4000] if f not in ya]
    for titulo, parrafos in arts[0::2]:
        otros = [p for p in parrafos if p not in ya]
        correctos += [{"fuente": "Wikipedia", "texto": p} for p in azar(f"{titulo}-2").sample(otros, min(8, len(otros)))]
    for novela, n in (("pg15725", 420), ("pg49836", 140), ("pg17340", 140)):
        p = [x for x in leer_novela(CORPUS / "gutenberg" / f"{novela}.txt") if x not in ya]
        correctos += [{"fuente": "novela", "texto": x} for x in azar(f"{novela}-2").sample(p, min(n, len(p)))]
    escribir("correctos_desarrollo2", correctos)
    ud = CORPUS / "ud"
    base = [o for o in leer_ud(ud / "es_ancora-ud-dev.conllu", "prensa") if bien_puntuada(o.texto)]
    for x in correctos:
        base += [Oracion(s, x["fuente"]) for s in re.split(r"(?<=[a-záéíóúñ)]\.) (?=[A-ZÁÉÍÓÚÑ])", x["texto"])
                 if bien_puntuada(s)]
    errores = fabricar_errores(fabrica, base, "desarrollo2", [Oracion(f, "frases cotidianas") for f in reserva[0::2][4000:]],
                               [o for o in leer_ud(ud / "es_gsd-ud-dev.conllu", "web") if bien_puntuada(o.texto)])
    escribir("errores_desarrollo2", errores)
    reales = [x for x in cows if x["grupo"] != "herencia"][0::2][130:330]
    escribir("reales_desarrollo2", reales)
    print(f"desarrollo2: {len(correctos)} textos correctos, {sum(len(x['texto'].split()) for x in correctos)} palabras; "
          f"{len(errores)} errores fabricados; {len(reales)} textos con errores reales")


def main():
    def azar(nombre):                                        # cada fuente, con su propia semilla
        return random.Random(f"{SEMILLA}-{nombre}")
    ud, sg = CORPUS / "ud", CORPUS / "gutenberg"
    fabrica = Fabrica()
    arts = leer_wikipedia()
    azar("wikipedia").shuffle(arts)
    frases = [f for f in leer_tatoeba(azar("tatoeba"), 110_000) if not fabrica.rioplatense(f)]
    frases, reserva = frases[:6000], frases[6000:]           # la reserva completa los errores poco comunes
    cows = leer_cows()
    azar("cows").shuffle(cows)
    if "--segunda-muestra" in sys.argv:
        return segunda_muestra(fabrica, azar, arts, reserva, cows)
    herencia = [x for x in cows if x["grupo"] == "herencia"]
    otros = [x for x in cows if x["grupo"] != "herencia"]
    ediciones = leer_ediciones()
    azar("ediciones").shuffle(ediciones)
    for mitad, n, archivo, web, novelas in (
            ("desarrollo", 0, "es_ancora-ud-dev", "es_gsd-ud-dev", ["pg49836", "pg17340"]),
            ("prueba", 1, "es_ancora-ud-test", "es_gsd-ud-test", ["pg13507"])):
        prensa = [o for o in leer_ud(ud / f"{archivo}.conllu", "prensa") if bien_puntuada(o.texto)]
        # GSD son reseñas y blogs con faltas de verdad: no sirve como texto correcto, solo de reserva
        reserva_ud = [o for o in leer_ud(ud / f"{web}.conllu", "web") if bien_puntuada(o.texto)]
        articulos, mias = arts[n::2], frases[n::2]
        correctos = [{"fuente": "prensa", "texto": o.texto} for o in prensa]
        correctos += [{"fuente": "frases cotidianas", "texto": f} for f in mias]
        for titulo, parrafos in articulos:
            elegidos = azar(titulo).sample(parrafos, min(6, len(parrafos)))
            correctos += [{"fuente": "Wikipedia", "texto": p} for p in elegidos]
        for novela in novelas:
            p = leer_novela(sg / f"{novela}.txt")
            correctos += [{"fuente": "novela", "texto": x}
                          for x in azar(novela).sample(p, min(520 // len(novelas), len(p)))]
        escribir(f"correctos_{mitad}", correctos)
        base = prensa + [Oracion(f, "frases cotidianas") for f in mias]
        for _, parrafos in articulos:
            for p in parrafos:
                base += [Oracion(s, "Wikipedia") for s in re.split(r"(?<=[a-záéíóúñ)]\.) (?=[A-ZÁÉÍÓÚÑ])", p)
                         if bien_puntuada(s)]
        errores = fabricar_errores(fabrica, base, mitad, [Oracion(f, "frases cotidianas") for f in reserva[n::2]],
                                   reserva_ud)
        escribir(f"errores_{mitad}", errores)
        reales = herencia[n::2] + otros[n::2][:130] + ediciones[n::2]
        escribir(f"reales_{mitad}", reales)
        palabras = Counter()
        for x in correctos:
            palabras[x["fuente"]] += len(x["texto"].split())
        print(f"{mitad}: {len(correctos)} textos correctos, {sum(palabras.values())} palabras {dict(palabras)}")
        print(f"    {len(errores)} errores fabricados; con menos de {POR_TIPO}:",
              {t: c for t in TIPOS if (c := sum(e['tipo'] == t for e in errores)) < POR_TIPO})
        print(f"    {len(reales)} textos con errores reales {dict(Counter(x['grupo'] for x in reales))}")


if __name__ == "__main__":
    main()
