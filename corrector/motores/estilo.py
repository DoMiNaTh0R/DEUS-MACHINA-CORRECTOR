"""
Revisión de estilo propia (al estilo de GNU Diction, pero para español).

Complementa a LanguageTool con lo que este no marca: pleonasmos, expresiones que la
RAE y la FundéuRAE desaconsejan, repeticiones cercanas, oraciones demasiado largas y
abuso de adverbios en -mente. Si LanguageTool no está disponible, añade además unas
reglas básicas de tipografía y puntuación ("modo de respaldo").
"""
import re
from dataclasses import dataclass
from typing import Callable

from ..modelos import Hallazgo
from ..texto import PALABRAS_VACIAS, RE_SOLO_LETRAS, MapaUTF16, dividir_oraciones, enmascarar


@dataclass
class OpcionesEstilo:
    redundancias: bool = True
    repeticiones: bool = True
    distancia_repeticion: int = 12
    oraciones_largas: bool = True
    max_palabras_oracion: int = 40
    adverbios_mente: bool = True


# --------------------------------------------------------------------------
# Conjugaciones (solo las que hacen falta para los pleonasmos con verbos)
# --------------------------------------------------------------------------
_TERM_AR = ("o as a amos áis an é aste ó asteis aron aba abas ábamos abais aban aré arás ará aremos "
            "aréis arán aría arías aríamos aríais arían e es emos éis en ara aras áramos arais aran "
            "ase ases ásemos aseis asen ando ado ada ados adas ar").split()
_TERM_IR = ("o es e imos ís en í iste ió isteis ieron ía ías íamos íais ían iré irás irá iremos iréis "
            "irán iría irías iríamos iríais irían a as amos áis an iera ieras iéramos ierais ieran "
            "iese ieses iésemos ieseis iesen iendo ido ida idos idas ir").split()


def _verbo(raiz: str, terminaciones: list[str]) -> str:
    return raiz + "(?:" + "|".join(sorted(set(terminaciones), key=len, reverse=True)) + ")"


_SUBIR = _verbo("sub", _TERM_IR)
_BAJAR = _verbo("baj", _TERM_AR)
_ENTRAR = _verbo("entr", _TERM_AR)
_SALIR = ("(?:" + _verbo("sal", _TERM_IR) + "|salg(?:o|a|as|amos|áis|an)"
          "|sald(?:ré|rás|rá|remos|réis|rán|ría|rías|ríamos|ríais|rían)|sal)")
_VOLVER = ("(?:volv(?:er|emos|éis|í|iste|ió|imos|isteis|ieron|ía|ías|íamos|íais|ían|eré|erás|erá"
           "|eremos|eréis|erán|ería|erías|eríamos|eríais|erían|amos|áis|iera|ieras|iéramos|ierais"
           "|ieran|iendo|ido)|vuelv(?:o|es|e|en|a|as|an))")
_TIEMPO = r"(?:años?|meses?|días?|semanas?|horas?|minutos?|segundos?|siglos?|décadas?|lustros?|ratos?|tiempo)"

_POSESIVO_A_PRONOMBRE = {
    "mío": "de mí", "mía": "de mí", "tuyo": "de ti", "tuya": "de ti", "suyo": "de él",
    "suya": "de ella", "nuestro": "de nosotros", "nuestra": "de nosotras",
    "vuestro": "de vosotros", "vuestra": "de vosotras",
}


@dataclass(frozen=True)
class _Regla:
    id: str
    patron: re.Pattern
    categoria: str
    mensaje: str
    sugerir: Callable[[re.Match], list[str]]


def _r(id_, patron, mensaje, sugerir=lambda m: [], categoria="estilo"):
    return _Regla(id_, re.compile(patron, re.IGNORECASE), categoria, mensaje, sugerir)


