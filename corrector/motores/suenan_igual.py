"""
Palabras que suenan igual (o casi) y se confunden al escribir: «tubo» y «tuvo», «honda» y «onda»…

Las dos existen, así que el diccionario no ve el error: aquí se decide por las palabras de al lado.
Cada caso solo se señala cuando lo que hay delante o detrás no admite la palabra escrita.

    MAL = {palabra escrita: [Caso(la buena, explicación, qué debe ir delante, detrás…), …]}

Los contextos son expresiones regulares de palabras completas: «antes» se busca justo delante de la
palabra y «despues», justo detrás.
"""
import re
from functools import lru_cache
from typing import NamedTuple


class Caso(NamedTuple):
    bien: str
    mensaje: str
    antes: str = ""
    despues: str = ""
    no_antes: str = ""
    no_despues: str = ""
    participio: bool = False         # detrás va un participio («has visto», «habría sido»)
    infinitivo: bool = False         # detrás va un infinitivo («voy a comer»)


@lru_cache(maxsize=None)
def _re_antes(patron: str) -> re.Pattern:
    return re.compile(rf"(?:^|(?<=\W))(?:{patron})\s+$", re.IGNORECASE)


@lru_cache(maxsize=None)
def _re_despues(patron: str) -> re.Pattern:
    return re.compile(rf"\s+(?:{patron})(?!\w)", re.IGNORECASE)


MAL: dict[str, list[Caso]] = {}


def _poner(palabras: str, bien: str, mensaje: str, **contexto):
    """palabras y bien van en paralelo: «cocer cuece» y «coser cose»."""
    escritas, buenas = palabras.split(), bien.split("/") if "/" in bien else bien.split()
    if len(buenas) != len(escritas):
        buenas = [bien] * len(escritas)
    for w, b in zip(escritas, buenas):
        MAL.setdefault(w, []).append(Caso(b, mensaje, **contexto))


def _familia(raiz_mal: str, raiz_bien: str, finales: str, mensaje: str, **contexto):
    """La misma confusión en todas las formas de un verbo: bot- → vot- con -ar, -ó, -aron…"""
    for f in finales.split():
        MAL.setdefault(raiz_mal + f, []).append(Caso(raiz_bien + f, mensaje, **contexto))


_AR = "ar o as a amos an é aste ó aron aba abas aban ábamos aré ará arán aría arían e en ando ado"

# ------------------------------------------------------------------ haber, hacer, tener, ir
_poner("tubo", "tuvo", "Del verbo «tener» es «tuvo», con v. «Tubo» es una pieza hueca.",
       despues=r"que|un|una|unos|unas|dos|tres|cuatro|cinco|seis|muchos?|muchas?|pocos?|pocas?|varios|varias|algún|"
               r"alguna|algunos|algunas|ningún|ninguna|su|sus|la|las|los|el|lugar|éxito|problemas?|tiempo|razón|suerte|"
               r"miedo|cuidado|en cuenta|hijos|acceso|ocasión|algo|nada|más|menos|como|tanto|tanta|bastante|gran|buen|"
               r"buena|mala|hambre|sueño|frío|fiebre|ganas|especial|cierto|cierta",
       no_antes=r"el|un|del|al|este|ese|aquel|cada|otro|nuevo|primer|segundo|de|con|por|en|mismo|su|mi|tu|gran|largo|"
                r"pequeño|fino|ancho|ningún|algún")
_poner("tuvo", "tubo", "«Tubo», con b, es la pieza hueca. «Tuvo» es del verbo «tener».", antes="un|el|del|al|este|ese|cada",
       despues=r"de (?:ensayo|escape|pvc|cobre|metal|plástico|acero|cartón|vidrio|cristal|luz|goma)|digestivo|fluorescente")
_poner("ay", "hay", "Es del verbo «haber»: «hay». «Ay» es una exclamación.",
       despues=r"más|menos|muy|tantos?|tantas?|algún|alguna|algunos|algunas|ningún|ninguna|personas|veces|cosas|días|"
               r"quien|quienes|casi|dudas?|problemas?|clases?|comida|agua|lugar|manera|forma|suficientes?|cientos|miles")
_poner("ahí", "hay", "Es del verbo «haber»: «hay» (existe). «Ahí» indica un lugar.", antes="no|ya no|nunca",
       despues=r"un|una|unos|unas|más|mucho|mucha|muchos|muchas|poco|poca|pocos|pocas|nada|nadie|algo|alguien|ningún|"
               r"ninguna|tiempo|dinero|gente|problemas?|suficientes?|duda|dudas|manera|forma|otra|otro|otros|otras|dos|"
               r"tres|cuatro|\d+")
_poner("ahí", "hay", "«Hay que» + infinitivo es del verbo «haber».", despues=r"que \w+(?:ar|er|ir)(?:l[aeo]s?|se|me|te|nos)?",
       no_antes=r"de|por|es|era|está|hasta|desde|fue")
_poner("hay", "ay", "La exclamación de dolor o lástima es «ay», sin h.", despues=r"de (?:mí|ti|nosotros|él|ella|ellos|vosotros)")
_poner("abría abrías abrían abríamos", "habría habrías habrían habríamos",
       "Delante de un participio va el verbo «haber»: «habría», con h. «Abría» es del verbo «abrir».", participio=True)
_poner("abría", "habría", "«Habría que» + infinitivo es del verbo «haber», con h.", despues=r"que \w+(?:ar|er|ir)")
_poner("abra abras abran", "habrá habrás habrán",
       "Delante de un participio va el verbo «haber»: «habrá». «Abra» es del verbo «abrir».", participio=True)
_poner("habría habrían", "abría abrían", "Del verbo «abrir» es «abría», sin h.",
       despues=r"(?:la|las|el|los|su|sus) (?:puertas?|ventanas?|boca|ojos|cajas?|sobres?|regalos?|cajón|cajones|libros?)")
_poner("ah", "ha", "Delante de un participio va el verbo «haber»: «ha».", participio=True)
_poner("ah", "a", "Delante de un infinitivo va la preposición «a».",
       antes=r"voy|vas|va|vamos|van|iba|iban|ir|fui|fue|fueron|vino|empezó|empecé|empezar", infinitivo=True)
_poner("eh", "he", "Delante de un participio va el verbo «haber»: «he».", participio=True)
_poner("as", "has", "Delante de un participio va el verbo «haber»: «has».", participio=True,
       no_antes=r"un|el|los|de|del|al|cada|dos|tres|cuatro")
_poner("haz", "has", "Delante de un participio va el verbo «haber»: «has». «Haz» es del verbo «hacer».", participio=True,
       no_antes="un|el|cada|del|al")
_poner("allá halla", "haya", "Delante de un participio va el verbo «haber»: «haya».", participio=True,
       antes=r"que|aunque|cuando|ojalá|quizá|quizás|que no|que lo|que la|que se|que me|que te|que le|que nos|que ya")
_poner("a", "ha", "Delante de un participio va el verbo «haber»: «ha», con h.",
       despues=r"sido|habido|tenido|podido|ido|venido|logrado|conseguido|decidido|permitido|sabido|ocurrido|sucedido|"
               r"demostrado|llegado|vuelto|empezado|comenzado|terminado|recibido|perdido|aumentado|crecido|convertido",
       no_antes=r"de|desde|para|va|van|voy|vamos|iba|iban|ir")
_poner("ha", "a", "Es la preposición «a», sin h. «Ha» es del verbo «haber».",
       despues=r"la|las|los|el|mi|mis|su|sus|tu|un|una|casa|veces|pesar|través|partir|menudo|causa|todos|todas|"
               r"lo (?:mejor|largo|lejos)", no_antes=r"no|nunca|ya|también|siempre|lo|la|se|me|te|le|nos|les")
_poner("has", "haz", "Es el imperativo de «hacer»: «haz», con z.",
       despues=r"clic|click|caso|ejercicio|memoria|silencio|la tarea|tu tarea|tus tareas|la cama|lo que|una lista|"
               r"un esfuerzo|el favor|de cuenta|como (?:que|si)",
       no_antes=r"tú|no|ya|que|te|me|lo|la|le|nos|cuando|si|nunca|siempre")
_poner("hecho hecha", "echo echa", "Es del verbo «echar»: sin h. «Hecho» es de «hacer».",
       antes="te|la|lo|los|las|me|os|le|les|nos|se",
       despues=r"de menos|a perder|un vistazo|la culpa|una mano|una siesta|un ojo|a correr|a reír|a llorar|la bronca")
