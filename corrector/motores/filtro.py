"""
¿De verdad es una falta? Decide qué palabras desconocidas se marcan y con qué sugerencia.

Un corrector que subraya «Aznar», «IPN» o «hominis» cansa y termina apagado, así que una palabra
que no está en los diccionarios solo se marca si no hay una explicación mejor:

- Siglas y nombres con mayúsculas por dentro («IPN», «CiU», «McGeoch»): no se marcan.
- Nombres propios («Delanoe», «Yukiie»): solo si les falta la tilde de un nombre español
  («Hungria» → «Hungría») o están a una errata de uno conocido («Inflaterra» → «Inglaterra»).
- Al empezar la oración puede ser un nombre o una palabra cualquiera: se marca si hay una
  corrección clara («Salbo» → «Salvo»).
- Trozos en otro idioma («homo homini lupus», «The Dark Side of the Moon»): no se marcan.
- Palabras bien formadas que no traen los diccionarios («tardecitas», «díjole»): no se marcan.

También ordena las sugerencias: cada tipo de errata tiene un peso (una tilde o una b por v es
mucho más probable que dos letras cambiadas) que se suma a lo usada que es la palabra y a si
concuerda con el artículo de delante. Los pesos se ajustaron con tools\\medir_banco.py.
"""
import re
from collections import defaultdict
from functools import lru_cache
from typing import Callable

from ..texto import LETRAS_MAXIMO, RE_TOKEN
from .concordancia import _DET, _a_tonica, _concuerda
from .palabras_extra import CARGOS_Y_OFICINAS, CON_MAYUSCULA, NOMBRES_MUY_CONOCIDOS, PALABRAS
from .sugerencias import _cambios, _variantes_tilde, variantes_confusion


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


_SIN_TILDE = str.maketrans("áéíóúÁÉÍÓÚ", "aeiouAEIOU")
_ACENTUADAS = frozenset("áéíóú")

# Letras vecinas en el teclado (español)
_FILAS = ("qwertyuiop", "asdfghjklñ", "zxcvbnm")
_VECINAS: dict[str, set[str]] = defaultdict(set)
for _f, _fila in enumerate(_FILAS):
    for _i, _c in enumerate(_fila):
        for _g in (_f - 1, _f, _f + 1):
            if 0 <= _g < len(_FILAS):
                _VECINAS[_c].update(_FILAS[_g][_j] for _j in (_i - 1, _i, _i + 1)
                                    if 0 <= _j < len(_FILAS[_g]) and (_g, _j) != (_f, _i))

# Cuánto pesa cada tipo de errata frente a la frecuencia de la palabra (0 a ~23)
_PESOS = {"irregular": 18, "mayúscula": 18, "tilde": 17, "confusión": 16, "invertidas": 11, "falta letra": 9.5,
          "tecla vecina": 8, "sobra letra": 5, "letra cambiada": 2, "confusión y tilde": 5, "pegadas": 5, "dos confusiones": 10,
          "dos palabras": -5, "lejos": -6}
_CON_TILDE_ADEMAS = -8            # la errata y además la tilde
# Escritas de oído, a más de una letra de la buena
_DE_OIDO = {
    "nose": "no sé", "nosé": "no sé",
    "ise": "hice", "iso": "hizo", "izo": "hizo", "isimos": "hicimos", "isieron": "hicieron", "isiste": "hiciste",
    "isistes": "hiciste", "icimos": "hicimos", "icieron": "hicieron", "iciste": "hiciste", "aser": "hacer", "acer": "hacer",
    "asen": "hacen", "acen": "hacen", "aciendo": "haciendo", "asemos": "hacemos", "hultimo": "último", "hultima": "última",
    "yege": "llegué", "yego": "llegó", "yegué": "llegué", "yegó": "llegó", "yegar": "llegar", "yamo": "llamó", "yamar": "llamar",
    "bezes": "veces", "beses": "veces", "aci": "así", "haci": "así", "hasi": "así", "habeces": "a veces", "aveses": "a veces",
    "avezes": "a veces", "nesecito": "necesito", "nesecita": "necesita", "esque": "es que", "hoi": "hoy", "oi": "hoy",
    "estoi": "estoy", "mui": "muy", "soi": "soy", "hayer": "ayer", "haora": "ahora", "haorita": "ahorita", "entonses": "entonces",
    "haller": "ayer", "asucar": "azúcar", "asúcar": "azúcar", "yabe": "llave", "yabes": "llaves", "encerio": "en serio", "enserio": "en serio", "aora": "ahora", "aki": "aquí", "ahy": "hay",
    "asercarse": "acercarse", "serbesa": "cerveza", "servesa": "cerveza", "sircuito": "circuito",
}
_CUENTA_LO_SUYO = _conjunto("ya yo me te le lo la les los las nos ayer hoy anoche antier")
_CLARA = 18                       # desde aquí la corrección es clara
_USADA = 7                        # frecuencia de los nombres del diccionario que no la traen
_MUY_CONOCIDO = 14                # y la de los nombres más conocidos («Atenas», «Guillermo»)

# Lo que suele ir pegado por descuido a la palabra que sigue («Sinembargo», «Porejemplo», «Esnecesario»)
_SE_PEGAN = _conjunto("""
a al con cada de del desde el en es esta este hasta hay la las le les lo los me mi mis más muy no nos o para por que
se según si sin sobre su sus te tu tus un una y ya otra otro
ha has he han e hacia entre cuando donde como pero porque quien ni
""")
_ARTICULOS_PEGADOS = _conjunto("el la los las un una unos unas mi mis tu tus su sus")
_MESES = _conjunto("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre")
_CONECTORES = _conjunto("pero para porque aunque si como cuando con por sin y o ni sino desde hasta")
_TILDE_AL_PREGUNTAR = _conjunto("qué quién quiénes cómo cuándo dónde cuál cuáles cuánto cuánta cuántos cuántas")
_PREGUNTAN = _conjunto("preguntar saber averiguar ignorar adivinar explicar decir")
_PERSONA = {"yo": "1S", "tú": "2S", "él": "3S", "ella": "3S", "usted": "3S", "nosotros": "1P", "nosotras": "1P",
            "ellos": "3P", "ellas": "3P", "ustedes": "3P"}