REGLAS_REDUNDANCIA = [
    # --- Pleonasmos ---
    _r("SUBIR_ARRIBA", rf"\b({_SUBIR})\s+(?:para\s+)?arriba\b",
       "Redundancia: «subir» ya implica ir hacia arriba.", lambda m: [m.group(1)]),
    _r("BAJAR_ABAJO", rf"\b({_BAJAR})\s+(?:para\s+)?abajo\b",
       "Redundancia: «bajar» ya implica ir hacia abajo.", lambda m: [m.group(1)]),
    _r("ENTRAR_DENTRO", rf"\b({_ENTRAR})\s+(?:para\s+)?a?dentro(\s+de\b)?",
       "Redundancia: «entrar» ya implica ir hacia dentro.",
       lambda m: [m.group(1) + (" en" if m.group(2) else "")]),
    _r("SALIR_FUERA", rf"\b({_SALIR})\s+(?:para\s+)?a?fuera(\s+de\b)?",
       "Redundancia: «salir» ya implica ir hacia fuera (solo se admite con valor enfático).",
       lambda m: [m.group(1) + (" de" if m.group(2) else "")]),
    _r("VOLVER_A_REPETIR", rf"\b{_VOLVER}\s+a\s+(?:repetir|reiterar|rehacer|reanudar|reincidir)\b",
       "Redundancia: «repetir» ya significa volver a hacer algo."),
    _r("LAPSO_DE_TIEMPO", r"\b(lapsos?)\s+de\s+tiempo\b",
       "Redundancia: un «lapso» ya es un periodo de tiempo.", lambda m: [m.group(1)]),
    _r("DE_ANTEMANO", r"\b((?:prev|predec|predij|planific|anticip)\w*)\s+de\s+antemano\b",
       "Redundancia: el verbo ya indica que es por anticipado.", lambda m: [m.group(1)]),
    _r("HACE_ATRAS", rf"\b(hace\s+(?:[\w,]+\s+){{0,3}}?{_TIEMPO})\s+atrás\b",
       "Redundancia: con «hace» sobra «atrás» (o usa solo «atrás»: «dos años atrás»).",
       lambda m: [m.group(1)]),
    _r("MAS_SIN_EMBARGO", r"\b(?:mas|más|pero)\s+sin\s+embargo\b",
       "Redundancia: «sin embargo» ya tiene valor adversativo.", lambda m: ["sin embargo", "pero"]),
    _r("APROX_UNOS", r"\baproximadamente\s+(unos|unas|como|cerca\s+de|alrededor\s+de)\b",
       "Redundancia: «aproximadamente» y «{0}» expresan lo mismo.",
       lambda m: [m.group(1), "aproximadamente"]),
    _r("MAS_O_MENOS_APROX", r"\bmás\s+o\s+menos\s+aproximadamente\b|\baproximadamente\s+más\s+o\s+menos\b",
       "Redundancia: ambas expresiones significan lo mismo.", lambda m: ["aproximadamente", "más o menos"]),
    _r("ERARIO_PUBLICO", r"\berario\s+público\b", "Redundancia: el erario siempre es público.",
       lambda m: ["erario"]),
    _r("HEMORRAGIA_SANGRE", r"\b(hemorragias?)\s+de\s+sangre\b", "Redundancia: una hemorragia es de sangre.",
       lambda m: [m.group(1)]),
    _r("REGALO_GRATIS", r"\b(regalos?)\s+gratis\b", "Redundancia: un regalo siempre es gratis.",
       lambda m: [m.group(1)]),
    _r("TOTALMENTE_GRATIS", r"\b(?:totalmente|completamente|absolutamente)\s+(gratis|gratuit[oa]s?)\b",
       "Redundancia: «{0}» no admite grados.", lambda m: [m.group(1)]),
    _r("REPLICA_EXACTA", r"\b(réplicas?)\s+exactas?\b", "Redundancia: una réplica ya es una copia exacta.",
       lambda m: [m.group(1)]),
    _r("NEXO_UNION", r"\b(nexos?)\s+de\s+unión\b", "Redundancia: un nexo ya es una unión.",
       lambda m: [m.group(1)]),
    _r("ACCIDENTE_FORTUITO", r"\b(accidentes?)\s+fortuitos?\b", "Redundancia: un accidente ya es fortuito.",
       lambda m: [m.group(1)]),
    _r("FALSO_PRETEXTO", r"\bfals[oa]s?\s+(pretextos?)\b", "Redundancia: todo pretexto es falso.",
       lambda m: [m.group(1)]),
    _r("PERSONA_HUMANA", r"\b(personas?)\s+humanas?\b", "Redundancia: toda persona es humana.",
       lambda m: [m.group(1)]),
    _r("DIVISA_EXTRANJERA", r"\b(divisas?)\s+extranjeras?\b", "Redundancia: una divisa ya es moneda extranjera.",
       lambda m: [m.group(1)]),
    _r("YO_PERSONALMENTE", r"\byo\s+personalmente\b", "Redundancia: «yo» y «personalmente» dicen lo mismo.",
       lambda m: ["yo", "personalmente"]),
    _r("MUY_SUPERLATIVO", r"\b(?:muy|más|menos|tan)\s+(óptim[oa]s?|pésim[oa]s?|ínfim[oa]s?|máxim[oa]s?|mínim[oa]s?)\b",
       "«{0}» ya es un superlativo y no admite grados.", lambda m: [m.group(1)]),
    _r("MAS_MEJOR", r"\bmás\s+(mejor|mejores|peor|peores|mayor|mayores|menor|menores)\b",
       "«{0}» ya es comparativo: no se antepone «más».", lambda m: [m.group(1)], "gramatica"),
    # --- Expresiones desaconsejadas (RAE / FundéuRAE) ---
    _r("A_NIVEL_DE", r"\ba\s+nivel\s+de\b",
       "«A nivel de» solo es adecuado con el sentido de ‘altura’ o de jerarquía. "
       "En los demás casos es mejor «en», «en el ámbito de» o «respecto a».",
       lambda m: ["en", "en el ámbito de", "respecto a"]),
    _r("EN_BASE_A", r"\ben\s+base\s+a\b",
       "Se recomienda «con base en», «basándose en» o «según» en lugar de «en base a».",
       lambda m: ["con base en", "basándose en", "según"]),
    _r("A_DIA_DE_HOY", r"\ba\s+día\s+de\s+hoy\b", "Expresión innecesariamente larga.",
       lambda m: ["hoy", "actualmente", "hasta hoy"]),
    _r("EN_EL_DIA_DE_HOY", r"\ben\s+el\s+día\s+de\s+hoy\b", "Expresión innecesariamente larga.",
       lambda m: ["hoy"]),
    _r("MOMENTO_ACTUAL", r"\ben\s+el\s+momento\s+actual\b", "Expresión innecesariamente larga.",
       lambda m: ["actualmente", "ahora"]),
    _r("ES_POR_ESO_QUE", r"\bes\s+por\s+(eso|ello|esto|esta\s+razón|este\s+motivo)\s+(?:que|por\s+lo\s+que)\b",
       "Construcción de origen francés: basta con «por {0}».", lambda m: [f"por {m.group(1)}"]),
    _r("BAJO_PUNTO_DE_VISTA", r"\bbajo\s+(mi|tu|su|nuestro|vuestro)\s+punto\s+de\s+vista\b",
       "Lo recomendado es «desde {0} punto de vista».",
       lambda m: [f"desde {m.group(1)} punto de vista", "a mi juicio"]),
    _r("EN_RELACION_A", r"\ben\s+relación\s+a\b", "Se prefiere «en relación con» o «con relación a».",
       lambda m: ["en relación con", "con relación a"]),
    _r("MAYOR_BREVEDAD", r"\ba\s+la\s+mayor\s+brevedad\s+posible\b", "Redundancia: sobra «posible».",
       lambda m: ["a la mayor brevedad", "lo antes posible"]),
    _r("Y_O", r"(?<!/)\by ?/ ?o\b(?!/)",
       "«Y/o» casi siempre es innecesario: la conjunción «o» ya incluye ambas opciones.", lambda m: ["o"]),
    _r("A_GROSSO_MODO", r"\ba\s+grosso\s+modo\b", "La locución latina es «grosso modo», sin «a».",
       lambda m: ["grosso modo"], "gramatica"),
    _r("POR_CONTRA", r"\bpor\s+contra\b", "Galicismo: se prefiere «por el contrario» o «en cambio».",
       lambda m: ["por el contrario", "en cambio"]),
    _r("ADVERBIO_POSESIVO",
       r"\b(detrás|delante|encima|debajo|enfrente|cerca|lejos|alrededor)\s+"
       r"(mío|mía|tuyo|tuya|suyo|suya|nuestro|nuestra|vuestro|vuestra)\b",
       "En el habla culta se usa «{0} de» + pronombre, no un posesivo.",
       lambda m: [f"{m.group(1)} {_POSESIVO_A_PRONOMBRE[m.group(2).lower()]}"], "gramatica"),
]