_poner("echo", "hecho", "Es de «hacer» (o el sustantivo «un hecho»): con h. «Echo» es de «echar».",
       antes=r"de|el|un|este|ese|cualquier|está|estaba|estuvo|fue|sido|es|tengo|tiene|quedó|bien|mal|trato|dicho y|ya está|"
             r"algo|nada|todo|al", no_despues=r"a|de menos")
_poner("echa echas echos", "hecha hechas hechos", "Es de «hacer»: con h. «Echa» es de «echar».",
       antes=r"está|están|estaba|estaban|fue|fueron|sido|bien|mal|son|es|ya está|ya están|los|unos", no_despues=r"a|de menos|de")
_poner("ice", "hice", "Del verbo «hacer» es «hice», con h.", antes=r"que|lo|le|la|los|las|te|me|no|ya|se|yo|les|nos",
       no_despues=r"la bandera|la vela|las velas|el ancla")
_poner("izo", "hizo", "Del verbo «hacer» es «hizo», con h. «Izo» es de «izar» (una bandera).",
       no_despues=r"la (?:bandera|vela)|las velas|el pabellón", no_antes="yo")
_poner("ase", "hace", "Del verbo «hacer» es «hace», con h y c.",
       despues=r"(?:muchos?|pocos?|varios?|unos|unas|como|algunos|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|quince|veinte|\d+|"
               r"un|una|bastante|tanto|más de|casi) ?(?:años?|meses|mes|días?|semanas?|horas?|minutos?|segundos?|rato|ratito|tiempo|siglos?|"
               r"\d+|dos|tres|calor|frío)")
_poner("ase asen", "hace hacen", "Del verbo «hacer» es «hace», con h y c.",
       despues=r"frío|calor|falta|mucho|años?|tiempo|poco|dos|tres|cuatro|cinco|unos|unas|días|que|más|\d+", no_antes="se")
_poner("hacia", "hacía", "Del verbo «hacer» lleva tilde: «hacía». «Hacia» indica dirección.",
       despues=r"frío|calor|falta|mucho tiempo|muchos años|años|poco tiempo|buen tiempo|mal tiempo|ejercicio|viento")
_poner("hacia", "hacía", "Del verbo «hacer» lleva tilde: «hacía». «Hacia» indica dirección.", antes="lo|se|me|te|le|les|nos",
       no_despues=r"(?:el|la|los|las) (?:norte|sur|este|oeste|derecha|izquierda)|atrás|adelante|arriba|abajo|allá|allí|aquí")
_poner("hacía", "hacia", "Para indicar dirección es «hacia», sin tilde. «Hacía» es del verbo «hacer».",
       despues=r"(?:el|la|los|las) (?:norte|sur|este|oeste|derecha|izquierda|puerta|calle|mar|futuro|frente)|atrás|"
               r"adelante|arriba|abajo|allá|allí|aquí|afuera|adentro|delante",
       no_antes=r"se|lo|me|te|le|nos|les|que|no|él|ella|yo|usted|la|las|los")
_poner("iva", "iba", "Del verbo «ir» es «iba», con b.",
       despues=r"a|al|por|en|con|de|hacia|muy|todo|\w+ndo", no_antes=r"el|del|más|sin|con|al|de|su|incluye|incluido|y|más el")
_poner("ivan", "iban", "Del verbo «ir» es «iban», con b.", despues=r"a|al|por|en|con|de|hacia|muy|todos|\w+ndo")
_poner("boy", "voy", "Del verbo «ir» es «voy», con v.",
       despues=r"a|al|por|de|para|con|hacia|bien|mal|muy|\w+ndo", no_antes=r"play|the|good|bad|game|big|un|el|del")
_poner("tenia tenias", "tenía tenías", "Del verbo «tener» lleva tilde: «tenía». «Tenia» es un parásito.",
       no_antes="la|una|las|unas|esa|de|esta")

# ------------------------------------------------------------------ s, c, z
_poner("caza", "casa", "El lugar donde se vive es «casa», con s. «Caza» es de «cazar».",
       antes=r"en|a|mi|tu|nuestra|vuestra|en su|a su|hacia|hasta|desde",
       no_despues=r"de|mayor|menor|furtiva|y captura|al|submarina|deportiva|ilegal|con|del")
_poner("cazado cazada cazados cazadas", "casado casada casados casadas", "De «casarse» es «casado», con s.",
       antes=r"se ha|se había|se han|se habían|me he|me había|nos hemos|nos habíamos|te has|se hubiera|me hubiera|se haya|"
             r"está|estaba|están|estaban|estoy|estuvo", despues="con|en|por|hace|desde")
_poner("cazó cazaron cazaran cazo cazan caza", "casó casaron casaran caso casan casa", "De «casarse» va con s: «se casó».",
       antes="se", despues=r"con (?:él|ella|un|una|mi|su|tu|alguien|otro|otra)|por (?:la iglesia|amor|lo civil)")
_poner("cazarse cazarme cazarte cazarnos", "casarse casarme casarte casarnos", "Contraer matrimonio es «casarse», con s.")
_poner("maza", "masa", "Es «masa», con s. «Maza» es un arma o herramienta.",
       despues=r"muscular|forestal|corporal|crítica|madre|ósea|salarial|de (?:pan|pizza|harina|maíz|hojaldre|aire|agua|gente|"
               r"tamal|tamales|tortillas?|pastel)")
_poner("mazas", "masas", "Es «masas», con s.", despues=r"de (?:gente|aire|agua)|populares")
_poner("cede", "sede", "El lugar donde está una organización es «sede», con s. «Cede» es de «ceder».",
       antes=r"la|una|su|con|nueva|actual|principal|como|de|en|nuestra|antigua|cuya|misma|futura|esta|esa|cada",
       no_despues=r"a|al|el|la|los|las|su|sus|ante|un|paso|terreno")
_poner("cedes", "sedes", "Es «sedes», con s. «Cedes» es de «ceder».",
       antes=r"las|sus|dos|tres|cuatro|varias|otras|nuevas|diferentes|distintas")
_poner("sima", "cima", "Lo más alto es la «cima», con c. «Sima» es una cavidad profunda.",
       despues=r"de (?:la montaña|la colina|la pirámide|su carrera|la fama)|del (?:monte|cerro|éxito|mundo|volcán)")
_poner("abrasar abrasó abrasé abrasa abrasan abrasaron abrasando abrasado abrasados abrasaba",
       "abrazar abrazó abracé abraza abrazan abrazaron abrazando abrazado abrazados abrazaba",
       "Rodear con los brazos es «abrazar», con z. «Abrasar» es quemar.",
       despues=r"a (?:mi|su|tu|sus|mis|tus|nuestro|nuestra)|muy fuerte|fuerte|con (?:cariño|ternura|amor|fuerza)|fuertemente")
_poner("abraso", "abrazo", "Es «abrazo», con z. «Abraso» es de «abrasar» (quemar).", antes="un|gran|fuerte|cálido|mi|el")
_poner("coser cose cosemos cosí cosió cosiendo cosido cosida cosidos cosidas",
       "cocer cuece cocemos cocí coció cociendo cocido cocida cocidos cocidas",
       "Cocinar es «cocer», con c. «Coser» es unir con hilo.",
       despues=r"(?:(?:el|la|las|los|un|unas|unos) )?(?:arroz|pasta|verduras?|papas?|patatas?|huevos?|pollo|carne|frijoles|"
               r"garbanzos|lentejas|mariscos|camarones)")
_poner("cosido cosida cosidos cosidas", "cocido cocida cocidos cocidas", "De «cocer» (cocinar) va con c.",
       antes=r"huevos?|jamón|arroz|pollo|papas?|patatas?|verduras?|carne")
_poner("cocer cuece cocí coció cociendo cocido cocida cocidos cocidas",
       "coser cose cosí cosió cosiendo cosido cosida cosidos cosidas", "Unir con hilo es «coser», con s.",
       despues=r"(?:(?:el|la|los|las|un|una|mi|su|unos) )?(?:botón|botones|pantalón|pantalones|vestidos?|camisas?|ropa|telas?|"
               r"faldas?|heridas?|dobladillo|cortinas?|calcetines|uniformes?)")
