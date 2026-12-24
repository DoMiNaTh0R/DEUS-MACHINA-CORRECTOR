"""
Sugerencias por las confusiones de letras más comunes del español.

Si al cambiar una sola de estas cosas la palabra existe, casi seguro esa es la corrección:
b/v, y/ll, s/c/z, n/ñ, k/c/qu, r/rr, g/j, x/s, m/n ante b/p, i/y, gue/gui, ct/t, cc/c,
una h de más o de menos y una letra repetida («yegar» → «llegar», «nobela» → «novela»,
«manana» → «mañana», «casaa» → «casa», «hordenar» → «ordenar»).

LanguageTool y Hunspell ordenan sus sugerencias por parecido de letras y a veces no incluyen
la buena («Yegar» → «Dejar, Negar, Pegar»); estas van primero.
"""
from typing import Callable

# (lo que se escribió, lo que podría ser)
_CAMBIOS = (
    ("b", "v"), ("v", "b"), ("y", "ll"), ("ll", "y"), ("s", "c"), ("s", "z"), ("c", "s"), ("z", "s"),
    ("c", "z"), ("z", "c"), ("n", "ñ"), ("ni", "ñ"), ("nn", "ñ"), ("k", "c"), ("k", "qu"), ("rr", "r"), ("r", "rr"), ("g", "j"),
    ("j", "g"), ("x", "s"), ("s", "x"), ("n", "m"), ("m", "n"), ("i", "y"), ("y", "i"), ("g", "gu"),
    ("t", "ct"), ("c", "cc"), ("cc", "c"), ("x", "cc"), ("c", "qu"),
)
_PONER_TILDE = str.maketrans("aeiou", "áéíóú")
_QUITAR_TILDE = str.maketrans("áéíóú", "aeiou")
_VOCALES = "aeiouáéíóú"


def _con_formato(original: str, nueva: str) -> str:
    if original.isupper() and len(original) > 1:
        return nueva.upper()
    if original[:1].isupper():
        return nueva[:1].upper() + nueva[1:]
    return nueva


def _cambios(p: str):
    """Todas las palabras que salen de un solo cambio (en orden de probabilidad)."""
    vistos = set()

    def nueva(v):
        if v and v != p and v not in vistos:
            vistos.add(v)
            return True
        return False

    # Letra repetida: «casaa», «niiños», «ttoda»
    for i in range(1, len(p)):
        if p[i] == p[i - 1] and p[i - 1:i + 1] not in ("ll", "rr", "cc", "ee", "oo"):
            v = p[:i] + p[i + 1:]
            if nueva(v):
                yield v
    for i in range(1, len(p)):                       # también «ee»/«oo» al final («creee»)
        if p[i] == p[i - 1] and p[i - 1:i + 1] in ("ee", "oo"):
            v = p[:i] + p[i + 1:]
            if nueva(v):
                yield v
    for de, a in _CAMBIOS:
        inicio = p.find(de)
        while inicio >= 0:
            v = p[:inicio] + a + p[inicio + len(de):]
            sigue = p[inicio + 1:inicio + 2]
            if (de, a) in (("g", "gu"), ("c", "qu"), ("k", "qu")) and sigue not in tuple("eiéí") or \
                    (de, a) == ("k", "c") and sigue and sigue in "eiéí":
                v = ""                                       # «gerra» → «guerra», «kita» → «quita», no «cita»
            if (de, a) in (("n", "m"), ("m", "n")) and (not sigue or sigue in _VOCALES):
                v = ""                                       # «canpo», «comvenir»; ante vocal suenan distinto
            if (de, a) == ("r", "rr") and not (0 < inicio < len(p) - 1 and p[inicio - 1] in _VOCALES
                                                and p[inicio + 1] in _VOCALES):
                v = ""
            if nueva(v):
                yield v
            inicio = p.find(de, inicio + 1)
    # h de más («hordenar», «ahí» no) o de menos («ablar»)
    for i, c in enumerate(p):
        if c == "h" and (i == 0 or p[i - 1] != "c"):
            v = p[:i] + p[i + 1:]
            if nueva(v):
                yield v
    if p[:1] in _VOCALES:
        v = "h" + p
        if nueva(v):
            yield v


def _variantes_tilde(p: str) -> list[str]:
    salida = []
    for i, c in enumerate(p):
        if c in "aeiou":
            salida.append(p[:i] + c.translate(_PONER_TILDE) + p[i + 1:])
        elif c in "áéíóú":
            salida.append(p[:i] + c.translate(_QUITAR_TILDE) + p[i + 1:])
    return salida


def _por_frecuencia(palabra, es_valida, maximo, frecuencia) -> list[str]:
    p = palabra.lower()
    puntos: dict[str, int] = {}
    for v in _variantes_tilde(p):                     # solo la tilde: lo más probable
        if es_valida(v):
            puntos[v] = max(puntos.get(v, -99), frecuencia(v) + 4)
    for n, v in enumerate(_cambios(p)):
        if n > 120:
            break
        if es_valida(v):
            puntos[v] = max(puntos.get(v, -99), frecuencia(v) + 2)
        else:
            for w in _variantes_tilde(v):              # un cambio y la tilde: «abia» → «había»
                if es_valida(w):
                    puntos[w] = max(puntos.get(w, -99), frecuencia(w))
    orden = sorted(puntos, key=lambda w: -puntos[w])
    return [_con_formato(palabra, s) for s in orden][:maximo]


def variantes_confusion(palabra: str, es_valida: Callable[[str], bool], maximo: int = 3,
                        frecuencia: Callable[[str], int] | None = None) -> list[str]:
    """Palabras válidas a un solo cambio típico de distancia (y con una tilde, si hace falta).
    Con «frecuencia» (0 a ~23, del léxico) se ordenan por lo usadas que son: «avia» → «había»
    antes que «avía»; sin ella, primero las que solo cambian una tilde."""
    if len(palabra) < 3 or not palabra.isalpha():
        return []
    if frecuencia is not None:
        return _por_frecuencia(palabra, es_valida, maximo, frecuencia)
    p = palabra.lower()
    # Lo más probable es que solo falte (o sobre) una tilde: «cafe» → «café», «decia» → «decía»,
    # «asi» → «así» (no «zafe», «decir» ni «casi»)
    tildes = []
    for i, c in enumerate(p):
        if c in "aeiou":
            v = p[:i] + c.translate(_PONER_TILDE) + p[i + 1:]
        elif c in "áéíóú":
            v = p[:i] + c.translate(_QUITAR_TILDE) + p[i + 1:]
        else:
            continue
        if es_valida(v):
            tildes.append(v)
    if tildes:
        return [_con_formato(palabra, s) for s in dict.fromkeys(tildes)][:maximo]
    salida = []
    pendientes = []
    for v in _cambios(p):
        if es_valida(v):
            salida.append(v)
            if len(salida) >= maximo:
                break
        else:
            pendientes.append(v)
    if not salida:
        # Un cambio más la tilde: «abia» → «había», «tenia» → «tenía» ya lo hace la regla de tildes
        for v in pendientes[:40]:
            for i, c in enumerate(v):
                if c in "aeiou":
                    w = v[:i] + c.translate(_PONER_TILDE) + v[i + 1:]
                    if es_valida(w):
                        salida.append(w)
                        break
            if len(salida) >= maximo:
                break
    return [_con_formato(palabra, s) for s in dict.fromkeys(salida)][:maximo]