# --------------------------------------------------------------------------
# Reglas de respaldo (solo si LanguageTool no está disponible)
# --------------------------------------------------------------------------
REGLAS_RESPALDO = [
    _r("DOBLE_ESPACIO", r"(?<=\S)( {2,})(?=\S)", "Hay espacios de más.", lambda m: [" "], "tipografia"),
    _r("ESPACIO_ANTES_SIGNO", r"(?<=\w)( +)(?=[,.;:!?)\]»])", "Sobra el espacio antes del signo.",
       lambda m: [""], "tipografia"),
    _r("FALTA_ESPACIO_DESPUES", r"(?<=[a-záéíóúñ])([,;:])(?=[A-Za-zÁÉÍÓÚÑáéíóúñ¿¡])",
       "Falta un espacio después del signo.", lambda m: [m.group(1) + " "], "tipografia"),
    _r("FALTA_ESPACIO_PUNTO", r"(?<=[a-záéíóúñ]{2})(\.)(?=[A-ZÁÉÍÓÚÑ][a-záéíóúñ])",
       "Falta un espacio después del punto.", lambda m: [". "], "tipografia"),
    _r("PALABRA_DUPLICADA", r"\b(\w+)\s+\1\b", "Palabra repetida.", lambda m: [m.group(1)], "repeticion"),
]