# Verbos a los que sigue un infinitivo sin nada en medio
_CON_INFINITIVO = _conjunto("poder querer deber soler intentar lograr saber necesitar preferir desear conseguir decidir esperar")
# Existen, pero casi nadie las escribe: antes que ellas, la errata de una corriente
_RARAS = _conjunto("pro iota cando ele elle nazi")
# «Comenze a trabajar», «Reprobe el examen»: al empezar, uno cuenta lo que hizo; no manda «Repruebe el examen»
_LO_QUE_UNO_HIZO = _conjunto("llegar despertar encontrar comenzar empezar almorzar reprobar soñar jugar tropezar negar acostar")
_CON_QUE = _conjunto("querer creer decir pensar esperar saber parecer hacer ver jurar prometer suponer sentir temer")
_CON_SI = _conjunto("saber ver preguntar averiguar decir")
_CLITICOS = _conjunto("me te se nos le les lo los")
_PIDE_INFINITIVO = _conjunto("""
a de para por sin hasta al puedo puedes puede podemos pueden podía podían podría podrían pudo quiero quieres quiere queremos
quieren quería querían quisiera debo debes debe debemos deben debía debían debería deberían suele suelen solía solían hay
que logró intentó prefiero prefiere prefieren necesito necesita necesitan desea desean decidió decidieron
""")
_SER_ESTAR = _conjunto("""
es son era eran fue fueron ser sea sean será serán está están estaba estaban estar estuvo estuvieron esté parece parecen
""")
_PIDE_VERBO = _conjunto("""
no que quien quienes yo él ella ellos ellas nosotros usted ustedes ya cuando si nunca siempre cómo dónde cuándo
""")
_NUMERALES = _conjunto("dos tres cuatro cinco seis siete ocho nueve diez once doce quince veinte cien mil varios varias muchos muchas")
_PREGUNTAS = _conjunto("qué quién quiénes cómo cuándo dónde cuál cuáles cuánto cuánta cuántos cuántas por para")
_CORTAS = _conjunto("más vez que ser ver dar año día mes eso esto")
_RE_CLITICO_INF = re.compile(r"(?:me|te|se|nos)?(?:l[aoe]s?)?$")
_HABER = _conjunto("he has ha hemos han había habías habíamos habían habrá habrán habría habrían haya hayan hubiera hubieran")

# Palabras gramaticales de otros idiomas que no existen en español: delatan un título o una cita
_OTRO_IDIOMA = _conjunto("""
the of and for with is was were you your my his her this that from to on by at be not it its we they who
what how all our their have has will would can could should into out under about after before
du et est dans une pour avec sur au aux ce cette qui ne pas il elle nous vous mon ses je
gli della delle dello dei degli nel nella che ed è per non sono
der die das und ist nicht ein eine von zu mit den dem im ich sie wir auf für
els amb dels als pels això seva seu molt però
do da dos das um uma em não mais com seu sua ao à às pelo pela você
ad cum ex ab quod quid sed vel ut nec sunt esse
""") - _conjunto("per non da das die sed ex den seu com")

# Letras que no se usan en español. Con acento grave o circunflejo puede ser una tilde mal puesta
_RE_LETRA_EXTRANJERA = re.compile(r"[^a-záéíóúüñ'’-]")
_A_TILDE = str.maketrans("àèìòùâêîôû", "áéíóúáéíóú")

_RE_DIMINUTIVO = re.compile(r"^(.+?)((?:ec|c)?(?:it|ít|ill|íll|et)|ot|az|uel|ísim)(o|a|os|as|e|es)$")
_RE_ENCLITICO = re.compile(r"^(.{2,}?)((?:se|me|te|nos)?(?:lo|la|los|las|le|les)|me|te|se|nos)$")
_RE_EN_SU_LENGUA = re.compile(
    r"\b(?:en|del)\s+(?:griego|latín|francés|catalán|valenciano|alemán|italiano|portugués|gallego|euskera|vasco|árabe|"
    r"japonés|chino|ruso|hebreo|náhuatl|maya|inglés|húngaro|checo|polaco|rumano|sueco|turco|coreano)"
    r"(?:\s+(?:antiguo|moderno|clásico|medieval|original))?\s*:\s*([^()\[\];.\n]{2,80})", re.IGNORECASE)
# Se escriben pegados a lo que sigue aunque el diccionario no traiga la palabra: «neogaullista», «grecobactriano»
_PREFIJOS_DE_PUEBLOS = frozenset("""
afro anglo austro euro franco germano greco hispano ibero indo ítalo italo judeo luso neo pan pre post ruso serbo sino
""".split())
_PREFIJOS = tuple(sorted("""
anti auto bio ciber contra co electro entre ex extra foto geo hiper hidro infra inter intra macro mega meta micro
mini mono multi nano narco neo neuro pluri poli pos post pre pro pseudo psico re retro semi sobre sub super supra
tele termo trans tras tri ultra vice video
""".split(), key=len, reverse=True))


@lru_cache(maxsize=2_000)
def _a_un_cambio(w: str) -> tuple[frozenset[str], frozenset[str]]:
    """Lo que sale de w con una confusión típica de letras, y lo mismo sin tildes."""
    cercanas = frozenset(_cambios(w))
    return cercanas, frozenset(x.translate(_SIN_TILDE) for x in cercanas)


