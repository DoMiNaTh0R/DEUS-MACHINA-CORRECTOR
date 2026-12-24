"""
Reglas de contexto para el español: errores que un diccionario no ve porque la palabra
existe, pero no es la que corresponde en esa oración. Complementan a LanguageTool en lo
que su versión libre no detecta, y funcionan también sin él.

- Tildes según el tiempo verbal: «ayer no lo termine» → «terminé»; «al final llego» → «llegó».
- Preguntas indirectas: «no sabía como hacerlo» → «cómo»; «no sabemos quien» → «quién».
- «sí» afirmativo: «otros que si iba», «creo que si.», «para si mismo».
- Expresiones: «alas 9:00» → «a las», «11:47 pm» → «p. m.», «volví abrir» → «volví a abrir»,
  «hacen dos años» → «hace», «tubo que» → «tuvo que», «hay está» → «ahí está».
- Puntuación: coma antes de «aunque», «pero», «así que»; después de «Por ejemplo», «Bueno»...;
  «unos..., otros...»; dos puntos y mayúscula al citar tras «dijo».
- Mayúscula al empezar una oración (también tras un punto seguido de minúscula).
- Estilo: «precios caros» → «altos», números del 2 al 9 con letra, fórmulas («E = mc²»).

Cada regla exige señales del contexto (otros verbos en pasado, el verbo que introduce la
pregunta, la palabra anterior...) y usa el diccionario para confirmar que la corrección existe.
"""
import re
import threading
from dataclasses import dataclass
from functools import lru_cache, wraps
from typing import Callable

from ..modelos import Hallazgo
from ..texto import ABREVIATURAS, RE_TOKEN, MapaUTF16, dividir_oraciones, enmascarar
from .comas import ReglasComas
from .concordancia import ReglasConcordancia
from .cotidianas import ReglasCotidianas
from .nombres_propios import ReglasNombresPropios
from .omitidas import ReglasOmitidas
from .regimen import ReglasRegimen
from .suenan_igual import ReglasSuenanIgual
from .tildes import ReglasTildes
from .reglas_extra import ReglasExtra


_SEPARADAS = {
    "aveces": "a veces", "osea": "o sea", "sinembargo": "sin embargo", "poreso": "por eso", "apesar": "a pesar",
    "porfavor": "por favor", "enserio": "en serio", "almenos": "al menos", "encambio": "en cambio",
    "alomejor": "a lo mejor", "asique": "así que", "asíque": "así que", "porsupuesto": "por supuesto",
    "depronto": "de pronto", "derepente": "de repente", "atravez": "a través", "através": "a través",
    "deacuerdo": "de acuerdo", "envez": "en vez", "porfin": "por fin", "denuevo": "de nuevo", "amenudo": "a menudo",
    "apartir": "a partir", "porlomenos": "por lo menos", "esque": "es que", "talves": "tal vez", "talvés": "tal vez",
    "porlotanto": "por lo tanto",
}
_RE_SEPARADAS = re.compile(r"\b(" + "|".join(_SEPARADAS) + r")\b", re.IGNORECASE)


@dataclass
class OpcionesContexto:
    tildes: bool = True          # pasado (terminé/llegó), preguntas indirectas (cómo/quién), «sí»
    puntuacion: bool = True      # comas, dos puntos al citar, punto que falta
    mayusculas: bool = True      # inicio de oración y de cita
    expresiones: bool = True     # a las, p. m., volví a abrir, hace dos años, tuvo que, ahí...
    numeros: bool = True         # «5 minutos» → «cinco minutos»
    concordancia: bool = True    # «el tarea», «los alumnos va», «la exposición es famoso» (con el léxico)
    comillas: str = ""           # "" no sugiere; "«»" angulares; "“”" inglesas (cada par, del mismo estilo)


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


# --------------------------------------------------------------------------
# Listas de apoyo
# --------------------------------------------------------------------------
_CLITICOS = _conjunto("me te se lo la le los las les nos os")
_CLITICOS_AMBIGUOS = _conjunto("la las los")                   # también son artículos
_SALTABLES = _conjunto("no ya nunca jamás también tampoco casi aún todavía apenas solo sólo recién siempre")
_PRONOMBRES = _conjunto("yo tú él ella usted nosotros nosotras ellos ellas ustedes")
# Palabras tras las que lo normal es un verbo conjugado (y no un sustantivo). No están «y» ni
# «pero»: detrás de ellas van sustantivos con la misma frecuencia («pan y leche»).
_ANTES_DE_VERBO = _conjunto("""
cuando porque luego después ya apenas primero ayer anoche anteayer antier hoy final fin rato momento
pronto recién nunca jamás siempre también tampoco todavía aún casi no tarde noche mañana semana mes año
lunes martes miércoles jueves viernes sábado domingo vez ahí allí aquí allá
""")
_LUGARES = _conjunto("ahí allí aquí allá acá")
_PREPOSICIONES = _conjunto("a de en por para con sin hacia desde hasta entre sobre tras según contra ante bajo")
_CONJUNCIONES = _conjunto("pero y e o u porque aunque cuando sino entonces luego pues")
_DET_SUJETO = _conjunto("el la mi tu su este esta ese esa aquel aquella nuestro nuestra")
# Personas (y similares) que suelen ser sujeto: «el maestro llegó», «mi amiga pasó»
_PERSONAS = _conjunto("""
maestro maestra profe profesor profesora jefe jefa amigo amiga papá mamá padre madre hermano hermana hijo
hija primo prima tío tía abuelo abuela novio novia esposo esposa compañero compañera vecino vecina doctor
doctora señor señora chico chica niño niña muchacho muchacha perro perra gato gata equipo gobierno
presidente presidenta director directora alumno alumna cliente clienta gerente policía hombre mujer bebé
""")
_DETERMINANTES_Y_MAS = _conjunto("""
el la los las un una unos unas este esta estos estas ese esa esos esas aquel aquella aquellos aquellas
su sus mi mis tu tus nuestro nuestra nuestros nuestras vuestro vuestra del al de en con por para sin
sobre entre desde hacia hasta tras según contra ante bajo muy más menos tan tanto es era fue son eran
está estaba estuvo están estaban parece parecía queda quedó quedaba sea ser estar estado sido otro otra
cada algún alguna ningún ninguna primer primera último última mismo misma gran buen mal cualquier dicho
dicha tal como cuyo cuya a o u ni
""")
_PRENOMINALES = _conjunto("""
siguiente próximo próxima anterior nuevo nueva viejo vieja gran grande pequeño pequeña segundo segunda
tercer tercero tercera cuarto quinto buen bueno buena mal malo mala mejor peor mayor menor único única
propio propia cierto cierta simple mero mera pleno plena verdadero verdadera supuesto supuesta principal
primer primero primera último última mismo misma otro otra todo toda
""")
_SUBJUNTIVO = _conjunto("que ojalá quizá quizás aunque mientras para hasta sin cuanto tal")
# «la última vez que no entregué»: relativo de tiempo, habla de algo que ya pasó. Solo con estas
# palabras delante de «vez»: «el día que llegue» o «cada vez que llegue» suelen ser futuro (subjuntivo)
_ANTES_DE_VEZ = _conjunto("última ultima primera única unica aquella esa otra segunda tercera")
# Detrás de ellas un «lo» es pronombre («no lo terminé», «y lo cambió»); tras un verbo, artículo
# («entendió lo contrario»)
_ANTES_DE_LO = _conjunto("que pero y e o u porque aunque cuando si pues ni yo tú él ella usted")
_PRIMERA_PERSONA = _conjunto("yo me mi mis conmigo nosotros nosotras nos nuestro nuestra nuestros nuestras")
# Terminan como un imperfecto sin tilde («-ia») pero no lo son
_NO_IMPERFECTO = _conjunto("""
hacia media medias via vias guia guias cria crias ria rias lia frias fria tia tias sandia sandias
""")
_RE_MENCION = re.compile(r"\b(?:palabras?|vocablos?|verbo|adjetivo|sustantivo|adverbio)\s+$", re.IGNORECASE)
_SUBJUNTIVO_PASADO_IRREGULAR = _conjunto("""
fuera fueras fueran fuese fueses fuesen hubiera hubieran hubiese tuviera tuvieran tuviese pudiera pudieran
pudiese quisiera quisieran dijera dijeran hiciera hicieran estuviera estuvieran supiera supieran viniera
vinieran diera dieran viera vieran pusiera pusieran trajera trajeran
""")
# Palabras que piden «por» delante de «que»: «anhelo por que…», «luchar por que…» (ahí va separado)
_RIGEN_POR = ("anhel", "interés", "interes", "preocup", "luch", "apost", "opt", "vot", "abog", "esforz",
              "inclin", "vel", "rez", "brind", "pele", "trabaj")
_COMILLAS_Y_RAYAS = "«»\"“”—–"
# Tras «me bajo», «me paso»... estas palabras indican la primera persona («me bajo del camión»)
_TRAS_REFLEXIVO = _conjunto("""
de del a al en con por para hasta desde sobre temprano tarde mucho poco bien mal todo todos todas diario siempre
nunca ya así que y o
""")
# Límites de una oración subordinada o coordinada (para saber de quién se habla)
_LIMITES_CLAUSULA = _conjunto("que porque pero aunque cuando y e o u si pues mientras como donde")
# Adjetivos que van con «ser»: «iba a hacer fácil» → «iba a ser fácil»
_ADJETIVOS_SER = _conjunto("""
fácil facil fáciles faciles difícil dificil difíciles dificiles bueno buena buenos buenas malo mala malos malas
mejor peor mejores peores posible imposible posibles imposibles necesario necesaria importante importantes igual
divertido divertida aburrido aburrida complicado complicada sencillo sencilla rápido rapido rápida rapida lento
lenta increíble increible genial horrible interesante normal raro rara peligroso peligrosa seguro segura cierto
obligatorio obligatoria gratis caro cara barato barata suficiente útil util inútil inutil pesado pesada tranquilo
tranquila feliz triste largo larga corto corta grave serio seria justo injusto lógico logico difícilísimo
facilísimo complicadísimo
""")
_INTENSIFICADORES = _conjunto("muy más mas menos tan bastante demasiado súper super re")
# Palabras que existen en el diccionario pero casi siempre son un error por otra
_CONFUSIONES = {
    "escusa": ("excusa", "Se escribe «excusa», con x. «Escusa» es una palabra antigua, casi en desuso."),
    "escusas": ("excusas", "Se escribe «excusas», con x. «Escusas» es una palabra antigua, casi en desuso."),
    "escusar": ("excusar", "Se escribe «excusar», con x («disculpar»)."),
    "murciégalo": ("murciélago", "Forma vulgar: lo recomendado es «murciélago»."),
    "toballa": ("toalla", "Forma vulgar: lo recomendado es «toalla»."),
    "asín": ("así", "Forma vulgar: lo recomendado es «así»."),
    "copilar": ("compilar", "Lo usual es «compilar», con m. «Copilar» es una forma antigua."),
    "miz": ("mis", "El posesivo se escribe con s: «mis»."),
}
# Sustantivos y adjetivos frecuentes que con tilde serían un pretérito («el baile» / «bailé»):
# solo se corrigen con un pronombre átono delante («me bajé», «lo cambió»)
_AMBIGUAS = _conjunto("""
tarde base parte nombre cobre importe aporte soporte transporte reporte deporte corte porte recorte baile
viaje pase cruce enlace avance alcance balance lance rescate remate empate ataque choque bloque toque saque
envase cierre detalle mate doble firme libre alegre leve cable cheque golpe chance cante goce
cambio paso regreso pago gasto uso abrazo beso baño apoyo registro retiro cobro logro robo voto ahorro
estudio inicio anuncio premio intento aumento contacto salto grito dibujo retrato deseo empleo paseo regalo
gusto manejo festejo auxilio trabajo susurro abandono bajo duro largo limpio lleno listo junto medio seco
fijo cargo pedido mando giro fallo grabado juicio ensayo reclamo rumbo asomo atraso arreglo centro modelo
lustro esposo oriente monte leche progreso reino radio puerto calle
""")
_NUNCA = _conjunto("""
aparte interino interina
este ese entre sobre mientras nadie como donde cuando porque desde solo salvo conforme respecto excepto
dentro
""")
# Verbos muy usados en primera persona («no lo creo», «te lo juro»): con «lo», «le»... necesitan
# un sujeto de tercera persona explícito para corregirlos
_PRIMERA_COMUN = _conjunto("""
creo dudo espero necesito extraño juro aseguro acepto imagino considero opino respeto aclaro confirmo
deseo pregunto llamo noto tomo llevo pago mando paso trabajo estudio cambio uso apoyo dejo busco miro
""")
_PASADO_FIJO = _conjunto("""
ayer anoche anteayer antier fui fue fuiste fuimos fueron era eras éramos eran iba ibas íbamos iban tuve
tuvo tuvimos tuvieron estuve estuvo estuvimos estuvieron hice hizo hicimos hicieron dije dijo dijimos
dijeron puse puso pusimos pusieron pude pudo pudimos pudieron quise quiso quisieron supe supo supieron
vine vino vinimos vinieron traje trajo trajeron hubo di dio dimos dieron vi vio vimos vieron anduve
anduvo conduje condujo durmió pidió sintió leyó oyó creyó cayó murió siguió prefirió mintió
""")
_TERCERA_FIJA = _conjunto("""
fue tuvo estuvo hizo dijo puso pudo quiso supo vino trajo hubo dio vio anduvo condujo durmió pidió
sintió leyó oyó creyó cayó murió siguió prefirió mintió
""")
_UNIDADES_TIEMPO = _conjunto("""
rato momento segundo segundos minuto minutos hora horas día días semana semanas mes meses año años siglo
siglos década décadas tiempo
""")
_DIAS = _conjunto("lunes martes miércoles jueves viernes sábado domingo verano invierno otoño primavera curso")
_CANTIDADES = _conjunto("""
un una unos unas dos tres cuatro cinco seis siete ocho nueve diez once doce quince veinte treinta cien
varios varias muchos muchas pocos pocas algunos algunas bastantes tantos tantas
""")
_IR_PRESENTE = _conjunto("voy vas va vamos van")
_NO_INFINITIVOS = _conjunto("""
lugar mar bar hogar par impar collar azar altar pilar dólar militar familiar particular popular regular
similar singular solar lunar polar escolar celular auxiliar titular circular nuclear molecular muscular
angular secular avatar néctar nectar hangar jaguar manjar pulgar telar mujer placer ayer taller alfiler
cráter carácter suéter póster láser líder máster chófer chofer cáncer revólver alquiler primer tercer
elixir nadir faquir tapir zafir ámbar azúcar césar cadáver esfínter mártir súper
""")
_ENCLITICOS = sorted(["selos", "selas", "selo", "sela", "seles", "sele", "noslo", "nosla", "melo", "mela",
                      "telo", "tela", "los", "las", "les", "nos", "lo", "la", "le", "me", "te", "se", "os"],
                     key=len, reverse=True)