_poner("cocer", "coser", "Unir con hilo es «coser», con s.", antes="máquina de|máquinas de|aguja de|hilo de")
_poner("cien", "sien", "La parte de la cabeza es la «sien», con s.", antes="la|en la|mi|una", no_despues=r"por|mil|\w+s")
_poner("sien", "cien", "El número es «cien», con c.", no_antes="la|mi|su|una|cada|tu",
       despues=r"pesos|veces|personas|años|euros|dólares|metros|mil|millones|por ciento|kilómetros|kilos|gramos|páginas|puntos")
_poner("ciento", "siento", "Del verbo «sentir» (o «sentarse») es «siento», con s.", antes="lo|me|te|le|ya no me|yo",
       no_despues=r"y|uno|dos|tres|cuatro|cinco|diez|quince|veinte|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|por")
_poner("siento", "ciento", "El porcentaje es «por ciento», con c.", antes="por|cien por|diez por|al")
_poner("intensión intensiones", "intención intenciones", "El propósito es la «intención», con c.",
       antes=r"la|con|sin|mi|su|tu|buena|mala|de|una|las|buenas|malas|mis|sus|tus|ninguna|única|verdadera|alguna|tiene|tengo|"
             r"tenía|tienen")
_poner("cesión", "sesión", "La reunión o el rato dedicado a algo es «sesión». «Cesión» es de «ceder».",
       despues=r"de (?:fotos|entrenamiento|terapia|cine|trabajo|hoy|ayer|preguntas|estudio|espiritismo|yoga|masajes?|"
               r"grabación)|plenaria|parlamentaria|informativa|ordinaria|extraordinaria|inaugural|matinal")
_poner("sesión", "cesión", "Dar algo a otro es «cesión», de «ceder».",
       despues=r"de (?:derechos de|terrenos|créditos?|soberanía|datos)")
_poner("riza", "risa", "Es «risa», con s. «Riza» es de «rizar».", antes=r"me da|da|de|qué|mucha|me dio|dio|muerto de|muertos de|morir de")
_poner("peses", "peces", "Los animales son «peces», con c.", antes="los|unos|muchos|dos|tres|de|varios|algunos")
_poner("beses", "veces", "Las ocasiones son «veces», con v y c.",
       antes=r"a|muchas|dos|tres|cuatro|cinco|varias|algunas|pocas|tantas|otras|mil|cuántas|\d+")
_poner("cause", "cauce", "Por donde corre un río es el «cauce», con c al final.", antes="el|del|al|un|su",
       despues=r"del|de|seco|natural|normal|principal")
_poner("poso", "pozo", "El hoyo para sacar agua es «pozo», con z.", antes="un|el|del|al",
       despues=r"de (?:agua|petróleo|los deseos)|petrolero|profundo|séptico")
_poner("concejo", "consejo", "Una recomendación es un «consejo», con s.",
       antes=r"(?:dar|dame|doy|dio|darte|darle|das|seguir|sigue|pedir|pedirte)(?: (?:un|el|tu|su|mi|buen))?|buen|mi")
_poner("contesto", "contexto", "La situación que rodea algo es el «contexto», con x.",
       antes="en el|del|en este|en ese|un|fuera de|en un")
_poner("resiente", "reciente", "Lo que pasó hace poco es «reciente», con c.", antes="más|muy|tan|un|una|el|la")

# ------------------------------------------------------------------ b, v
_familia("bot", "vot", _AR, "Elegir en unas elecciones es «votar», con v. «Botar» es tirar o rebotar.",
         despues=r"a favor|en contra|en blanco|en las (?:elecciones|urnas|primarias)|nulo|en el referéndum|por (?:el (?:pri|pan|"
                 r"prd|partido|candidato|presidente|sí|no)|la (?:candidata|oposición|presidenta|independencia|reforma))")
_familia("vot", "bot", "ar o as a amos an é ó aron aba aban en e ando", "Tirar algo es «botar», con b. «Votar» es elegir.",
         despues=r"(?:la|esa|esta|mi|tu|su|toda la) (?:basura|pelota|comida|ropa)")
_poner("boto", "voto", "Lo que se deposita en las elecciones es el «voto», con v.", antes="el|su|mi|tu|al|un|del",
       despues=r"a favor|en contra|electoral|nulo|en blanco|útil|de (?:censura|confianza|castigo|calidad)|popular|secreto")
_familia("rebel", "revel", "ar o a an é ó aron aba aban ará arán aría e en ando ado ada", "Descubrir o mostrar algo es "
         "«revelar», con v. «Rebelarse» es sublevarse.", no_antes="me|te|se|nos|os",
         despues=r"el|la|los|las|un|una|unos|unas|su|sus|que|cómo|quién|información|datos|detalles|secretos|todo|al público")
_familia("revel", "rebel", "o as a amos an é aste ó aron aba aban ará arán ado ada ados arse arnos arme",
         "Sublevarse es «rebelarse», con b. «Revelar» es descubrir algo.", despues=r"contra|frente a")
_poner("grabe grabes", "grave graves", "Serio o de peso es «grave», con v. «Grabe» es de «grabar».",
       antes=r"muy|más|tan|estado|enfermedad|herida|algo|accidente|problema|es|está|estaba|era|fue|menos|parece|situación|"
             r"error|crisis|lesión|forma|falta|enfermedades|heridas|problemas|lesiones|consecuencias|son|están")
_poner("grabe grabes", "grave graves", "Serio o de peso es «grave», con v. «Grabe» es de «grabar».", antes="un|una|unos|unas|este|esta",
       despues=r"contradicción|problemas?|error(?:es)?|enfermedad(?:es)?|accidentes?|crisis|situación|daños?|delitos?|faltas?|"
               r"riesgos?|peligros?|heridas?|lesion(?:es)?|consecuencias?|incidentes?|asuntos?|infección|incendio|conflictos?|golpes?|"
               r"injusticia|acusación|amenazas?|estado|deterioro|retraso|crimen|ofensa|equivocación|descuido|irresponsabilidad")
_poner("bello", "vello", "El pelo corto y fino es «vello», con v.",
       despues=r"púbico|facial|corporal|axilar|de (?:las piernas|los brazos|la cara)")
_poner("vello", "bello", "Hermoso es «bello», con b. «Vello» es el pelo fino.", antes="muy|más|tan|qué|lo")
_poner("baca bacas", "vaca vacas", "El animal es la «vaca», con v.",
       antes=r"la|una|leche de|carne de|las|unas|esa|mi|muchas|dos|tres", no_despues=r"del (?:coche|carro|auto)")
_poner("barón barones", "varón varones", "Persona de sexo masculino es «varón», con v.",
       antes=r"hijo|sexo|niño|bebé|primer|mujer o|hembra o|hijos|niños|mujeres y|hembras y|bebés")
_poner("vate", "bate", "El palo de béisbol es el «bate», con b.", despues=r"de b[ée]isbol|de madera|y (?:la|una) pelota")
_poner("vasta", "basta", "Es suficiente: «basta», con b. «Vasta» es muy extensa.", despues="con|de|ya|que",
       no_antes="la|una|más|muy|su|tan|esta|esa")
_poner("basta", "vasta", "Muy extensa es «vasta», con v.", antes="una|la|su|más|muy|tan|esta",
       despues=r"experiencia|región|extensión|cultura|mayoría|colección|obra|zona|red|llanura|selva|cantidad|gama|área|superficie")
_poner("basto", "vasto", "Muy extenso es «vasto», con v.", antes="un|el|su|del|al|más|muy|tan|este",
       despues=r"territorio|imperio|mundo|conocimiento|océano|universo|campo|terreno|desierto|continente|repertorio")
_poner("vienes", "bienes", "Las propiedades son «bienes», con b.",
       despues=r"raíces|inmuebles|materiales|muebles|gananciales|de consumo")
_poner("bienes", "vienes", "Del verbo «venir» es «vienes», con v.", no_antes="los|sus|de|mis|tus|unos|y|nuestros|más",
       despues=r"conmigo|a (?:mi|la|casa|comer|cenar|ver)|mañana|hoy|con nosotros")
_poner("hierva hiervas", "hierba hierbas", "La planta es «hierba», con b. «Hierva» es de «hervir».",
       antes="la|mala|una|las|mucha|esa|esta|unas|malas|de")