@lru_cache(maxsize=50_000)
def tipo_errata(mal: str, bien: str) -> str:
    """Qué errata lleva de «bien» a «mal»: «tilde», «confusión», «falta letra»… («+» si además
    cambia una tilde)."""
    w, c = mal.lower(), bien.lower()
    if " " in c or "-" in c and "-" not in w:
        partes = c.split()
        return "pegadas" if len(partes) == 2 and partes[0] in _SE_PEGAN and "".join(partes) == w else "dos palabras"
    if w == c:
        return "mayúscula"
    a, b = w.translate(_SIN_TILDE), c.translate(_SIN_TILDE)
    if a == b:
        return "tilde"
    cercanas, sin_tildes = _a_un_cambio(w)
    if c in cercanas:
        return "confusión"
    if b in sin_tildes:
        return "confusión y tilde"
    ademas = "+" if sum(x in _ACENTUADAS for x in w) != sum(x in _ACENTUADAS for x in c) else ""
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        if a[i + 1:] == b[i + 1:]:
            return ("tecla vecina" if b[i] in _VECINAS.get(a[i], ()) else "letra cambiada") + ademas
        if a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:]:
            return "invertidas" + ademas
    elif len(b) == len(a) + 1 and a[i:] == b[i + 1:]:
        return "falta letra" + ademas
    elif len(a) == len(b) + 1 and a[i + 1:] == b[i:]:
        return "sobra letra" + ademas
    return "lejos"


_ENCLITICOS = ("me", "te", "se", "nos", "lo", "la", "los", "las", "le", "les")


def errores_de_dedo(p: str) -> set[str]:
    """Lo que pudo querer teclear: le falta una letra, cayó en la tecla de al lado o invirtió dos."""
    salida = {p[:i] + c + p[i:] for i in range(len(p) + 1) for c in "abcdefghijlmnñopqrstuvxyzáéíóú"}
    salida |= {p[:i] + c + p[i + 1:] for i, x in enumerate(p) for c in _VECINAS.get(x, ())}
    return salida | {p[:i] + p[i + 1] + p[i] + p[i + 2:] for i in range(len(p) - 1)}


def _formato(original: str, nueva: str) -> str:
    if original.isupper() and len(original) > 1:
        return nueva.upper()
    if original[:1].isupper():
        return nueva[:1].upper() + nueva[1:]
    return nueva


