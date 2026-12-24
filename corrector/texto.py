"""Utilidades de texto en español: posiciones UTF-16, palabras, oraciones y sílabas."""
import bisect
import re

# --------------------------------------------------------------------------
# Posiciones: Python cuenta puntos de código; Qt y Java (LanguageTool) cuentan
# unidades UTF-16. Solo difieren si hay caracteres fuera del plano básico (emojis).
# --------------------------------------------------------------------------
_RE_ASTRAL = re.compile("[\U00010000-\U0010FFFF]")


def largo_utf16(texto: str) -> int:
    return len(texto) + len(_RE_ASTRAL.findall(texto))


class MapaUTF16:
    """Convierte índices de Python a UTF-16 y al revés para un texto dado."""

    __slots__ = ("simple", "_a16")

    def __init__(self, texto: str):
        self.simple = _RE_ASTRAL.search(texto) is None
        self._a16 = None
        if not self.simple:
            acumulado = 0
            a16 = []
            for ch in texto:
                a16.append(acumulado)
                acumulado += 2 if ord(ch) > 0xFFFF else 1
            a16.append(acumulado)
            self._a16 = a16

    def a_utf16(self, i: int) -> int:
        return i if self.simple else self._a16[i]

    def a_py(self, j: int) -> int:
        return j if self.simple else bisect.bisect_left(self._a16, j)


# --------------------------------------------------------------------------
# Caracteres invisibles
# --------------------------------------------------------------------------
# Espacios de ancho cero, guiones opcionales y marcas de dirección: llegan al copiar de páginas web
# y archivos PDF, no se ven y parten palabras y oraciones para cualquier regla
_RE_INVISIBLES = re.compile("[\u200b-\u200f\u2060\ufeff\u00ad]")


class SinInvisibles:
    """Un párrafo sin caracteres invisibles, y cómo llevar las posiciones de vuelta al original."""

    __slots__ = ("original", "texto", "_limites", "_mapa")

    def __init__(self, original: str):
        self.original = original
        self.texto = original
        if _RE_INVISIBLES.search(original) is None:
            return
        self.texto = _RE_INVISIBLES.sub("", original)
        self._limites = []           # unidad UTF-16 del original donde está cada unidad del texto limpio
        i = 0
        for c in original:
            largo = 2 if ord(c) > 0xFFFF else 1
            if not _RE_INVISIBLES.match(c):
                self._limites += range(i, i + largo)
            i += largo
        self._limites.append(i)
        self._mapa = MapaUTF16(original)

    def devolver(self, hallazgos: list) -> list:
        """Pasa los hallazgos del texto limpio a posiciones del original."""
        if self.texto is not self.original:
            for h in hallazgos:
                a, b = self._limites[h.inicio], self._limites[h.fin - 1] + 1
                h.inicio, h.largo = a, b - a
                h.texto = self.original[self._mapa.a_py(a):self._mapa.a_py(b)]
        return hallazgos


# --------------------------------------------------------------------------
# Palabras
# --------------------------------------------------------------------------
RE_TOKEN = re.compile(r"\w+(?:['’\-]\w+)*")
RE_SOLO_LETRAS = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*")

# Lo que nunca se revisa: direcciones web, correos, menciones, rutas, dominios. Los «++» y lo que se mira
# antes de cada trozo evitan que un texto con miles de letras o puntos seguidos tarde minutos
RE_NO_REVISAR = re.compile(
    r"(?:https?://|ftp://|www\.)\S+"
    r"|(?<![\w.+\-])[\w.+\-]++@[\w\-]+(?:\.[\w\-]+)+"
    r"|(?<!\w)[@#][\w\-]+"
    r"|\b[A-Za-z]:\\\S*"
    r"|(?<![\w\-])[\w\-]++(?:\.[\w\-]++){0,8}\.(?:com|org|net|edu|gob|gov|mx|es|ar|co|cl|pe|io|ai|app|dev|info)\b",
    re.IGNORECASE,
)


LETRAS_MAXIMO = 60                 # más larga no es una palabra: es un código, una clave o una risa sin fin
_RE_ENORME = re.compile(rf"(?<!\w)\w{{{LETRAS_MAXIMO + 1},}}+")