# ------------------------------------------------------------------ h
_poner("oras", "horas", "El tiempo se mide en «horas», con h.",
       antes=r"\d+|unas|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|doce|quince|veinte|veinticuatro|treinta|cuarenta|"
             r"las|pocas|muchas|varias|algunas|par de|cuantas|cuántas|primeras|últimas|largas|de|por|en|a estas|esas|estas|"
             r"todas|más|menos|altas|tantas|y ocho|y dos")
_poner("ablando", "hablando", "De «hablar» es «hablando», con h. «Ablandar» es poner blando.",
       no_despues=r"(?:la|el|los|las) (?:carne|masa|pan|cuero|suelo|tierra|corazón|postura)")
_poner("honda hondas", "onda ondas", "Es «onda», sin h. «Honda» es profunda.",
       despues=r"de (?:radio|choque|sonido|luz|calor|mar)|sonoras?|electromagnéticas?|expansivas?|cerebrales|gravitacionales|"
               r"sísmicas?|cortas?|largas?|medias?|hertzianas|sinusoidal(?:es)?")
_poner("honda", "onda", "Es «onda», sin h: «¿qué onda?».", antes="qué|buena|mala", no_despues="es|está|era|estaba|parece|herida")
_poner("huso husos", "uso usos", "El empleo de algo es el «uso», sin h. «Huso» es el de hilar o el horario.",
       antes=r"el|al|un|su|del|de|en|hacer|hace|hizo|hacen|haciendo|buen|mal|mucho|poco|para|sin|con|por|este|mi|tu|gran|mayor|"
             r"cualquier|cada|los|sus|diversos|varios|otros",
       no_despues=r"horarios?|acromático|muscular|de (?:hilar|la rueca|plata|oro|madera)|y la rueca")
_poner("uso usos", "huso husos", "Cada franja horaria es un «huso horario», con h.", despues="horarios?")
_poner("hola holas", "ola olas", "La del mar es «ola», sin h. «Hola» es un saludo.",
       antes=r"una|la|gran|esta|cada|aquella|gigantesca|enorme|nueva|última|las|unas|grandes|de las|enormes|altas")
_poner("hasta", "asta", "El palo de la bandera es el «asta», sin h.", antes="a media")

# ------------------------------------------------------------------ y, ll; g, j
_poner("arrollo arrollos", "arroyo arroyos", "El río pequeño es «arroyo», con y.",
       antes="el|un|del|al|pequeño|este|ese|los|unos|cada|gran|pequeños")
_familia("ray", "rall", "ar o a amos an é ó ando ado e en", "Desmenuzar con el rallador es «rallar», con ll.",
         despues=r"(?:(?:el|la|un|una|las|los) )?(?:queso|zanahorias?|limón|coco|pan|jengibre|cebolla|papas?|calabac\w+)")
_poner("rayado rayada", "rallado rallada", "Desmenuzado con el rallador es «rallado», con ll.",
       antes=r"queso|pan|coco|limón|chocolate|jengibre|zanahoria|cáscara|cebolla")
_familia("rall", "ray", "ar o a an é ó aron ando ado e en", "Hacer rayas es «rayar», con y.",
         despues=r"(?:el|la|las|los|mi|su|tu|un|una) (?:pared|coche|carro|auto|pintura|mesa|pantalla|cristal|vidrio|puerta|"
                 r"disco|cuaderno)")
# «Echar» nunca lleva h: «voy a hechar gasolina», «héchale ganas»
for _mal, _bien in (("hechar hechando hechaba hechaban hecharon hechó heché hechaste hechamos hechan hechemos hechen heches heche "
                     "hecharle hecharlo hecharla hecharse hecharme hecharte hecharnos hecharles",
                     "echar echando echaba echaban echaron echó eché echaste echamos echan echemos echen eches eche "
                     "echarle echarlo echarla echarse echarme echarte echarnos echarles"),
                    ("hechale hechame hechate hechele hechenle hechalo hechala hechales hechandole hechandose "
                     "héchale héchame héchate héchele héchenle héchalo héchala héchales hechándole hechándose",
                     "échale échame échate échele échenle échalo échala échales echándole echándose "
                     "échale échame échate échele échenle échalo échala échales echándole echándose")):
    _poner(_mal, _bien, "El verbo «echar» se escribe sin h.")
_poner("haya", "allá", "El lugar es «allá». «Haya» es del verbo «haber».",
       antes=r"vemos|voy|vas|va|vamos|van|fui|fue|fuimos|fueron|estoy|está|están|estaba|estaban|vive|viven|vivo|viví|"
             r"llego|llegué|llegó|llegamos|quedo|queda|quedó|veo|quedamos|más", despues=r"de|del|en|al")
MAL.setdefault("ahi", [])                                    # «ahi muchos perros»: ver _suenan_igual
_poner("rallo rallos", "rayo rayos", "El de la tormenta o el del sol es «rayo», con y.",
       antes="un|el|los|como un|unos|varios", no_despues=r"el|los|las|un|una|la (?!idea|luz|noche|vida)\w+|queso|zanahorias?|limón")
_poner("malla mallas", "maya mayas", "El pueblo y su cultura son «mayas», con y.",
       antes=r"cultura|civilización|ruinas|pirámides?|lengua|lenguas|pueblos?|calendario|idioma|indígenas|antiguos")
_poner("calló callo callaron", "cayó cayó cayeron", "De «caer» es «cayó», con y. «Calló» es de «callar».", antes="se|se me|se te|se le|me|le",
       despues=r"al (?:suelo|piso|agua|vacío|río|mar)|del (?:caballo|árbol|techo|cielo|escenario|columpio)|por (?:la|las) "
               r"escaleras?|encima|de (?:espaldas|rodillas|bruces|cabeza|la cama|la bici\w*|la moto|la silla|la escalera|las manos)")
_poner("calló callo callaron", "cayó cayó cayeron", "De «caer» es «cayó», con y. «Calló» es de «callar».",
       no_antes="el|un|los|unos|mi|su|tu|este|ese|duro|yo|me|no me",
       despues=r"al (?:suelo|piso|agua|vacío|río|mar)|del (?:caballo|árbol|techo|cielo|columpio)|por (?:la|las) escaleras?|"
               r"de (?:espaldas|rodillas|bruces|cabeza|la cama|la bici\w*|la moto|la silla|la escalera|las manos)")
_poner("calló callo callaron", "cayó cayó cayeron", "De «caer» es «cayó», con y. «Calló» es de «callar».",
       antes="me|te|le|nos|les", despues=r"(?:muy |bien |tan )?(?:mal|gord[oa]|pesad[oa])|de maravilla|de la patada|el veinte|como anillo")
_poner("aria arias", "haría harías", "Del verbo «hacer» es «haría», con h y con tilde. Un «aria» es una pieza de ópera.",
       antes="lo|le|les|me|te|se|nos|no|que|yo|él|ella|qué|quién|nunca|también|que lo|que la")
# «Se me calló el vaso»: a uno se le caen las cosas, no se le callan
_poner("calló callo callaron", "cayó cayó cayeron", "De «caer» es «cayó», con y. «Calló» es de «callar».",
       antes="se me|se te|se le|se nos|se les")
_poner("boi", "voy", "Del verbo «ir» es «voy», con v y con y.", no_antes="el|los|un|the|bad", despues=r"a|al|para|pa|por|en|con|ya|de")
_poner("jira jiras", "gira giras", "La serie de conciertos o el viaje por varios sitios es una «gira», con g.",
       antes="la|una|de|nueva|su|esta|esa|primera|última|misma|gran|próxima|larga|otra|las|sus")

# ------------------------------------------------------------------ una o dos palabras; otras parecidas
_poner("cavo", "cabo", "Es «cabo», con b: «llevar a cabo», «al cabo de».", antes=r"llev\w+ a|al fin y al")
_poner("cavo", "cabo", "Es «al cabo de», con b.", antes="al", despues="de")
_poner("cavo", "cabo", "Es «de cabo a rabo», con b.", antes="de", despues="a rabo")
_poner("entorno", "en torno", "«En torno a» (alrededor de) se escribe separado. «Entorno» es lo que rodea.", despues="a|al",
       no_antes=r"el|un|su|del|al|este|nuestro|mi|cada|mismo|ese|buen|ningún|de|otro|nuevo|tu|cualquier")