class AnalizadorEstilo:
    def __init__(self, es_palabra: Callable[[str], bool] | None = None):
        # es_palabra: comprueba en el diccionario la raíz de los adverbios en -mente
        self._es_palabra = es_palabra

    def revisar(self, texto: str, opciones: OpcionesEstilo, respaldo: bool = False) -> list[Hallazgo]:
        if not texto.strip():
            return []
        mapa = MapaUTF16(texto)
        limpio = enmascarar(texto)
        hallazgos: list[Hallazgo] = []

        def agregar(a, b, categoria, mensaje, regla, sugerencias=(), amplio=False):
            inicio = mapa.a_utf16(a)
            hallazgos.append(Hallazgo(
                inicio=inicio, largo=mapa.a_utf16(b) - inicio, categoria=categoria, mensaje=mensaje,
                texto=texto[a:b], motor="estilo", regla=regla, descripcion="Revisión de estilo",
                sugerencias=[_igualar_mayuscula(texto[a:b], s) for s in sugerencias if s != texto[a:b]],
                amplio=amplio))

        reglas = (REGLAS_REDUNDANCIA if opciones.redundancias else []) + (REGLAS_RESPALDO if respaldo else [])
        for regla in reglas:
            for m in regla.patron.finditer(limpio):
                grupos = [g for g in m.groups() if g]
                if regla.id == "PALABRA_DUPLICADA" and m.group(1).isdigit():
                    continue
                a, b = m.span()
                if regla.categoria == "tipografia" and m.groups():
                    a, b = m.span(1)
                agregar(a, b, regla.categoria, regla.mensaje.format(*grupos), f"ESTILO_{regla.id}",
                        regla.sugerir(m))

        oraciones = dividir_oraciones(limpio)
        if respaldo:
            self._respaldo_oraciones(limpio, oraciones, agregar)
        if opciones.oraciones_largas:
            for a, b in oraciones:
                n = len(RE_SOLO_LETRAS.findall(limpio, a, b))
                if n > opciones.max_palabras_oracion:
                    agregar(a, b, "estilo",
                            f"Oración muy larga ({n} palabras). Considera dividirla: a partir de "
                            f"{opciones.max_palabras_oracion} palabras cuesta más seguir la idea.",
                            "ESTILO_ORACION_LARGA", amplio=True)
        if opciones.repeticiones:
            self._repeticiones(limpio, opciones.distancia_repeticion, agregar)
        if opciones.adverbios_mente and self._es_palabra:
            self._adverbios_mente(limpio, oraciones, agregar)
        return hallazgos

    # ------------------------------------------------------------------
    def _repeticiones(self, texto, distancia, agregar):
        vistas: dict[str, int] = {}
        for i, m in enumerate(RE_SOLO_LETRAS.finditer(texto)):
            palabra = m.group()
            if len(palabra) < 4 or palabra[0].isupper() and not palabra.isupper():
                continue  # cortas y nombres propios
            clave = palabra.lower()
            if clave in PALABRAS_VACIAS:
                continue
            if len(clave) > 4 and clave.endswith("s"):
                clave = clave[:-1]
            anterior = vistas.get(clave)
            if anterior is not None and 0 < i - anterior <= distancia:
                separacion = i - anterior - 1
                cerca = "justo antes" if separacion == 0 else f"a {separacion} palabra{'s' if separacion > 1 else ''}"
                agregar(m.start(), m.end(), "repeticion",
                        f"«{palabra}» se repite muy cerca ({cerca}). Prueba con un sinónimo o reformula la frase.",
                        "ESTILO_REPETICION_CERCANA")
            vistas[clave] = i

    def _adverbios_mente(self, texto, oraciones, agregar):
        for a, b in oraciones:
            adverbios = []
            for i, m in enumerate(RE_SOLO_LETRAS.finditer(texto, a, b)):
                palabra = m.group()
                raiz = palabra[:-5]
                if (palabra.lower().endswith("mente") and len(raiz) >= 4 and raiz.isalpha()
                        and self._es_palabra(raiz)):
                    adverbios.append((i, m))
            if len(adverbios) < 2:
                continue
            for (i1, m1), (i2, m2) in zip(adverbios, adverbios[1:]):
                if i2 - i1 <= 3:
                    entre = texto[m1.end():m2.start()]
                    sugerencias = []
                    if re.fullmatch(r"\s+(y|e|o|u|ni|pero)\s+", entre, re.IGNORECASE):
                        sugerencias = [m1.group()[:-5] + entre + m2.group()]
                    agregar(m1.start(), m2.end(), "estilo",
                            "Dos adverbios en -mente muy juntos suenan pesados. En una enumeración "
                            "basta con que el último lleve -mente (p. ej. «clara y concisamente»).",
                            "ESTILO_ADVERBIOS_MENTE", sugerencias)
                    break
            else:
                if len(adverbios) >= 3:
                    _, m = adverbios[2]
                    agregar(m.start(), m.end(), "estilo",
                            f"Esta oración tiene {len(adverbios)} adverbios en -mente; conviene variar.",
                            "ESTILO_ADVERBIOS_MENTE")

    def _respaldo_oraciones(self, texto, oraciones, agregar):
        """Mayúscula inicial y signos de apertura (¿ ¡), solo sin LanguageTool."""
        for a, b in oraciones:
            primera = re.search(r"[^\W\d_]", texto[a:b])
            if primera and texto[a:a + primera.start()].strip(" \"'«“(¿¡—-") == "":
                letra = a + primera.start()
                fin = re.match(r"\w+", texto[letra:b])
                if texto[letra].islower() and fin:
                    palabra = fin.group()
                    agregar(letra, letra + len(palabra), "ortografia",
                            "La oración debe empezar con mayúscula.", "ESTILO_MAYUSCULA_INICIAL",
                            [palabra[0].upper() + palabra[1:]])
            oracion = texto[a:b].rstrip("»\"”’) ")
            for cierre, apertura in (("?", "¿"), ("!", "¡")):
                if oracion.endswith(cierre) and apertura not in oracion:
                    signo = a + len(oracion) - 1
                    agregar(signo, signo + 1, "puntuacion",
                            f"En español las preguntas y exclamaciones llevan signo de apertura «{apertura}».",
                            "ESTILO_SIGNO_APERTURA")


def _igualar_mayuscula(original: str, sugerencia: str) -> str:
    if original[:1].isupper() and sugerencia[:1].islower():
        return sugerencia[:1].upper() + sugerencia[1:]
    return sugerencia