def enmascarar(texto: str) -> str:
    """Tapa (mismo largo) lo que no se debe revisar. Se usa espacio duro y no espacio
    normal para que las reglas de "doble espacio" no vean huecos donde había una URL."""
    if _RE_ENORME.search(texto):
        texto = _RE_ENORME.sub(lambda m: "\u00a0" * len(m.group()), texto)
    return RE_NO_REVISAR.sub(lambda m: " " * len(m.group()), texto)


def palabras(texto: str) -> list[str]:
    return RE_TOKEN.findall(texto)


# --------------------------------------------------------------------------
# Oraciones
# --------------------------------------------------------------------------
ABREVIATURAS = {
    "sr", "sra", "srta", "sres", "dr", "dra", "drs", "lic", "licda", "ing", "arq", "prof", "profa",
    "mtro", "mtra", "gral", "cnel", "cap", "tte", "sto", "sta", "fr", "pbro", "ud", "uds", "vd",
    "vds", "etc", "p", "pp", "pág", "págs", "núm", "nro", "art", "arts", "cap", "caps", "vol",
    "vols", "fig", "figs", "ej", "aprox", "av", "avda", "c", "col", "tel", "dpto", "depto", "cía",
    "hnos", "jr", "min", "máx", "mín", "hrs", "hr", "seg", "km", "cm", "mm", "kg", "gr", "lt",
    "ee", "uu", "cf", "vs", "op", "cit", "ibid", "ib", "esq", "ss", "sig", "sigs", "vid", "eds",
    "trad", "coord", "coords", "admón", "atte", "dir", "mr", "mrs", "ms", "blvd",
    "edif", "deptos", "mpio", "edo", "cdad", "ext", "int", "psic", "lcdo", "lcda", "profr", "profra", "profs", "ings", "lics",
    "dres", "sras", "srtas", "pdte", "pdta", "mons", "hno", "hna", "apdo", "ref", "refs", "cta", "ctas", "carr", "fracc",
    "prol", "priv", "pza", "párr", "párrs", "cel", "inc", "ltda", "esc", "hab", "dom", "tít", "ed", "edit", "supl", "ap",
}
# Tras el signo pueden venir comillas, paréntesis, notas tipo [3] y caracteres invisibles
# de ancho cero (frecuentes al copiar de páginas web)
_RE_FIN_ORACION = re.compile(r"(?<![.!?…])[.!?…]++(?:[»\"”’)\]​‌‍⁠﻿]|\[\d{1,3}\])*(?=\s|$)")
_RE_ULTIMA_PALABRA = re.compile(r"(\w+)\W*$")
# Primer carácter tras el signo, saltando la raya de diálogo: «¡Ah!—exclamó» sigue la misma oración
# (y los signos de apertura: «¡no! ¡no!» o «¿Yo? ¿para qué?» se admiten como un solo enunciado)
_RE_SIGUIENTE = re.compile(r"\s*[—–]?\s*[¿¡]?\s*(\S)")


def dividir_oraciones(texto: str, es_palabra=None) -> list[tuple[int, int]]:
    """Intervalos (inicio, fin) de cada oración de un párrafo, en índices de Python.

    Un punto seguido de minúscula suele ser una abreviatura que no está en la lista, así que
    no corta... salvo que se pase es_palabra (el diccionario) y la palabra anterior al punto
    exista: entonces es un punto de verdad y falta la mayúscula («todavía. yo voy»).
    """
    intervalos = []
    inicio = 0
    for m in _RE_FIN_ORACION.finditer(texto):
        signo = m.group()
        if signo[0] in "?!…" or signo.startswith(".."):
            # «¿Vienes? me preguntó», «pues… no sé»: con minúscula detrás, la oración sigue
            siguiente = _RE_SIGUIENTE.match(texto, m.end())
            if siguiente and siguiente.group(1).islower():
                continue
        elif signo[0] == ".":
            previa = _RE_ULTIMA_PALABRA.search(texto, max(0, m.start() - 20), m.start())
            if previa:
                palabra = previa.group(1)
                if palabra.lower() in ABREVIATURAS or (len(palabra) == 1 and palabra.isalpha()):
                    continue
            siguiente = _RE_SIGUIENTE.match(texto, m.end())
            if siguiente and siguiente.group(1).islower():
                palabra = previa.group(1) if previa else ""
                if not (es_palabra and len(palabra) >= 3 and palabra.isalpha() and es_palabra(palabra)):
                    continue
        intervalos.append((inicio, m.end()))
        inicio = m.end()
    if texto[inicio:].strip():
        intervalos.append((inicio, len(texto)))
    limpios = []
    for a, b in intervalos:
        trozo = texto[a:b]
        if trozo.strip():
            a += len(trozo) - len(trozo.lstrip())
            b -= len(trozo) - len(trozo.rstrip())
            limpios.append((a, b))
    return limpios