_poner("afín", "a fin", "«A fin de» (para) se escribe separado. «Afín» es parecido.", despues=r"de que|de \w+r")
_poner("demás", "de más", "Con el sentido de «sobrar» se escribe separado: «está de más».",
       antes="está|están|estaba|estaban|estuvo|estar")
_poner("prejuicio prejuicios", "perjuicio perjuicios", "El daño es un «perjuicio». «Prejuicio» es una opinión previa.",
       antes=r"daños y|sin|en|causar un|causa un|causó un|grave", despues=r"de|del|para|a|al")
_poner("prejuicios", "perjuicios", "El daño es un «perjuicio»: «daños y perjuicios».", antes="daños y")
_poner("infringir infringió infringieron infringido infringida infringe infringen infringía infringiendo",
       "infligir infligió infligieron infligido infligida inflige infligen infligía infligiendo",
       "Causar un daño es «infligir». «Infringir» es no cumplir una norma.",
       despues=r"(?:(?:un|una|el|la|los|las|mucho|graves?|serios?|gran) )?(?:daños?|dolor|derrota|castigos?|heridas?|"
               r"sufrimiento|golpes?|bajas|tormentos?)")
_poner("desecho", "deshecho", "De «deshacer» es «deshecho», con h.", antes="estoy|está|estaba|quedó|quedé|corazón|he|ha|había")
_poner("deshechos", "desechos", "Lo que se tira son «desechos», sin h.",
       despues=r"tóxicos|radiactivos|radioactivos|industriales|orgánicos|humanos|nucleares|sólidos|hospitalarios")

# ------------------------------------------------------------------ más contextos
_poner("asta", "hasta", "Es la preposición «hasta», con h. «Asta» es el palo de una bandera o un cuerno.",
       antes=r"desde \w+|desde \w+ \w+|desde \w+ \w+ \w+|de", despues=r"\d+|principios|finales|mediados")
_poner("asta", "hasta", "Es la preposición «hasta», con h. «Asta» es el palo de una bandera o un cuerno.",
       despues=r"\w+", no_antes=r"el|un|del|al|la|una|su|esa|este|ese|media|cada|de|otra|mi|cuya|y|con")
_poner("calló callaron callo", "cayó cayeron cayó", "De «caer» es «cayó», con y. «Calló» es de «callar».",
       despues=r"prisioner[oa]s?|derrotad[oa]s?|enferm[oa]s?|abatid[oa]s?|muert[oa]s?|herid[oa]s?|rendid[oa]s?|en (?:manos|combate|"
               r"desgracia|picada|la trampa|la cuenta|desuso|batalla|tentación)|al (?:vacío|suelo|agua|piso|mar|río)|un (?:rayo|meteorito|"
               r"árbol|avión|aguacero|chubasco)|mucha (?:nieve|lluvia)|(?:mucho )?granizo|la (?:noche|nieve)|enfrente",
       no_antes="un|el|de|del")
_poner("rebeló rebelaron rebelar rebelado", "reveló revelaron revelar revelado",
       "Descubrir o contar un secreto es «revelar», con v. «Rebelarse» es sublevarse.", antes="le|les|lo|la|los|las|le ha|les ha")
_poner("cede", "sede", "El lugar donde está una organización es «sede», con s. «Cede» es de «ceder».",
       despues=r"del|de (?:la|los|las)", no_antes=r"se|le|les|no|que|lo|la que|quien|nos|me|te")
_poner("caza", "casa", "El lugar donde se vive es «casa», con s. «Caza» es de «cazar».",
       antes="la|una|mi|tu|su|esta|esa|nuestra",
       despues=r"nueva|vieja|grande|pequeña|blanca|roja|azul|amarilla|verde|vacía|abandonada|embrujada|propia|tiene|está|es|"
               r"de (?:mis|tus|sus|mi|tu|su|nuestros|campo|playa|muñecas|huéspedes|los abuelos|al lado|enfrente)",
       no_antes=r"de la|la temporada de|en la")
_poner("caza", "casa", "El lugar donde se vive es «casa», con s. «Caza» es de «cazar».", antes="en la|a la|de la",
       despues=r"nueva|vieja|grande|pequeña|blanca|roja|azul|amarilla|vacía|abandonada|embrujada|de (?:mis|tus|sus|mi|tu|su|nuestros|"
               r"playa|muñecas|huéspedes|los abuelos|al lado|enfrente)")
_poner("vos", "voz", "El sonido que se hace al hablar es la «voz», con z.",
       antes="la|una|su|esa|esta|mi|tu|misma|media|cuya|propia|viva|buena|mala|alzó la|gran", no_despues="que|sos|tenés|podés|querés")
_poner("vos", "voz", "El sonido que se hace al hablar es la «voz», con z.", despues="alta|baja|ronca|aguda|grave|humana",
       antes="en|de|con|a|la|su|una")
_poner("baya bayas bayan bayamos", "vaya vayas vayan vayamos", "Es del verbo «ir»: «vaya», con v. «Baya» es un fruto.",
       antes=r"que|no|ojalá|yo|se|te|me|nos|quizá|quizás|tal vez|cuando|donde|él|ella|usted", no_antes=r"la|una|esta|esa|cada")
_CASERO = (r"cimientos|pisos?|techos?|puertas?|ventanas?|paredes|fachada|patio|jardín|llaves?|dueñ[oa]s?|cuartos?|habitaciones|"
           r"recámaras?|cocina|baños?|sala|renta|alquiler|hipoteca|escrituras|entrada|rincón|rincones|interior|resto|construcción|"
           r"venta|compra|umbral|sótano|azotea|mudanza|tejado|escaleras?|muros?")
_LA_CASA = r"(?:la|mi|tu|su|nuestra|esta|esa|una|aquella|vuestra)"
_poner("caza", "casa", "El lugar donde se vive es «casa», con s. «Caza» es de «cazar».",
       antes=rf"(?:{_CASERO}) de {_LA_CASA}|(?:limpi|barr|trape|pint|vend|compr|rent|alquil|constru|decor|orden|arregl|amuebl|recog|"
             rf"habit|cerr|abr|cuid|barr|ase|remodel|repar|hered|visit)\w* {_LA_CASA}|ech\w* de|lejos de|cerca de|fuera de|"
             r"amas? de|camino a|dentro de|sol[oa]s? en|qued\w* en|vuelv\w* a|volv\w* a|regres\w* a|lleg\w* a|llev\w* a|hij[oa]s? de|"
             r"vino de la|tarea de",
       no_despues=r"mayor|menor|furtiva|y captura|submarina|deportiva|ilegal|de (?:brujas|ballenas|venados|patos|aves|animales)")
_poner("caza", "casa", "El lugar donde se vive es «casa», con s. «Caza» es de «cazar».", antes="la|mi|tu|su|nuestra|esta|esa|una",
       despues=r"en (?:sus|la playa|renta|venta|ruinas|obras?|construcción)|se (?:quemó|incendió|cayó|derrumbó|inundó|vende|renta|"
               r"alquila)|con (?:jardín|alberca|piscina|patio|cochera|terraza)")
_poner("vos", "voz", "El sonido que se hace al hablar es la «voz», con z.",
       antes=r"(?:mensajes?|servicios?|notas?|llamadas?|tonos?|correos?|buzón|comandos?|timbre|asistentes?|reconocimiento|volumen|"
             r"hilo|golpes?|grabación|grabaciones|actor|actriz|actores) de|viva|a media|en")
_poner("poyo poyos", "pollo pollos", "El ave es el «pollo», con ll. «Poyo» es un banco de piedra.",
       antes=r"(?:com|cen|almorz|cocin|prepar|fre|horn|compr|as|guis|desayun)\w*(?: el| un| los)?|(?:arroz|mole|papas) con|"
             r"(?:caldo|sopa|pechugas?|piernas?|alitas|muslos?|tacos?|ensalada|kilos?|carne|sándwich|hamburguesa|nuggets|tortas?|"
             r"consomé|tinga|tostadas|enchiladas|milanesas?|tamales|croquetas|brochetas) de")
_poner("poyo poyos", "pollo pollos", "El ave es el «pollo», con ll. «Poyo» es un banco de piedra.",
       despues=r"al (?:horno|carbón|curry|limón|ajillo|pastor)|asad[oa]s?|frit[oa]s?|rostizad[oa]s?|empanizad[oa]s?|adobad[oa]s?|"
               r"congelad[oa]s?|crud[oa]s?|cocid[oa]s?|hervid[oa]s?|desmenuzado|deshebrado|a la (?:plancha|parrilla|brasa|naranja)|"
               r"con (?:papas|arroz|mole|verduras|ensalada|champiñones)|en (?:mole|salsa|caldo|adobo)")
