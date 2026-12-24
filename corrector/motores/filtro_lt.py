"""
Ajustes a los resultados de LanguageTool, medidos con tools\\medir_banco.py:

- Reglas que señalan algo opcional según la RAE pasan a ser consejos de estilo («sólo», «éste»,
  la coma después de «actualmente»): son una preferencia, no una falta.
- Reglas que se equivocan en casos concretos no se muestran en esos casos: «no es sino» no lleva
  coma, «la ACNUR» está bien, «¿de ti? ¿de mí?» puede seguir en minúscula…

Se hace aquí, al recibir los resultados, y no apagando la regla, para conservar sus aciertos.
"""
import re

from ..modelos import Hallazgo
from ..texto import ABREVIATURAS
from ..texto import RE_TOKEN
from .filtro import tipo_errata
from .palabras_extra import PALABRAS

# Correcto de las dos formas: se avisa, pero como consejo
CONSEJOS = frozenset("""
SOLO ESTE_ESE_AQUEL_NOTILDE ESTAS_NO_TILDE COMMA_ADVERB COMMA_MARCADOR_DISCURSIVO PUES_COMAS YA_QUE
ES_DATE_WEEKDAY_CURRENTYEAR
""".split())
# («lunes 5 de mayo»: LanguageTool supone que es del año en curso; puede ser de otro)
# No acertaron ni una vez en el banco de pruebas y sus sugerencias no son palabras reales
# AGREEMENT_POSTPONED_ADJ: 34 marcas falsas por cada 7 aciertos («las cosas son un poco más complicadas»); la
# concordancia del adjetivo la mira CTX_CONCORDANCIA_ADJETIVO
_APAGADAS = frozenset("SUBJUNTIVO_INCORRECTO AGREEMENT_POSTPONED_ADJ".split())

_RE_NO_SINO = re.compile(r"\b(?:no|ni|nada|nadie|nunca|jamás|tampoco|qué|quién)\s+(?:\w+\s+){1,4}$", re.IGNORECASE)
_RE_ROMANO = re.compile(r"[IVXLC]+\b")
_RE_LUGAR = re.compile(r"\b(?:plaza|calle|avenida|av|colonia|col|barrio|paseo|parque|teatro|estadio|glorieta|cinco|"
                       r"premio|clínica|hospital|escuela|estación|metro)\.?\s+(?:\d{1,2}\s+)?(?:de(?:l)?\s+)?$", re.IGNORECASE)
_TRAS_MAS_CONJUNCION = frozenset("""
él ella ellos ellas yo tú usted no si cuando como aunque luego pronto nunca jamás para por en el la los las un una
esto eso todo sus su mi al ya he ha han es era fue se le les lo me te nos puesto tanto teniendo
""".split())


def _palabra_tras(t: str, i: int) -> str:
    m = RE_TOKEN.search(t, i)
    return m.group() if m else ""


def _entre_parentesis(t: str, a: int, i: int) -> bool:
    """¿El signo en i está dentro de un paréntesis que se abrió después de a? («Naruto (ナルト?) es…»)."""
    return t.count("(", a, i) > t.count(")", a, i)