# --------------------------------------------------------------------------
# Sílabas (para los índices de legibilidad)
# --------------------------------------------------------------------------
_VOCALES = set("aeiouáéíóúü")
_FUERTES = set("aeoáéóíú")          # í y ú acentuadas forman hiato como las fuertes
_RE_NO_LETRA = re.compile(r"[^a-záéíóúüñ]")
_RE_U_MUDA = re.compile(r"([qg])u(?=[eiéí])")
_RE_Y_FINAL = re.compile(r"(?<=[aeiouáéíóú])y$")
_cache_silabas: dict[str, int] = {}


def contar_silabas(palabra: str) -> int:
    clave = palabra.lower()
    if clave in _cache_silabas:
        return _cache_silabas[clave]
    p = _RE_NO_LETRA.sub("", clave)
    if p in ("", "y"):
        n = 1 if p == "y" else 0
    else:
        p = _RE_Y_FINAL.sub("i", _RE_U_MUDA.sub(r"\1", p))
        n = 0
        anterior = None
        for ch in p:
            if ch in _VOCALES:
                if anterior is None or (anterior in _FUERTES and ch in _FUERTES):
                    n += 1
                anterior = ch
            else:
                anterior = None
        n = max(1, n)
    if len(_cache_silabas) < 200_000:
        _cache_silabas[clave] = n
    return n


# --------------------------------------------------------------------------
# Palabras vacías (no cuentan como repeticiones ni como "más usadas")
# --------------------------------------------------------------------------
PALABRAS_VACIAS = set("""
a al algo algún alguna algunas alguno algunos ambos ante antes aquel aquella aquellas aquello
aquellos aquí así aun aún bajo bien cada casi como cómo con contra cual cuál cuales cuáles
cualquier cualquiera cuando cuándo cuanto cuánto cuanta cuánta cuantos cuántos cuantas cuántas
de del desde donde dónde dos e el él ella ellas ello ellos en entre era eran eres es esa esas
ese eso esos esta está estaba estaban estado estamos están estar estas este esto estos estoy
fue fueron fui fuimos ha había habían haber habrá han has hasta hay he hemos hace hacen hacer
hacia hizo la las le les lo los más me mi mí mis mucho mucha muchas muchos muy nada ni ningún
ninguna ninguno no nos nosotras nosotros nuestra nuestras nuestro nuestros nunca o os otra otras
otro otros para pero poco poca pocas pocos por porque qué que quien quién quienes quiénes se
sea sean según ser será serán sí si sido siempre sin sino sobre sois somos son soy su sus suya
suyas suyo suyos también tan tanto tanta tantas tantos te tenemos tener tengo tenía tenían ti
tiene tienen toda todas todo todos tras tu tú tus tuya tuyo u un una unas uno unos usted ustedes
va vamos van varias varios vez veces vosotras vosotros voy y ya yo ese esa luego además menos
mientras donde entonces pues cual cuya cuyo cuyas cuyos mediante durante incluso solo sólo
aunque cuenta puede pueden podía podría debe deben debía tiene cosa cosas hecho dicho dijo
decir dice dicen parte ser sus sea misma mismo mismas mismos otra otro tal tales ahora
después antes hoy ayer mañana aquí allí allá acá ahí etc sr sra don doña cierto cierta
""".split())