_poner("botos", "votos", "Lo que se emite en una elección es un «voto», con v.",
       no_despues=r"camperos?|de (?:cuero|montar|piel|caña|agua)")
_poner("halla hallan", "haya hayan", "Del verbo «haber» es «haya». «Halla» es de «hallar» (encontrar).",
       antes=r"puede que(?: no)?|ojalá(?: que)?(?: no)?|no creo que|dudo que|(?:es|sea|era) (?:im)?(?:posible|probable) que(?: no)?|"
             r"(?:espero|esperemos|esperamos) que(?: no)?|tal vez|a menos que|sin que|para que(?: no)?|antes de que|hasta que|"
             r"en caso de que|con tal de que|el hecho de que|aunque no|donde quiera que")
_poner("asta", "hasta", "Es la preposición «hasta», con h. «Asta» es el palo de una bandera o un cuerno.",
       antes=r"y|pero|e|o|incluso|ni|e incluso",
       despues=r"(?:l[aoe]s?|el|un[oa]?s?|mis?|tus?|sus?|que|en|para|con|por|de|cuando|hoy|ayer|mañana|ahora|entonces|luego|pronto|"
               r"aquí|ahí|allí|allá|donde|\d+|\w{3,}(?:s|ar|er|ir))")
_poner("calló callaron callo", "cayó cayeron cayó", "De «caer» es «cayó», con y. «Calló» es de «callar».",
       despues=r"en (?:un[ao]? (?:profund[oa]|sueño|trampa|coma|error|depresión|pozo|hoyo|charco|contradicción|engaño|agujero|bache|"
               r"barranco|crisis|emboscada|vicio)|coma|el (?:olvido|error|pozo|agua|suelo|hoyo|vacío|vicio|sueño|mismo error)|"
               r"cama|ruinas?|pedazos|mis manos|sus manos|tus manos|la (?:cama|tentación|pobreza|depresión|miseria|red|cárcel|desgracia|"
               r"bancarrota|quiebra|nieve|arena|rutina|provocación)|lunes|martes|miércoles|jueves|viernes|sábado|domingo)|"
               r"(?:sobre|encima|desplomad[oa]|fulminad[oa]|bajo)",
       no_antes="un|el|de|del|su|mi|ese|este|duro")
_poner("calló callaron callo", "cayó cayeron cayó", "De «caer» es «cayó», con y. «Calló» es de «callar».", antes="se|me|te|nos|le|les",
       despues=r"(?:de|desde) (?:la|las|mi|su|tu|una|un|los|el|lo) (?:bici\w*|moto\w*|escaleras?|cama|silla|azotea|ventana|mesa|manos?|"
               r"techo|árbol|caballo|columpio|hamaca|barda|pared|cielo|alto|cuna|torre|puente|barranco|balcón|camión|andamio|bolsa|bolsillo|"
               r"nido|patineta|sofá|sillón|litera|burro|juegos?)|al (?:suelo|piso|agua|río|vacío|pozo|hoyo|mar|lodo)|"
               r"por (?:la|las|el) (?:escaleras?|ventana|barranco|balcón)|un diente|(?:el|la|los|las) (?:dientes?|pelo|cabello|vaso|"
               r"plato|celular|teléfono|sistema|sopa|leche|agua)")
_poner("calle callé", "caí", "De «caer» es «caí». «Callé» es de «callar».", antes="me",
       despues=r"(?:de|desde) (?:la|las|mi|su|tu|una|un|los|el) (?:bici\w*|moto\w*|escaleras?|cama|silla|azotea|mesa|techo|árbol|caballo|"
               r"columpio|hamaca|barda|patineta|sofá|sillón|litera|burro|juegos?|camión)|en (?:la calle|el baño|un hoyo|el piso|las escaleras)|"
               r"al (?:suelo|piso|agua|río|hoyo|lodo)|por (?:la|las) escaleras?")
_poner("vasta", "basta", "Ser suficiente es «bastar», con b. «Vasta» es muy extensa.", antes=r"no|ya|me|te|le|nos|les|no me|no nos",
       no_despues=r"\w+(?:a|ad|ción|sión)")
_poner("vez", "ves", "Es del verbo «ver»: «ves», con s. «Vez» es ocasión.", antes=r"lo|los|las|me|te|nos|ya lo|no lo|si lo|cómo lo|que lo",
       no_antes=r"de los|en los|a los|de las|en las|a las|por los|con los|con las|por las")
_poner("pedió pedieron pediendo", "pidió pidieron pidiendo", "Del verbo «pedir» es «pidió», con i.")
_poner("ante", "antes", "Con «de» se escribe «antes».", despues=r"de (?:que|\w+(?:ar|er|ir)(?:se|me|te|nos|l[aeo]s?)?)")
_poner("haba habas", "había habías", "Delante de un participio va el verbo «haber»: «había».", participio=True)
_poner("ahí", "hay", "Es del verbo «haber»: «hay». «Ahí» indica un lugar.", antes="qué", despues="en|de|para|con|debajo|dentro|detrás|sobre")
_poner("ahí", "hay", "Es del verbo «haber»: «hay» (existe). «Ahí» indica un lugar.",
       despues=r"al menos (?:un|una|dos|tres|cuatro|cinco|diez|otr[oa]s?|\d+)|más de (?:un|una|dos|tres|cien|mil|\d+)", no_antes="de|por|hasta|desde")
_poner("sino", "si no", "Con el sentido de «de lo contrario» son dos palabras: «si no».", antes="que|porque|pues",
       despues=r"(?:se|me|te|nos|le|les|lo|la|los|las)")
_HAGO = "Del verbo «hacer» es «hago», con h."
_poner("ago", "hago", _HAGO, antes=r"yo|lo|la|las|no|me|te|le|les|se lo|que|qué|si|ya|siempre|nunca|cuando|cómo|como", no_antes=r"\d+")
_poner("ago", "hago", _HAGO, no_antes=r"\d+|de|en|desde|hasta",
       despues=r"(?:la|el|los|las|mi|mis|un|una|unos|unas|lo|todo|todos|algo|nada|mucho|mucha|ejercicio|tarea|de cuenta|para|bien|mal|"
               r"que|más|esto|eso|así|pasteles|pan|comida|deporte|caso)")
_HACES = "Del verbo «hacer» es «haces», con h y c. «Ases» son los naipes."
_poner("ases", "haces", _HACES, antes=r"qué|que|tú|no|lo|la|me|te|nos|le|les|si|ya|cómo|siempre|nunca|cuando|por qué|para qué",
       no_antes=r"(?:los|unos|dos|tres|cuatro|de los) que", no_despues=r"de (?:la|los|oros?|copas?|espadas?|bastos?|corazones|diamantes|tréboles)")
_poner("ases", "haces", _HACES, despues=r"(?:la|el|un|una|muchas?|mucho|bien|mal|caso|ejercicio|tarea|eso|esto|lo que|todo)",
       no_antes="los|unos|dos|tres|cuatro|de|sus|mis|tus|son|como|varios|muchos")
_HACE = "Del verbo «hacer» es «hace», con h y c. «Ase» es de «asar» o de «asir»."
_poner("ase asen", "hace hacen", _HACE, antes=r"ella|él|ellos|ellas|qué|cómo|eso|esto|nadie|nunca|siempre|me|nos",
       no_despues=r"de|del|a|al|con|por|fuerte|fuertemente|firmemente|(?:la|las|el|los|su|sus) (?:mano|manos|brazos?|muñeca|cuerda|carne|"
                  r"pollo|elotes?|chiles?|pescado|verduras?|cintura|mango)")
_poner("ase asen", "hace hacen", _HACE,
       despues=r"(?:pasteles?|la comida|la tarea|la cena|el desayuno|tarea|ejercicio|ruido|preguntas?|cosas|daño|caso|magia|trampa|gestos|"
               r"la limpieza|el quehacer|lo que|lo mismo|todo|nada|bien|mal|tamales|tortillas|mucha|muchas|muchos|"
               r"(?:la|su|el) (?:trabajo|cama|aseo|ejercicio|favor|intento))")
