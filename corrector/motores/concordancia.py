"""
Reglas de concordancia con el léxico morfológico (morfologia.py):

- Determinante + sustantivo: «el tarea» → «la», «las mañana» → «la», «del oficina» → «de la».
  Respeta «el agua», «un hacha» (femeninos con a tónica) y los sustantivos de género común.
- Sujeto + verbo: «los alumnos va» → «van», «el abuelo piensan» → «piensa», «mi tío se pusieron»
  → «puso», «la pasajera del tren suelen» → «suele». No toca los colectivos con «de»
  («la mayoría de los alumnos llegaron») ni «ser» con atributo plural («la causa son los precios»).
- Sujeto + verbo copulativo + adjetivo: «la exposición sea tan famoso» → «famosa».
- Los adjetivos dentro del grupo nominal, en sintagma.py: «la casa blanco» → «blanca».

Solo marca cuando todas las lecturas posibles de las palabras están en desacuerdo: si una
palabra puede ser otra cosa que concuerde («la ahorro»: la + verbo), no dice nada.
"""
import re

from ..texto import RE_TOKEN
from .morfologia import APOSICIONES
from .palabras_extra import NOMBRES_DE_PILA, NOMBRES_MUY_CONOCIDOS
from .sintagma import FUNCION, PREPOSICIONES, ReglasSintagma
from .sugerencias import variantes_confusion

_SIN_TILDE = str.maketrans("áéíóú", "aeiou")
_TITULOS = {"don": "M", "doña": "F", "señor": "M", "señora": "F", "señorita": "F", "sr": "M", "sra": "F",
            "srta": "F", "doctor": "M", "doctora": "F", "dr": "M", "dra": "F", "profesor": "M", "profesora": "F",
            "licenciado": "M", "licenciada": "F", "ingeniero": "M", "ingeniera": "F", "maestro": "M",
            "maestra": "F", "lic": "C", "ing": "C", "arq": "C", "prof": "M", "profa": "F", "mtro": "M", "mtra": "F"}

# forma: (familia, género, número)
_DET = {}
for _fam, _formas in {
    "el": ("el la los las"), "un": ("un una unos unas"), "este": ("este esta estos estas"),
    "ese": ("ese esa esos esas"), "aquel": ("aquel aquella aquellos aquellas"),
    "nuestro": ("nuestro nuestra nuestros nuestras"), "alguno": ("algún alguna algunos algunas"),
    "otro": ("otro otra otros otras"), "mucho": ("mucho mucha muchos muchas"),
    "poco": ("poco poca pocos pocas"), "cuyo": ("cuyo cuya cuyos cuyas"),
}.items():
    for _forma, _gn in zip(_formas.split(), (("M", "S"), ("F", "S"), ("M", "P"), ("F", "P"))):
        _DET[_forma] = (_fam, *_gn)
_DET.update({"mi": ("mi", "C", "S"), "mis": ("mi", "C", "P"), "tu": ("tu", "C", "S"), "tus": ("tu", "C", "P"),
             "su": ("su", "C", "S"), "sus": ("su", "C", "P"), "del": ("del", "M", "S"), "al": ("al", "M", "S"),
             "ningún": ("ninguno", "M", "S"), "ninguna": ("ninguno", "F", "S"), "varios": ("varios", "M", "P"),
             "varias": ("varios", "F", "P"), "cada": ("cada", "C", "S")})
_FAMILIAS: dict[str, dict[tuple[str, str], str]] = {}
for _forma, (_fam, _g, _n) in _DET.items():
    _FAMILIAS.setdefault(_fam, {})[(_g, _n)] = _forma
_FAMILIAS["del"] = {("M", "S"): "del", ("F", "S"): "de la", ("M", "P"): "de los", ("F", "P"): "de las"}
_FAMILIAS["al"] = {("M", "S"): "al", ("F", "S"): "a la", ("M", "P"): "a los", ("F", "P"): "a las"}
for _fam in ("mi", "tu", "su"):
    _FAMILIAS[_fam].update({("M", "S"): _fam, ("F", "S"): _fam, ("M", "P"): _fam + "s", ("F", "P"): _fam + "s"})
_FAMILIAS["cada"] = {("M", "S"): "cada", ("F", "S"): "cada"}
_EL_ANTE_A_TONICA = frozenset("el un algún ningún del al".split())
_PRONOMBRES_SUJETO = {"él": ("M", "S"), "ella": ("F", "S"), "usted": ("C", "S"),
                      "ellos": ("M", "P"), "ellas": ("F", "P"), "ustedes": ("C", "P")}
_PRONOMBRES_TODOS = frozenset("yo tú él ella usted nosotros nosotras vosotros vosotras ellos ellas ustedes mí ti".split())
# Verbos que suelen ir en construcciones impersonales: «Ellos puede que no», «Las cosas parece que…»
_IMPERSONALES = frozenset("""
parece parecía parecería pareció puede podría pudiera conviene convendría basta bastaría resulta resultó
falta faltaba importa importaba
""".split())
_TRAS_DET = frozenset("""
otros otras muchos muchas pocos pocas demás mismos mismas propios propias mismo misma propio propia varios varias
otro otra entonces
""".split())
_ABREN_SUJETO = frozenset("que porque aunque cuando mientras si pero pues donde sino todos todas ambos ambas".split())
# «El lunes llegan los invitados», «Esa noche llovió»: complementos de tiempo, no sujetos
_TEMPORALES = frozenset("""
lunes martes miércoles jueves viernes sábado domingo día días semana semanas mes meses año años mañana
mañanas tarde tardes noche noches madrugada mediodía verano invierno otoño primavera momento momentos rato
vez veces siglo siglos década décadas hora horas minuto minutos segundo segundos jornada temporada época
ocasión fin próximo pasado resto
""".split())
# «Veinte kilómetros hay hasta allí», «Mil pesos cuesta»: cantidades, no sujetos
_MEDIDAS = frozenset("""
metros kilómetros centímetros milímetros litros gramos kilos kilogramos toneladas grados pesos dólares euros
centavos pesetas libras millas pies pulgadas puntos pasos cuadras hectáreas personas veces millones miles cientos
""".split())
# «y ahora la gente…», «el objetivo ahora es…»: no cambian quién es el sujeto
_AHORA = frozenset("ayer hoy anoche anteayer mañana ahora entonces aquí allí ahí luego después también así además".split())
# Lo poseído («cuyas aguas invitan a…») es el sujeto si el verbo no lleva complemento directo
_SIN_OBJETO = frozenset("""
ser estar parecer resultar quedar permanecer ir venir llegar salir entrar caer nacer morir vivir existir ocurrir suceder
funcionar aparecer desaparecer crecer oscilar depender consistir radicar residir pertenecer provenir proceder datar durar
bastar faltar sobrar invitar coincidir influir participar brillar destacar
""".split())
_CARGOS = frozenset("""
director directora ministro ministra presidente presidenta secretario secretaria consejero consejera portavoz jefe jefa
responsable delegado delegada subdirector subdirectora viceministro viceministra titular comisario comisaria concejal
""".split())
_PERSONAS = frozenset("""
víctima autor autora escritor escritora actor actriz cantante candidato candidata líder juez jueza alcalde alcaldesa
gobernador gobernadora diputado diputada senador senadora entrenador entrenadora técnico jugador jugadora piloto piloto
rey reina príncipe princesa papa obispo hijo hija hermano hermana padre madre esposo esposa abogado abogada médico médica
detenido detenida acusado acusada ganador ganadora dueño dueña fundador fundadora propietario propietaria
""".split())
_TITULADO = frozenset("""
titulado titulada titulados tituladas llamado llamada llamados llamadas denominado denominada apodado apodada conocido
conocida conocidos conocidas
""".split())
_ORDINALES = re.compile(r"(?:primer|segund|tercer|cuart|quint|sext|séptim|octav|noven|décim|últim|penúltim)[oa]s?$|(?:primer|tercer)$")
_RELATIVOS = frozenset("que quien quienes cual cuales".split())
_ENTRE_SUJETO_Y_VERBO = frozenset("se no ya también tampoco nunca siempre casi solo sólo aún todavía jamás "
                                  "me te le les lo la los las nos".split())
_COLECTIVOS = frozenset("""
mayoría mitad resto parte conjunto grupo montón infinidad cantidad número serie totalidad minoría
porcentaje tercio cuarto docena par multitud variedad centenar millar sinfín tipo clase mayor
""".split())
# Tienen lectura de sustantivo («el no», «el sí»), pero tras un determinante casi nunca lo son
_NO_SUSTANTIVOS = frozenset("""
no sí si más menos bien mal ya antes después así tal casi solo sólo hoy gracias mil cien ciento doscientos
doscientas son van dé ve trescientos trescientas cuatrocientos cuatrocientas quinientos quinientas seiscientos seiscientas
setecientos setecientas ochocientos ochocientas novecientos novecientas mayor mayores menor menores mejor
mejores peor peores cerca frente encima debajo delante detrás dentro fuera alrededor través compas
""".split())
# Extranjerismos que no cambian en plural: «los inuit», «los samurái»
_INVARIABLES = frozenset("inuit samurái ronin ninja hutu tutsi maorí zulú sioux cherokee".split())
_NUMERALES = frozenset("un una dos tres cuatro cinco seis siete ocho nueve diez once doce veinte cien mil".split())
_DECENAS = frozenset("treinta cuarenta cincuenta sesenta setenta ochenta noventa".split())
_DET_PRONOMBRE = frozenset("este ese aquel otro mucho poco alguno ninguno varios".split())
_SER_PLURAL = frozenset("son eran fueron serán serían sean fueran fuesen".split())
_COPULATIVOS = frozenset("""
es son era eran fue fueron sea sean será serán sería serían está están estaba estaban estuvo estuvieron
esté estén estará estarán parece parecen parecía parecían pareció resulta resultan resultaba resultaban
resultó queda quedan quedaba quedó sigue siguen seguía ve ven veía luce lucen permanece permanecen
""".split())
_LEMAS_COPULATIVOS = frozenset("ser estar parecer resultar quedar permanecer seguir lucir".split())
_MODALES = frozenset("poder deber soler ir volver empezar comenzar tener acabar llegar parecer querer".split())
# «Se mostró optimista», «se siente cansada», «se volvió famosa»
_LEMAS_REFLEXIVOS = frozenset("""
mostrar sentir volver poner quedar encontrar hallar mantener declarar considerar hacer ver creer
""".split())
# Atributos que también son sustantivos y no tienen por qué concordar: «la jefa es médico»
_COMO_NOMBRE = frozenset("""
médico médicos técnico técnicos político políticos músico físico químico matemático crítico mecánico académico
científico arquitecto sinónimo sinónimos vecino vecinos víctima público secreto líquido sólido gas cristal plástico
español inglés francés alemán italiano portugués latín árabe chino japonés ruso griego catalán gallego euskera
varón macho hembra puro soldado militar
""".split())
# Sujetos que nombran a una persona de cualquier sexo
_EPICENOS = frozenset("víctima persona figura criatura pareja bebé gente estrella autoridad majestad excelencia".split())
_INTENSIFICAN = frozenset("""
muy tan más menos bastante demasiado súper super sumamente realmente poco extremadamente verdaderamente
""".split())
_ADVERBIOS_GRADO = frozenset("""
muy tan bastante demasiado algo realmente sumamente totalmente completamente súper super más menos poco
bien mal especialmente increíblemente verdaderamente extremadamente relativamente un siempre todavía aún ya
casi tremendamente
""".split())