_SIN_TILDE = str.maketrans("áéíóú", "aeiou")
_RE_PAUSA = re.compile(r"[,;:.!?()\[\]\"«»“”—]")

INTERROGATIVOS = {"como": "cómo", "donde": "dónde", "adonde": "adónde", "cuando": "cuándo", "quien": "quién",
                  "quienes": "quiénes", "cual": "cuál", "cuales": "cuáles", "cuanto": "cuánto",
                  "cuanta": "cuánta", "cuantos": "cuántos", "cuantas": "cuántas", "que": "qué"}
_RELLENO_INTERROGATIVA = _conjunto("bien muy exactamente realmente ni ya tampoco nunca todavía aún ahora entonces de a")
_COMO_COMPARATIVO = _conjunto("""
si siempre nadie nunca de un una el la los las todo todos toda todas cualquier tal mismo antes yo tú
usted ustedes cuando
""")
_COMO_FIJO = _conjunto("debido sabido lógico natural habitual costumbre normal obvio de")   # «como es debido»
_SIGNIFICAR = _conjunto("significa significaba significan significaban significó significará")
_NO_INTERROGATIVA_QUE = _conjunto("si no sí cuándo cuando dónde donde cómo como quién quien qué por cuál cuánto")
_VERBOS_COMUNES = _conjunto("""
es son era eran fue fueron está están estaba estaban estuvo hay había habían hubo ha han he has hemos
tiene tienen tenía tenían tuvo tengo puede pueden podía pudo debe deben debía va van iba iban voy vamos
sé sabe sabía quiero quiere quería creo cree creía dijo dije dice hizo hace hacía parece parecía queda
quedaba sigue seguía falta faltaba existe existen vale valía sirve servía
""")
_VERBOS_CLAROS = _VERBOS_COMUNES | _conjunto("""
estás eres tienes puedes quieres vas haces sabes dices crees piensas funciona funcionan funcionaba llega
llegan sale salen vive viven hago hacemos hacen debo debes podemos
""")
_CLITICOS_VERBALES = _conjunto("me te se le les nos os")
_NUMEROS = {"2": "dos", "3": "tres", "4": "cuatro", "5": "cinco", "6": "seis", "7": "siete", "8": "ocho",
            "9": "nueve"}
_SUSTANTIVOS_CONTABLES = (r"minutos|horas|días|semanas|meses|años|veces|personas|cosas|amigos|amigas|hermanos|"
                          r"hermanas|hijos|hijas|niños|niñas|alumnos|alumnas|compañeros|compañeras|libros|"
                          r"preguntas|ideas|razones|partes|capítulos|películas|canciones|casas|perros|gatos")


def _conjugar(raiz: str, tipo: str) -> set[str]:
    """Formas regulares más usadas de un verbo (sin cambios de raíz)."""
    if tipo == "ar":
        finales = ["o", "as", "a", "amos", "an", "aba", "abas", "ábamos", "aban", "é", "aste", "ó", "aron",
                   "aré", "ará", "arán", "aría", "arían", "ar", "ando", "e", "es", "en"]
    else:
        vocal = "e" if tipo == "er" else "i"
        finales = ["o", "es", "e", f"{vocal}mos", "en", "ía", "ías", "íamos", "ían", "í", "iste", "ió",
                   "ieron", f"{vocal}ré", f"{vocal}rá", f"{vocal}rán", f"{vocal}ría", f"{vocal}rían",
                   f"{vocal}r", "iendo", "a", "as", "an"]
    return {raiz + f for f in finales}


def _formas_gatillo() -> frozenset[str]:
    formas = set()
    for raiz, tipo in (("pregunt", "ar"), ("explic", "ar"), ("imagin", "ar"), ("adivin", "ar"),
                       ("calcul", "ar"), ("consult", "ar"), ("enseñ", "ar"), ("olvid", "ar"),
                       ("ignor", "ar"), ("averigu", "ar"), ("investig", "ar"), ("analiz", "ar"),
                       ("comprend", "er"), ("entend", "er"), ("decid", "ir"), ("descubr", "ir"),
                       ("observ", "ar"), ("planific", "ar")):
        formas |= _conjugar(raiz, tipo)
    formas |= {"expliqué", "averigüé", "investigué", "analicé", "expliquen", "explique",
               "sé", "sabes", "sabe", "sabemos", "saben", "sabía", "sabías", "sabíamos", "sabían", "supe",
               "supiste", "supo", "supimos", "supieron", "sabré", "sabrá", "sabremos", "sabrán", "sabría",
               "sabrían", "saber", "sabiendo", "sepa", "sepas", "sepan", "sabido",
               "entiendo", "entiendes", "entiende", "entienden", "entienda", "entiendan",
               "recuerdo", "recuerdas", "recuerda", "recuerdan", "recordaba", "recordábamos", "recordé",
               "recordó", "recordar", "recordamos",
               "muestra", "muestran", "mostró", "mostraba", "mostrar", "mostrarte", "mostrarle",
               "cuéntame", "dime", "dinos", "dígame", "díganme", "explícame", "explícanos", "decidir",
               "desconozco", "desconoce", "desconocía", "desconocen", "desconocemos", "importa", "importaba",
               "importó", "importan", "pregúntale", "preguntarle", "elige", "elijo", "eligió", "escoge",
               "escogió", "pienso", "pensé", "pensaba", "pensar"}
    return frozenset(formas)


_GATILLOS_INTERROGATIVA = _formas_gatillo()
_GATILLOS_FUERTES_PREFIJOS = ("pregunt", "averigu", "dime", "dinos", "digame", "dígame", "explica", "explíca",
                              "explique", "cuentame", "cuéntame")
# Sin tildes (el texto puede venir sin ellas: «no sabia como») y sin «se», que es pronombre
_GATILLOS_SIN_TILDE = frozenset(g.translate(_SIN_TILDE) for g in _GATILLOS_INTERROGATIVA) - {"se"}
_INTERROGATIVOS_ACENTUADOS = frozenset(INTERROGATIVOS.values())
_INTERROGATIVOS_TODOS = frozenset(INTERROGATIVOS) | _INTERROGATIVOS_ACENTUADOS


@lru_cache(maxsize=50_000)
def _base_gatillo(palabra: str) -> str | None:
    """Forma del verbo que introduce una pregunta indirecta («sé», «sabia», «preguntándome»), o None."""
    p = palabra.lower()
    if p in _GATILLOS_INTERROGATIVA:
        return p
    sin = p.translate(_SIN_TILDE)
    if sin in _GATILLOS_SIN_TILDE:
        return sin
    for e in _ENCLITICOS:                                  # «preguntándome» → «preguntando»
        if sin.endswith(e) and len(sin) - len(e) >= 4:
            base = sin[:-len(e)]
            if base.endswith(("ndo", "ar", "er", "ir")) and base in _GATILLOS_SIN_TILDE:
                return base
    return None


@lru_cache(maxsize=50_000)
def _sin_enclitico(palabra: str) -> str:
    for e in _ENCLITICOS:
        if palabra.endswith(e) and len(palabra) - len(e) >= 3:
            base = palabra[:-len(e)].translate(_SIN_TILDE)
            if base.endswith(("ar", "er", "ir")):
                return base
    return palabra


def recordar(f):
    """Para preguntas de sí o no sobre una palabra, que varias reglas hacen una y otra vez: la respuesta se
    guarda en self._respuestas hasta que cambia el diccionario."""
    nombre = f.__name__

    @wraps(f)
    def con_memoria(self, palabra):
        respuestas = self._respuestas.setdefault(nombre, {})
        r = respuestas.get(palabra)
        if r is None:
            if len(respuestas) > 60_000:
                respuestas.clear()
            r = respuestas[palabra] = f(self, palabra)
        return r
    return con_memoria


def _igualar(original: str, sugerencia: str) -> str:
    if original[:1].isupper():
        return sugerencia[:1].upper() + sugerencia[1:]
    return sugerencia


# «junto de el», «se convirtió a el»: puede que lo que esté mal sea la preposición
_RE_OTRA_PREPOSICION = re.compile(
    r"\b(?:junto|conv(?:ert|irt|iert)\w+|cas(?:ó|aron|arse|arme|arte|ado|ada)|particip\w+|debido|dedicad[oa]s?)\s+$", re.IGNORECASE)