_poner("bale balen", "vale valen", "Del verbo «valer» es «vale», con v. «Bale» es de «balar» (las ovejas).",
       despues=r"(?:la pena|la|mucho|mucha|poco|más|menos|nada|tanto|lo mismo|un|una|oro|madres?|\d+|cien|mil|dos|tres|cinco|diez|veinte|"
               r"treinta|cincuenta)", no_antes="oveja|cordero|cabra|the|gareth")
_poner("bale balen", "vale valen", "Del verbo «valer» es «vale», con v. «Bale» es de «balar» (las ovejas).",
       antes=r"cuánto|cuanto|cuánta|no|más|eso|esto|ya no|me", no_antes="oveja no|cordero no|gareth|the")
_poner("baso basos", "vaso vasos", "Para beber es el «vaso», con v. «Baso» es de «basar».",
       despues=r"(?:de|con) (?:agua|leche|jugo|vino|refresco|cerveza|tequila|limonada|plástico|vidrio|cristal|unicel|cartón|papel|licuadora|"
               r"veladora|café|té|atole|whisky|ron|hielos?|horchata|jamaica|zumo|precipitados?)|vacíos?|llenos?|sucios?|limpios?|rotos?|"
               r"desechables?")
_poner("baso basos", "vaso vasos", "Para beber es el «vaso», con v. «Baso» es de «basar».",
       antes=r"un|el|del|al|este|ese|otro|mi|tu|su|los|unos|dos|tres|cuatro|varios|muchos|cada|primer", no_despues="en")
_poner("bino", "vino", "Del verbo «venir» es «vino», con v (igual que la bebida).")
_poner("aller", "ayer", "El día anterior a hoy es «ayer», con y.", no_antes=r"pour|à|va|vais|allons|de|se|il|y|río|faut|veux|peut|laisse")
_poner("valla", "vaya", "Es la exclamación «vaya», con y. «Valla» es una cerca.", no_antes=r"la|una|esta|esa|cada|otra|de|su|nuestra|sin|con",
       despues=r"(?:sorpresa|susto|día|suerte|chasco|cosa|manera|forma|tontería|lío|problema|desastre|golazo|partidazo|noche|fiesta|calor|"
               r"viaje|cambio|que sí|que no|si|usted|por dios|con|a|al)")
_poner("hecha", "echa", "Es del verbo «echar»: sin h. «Hecho» es de «hacer».",
       despues=r"(?:la (?:basura|culpa|sal|leche|llave)|el (?:agua|aceite|azúcar|cloro)|gasolina|sal|agua|porras|ganas|azúcar|cloro|jabón|"
               r"un (?:vistazo|ojo)|una (?:mano|siesta)|más (?:sal|agua|leche|azúcar|ganas)|un poco de (?:sal|agua|leche|azúcar))",
       no_antes=r"una vez|ya|está|estaba|fue|sido|quedó|bien|mal|de|es|era|y")
_poner("ba bas", "va vas", "Del verbo «ir» es «va», con v.", no_antes="el|la|un|una|su|los|las|de",
       despues=r"(?:a|al|muy|por|con|en|bien|mal|para|pa|mejor|\w+ndo)")
_TUVO = "Del verbo «tener» es «tuvo», con v. «Tubo» es una pieza hueca."
_poner("tubo", "tuvo", _TUVO, antes="él|ella|usted|nunca|no|siempre|ya|yo|que|se|lo|la|me|quien|nadie", no_despues=r"de|digestivo|fluorescente",
       no_antes=r"el|por el que|del que")

_PARES = [                                                   # dos palabras que deberían ser una
    (re.compile(r"\b(?:vemos|voy|vas|va|vamos|van|fui|fue|fuimos|fueron|estoy|está|están|estaba|estaban|vive|viven|vivo|viví|por|"
                r"hacia|llego|llegué|llegó|llegamos|quedo|queda|quedó|veo|quedamos|para|hasta|desde|más)\s+(haya)\b(?=\s*(?:[.,;:!?]|$))",
                re.IGNORECASE), "allá", "El lugar es «allá». «Haya» es del verbo «haber»."),
    (re.compile(r"(?<!condenado )(?<!condenada )(?<!condenados )(?<!sentenciado )\b(a penas)\b(?!\s+(?:de|y|perpetuas|privativas|"
                r"corporales|severas|más|mayores|leves|graves|pecuniarias|tan|que)\b)", re.IGNORECASE), "apenas",
     "Con el sentido de «casi no» o «solo» se escribe junto: «apenas»."),
    (re.compile(r"\b(?:yo|tú|él|ella|nosotros|nosotras|ellos|ellas|usted|ustedes|mí|ti)\s+(tan bien)\b(?!\s+(?:como|que))",
                re.IGNORECASE), "también", "Con el sentido de «además» se escribe junto: «también»."),
    (re.compile(r"\b(tan poco)\s+(?:me|te|se|lo|le|les|nos|sé|quiero|puedo|voy)\b", re.IGNORECASE), "tampoco",
     "Con el sentido de «también no» se escribe junto: «tampoco»."),
]
# «ahí» y «hay»: con un cuantificador detrás y sin ningún otro verbo en la oración, es «hay»
_CUANTOS = frozenset("un una unos unas mucho mucha muchos muchas poco poca pocos pocas varios varias algunos algunas dos tres "
                     "cuatro cinco seis siete ocho nueve diez veinte treinta cuarenta cincuenta cien miles cientos más "
                     "demasiado demasiada demasiados demasiadas bastante bastantes tantos tantas".split())


_TIEMPO_DEL_DIA = frozenset("mañana hoy ahora luego después siempre lunes martes miércoles jueves viernes sábado domingo".split())
_EL_TUVO = re.compile(r"\b([Ee]l) (tubo) (?=(?:mucha|muchas|muchos|suerte|razón|miedo|hambre|sueño|fiebre|ganas|problemas|que \w+(?:ar|er|ir)|"
                      r"éxito|dos|tres|varios|varias|un (?:accidente|problema|hijo|sueño|día|infarto)|una (?:hija|idea|cita|pelea|novia))\b)")
_DE_ESTAR = frozenset("estar quedar sentar parar vivir andar poner dejar esperar aparecer ir seguir meter esconder llegar".split())