class FiltroLT:
    def __init__(self, existe, morfologia):
        self._existe = existe
        self._morfo = morfologia

    def admitir(self, h: Hallazgo, t: str, a: int, b: int, en_otro_idioma: bool, al_inicio: bool) -> bool:
        """False si el resultado no debe mostrarse. Puede pasarlo a consejo de estilo."""
        regla = h.regla
        if regla in _APAGADAS:
            return False
        if regla in CONSEJOS:
            h.categoria = "estilo"
            return True
        caso = getattr(self, "_" + regla.lower(), None)
        return caso is None or caso(h, t, a, b, en_otro_idioma, al_inicio)

    # Cada función: ¿se muestra este resultado de esa regla?
    # ------------------------------------------------------------------
    # Puntuación
    # ------------------------------------------------------------------
    def _sino_si_no(self, h, t, a, b, *_):
        # «No pasarás sino estudias» (sin coma): es la condición «si no» antes que «sino que»
        if "si no" in h.sugerencias and not t[:a].rstrip().endswith((",", ";")):
            h.sugerencias.sort(key=lambda s: s != "si no")
        return True

    def _comma_sino(self, h, t, a, b, *_):
        return not _RE_NO_SINO.search(t[max(0, a - 60):a] + " ")     # «no es sino el principio»

    def _capitalization_after_question_mark(self, h, t, a, b, *_):
        if "¿" in h.texto or "¡" in h.texto or t[max(0, a - 1):a] in ("¿", "¡"):
            # «¿de ti? ¿de mí?», «¡Ay! ¿qué…?»: serie de preguntas. Tras una oración entera sí va
            antes = re.search(r"([¿¡])([^¿¡?!]*)([?!])\s*([¿¡])\w*$", t[:b])
            if not antes or antes.group(1) == antes.group(4) or len(antes.group(2).split()) < 5:
                return False
        siguiente = re.search(r"\w+", h.texto)
        if siguiente and siguiente.group() in ("y", "e", "o", "u", "ni", "en", "de", "con", "que"):
            return False                                     # «¿Quién es esa chica? en vídeo»: título
        signo = max(t.rfind("?", 0, b), t.rfind("!", 0, b))
        return not _entre_parentesis(t, 0, signo) and t[signo + 1:signo + 2] not in "»”\"')"

    def _uppercase_sentence_start(self, h, t, a, b, *_):
        antes = t[max(0, a - 12):a].rstrip(" ¿¡\"«“(")
        corta = re.search(r"\b(\w{1,3}|cdad|mpio|edif|depto|profr|psic|lcdo|lcda|pdte|mons)\.$", antes, re.IGNORECASE)        # «art. la»: abreviatura; «para ti. el»: no
        return not antes.endswith(("...", "…")) and not (
            corta and (corta.group(1).lower() in ABREVIATURAS or not self._existe(corta.group(1).lower())))

    def _es_question_mark(self, h, t, a, b, *_):
        signo = re.search(r"[?!]", t[a:])
        return signo is None or not _entre_parentesis(t, a, a + signo.start())

    def _es_unpaired_brackets(self, h, t, a, b, *_):
        return h.texto not in ("'", "’")                     # «Kids' Choice», «Since '93»

    def _punto_en_abreviaturas(self, h, t, a, b, en_otro_idioma, al_inicio):
        return not en_otro_idioma and t[max(0, a - 1):a] not in ("'", "’") and t[b:b + 1] not in ("'", "’", ":")

    # ------------------------------------------------------------------
    # Nombres propios
    # ------------------------------------------------------------------
    def _agreement_det_noun(self, h, t, a, b, en_otro_idioma, al_inicio):
        palabras = h.texto.split()
        return not (len(palabras) >= 2 and palabras[1][:1].isupper())        # «la ACNUR», «el Wii»

    def _es_multitoken_spelling_two(self, h, t, a, b, *_):
        """Un nombre de varias palabras: solo si cambia una errata o una tilde («John Wilmot» no
        es «John Wilson» mal escrito)."""
        def clara(sugerencia):
            mal, bien = h.texto.split(), sugerencia.split()
            if len(mal) != len(bien):
                return False
            cambian = [(x, y) for x, y in zip(mal, bien) if x != y]
            if h.texto.lower() == sugerencia.lower():        # «Juan carlos» sí; «pulp fiction», no
                return any(x[:1].isupper() for x in mal) and all(self._conocido(y) for _, y in cambian)
            return len(cambian) == 1 and all(
                tipo_errata(x, y) == "tilde" or tipo_errata(x, y) != "lejos" and not self._conocido(x)
                for x, y in cambian)
        h.sugerencias = [s for s in h.sugerencias if clara(s)]
        return bool(h.sugerencias)

    _es_multitoken_spelling = _es_multitoken_spelling_three = _es_multitoken_spelling_two

    def _conocido(self, nombre: str) -> bool:
        return self._existe(nombre) or self._morfo.es_nombre(nombre)

    def _min_meses(self, h, t, a, b, *_):
        siguiente = t[b:b + 12].lstrip()
        return not _RE_ROMANO.match(siguiente) and not _RE_LUGAR.search(t[max(0, a - 25):a]) and \
            t[max(0, a - 1):a] not in ("«", "“", '"')        # «Julio II», «plaza de Mayo»

    _min_dias_semana = _min_meses

    def _es_simple_replace_simple_ago(self, h, t, a, b, *_):
        return not (t[b:b + 1] == "." and re.search(r"\d\s*(?:de\s+)?$", t[max(0, a - 6):a]))      # «5 de ago. de 2020»

    def _comma_pero(self, h, t, a, b, *_):
        # «era explicable pero alarmante: significaba…» une dos adjetivos
        return len(RE_TOKEN.findall(re.split(r"[:;.,()?!]", t[b:b + 60])[0])) > 2

    def _subjuntivo_pasado(self, h, t, a, b, *_):
        palabra = h.texto.split()[-1].lower() if h.texto.strip() else ""
        if re.search(r"\busted(?:es)?\b[^.;?!]{0,40}$", t[max(0, a - 50):a], re.IGNORECASE):
            return False                                     # «Pase usted y tome asiento»: es un mandato
        return palabra not in PALABRAS and not self._morfo.sustantivo(palabra)      # «Augusto calle abajo», «precios tope»

    def _apostrofo_acento(self, h, *_):
        return not re.match(r"\W*pa['’]", h.texto, re.IGNORECASE)                   # «pa'lante»

    def _no_separado(self, h, t, a, b, *_):
        return not (h.texto[:1].isupper() and " " in h.texto and h.texto.split()[1][:1].isupper())

    def _single_character(self, h, t, a, b, en_otro_idioma, al_inicio):
        return not en_otro_idioma and not (re.search(r"\b[A-ZÁÉÍÓÚÑÀÈ][\w'’-]*\s$", t[:a]) and
                                           re.match(r"\s[A-ZÁÉÍÓÚÑÀÈ]", t[b:b + 2]))        # «Font i Sagué»

    def _y_e_o_u(self, h, t, a, b, *_):
        siguiente = t[b:b + 3].lstrip()
        return not (siguiente[:1].isupper() or siguiente[:1] in "«“\"'")     # «Rickman e Ian Hart»

    # ------------------------------------------------------------------
    # Tildes
    # ------------------------------------------------------------------
    def _mas(self, h, t, a, b, *_):
        """«Mas» sin tilde es «pero»: al empezar una oración o tras una pausa, seguido de otra
        oración. «Mas de cien» sí es «más»."""
        antes = t[max(0, a - 2):a].rstrip()
        if antes and antes[-1] not in ";.,—:":
            return True
        siguiente = _palabra_tras(t, b).lower()
        return not (siguiente in _TRAS_MAS_CONJUNCION or t[b:b + 1] in ".…,")

    def _cual_con_tilde(self, h, t, a, b, *_):
        return _palabra_tras(t, b).lower() != "si"           # «cual si estuvieran viendo…»

    def _el_tilde(self, h, t, a, b, *_):
        siguiente = _palabra_tras(t, b)
        if not re.match(r"\s\w", t[b:b + 2]) or siguiente.lower() == "no" and "va más" in t[b:b + 12]:
            return False
        compuesta = re.match(r"\s(\w{4,}) (\w{4,}s)\b", t[b:b + 40])
        if compuesta and self._existe("".join(compuesta.groups())):
            return False                                     # «El saca puntas»: es «el sacapuntas»
        return self._existe(siguiente.lower()) or self._morfo.conocida(siguiente)

    def _envio_acento(self, h, t, a, b, *_):
        """«Le envio un cordial saludo»: quien escribe es «yo»."""
        if re.match(r"\s+(?:un|una|mis|mi|este|esta|estos|estas|adjunto|adjunta)?\s*(?:\w+\s+)?"
                    r"(?:saludos?|abrazos?|mensaje|correo|documento|archivo|informe|adjunt[oa]s?|beso|besos)\b", t[b:b + 60]) \
                and "envío" in h.sugerencias:
            h.sugerencias = ["envío"] + [s for s in h.sugerencias if s != "envío"]
        return True

    def _concordancias_atributo(self, h, t, a, b, *_):
        """«Las cosas están peor», «quedaron igual»: ahí son adverbios (con «ser» no: «son iguales»)."""
        return h.texto.lower() not in ("mejor", "peor", "igual", "fatal", "genial") or bool(
            re.search(r"\b(?:es|son|era|eran|fue|fueron|será|serán|sería|serían|sean?|somos|siendo|ser)\s+(?:\w+\s+)?$", t[:a], re.IGNORECASE))

    def _si_afirmacion(self, h, t, a, b, *_):
        return not re.search(r"\b(?:a\s*ver|haber)\s+$", t[:a], re.IGNORECASE)          # «Aver si vamos al cine»

    def _si(self, h, t, a, b, *_):
        return bool(re.match(r"\s*(?:[.,;:!?)»”\"]|$)|\s+mism[oa]s?\b", t[b:b + 10]))

    # ------------------------------------------------------------------
    # Concordancia
    # ------------------------------------------------------------------
    def _agreement_numeral_plural(self, h, t, a, b, *_):
        antes = t[max(0, a - 14):a]
        return not re.search(r"\d[.:]\d\d\s*$|\b(?:1\d|20)\d\d\s*$", antes)      # «06.00 hora local», «en 2022 suma»