class ReglasContexto(ReglasExtra, ReglasRegimen, ReglasSuenanIgual, ReglasConcordancia, ReglasComas,
                     ReglasTildes, ReglasOmitidas, ReglasCotidianas, ReglasNombresPropios):
    def __init__(self, es_palabra: Callable[[str], bool],
                 nombres_propios: Callable[[], frozenset[str]] | None = None, morfologia=None):
        """es_palabra: el diccionario. nombres_propios: las entradas con mayúscula del diccionario
        (nombres, lugares, siglas), para no tomar «Flores» o «Victoria» por mayúsculas de más.
        morfologia: el léxico de género y número (Morfologia) para la concordancia."""
        self._es_palabra = es_palabra
        self._nombres_propios = nombres_propios
        self._morfo = morfologia
        self._cache: dict[str, bool] = {}
        self._cache_lemas: dict[str, dict[str, str]] = {}
        self._cache_info: dict = {}
        self._respuestas: dict[str, dict[str, bool]] = {}
        self._cerrojo = threading.Lock()                     # las reglas guardan datos del párrafo en curso

    def limpiar_cache(self):
        """Al cambiar de diccionario (otra variante del español)."""
        self._cache = {}
        self._cache_info = {}
        self._respuestas = {}

    # ------------------------------------------------------------------
    # Ayudas con el diccionario
    # ------------------------------------------------------------------
    def _valida(self, palabra: str) -> bool:
        r = self._cache.get(palabra)
        if r is None:
            r = bool(palabra) and self._es_palabra(palabra)
            if len(self._cache) < 100_000:
                self._cache[palabra] = r
        return r

    def _infinitivo_ar(self, raiz: str) -> bool:
        """¿«raíz + ar» es un verbo? (con los cambios gu→g, qu→c, c→z, gü→gu)."""
        candidatas = [raiz]
        if raiz.endswith("gu"):
            candidatas.append(raiz[:-1])
        if raiz.endswith("qu"):
            candidatas.append(raiz[:-2] + "c")
        if raiz.endswith("c"):
            candidatas.append(raiz[:-1] + "z")
        if raiz.endswith("gü"):
            candidatas.append(raiz[:-1] + "u")
        return any(len(c) >= 2 and self._valida(c + "ar") for c in candidatas)

    @recordar
    def es_infinitivo(self, palabra: str) -> bool:
        p = palabra.lower()
        if p in _NO_INFINITIVOS or len(p) < 3:
            return False
        base = p if p.endswith(("ar", "er", "ir", "ír")) else _sin_enclitico(p)
        base = base.replace("ír", "ir")
        return base.endswith(("ar", "er", "ir")) and base not in _NO_INFINITIVOS and self._valida(base)

    @recordar
    def _es_pasado(self, p: str) -> bool:
        if p in _PASADO_FIJO:
            return True
        if len(p) < 4:
            return False
        for fin in ("ábamos", "abamos", "abas", "aban", "aba"):
            if p.endswith(fin):
                return self._infinitivo_ar(p[:-len(fin)]) and (self._valida(p) or fin == "abamos")
        # También sin tilde («habia», «sabian»), frecuente en textos escritos deprisa
        for fin in ("íamos", "ías", "ían", "ía", "iamos", "ias", "ian", "ia"):
            if p.endswith(fin):
                if p in _NO_IMPERFECTO:
                    return False
                raiz = p[:-len(fin)]
                return len(raiz) >= 2 and (self._valida(raiz + "er") or self._valida(raiz + "ir"))
        if p.endswith(("aron", "aste")):
            return self._infinitivo_ar(p[:-4])
        if p.endswith(("ieron", "iste")):
            raiz = p[:-5] if p.endswith("ieron") else p[:-4]
            return len(raiz) >= 2 and (self._valida(raiz + "er") or self._valida(raiz + "ir"))
        if p.endswith("ió"):
            return self._valida(p[:-2] + "er") or self._valida(p[:-2] + "ir")
        if p.endswith(("é", "ó")):
            return self._infinitivo_ar(p[:-1])
        if p.endswith("í"):
            return self._valida(p[:-1] + "er") or self._valida(p[:-1] + "ir")
        return False

    @recordar
    def _subjuntivo_pasado(self, p: str) -> bool:
        """«casara», «comiera», «fuese»… (no «era», «ahora» ni «para»)."""
        if p in _SUBJUNTIVO_PASADO_IRREGULAR:
            return True
        for fin in ("aras", "aran", "ases", "asen", "ara", "ase"):
            if p.endswith(fin) and len(p) > len(fin) + 1:
                return self._infinitivo_ar(p[:-len(fin)])
        for fin in ("ieras", "ieran", "ieses", "iesen", "iera", "iese"):
            if p.endswith(fin) and len(p) > len(fin) + 1:
                raiz = p[:-len(fin)]
                return self._valida(raiz + "er") or self._valida(raiz + "ir")
        return False

    def _es_futuro(self, p: str) -> bool:
        return len(p) >= 5 and p.endswith(("ré", "rás", "rá", "remos", "rán")) and self._valida(p)

    @recordar
    def _parece_verbo(self, p: str) -> bool:
        """Señal amplia de que empieza una oración (para las comas)."""
        return (p in _VERBOS_COMUNES or p in _CLITICOS_VERBALES or p == "no" or self._es_pasado(p)
                or (len(p) > 5 and p.endswith(("amos", "emos", "imos", "aron", "ieron")) and self._valida(p)))

    @recordar
    def _verbo_claro(self, p: str) -> bool:
        """Señal estricta de verbo (para «cómo», «qué»): sin formas que también sean sustantivos."""
        return (p in _VERBOS_CLAROS or p in _CLITICOS_VERBALES or p == "lo" or self.es_infinitivo(p)
                or self._es_pasado(p) or self._es_futuro(p))

    # ------------------------------------------------------------------
    def revisar(self, texto: str, opciones: OpcionesContexto | None = None,
                solo: list[tuple[int, int]] | None = None) -> list[Hallazgo]:
        """solo: los trozos que cambiaron desde la revisión anterior. Entonces no se vuelven a mirar las
        demás oraciones ni lo que no depende de las palabras de al lado (comillas, números, punto final)."""
        if not texto.strip():
            return []
        with self._cerrojo:                                  # puede haber dos análisis a la vez
            return self._revisar(texto, opciones, solo)

    def _revisar(self, texto: str, opciones: OpcionesContexto | None, solo) -> list[Hallazgo]:
        op = opciones or OpcionesContexto()
        mapa = MapaUTF16(texto)
        limpio = enmascarar(texto)
        hallazgos: list[Hallazgo] = []
        ocupado: list[tuple[int, int]] = []

        def agregar(a, b, categoria, mensaje, regla, sugerencias, descripcion):
            if b <= a or any(a < y and x < b for x, y in ocupado):
                return
            if regla == "CTX_CONCORDANCIA_ADJETIVO" and _RE_MENCION.search(texto[max(0, a - 14):a]):
                return                                       # «la palabra bonito significa…»: se cita
            ocupado.append((a, b))
            inicio = mapa.a_utf16(a)
            original = texto[a:b]
            hallazgos.append(Hallazgo(
                inicio=inicio, largo=mapa.a_utf16(b) - inicio, categoria=categoria, mensaje=mensaje,
                texto=original, motor="contexto", regla=regla, descripcion=descripcion,
                sugerencias=list(dict.fromkeys(s for s in sugerencias if s and s != original))))

        oraciones = dividir_oraciones(limpio, self._valida)
        self._pendientes: list[tuple] = []
        if op.expresiones:
            self._expresiones(limpio, agregar)
            self._gramatica(limpio, agregar)
            self._chat(limpio, agregar)
            self._parecidas(limpio, agregar)
            self._deber_de(limpio, agregar)
        if op.expresiones and solo is None:
            self._partidas(limpio, agregar)
            self._pegadas(limpio, agregar)
        if op.numeros and solo is None:
            self._numeros(limpio, agregar)
        if op.tildes:
            self._si_afirmativo(limpio, agregar)
            self._diacriticas(limpio, agregar)
            self._diacriticas_sobrantes(limpio, agregar)
            self._preterito_inicio(limpio, agregar)
        if op.puntuacion:
            self._comas_sobrantes(limpio, agregar)
        for a, b in oraciones:
            if solo is not None and not any(x <= b and a <= y for x, y in solo):
                continue
            tokens = [(m.group(), m.start(), m.end()) for m in RE_TOKEN.finditer(limpio, a, b)]
            if not tokens:
                continue
            if op.tildes:
                self._tildes_lexico(limpio, tokens, agregar)
            if op.expresiones:
                self._regimen(limpio, tokens, agregar)
                self._suenan_igual(limpio, tokens, agregar)
                self._irregulares(limpio, tokens, agregar)
                self._faltan_palabras(limpio, tokens, agregar)
                self._cotidianas(limpio, tokens, agregar)
            if op.mayusculas:
                self._nombres_en_minuscula(limpio, tokens, agregar)
            if op.concordancia:
                self._concordancia(limpio, a, b, agregar)
            if op.puntuacion:
                self._comas(limpio, a, b, agregar, op.mayusculas, op.comillas)
                self._comas_lexico(limpio, tokens, agregar)
            if op.mayusculas:
                self._mayuscula(texto, limpio, a, b, agregar)
            if op.tildes:
                self._tildes_pasado(limpio, tokens, agregar)
                self._interrogativas(limpio, tokens, agregar)
                self._por_que(limpio, tokens, agregar)
        for datos in self._pendientes:
            agregar(*datos)
        if op.mayusculas:
            self._mayusculas(limpio, agregar)                # «laz Vacaciones»: se ve al arreglar «laz»
        if solo is not None:
            return hallazgos
        if op.puntuacion:
            self._punto_final(limpio, agregar)
        if len(op.comillas) == 2:
            self._comillas(limpio, agregar, op.comillas)
        return hallazgos

    # ------------------------------------------------------------------
    # Comillas rectas → tipográficas, siempre del mismo estilo en cada par
    # ------------------------------------------------------------------
    @staticmethod
    def _comillas(t, agregar, estilo):
        apertura, cierre = estilo[0], estilo[1]
        nombre = "angulares «»" if apertura == "«" else "inglesas “”"
        abierta = False
        for m in re.finditer(r'"', t):
            i = m.start()
            antes = t[i - 1] if i > 0 else " "
            despues = t[i + 1] if i + 1 < len(t) else " "
            if antes.isspace() or antes in "([{¿¡—-:":
                es_apertura = True
            elif despues.isspace() or despues in ".,;:!?)]}…":
                es_apertura = False
            else:
                es_apertura = not abierta
            abierta = es_apertura
            agregar(i, i + 1, "tipografia",
                    f"En una tipografía cuidada se usan comillas {nombre} en lugar de las rectas (\").",
                    "CTX_COMILLAS", [apertura if es_apertura else cierre], "Comillas")

    # ------------------------------------------------------------------
    # Expresiones fijas y confusiones de palabras parecidas
    # ------------------------------------------------------------------
    def _expresiones(self, t, agregar):
        # «alas 9:00» → «a las 9:00»
        hora = (r"(?:\d{1,2}(?::\d{2}|\s*(?:h|hrs|horas|am|pm|a\.\s?m\.|p\.\s?m\.)\b)"
                r"|(?:una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)\s+"
                r"(?:de\s+la|en\s+punto|y\s+media|y\s+cuarto|menos))")
        for m in re.finditer(rf"\b(a)(las?)\s+(?={hora})", t, re.IGNORECASE):
            previa = re.search(r"(\w+)\W*$", t[max(0, m.start() - 15):m.start()])
            if previa and previa.group(1).lower() in ("las", "sus", "unas", "mis", "tus", "dos", "con", "de", "sin"):
                continue
            sug = m.group(1) + " " + m.group(2)
            agregar(m.start(), m.end(2), "ortografia",
                    f"Delante de una hora se escribe separado: «{sug}» (preposición «a» + artículo).",
                    "CTX_A_LAS", [sug], "Palabras que van separadas")
        # «11:47 pm» → «11:47 p. m.»
        for m in re.finditer(r"(?<=\d)\s?(a|p)\.?\s?m\b\.?", t, re.IGNORECASE):
            correcto = f"{m.group(1).lower()}. m."
            if m.group(0).strip() == correcto:
                continue
            agregar(m.start(1), m.end(), "ortografia",
                    f"La abreviatura de la hora se escribe «{correcto}»: en minúscula, con puntos y un espacio.",
                    "CTX_AM_PM", [correcto], "Abreviaturas")
        # «hacen dos años» → «hace dos años» (con el tiempo, «hacer» es impersonal)
        unidades = r"(?:segundos|minutos|horas|días|semanas|meses|años|siglos|décadas|ratos)"
        cantidad = (r"(?:\d+|un|una|unos|unas|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|varios|varias|"
                    r"muchos|muchas|pocos|pocas|algunos|algunas|bastantes|tantos|tantas)")
        for m in re.finditer(rf"\b(hacen|hacían|harán|hicieron)\s+{cantidad}\s+{unidades}\b"
                             r"(?!\s+(?:de|extra|extras|diarias|diarios|al|por|seguidas|seguidos)\b)",
                             t, re.IGNORECASE):
            previa = re.search(r"(\w+)\W*$", t[max(0, m.start() - 15):m.start()])
            if previa and previa.group(1).lower() in ("ellos", "ellas", "ustedes", "se", "les", "los", "las", "nos"):
                continue
            nuevo = {"hacen": "hace", "hacían": "hacía", "harán": "hará", "hicieron": "hizo"}[m.group(1).lower()]
            agregar(m.start(1), m.end(1), "gramatica",
                    f"Con expresiones de tiempo, «hacer» es impersonal y va en singular: «{nuevo}».",
                    "CTX_HACE_TIEMPO", [_igualar(m.group(1), nuevo)], "Verbos impersonales")
        # «tubo que» → «tuvo que»
        for m in re.finditer(r"\b(tubo)\s+que\b", t, re.IGNORECASE):
            previa = re.search(r"(\w+)\W*$", t[max(0, m.start() - 15):m.start()])
            if previa and previa.group(1).lower() in _DETERMINANTES_Y_MAS | {"otro", "nuevo", "primer"}:
                continue
            agregar(m.start(1), m.end(1), "ortografia",
                    "Del verbo «tener» se escribe con v: «tuvo que». «Tubo» es una pieza hueca.",
                    "CTX_TUVO", [_igualar(m.group(1), "tuvo")], "Palabras que suenan igual")
        # «hay está» → «ahí está»; «por hay» → «por ahí»
        for m in re.finditer(r"\b(hay)\s+(?=(?:me|te|se|nos|le|les|está|están|estaba|estaban|estuvo|va|van|viene|vienen|tienes|"
                             r"tiene|tenemos|nos\s+vemos)\b)", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "ortografia",
                    "Para indicar un lugar se escribe «ahí» (adverbio). «Hay» es del verbo haber.",
                    "CTX_AHI", [_igualar(m.group(1), "ahí")], "Palabras que suenan igual")
        for m in re.finditer(r"\b(?:por|de|hasta|desde)\s+(hay)\b(?!\s+(?:que|un|una|unos|unas|mucho|mucha|muchos|"
                             r"muchas|poco|pocos|pocas|varios|varias|algo|alguien|alguna|algunos|algunas|nada|"
                             r"nadie|gente|tanto|tantos|tantas|más|menos|\d))", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "ortografia",
                    "Para indicar un lugar se escribe «ahí» (adverbio). «Hay» es del verbo haber.",
                    "CTX_AHI", ["ahí"], "Palabras que suenan igual")
        # «aveces», «osea», «sinembargo»: van separadas, con mayúscula y todo («no Sinembargo, nadie…»)
        for m in _RE_SEPARADAS.finditer(t):
            sug = _SEPARADAS[m.group(1).lower()]
            agregar(m.start(1), m.end(1), "ortografia", f"Se escribe separado: «{sug}».",
                    "CTX_SEPARADO", [_igualar(m.group(1), sug)], "Palabras que van separadas")
        for m in re.finditer(r"\bv[ií]a\s+l[aá]ctea\b", t, re.IGNORECASE):
            if m.group() == "Vía Láctea" or m.group().isupper():
                continue
            agregar(m.start(), m.end(), "ortografia", "El nombre de la galaxia se escribe «Vía Láctea».",
                    "CTX_NOMBRE_PROPIO", ["Vía Láctea"], "Mayúsculas")
        for m in re.finditer(r"\b(sobretodo)\b", t, re.IGNORECASE):
            previa = re.search(r"(\w+)\W*$", t[max(0, m.start() - 15):m.start()])
            if previa and previa.group(1).lower() in _DETERMINANTES_Y_MAS:
                continue                         # «un sobretodo» (el abrigo)
            agregar(m.start(1), m.end(1), "ortografia",
                    "Con el sentido de «especialmente» se escribe separado: «sobre todo». "
                    "«Sobretodo» es un abrigo.", "CTX_SEPARADO", [_igualar(m.group(1), "sobre todo")],
                    "Palabras que van separadas")
        # «escusa» → «excusa», «toballa» → «toalla»: existen, pero casi nunca son lo que se quiere decir
        patron = r"\b(" + "|".join(_CONFUSIONES) + r")\b"
        for m in re.finditer(patron, t, re.IGNORECASE):
            if m.group(1)[0].isupper() and re.search(r"\w[\s,]*$", t[max(0, m.start() - 3):m.start()]):
                continue                         # con mayúscula en medio de la frase: apellido («Oliver Asín»)
            correcta, mensaje = _CONFUSIONES[m.group(1).lower()]
            agregar(m.start(1), m.end(1), "ortografia", mensaje, "CTX_CONFUSION",
                    [_igualar(m.group(1), correcta)], "Palabras parecidas")
        self._perifrasis(t, agregar)
        # «precios caros» → «precios altos»
        for m in re.finditer(r"\b(precios?|costos?|costes?)\b((?:\s+\w+){0,3}?)\s+(car[oa]s?|barat[oa]s?)\b",
                             t, re.IGNORECASE):
            adj = m.group(3).lower()
            plural = "s" if adj.endswith("s") else ""
            if adj.startswith("car"):
                opciones = ["alto" + plural, "elevado" + plural]
            else:
                opciones = ["bajo" + plural, "reducido" + plural]
            agregar(m.start(3), m.end(3), "estilo",
                    "Un precio es alto o bajo; «caro» y «barato» se dicen del producto.",
                    "CTX_PRECIO_CARO", opciones, "Palabra imprecisa")
        # Fórmulas: «E=mc2» → «E = mc²»
        for m in re.finditer(r"(?<![\w=])([A-Za-z]{1,3})=([A-Za-z]{1,4})(\d)?(?![\w=])", t):
            exp = {"2": "²", "3": "³"}.get(m.group(3) or "", m.group(3) or "")
            agregar(m.start(), m.end(), "tipografia",
                    "En una fórmula van espacios alrededor del signo «=» y los exponentes, en superíndice.",
                    "CTX_FORMULA", [f"{m.group(1)} = {m.group(2)}{exp}"], "Símbolos")

    def _perifrasis(self, t, agregar):
        """Perífrasis sin «a»: «volví abrir», «va hacer», «empezó llover»."""
        verbos = (r"voy|vas|va|vamos|van|iba|ibas|íbamos|iban|vaya|vayas|vayamos|vayan|iré|irás|irá|iremos|irán|"
                  r"vuelvo|vuelves|vuelve|volvemos|vuelven|volvía|volvías|volvíamos|volvían|volví|volviste|volvió|"
                  r"volvimos|volvieron|volveré|volverá|volver|volviendo|vuelva|vuelvan|"
                  r"empiezo|empiezas|empieza|empezamos|empiezan|empezaba|empezaban|empecé|empezó|empezaron|empezar|"
                  r"comienzo|comienza|comienzan|comenzaba|comencé|comenzó|comenzaron|comenzar|"
                  r"aprendí|aprendió|aprendieron|aprender|aprendo|aprende|aprendemos")
        for m in re.finditer(rf"\b({verbos})\s+(\w+)\b", t, re.IGNORECASE):
            verbo, siguiente = m.group(1), m.group(2)
            if not self.es_infinitivo(siguiente):
                continue
            if siguiente.lower() == "haber" and (
                    re.match(r"\s+(?:si|qué|que|cómo|quién|dónde|cuándo|cuál)\b", t[m.end(2):m.end(2) + 10], re.IGNORECASE) or
                    verbo.lower() in ("voy", "vas", "vamos", "iré", "irás", "iremos", "vayas", "vayamos") and
                    re.match(r"\s+(?:al?|la|el|los|las|mi|mis|tu|tus|su|sus|una?)\b", t[m.end(2):m.end(2) + 8], re.IGNORECASE)):
                agregar(m.start(1), m.end(2), "gramatica",
                        f"Es «{verbo} a ver si…» (del verbo «ver»), no «haber».", "CTX_A_VER",
                        [f"{verbo} a ver"], "Palabras que suenan igual")
                continue
            if siguiente.lower() == "hacer" and (self._adjetivo_tras(t, m.end(2)) or self._es_un_evento(t, m.start(1), m.end(2))):
                agregar(m.start(1), m.end(2), "gramatica",
                        f"Falta la «a» y el verbo es «ser»: «{verbo} a ser». «Hacer» es fabricar o realizar algo.",
                        "CTX_PERIFRASIS_A", [f"{verbo} a ser", f"{verbo} a {siguiente}"], "Preposición que falta")
                continue
            agregar(m.start(1), m.end(2), "gramatica",
                    f"Falta la preposición «a»: «{verbo} a {siguiente}».", "CTX_PERIFRASIS_A",
                    [f"{verbo} a {siguiente}"], "Preposición que falta")
        # «iba a hacer fácil» → «iba a ser fácil» (ser + adjetivo; «hacer» es fabricar o realizar)
        for m in re.finditer(r"\b(?:voy|vas|va|vamos|van|iba|ibas|íbamos|ibamos|iban|ir|vaya|vayan|irá|iría)\s+a\s+"
                             r"(hacer)\b", t, re.IGNORECASE):
            if self._adjetivo_tras(t, m.end(1)) or self._es_un_evento(t, m.start(), m.end(1)):
                agregar(m.start(1), m.end(1), "gramatica",
                        "Con un adjetivo, un lugar o una fecha el verbo es «ser»: «va a ser fácil», «va a ser el lunes». "
                        "«Hacer» es fabricar o realizar algo.", "CTX_HACER_SER",
                        [_igualar(m.group(1), "ser")], "Palabras que suenan igual")

    @staticmethod
    def _es_un_evento(t, inicio, fin) -> bool:
        """«La fiesta va a hacer en mi casa», «la junta va hacer el lunes»: un acto no hace nada, es."""
        return bool(re.match(r"\s+(?:en\s+(?:mi|tu|su|la|el|un|una|casa|línea)\b|a\s+las?\s+[\dúu]|el\s+(?:lunes|martes|miércoles|jueves|"
                             r"viernes|sábado|domingo|próximo|día|\d)|mañana\b|hoy\b|pronto\b|aquí\b|ahí\b)", t[fin:fin + 25])) and \
            bool(re.search(r"\b(?:fiesta|boda|junta|reunión|examen|clase|partido|concierto|evento|cumpleaños|ceremonia|misa|cena|"
                           r"posada|graduación|cita|entrega|presentación|curso|inauguración|carrera|final|convivio|bautizo|entierro|"
                           r"función|conferencia|taller|torneo|baile|desfile|inscripción)\s+(?:\w+\s+){0,3}$", t[max(0, inicio - 60):inicio],
                           re.IGNORECASE))

    @staticmethod
    def _adjetivo_tras(t, fin) -> bool:
        """¿Tras la posición 'fin' viene un adjetivo que va con «ser» («fácil», «muy difícil») y
        se acaba ahí la frase? («hacer fácil la tarea» es correcto: «volver fácil»)."""
        m = re.match(r"\s+(?:(?:muy|más|mas|menos|tan|bastante|demasiado|súper|super)\s+)?(\w+)"
                     r"(?=\s*(?:[.,;:!?)»\"”]|$)|\s+(?:y|e|o|u|ni|pero|porque|para|si|cuando|aunque)\b)", t[fin:fin + 60])
        return bool(m) and m.group(1).lower() in _ADJETIVOS_SER

    # ------------------------------------------------------------------
    # Gramática frecuente: haber impersonal, dequeísmo, queísmo, a/ha, contracciones...
    # (LanguageTool detecta casi todas; aquí quedan también para cuando no está activo)
    # ------------------------------------------------------------------
    def _gramatica(self, t, agregar):
        def previa(m):
            r = re.search(r"(\w+)\W*$", t[max(0, m.start() - 20):m.start()])
            return r.group(1).lower() if r else ""

        participio = (r"(?:\w+(?:ado|ada|ados|adas|ido|ida|idos|idas)|hecho|dicho|visto|puesto|vuelto|escrito|"
                      r"roto|muerto|abierto|cubierto|resuelto|devuelto|descubierto|impreso|frito)")
        no_participios = {"mediados", "medida", "medidas", "cuidado", "pedido", "partido", "lado", "grado",
                          "costado", "salvo", "escondidas", "menudo", "nado", "todo", "nada", "vida", "ida",
                          "comida", "salida", "llegada", "entrada", "bebida", "medio", "modo"}
        # «Habían muchas personas» → «había»
        cuantificador = (r"(?:muchos|muchas|varios|varias|algunos|algunas|pocos|pocas|demasiados|demasiadas|tantos|"
                         r"tantas|unos|unas|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|cientos|miles|"
                         r"numerosos|numerosas|bastantes|\d+)")
        singular = {"habían": "había", "hubieron": "hubo", "habrán": "habrá", "habrían": "habría", "hayan": "haya",
                    "hubieran": "hubiera", "hubiesen": "hubiese"}
        for m in re.finditer(rf"\b(habían|hubieron|habrán|habrían|hayan|hubieran|hubiesen)\s+(?={cuantificador}\b)",
                             t, re.IGNORECASE):
            if previa(m) in ("ellos", "ellas", "ustedes", "nosotros", "se", "les", "los", "las"):
                continue
            nuevo = singular[m.group(1).lower()]
            agregar(m.start(1), m.end(1), "gramatica",
                    f"«Haber» con el sentido de «existir» es impersonal y va en singular: «{nuevo}».",
                    "CTX_HABER_IMPERSONAL", [_igualar(m.group(1), nuevo)], "Verbos impersonales")
        for m in re.finditer(rf"\b(hubieron)\s+(?!de\b|{participio}\b)\w+", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "gramatica",
                    "«Haber» con el sentido de «existir» es impersonal y va en singular: «hubo».",
                    "CTX_HABER_IMPERSONAL", [_igualar(m.group(1), "hubo")], "Verbos impersonales")
        for m in re.finditer(r"\b(habemos)\b", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "gramatica",
                    "«Habemos» no se usa por «somos» o «estamos»: mejor «somos», «estamos» o «hay».",
                    "CTX_HABEMOS", ["somos", "estamos", "hay"], "Verbos impersonales")
        # «Haber si vienes» → «A ver si»; «debe a ver sido» → «haber sido»
        pregunta = r"(?:qu[eé]|c[oó]mo|cu[aá]ndo|qui[eé]n(?:es)?|d[oó]nde|cu[aá]l(?:es)?|cu[aá]nt[oa]s?)"
        for m in re.finditer(rf"\b(haver|aver|aber)\s+(?:si|{pregunta})\b", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "ortografia", "Es «a ver» (del verbo «ver»), en dos palabras.",
                    "CTX_A_VER", [_igualar(m.group(1), "a ver")], "Palabras que suenan igual")
        for m in re.finditer(rf"\b(haber)\s+{pregunta}\b", t, re.IGNORECASE):
            if self._inicio_de_oracion(t, m.start(1)):       # «Haber cuándo nos vemos»
                agregar(m.start(1), m.end(1), "ortografia", "Es «a ver» (del verbo «ver»), no «haber».",
                        "CTX_A_VER", [_igualar(m.group(1), "a ver")], "Palabras que suenan igual")
        for m in re.finditer(r"\b(haber)\s+si\b", t, re.IGNORECASE):
            if previa(m) in ("a", "puede", "pueden", "podría", "podrían", "debe", "deben", "debería", "suele",
                             "parece", "va", "van", "iba", "tiene", "tienen", "hay"):
                continue
            agregar(m.start(1), m.end(1), "ortografia", "Es «a ver si» (del verbo «ver»), no «haber si».",
                    "CTX_A_VER", [_igualar(m.group(1), "a ver")], "Palabras que suenan igual")
        for m in re.finditer(r"\b(a ver)\s+(?:sido|estado|habido|hecho|tenido|dicho|podido|sabido)\b", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "ortografia", "Con un participio va el verbo «haber»: «haber sido».",
                    "CTX_HABER", [_igualar(m.group(1), "haber")], "Palabras que suenan igual")
        # «He echo» → «he hecho»
        for m in re.finditer(r"\b(?:he|has|ha|hemos|han|había|habías|habíamos|habían|haber|habría|hubiera|habrá|"
                             r"habrán|habiendo|haya|hayas|hayan)\s+(echo|echa|echos|echas)\b(\s+de\s+menos)?",
                             t, re.IGNORECASE):
            sug = "echado" if m.group(2) else "hecho"
            agregar(m.start(1), m.end(1), "ortografia",
                    f"Es el participio de «{'echar' if m.group(2) else 'hacer'}»: «{sug}».", "CTX_HECHO",
                    [sug], "Palabras que suenan igual")
        # «Me a gustado» → «me ha gustado»; «yo e visto» → «he visto»
        for m in re.finditer(rf"\b(?i:me|te|se|lo|la|le|nos|les|los|las|no|ya|siempre|nunca|todavía|aún|también|"
                             rf"jamás)\s+(a)\s+({participio})\b", t):
            if m.group(2).lower() in no_participios:
                continue
            agregar(m.start(1), m.end(1), "ortografia",
                    "Delante de un participio va el verbo «haber»: «ha» (con h).", "CTX_A_HA", ["ha"],
                    "Palabras que suenan igual")
        for m in re.finditer(rf"(?:^|(?<=[\s,;:¿¡\"«(]))(e)\s+({participio})\b", t):
            if m.group(2)[0].lower() in "ih" or m.group(2).lower() in no_participios or \
                    previa(m) in ("la", "una", "letra", "vocal", "de", "con", "sin"):
                continue                         # «leído e interpretado»: conjunción; «la e cerrada»: letra
            agregar(m.start(1), m.end(1), "ortografia",
                    "Delante de un participio va el verbo «haber»: «he» (con h).", "CTX_A_HA", ["he"],
                    "Palabras que suenan igual")
        # «Voy ha comer» → «voy a comer»
        for m in re.finditer(r"\b(?:voy|vas|va|vamos|van|iba|ibas|iban|íbamos|vaya|fue|fui|fueron|vino|vine|vinieron|"
                             r"volví|volvió|empezó|empecé|comenzó|ayudó)\s+(ha)\s+(\w+)", t, re.IGNORECASE):
            if self.es_infinitivo(m.group(2)):
                agregar(m.start(1), m.end(1), "ortografia",
                        "Delante de un infinitivo va la preposición «a», sin h.", "CTX_A_HA", ["a"],
                        "Palabras que suenan igual")
        # «Que lo halla terminado» → «haya»
        for m in re.finditer(rf"\b(halla|hallas|hallan|hallamos)\s+(?={participio}\b)", t, re.IGNORECASE):
            antes = t[max(0, m.start() - 25):m.start()].lower()
            if previa(m) == "se" or not re.search(r"\b(?:que|ojalá|aunque|quizá|quizás|cuando)\s+(?:\w+\s+)?$", antes):
                continue
            nuevo = {"halla": "haya", "hallas": "hayas", "hallan": "hayan", "hallamos": "hayamos"}[m.group(1).lower()]
            agregar(m.start(1), m.end(1), "ortografia",
                    f"Del verbo «haber» es «{nuevo}». «Halla» es del verbo «hallar» (encontrar).", "CTX_HAYA",
                    [_igualar(m.group(1), nuevo)], "Palabras que suenan igual")
        # «Que valla a la tienda» → «vaya»
        for m in re.finditer(r"\b(?:que|ojalá|no|se|me|te|le|nos|les)\s+(valla|vallas|vallan|vallamos|baya|bayas|"
                             r"bayan|bayamos)\b", t, re.IGNORECASE):
            palabra = m.group(1).lower()
            nuevo = "vay" + palabra[4 if palabra.startswith("vall") else 3:]
            agregar(m.start(1), m.end(1), "ortografia",
                    f"Del verbo «ir» es «{nuevo}». «Valla» es una cerca y «baya», un fruto.", "CTX_VAYA",
                    [_igualar(m.group(1), nuevo)], "Palabras que suenan igual")
        # «Ay que estudiar» → «hay que»
        for m in re.finditer(r"\b(ay)\s+que\s+(\w+)", t, re.IGNORECASE):
            if self.es_infinitivo(m.group(2)):
                agregar(m.start(1), m.end(1), "ortografia",
                        "«Hay que» + infinitivo es del verbo «haber». «Ay» es una exclamación.", "CTX_HAY",
                        [_igualar(m.group(1), "hay")], "Palabras que suenan igual")
        # «Tal ves», «a la ves», «en ves de» → «vez»
        for m in re.finditer(r"\b(?:a la|tal|otra|una|cada|alguna|última|primera|esta|esa|en|de)\s+(ves)\b(?=\s+(?:de|en|que|más|menos)\b|\s*[.,;:!?)]|\s+\w)",
                             t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "ortografia",
                    "«Vez» (ocasión) se escribe con z. «Ves» es del verbo «ver».", "CTX_VEZ", ["vez"],
                    "Palabras que suenan igual")
        # «De el libro» → «del libro»; «a el» → «al» (o «a él» si es pronombre)
        for m in re.finditer(r"\b((?i:de|a))\s+(el)\b(\s*)(\W?)(\w*)", t):
            prep = m.group(1)
            siguiente = m.group(5).lower()
            delante = re.search(r"(\w+)\s+$", t[max(0, m.start(1) - 25):m.start(1)])
            delante = delante.group(1).lower() if delante else ""
            if prep == "de" and delante in ("me", "te", "se", "le", "les", "nos"):
                continue
            if prep.lower() == "a" and siguiente == "que" and re.fullmatch(
                    r"(?:d[ií]|dí?ga|p[ií]de|p[ií]da|pregúnta|pregunta|avísa|avisa|cuénta|cuenta|explíca|explica|recuérda|"
                    r"recuerda|háblan?|habla|escríbe|escribe|ordéna|exíge|ruéga|suplíca)le", delante):
                agregar(m.start(1), m.end(2), "gramatica", "Si hablas de esa persona es el pronombre: «a él», con tilde.",
                        "CTX_CONTRACCION", [f"{prep} él", _igualar(prep, "al")], "Contracciones")
                continue
            if siguiente == "salvador" and not m.group(4).strip() and prep.islower():
                continue                                     # «viajó a el salvador»: el país
            pronombre = (m.group(4) and not m.group(4).isspace()) or not siguiente or \
                siguiente in ("y", "o", "también", "tampoco", "mismo", "misma", "no", "solo", "ni", "qué", "le", "les") or \
                (siguiente != "que" and self._verbo_claro(siguiente))
            if pronombre:
                sug = f"{prep} él"
                mensaje = "Es el pronombre personal: lleva tilde, «él»."
            else:
                sug = _igualar(prep, "del" if prep.lower() == "de" else "al")
                mensaje = f"«{prep} el» se contrae: «{sug.lower()}»."
                otra = self._articulo_que_va(t, m.end(2)) if not m.group(4).strip() else None
                if otra:                                     # «a el baja», «de el dos accidentes»
                    nombre = t[m.end(2):m.end(5)].strip()
                    agregar(m.start(1), m.end(2), "gramatica", f"Con «{nombre}» va «{otra}»: «{prep} {otra}».",
                            "CTX_CONTRACCION", [f"{prep} {otra}", sug], "Contracciones")
                    continue
            datos = (m.start(1), m.end(2), "gramatica", mensaje, "CTX_CONTRACCION", [sug], "Contracciones")
            if _RE_OTRA_PREPOSICION.search(t[max(0, m.start() - 20):m.start()]):
                self._pendientes.append(datos)               # «se convirtió a el…»: antes se mira si es «en el»
            else:
                agregar(*datos)
        # Dequeísmo y queísmo con listas de formas, para cuando falta el léxico (ver ReglasRegimen)
        if self._morfo_disponible() is None:
            self._que_y_de_que(t, agregar)
        # «Aún así» → «aun así»; «aun no llega» → «aún»
        for m in re.finditer(r"\b(aún)\s+así\b", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "ortografia", "«Aun así» (incluso así) se escribe sin tilde.",
                    "CTX_AUN", [_igualar(m.group(1), "aun")], "Tilde diacrítica")
        # («aun más» puede ser «incluso más»: no se toca)
        for m in re.finditer(r"\b(aun)\s+(?=(?:no|está|están|estaba|estaban|estás|estoy|estamos|sigue|siguen|"
                             r"seguía|queda|quedan|quedaba|falta|faltan|faltaba|hay|había|tengo|tiene|tienen|tenía|"
                             r"existe|existen|vive|viven|recuerdo|recuerda|puedo|puede|pueden|quiero|quiere)\b)"
                             r"(?!no\s+\w+ndo\b)", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "ortografia",
                    "Con el sentido de «todavía» lleva tilde: «aún».", "CTX_AUN", [_igualar(m.group(1), "aún")],
                    "Tilde diacrítica")

    @staticmethod
    def _que_y_de_que(t, agregar):
        # Dequeísmo: «pienso de que» → «pienso que»
        verbos_dq = (r"(?:pienso|piensas|piensa|pensamos|piensan|pensaba|pensábamos|pensaban|pensé|pensó|pensaron|"
                     r"creo|crees|cree|creemos|creen|creía|creíamos|creían|creí|creyó|creyeron|opino|opinas|opina|"
                     r"opinamos|opinan|opinaba|opinó|considero|considera|consideran|consideraba|consideró|supongo|"
                     r"supone|suponía|supuse|supuso|imagino|imagina|imaginaba|imaginé|imaginó|dijo|dije|dijeron|"
                     r"dice|dicen|decía|decían|afirmó|afirma|afirman|aseguró|asegura|aseguran|comentó|comenta|"
                     r"comentaron|resulta|resultó|parece|parecía|pareció|es\s+posible|es\s+probable|es\s+necesario|"
                     r"es\s+obvio|es\s+evidente|es\s+seguro)")
        for m in re.finditer(rf"\b{verbos_dq}\s+(de que)\b(?!\s+(?:manera|modo|forma|trata|trataba|iba|va|lado|"
                             r"color|tamaño|parte|tipo|clase)\b)", t, re.IGNORECASE):
            if re.search(r"\bque\s+(?:\w+\s+){0,2}$", t[max(0, m.start() - 30):m.start()]):
                continue                         # «eso que dicen de que…»: «de que» completa a «eso»
            agregar(m.start(1), m.end(1), "gramatica",
                    "Dequeísmo: este verbo no lleva «de» delante de «que».", "CTX_DEQUEISMO", ["que"],
                    "Dequeísmo y queísmo")
        # Queísmo: «me di cuenta que» → «me di cuenta de que»
        frases_q = (r"(?:me\s+di|te\s+diste|se\s+dio|nos\s+dimos|se\s+dieron|darse|darme|darte|date|me\s+doy|"
                    r"te\s+das|se\s+da|nos\s+damos|se\s+dan)\s+cuenta|"
                    r"(?:estoy|estás|está|estaba|estábamos|estaban|estamos|están|estuve|estuvo)\s+"
                    r"(?:seguro|segura|seguros|seguras|convencido|convencida|convencidos|convencidas)|"
                    r"a\s+pesar|en\s+caso|a\s+fin|con\s+el\s+fin|no\s+cabe\s+duda|no\s+hay\s+duda|no\s+había\s+duda|"
                    r"(?:me|te|nos)\s+(?:acuerdo|acuerdas|acordamos|acordé|acordaste)|"   # «se acordó que» = se pactó
                    r"(?:me|te|se|nos)\s+(?:olvidé|olvidaste|olvidó|olvido|enteré|enteraste|enteró|enteramos|"
                    r"enteraron|percaté|percató)|"
                    r"me\s+alegro|me\s+alegré|te\s+alegras|se\s+alegra|se\s+alegró|se\s+alegran|nos\s+alegramos|"   # «me alegra que» es correcto
                    r"(?:tengo|tenía|tiene|tienes)\s+ganas|caí\s+en\s+la\s+cuenta|cayó\s+en\s+la\s+cuenta")
        for m in re.finditer(rf"\b(?:{frases_q})\s+(que)\b", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "gramatica",
                    "Queísmo: esta expresión necesita «de»: «de que».", "CTX_QUEISMO", ["de que"],
                    "Dequeísmo y queísmo")

    # ------------------------------------------------------------------
    # Tildes diacríticas: mí, tú, él, sé, dé, por qué, qué/cómo en preguntas y exclamaciones
    # ------------------------------------------------------------------
    def _diacriticas(self, t, agregar):
        def poner(m, sug, mensaje, regla="CTX_TILDE_DIACRITICA"):
            agregar(m.start(1), m.end(1), "ortografia", mensaje, regla, [_igualar(m.group(1), sug)],
                    "Tilde diacrítica")

        fin_o_pron = r"(?=\s*(?:[.,;:!?)»\"”]|$)|\s+(?:me|te|se|lo|la|le|les|los|las|mismo|misma|también|tampoco|no|nada|y|o|ni|que)\b)"
        for m in re.finditer(rf"\b(?:a|para|de|por|sin|contra|hacia|ante|tras|hasta|desde|en|sobre)\s+(mi){fin_o_pron}",
                             t, re.IGNORECASE):
            poner(m, "mí", "Es el pronombre (a mí, para mí): lleva tilde. Sin tilde, «mi» es posesivo (mi casa).")
        verbos_tu = (r"eres|estás|tienes|sabes|puedes|quieres|vas|haces|dices|crees|piensas|fuiste|eras|estabas|tenías|"
                     r"sabías|has|habías|serás|tendrás|podrías|deberías|debes|necesitas|vienes|ves|conoces|entiendes|"
                     r"sientes|hablas|juegas|trabajas|vives|comes|mismo|misma|también|tampoco|no|me|te|lo|la|le|les|"
                     r"nos|los|las|y\s+yo")
        for m in re.finditer(rf"\b(tu)\b(?=\s+(?:{verbos_tu})\b|\s*[.,;:!?)»\"”]|\s*$)", t, re.IGNORECASE):
            poner(m, "tú", "Es el pronombre personal: lleva tilde, «tú». Sin tilde, «tu» es posesivo (tu casa).")
        # (sin «vino», que también es la bebida, ni «también», por «el también llamado…»)
        verbos_el = (r"es|era|fue|está|estaba|estuvo|tiene|tenía|tuvo|dijo|dice|decía|hizo|hace|hacía|sabe|sabía|supo|"
                     r"quiere|quería|quiso|puede|podía|pudo|va|iba|viene|venía|vive|vivía|llegó|llega|salió|"
                     r"sale|ha|había|habrá|será|me|te|se|lo|le|les|nos|los")
        for m in re.finditer(rf"\b((?i:el))\b(?=\s+(?:{verbos_el})\b)", t):
            if re.search(r"\b(?:de|a)\s*$", t[max(0, m.start() - 4):m.start()], re.IGNORECASE):
                continue                         # «de el», «a el»: los revisa la regla de contracciones
            poner(m, "él", "Es el pronombre personal: lleva tilde, «él». Sin tilde, «el» es artículo (el libro).")
        for m in re.finditer(r"\b(?:yo|no|ya|lo|tampoco|también|bien|ahora)\s+(se)\b(?=\s*(?:[.,;:!?)»\"”]|$)|\s+(?:que|si|"
                             r"cómo|como|dónde|donde|cuándo|cuando|quién|quien|qué|nada|mucho|poco|muy|bien|leer|nadar|"
                             r"cocinar|manejar|hacerlo)\b)", t, re.IGNORECASE):
            poner(m, "sé", "Del verbo «saber» lleva tilde: «sé». Sin tilde, «se» es pronombre (se fue).")
        for m in re.finditer(r"(?:^|(?<=[.!?¡¿]\s))(Se)\s+(?=que\b)", t):
            poner(m, "sé", "Del verbo «saber» lleva tilde: «Sé que…».")
        for m in re.finditer(r"\b(?:que|ojalá)\s+(?:no\s+)?(?:me|te|le|nos|les|se\s+lo|se\s+la|se\s+los|se\s+las)\s+(de)\b"
                             r"(?!\s+(?:verdad|nuevo|repente|pronto|veras|hecho|inmediato|golpe|momento|vez|cerca|lejos|"
                             r"prisa|broma|acuerdo|parte|lado)\b)", t, re.IGNORECASE):
            poner(m, "dé", "Del verbo «dar» lleva tilde: «dé». Sin tilde, «de» es preposición.")
        # Preguntas y exclamaciones directas
        for m in re.finditer(r"¿\s*(?:y\s+|pero\s+|entonces\s+)?(por que|porque)\b", t, re.IGNORECASE):
            poner(m, "por qué", "En una pregunta se escribe «por qué», separado y con tilde.", "CTX_POR_QUE")
        for m in re.finditer(r"\b(porque)\s*\?", t, re.IGNORECASE):
            poner(m, "por qué", "En una pregunta se escribe «por qué», separado y con tilde.", "CTX_POR_QUE")
        for m in re.finditer(r"\b(?:el|un|su|este|ese|aquel)\s+(por qué|por que|porque)\b", t, re.IGNORECASE):
            poner(m, "porqué", "Como sustantivo (el motivo) se escribe junto y con tilde: «el porqué».", "CTX_POR_QUE")
        preps = r"(?:y|pero|entonces|a|de|en|con|por|para|desde|hasta|hacia|sin|sobre|según)"
        for m in re.finditer(rf"¿\s*({preps}\s+)?(como|donde|adonde|cuando|quien|quienes|cual|cuales|cuanto|cuanta|"
                             rf"cuantos|cuantas|que)\b(?:\s+(\w+))?", t, re.IGNORECASE):
            prep = (m.group(1) or "").strip().lower()
            palabra = m.group(2).lower()
            siguiente = (m.group(3) or "").lower()
            if palabra == "que" and (siguiente in ("no", "sí", "si", "tú", "usted", "ustedes") or prep == "a"):
                continue                         # pregunta eco «¿Que no vienes?»; apuesta «¿A que no…?»
            if palabra == "como" and (siguiente.startswith(("cuánt", "cuant")) or siguiente in
                                      _COMO_COMPARATIVO | {"qué", "que", "a", "yo", "tú", "él", "ella"}):
                continue                         # «¿Como las otras?», «¿Como cuánto?»: comparación
            if palabra == "que" and not prep and siguiente in ("el", "los", "mi", "su", "este", "esta", "ese", "esa"):
                continue                         # «¿Que el vecino fue a verte?»: repite lo que ha oído
            if palabra in ("que", "cuando", "donde") and m.group(2).islower() and \
                    re.search(r"[?,—]\s*$", t[max(0, m.start() - 4):m.start()]):
                continue                         # «—¿Qué? ¿que eres tú?»: pregunta eco que sigue a otra
            agregar(m.start(2), m.end(2), "ortografia",
                    f"Las palabras interrogativas llevan tilde: «¿{INTERROGATIVOS[palabra]}…?».",
                    "CTX_INTERROGATIVA_DIRECTA", [_igualar(m.group(2), INTERROGATIVOS[palabra])], "Tilde diacrítica")
        exclamables = (r"bueno|buena|buen|bonito|bonita|lindo|linda|rico|rica|padre|chido|raro|rara|extraño|extraña|"
                       r"bien|mal|horror|miedo|asco|pena|lástima|susto|suerte|gusto|emoción|alegría|triste|gracioso|"
                       r"graciosa|difícil|fácil|grande|frío|calor|hambre|sueño|cansancio|increíble|horrible|feo|fea|"
                       r"sorpresa|vergüenza|coraje|flojera|hermoso|hermosa|maravilla|maravilloso|desastre|tontería|"
                       r"barbaridad|locura|interesante|aburrido|aburrida|curioso|curiosa|casualidad|coincidencia|"
                       r"alivio|felicidad|delicia|precioso|preciosa|caro|cara|barato|cantidad|manera|forma|onda")
        for m in re.finditer(rf"¡\s*(que)\s+(?=(?:{exclamables})\b)", t, re.IGNORECASE):
            poner(m, "qué", "En una exclamación lleva tilde: «¡Qué…!».", "CTX_INTERROGATIVA_DIRECTA")
        for m in re.finditer(r"¡\s*(cuanto|cuanta|cuantos|cuantas)\b(?!\s+(?:si|antes)\b)", t, re.IGNORECASE):
            poner(m, INTERROGATIVOS[m.group(1).lower()], "En una exclamación lleva tilde.", "CTX_INTERROGATIVA_DIRECTA")
        # «¡Cómo llueve!», «¡Cómo te quiero!», «¡Cómo no!»; pero «¡como a los hombres…!», «¡Como yo!»,
        # «¡Como que no!»: comparación o causa, sin tilde
        for m in re.finditer(r"¡\s*(como)\s+(\w+)(\s*[!.,])?", t, re.IGNORECASE):
            siguiente = m.group(2).lower()
            if (siguiente == "no" and m.group(3)) or siguiente in ("me", "te", "le", "les", "nos", "se", "lo", "la") \
                    or (siguiente not in _COMO_COMPARATIVO and siguiente not in _PRONOMBRES
                        and siguiente not in ("a", "que", "no") and self._verbo_claro(siguiente)):
                poner(m, "cómo", "En una exclamación lleva tilde: «¡Cómo…!».", "CTX_INTERROGATIVA_DIRECTA")

    def _numeros(self, t, agregar):
        for m in re.finditer(rf"(?<![\d.,:/\-])\b([2-9])\s+(?=(?:{_SUSTANTIVOS_CONTABLES})\b)", t, re.IGNORECASE):
            agregar(m.start(1), m.end(1), "estilo",
                    "En textos que no son técnicos, los números que se dicen en una palabra se escriben con "
                    f"letra: «{_NUMEROS[m.group(1)]}».", "CTX_NUMERO_LETRA", [_NUMEROS[m.group(1)]],
                    "Números")

    # ------------------------------------------------------------------
    # «sí» afirmativo
    # ------------------------------------------------------------------
    def _si_afirmativo(self, t, agregar):
        def marcar(inicio, mensaje):
            agregar(inicio, inicio + 2, "ortografia", mensaje, "CTX_SI_AFIRMATIVO",
                    [_igualar(t[inicio:inicio + 2], "sí")], "Tilde diacrítica")

        cierre = (r"(?=\s*(?:[.;:!?)»\"”]|$|,\s*(?:pero|aunque|y|porque|que|entonces|claro|ya|así)\b)"
                  r"|\s+(?:porque|por\s+que|pues|ya\s+que)\b)")
        for m in re.finditer(rf"\bque (si)\b{cierre}", t, re.IGNORECASE):
            marcar(m.start(1), "Como afirmación lleva tilde: «que sí».")
        # «Creo que si va a venir.», «Yo si quiero ir.»: sin otra oración detrás, no es una condición
        for m in re.finditer(r"(?:\b(?:creo|pienso|supongo|dice|dijo|dicen|digo|espero|seguro|segura|claro)\s+que|"
                             r"(?:(?<=[.,;:!?¿¡\n])\s*|(?<=\by )|(?<=\bpero )|(?<=\bque )|^\s*)(?:pero|(?P<quien>yo|tú|él|ella|nosotros|ellos|ellas|ustedes|"
                             r"usted|el|tu)|eso|esto|hoy|ahora|a mí|a él|a ella|a ti|a ellos|a nosotros))\s+(?P<si>si)\s+"
                             r"(?:(?:me|te|le|les|nos|se|lo|la|los|las)\s+){0,2}(?P<verbo>\w{2,})[^,;:.!?¿¡\n]*[.!\n]", t + "\n",
                             re.IGNORECASE | re.MULTILINE):
            morfo, resto = self._morfo_disponible(), re.findall(r"\w+", m.group()[m.start("verbo") - m.start():].lower())
            if morfo and any(v.clave[2:4] in ("IP", "IF", "IS") for v in morfo.verbos(resto[0])) and (
                    m.group("quien") or not morfo.sustantivo(resto[0])) and not morfo.adjetivo(resto[0]) and \
                    not any(morfo.verbos(x) and x not in ("como", "para", "entre", "sobre") and (
                        previa in ("me", "te", "se", "le", "les", "nos", "no") or not morfo.sustantivo(x) and not morfo.adjetivo(x))
                            for previa, x in zip(resto, resto[1:])) and "que" not in resto:
                marcar(m.start("si"), "Es una afirmación, no una condición: lleva tilde, «sí».")
                if (m.group("quien") or "").lower() in ("el", "tu"):                     # «El si vino», «tu si puedes»
                    a, b = m.span("quien")
                    agregar(a, b, "ortografia", "Es el pronombre personal: lleva tilde.", "CTX_TILDE_DIACRITICA",
                            [_igualar(t[a:b], {"el": "él", "tu": "tú"}[t[a:b].lower()])], "Tilde diacrítica")
        # Contraste con el mismo verbo negado antes: «no nos importaba… le expliqué que si me importa»
        for m in re.finditer(r"\bque\s+(si)\s+(?:(?:me|te|le|les|nos|se|lo|la)\s+)?(\w{5,})", t, re.IGNORECASE):
            verbo = m.group(2).lower()
            if verbo.endswith(("ra", "se", "ran", "sen", "ras", "ses")):
                continue                         # «que si quisiera…»: condición
            previo = t[max(0, m.start() - 250):m.start()].lower()
            negados = re.findall(r"\bno\s+(?:(?:me|te|le|les|nos|se|lo|la)\s+)*(\w{5,})", previo)
            if any(n[:5] == verbo[:5] for n in negados):
                marcar(m.start(1), "Es una afirmación que contrasta con el «no» anterior: lleva tilde, «sí».")
        for m in re.finditer(r"\b\w+ (si), \w+ no\b(?=\s*[.;!»”\"]|\s+en\b)", t):   # «Cuba si, yanquis no»
            marcar(m.start(1), "Como afirmación lleva tilde: «sí».")
        for m in re.finditer(r"\b(?:para|por|de|en|a|entre|ante|contra|sobre|hacia)\s+(si)\s+(?:mism[oa]s?)\b",
                             t, re.IGNORECASE):
            marcar(m.start(1), "Es pronombre reflexivo y lleva tilde: «sí mismo».")
        for m in re.finditer(r"\b(si) que\b(?!\s+(?:no|si)\b)", t, re.IGNORECASE):
            antes = t[max(0, m.start() - 12):m.start()].lower()
            if re.search(r"\b(como|ver|saber|preguntar|pregunto|preguntó)\s*$", antes):
                continue
            marcar(m.start(1), "Afirmación enfática: «sí que».")
        for m in re.finditer(r"\b(?:eso|ahora|esta vez|ellos|ellas|él|ella|yo|tú|nosotros|ustedes|usted)\s+(si)\b(?=\s*,)",
                             t, re.IGNORECASE):
            marcar(m.start(1), "Como afirmación lleva tilde: «sí».")
        # Contraste con un «no» anterior: «unos decían que no venía, otros que si iba»
        for m in re.finditer(r"\b(?:otros|otras|unos|unas|algunos|algunas|ellos|ellas|él|ella|yo|tú|nosotros|usted|ustedes)"
                             r"\s+que\s+(si)\s+(\w+)", t, re.IGNORECASE):
            previo = t[max(0, m.start() - 120):m.start()].lower()
            siguiente = m.group(2).lower()
            if re.search(r"\bno\b", previo) and not siguiente.endswith(("ra", "se", "ran", "sen", "ras", "ses")):
                marcar(m.start(1), "Es una afirmación que contrasta con el «no» anterior: lleva tilde, «sí».")

    # ------------------------------------------------------------------
    # Mayúscula al empezar la oración
    # ------------------------------------------------------------------
    def _mayuscula(self, original, t, a, b, agregar):
        if a == 0:
            if re.match(r"\s*(?:[-•*·–]\s|\d{1,2}[.)]\s|[a-z][.)]\s)", t):
                return                           # elemento de una lista con viñeta
            if not re.search(r"[.!?…][\s\"'»”’)\]​]*$", t):
                return                           # párrafo sin punto final: lista o línea cortada (PDF)
        primera = re.search(r"[^\W\d_]", t[a:b])
        if not primera:
            return
        i = a + primera.start()
        if original[a:i].strip(" \"'«“(¿¡—-") != "":
            return
        palabra = re.match(r"\w+", t[i:b]).group()
        if not palabra[0].islower() or any(c.isupper() or c.isdigit() for c in palabra[1:]):
            return                               # «iPhone», «eBay», «x2»
        if t[i + len(palabra):i + len(palabra) + 1] == "." and (len(palabra) <= 2 or palabra in ABREVIATURAS):
            return                               # abreviatura: «p. 178», «trad. de…»
        agregar(i, i + len(palabra), "ortografia", "La oración debe empezar con mayúscula.",
                "CTX_MAYUSCULA_INICIAL", [palabra[0].upper() + palabra[1:]], "Mayúsculas")

    # ------------------------------------------------------------------
    # Tilde del pretérito: «terminé», «llegó»
    # ------------------------------------------------------------------
    @staticmethod
    def _pausa(t, tokens, j, k) -> bool:
        """¿Hay un signo de puntuación entre el token j y el token k?"""
        a, b = tokens[j][2], tokens[k][1]
        return not (b - a == 1 and t[a] == " ") and bool(_RE_PAUSA.search(t, a, b))

    def _lugar_de_verbo(self, t, tokens, bajos, i, tercera, me_valido=False) -> bool:
        """¿La palabra i está donde va un verbo conjugado y no un sustantivo o adjetivo?

        Solo se aceptan contextos claros: un pronombre átono delante («lo terminé», «me enojé»),
        un adverbio o conjunción que pide verbo («cuando llegué», «al final llegó», «ayer
        terminé») o un sujeto explícito («yo», «él», «Juan», «el maestro»). Tras una coma o al
        empezar la oración puede ir cualquier cosa (listas de sustantivos), así que no cuentan.
        """
        p = bajos[i]
        j = i - 1
        clitico = False
        while j >= 0 and not self._pausa(t, tokens, j, j + 1) and (bajos[j] in _SALTABLES or bajos[j] in _CLITICOS):
            if bajos[j] in _CLITICOS:
                anterior = bajos[j - 1] if j > 0 and not self._pausa(t, tokens, j - 1, j) else None
                if bajos[j] in _CLITICOS_AMBIGUOS and not clitico:
                    # «la», «las», «los» también son artículos («la base», «porque la calle»): solo
                    # cuentan como pronombre si antes hay un adverbio, otro pronombre o un sujeto
                    validos = _SALTABLES | _CLITICOS | _PRONOMBRES | {"luego", "después", "entonces", "ayer", "hoy"}
                    if anterior not in validos:
                        return False
                if bajos[j] == "lo" and not clitico:
                    # «a lo largo», «es lo mismo», «entendió lo contrario», «lo sincero de»: artículo
                    if anterior is not None and anterior not in _SALTABLES | _CLITICOS | _ANTES_DE_LO \
                            | _ANTES_DE_VERBO:
                        return False
                    if i + 1 < len(bajos) and bajos[i + 1] in ("de", "del"):
                        return False
                clitico = True
            j -= 1
        if clitico:
            if tercera and bajos[i - 1] in ("me", "te", "nos", "os") and not me_valido:
                return False                     # «me paso el día» (yo) frente a «me pasó algo»
            if tercera and p in _PRIMERA_COMUN and bajos[i - 1] != "se":
                return self._sujeto_tercera(t, tokens, bajos, j)
            return True
        if j < 0 or self._pausa(t, tokens, j, j + 1):
            return False
        if tercera and bajos[j] == "que" and j > 0 and bajos[j - 1] == "lo":
            return True                          # «lo que pasó»: tras «lo que» no cabe un sustantivo
        if self._relativo_de_tiempo(bajos, j):
            return True                          # «la última vez que no entregué»
        if p in _AMBIGUAS:
            return False
        previo = bajos[j]
        if previo in _ANTES_DE_VERBO:
            return not (tercera and p in _PRIMERA_COMUN)
        if previo == "yo":
            return not tercera
        return tercera and self._sujeto_tercera(t, tokens, bajos, j)

    def _sujeto_tercera(self, t, tokens, bajos, j) -> bool:
        """¿El token j es un sujeto de tercera persona («él», «Juan», «el maestro», «lo que»)?"""
        if j < 0:
            return False
        previo = bajos[j]
        if previo in ("él", "ella", "usted"):
            return True
        if tokens[j][0][:1].isupper() and j > 0 and previo.isalpha() and not self._valida(previo):
            return True                          # nombre propio: «Juan llegó»
        # «el maestro llegó» (pero no «el presidente interino de México»: adjetivo)
        siguiente = bajos[j + 2] if j + 2 < len(bajos) else ""
        despues = tokens[j + 2][0] if j + 2 < len(tokens) else ""
        return (previo in _PERSONAS and j >= 1 and bajos[j - 1] in _DET_SUJETO
                and not self._pausa(t, tokens, j - 1, j) and siguiente not in ("de", "del")
                and not despues[:1].isupper())        # «el presidente interino José…»: adjetivo

    def _tildes_pasado(self, t, tokens, agregar):
        """Cada tramo entre comillas o rayas de diálogo se juzga aparte: el «dijo» del narrador no
        dice nada del tiempo ni de la persona de lo que dice el personaje («—aquí estorbo ya»)."""
        tramo = [tokens[0]]
        for anterior, actual in zip(tokens, tokens[1:]):
            if any(c in _COMILLAS_Y_RAYAS for c in t[anterior[2]:actual[1]]):
                self._tildes_tramo(t, tramo, agregar)
                tramo = []
            tramo.append(actual)
        self._tildes_tramo(t, tramo, agregar)

    def _tildes_tramo(self, t, tokens, agregar):
        bajos = [tok.lower() for tok, _, _ in tokens]
        n = len(bajos)
        pasado = [self._es_pasado(p) for p in bajos]
        futuro = False
        for k, p in enumerate(bajos):
            if self._es_futuro(p) or (p in _IR_PRESENTE and k + 2 < n and bajos[k + 1] == "a"
                                      and self.es_infinitivo(bajos[k + 2])):
                futuro = True
            if p == "hace" and k + 2 < n and (bajos[k + 1] in _CANTIDADES or bajos[k + 1].isdigit()) \
                    and bajos[k + 2] in _UNIDADES_TIEMPO:
                pasado[k] = True
            if k + 1 < n and bajos[k + 1] in ("pasado", "pasada") and p in _UNIDADES_TIEMPO | _DIAS:
                pasado[k] = True
        if not any(pasado):
            return

        def candidata(i):
            tok, p = tokens[i][0], bajos[i]
            # con mayúscula en medio de la oración: nombre propio
            return len(p) >= 4 and p not in _NUNCA and tok.isalpha() and tok.islower() and \
                any(pasado[j] for j in range(n) if j != i)

        # 1.ª pasada: «-e» → «-é» (terminé). Las que se corrigen cuentan como pasado para la 2.ª
        for i, (tok, ini, fin) in enumerate(tokens):
            p = bajos[i]
            if futuro or not p.endswith("e") or not candidata(i):
                continue
            if self._valida(p[:-1] + "er") or self._valida(p[:-1] + "ir"):
                continue                         # «se cree que» (creer), «posee»: presente, no pretérito
            if i > 0 and bajos[i - 1] == "se":
                continue                         # «se utilice»: con «se» no cabe la primera persona
            k = i - 1
            while k >= 0 and bajos[k] in _CLITICOS:
                k -= 1
            if (k >= 0 and bajos[k] == "no" and (k == 0 or self._pausa(t, tokens, k - 1, k))) or \
                    (i + 1 < n and bajos[i + 1] in ("usted", "ustedes")) or \
                    t[max(0, ini - 1):ini] in ("¿", "¡") and t[fin:fin + 1] in ("?", "!"):
                continue                         # «No se burle usted», «—No le extrañe»: imperativo
            if self._pide_subjuntivo(t, tokens, bajos, i) or not self._lugar_de_verbo(t, tokens, bajos, i, False):
                continue
            acentuada = p[:-1] + "é"
            if self._valida(p) and self._valida(acentuada) and self._infinitivo_ar(p[:-1]):
                pasado[i] = True
                sug = _igualar(tok, acentuada)
                agregar(ini, fin, "ortografia",
                        f"Si hablas del pasado, lleva tilde: «{sug}» (ayer lo {acentuada}). Sin tilde, "
                        f"«{p}» es subjuntivo (que yo {p}).", "CTX_TILDE_PRETERITO", [sug],
                        "Tilde según el tiempo verbal")

        # 2.ª pasada: «-o» → «-ó» (llegó), lo que hizo otra persona
        for i, (tok, ini, fin) in enumerate(tokens):
            p = bajos[i]
            if not p.endswith("o") or not candidata(i):
                continue
            if "yo" in bajos[self._inicio_clausula(t, tokens, bajos, i):i]:
                continue                         # «yo lo cambio»: primera persona
            morfo = self._morfo_disponible()
            if morfo and i > 0 and bajos[i - 1] not in _CLITICOS and morfo.sustantivo(bajos[i - 1]) and (
                    morfo.adjetivo(p) and "ORG" in morfo.categorias(p) or p == "objeto"):
                continue                         # «en el momento justo sonó», «cada vez objeto de»
            if i + 1 < n and bajos[i + 1] == "que" and not self._sujeto_tercera(t, tokens, bajos, i - 1):
                continue                         # «creo que», «espero que»
            se_delante = i > 0 and bajos[i - 1] == "se"
            tercera = se_delante or any(
                bajos[j] in _TERCERA_FIJA or (bajos[j].endswith("ó") and pasado[j])
                for j in range(n) if j != i)
            # «cuando terminó la clase me fui»: tras «cuando» + verbo, la oración principal en pasado
            j = i - 1
            while j >= 0 and (bajos[j] in _SALTABLES or bajos[j] in _CLITICOS):
                j -= 1
            cuando_pasado = j >= 0 and bajos[j] == "cuando" and any(pasado[x] for x in range(i + 1, min(n, i + 7)))
            tercera = tercera or cuando_pasado
            # «me bajó puntos»: con «me», «te», «nos» delante solo si cerca hay otro verbo en
            # pasado y lo que sigue no es típico de la primera persona («me bajo del camión»)
            me_valido = (p not in _PRIMERA_COMUN and (i + 1 >= n or bajos[i + 1] not in _TRAS_REFLEXIVO)
                         and any(pasado[x] for x in range(max(0, i - 6), i)))
            # En pasado, «me bajo puntos» está mal se lea como se lea («me bajó» o «me bajé»):
            # se marca aunque no haya pista de tercera persona, ofreciendo las dos
            dos_personas = not tercera and me_valido and i > 0 and bajos[i - 1] in ("me", "te", "nos")
            tercera = tercera or dos_personas
            if not tercera or not self._lugar_de_verbo(t, tokens, bajos, i, True, me_valido):
                continue
            # Si quien habla aparece en el tramo («no me lo explico», «lo que me contó y lo que
            # adivino»), la -o suele ser «yo»: solo con pistas claras de que es otra persona
            if any(b in _PRIMERA_PERSONA for k, b in enumerate(bajos) if k != i - 1):
                me_delante = i > 0 and bajos[i - 1] in ("me", "te", "nos") and me_valido
                if not (se_delante or cuando_pasado or me_delante or self._sujeto_tercera(t, tokens, bajos, j)):
                    continue
            acentuada = p[:-1] + "ó"
            if self._valida(p) and self._valida(acentuada) and self._infinitivo_ar(p[:-1]):
                sug = _igualar(tok, acentuada)
                sugerencias = [sug]
                mensaje = (f"Si cuentas lo que hizo otra persona en el pasado, lleva tilde: «{sug}». "
                           f"Sin tilde, «{p}» es presente (yo {p}).")
                primera = p[:-1] + "é"
                if dos_personas and self._valida(primera):
                    sugerencias.append(_igualar(tok, primera))
                    mensaje = (f"En pasado lleva tilde: «{sug}» (lo hizo otra persona) o «{primera}» (lo hice "
                               f"yo). Sin tilde, «{p}» es presente.")
                agregar(ini, fin, "ortografia", mensaje, "CTX_TILDE_PRETERITO_3", sugerencias,
                        "Tilde según el tiempo verbal")

    def _pide_subjuntivo(self, t, tokens, bajos, i) -> bool:
        """¿Hay delante algo que pide subjuntivo? («que lo termine», «ojalá llegue», «en caso de
        que, en tiempos de paz, se declare»). Una coma seguida de conjunción («…, pero no lo
        terminé») abre otra oración, y «la vez que» es un relativo de tiempo: ahí se deja de buscar."""
        k = i - 1
        while k >= max(0, i - 8):
            if self._pausa(t, tokens, k, k + 1) and bajos[k + 1] in _CONJUNCIONES:
                return False
            if self._relativo_de_tiempo(bajos, k):
                return False
            if bajos[k] in _SUBJUNTIVO:
                return True
            k -= 1
        return False

    @staticmethod
    def _relativo_de_tiempo(bajos, k) -> bool:
        """¿bajos[k] es el «que» de «la última vez que», «la primera vez que»…? (no pide subjuntivo)"""
        return (bajos[k] == "que" and k >= 2 and bajos[k - 1] in ("vez", "ves")
                and bajos[k - 2] in _ANTES_DE_VEZ)

    def _inicio_clausula(self, t, tokens, bajos, i) -> int:
        """Primer token de la oración (subordinada o coordinada) a la que pertenece el token i."""
        k = i - 1
        while k >= 0 and not self._pausa(t, tokens, k, k + 1) and bajos[k] not in _LIMITES_CLAUSULA:
            k -= 1
        return k + 1

    # ------------------------------------------------------------------
    # Preguntas indirectas: «no sé cómo», «no sabemos quién»
    # ------------------------------------------------------------------
    def _interrogativas(self, t, tokens, agregar):
        bajos = [tok.lower() for tok, _, _ in tokens]
        n = len(bajos)
        gatillo_visto = False
        for i in range(n):
            p = bajos[i]
            base = _base_gatillo(p)
            es_gatillo = base is not None or (p == "ver" and i > 0 and bajos[i - 1] == "a") or \
                (p in ("depende", "dependía", "dependerá", "dependen") and i + 1 < n and bajos[i + 1] == "de")
            if es_gatillo and i > 0 and bajos[i - 1] in _DETERMINANTES_Y_MAS - {"no", "a", "de", "que", "como"}:
                es_gatillo = False               # «las preguntas que...», «el saber»: sustantivos
            if es_gatillo:
                negado = any(bajos[k] in ("no", "ni", "nadie", "nunca", "tampoco") for k in range(max(0, i - 3), i))
                fuerte = (base or p).startswith(_GATILLOS_FUERTES_PREFIJOS) or p == "ver"
                j, saltos, relleno_prep = i + 1, 0, False
                while j < n and (bajos[j] in _RELLENO_INTERROGATIVA or bajos[j] in _CLITICOS) and saltos < 2:
                    relleno_prep = relleno_prep or bajos[j] in ("a", "de")
                    j, saltos = j + 1, saltos + 1
                if j < n and bajos[j] in INTERROGATIVOS and not self._pausa(t, tokens, i, j) \
                        and tokens[j][0].islower() and \
                        not (bajos[j] == "que" and bajos[j - 1] in ("lo", "la", "los", "las")):   # «dime lo que…»
                    if self._interrogativa_valida(bajos, j, negado, fuerte, relleno_prep):
                        self._marcar_interrogativa(tokens[j], agregar)
                gatillo_visto = True
            elif gatillo_visto and p == "ni" and i + 2 < n and bajos[i + 1] in INTERROGATIVOS \
                    and bajos[i + 1] != "que" and tokens[i + 1][0].islower():
                if self._interrogativa_valida(bajos, i + 1, True, False, False):
                    self._marcar_interrogativa(tokens[i + 1], agregar)

    def _interrogativa_valida(self, bajos, j, negado, fuerte, relleno_prep) -> bool:
        palabra = bajos[j]
        siguiente = bajos[j + 1] if j + 1 < len(bajos) else ""
        if not siguiente:
            return False
        if relleno_prep and not (negado or self.es_infinitivo(siguiente)):
            return False                         # «explicó a quien quisiera escuchar»
        if palabra == "como":
            # «no sé cómo hacerlo», «cómo se hace», «cómo llegó»; pero «se enseña como segunda
            # lengua», «lo explicó como es debido»: «como» comparativo
            if siguiente in _COMO_COMPARATIVO or not self._verbo_claro(siguiente):
                return False
            despues = bajos[j + 2] if j + 2 < len(bajos) else ""
            return not (siguiente in ("es", "era", "fue") and despues in _COMO_FIJO)
        if palabra == "que":
            if fuerte and siguiente in ("pasa", "pasó", "pasará", "sucede", "sucedió", "ocurre", "ocurrió", "onda", "tal", "hago", "hice"):
                return True                                  # «vamos a ver que pasa»
            if siguiente in _SIGNIFICAR or self.es_infinitivo(siguiente):
                return True
            return fuerte and siguiente not in _NO_INTERROGATIVA_QUE and self._verbo_claro(siguiente)
        if palabra == "cuando":
            return negado or fuerte
        if palabra.startswith("cuant"):
            return siguiente not in ("antes", "más")
        return True

    def _pregunta_previa(self, t, tokens, bajos, i, estricto) -> bool:
        """¿La palabra i va justo después de un verbo que introduce una pregunta («no sé por qué»,
        «nos preguntó por qué»)? Con «ni qué pensar porque…» la pregunta ya está hecha: es causal."""
        k = i - 1
        while k >= 0 and i - k <= 4 and not self._pausa(t, tokens, k, k + 1):
            p = bajos[k]
            base = _base_gatillo(p)
            if base is not None and not (k > 0 and bajos[k - 1] in _INTERROGATIVOS_TODOS):
                if not estricto:
                    return True
                negado = any(bajos[x] in ("no", "ni", "nunca", "tampoco") for x in range(max(0, k - 3), k))
                objeto = k > 0 and bajos[k - 1] in ("lo", "la")          # «no lo sé porque…»: causal
                # («explicar» no: «puede explicarse porque…» es causal)
                return base.startswith(("pregunt", "averigu", "desconoc", "desconoz")) and not objeto or (
                    negado and not objeto and base.startswith(("sab", "sé", "entend", "entiend", "comprend")))
            if p not in ("no", "ni", "nunca", "tampoco", "bien", "muy", "ya") and p not in _CLITICOS:
                return False
            k -= 1
        return False

    def _por_que(self, t, tokens, agregar):
        """«por que» separado casi nunca es correcto: «porque» (causa) o «por qué» (pregunta)."""
        bajos = [tok.lower() for tok, _, _ in tokens]
        for i in range(len(bajos) - 1):
            if bajos[i] == "por" and bajos[i + 1] == "que" and not self._pausa(t, tokens, i, i + 1):
                if i > 0 and bajos[i - 1] in ("el", "un", "su", "este", "ese", "aquel", "razón", "razones",
                                                 "motivo", "motivos", "causa", "causas", "aquello", "eso",
                                                 "esto", "lo", "algo", "nada", "todo"):
                    continue                      # «el porqué» (otra regla); «la razón por que», «aquello por que»
                if i > 0 and bajos[i - 1].startswith(_RIGEN_POR):
                    continue                      # «el anhelo por que se casara», «luchar por que…»: correcto
                if any(self._subjuntivo_pasado(b) for b in bajos[i + 2:i + 7]):
                    continue                      # «por que su hijo se casara»: por + que + subjuntivo
                if re.search(r"¿\s*(?:y\s+|pero\s+|entonces\s+)?$", t[max(0, tokens[i][1] - 15):tokens[i][1]]):
                    continue                      # «¿Por que…?» lo corrige la regla de preguntas directas
                original = t[tokens[i][1]:tokens[i + 1][2]]
                morfo = self._morfo_disponible()
                if self._pregunta_previa(t, tokens, bajos, i, estricto=False) or morfo and i and i + 2 < len(bajos) and \
                        self.es_infinitivo(bajos[i + 2]) and any(
                            self._lemas_verbales(morfo, x).keys() & {"tener", "haber"} for x in bajos[max(0, i - 2):i]) or \
                        morfo and i and self._pregunto_a_alguien(morfo, t, tokens, bajos, i):
                    sugerencias = ["por qué", "porque"]
                    mensaje = "Aquí introduce una pregunta: «por qué», separado y con tilde."
                else:
                    sugerencias = ["porque", "por qué"]
                    mensaje = "Para dar una causa se escribe junto: «porque» (= ya que)."
                agregar(tokens[i][1], tokens[i + 1][2], "ortografia", mensaje, "CTX_POR_QUE",
                        [_igualar(original, s) for s in sugerencias], "Porque / por qué")
            elif bajos[i] == "porque" and self._pregunta_previa(t, tokens, bajos, i, estricto=True):
                agregar(tokens[i][1], tokens[i][2], "ortografia",
                        "Aquí introduce una pregunta («me pregunto por qué»): se escribe separado y con tilde.",
                        "CTX_POR_QUE", ["por qué"], "Porque / por qué")

    @staticmethod
    def _marcar_interrogativa(token, agregar):
        tok, ini, fin = token
        acentuada = INTERROGATIVOS[tok.lower()]
        agregar(ini, fin, "ortografia",
                f"En una pregunta indirecta lleva tilde: «{acentuada}» (no sé {acentuada}…).",
                "CTX_INTERROGATIVA_INDIRECTA", [_igualar(tok, acentuada)], "Tilde diacrítica")

    # ------------------------------------------------------------------
    # Puntuación
    # ------------------------------------------------------------------
    def _comas(self, t, a, b, agregar, mayusculas, comillas=""):
        oracion = t[a:b]
        # Antes de «aunque», «pero», «así que» cuando unen dos oraciones
        # (solo espacios normales: los de no separación tapan enlaces y correos)
        for m in re.finditer(r"(?<=[\w\"”»)])([ \t]+)(aunque|pero|así que)\b", oracion, re.IGNORECASE):
            antes, despues = oracion[:m.start()], oracion[m.end():]
            previa = re.search(r"(\w+)\W*$", antes)
            if previa and previa.group(1).lower() in ("y", "o", "que", "ni", "pero", "como", "aun", "mas", "e", "u"):
                continue
            tramo = re.split(r"[,;]|:(?!\d)", antes)[-1]
            seguido = re.split(r"[:;.,(]", despues)[0]       # «era explicable pero alarmante: significaba…»
            siguientes = [w.lower() for w in RE_TOKEN.findall(seguido if seguido.strip() else despues)[:6]]
            if len(RE_TOKEN.findall(tramo)) < 3 or len(siguientes) < 2:
                continue
            if not any(self._parece_verbo(w) for w in siguientes):
                continue                         # «pequeña pero cómoda»: une palabras, no oraciones
            conjuncion = m.group(2)
            if conjuncion.lower() == "así que" and self.es_infinitivo(previa.group(1).lower() if previa else ""):
                continue                         # «evitar así que se pierdan»
            agregar(a + m.start(), a + m.end(), "puntuacion",
                    f"Antes de «{conjuncion.lower()}» va una coma cuando une dos oraciones.",
                    "CTX_COMA_CONJUNCION", ["," + m.group(1) + conjuncion], "Comas")
        # «unos decían que no venía, otros que sí»: las dos partes son oraciones con su verbo
        for m in re.finditer(r"(?:^|[,;]\s*|\bque\s+|\by\s+)(?:unos|unas|algunos|algunas)\s+(\w+)([^,;:.]*?\w)(\s+)"
                             r"(otros|otras)\s+(\w+)", oracion, re.IGNORECASE):
            medio = m.group(1) + m.group(2)
            if len(RE_TOKEN.findall(medio)) < 3 or not self._parece_verbo(m.group(1).lower()) or \
                    re.search(r"\b(?:y|e|o|u|a|de|en|con|que|los|las|para|por)\s*$", m.group(2), re.IGNORECASE):
                continue
            siguiente = m.group(5).lower()
            if siguiente not in ("que", "no", "sí") and not self._parece_verbo(siguiente):
                continue
            agregar(a + m.start(3), a + m.end(4), "puntuacion",
                    "En la correlación «unos…, otros…» se separan las dos partes con coma (o punto y coma).",
                    "CTX_COMA_CORRELACION", ["," + m.group(3) + m.group(4), ";" + m.group(3) + m.group(4)],
                    "Comas")
        # Después de un conector o interjección al empezar la oración («no obstante» no está:
        # también es preposición, «no obstante las dificultades»)
        conectores = (r"por ejemplo|sin embargo|además|es decir|o sea|por lo tanto|por tanto|por consiguiente|"
                      r"en cambio|por otro lado|por otra parte|en primer lugar|en segundo lugar|"
                      r"por último|en resumen|en conclusión|en definitiva|por cierto|de hecho|en fin|bueno|claro|"
                      r"aun así|aún así|por suerte|por desgracia|mientras tanto|sin duda|afortunadamente|"
                      r"desafortunadamente|lamentablemente|por supuesto|desde luego|al contrario|por el contrario|"
                      r"en efecto|en consecuencia|por ende|asimismo|en realidad|así pues")
        x = re.match(r"([\s¿¡\"«“]*)(no obstante)\s+(?=\w)", oracion, re.IGNORECASE)
        if x and self._no_obstante_enlaza(oracion[x.end():]):
            agregar(a + x.start(2), a + x.end(2), "puntuacion", "Después de «no obstante» al empezar la oración va una coma.",
                    "CTX_COMA_CONECTOR", [x.group(2) + ","], "Comas")
        m = re.match(rf"([\s¿¡\"«“]*)({conectores})(\s+)[«“\"]?(\w+)", oracion, re.IGNORECASE)
        if m:
            conector, siguiente = m.group(2), m.group(4).lower()
            c = conector.lower()
            descartar = (c == "además" and siguiente in ("de", "del")) or \
                (c in ("bueno", "claro") and siguiente in ("que", "es", "era", "sería", "fue", "está", "y", "para")) or \
                (siguiente == "que" and c in ("o sea", "por supuesto", "desde luego", "por cierto", "sin duda")) or \
                (c == "en fin" and siguiente == "de") or (c == "sin duda" and siguiente in ("alguna", "ninguna")) or \
                (c in ("al contrario", "por el contrario") and siguiente in ("de", "del", "que")) or \
                (c == "por cierto" and siguiente in _UNIDADES_TIEMPO | {"punto", "modo", "lado", "número", "periodo",
                                                                       "período", "tipo"})
            if not descartar:
                if conector[1:] != conector[1:].lower():
                    conector = conector[0] + conector[1:].lower()    # «SIN embargo» → «Sin embargo»
                if c.startswith("aún así"):
                    conector = conector[:2] + "n" + conector[3:]     # «aún así» → «aun así»
                nuevo = conector + ","
                mensaje = f"Después de «{c}» al empezar la oración va una coma."
                categoria = "puntuacion"
                if c in ("en realidad", "sin duda", "mientras tanto"):
                    categoria = "estilo"                             # recomendada, no obligatoria
                    mensaje = f"Después de «{c}» al empezar la oración suele ir una coma."
                if mayusculas and conector[0].islower():
                    categoria = "puntuacion"
                    nuevo = nuevo[0].upper() + nuevo[1:]
                    mensaje = f"La oración empieza con mayúscula y, después de «{c}», va una coma."
                agregar(a + m.start(2), a + m.end(2), categoria, mensaje, "CTX_COMA_CONECTOR", [nuevo],
                        "Comas")
        # Dos puntos y mayúscula para citar tras «dijo»: dijo "yo no..." → dijo: "Yo no..."
        verbos = (r"dijo|dije|dijeron|dice|dicen|decía|preguntó|pregunté|respondió|respondí|contestó|contesté|"
                  r"exclamó|gritó|grité|pensé|pensó|escribió|comentó|añadió|afirmó|aseguró")
        for m in re.finditer(rf"\b({verbos})(\s*)([\"“«])(\w)", oracion):
            comilla = comillas[0] if (m.group(3) == '"' and len(comillas) == 2) else m.group(3)
            cita = comilla + m.group(4).upper()
            mensaje = "Una cita textual se introduce con dos puntos"
            mensaje += " y empieza con mayúscula." if m.group(4).islower() else "."
            agregar(a + m.end(1), a + m.end(4), "puntuacion", mensaje, "CTX_CITA", [": " + cita], "Citas")
        # «eso es todo espero que...» → falta un punto
        for m in re.finditer(r"\b(es todo)(\s+)(espero|gracias|saludos|creo|ojalá|adiós|nos vemos|besos|abrazos|"
                             r"atentamente|cuídate|cuídense|bye)\b", oracion, re.IGNORECASE):
            agregar(a + m.start(1), a + m.end(3), "puntuacion",
                    "Aquí empieza otra oración: falta un punto (y la mayúscula).", "CTX_PUNTO_FALTANTE",
                    [m.group(1) + ". " + m.group(3)[0].upper() + m.group(3)[1:]], "Punto")