class ReglasSuenanIgual:
    """Parte de ReglasContexto."""

    def _suenan_igual(self, t, tokens, agregar):
        def poner(a, b, original, bien, mensaje):
            if original[:1].isupper():
                bien = bien[:1].upper() + bien[1:]
            agregar(a, b, "ortografia", mensaje, "CTX_SUENAN_IGUAL", [bien], "Palabras que suenan igual")

        m = self._morfo_disponible()
        for i, (w, a, b) in enumerate(tokens):
            casos = MAL.get(w.lower())
            if casos is None or w.isupper() and len(w) > 1:
                continue
            if w[:1].isupper() and i and not self._inicio_de_oracion(t, a):
                continue                                     # «Honda», «Baca», «Boy»: nombres
            antes, detras = t[max(0, a - 40):a], t[b:b + 60]
            if w.lower() in ("ay", "ah", "eh") and antes[-1:] == "¡":
                continue
            siguiente = tokens[i + 1][0].lower() if i + 1 < len(tokens) and t[b:tokens[i + 1][1]] == " " else ""
            for c in casos:
                if c.participio and not self._es_participio(m, siguiente) or \
                        c.infinitivo and not (siguiente and self.es_infinitivo(siguiente)) or \
                        c.antes and not _re_antes(c.antes).search(antes) or \
                        c.despues and not _re_despues(c.despues).match(detras) or \
                        c.no_antes and _re_antes(c.no_antes).search(antes) or \
                        c.no_despues and _re_despues(c.no_despues).match(detras):
                    continue
                poner(a, b, w, c.bien, c.mensaje)
                break
            else:
                if m is not None and w.lower() in ("ahí", "ahi") and (siguiente in _CUANTOS or siguiente.isdigit()) and \
                        not any(m.verbos(x.lower()) and not m.sustantivo(x.lower()) and x.lower() not in ("como", "entre", "sobre")
                                for x, _, _ in tokens):
                    poner(a, b, w, "hay", "Es del verbo «haber»: «hay» (existe). «Ahí» indica un lugar.")
        if m is not None:
            self._con_lexico(m, t, tokens, poner, agregar)
        a, b = tokens[0][1], tokens[-1][2]
        for x in _EL_TUVO.finditer(t, a, b):                 # «el tubo mucha suerte»
            agregar(x.start(1), x.end(2), "ortografia", "Del verbo «tener» es «tuvo», con v; y «él», el pronombre, lleva tilde.",
                    "CTX_SUENAN_IGUAL", [("Él" if x.group(1)[0] == "E" else "él") + " tuvo"], "Palabras que suenan igual")
        for patron, bien, mensaje in _PARES:
            for x in patron.finditer(t, a, b):
                poner(x.start(1), x.end(1), x.group(1), bien, mensaje)

    def _con_lexico(self, m, t, tokens, poner, agregar):
        """Las que dependen de qué clase de palabra hay al lado."""
        bajos = [x[0].lower() for x in tokens]
        n = len(tokens)
        for i, (w, a, b) in enumerate(tokens):
            p = bajos[i]
            s = bajos[i + 1] if i + 1 < n and t[b:tokens[i + 1][1]] == " " else ""
            previo = bajos[i - 1] if i and t[tokens[i - 1][2]:a] == " " else ""
            if p in ("echo", "echa", "echos", "echas") and s == "por" and previo and not (
                    i + 2 < n and bajos[i + 2] in ("la", "tierra", "borda", "delante", "alto") and i + 3 < n and
                    bajos[i + 3] in ("borda", "ventana")) and bajos[i + 2:i + 3] != ["tierra"]:
                g, num = ("M" if p[3] == "o" else "F"), ("P" if p.endswith("s") else "S")
                if {(g, num), ("C", num)} & (m.sustantivo(previo) | {(x, y) for x, y, _ in m.adjetivo(previo)}) and \
                        not m.verbos(previo):
                    poner(a, b, w, "h" + p, "Es de «hacer»: con h. «Echo» es de «echar».")
            elif p == "ahí" and previo in ("no", "siempre", "nunca", "ya") and s and (
                    s in ("mejor", "peor", "ni", "tanto", "tanta", "tantos", "tantas") or m.sustantivo(s) and not m.verbos(s) and
                    not m.adjetivo(s) and s not in ("dentro", "fuera")) or \
                    p == "ahí" and previo == "siempre" and s in ("en", "de") and i > 1 and bajos[i - 2] == "que":
                poner(a, b, w, "hay", "Es del verbo «haber»: «hay» (existe). «Ahí» indica un lugar.")
            elif p == "ahí" and previo == "no" and any(x == "P" for _, x in m.sustantivo(s)) and (
                    i + 2 >= n or t[b:tokens[i + 2][1]].strip()[len(s):].strip()[:1] in tuple(".,;:!?)»”\"")) and \
                    not self._info(m, s).tercera:
                poner(a, b, w, "hay", "Es del verbo «haber»: «hay» (existe). «Ahí» indica un lugar.")      # «no ahí valientes»
            elif p == "ahí" and previo in ("que", "donde", "porque", "aunque", "pero", "y") and (s in _CUANTOS or s.isdigit()) and \
                    s not in ("más",) and self._sin_verbo_hasta_la_pausa(m, t, tokens, i + 1):
                poner(a, b, w, "hay", "Es del verbo «haber»: «hay» (existe). «Ahí» indica un lugar.")      # «que ahí 16 empresas»
            elif p == "ay" and w == "ay" and i and previo and not re.search(r"[¡!]", t[max(0, a - 3):b + 2]) and \
                    previo not in ("un", "el", "los", "y", "ay", "de", "cada", "ni", "ese", "tu", "su") and \
                    not re.match(r"\s*,?\s*ay\b|\s+de (?:mí|ti|nosotros|él|ella|ellos)\b", t[b:b + 25]):
                y = self._info(m, s)
                existe = bool(y.sust and (not y.personas or previo in _TIEMPO_DEL_DIA) or s in _CUANTOS or s in (
                    "que", "alguien", "nadie", "nada", "algo", "otro", "otra", "otros", "otras", "mucho") or
                    any(x[1] == "P" for x in y.adj)) and not (previo and self.es_infinitivo(previo))
                poner(a, b, w, "hay" if existe else "ahí", "Es del verbo «haber»: «hay» (existe). «Ay» es una exclamación." if existe
                      else "El lugar es «ahí». «Ay» es una exclamación.")
            elif p == "hay" and previo and (not s or s in ("en", "a", "de", "con", "por", "para", "desde", "hasta", "cuando", "y",
                                                           "mismo", "sentado", "sentada", "parado", "parada", "tirado", "dentro")) and (
                    self._lemas_verbales(m, previo).keys() & _DE_ESTAR and not m.sustantivo(previo) or previo in ("por", "desde")) and \
                    not (s in ("a", "de", "en", "por", "desde", "hasta") and previo in ("por", "desde")):
                poner(a, b, w, "ahí", "El lugar es «ahí». «Hay» es del verbo «haber» (existe).")            # «estar hay a tiempo»
            elif p == "caza" and previo in ("en", "a") and s == "de" and i + 2 < n and tokens[i + 2][0][:1].isupper():
                poner(a, b, w, "casa", "El lugar donde se vive es «casa», con s. «Caza» es de «cazar».")
            elif p == "tan" and s == "bien" and previo not in ("qué", "nunca", "no", "ni"):
                k = i + 2
                if k < n and bajos[k] in ("se", "lo", "la", "los", "las", "le", "les", "me", "te", "nos"):
                    k += 1
                x = self._info(m, bajos[k]) if k < n and t[tokens[i + 1][2]:tokens[k][1]].count(" ") == k - i - 1 else None
                if x is not None and x.personas and not x.sust and not x.adj and not x.cats & {"OCS", "OCC", "OSP"}:
                    agregar(a, tokens[i + 1][2], "ortografia", "Con el sentido de «además» se escribe junto: «también».",
                            "CTX_SUENAN_IGUAL", ["También" if w[:1].isupper() else "también"], "Palabras que suenan igual")
            elif p == "si" and s == "no" and i:
                self._sino_junto(m, t, tokens, bajos, i, agregar)

    def _sino_junto(self, m, t, tokens, bajos, i, agregar):
        """«No depende de eso, si no de cómo lo mires» → «sino»: detrás no hay una condición con su verbo."""
        n = len(tokens)
        if i + 2 >= n or t[tokens[i + 1][2]:tokens[i + 2][1]] != " " or \
                not any(x in ("no", "nadie", "nunca", "nada", "tampoco", "ni", "jamás") for x in bajos[:i]) and \
                not any(x in ("tanto", "solo", "sólo") for x in bajos[:i]):
            return
        s = bajos[i + 2]
        if s in ("de", "que", "en", "por", "para", "a", "con", "cómo", "cuándo", "dónde") or self._infinitivo_claro(m, s):
            otro = bajos[i + 3] if i + 3 < n else ""
            if s == "que" and i + 3 >= n or s == "a" and self.es_infinitivo(otro):
                return
            agregar(tokens[i][1], tokens[i + 1][2], "ortografia", "Después de una negación, para decir lo contrario se escribe "
                    "junto: «sino».", "CTX_SUENAN_IGUAL", ["sino"], "Palabras que suenan igual")

    def _sin_verbo_hasta_la_pausa(self, m, t, tokens, i) -> bool:
        """¿No hay ningún verbo conjugado desde i hasta un «que», una coma o el final? («que ahí 16 empresas que…»)"""
        for k in range(i, min(len(tokens), i + 12)):
            p = tokens[k][0].lower()
            if k > i and (self._pausa(t, tokens, k - 1, k) or p in ("que", "donde", "cuyo", "cuya", "cuyos", "cuyas")):
                return True
            x = self._info(m, p)
            if x.personas and not (x.sust or x.adj or x.cats & {"OSP", "OCS", "OCC"} or p in self._DETERMINANTES or p in _CUANTOS):
                return False
        return True

    @staticmethod
    def _es_participio(m, palabra) -> bool:
        """«visto», «sido», «llegado» (en masculino singular, que es como va con «haber»)."""
        if not palabra:
            return False
        if palabra in ("hecho", "dicho", "visto", "estado", "dado", "puesto", "escrito", "sido", "ido", "tenido", "pasado"):
            return True
        if m is None:
            return False
        lecturas = m.lecturas(palabra)
        return any(l.startswith("PMS|") for l in lecturas) and not m.sustantivo(palabra)