def _concuerda(g1: str, n1: str, g2: str, n2: str) -> bool:
    return (g1 == "C" or g2 == "C" or g1 == g2) and (n1 == n2 or "N" in (n1, n2))


def _a_tonica(palabra: str) -> bool:
    """«agua», «aula», «hacha», «águila», «hambre»: femeninos que llevan «el» en singular."""
    p = palabra.lower()
    if p.startswith(("á", "há")):
        return True
    if not p.startswith(("a", "ha")):
        return False
    silabas = len(re.findall(r"[aeiouáéíóú]+", p))
    return silabas == 2 and not re.search(r"[áéíóú]", p) and p[-1] in "aeiouns"


def _genero_numero(g: str, n: str) -> str:
    genero = {"M": "masculino", "F": "femenino"}.get(g, "")
    numero = {"S": "singular", "P": "plural"}.get(n, "")
    return " ".join(x for x in (genero, numero) if x)


def _igualar(original: str, sugerencia: str) -> str:
    if original[:1].isupper():
        return sugerencia[:1].upper() + sugerencia[1:]
    return sugerencia


_RE_ORDINAL = re.compile(r"(?:ésimo|décimo)s?$", re.IGNORECASE)


_COPULAS_SUJETO = frozenset("es son era eran fue fueron está están estaba estaban parece parecen parecía resulta resultan".split())
# «Se venden casas»: con «se», lo vendido es el sujeto. «Me gustan los perros»: también lo que gusta
_A_I = str.maketrans("áéíóú", "aeiou")
_COLECTIVOS_SIN = frozenset(x.translate(_A_I) for x in _COLECTIVOS)             # «la mayoria de los alumnos»
_SE_PASIVO = frozenset("""
solicitar necesitar contratar buscar
vender alquilar rentar comprar reparar arreglar hacer dar ofrecer aceptar impartir realizar usar utilizar requerir permitir
prohibir admitir servir fabricar imprimir traspasar cambiar publicar
""".split())
_COMO_GUSTAR = frozenset("""
gustar quedar faltar sobrar doler encantar interesar importar bastar fascinar molestar preocupar disgustar
""".split())
_SUJETO_DETRAS = frozenset("existir consistir ocurrir suceder constar bastar faltar surgir".split())
_RE_TU = re.compile(r"\b(?:tú|te|ti|contigo|tu|tus|tuy[oa]s?|vos)\b", re.IGNORECASE)