class FiltroOrtografia:
    def __init__(self, es_correcta: Callable[[str], bool], nombres_propios: Callable[[], frozenset[str]], morfologia):
        self._existe = es_correcta
        self._propios = nombres_propios
        self._morfo = morfologia
        self._cache: dict[tuple, list] = {}
        self._por_inicial: tuple[object, dict[tuple[str, int], list[str]]] = (None, {})

    def limpiar_cache(self):
        self._cache.clear()

    @property
    def disponible(self) -> bool:
        return self._morfo is not None and self._morfo.disponible

    # ------------------------------------------------------------------
    # Nombres propios
    # ------------------------------------------------------------------
    def _peso_nombre(self, nombre: str) -> int:
        """Lo conocido que es un nombre en español (0: no lo es)."""
        if nombre in NOMBRES_MUY_CONOCIDOS:
            return _MUY_CONOCIDO
        f = self._morfo.nombre_hispano(nombre)
        return max(f, _USADA) if nombre in self._propios() else f

    def _nombres_cercanos(self, palabra: str) -> list[str]:
        """Nombres muy conocidos a una errata de la palabra («Isarel» → «Israel»)."""
        propios = self._propios()
        if self._por_inicial[0] is not propios:
            grupos = defaultdict(list)
            for n in propios | NOMBRES_MUY_CONOCIDOS:
                if len(n) >= 4 and n.isalpha() and not n.isupper():
                    grupos[(n[0], len(n))].append(n)
            self._por_inicial = (propios, grupos)
        grupos = self._por_inicial[1]
        return [n for largo in (len(palabra) - 1, len(palabra), len(palabra) + 1)
                for n in grupos.get((palabra[0], largo), ()) if tipo_errata(palabra, n).rstrip("+") != "lejos"]

    def _tildes_de_nombre(self, palabra: str) -> list[str]:
        """«Hungria» → «Hungría»: el nombre español al que solo le falta o le sobra una tilde.
        «Jose» también es un nombre, pero «José» es mucho más conocido."""
        propio = self._peso_nombre(palabra)
        variantes = [x[:1].upper() + x[1:] for x in _variantes_tilde(palabra.lower())]
        return [v for v in variantes if self._peso_nombre(v) > propio + 2]

    # ------------------------------------------------------------------
    # Sugerencias
    # ------------------------------------------------------------------
    def candidatas(self, palabra: str, sugerencias: list[str]) -> list[tuple[str, float]]:
        """Las sugerencias de los motores y las propias, cada una con sus puntos (sin contexto)."""
        clave = (palabra, tuple(sugerencias))
        r = self._cache.get(clave)
        if r is not None:
            return r
        m = self._morfo
        irregular = m.irregular(palabra)
        bolsa = [_formato(palabra, irregular)] if irregular else []
        directa = _DE_OIDO.get(palabra.lower())
        if directa:
            bolsa.append(_formato(palabra, directa))
        bolsa += variantes_confusion(palabra, self._existe, 4, m.frecuencia)
        # «ya probe con otro»: más que «pruebe» mal conjugado, a «probé» le falta la tilde
        solo_tilde = irregular and any(m.frecuencia(c) >= 4 for c in bolsa[1:] if tipo_errata(palabra, c) == "tilde")
        bolsa += self._separar(palabra)
        bolsa += self._a_una_errata(palabra)
        nombres = set()
        if palabra[:1].isupper() and palabra[1:].islower():
            nombres = set(self._tildes_de_nombre(palabra)) | set(self._nombres_cercanos(palabra))
            bolsa += sorted(nombres)
        bolsa += sugerencias
        if not bolsa and len(palabra) >= 6:                  # «unsantiamén»: lo que sea, si existe
            p = palabra.lower()
            bolsa += [_formato(palabra, f"{p[:i]} {p[i:]}") for i in range(2, len(p) - 3)
                      if p[:i] in _SE_PEGAN and self._existe(p[i:])]
        dobles = self._a_dos_confusiones(palabra) if len(palabra) >= 5 and not any(
            tipo_errata(palabra, c) in ("mayúscula", "tilde", "confusión", "invertidas", "falta letra") for c in bolsa) else []
        bolsa += dobles                                      # «resiva» → «reciba»
        puntos = {}
        for lugar, c in enumerate(dict.fromkeys(x for x in bolsa if x and x != palabra)):
            tipo = "irregular" if c == bolsa[0] and irregular else "dos confusiones" if c in dobles else tipo_errata(palabra, c)
            p = _PESOS[tipo.rstrip("+")] + (_CON_TILDE_ADEMAS if tipo.endswith("+") else 0)
            if tipo == "irregular" and solo_tilde:
                p -= 6
            frecuencia = min(map(m.frecuencia, c.split()), default=0) if " " in c else m.frecuencia(c)
            if c[:1].isupper():
                if palabra[:1].islower() and frecuencia >= 8:
                    p -= 2                                   # «domihgo» → «domingo», no «Domingo»
                else:
                    frecuencia = max(frecuencia, self._peso_nombre(c))
            if not frecuencia and _RE_ENCLITICO.match(c.lower()):
                frecuencia = max(0, self._frecuencia_del_verbo(c.lower()) - 3)       # «decirte», «dígame»
                if tipo.endswith("+") and any(x in _ACENTUADAS for x in c.lower()):
                    p -= _CON_TILDE_ADEMAS + 1               # «Promteme» → «Prométeme», no «Prometeme»
            elif not frecuencia and c.lower().endswith("mente") and len(c) > 8:
                frecuencia = max(0, m.frecuencia(c[:-5]) - 3)                        # «mediáticamente»
            if palabra[:1].islower() and c[:1].isupper() and tipo not in ("mayúscula", "tilde"):
                p -= 6                                       # «gaante»: no «Gante»
            if c.lower() in _RARAS:
                p -= 6
            if tipo == "sobra letra" and palabra[0].lower() in "aeyou" and c.lower() == palabra[1:].lower() and \
                    any(x.lower() == f"{palabra[0]} {c}".lower() for x in bolsa):
                p -= 6                                       # «ycuya»: falta un espacio, no sobra una letra
            orden = sugerencias.index(c) if c in sugerencias else 9
            puntos[c] = 34 if directa and c.lower() == directa else p + frecuencia - 0.4 * orden
        r = sorted(puntos.items(), key=lambda x: -x[1])
        if len(self._cache) > 20_000:
            self._cache.clear()
        self._cache[clave] = r
        return r

    def _a_dos_confusiones(self, palabra: str) -> list[str]:
        """Las palabras muy usadas a dos cambios de los que suenan igual: «resiva» → «reciba»."""
        p = palabra.lower()
        if not p.isalpha() or len(p) > 16:
            return []
        return sorted({_formato(palabra, w) for v in _cambios(p) for w in _cambios(v) if w != p and w in self._morfo.usadas()})[:6]

    def _a_una_errata(self, palabra: str) -> list[str]:
        """Las palabras muy usadas a las que solo les falta una letra, les cambiaron una por la de la tecla de
        al lado o les invirtieron dos: «Cándo» → «Cuándo», «Duso» → «Dudo»."""
        if len(palabra) < 3 or not palabra.isalpha():
            return []
        p, usadas = palabra.lower(), self._morfo.usadas()
        salida = errores_de_dedo(p)
        comunes = sorted(_formato(palabra, x) for x in salida if x in usadas and x != p)
        if not comunes and len(p) >= 5:                      # «Pídeke» → «Pídele», «Díagme» → «Dígame»
            comunes = sorted(_formato(palabra, x) for x in salida if x != p and (
                x.endswith("mente") and len(x) > 8 or x.endswith(_ENCLITICOS) and self._frecuencia_del_verbo(x) >= 6) and
                self._existe(x))
        return comunes

    def _frecuencia_del_verbo(self, palabra: str) -> int:
        """La del verbo al que va pegado el pronombre: «decirte» → la de «decir»; 0 si no es un verbo."""
        x = _RE_ENCLITICO.match(palabra)
        if not x:
            return 0
        m, base = self._morfo, x.group(1)
        llana = base.translate(_SIN_TILDE)
        return max((m.frecuencia(w) for w in {base, llana, *_variantes_tilde(llana)}
                    if any(v.clave[2] in "MS" for v in m.verbos(w)) or any(
                        l.startswith(("N|", "G|")) for l in m.lecturas(w))), default=0)

    def _separar(self, palabra: str) -> list[str]:
        """«Sinembargo» → «Sin embargo»: la palabra partida en dos muy usadas."""
        p, m, salida = palabra.lower(), self._morfo, []
        for i in range(1, len(p) - 2):
            a, b = p[:i], p[i:]
            if a not in _SE_PEGAN or not self._existe(b) or a == "e" and not b.startswith(("i", "hi")):
                continue
            det = _DET.get(a) if a in _ARTICULOS_PEGADOS else None
            if m.frecuencia(b) >= (9 if len(b) > 3 else 14) and \
                    (len(b) >= 4 or len(b) == 3 and len(a) > 1 and (b in _CORTAS or m.sustantivo(b))) and \
                    not (a in _CLITICOS and not m.verbos(b)) or \
                    det and m.frecuencia(b) >= 7 and any(_concuerda(det[1], det[2], g, n) for g, n in m.sustantivo(b)) or \
                    a == "no" and b in _CLITICOS or \
                    a in ("a", "de", "para", "por", "sin") and len(b) > 4 and _RE_ENCLITICO.match(b) and \
                    re.search(r"[aeií]r(?:me|te|se|nos)?(?:l[aoe]s?)?$", b) and self._frecuencia_del_verbo(b) >= 9:
                salida.append(_formato(palabra, f"{a} {b}"))     # «lauña», «noles», «averme»
        return salida

    def _mejor_en_pasado(self, palabra: str, salida: list[tuple[str, float]], antes: str, al_inicio: bool):
        """«Ya llege», «te page ayer», «me olbide»: «llegué», «pagué», «olvidé», y no «llegue», «pague», «olvide»."""
        if not salida or not palabra.lower().endswith("e") or not (antes in _CUENTA_LO_SUYO or al_inicio and not antes):
            return
        m = self._morfo
        c, p = max(salida, key=lambda x: x[1])
        verbos = m.verbos(c)
        if not c.endswith("e") or not verbos or any(v.clave[2] == "I" for v in verbos) or \
                (m.sustantivo(c) or m.adjetivo(c)) and antes in ("", "la", "lo", "los", "las", "ya", "hoy") or \
                al_inicio and not {v.lema for v in verbos} & _LO_QUE_UNO_HIZO:
            return
        lemas = {v.lema for v in verbos}
        con = next((x for x, _ in salida if x.endswith("é") and any(
            v.clave[2:6] == "IS1S" and v.lema in lemas for v in m.verbos(x))), c[:-1] + "é")       # «Reprobé»
        if any(v.clave[2:6] == "IS1S" for v in m.verbos(con)) and all(x != con or q < p for x, q in salida):
            salida[:] = [(x, q) for x, q in salida if x != con] + [(con, p + 1)]

    def _por_lo_que_sigue(self, palabra: str, c: str, previa: str, siguiente: str, al_inicio: bool,
                          tras_signo: bool) -> float:
        """Puntos por cómo encaja la candidata con la palabra de detrás y con el lugar que ocupa."""
        m, s, baja, puntos = self._morfo, siguiente.lower(), c.lower(), 0.0
        if " " in c:
            a, _, b = baja.partition(" ")
            lecturas = m.lecturas(b)
            if a == "y":
                puntos += 3                                  # «ymúltiple»: nadie empieza «múltiple» con y
            elif a in _HABER and any(l[0] == "P" for l in lecturas):
                puntos += 7                                  # «hasido» → «ha sido»
            det = _DET.get(b)
            if a in ("de", "en", "a", "con", "por") and det and s and any(
                    _concuerda(det[1], det[2], g, n) for g, n in m.sustantivo(s)):
                puntos += 6                                  # «denuestra historia» → «de nuestra historia»
            propio = _DET.get(a)
            if propio and previa and previa not in _DET and any(
                    _concuerda(propio[1], propio[2], g, n) for g, n in m.sustantivo(b)) and (
                    previa in _PIDE_INFINITIVO or previa in ("en", "con", "de", "desde", "hacia") or m.verbos(previa)):
                puntos += 5                                  # «extendió sumano» → «su mano»
            if a == "a" and any(l.startswith("N|") for l in lecturas):
                puntos += 4                                  # «ha comenzado areformar» → «a reformar»
            elif a in ("a", "de", "para", "por", "sin") and self._frecuencia_del_verbo(b):
                puntos += 12                                 # «vendrá averme», «asegúrate deecharle»
            elif a == "no" and b in _CLITICOS and m.verbos(s):
                puntos += 12                                 # «Ya noles queda»
            elif a in ("el", "la", "los", "las", "lo") and b == "más" and (m.adjetivo(s) or s in ("que", "bien")):
                puntos += 8                                  # «lamás grande»
            return puntos
        verbos, sust, adj = m.verbos(c), m.sustantivo(c), m.adjetivo(c)
        finito = any(v.clave[2] == "I" for v in verbos)
        if al_inicio and s == "que" and len(baja) > 2:
            puntos += 3 if finito else -2 if sust else 0     # «Crro que voy» → «Creo», no «Cerro»
            puntos += 5 if baja == "creo" else 0
        elif al_inicio and s and sust and not adj and not finito and ("M", "S") in sust | {("M", x[1]) for x in sust} and \
                any(v.clave[2] == "I" for v in m.verbos(s)) and not m.sustantivo(s) and not m.adjetivo(s):
            puntos -= 6                                      # «Sól quería» → «Sólo»: «Sol quería» pide artículo
        elif s == "que" and any(v.lema in _CON_QUE for v in verbos):
            puntos += 4                                      # «Dios ciere que sufra» → «quiere»
        elif s == "si" and (any(v.lema in _CON_SI for v in verbos) or baja in _CON_SI):
            puntos += 4                                      # «Sber si existe» → «Saber»
        if s == "de" and baja in ("cientos", "miles", "decenas"):
            puntos += 3                                      # «Centos de personas»
        if s == "como" and baja.startswith("conocid"):
            puntos += 8                                      # «también conocio como»
        if s in ("pocos", "pocas", "cuantos", "cuantas") and baja in ("unos", "unas"):
            puntos += 6                                      # «Ubos pocos años»
        if re.search(r"[^aeiouáéíóúns]s$", palabra.lower()) and baja[-1:] == "s" and baja[:-2] == palabra.lower()[:-1]:
            puntos += 4                                      # «cops» → «copas»: a un plural le falta la vocal
        if s in ("más", "menos", "mejor", "peor", "mayor", "menor") and baja == "mucho":
            puntos += 6                                      # «se ven mcho más vivos»
        if al_inicio and baja == "vamos" and s == "a":
            puntos += 7                                      # «Vajos a comer»
        if tras_signo:
            puntos += 9 if baja in _PREGUNTAS else 0         # «¿Cándo fue…?» → «¿Cuándo…?»
        det = _DET.get(baja)
        if det and s:
            rasgos = m.sustantivo(s) | {(g, n) for g, n, _ in m.adjetivo(s)}
            if rasgos and not m.verbos(s):                   # «Est problema» → «Este problema»
                puntos += 4 if any(_concuerda(det[1], det[2], g, n) for g, n in rasgos) else -5
            elif not rasgos and not m.verbos(s) and s[:1].islower():
                puntos -= 5                                  # «Esty casi seguro»: no es «Esta casi»
            elif rasgos and m.sustantivo(s):
                puntos += 2 if any(_concuerda(det[1], det[2], g, n) for g, n in rasgos) else -2      # «Estw proceso»
            elif not rasgos and al_inicio and det[0] in ("el", "la", "los", "las"):
                puntos -= 6                                  # «Ell apoyó» → «Ella», no «El»
        elif adj and s and not finito:
            rasgos = m.sustantivo(s)
            if rasgos and not m.verbos(s) and previa not in ("muy", "más", "tan"):
                puntos += 3 if any(_concuerda(g, n, gs, ns) for g, n, _ in adj for gs, ns in rasgos) else -1
        if s.endswith("ndo") and len(s) > 5:
            puntos += 3 if finito else -1                    # «continu floreciendo» → «continuó»
        elif s and any(l.startswith("N|") for l in m.lecturas(s) or m.lecturas(_RE_CLITICO_INF.sub("", s))):
            if any(v.lema in _CON_INFINITIVO for v in verbos):
                puntos += 5                                  # «no pueso soportarlo» → «puedo»
        if baja == "sido" and not s:
            puntos -= 7                                      # «La luna no ha slido.» → «salido»
        elif baja == "haber" and s and not any(l[0] == "P" for l in m.lecturas(s)):
            puntos -= 4                                      # «para haer jabón» → «hacer»
        if re.search(r"[aei]r[mts]$", palabra.lower()) and baja == palabra.lower() + "e":
            puntos += 7                                      # «tocarm la cola» → «tocarme»
        if sust and not adj and not verbos and previa and m.sustantivo(previa) and not m.verbos(previa) and \
                m.sustantivo(s) and not m.verbos(s) and not m.adjetivo(s) and s[:1].islower() and previa not in _DET:
            puntos -= 4                                      # «limpiar la sangre conuna rama»: no «comuna»
        return puntos

    def ordenar(self, palabra: str, sugerencias: list[str], previa: str = "", en_medio: bool = False,
                vocabulario: dict[str, int] | None = None, siguiente: str = "", al_inicio: bool = False,
                tras_signo: bool = False) -> list[tuple[str, float]]:
        """Las candidatas con los puntos que les da el contexto: concordar con el artículo de delante
        («la tirra» → «tierra»), ser un nombre si va con mayúscula en medio de la oración o
        repetirse en el resto del texto."""
        m, salida = self._morfo, []
        antes = previa.lower()
        det = _DET.get(antes)
        nombre = en_medio and palabra[:1].isupper() and palabra[1:].islower()
        for c, p in self.candidatas(palabra, sugerencias):
            if det and " " not in c:
                lecturas = m.lecturas(c)
                rasgos = m.sustantivo(c) | {(g, n) for g, n, _ in m.adjetivo(c)}
                rasgos |= {(l[2], l[3]) for l in lecturas if l[0] == "D"}                        # «un poko» → «poco»
                if any(l[:2] in ("OC", "OS") for l in lecturas) and det[0] in ("mi", "tu", "su", "un", "este", "ese"):
                    p -= 15                                  # «mi peero»: tras «mi» no va «pero», sino «perro»
                bien = any(_concuerda(det[1], det[2], g, n) for g, n in rasgos) or \
                    antes in ("el", "un", "del", "al") and ("F", "S") in rasgos and _a_tonica(c)     # «un acta»
                p += 3 if bien else -3 if rasgos else -5
                if c.lower() in _CONECTORES and det[0] in ("el", "la", "los", "las", "un", "una"):
                    p -= 8                                   # «el peror» → «perro», no «pero»
            elif " " not in c and antes in _HABER:
                participio = {l[1:3] for l in m.lecturas(c) if l[0] == "P"}
                p += 5 if "MS" in participio else -1 if participio else -3           # «ha heco» → «hecho»; «ha vist» → «visto»
            elif c.lower() in _TILDE_AL_PREGUNTAR and antes and any(v.lema in _PREGUNTAN for v in m.verbos(antes)):
                p += 14                                      # «le pregunté dnde» → «dónde»
            elif " " not in c and antes == "lo" and siguiente.lower() in ("es", "era", "fue", "que", "de") and m.adjetivo(c):
                p += 4                                       # «Lo coerto es que» → «cierto»
            elif " " not in c and antes in _PERSONA and any(v.clave[2] in "ISM" for v in m.verbos(c)):
                p += 5 if any(v.persona + v.numero == _PERSONA[antes] for v in m.verbos(c)) else -3
            elif " " not in c and antes in _CLITICOS and antes not in ("los",):
                p += 3 if m.verbos(c) else -3                # «se zierra» → «cierra», no «sierra»
            elif " " not in c and (antes in ("muy", "más", "tan", "menos", "bastante", "demasiado") or
                                   antes.endswith("mente") and len(antes) > 8 and not m.verbos(c)):
                rasgos = {(g, n) for g, n, _ in m.adjetivo(c)}
                p += 3.4 if ("M", "S") in rasgos else 3 if rasgos else -2            # «muy pezado» → «pesado», no «pecado»
            elif " " not in c and antes in _PIDE_INFINITIVO and any(l.startswith("N|") for l in m.lecturas(c)):
                p += 3                                       # «para juga» → «jugar», no «juega»
            elif " " not in c and antes in _SER_ESTAR:
                finito = any(v.clave[2] == "I" for v in m.verbos(c))
                p += 2 if m.adjetivo(c) else -8 if finito and not m.sustantivo(c) else 0      # «fue sucedio por»
            elif " " not in c and antes in _PIDE_VERBO:
                p += 2 if m.verbos(c) else -1                # «Ese dolor no pueso…» → «puedo», no «puesto»
            elif " " not in c and antes in _NUMERALES:
                numeros = {r[1] for r in m.sustantivo(c) | m.adjetivo(c)}
                p += 2 if numeros & {"P", "N"} else -3       # «tres persons» → «personas»
            elif " " not in c and antes and not m.sustantivo(antes) and not m.verbos(antes) and m.adjetivo(antes):
                if m.sustantivo(c):
                    p += 2 if any(_concuerda(g, n, gc, nc) for g, n, _ in m.adjetivo(antes)
                                  for gc, nc in m.sustantivo(c)) else -2           # «largos plazs» → «plazos»
                elif not m.adjetivo(c) and any(v.clave[2] == "I" for v in m.verbos(c)):
                    p -= 4                                   # «una inmensa sere» → «serie», no «seré»
            elif c.lower().startswith("de ") and m.sustantivo(antes) and m.sustantivo(c[3:]):
                p += 3                                       # «el mendrugo depan» → «de pan»
            elif " " not in c and len(antes) > 3 and m.sustantivo(antes) and not m.verbos(antes) and not m.adjetivo(antes):
                rasgos = {(g, n) for g, n, _ in m.adjetivo(c)}
                if rasgos:
                    p += 2 if any(_concuerda(g, n, ga, na) for g, n in rasgos for ga, na in m.sustantivo(antes)) else -1
                elif m.sustantivo(c) and not m.verbos(c):
                    p -= 2                                   # «al aire libr» → «libre», no «libro»
            elif c.lower() in _MESES and antes in ("de", "en", "hasta", "desde"):
                p += 3                                       # «el 16 de juno» → «junio»
            p += self._por_lo_que_sigue(palabra, c, antes, siguiente, al_inicio, tras_signo)
            if nombre:
                p += 6 if self._peso_nombre(c) or c in CARGOS_Y_OFICINAS else -6
            if vocabulario and vocabulario.get(c.lower(), 0) >= 2 and m.frecuencia(c) < 16:
                p += 5                                       # (las gramaticales salen en todos los textos)
            salida.append((c, p))
        self._mejor_en_pasado(palabra, salida, antes, al_inicio)
        return sorted(salida, key=lambda x: -x[1])

    # ------------------------------------------------------------------
    # Otros idiomas
    # ------------------------------------------------------------------
    def tramos_extranjeros(self, texto: str) -> list[tuple[int, int]]:
        """Dónde hay un título, una cita o una frase en otro idioma."""
        m, tramos = self._morfo, []
        # «L'enfonsament», «Love'em»: en español no se usa el apóstrofo
        for x in re.finditer(r"\w+(?:['’]\w+)+", texto):
            tramos.append(x.span())
        for x in _RE_EN_SU_LENGUA.finditer(texto):           # «(en catalán: Reial Monestir de Santa Maria)»
            tramos.append(x.span(1))
        tramo: list[tuple[int, int]] = []
        pruebas = 0

        def cerrar():
            nonlocal tramo, pruebas
            if len(tramo) >= 2 and pruebas >= 2:
                tramos.append((tramo[0][0], tramo[-1][1]))
            tramo, pruebas = [], 0

        fin_previo = 0
        for x in RE_TOKEN.finditer(texto):
            w, p = x.group(), x.group().lower()
            if len(w) > LETRAS_MAXIMO:
                continue
            hueco = texto[fin_previo:x.start()]
            fin_previo = x.end()
            if tramo and re.search(r"[.!?;:()\n«»“”\"]", hueco):
                cerrar()
            if p in _OTRO_IDIOMA and not (len(p) > 2 and self._existe(p)):
                tramo.append(x.span())
                pruebas += 2
            elif p.isdigit() or m.existe_en_ingles(p) and (self._existe(p) or m.conocida(p)):
                if tramo:                                    # «red», «no», «a»: no dicen nada por sí solas
                    tramo.append(x.span())
            elif not self._existe(p) and not m.conocida(p):
                tramo.append(x.span())
                if m.extranjera(p) >= 8 or _RE_LETRA_EXTRANJERA.search(p):
                    pruebas += 1
            else:
                cerrar()
        cerrar()
        return tramos

    # ------------------------------------------------------------------
    # Palabras bien formadas que no están en los diccionarios
    # ------------------------------------------------------------------
    def bien_formada(self, palabra: str) -> bool:
        p = palabra.lower()
        m = self._morfo

        def existe(w):
            return self._existe(w) or m.conocida(w)

        def existe_base(raiz, finales):
            for f in finales:
                w = raiz + f
                if len(w) >= 3 and (existe(w) or any(m.conocida(v) for v in _variantes_tilde(w))):
                    return True
            return False
        # «tardecitas», «parvulitos», «amiguito», «cabecita», «empleíto»
        x = _RE_DIMINUTIVO.match(p)
        if x and len(x.group(1)) >= 2:
            raiz, sufijo, final = x.groups()
            raices = {raiz}
            for de, a in (("gu", "g"), ("qu", "c"), ("c", "z")):
                if raiz.endswith(de):
                    raices.add(raiz[:-len(de)] + a)
            finales = ("o", "a", "e", "", "os", "as", "es") if len(raiz) >= 3 else ("", "e", "o", "a")
            if any(existe_base(r, finales) for r in raices):
                return True
        # «díjole», «parecíale», «apareciéronsele»: pretérito o copretérito con el pronombre pegado
        x = _RE_ENCLITICO.match(p)
        if x and any(c in _ACENTUADAS for c in p):
            base = x.group(1)
            for w in (base, base.translate(_SIN_TILDE), *(_variantes_tilde(base.translate(_SIN_TILDE)))):
                if any(v.clave[2] == "I" for v in m.verbos(w)):
                    return True
        # «superinteresante», «antiinflacionario»
        for prefijo in _PREFIJOS:
            if p.startswith(prefijo) and len(p) - len(prefijo) >= 4:
                resto = p[len(prefijo):]
                if resto.startswith("rr"):
                    resto = resto[1:]                        # «antirrobo» → «robo»
                if m.frecuencia(resto) >= 4:
                    return True
        # «hamletiano», «igualitarista», «trinitarismo»: derivados de un nombre o un adjetivo
        x = re.match(r"^(.{4,}?)(?:ism|ist|ian)(?:o|a|os|as)$", p)
        if x and (existe_base(x.group(1), ("o", "a", "e", "io", "ia", "")) or self._existe(x.group(1).capitalize())):
            return True
        # «socioeconómicamente»
        return p.endswith("mente") and len(p) > 8 and existe(p[:-5])

    # ------------------------------------------------------------------
    # La decisión
    # ------------------------------------------------------------------
    def juzgar(self, palabra: str, sugerencias: list[str], previa: str, siguiente: str, al_inicio: bool,
               en_otro_idioma: bool, titulo_en_mayusculas: bool = False, cerca: tuple[str, ...] = (),
               vocabulario: dict[str, int] | None = None, tras_signo: bool = False) -> list[str] | None:
        """Las sugerencias ordenadas si la palabra es una falta; None si no hay que marcarla."""
        if not palabra.replace("-", "").replace("'", "").replace("’", "").isalpha():
            return sugerencias
        baja = palabra.lower()
        if en_otro_idioma or len(palabra) == 1 or len(palabra) > LETRAS_MAXIMO or baja in PALABRAS or \
                baja == "compas" and previa[-1:].lower() == "s":
            return None                                      # («mis compas»: los amigos; «el compas» es «compás»)
        if _RE_LETRA_EXTRANJERA.search(baja):
            bien = baja.translate(_A_TILDE)                  # «mamà» → «mamá»; «mahāyāna» no se marca
            return [_formato(palabra, bien)] if self._existe(bien) or self._morfo.conocida(bien) else None
        if sugerencias and sugerencias[0].replace(" ", "").lower() == baja and sugerencias[0].lower().split()[0] in \
                _PREFIJOS_DE_PUEBLOS:
            return None                                      # LanguageTool propone «neo gaullista»: va junto
        orden = self.ordenar(palabra, sugerencias, previa, not al_inicio, vocabulario, siguiente, al_inicio, tras_signo)
        lista = [c for c, _ in orden]
        mejor, puntos = orden[0] if orden else ("", -99)
        if palabra.isupper() and len(palabra) > 1:
            clara = puntos >= _CLARA + 4 and tipo_errata(palabra, mejor) in ("tilde", "confusión", "mayúscula")
            return lista if clara and (titulo_en_mayusculas or len(palabra) >= 6) else None
        if any(c.isupper() for c in palabra[1:]):
            return None
        if palabra[0].isupper():
            # Sale varias veces con mayúscula, y más que la palabra a la que se parece: es un nombre
            vocab = vocabulario or {}
            veces = vocab.get(palabra, 0)
            repetida = veces >= 2 and veces >= max(vocab.get(mejor, 0), vocab.get(mejor.lower(), 0)) and " " not in mejor
            if repetida and puntos >= _CLARA and len(palabra) >= 7 and tipo_errata(palabra, mejor) == "confusión" and \
                    self._peso_nombre(mejor) >= _MUY_CONOCIDO:
                repetida = False                             # «Guadalajarra», aunque lo escriba siempre así
            return self._juzgar_mayuscula(palabra, orden, siguiente, previa, al_inicio, repetida, cerca)
        if puntos < _CLARA and self.bien_formada(palabra):
            return None
        return lista

    def _juzgar_mayuscula(self, palabra, orden, siguiente, previa, al_inicio, repetida, cerca) -> list[str] | None:
        lista = [c for c, _ in orden]
        # Junto a un nombre o un apellido extranjero («Monica Bellucci») la falta de tilde es normal,
        # salvo que lo demás sea español («Juan Jose Ibarretxe», «Joaquin Peiró»)
        vecinas = [v for v in (previa if not al_inicio else "", siguiente) if v[:1].isupper()]
        espanolas = [v for v in vecinas if self._peso_nombre(v) >= _USADA or _ACENTUADAS & set(v.lower())]
        extranjero = not espanolas and any(self._parece_extranjera(v) for v in vecinas)
        tildes = self._tildes_de_nombre(palabra)
        if tildes and not extranjero:
            if al_inicio and orden and orden[0][0] not in tildes and orden[0][1] >= _CLARA:
                return lista                                 # «¿Serrá verdad…?»: «Será» antes que «Serra»
            return tildes + [c for c in lista if c not in tildes]
        mejor, puntos = orden[0] if orden else ("", -99)
        tipo = tipo_errata(palabra, mejor) if mejor else ""
        # «Jefe de Recúrsos Humanos», «la Secretaría de Relaziones Exteriores», «Coordinador Academico»
        if mejor in CARGOS_Y_OFICINAS and tipo in ("tilde", "confusión", "invertidas", "tecla vecina", "falta letra") \
                and not mejor.startswith(palabra) and not self._morfo.es_nombre(palabra) and not extranjero and \
                (al_inicio or tipo in ("tilde", "confusión") or len(palabra) >= 7 or
                 any(self._de_oficina(v) for v in cerca)):
            return lista
        if self._morfo.es_nombre(palabra) or self._existe(palabra):
            return None
        if not orden or repetida:
            return None                                      # sale varias veces en el texto: es un nombre
        if al_inicio:
            return lista if puntos >= (_CLARA if siguiente[:1].isupper() else _CLARA - 4) else None
        if self._empieza_otra_oracion(palabra, mejor, tipo, puntos, previa, siguiente):
            return lista
        minimo = _CLARA + (2 if self._peso_nombre(mejor) >= _MUY_CONOCIDO else 8)
        return lista if puntos >= minimo and self._peso_nombre(mejor) and len(palabra) >= 4 else None

    def _parece_extranjera(self, palabra: str) -> bool:
        """Ni existe ni es un nombre español, ni una falta de uno («Hector Florres», «Secretarrio Tecnico»)."""
        if self._existe(palabra) or self._peso_nombre(palabra):
            return False
        return self._morfo.es_nombre(palabra) or not variantes_confusion(
            palabra, lambda w: self._morfo.frecuencia(w) >= 8 or self._peso_nombre(w.capitalize()) >= _USADA, 1) and \
            not (len(palabra) >= 6 and self._a_una_errata(palabra))      # «Jefe de Recuros Humanoz»

    def _de_oficina(self, palabra: str) -> bool:
        return palabra in CARGOS_Y_OFICINAS or palabra in CON_MAYUSCULA

    def _empieza_otra_oracion(self, palabra, mejor, tipo, puntos, previa, siguiente) -> bool:
        """«… una ciudad desde cero Cuaando pueden, mi hermano…»: falta el punto, y la palabra no es
        un nombre sino una muy usada que no puede serlo (una conjunción, un infinitivo…)."""
        if tipo not in ("tilde", "confusión", "invertidas", "falta letra") or puntos + 6 < _CLARA + 6 or \
                not previa.islower() or previa in _DET or previa in _PIDE_INFINITIVO or siguiente[:1].isupper():
            return False
        m = self._morfo
        lecturas = m.lecturas(mejor)
        return m.frecuencia(mejor) >= 11 and not any(l[0] in "NA" and "|" not in l[:2] for l in lecturas) and \
            not m.extranjera(palabra)