class ReglasConcordancia(ReglasSintagma):
    """Se mezcla con ReglasContexto; necesita self._morfo (Morfologia) disponible."""

    # «En su mayoría jóvenes», «a veces colérico»: el adjetivo no va con ese sustantivo
    _NO_NUCLEOS = _NO_SUSTANTIVOS | _INVARIABLES | frozenset(
        "mayoría minoría mitad veces vez ocasiones parte partes resto totalidad ejemplo menudo".split())
    _TEMPORALES = _TEMPORALES
    _DETERMINANTES = _DET
    _NUMEROS_LISTA = _NUMERALES
    _tonica = staticmethod(_a_tonica)
    _texto = ""
    _uno_solo = False                                        # ¿el determinante es «un», «este», «su»…?

    @staticmethod
    def _determinante(familia: str, g: str, n: str) -> str | None:
        return _FAMILIAS.get(familia, {}).get((g, n))

    def _concordancia(self, t, a, b, agregar):
        m = getattr(self, "_morfo", None)
        if m is None or not m.disponible:
            return
        tokens = [(x.group(), x.start(), x.end()) for x in RE_TOKEN.finditer(t, a, b)]
        if len(tokens) < 2:
            return
        self._det_sustantivo(m, t, tokens, agregar)
        self._que_exclamativo(m, t, tokens, agregar)
        self._grupo_nominal(m, t, tokens, _DET, agregar)
        self._sujeto_verbo(m, t, tokens, agregar)
        self._verbo_antes(m, t, tokens, agregar)
        self._segunda_por_tercera(m, t, tokens, agregar)

    def _que_exclamativo(self, m, t, tokens, agregar):
        """«¡Qué famoso es la época!» → «famosa»: el adjetivo va con el sujeto, que viene después."""
        if len(tokens) < 5 or tokens[0][0].lower() not in ("qué", "que") or tokens[2][0].lower() not in _COPULAS_SUJETO:
            return
        if tokens[0][0].lower() == "que" and t[max(0, tokens[0][1] - 1):tokens[0][1]] != "¡":
            return
        r = self._grupo_con_det(m, t, tokens, 3)
        palabra, a, b = tokens[1]
        lecturas = m.adjetivo(palabra.lower())
        if r is None or r[1] not in ("M", "F") or r[2] not in ("S", "P") or not lecturas or not palabra.islower() or \
                m.sustantivo(palabra.lower()) and not any(l[1] == r[2] for l in lecturas):
            return
        _, g, n, nucleo = r
        if any(_concuerda(g, n, ga, na) for ga, na, _ in lecturas):
            return
        forma = self._flexion_adjetivo(m, lecturas, g, n)
        if forma and forma != palabra:
            agregar(a, b, "gramatica", f"El adjetivo no concuerda con «{nucleo}» ({_genero_numero(g, n)}): «{forma}».",
                    "CTX_CONCORDANCIA_ADJETIVO", [forma], "Concordancia")

    def _verbo_antes(self, m, t, tokens, agregar):
        """El sujeto detrás del verbo: «Se vende casas» → «Se venden», «Nos queda pocos días» → «quedan»,
        «me gusta los perros» → «gustan»."""
        for i in range(len(tokens) - 2):
            clitico, v = tokens[i][0].lower(), tokens[i + 1][0]
            if clitico not in ("se", "me", "te", "le", "nos", "les") or not v.islower() or \
                    not (self._pegados(t, tokens, i, i + 1) and self._pegados(t, tokens, i + 1, i + 2)):
                continue
            verbos = [x for x in m.verbos(v) if x.persona == "3" and x.numero == "S" and x.clave[2] in "IS"]
            lemas = {x.lema for x in verbos}
            if not verbos or not lemas & (_SE_PASIVO if clitico == "se" else _COMO_GUSTAR):
                continue
            if i and tokens[i - 1][0].lower() in ("que", "quien", "él", "ella", "usted", "lo", "no") and clitico == "se" or \
                    i and clitico == "se" and self._info(m, tokens[i - 1][0]).sust and self._pegados(t, tokens, i - 1, i):
                continue                                     # «la tienda se vende muebles»: hay otro sujeto
            k = i + 2
            con_det = tokens[k][0].lower() in _DET and _DET[tokens[k][0].lower()][2] == "P" or \
                tokens[k][0].lower() in _NUMERALES - {"un", "una"}
            if con_det:
                k += 1
            if k >= len(tokens) or not self._pegados(t, tokens, k - 1, k) or not tokens[k][0].islower():
                continue
            if tokens[k][0] in _TEMPORALES and not (clitico != "se" and lemas & {"quedar", "faltar", "sobrar"}):
                continue                                     # «Me gusta los domingos dormir hasta tarde»
            x = self._info(m, tokens[k][0])
            if {n for _, n in x.sust} != {"P"} or x.personas or x.cats & FUNCION or "ORG" in x.cats or \
                    any(not r[2].startswith("P:") for r in x.adj):
                continue
            if k + 1 < len(tokens) and self.es_infinitivo(tokens[k + 1][0].lower()):
                continue
            formas = list(dict.fromkeys(f for f in (m.flexionar(x.lema, x.clave[:5] + "P" + x.clave[6:])
                                                    for x in verbos if x.lema in _SE_PASIVO | _COMO_GUSTAR) if f))
            if formas:
                agregar(tokens[i + 1][1], tokens[i + 1][2], "gramatica",
                        f"El verbo va en plural, como «{tokens[k][0]}»: «{tokens[i][0]} {formas[0]}…».",
                        "CTX_CONCORDANCIA_VERBO", formas[:2], "Concordancia")

    def _segunda_por_tercera(self, m, t, tokens, agregar):
        """«La organización insistes en…», «Existes un consenso»: el verbo está en segunda persona y el
        sujeto es de tercera (solo si en el párrafo nadie habla de tú)."""
        for j, (w, a, b) in enumerate(tokens):
            p = w.lower()
            if len(p) < 4 or not p.endswith("s") or w[1:] and not w[1:].islower():
                continue
            verbos = m.verbos(p)
            if not verbos or any(x.persona != "2" or x.numero != "S" for x in verbos) or \
                    any(l[0] != "V" for l in m.lecturas(p)) or \
                    j + 1 >= len(tokens) or _RE_TU.search(t[:a] + t[b:]):
                continue
            siguiente = tokens[j + 1][0].lower()
            detras = verbos[0].lema in _SUJETO_DETRAS and siguiente in _DET | {"no": 0}.keys() and (
                j == 0 or tokens[j - 1][0].lower() in ("no", "que", "también") or t[max(0, a - 2):a].strip() in (",", "¿"))
            delante = False
            if not detras and j and not w[:1].isupper():
                for i in range(max(0, j - 7), j):
                    r = self._sujeto(m, t, tokens, i) if i == 0 or self._abre_sujeto(t, tokens, i) else None
                    if r and r[0] == j and (r[4] is not None or tokens[i][0][:1].isupper()) and r[2] == "S":
                        delante = True
                        break
            if not detras and not delante:
                continue
            formas = list(dict.fromkeys(f for f in (m.flexionar(x.lema, x.clave[:4] + "3S" + x.clave[6:]) for x in verbos
                                                    if x.clave[2] != "M") if f))
            if formas:
                agregar(a, b, "gramatica", f"El verbo está en segunda persona (tú) y el sujeto es de tercera: "
                        f"«{_igualar(w, formas[0])}».", "CTX_CONCORDANCIA_VERBO", [_igualar(w, f) for f in formas[:2]],
                        "Concordancia")

    # ------------------------------------------------------------------
    def _forma(self, m, palabra: str) -> str | None:
        """La palabra en minúscula si el léxico la conoce; si no, su corrección cuando es una sola
        y obvia (una confusión de letras o una tilde): «gefe» → «jefe», «mision» → «misión»,
        «parrece» → «parece», «dóctor» → «doctor». Así una falta no esconde la concordancia."""
        p = palabra.lower()
        if m.conocida(p):
            return p
        if len(p) < 3 or not p.isalpha() or not hasattr(self, "_valida"):
            return None
        candidatas = [c.lower() for c in variantes_confusion(p, self._valida, 2)]
        candidatas += [c for c in self._con_tilde(p) if c != p] if hasattr(self, "_con_tilde") else []
        sin = p.translate(_SIN_TILDE)
        if sin != p and self._valida(sin):
            candidatas.append(sin)
        candidatas = [c for c in dict.fromkeys(candidatas) if m.conocida(c)]
        return candidatas[0] if len(candidatas) == 1 else None

    def _sustantivo_tras_det(self, m, det: str, palabra: str, es_articulo: bool = False, nominal: bool = False):
        """(géneros y números del sustantivo, ¿concuerda?) o None si la palabra no es claramente un
        sustantivo tras ese determinante. es_articulo: «la», «los» y «las» no pueden ser pronombres."""
        if not palabra.isalpha() or palabra.lower() in _NO_SUSTANTIVOS or _RE_ORDINAL.search(palabra):
            return None                                      # «la nonagésimo tercera edición»
        if palabra[:1].isupper():
            if not palabra[1:].islower() or palabra in NOMBRES_MUY_CONOCIDOS or \
                    self._nombre_propio(m, palabra) or m.frecuencia(palabra.lower()) < 10:
                return None                                  # «la Familia» sí; «el Valencia», «los Taira», no
        palabra = self._forma(m, palabra)
        if palabra is None:
            return None
        sust = m.sustantivo(palabra)
        _, dg, dn = _DET[det]
        if not sust and nominal and det in ("el", "la", "los", "las", "un", "una", "unos", "unas") and any(
                (l.startswith("P:") or len(palabra) > 5) and _concuerda(dg, dn, g, n)
                for g, n, l in m.adjetivo(palabra)):
            return {(dg, dn)}, True                          # «el ofendido se veía…», «los renovadores atribuyen…»
        if not sust:
            return None
        cats = m.categorias(palabra)
        if any(c in cats for c in ("OCC", "OCS", "OSP", "OPP", "OPI", "OPR", "OPD", "OPT", "OPX", "OP0")):
            return None                                      # también conjunción, preposición o pronombre
        if any(_concuerda(dg, dn, g, n) for g, n in sust):
            return sust, True
        if any(_concuerda(dg, dn, g, n) for g, n, _ in m.adjetivo(palabra)):
            return sust, True                                # «la grande», «los demás»
        if det in ("la", "las", "los") and "V" in cats and not es_articulo:
            return None                                      # «la ahorro»: también «la (pronombre) + verbo»
        if det in _EL_ANTE_A_TONICA and ("F", "S") in sust and _a_tonica(palabra):
            return sust, True                                # «el agua», «un hacha»
        return sust, False

    def _det_sustantivo(self, m, t, tokens, agregar):
        for i in range(len(tokens) - 1):
            w, wa, wb = tokens[i]
            det = w.lower()
            if det not in _DET or (w[1:] and not w[1:].islower()):
                continue
            s, sa, sb = tokens[i + 1]
            if t[wb:sa] != " " or len(s) < 2:
                continue                                     # «la z se pronuncia…»: letras sueltas
            siguiente = tokens[i + 2][0] if i + 2 < len(tokens) else ""
            if s[:1].isupper() and (siguiente[:1].isupper() or i > 0 and tokens[i - 1][0][:1].isupper() or
                                    re.match(r"\.\w", t[sb:sb + 2])):
                continue                                     # «el Primavera Sound», «Mar del Plata»: nombres
            if siguiente.lower() == "a" and i + 3 < len(tokens) and tokens[i + 3][0].lower() == s.lower():
                continue                                     # «el mano a mano», «el cara a cara»
            if self._es_compuesta(m, t, tokens, i + 1):
                continue                                     # «El saca puntas»: es «el sacapuntas»
            if det == "tu" and any(v.persona == "2" for v in m.verbos(s.lower())):
                continue                                     # «Tu amas…» es «Tú amas» (otra regla)
            if "/" in t[max(0, wa - 1):sb + 1] or s.lower() in _INVARIABLES:
                continue                                     # «al/la trabajador/a», «los inuit»
            if det in ("un", "una") and i > 0 and tokens[i - 1][0].lower() in ("y", "e"):
                continue                                     # «treinta y un representantes»
            if _DET[det][0] in ("este", "ese", "aquel") and s in ("tarde", "noche", "mañana", "semana", "vez"):
                nuevo = _FAMILIAS[_DET[det][0]][("F", "S")]
                if nuevo != det and siguiente.lower() not in ("o", "más"):
                    agregar(wa, wb, "gramatica", f"«{s}» es femenino: «{nuevo} {s}».",
                            "CTX_CONCORDANCIA_DETERMINANTE", [_igualar(w, nuevo)], "Concordancia")
                continue
            if _DET[det][0] in _DET_PRONOMBRE:
                cats = m.categorias(s.lower())
                if "V" in cats or "ORG" in cats or "P" in cats or "A" in cats and (
                        det == "poco" or not m.sustantivo(s.lower())):
                    continue                                 # «Estas son las reglas», «otra hoy», «poco brillantes»
            if _DET[det][0] in ("este", "ese", "aquel") and i > 0 and \
                    tokens[i - 1][0].lower() in ("sean", "son", "es", "sea", "era", "eran", "fueran", "fuesen", "fue"):
                continue                                     # «sean estos montañas, ríos…»: pronombre
            r = self._sustantivo_tras_det(m, det, s, det in ("la", "los", "las") and
                                          self._es_articulo(m, t, tokens, i))
            if r is None or r[1]:
                continue
            sust = r[0]
            fam, dg, dn = _DET[det]
            objetivos = {(g if g != "C" else dg, n if n != "N" else dn) for g, n in sust}
            if len(objetivos) != 1:
                continue
            g, n = objetivos.pop()
            if g == "C":
                g = "M"                                      # «mis cliente» → «mi» (mi, tu, su no cambian)
            nuevo = _FAMILIAS.get(fam, {}).get((g, n))
            if not nuevo or nuevo == det:
                continue
            nuevo = _igualar(w, nuevo)
            plural = m.plural(s) if dn == "P" and n == "S" and s.islower() and m.conocida(s) and dg in (g, "C") else None
            if plural:                                       # «los razón»: «la razón» o «las razones»
                opciones = [f"{nuevo} {s}", f"{w} {plural}"]
                if self._piden_plural(m, t, tokens, i):
                    opciones.reverse()
                agregar(wa, sb, "gramatica", f"«{w}» es plural y «{s}», singular: «{opciones[0]}» o «{opciones[1]}».",
                        "CTX_CONCORDANCIA_DETERMINANTE", opciones, "Concordancia")
                continue
            agregar(wa, wb, "gramatica",
                    f"«{w}» no concuerda con «{s}», que es {_genero_numero(*next(iter(sust)))}: «{nuevo} {s}».",
                    "CTX_CONCORDANCIA_DETERMINANTE", [nuevo], "Concordancia")

    def _piden_plural(self, m, t, tokens, i) -> bool:
        """Tras «los razón», ¿lo demás está en plural? («todos los alumno llegaron», «los casa blancas»)"""
        if i and tokens[i - 1][0].lower() in ("todos", "todas", "ambos", "ambas", "unos", "unas") or i > 1 and \
                tokens[i - 1][0].lower() == "de" and tokens[i - 2][0].lower() in ("uno", "una", "algunos", "algunas",
                                                                                  "muchos", "muchas", "varios", "varias"):
            return True
        if i + 2 >= len(tokens) or not self._pegados(t, tokens, i + 1, i + 2):
            return False
        k = i + 2
        while k < len(tokens) - 1 and tokens[k][0].lower() in ("se", "no", "ya", "me", "te", "le", "les", "nos", "muy", "más"):
            k += 1
        x = self._info(m, tokens[k][0])
        if x.adj and not x.sust and not x.personas:
            return {n for _, n, _ in x.adj} == {"P"}
        return bool(x.personas) and not x.sust and not x.adj and x.personas <= {("3", "P"), ("1", "P")}

    def _articulo_que_va(self, t, fin: int) -> str | None:
        """«la», «los» o «las» si el sustantivo que empieza tras la posición fin no admite «el»."""
        m = self._morfo_disponible()
        if m is None:
            return None
        tokens = [(x.group(), x.start(), x.end()) for x in RE_TOKEN.finditer(t, fin, fin + 60)][:3]
        posibles = None
        for w, _, _ in tokens:
            x = self._info(m, w)
            if w.lower() in _NUMERALES - {"un", "una"}:
                posibles = {("M", "P"), ("F", "P")}
                continue
            if x.cats & FUNCION or "ORG" in x.cats or not (x.sust or x.adj) or w[:1].isupper():
                return None
            rasgos = x.sust | {(g, n) for g, n, _ in x.adj}
            posibles = {(g if g != "C" else pg, n if n != "N" else pn) for g, n in rasgos for pg, pn in
                        (posibles or {("M", "S"), ("M", "P"), ("F", "S"), ("F", "P")}) if _concuerda(g, n, pg, pn)}
            if x.sust:
                break
        if not posibles or ("M", "S") in posibles or len(posibles) != 1:
            return None
        if ("F", "S") in posibles and _a_tonica(tokens[0][0]):
            return None                                      # «de el agua» → «del agua»
        return _FAMILIAS["el"][posibles.pop()]

    def _es_articulo(self, m, t, tokens, i) -> bool:
        """¿«La», «los» o «las» (token i) son aquí artículo sin duda? Tras una preposición o un
        verbo no cabe el pronombre, que iría pegado («evitar los impacto», «evitarlos»); y si lo
        que sigue al sustantivo es su adjetivo o el verbo, tampoco («la macho se hace cargo»)."""
        previo = tokens[i - 1][0].lower() if i and self._pegados(t, tokens, i - 1, i) else ""
        if previo == "que" and any(x[0].lower() in ("más", "menos", "mejor", "peor", "mayor", "menor", "mas")
                                   for x in tokens[max(0, i - 5):i - 1]) and (
                i + 2 >= len(tokens) or re.search(r"[.,;:!?)]", t[tokens[i + 1][2]:tokens[i + 2][1]])):
            return True                                      # «La prueba es más larga que la libro.»
        if previo in PREPOSICIONES - {"para", "según", "sobre", "bajo", "entre"} or self.es_infinitivo(previo):
            return True
        if previo:
            x = self._info(m, previo)
            if (x.personas or x.cats & {"I", "G"}) and not x.sust and not x.adj and not x.cats & FUNCION:
                return True
            if x.participio and i > 1 and any(v.lema == "haber" for v in m.verbos(tokens[i - 2][0].lower())):
                return True                                  # «han rebajado la garantías»
        s = self._info(m, tokens[i + 1][0])
        if self._sigue_un_verbo(m, tokens, i + 1):
            return True
        # «si los cosas se hacen bien»: el subjuntivo («que los cosas») pide «que», «no», «ojalá»…
        if not any(v.clave[2] != "S" for v in m.verbos(s.forma or "")) and previo not in (
                "que", "no", "ojalá", "quizá", "quizás", "aunque", "cuando", "como", "donde", "me", "te", "se", "nos"):
            return True
        if i + 2 < len(tokens) and self._pegados(t, tokens, i + 1, i + 2):
            y = self._info(m, tokens[i + 2][0])
            return "A" in y.cats and not y.sust and not y.personas and "ORG" not in y.cats and \
                any(_concuerda(g, n, ga, na) for g, n in s.sust for ga, na, _ in y.adj)
        return False

    # ------------------------------------------------------------------
    def _abre_sujeto(self, t, tokens, i) -> bool:
        """¿Puede empezar un sujeto en i? (al principio, tras una coma o un «que», «porque»…;
        tras «todos» / «ambos» solo si ese también abre el sujeto: no en «a todos los clientes»)."""
        if i == 0:
            return True
        previa, _, pb = tokens[i - 1]
        if previa == "y" and i >= 2 and tokens[i - 2][0].lower() in _DECENAS:
            return False                                     # «los cuarenta y ocho condados»
        if tokens[i][0].isdigit() or tokens[i][0].lower() in _NUMERALES:
            k = i - 1                                        # «Al menos 23 empresas», «Alrededor de 6.000 tiendas»
            if previa.lower() in ("de", "a") and k > 0:
                k -= 1
            if tokens[k][0].lower() in ("menos", "alrededor", "más", "cerca", "casi", "unos", "unas", "solo", "sólo",
                                        "otros", "otras", "los", "las"):
                k -= tokens[k][0].lower() in ("menos", "más") and k > 0 and tokens[k - 1][0].lower() in ("al", "por", "lo")
                return k == 0 or bool(re.search(r"[,;:.!?]", t[tokens[k - 1][2]:tokens[k][1]]))
        if re.search(r"[,;:(]", t[pb:tokens[i][1]]):
            return True
        p = previa.lower()
        if p in _AHORA and tokens[i][0].lower() in _DET and self._pegados(t, tokens, i - 1, i) and i >= 2 and \
                tokens[i - 2][0].lower() in ("y", "e", "que", "pero", "porque", "aunque"):
            abre = self._abre_sujeto(t, tokens, i - 1)       # «y ahora la gente ya no se rasga…»
            self._quiza_varios = False
            return abre
        if p == "bien" and i >= 2 and tokens[i - 2][0].lower() == "si":
            return True                                      # «Si bien la demanda…»
        if p in ("quien", "quienes", "cual", "cuales") and i >= 2:
            return True                                      # «a quien los renovadores atribuyen…»
        if tokens[i][0].lower().startswith("cuy"):
            return p not in PREPOSICIONES                    # «cuyas aguas invitan…» (no «en cuyas aguas vive…»)
        if p in _TITULOS and t[pb:tokens[i][1]].strip() == ".":     # «El Sr. Gómez y la Sra. López firmaron»
            k = i - 1
            k -= k > 0 and tokens[k - 1][0].lower() in ("el", "la", "al", "del", "un", "una")
            return self._abre_sujeto(t, tokens, k)
        if re.search(r"[.!?]", t[pb:tokens[i][1]]):
            return True                                      # «…del cansancio. mis hermanos debe…»
        if tokens[i][0][:1].isupper() and tokens[i][0].lower() in _DET and previa.islower() and \
                p not in PREPOSICIONES and i + 1 < len(tokens) and tokens[i + 1][0].islower():
            return True                                      # «…una galería de arte Mi tío se pusieron»: falta el punto
        if p == "tanto" and i == 2 and tokens[0][0].lower() == "mientras":
            return True                                      # «Mientras tanto la vecina…»
        if p in ("todos", "todas", "ambos", "ambas", "todo", "toda"):
            return self._abre_sujeto(t, tokens, i - 1)
        if p in ("y", "e") and i >= 2:
            # «se calienta mucho y los ventiladores hace…»: une oraciones. Si delante hay un
            # sustantivo, une sustantivos («los gatos y el perro juegan») y no es el sujeto entero
            m = getattr(self, "_morfo", None)
            anterior = tokens[i - 2][0]
            if not m:
                return False
            self._quiza_varios = (not self._hay_verbo_antes(m, tokens, i - 1) or not m.conocida(anterior) or
                                  bool(m.sustantivo(anterior.lower())) or
                                  anterior[:1].isupper() or anterior.lower() in _PRONOMBRES_TODOS or
                                  bool(re.search(r"[,;:]", t[tokens[i - 2][2]:tokens[i - 1][1]]))) and \
                not self._es_objeto(m, t, tokens, i - 1)
            return True
        return p in _ABREN_SUJETO or self._sin_verbo_antes(t, tokens, i)

    def _es_objeto(self, m, t, tokens, y) -> bool:
        """«Creó el concurso y la máquina…», «murieron dos jóvenes y otras dos personas…»: lo que hay antes de la
        «y» es de la oración anterior, que ya tiene su verbo, y no forma parte del sujeto siguiente."""
        verbo = False
        for k in range(y - 1, -1, -1):
            hueco = t[tokens[k][2]:tokens[k + 1][1]]
            if re.search(r"[;:.!?¿¡()«»“”\"]", hueco) and not (tokens[k][0].isdigit() and tokens[k + 1][0].isdigit()) or \
                    "," in hueco:
                return verbo if k < y - 1 else False
            w = tokens[k][0].lower()
            x = self._info(m, tokens[k][0])
            if w in _RELATIVOS or w in ("y", "e", "o", "ni", "como", "donde", "cuando", "si", "porque", "aunque", "mientras"):
                return False
            if x.tercera and not (x.sust or x.adj or x.cats & FUNCION or "ORG" in x.cats) and w not in _DET and y - k >= 2:
                verbo = True
        return verbo

    def _sin_verbo_antes(self, t, tokens, i) -> bool:
        """«Por fin mi abuela empezaron», «Además de estos actos los concejales sufre»: desde que
        empieza la oración no hay verbo, y lo de antes no pide que siga un sustantivo."""
        m = self._morfo
        previa = tokens[i - 1][0].lower()
        if tokens[i][0].lower() not in _DET or previa in PREPOSICIONES or previa in _DET or \
                previa in ("y", "e", "o", "u", "ni", "como", "más", "menos", "tan", "tanto", "no", "ni", "sea", "es") or \
                not self._pegados(t, tokens, i - 1, i):
            return False
        for k in range(i - 1, max(-1, i - 9), -1):
            x = self._info(m, tokens[k][0])
            w = tokens[k][0].lower()
            if w in ("que", "porque", "aunque", "mientras", "si", "pues") and k < i - 1:
                return True                                  # «observó que además de estos actos los…»
            if w in ("y", "e", "ni", "que", "o") or not x.forma and not tokens[k][0][:1].isdigit():
                return False
            antes = tokens[k - 1][0].lower() if k else ""
            if (x.personas or x.cats & {"I", "G"}) and not x.cats & FUNCION and "ORG" not in x.cats and \
                    not (x.sust and (antes in _DET or antes in PREPOSICIONES)):
                return False
            if k == 0 or re.search(r"[,;:.!?¿¡]", t[tokens[k - 1][2]:tokens[k][1]]):
                return True
        return False

    @staticmethod
    def _hay_verbo_antes(m, tokens, i) -> bool:
        """¿Hay un verbo conjugado antes de la «y»? (entonces une dos oraciones). No cuentan las
        palabras que también son preposición o conjunción («Entre vosotros y ellos…»)."""
        for k in range(max(0, i - 6), i):
            p = tokens[k][0].lower()
            if m.verbos(p) and not any(c.startswith(("OSP", "OCC", "OCS")) for c in m.categorias(p)) and not (
                    m.sustantivo(p) and k and (tokens[k - 1][0].lower() in _DET or m.adjetivo(tokens[k - 1][0]) or
                                               tokens[k - 1][0].lower() in PREPOSICIONES)):
                return True                                  # («la principal diferencia» no es un verbo)
        return False

    def _sujeto(self, m, t, tokens, i):
        """Si en i empieza un sujeto, devuelve (fin del sujeto, género, número, texto, núcleo)."""
        w, wa, _ = tokens[i]
        lw = w.lower()
        if not self._abre_sujeto(t, tokens, i):
            return None
        if lw in _PRONOMBRES_SUJETO:
            g, n = _PRONOMBRES_SUJETO[lw]
            return i + 1, g, n, w, None
        if lw in ("al", "del"):
            return None                                      # «Al final se tuvieron…»
        if lw in _NUMERALES - {"un", "una"} or lw in ("ambos", "ambas") or w.isdigit() and w != "1":
            k = i + 1                                        # «Nueve países de la OPEP», «23 empresas»
            while k < len(tokens) and tokens[k][0].isdigit() and self._pegados(t, tokens, k - 1, k):
                k += 1
            x = self._info(m, tokens[k][0]) if k < len(tokens) and self._pegados(t, tokens, k - 1, k) else None
            if not x or ("P" not in {n for _, n in x.sust}) or x.cats & FUNCION or x.tercera or x.adj or \
                    tokens[k][0].lower() in _TEMPORALES or tokens[k][0].lower() in _MEDIDAS:
                return None                                  # «Tres votaron», «Veinte años dura»
            g = next(g for g, n in x.sust if n == "P")
            j = self._saltar_adjetivos(m, t, tokens, k + 1, g, "P")
            fin = self._complementos(m, t, tokens, j, "P", tokens[k][0])
            return fin and (fin, g, "P", t[wa:tokens[fin - 1][2]], tokens[k][0])
        tras_que = i > 0 and tokens[i - 1][0].lower() in ("que", "porque", "aunque", "mientras", "si", "pero", "pues") and \
            self._pegados(t, tokens, i - 1, i) and w.islower() and not self._en_comparacion(tokens, i)
        if (i == 0 or tras_que or self._tras_introduccion(m, t, tokens, i)) and lw not in _DET and lw not in _TITULOS and \
                len(lw) > 3 and i + 1 < len(tokens):
            x = self._info(m, w)                             # «Fuentes de la dirección cuestionó»
            s = tokens[i + 1][0]
            if {n for _, n in x.sust} == {"P"} and not (x.personas or x.cats & FUNCION or "ORG" in x.cats) and \
                    not any(l != lw for _, _, l in x.adj) \
                    and lw not in _TEMPORALES and lw not in _MEDIDAS and lw not in _NO_SUSTANTIVOS and (
                        not self._nombre_propio(m, w) or w.islower() or m.frecuencia(lw) >= 12 and (
                            s in ("de", "del", "como", "para", "con") or
                            any(n == "P" for _, n, _ in self._info(m, s).adj) and not self._info(m, s).personas)):
                g = next(iter(x.sust))[0]
                j = self._saltar_adjetivos(m, t, tokens, i + 1, g, "P")
                fin = self._complementos(m, t, tokens, j, "P", w)
                if i == 0 or fin and fin > i + 1:
                    return fin and fin > i + 1 and (fin, g, "P", t[wa:tokens[fin - 1][2]], w) or None
        if lw in _DET and i + 1 < len(tokens):
            if self._en_comparacion(tokens, i):
                return None                                  # «más gráfico que sus compañeros fue…»
            r = self._grupo_con_det(m, t, tokens, i)
            if r is None or r[3].lower() in _TEMPORALES and not (
                    r[3].lower() in ("momento", "jornada", "temporada", "época", "hora", "ocasión") and
                    r[0] < len(tokens) and any(v.lema in ("ser", "estar") and v.numero == r[2]
                                               for v in m.verbos(tokens[r[0]][0].lower()))) and not any(
                                                   w2.lower() == "sido" for w2, _, _ in tokens[r[0] + 1:r[0] + 3]):
                return None                                  # («el momento es delicado» sí es sujeto)
            j, g, n, s = r
            self._coordinado = None
            fin = self._complementos(m, t, tokens, j, n, s)
            if self._coordinado:                             # «sus emisoras y los profesionales están preparados»
                g = "M" if g == "M" else "C"
                self._quiza_varios = self._quiza_varios or self._coordinado == "S"
            return fin and (fin, g, n, t[wa:tokens[fin - 1][2]], s)
        # «don Ramiro», «la doctora Pérez»: título + nombre
        if lw in _TITULOS and i + 1 < len(tokens) and tokens[i + 1][0][:1].isupper() \
                and tokens[i + 1][0][1:].islower():
            j = i + 2
            while j < len(tokens) and tokens[j][0][:1].isupper() and tokens[j][0][1:].islower():
                j += 1
            return j, _TITULOS[lw], "S", t[wa:tokens[j - 1][2]], None
        # Nombre propio del diccionario («Andrés se negaron», «Ana terminaron»). Al empezar la
        # oración, una palabra desconocida con mayúscula suele ser una falta («Kuando quieren»)
        nombres = self._nombres() if hasattr(self, "_nombres") else frozenset()
        if w[:1].isupper() and w[1:].islower() and len(w) > 2 and \
                (w in nombres or w in NOMBRES_DE_PILA and "P" not in {n for _, n in m.sustantivo(lw)} or
                 not m.conocida(lw) and i > 0 and self._valida(w)):
            if lw in _DET or lw in _PRONOMBRES_SUJETO or lw in _ABREN_SUJETO:
                return None
            if i + 1 < len(tokens) and tokens[i + 1][0][:1].isupper():
                return None                                  # «Ana Flores»: puede seguir el nombre
            return i + 1, "C", "S", w, None
        return None

    def _tras_introduccion(self, m, t, tokens, i) -> bool:
        """«Según un portavoz de la agencia, residentes de la zona bloquearon…»: el sujeto, sin determinante,
        viene tras un complemento con preposición que abre la oración."""
        if i < 3 or not tokens[i][0].islower() or t[tokens[i - 1][2]:tokens[i][1]] != ", " or \
                tokens[0][0].lower() not in PREPOSICIONES | {"según"}:
            return False
        for k in range(1, i):
            if not self._pegados(t, tokens, k - 1, k):
                return False
            x = self._info(m, tokens[k][0])
            if x.personas and not (x.sust or x.adj or x.cats & FUNCION) or tokens[k][0].lower() in _RELATIVOS:
                return False
        return True

    def _grupo_con_det(self, m, t, tokens, i):
        """Lee «los tres viejos amigos», «una gama muy variada», «el presidente Vladimir Putin» desde
        el determinante i: (fin, género, número, sustantivo) o None. El número es «N» si el
        determinante y el sustantivo no se ponen de acuerdo."""
        det = tokens[i][0].lower()
        if det not in _DET:
            return None
        _, dg, dn = _DET[det]
        k = i + 1
        while k < len(tokens) and (tokens[k][0].lower() in _NUMERALES or tokens[k][0].isdigit() or
                                   tokens[k][0] in _TRAS_DET):
            k += 1                                           # «los 1.300 atletas», «otros muchos animales»
        if k + 3 < len(tokens) and tokens[k + 1][0] in ("y", "e", "o") and self._info(m, tokens[k][0]).adj and \
                self._info(m, tokens[k + 2][0]).adj and self._info(m, tokens[k + 3][0]).sust and \
                not self._info(m, tokens[k + 3][0]).personas - {("1", "S")} and \
                all(self._pegados(t, tokens, q, q + 1) for q in range(k, k + 3)):
            k += 2                                           # «este espinoso y aromático arbusto»
        while k + 1 < len(tokens) and self._pegados(t, tokens, k - 1, k) and self._pegados(t, tokens, k, k + 1):
            x, y = self._info(m, tokens[k][0]), self._info(m, tokens[k + 1][0])
            if _ORDINALES.match(tokens[k][0]) and y.sust and not y.cats & FUNCION and tokens[k + 1][0].islower() and any(
                    _concuerda(g, n, ga, na) for g, n in y.sust for ga, na, _ in x.adj):
                k += 1                                       # «la octava prueba se disputará»
                continue
            if not x.adj or not tokens[k][0].islower() or not tokens[k + 1][0].islower() or not (y.sust or y.adj) or y.cats & FUNCION or x.sust and (
                    y.adj or y.personas) or tokens[k + 1][0].lower() in _NO_SUSTANTIVOS:
                break
            k += 1                                           # «los viejos amigos», «la primera gran guerra»
        if k >= len(tokens) or not self._pegados(t, tokens, k - 1, k):
            return None
        s = tokens[k][0]
        r = self._sustantivo_tras_det(m, det, s, k > i + 1 or det in ("la", "los", "las") and
                                      self._es_articulo(m, t, tokens, i),
                                      k == i + 1 and s.islower() and self._empieza_verbo(m, tokens, k + 1))
        if r is None:
            return None
        generos = {g for g, n in r[0] if g != "C"}
        if r[1]:
            g, n = (next(iter(generos)) if len(generos) == 1 else dg), dn    # «el agua» es femenino
        else:
            numeros = {n for _, n in r[0]}
            if len(generos) > 1 or len(numeros) != 1:
                return None
            g, n = (next(iter(generos)) if generos else dg), (dn if dn in numeros else "N")
        self._uno_solo = det not in ("el", "la", "los", "las", "al", "del")
        j = self._saltar_adjetivos(m, t, tokens, k + 1, g, n)
        self._uno_solo = False
        while j < len(tokens) and (tokens[j][0][:1].isupper() or tokens[j][0].isdigit()) and \
                self._pegados(t, tokens, j - 1, j):
            j += 1                                           # «el río Quema», «el archivo FITS», «la línea 1»
        return j, g, n, s

    def _saltar_adjetivos(self, m, t, tokens, j, g, n) -> int:
        """Los adjetivos que siguen al sustantivo: «pequeñas», «muy traviesos», «frío y seco»."""
        while j < len(tokens) and self._pegados(t, tokens, j - 1, j):
            k = j
            if tokens[k][0].lower() in ("y", "e", "o") and k + 1 < len(tokens):
                k += 1
                if self._info(m, tokens[k][0]).sust and not self._uno_solo:
                    return j                                 # (sí en «un monarca joven y modernista»)
            k = self._saltar_grado(t, tokens, k)
            nuevo = self._saltar_adjetivo(m, tokens, k, g, n) if k < len(tokens) else k
            if nuevo == k:
                return j
            j = nuevo
        return j

    def _complementos(self, m, t, tokens, j, numero, nucleo) -> int | None:
        """Salta lo que acompaña al núcleo del sujeto y devuelve dónde debería ir el verbo: «de la
        popular calle de La Reina», «en la población», «la semana pasada», «, adoptada el año
        pasado,». None si no se puede leer con seguridad."""
        vueltas, desnudo = 0, False
        while j < len(tokens) and vueltas < 9:
            vueltas += 1
            hueco = t[tokens[j - 1][2]:tokens[j][1]]
            if hueco.strip() in (",", "(", "—", "–", "-"):
                q = self._tras_inciso(m, t, tokens, j, numero, hueco.strip())
                for _ in range(2):                           # «, José Luis Rodríguez, aunque fiel a su consigna, …»
                    if not q or q >= len(tokens) or t[tokens[q - 1][2]:tokens[q][1]] != ", " or \
                            self._empieza_verbo(m, tokens, q) or tokens[q][0].lower() in _DET or \
                            tokens[j][0].lower() in _DET or \
                            tokens[j][0][:1].isupper() and nucleo.lower() not in _CARGOS | _PERSONAS:
                        break                                # «pese a su avanzada edad, Balaguer, en una ocasión, fue…»
                    otro = self._tras_inciso(m, t, tokens, q, numero, ",")
                    if not otro:
                        break
                    q = otro
                return q
            if not self._pegados(t, tokens, j - 1, j):
                return j
            w = tokens[j][0].lower()
            if w in PREPOSICIONES:
                if nucleo.lower().translate(_A_I) in _COLECTIVOS_SIN and w == "de" or w == "como":
                    return None                              # «la mayoría de los alumnos llegaron»
                s = tokens[j + 1][0].lower() if j + 1 < len(tokens) else ""
                entre = w == "entre" and s and not (tokens[j + 1][0].islower() and s not in _DET and any(
                    n == "P" for _, n in self._info(m, s).sust))      # «entre sexos y sus críticas a…»: ya está completo
                if s in ("quien", "quienes") or s == "que" and w in ("en", "con", "de", "a", "por") or \
                        s in ("el", "la", "los", "las") and j + 2 < len(tokens) and \
                        tokens[j + 2][0].lower() in ("que", "cual", "cuales"):
                    return self._tras_relativo(m, t, tokens, j + 1 + (s in ("el", "la", "los", "las")))
                desnudo = s not in _DET and s.islower() and tokens[j + 1][0].islower() and w not in ("del", "al")
                j = self._termino(m, t, tokens, j)
                if j is None:
                    return None
                if entre and j + 1 < len(tokens) and tokens[j][0].lower() in ("y", "e"):
                    r = self._grupo_con_det(m, t, tokens, j + 1)     # «la final entre Francia y Alemania»
                    j = r[0] if r else self._termino(m, t, tokens, j)
                    if j is None:
                        return None
            elif w == "que" and nucleo.lower().translate(_A_I) not in _COLECTIVOS_SIN:
                return self._tras_relativo(m, t, tokens, j)
            elif w in ("y", "e", "o", "u") and numero == "S" and j + 1 < len(tokens) and (
                    desnudo and self._sustantivo_desnudo(m, tokens, j + 1) or
                    nucleo.lower() in _CARGOS and self._area(tokens, j)):
                j = self._termino(m, t, tokens, j)           # «productos de ocio y entretenimiento»
                if j is None:
                    return None
            elif w == "como" and j + 1 < len(tokens) and tokens[j + 1][0].lower() not in _DET:
                j = self._termino(m, t, tokens, j)           # «el debut de Hiddink como técnico»
                if j is None:
                    return None
            elif w in ("y", "e", "o", "u", "ni", "que", "como", "cual", "cuyo", "cuya", "cuyos", "cuyas", "donde"):
                repetida = w in ("y", "e", "o") and j + 1 < len(tokens) and tokens[j + 1][0].lower() in ("de", "del") and \
                    any(tokens[q][0].lower() in ("de", "del") for q in range(max(0, j - 5), j))
                if w not in ("y", "e", "o") or numero != "P" and not repetida or j + 1 >= len(tokens):
                    return None                              # «signos de relajación o de confianza»: dentro
                if tokens[j + 1][0].lower() in PREPOSICIONES:
                    j = self._termino(m, t, tokens, j + 1)
                elif tokens[j + 1][0][:1].isupper():
                    j += 1                                   # «los ciclistas Aitor y Unai Osa»
                    while j < len(tokens) and tokens[j][0][:1].isupper() and self._pegados(t, tokens, j - 1, j):
                        j += 1
                else:
                    r = self._grupo_con_det(m, t, tokens, j + 1)
                    if not r:
                        return None
                    j, self._coordinado = r[0], r[2]
                if not j:
                    return None
            elif w in ("ayer", "hoy", "anoche", "anteayer", "mañana", "ahora", "entonces", "aquí", "allí"):
                j += 1
            elif w in ("el", "la", "este", "esta", "ese", "esa") and j + 1 < len(tokens):
                k = j + 1                                    # «la semana pasada», «el pasado viernes»
                if tokens[k][0].lower() in ("pasado", "pasada", "próximo", "próxima", "mismo", "misma"):
                    k += 1
                if k >= len(tokens) or tokens[k][0].lower() not in _TEMPORALES:
                    return j
                j = k + 1
                if j < len(tokens) and tokens[j][0].lower() in ("pasado", "pasada", "próximo", "próxima"):
                    j += 1
            elif not self._info(m, w).forma and w.isalpha() and tokens[j][0].islower() and \
                    self._sigue_un_verbo(m, tokens, j):
                j += 1                                       # «el segundo gol rojiblanco sintetiza…»
            else:
                return j
        return j

    def _empieza_verbo(self, m, tokens, q) -> bool:
        """¿En q está el verbo, quizá con «no», «se», «ya» o un adverbio delante?"""
        while q < len(tokens) and (tokens[q][0].lower() in _ENTRE_SUJETO_Y_VERBO or tokens[q][0].endswith("mente")):
            q += 1
        return q < len(tokens) and self._info(m, tokens[q][0]).tercera and tokens[q][0].lower() not in _DET

    def _sustantivo_desnudo(self, m, tokens, k) -> bool:
        x = self._info(m, tokens[k][0])
        return tokens[k][0].islower() and bool(x.sust) and not x.tercera and not x.cats & FUNCION and \
            tokens[k][0].lower() not in _DET

    def _area(self, tokens, j) -> bool:
        """«Política Económica y Defensa de la Competencia»: el nombre de un departamento, no dos personas."""
        return all(w[:1].isupper() and self._valida(w.lower()) and w not in NOMBRES_DE_PILA
                   for w in (tokens[j - 1][0], tokens[j + 1][0]))

    def _tras_relativo(self, m, t, tokens, j) -> int | None:
        """«El informe que entregaron los alumnos contienen»: el verbo del sujeto es el segundo,
        después del de «que». None si hay otra conjunción o puntuación por medio."""
        primero = None
        for q in range(j + 1, min(len(tokens), j + 14)):
            if not self._pegados(t, tokens, q - 1, q):
                # «La escudería para la que pilota Marc Gené, fue la única…»: la coma sobra, el verbo es ese
                if primero is not None and q - primero > 1 and t[tokens[q - 1][2]:tokens[q][1]] == ", " and \
                        self._empieza_verbo(m, tokens, q):
                    return q
                return None
            w = tokens[q][0].lower()
            if w in ("que", "y", "e", "o", "u", "ni", "si", "cuando", "como", "porque", "donde", "mientras", "aunque",
                     "pero", "sino", "quien", "quienes", "cual", "cuales", "cuyo", "cuya", "cuanto", "según"):
                return None
            x = self._info(m, w)
            if not x.personas or x.cats & FUNCION or w in _DET or "ORG" in x.cats:
                continue
            previa = tokens[q - 1][0].lower()
            if x.sust and (previa in _DET or previa in PREPOSICIONES or primero is not None):
                continue
            if primero is None:
                primero = q
            elif not x.adj and previa not in PREPOSICIONES and x.tercera:
                k = q                                        # los pronombres van con el verbo
                while tokens[k - 1][0].lower() in _ENTRE_SUJETO_Y_VERBO and k - 1 > primero:
                    k -= 1
                return k if k - primero > 0 else None
        return None

    def _termino(self, m, t, tokens, j) -> int | None:
        """Lee preposición + grupo nominal desde la preposición j; devuelve el fin."""
        k = j + 1
        if k >= len(tokens) or not self._pegados(t, tokens, j, k):
            return None
        w = tokens[k][0].lower()
        if w in ("arriba", "abajo", "ayer", "hoy", "aquí", "allí", "allá", "enfrente", "atrás", "siempre", "antes",
                 "entonces", "ahora", "adelante", "adentro", "afuera", "fuera", "dentro"):
            return k + 1
        if w in ("todos", "todas", "ambos", "ambas") and k + 1 < len(tokens):
            k += 1
            w = tokens[k][0].lower()
        if self.es_infinitivo(w) and tokens[j][0].lower() in ("de", "para", "por", "sin", "a") and \
                not (w in _DET or self._info(m, w).sust):
            k += 1                                           # «la idea de comprar un coche»
            if k < len(tokens) and self._pegados(t, tokens, k - 1, k) and tokens[k][0].lower() in _DET:
                r = self._grupo_con_det(m, t, tokens, k)
                return r and r[0]
            if k + 1 < len(tokens) and tokens[k][0].lower() == "cualquier" and self._sustantivo_desnudo(m, tokens, k + 1):
                return self._saltar_adjetivos(m, t, tokens, k + 2, "C", "S")
            return k
        if w in _DET and w not in ("al", "del") and k + 1 < len(tokens) and not tokens[k + 1][0][:1].isupper():
            if k + 2 < len(tokens) and tokens[k + 2][0][:1].isupper() and self._info(m, tokens[k + 1][0]).adj and \
                    self._pegados(t, tokens, k, k + 1) and self._pegados(t, tokens, k + 1, k + 2):
                k += 2                                       # «por la excepcional Anderson»
                while k < len(tokens) and tokens[k][0][:1].isupper() and self._pegados(t, tokens, k - 1, k):
                    k += 1
                return k
            r = self._grupo_con_det(m, t, tokens, k)
            return r and r[0]
        if w in _DET:
            k += 1
        while k < len(tokens) and (tokens[k][0].lower() in _NUMERALES or tokens[k][0][:1].isdigit()):
            k += 1
        ini = k
        while k < len(tokens) and tokens[k][0][:1].isupper() and (k == ini or self._pegados(t, tokens, k - 1, k)):
            k += 1                                           # «de Vicente del Bosque», «de La Reina»
        if k > ini:
            while k < len(tokens) and tokens[k][0].isdigit() and self._pegados(t, tokens, k - 1, k):
                k += 1                                       # «de Miss Mundo 2000»
            if k < len(tokens) and self._pegados(t, tokens, k - 1, k):
                k = self._saltar_adjetivos(m, t, tokens, k, "C", "N")
            return k
        if k >= len(tokens):
            return k if k > j + 1 else None
        x = self._info(m, tokens[k][0])
        while x.adj and k + 1 < len(tokens) and self._pegados(t, tokens, k, k + 1):
            y = self._info(m, tokens[k + 1][0])
            if x.sust and (not y.sust or y.adj or y.tercera or y.cats & FUNCION):
                break
            k += 1                                           # «de nuevos servicios», «del pequeño comercio»
            x = y
        if not x.sust or x.cats & FUNCION:
            return k if k > j + 1 and tokens[k - 1][0][:1].isdigit() else None
        g, n = next(iter(x.sust)) if len(x.sust) == 1 else ("C", "N")
        k = self._saltar_adjetivos(m, t, tokens, k + 1, g, n)
        while k < len(tokens) and tokens[k][0][:1].isupper() and tokens[k][0].lower() not in _DET and \
                self._pegados(t, tokens, k - 1, k):
            k += 1                                           # «del primer ministro japonés Junichiro Koizumi»
        return k

    def _tras_inciso(self, m, t, tokens, j, numero, signo) -> int | None:
        """El sujeto va seguido de un inciso: «La ley, adoptada el año pasado, …». Devuelve dónde
        sigue la oración, si lo que hay entre comas de verdad es un inciso."""
        cierre = {"(": ")", "—": "—", "–": "–", "-": "-"}.get(signo, ",")
        q = j
        while q < len(tokens) and q - j <= 14:
            if q > j:
                hueco = t[tokens[q - 1][2]:tokens[q][1]]
                if len(hueco) == 1 and tokens[q - 1][0].isdigit() and tokens[q][0].isdigit():
                    q += 1
                    continue                                 # «de unos 3,5 millones», «140.000 mujeres»
                if cierre in hueco:
                    break
                if re.search(r"[;:.!?¿¡]", hueco):
                    return None
            q += 1
        else:
            return None
        if q >= len(tokens) or re.search(r"[;:.!?¿¡«\"“]", t[tokens[q - 1][2]:tokens[q][1]]):
            return None
        dentro = [w.lower() for w, _, _ in tokens[j:q]]
        if signo == "(":
            return q
        primero = dentro[0]
        if primero in _TITULADO:
            return q                                         # «El libro, titulado Cuando la aurora tiende su manto, es…»
        # «a la que pertenecen», «cuyos términos», «donde»: ese verbo tiene su propio sujeto
        aparte = primero in PREPOSICIONES and (dentro[1:2] and dentro[1] in _RELATIVOS or
                                               dentro[2:3] and dentro[2] in _RELATIVOS and dentro[1] in _DET) or \
            primero in ("cuyo", "cuya", "cuyos", "cuyas", "donde", "cuando", "aunque", "si", "según", "como", "mientras")
        relativo = aparte or primero in ("que", "quien", "quienes", "cual", "cuales") or dentro[1:2] in (["cual"], ["cuales"])
        modifica = bool(self._info(m, primero).adj) and not self._info(m, primero).sust or \
            primero in PREPOSICIONES and primero not in ("con", "sin") or primero == "pese"
        if numero == "S" and any(w in ("y", "e", "ni", "o") for w in dentro) and not relativo and not modifica:
            return None                                      # «el perro, el gato y el ratón»: varios sujetos
        if primero in ("y", "e", "o", "ni", "pero", "sino", "junto", "además", "así") or \
                numero == "S" and primero in _DET and _DET[primero][2] == "P" and not primero.startswith("cuy"):
            return None
        if relativo and not aparte and numero == "S" and any(
                p == "3" and n == "P" for w in dentro[1:] for p, n in self._info(m, w).personas if not self._info(m, w).sust):
            return None                                      # «todo su cuerpo, que parecían dormidos, …»
        corte = next((k for k, w in enumerate(dentro) if w in _RELATIVOS), len(dentro)) if modifica else len(dentro)
        if not relativo and any(self._info(m, w).personas and not self._info(m, w).sust and not self._info(m, w).adj
                                and w.lower() not in _DET and w.lower() not in PREPOSICIONES and w != "pese" and
                                not (w[:1].isupper() and q_ > 0) for q_, (w, _, _) in enumerate(tokens[j:j + corte])):
            return None                                      # «Los perros, dijo, …»
        return q

    @staticmethod
    def _en_enumeracion(m, t, tokens, i) -> bool:
        """¿Es el último de varios sujetos sin «y»? («Un soplo, un rayo de luz, una sensación…»)."""
        if i and tokens[i - 1][0].lower() in ("todo", "toda", "todos", "todas"):
            i -= 1
        if i < 2 or t[tokens[i - 1][2]:tokens[i][1]].strip() != ",":
            return False
        k = i - 1                                            # primer token del tramo anterior entre comas
        while k > 0 and not re.search(r"[,.;:¿¡]", t[tokens[k - 1][2]:tokens[k][1]]):
            k -= 1
        tramo = [x[0].lower() for x in tokens[k:i]]
        if tramo[0] in ("todo", "toda", "todos", "todas"):
            tramo = tramo[1:]                                # «toda aquella oscuridad, toda aquella vejez»
        return len(tramo) >= 2 and tramo[0] in _DET and tramo[0] not in ("al", "del") and \
            bool(m.sustantivo(tramo[1])) and not any(m.verbos(p) and not m.sustantivo(p) for p in tramo[2:])

    @staticmethod
    def _en_comparacion(tokens, i) -> bool:
        """«Más gráfico que sus compañeros fue el defensa»: el sujeto va después del verbo."""
        return i >= 2 and tokens[i - 1][0].lower() == "que" and any(
            w.lower() in ("más", "menos", "mejor", "peor", "mayor", "menor", "antes") for w, _, _ in tokens[max(0, i - 5):i - 1])

    def _sigue_plural(self, m, tokens, k) -> bool:
        """¿Tras «son» viene un atributo en plural? («son los precios», «son problemas serios»)."""
        while k < len(tokens) and (tokens[k][0].lower() in ("muy", "tan", "más", "menos", "solo", "sólo", "todos",
                                                            "todas", "bastante", "también", "ya", "aún") or
                                   tokens[k][0].endswith("mente")):
            k += 1
        if k >= len(tokens):
            return False
        w = tokens[k][0].lower()
        if tokens[k - 1][0].lower() in ("muy", "tan") and not self._sigue_su_nombre(m, self._texto, tokens, k, self._info(m, w).adj):
            return False                                     # «la gente eran muy amables»
        if w in _DET or w in ("uno", "una"):
            return w in _DET and _DET[w][2] == "P"
        if self.es_infinitivo(w) and not m.sustantivo(w):
            return False                                     # «su objetivo es encontrar…», «el error fue haberlo comprado»
        forma = self._forma(m, w)
        if forma is None:
            return True                                      # no se sabe: mejor no marcar
        numeros = {n for _, n in m.sustantivo(forma)} | {n for _, n, _ in m.adjetivo(forma)}
        return "P" in numeros or "N" in numeros or not numeros and not m.conocida(forma)

    def _saltar_adjetivo(self, m, tokens, j, g, n) -> int:
        """Si en j hay un adjetivo que concuerda (y no puede ser el verbo), lo salta; también
        una sigla («el archivo FITS»)."""
        if j >= len(tokens):
            return j
        if tokens[j][0].isupper() and len(tokens[j][0]) > 1:
            return j + 1
        forma = self._forma(m, tokens[j][0])
        if forma is None or tokens[j][0][:1].isupper():
            return j
        lecturas = m.adjetivo(forma)
        if not any(_concuerda(g, n, ga, na) for ga, na, _ in lecturas):
            return j
        if any(v.persona == "3" for v in m.verbos(forma)):
            # «la actividad humana en los océanos», «la empresa completa el proceso»
            siguiente = tokens[j + 1][0].lower() if j + 1 < len(tokens) else ""
            if not self._sigue_un_verbo(m, tokens, j) and (siguiente not in ("de", "del", "en") or
                                                           m.frecuencia(forma) < 13):
                return j
        return j + 1

    def _sujeto_verbo(self, m, t, tokens, agregar):
        self._texto = t

        def tras(i, j):
            """Por dónde seguir: si el sujeto leído lleva dentro una oración con el suyo («Esta operación, cuyos
            autores se desconocen, …»), por ahí."""
            for q in range(i + 1, min(j, len(tokens))):
                w, p = tokens[q][0].lower(), tokens[q - 1][0].lower()
                if w.startswith("cuy") or w in _DET and p in ("quien", "quienes", "cuales", "cual", "que", "donde"):
                    return q
            return j

        i = 0
        while i < len(tokens):
            self._quiza_varios = False
            r = self._sujeto(m, t, tokens, i)
            if r is None:
                i += 1
                continue
            j, g, n, texto_sujeto, nucleo = r
            largo = nucleo is not None and j - i > 4
            hueco = t[tokens[j - 1][2]:tokens[j][1]] if j < len(tokens) else ""
            if re.search(r"[;:.!?]", hueco) or re.search(r"[,(—–)]", hueco) and not largo:
                i = max(j, i + 1)
                continue                                     # enumeración tras el sujeto
            quiza_varios = self._quiza_varios
            inicio_verbo = j
            saltadas = 0
            objeto = False
            while j < len(tokens) and saltadas < 3 and (
                    tokens[j][0].lower() in _ENTRE_SUJETO_Y_VERBO or
                    tokens[j][0].endswith("mente") and len(tokens[j][0]) > 7):
                objeto = objeto or tokens[j][0].lower() in ("lo", "la", "los", "las")
                j += 1
                saltadas += 1
            if objeto and nucleo is not None:
                i = tras(i, j)
                continue                                     # «La comida la preparan mis tíos»: es el objeto
            if j >= len(tokens) or j > inicio_verbo and re.search(r"[,;:(«.]", t[tokens[j - 1][2]:tokens[j][1]]):
                i = tras(i, j)
                continue
            v, va, vb = tokens[j]
            if i and "(" in t[tokens[i - 1][2]:tokens[i][1]] and ")" in t[tokens[i][1]:va]:
                i += 1
                continue                                     # «… Chronicles (Las crónicas de Beebo Brinker) es una serie»
            lv = self._forma(m, v) if not (v[:1].isupper() and j > 0) else None
            terceras = [x for x in m.verbos(lv) if x.persona == "3"] if lv else []
            if not terceras or "OSP" in m.categorias(lv) or tokens[j - 1][0].lower() == "color" or \
                    lv in APOSICIONES and j == inicio_verbo and nucleo is not None and m.sustantivo(tokens[j - 1][0].lower()):
                i = tras(i, j) + (lv in APOSICIONES)                  # «los precios tope», «esas piezas clave»
                continue                                     # «Los datos para que…»: «para» no es verbo aquí
            if tokens[j + 1:j + 2] and g in "MF" and (
                    tokens[j + 1][0].lower() in ("sido", "estado", "resultado", "quedado") and
                    n in {x.numero for x in terceras if x.lema == "haber"} or
                    tokens[j + 1][0].lower() in ("siendo", "resultando", "pareciendo") and
                    n in {x.numero for x in terceras if x.lema in ("seguir", "continuar", "estar", "venir", "ir")} and
                    not (j + 2 < len(tokens) and m.sustantivo(tokens[j + 2][0].lower()))):
                self._atributo(m, t, tokens, j + 1, "es", g, n, texto_sujeto, agregar)
                i = tras(i, j) + 2
                continue                                     # «no hayan sido muy buena»
            if n not in {x.numero for x in terceras} and self._impersonal(m, tokens, j, lv, n):
                i = tras(i, j + 1)
                continue
            if tokens[i][0].lower().startswith("cuy") and n not in {x.numero for x in terceras} and not (
                    tokens[j - 1][0].lower() == "se" or any(x.lema in _SIN_OBJETO for x in terceras) or
                    any(x.lema == "haber" for x in terceras) and tokens[j + 1:j + 2] and
                    tokens[j + 1][0].lower() in ("sido", "estado")):
                i = tras(i, j + 1)
                continue                                     # «cuyas obras admiraba todo el mundo»: es el objeto
            if largo and self._dudoso(m, tokens, j, saltadas):
                i = tras(i, j + 1)
                continue
            if m.sustantivo(lv) and lv not in _COPULATIVOS and j + 1 < len(tokens) and \
                    any(x.persona == "3" for x in m.verbos(tokens[j + 1][0].lower())):
                i = tras(i, j + 1)
                continue                                     # «el software espía ven»: era un sustantivo
            numeros = {x.numero for x in terceras}
            k = j + 1                                        # «la muerte puede ser repentinas»
            if k < len(tokens) and tokens[k][0].lower() in ("a", "de", "que"):
                k += 1
            if g in "MF" and n in numeros and k < len(tokens) and tokens[k][0].lower() in (
                    "ser", "estar", "parecer", "resultar", "quedar", "seguir", "permanecer") and \
                    any(x.lema in _MODALES for x in terceras) and nucleo is not None:
                self._atributo(m, t, tokens, k, "es", g, n, texto_sujeto, agregar)
                i = tras(i, k + 1)
                continue
            # Copulativo + adjetivo: «la exposición sea tan famoso»
            if n in numeros:
                if quiza_varios and n == "P" and g == "F" or (nucleo or "").lower() in _EPICENOS:
                    g = "C"                                  # «los técnicos y las emisoras están preparados»
                if g in "MF" and (lv in _COPULATIVOS or any(x.lema in _LEMAS_COPULATIVOS for x in terceras) or
                                  tokens[j - 1][0].lower() == "se" and
                                  any(x.lema in _LEMAS_REFLEXIVOS for x in terceras)):
                    self._atributo(m, t, tokens, j, lv, g, n, texto_sujeto, agregar)
                i = tras(i, j + 1)
                continue
            if quiza_varios:
                i = tras(i, j + 1)
                continue                                     # «dicen que el gato y el perro juegan»
            if n == "S" and lv in _SER_PLURAL and self._sigue_plural(m, tokens, j + 1):
                i = tras(i, j + 1)
                continue                                     # «la causa son los precios» (no «mi contraseña son incorrecta»)
            if (nucleo or "").lower().translate(_A_I) in _COLECTIVOS_SIN:
                i = tras(i, j + 1)
                continue                                     # «la mayoría son de acero»
            otro = "P" if n == "S" else "S"
            opciones = []
            for x in sorted(terceras, key=lambda x: ("ISM".find(x.clave[2]), x.lema != terceras[0].lema)):
                forma = m.flexionar(x.lema, x.clave[:5] + n + x.clave[6:])
                if forma and forma not in opciones and forma != lv:
                    opciones.append(forma)
            if not opciones or otro not in numeros or n == "S" and self._en_enumeracion(m, t, tokens, i):
                i = tras(i, j + 1)
                continue                                     # «un soplo, un rayo, una sensación bastarían»
            numero = "singular" if n == "S" else "plural"
            agregar(va, vb, "gramatica",
                    f"El verbo no concuerda con el sujeto «{texto_sujeto}» ({numero}): «{_igualar(v, opciones[0])}».",
                    "CTX_CONCORDANCIA_VERBO", [_igualar(v, o) for o in opciones[:2]], "Concordancia")
            i = tras(i, j + 1)

    def _dudoso(self, m, tokens, j, saltadas) -> bool:
        """Tras un sujeto largo, ¿puede el «verbo» j ser un sustantivo o adjetivo del grupo?"""
        x = self._info(m, tokens[j][0])
        if saltadas or not (x.sust or x.adj) or tokens[j][0].lower() in _COPULATIVOS:
            return False
        siguiente = tokens[j + 1][0].lower() if j + 1 < len(tokens) else ""
        return siguiente not in ("a", "al", "que", "en", "el", "la", "los", "las", "un", "una", "su", "sus", "con", "muy",
                                 "ayer", "hoy", "también") and not self.es_infinitivo(siguiente)

    def _impersonal(self, m, tokens, j, verbo, n) -> bool:
        """«Ellos puede que no», «hace pocos días», «Su pasión han sido las fresas»: el verbo no
        concuerda con lo que va delante, y está bien."""
        siguientes = [w.lower() for w, _, _ in tokens[j + 1:j + 5]]
        if verbo in ("hay", "había", "hubo", "habrá", "habría", "haya", "hubiera", "hubiese") and \
                not (siguientes and self._info(m, siguientes[0]).participio):
            return True                                      # «Los problemas hay que resolverlos»
        if verbo in _IMPERSONALES and "que" in siguientes[:3]:
            return True
        if "que" in siguientes and any(s.startswith("parecid") for s in siguientes[:2]):
            return True                                      # «Las cosas había parecido… que…»
        if n == "P" and any(v.lema == "ser" for v in m.verbos(verbo)) and any(
                any(c in ("I",) for c in m.categorias(s)) or re.search(r"(?:ar|er|ir)(?:l[oae]s?|se|me|te|nos)$", s)
                for s in siguientes):
            return True                                      # «Las manzanas es más sano comerlas…»
        if verbo in ("hace", "hacía", "hará", "hizo") and siguientes and \
                (siguientes[0] in ("poco", "pocos", "pocas", "mucho", "muchos", "muchas", "unos", "unas", "un", "una",
                                   "dos", "tres", "cuatro", "cinco", "varios", "varias", "cuestión", "tiempo", "rato",
                                   "años", "días", "meses", "semanas", "horas") or siguientes[0].isdigit()):
            return True
        if siguientes[:1] == ["sido"] and any(v.lema == "haber" for v in m.verbos(verbo)):
            if len(siguientes) < 2:
                return True
            s = siguientes[1]                                # el atributo manda: «han sido las fresas»
            x = self._info(m, s)
            if s in _DET:
                return n == "P" or _DET[s][2] == "P"
            return not (x.participio or x.adj and not x.sust or s in PREPOSICIONES or s.endswith("mente"))
        return False

    def _atributo(self, m, t, tokens, j, verbo, g, n, texto_sujeto, agregar):
        """Tras un verbo copulativo (j), el adjetivo debe concordar con el sujeto."""
        k = j + 1
        if verbo in ("ve", "ven", "veía") and not (j > 0 and tokens[j - 1][0].lower() == "se"):
            return                                           # solo «se ve», «se ven»
        while k < len(tokens) and k - j <= 3 and ((self._forma(m, tokens[k][0]) or "") in _ADVERBIOS_GRADO or
                                                  tokens[k][0].endswith("mente") and len(tokens[k][0]) > 7):
            if tokens[k][0].lower() == "un" and not (k + 1 < len(tokens) and tokens[k + 1][0].lower() == "poco"):
                return                                       # «es un…»: viene un sustantivo
            k += 1
        if k >= len(tokens) or not self._pegados(t, tokens, k - 1, k):
            return
        original, aa, ab = tokens[k]
        if original[:1].isupper():
            return
        adj = self._forma(m, original)
        lecturas = m.adjetivo(adj) if adj else set()
        if not lecturas or adj in _DET or adj in ("medio", "justo", "bastante", "demasiado"):
            return                                           # (que también sea verbo da igual: «frío»)
        if adj in ("mejor", "peor", "igual", "fatal", "genial") and not any(x.lema == "ser" for x in m.verbos(verbo)):
            return                                           # «los niños ya están mejor», «las cosas siguen igual»
        if any(_concuerda(g, n, ga, na) for ga, na, _ in lecturas) or self._info(m, original).cats & FUNCION:
            return
        if any(ga == "M" and na == "S" for ga, na, _ in lecturas) and any(
                "I" in self._info(m, w).cats or re.search(r"(?:ar|er|ir)(?:l[oae]s?|se|me|te|nos)$", w)
                for w, _, _ in tokens[k + 1:k + 3]):
            return                                           # «la casa es necesario venderla»
        intensificado = k > j + 1 and tokens[k - 1][0].lower() in _INTENSIFICAN
        if not intensificado and (adj in _COMO_NOMBRE or tokens[k - 1][0].lower() in ("algo", "nada") and
                                  ("M", "S") in {(ga, na) for ga, na, _ in lecturas} and
                                  not (tokens[j - 1][0].lower() == "se" if j else False) and
                                  not any(x.lema == "estar" for x in m.verbos(verbo))):
            return                                           # «mi hermana es médico», «eran algo rutinario»
        if self._sigue_su_nombre(m, t, tokens, k, lecturas):
            return                                           # «son hermosas y elegantes aves»: va con «aves»
        opciones = []
        for ga, na, lema in sorted(lecturas, key=lambda x: x[2].startswith("P:")):
            clave = ("P" if lema.startswith("P:") else "A") + g + n
            forma = m.flexionar(lema, clave) or (m.flexionar(lema, ("P" if lema.startswith("P:") else "A") + "C" + n)
                                                  if g != "C" else None)
            if forma and forma not in opciones and forma != adj:
                opciones.append(forma)
        if not opciones:
            return
        agregar(aa, ab, "gramatica",
                f"El adjetivo no concuerda con «{texto_sujeto}» ({_genero_numero(g, n)}): «{opciones[0]}».",
                "CTX_CONCORDANCIA_ADJETIVO", opciones[:2], "Concordancia")
