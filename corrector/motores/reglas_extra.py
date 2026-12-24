"""
Reglas de contexto añadidas en la 1.2 a partir de los textos de prueba del usuario (más de
20 mil errores anotados): lo que LanguageTool libre y las reglas anteriores dejaban pasar.

- Abreviaturas de chat: «ke», «q», «x correo», «xq», «tb», «mui»…
- Mayúsculas: palabras en mayúsculas sostenidas en medio del texto («te MARCO»), con mayúsculas
  por dentro («jArrones»), con mayúscula en medio de la oración («con toda la Familia») y el
  punto que falta antes de una mayúscula («descanso un rato Mi madre…») o al final del párrafo.
- Tildes diacríticas que sobran: «la carrera dé 5 km», «compré él juego», «tú casa», «mí hermano»,
  «que sé había equivocado».
- Comas que sobran («El, programa», «Yo opino, que…») y que faltan tras más conectores.
- Palabras parecidas: asta/hasta, ora/hora, ay/hay, asia/hacia, ola/hola, taza/tasa, gravar/grabar.
- «Debe de» + infinitivo (obligación) y palabras pegadas («porkilómetro» → «por kilómetro»).

Funciona igual que contexto.py: cada regla pide señales del contexto y confirma con el
diccionario que la corrección existe. Se mide con tools\\evaluar_textos.py.
"""
import re

from ..texto import RE_TOKEN
from .concordancia import _DET
from .nombres_propios import NOMBRES_EN_MINUSCULA
from .palabras_extra import CON_MAYUSCULA, NOMBRES_MUY_CONOCIDOS, OBRAS, PALABRAS, VERBOS_DE_OBRAS
from .sugerencias import _variantes_tilde, variantes_confusion

_SIN_TILDE = str.maketrans("áéíóúÁÉÍÓÚ", "aeiouAEIOU")
_PONER_TILDE = str.maketrans("aeiou", "áéíóú")


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


def _igualar(original: str, sugerencia: str) -> str:
    if original[:1].isupper():
        return sugerencia[:1].upper() + sugerencia[1:]
    return sugerencia


# --------------------------------------------------------------------------
# Abreviaturas de chat (solo como palabra suelta)
# --------------------------------------------------------------------------
_CHAT = {
    "ke": "que", "qe": "que", "q": "que", "k": "que", "xq": "porque", "xk": "porque", "pq": "porque",
    "pk": "porque", "porq": "porque", "porke": "porque", "x": "por", "xa": "para", "tb": "también",
    "tmb": "también", "tmbn": "también", "tbn": "también", "dnd": "donde", "bn": "bien", "msj": "mensaje",
    "mñn": "mañana", "mñna": "mañana", "nd": "nada", "tons": "entonces", "xfa": "por favor",
    "xfavor": "por favor", "porfavor": "por favor", "mui": "muy", "cn": "con", "grax": "gracias",
    "aki": "aquí", "dsp": "después", "dps": "después", "ntp": "no te preocupes", "salu2": "saludos",
    "xo": "pero", "kien": "quien", "kiero": "quiero", "aora": "ahora", "ahorita": None,
}
_CHAT = {k: v for k, v in _CHAT.items() if v}
# Delante de estas, una letra suelta es la letra o una variable («la x», «el eje x»)
_ANTES_DE_LETRA = _conjunto("""
la el una un de del eje ejes letra letras variable variables valor valores tipo modelo rayos generación
equis punto puntos signo coordenada vitamina plan señor señora
""")

# --------------------------------------------------------------------------
# Mayúsculas
# --------------------------------------------------------------------------
# Palabras con que suele empezar una oración: si aparecen con mayúscula en medio, lo más probable
# es que falte un punto antes («descanso un rato Mi madre…»)
_INICIO_ORACION = _conjunto("""
el la los las un una unos unas mi mis tu tus su sus nuestro nuestra nuestros nuestras este esta estos
estas ese esa esos esas aquel aquella aquellos aquellas yo tú él ella nosotros nosotras ellos ellas
usted ustedes después luego entonces también tampoco además ahora hoy ayer cuando si aunque pero por
para en con sin del al así ya no nunca siempre todos todas cada algunos algunas muchos muchas otros
otras hay es era fue son eran me te se le les lo nos qué cómo dónde cuándo quién primero durante
desde hasta según mientras de a todo toda
""")
# Nombres de persona y apellidos que también son palabras comunes y no trae el diccionario
_NOMBRES_COMUNES = _conjunto("""
Rosa Luz Sol Pilar Paloma Esperanza Gloria Amparo Consuelo Dolores Mercedes Rocío Soledad Concepción
Asunción Remedios Socorro Caridad Fe Milagros Nieves Estrella Aurora Blanca Violeta Margarita Azucena
Hortensia Jazmín Celeste Cielo Perla Rubí Coral Marina Reina Pura Salvador Ángel Domingo Clemente Justo
Modesto Prudencio Severo Leal Bravo Blanco Moreno Rubio Calvo Delgado Lozano Prieto Rico Serrano Cano
Vega Campos Montes Peña Fuentes Herrera Sierra Mora Pino Rey Caballero Soto Toro Lobo Cordero Palacios
Rivera Medina Cortés Romero Molina Olivares Parra Paredes Robles Salas Santos Soler Valle Franco Durán
Iglesias Navarro Nieto Pastor Pozo Quintero Ramos Reyes Bosque Lirio Alegría Amor Cruz Paz Castillo
Ríos Flores Torres León Prado Hidalgo Galán Varela Barrios Bello Cabello Calderón Carrasco Escobar
Figueroa Guerra Maldonado Marín Mendoza Miranda Navas Ortega Pacheco Palma Pinto Rosales Solís Valdés
Esperanza Victoria Ventura Gracia Alba Aitana Abril Lucero Mar Margarita Reyna Ángeles Ángel Zoom
Navidad Internet Dios Tierra Luna Sol Universo Estado Gobierno Iglesia Congreso Senado Ejército
Revolución Independencia Reforma Constitución Presidencia Secretaría Ministerio Universidad Policía
""")
# Palabras cortas que, en mayúsculas en medio del texto, casi nunca son siglas
_CORTAS_EN_MAYUSCULAS = _conjunto("""
sin muy más mas que por con para pero tren bien mal todo nada solo sólo hoy casa vez aquí así está
esto esta este ya no sí si día días cada tan era fue hay van voy son tu mi su te me
""")
# Siglas que también son palabras comunes: «la ESO», «el IRA», «SOS», «el CREA», «el PAN»
_SIGLAS_QUE_SON_PALABRAS = _conjunto("""
ESO IRA SOS CREA PAN SIDA ONCE USA NASA PIN MAPA CAPA LA EL SE TE OTAN RAE PRI SAT LED DIF MAS AVE GRAPO DOS FAX TAC
SAL GAS PAR VOZ RED PASO COPA SOL UVA ALCA CESE CURP RECTA META ALMA PESO CERO MIR SER CASA
""")
# Instituciones y cargos que en textos formales se escriben con mayúscula
_INSTITUCIONES = _conjunto("""
Partido Academia Municipio Comunidad Ayuntamiento Gobierno Estado Señor Señora Virgen Iglesia Congreso
Senado Cámara Tribunal Corte Ministerio Secretaría Dirección Departamento Consejo Comisión Instituto
Universidad Facultad Ejército Armada Fuerza Policía Fiscalía Procuraduría Presidencia Administración
Hacienda Tesorería Constitución Ley Reglamento Código Notario Registro Juzgado Pleno Asamblea Junta
Entidad Entidades Sociedad Fundación Asociación Federación Confederación Unión Liga Plataforma Sonata
Sinfonía Dinastía Imperio Reino República Nación Patria Estado Estados Organismo Autoridad Banco
""")
# Detrás de estas palabras suele ir un nombre propio o un título
_ANTES_DE_NOMBRE = _conjunto("""
san santa santo don doña señor señora señorita sr sra srta dr dra lic licenciado licenciada ing mtro mtra
maestro maestra profesor profesora calle avenida av colonia col río lago volcán monte sierra isla golfo
cerro ciudad estado municipio delegación alcaldía barrio plaza parque estadio escuela colegio instituto
universidad facultad hospital clínica museo teatro cine club equipo banda grupo libro novela película
serie canción disco álbum revista periódico diario programa proyecto operación editorial empresa compañía
marca hotel restaurante tienda templo catedral mercado aeropuerto puerto estación línea ruta autopista
carretera tío tía abuelo abuela primo prima hermano hermana amigo amiga perro perra gato gata papa rey
hermanos hermanas señores esposos primos hijos doctores profesores amigos niño niña joven soldado sargento
teniente comandante detective inspector agente conde condesa duque duquesa marqués marquesa barón
dinastía imperio familia apellido
reina príncipe princesa general capitán coronel presidente presidenta ministro ministra secretario
secretaria director directora gobernador gobernadora alcalde alcaldesa padre madre fray sor
""")
_FUNCIONALES_NOMBRE = _conjunto("de del la las los el y e da das do dos van von")
# Tras ellas va un sustantivo común (o un adjetivo, tras «muy»)
_ANTE_SUSTANTIVO = _conjunto("""
el la los las un una unos unas del al mi mis tu tus su sus este esta estos estas ese esa esos esas aquel
aquella aquellos aquellas nuestro nuestra nuestros nuestras cada todo toda todos todas otro otra otros otras
mucho mucha muchos muchas poco poca pocos pocas algún alguna algunos algunas ningún ninguna varios varias
ambos ambas dicho dicha muy tan bastante demasiado demasiada
""")
# Ante un sustantivo común: tras estos no va un nombre propio («una Casa», «mis Amigos», «dos Veces»)
_ANTE_COMUN = _conjunto("""
un una unos unas mi mis tu tus su sus este esta estos estas ese esa esos esas aquel aquella aquellos aquellas nuestro
nuestra nuestros nuestras cada otro otra otros otras mucho mucha muchos muchas poco poca pocos pocas algún alguna
algunos algunas ningún ninguna varios varias ambos ambas muy tan más bastante demasiado demasiada demasiados demasiadas
dos tres cuatro cinco seis siete ocho nueve diez once doce quince veinte treinta cuarenta cincuenta cien mil
primer primera primeros primeras segundo segunda tercer tercera último última últimos últimas mismo misma mismos mismas
buen buena buenos buenas mal mala malos malas gran grandes nuevo nueva nuevos nuevas viejo vieja viejos viejas
pequeño pequeña pequeños pequeñas mejor mejores peor peores mayor mayores menor menores propio propia propios propias
""")
_ANTE_DEFINIDO = _conjunto("el la los las al del")
_ARTICULOS = _conjunto("el la los las lo un una unos unas al del")
# «soy Feliz», «está Ligado»: tras un verbo copulativo, un adjetivo no lleva mayúscula
# Palabras que no abren un nombre aunque vayan tras una preposición («para Toda la familia», «con Una taza»)
_NUNCA_NOMBRE = _conjunto("""
un una unos unas toda todo todas todos cuando cada ayer hoy algún alguna algunos algunas muchos muchas
este esta estos estas ese esa esos esas mi mis su sus nuestro nuestra
""")
_DET_FIJOS = _conjunto("el la los las un una unos unas mi mis tu tus su sus este esta estos estas ese esa esos esas al del lo")
_COMUNES_TRAS_UN = _conjunto("""
Exposición Red Calle Carta Plan Sistema Informe Concierto Isla Torre Canal Costa Marcha Movimiento Nube Premio Orden Razón
Verdad Historia Muerte Hospital Teatro Museo Feria Colegio Palacio Castillo Puerto Vía Circuito
""")
# «Por Favor», «¿De Verdad…?»: locuciones que no son el nombre de nada
_LOCUCIONES = {tuple(x.split()) for x in """
por favor|de verdad|sin embargo|por supuesto|a veces|tal vez|sobre todo|por ejemplo|por eso|de acuerdo|en cambio|
al final|de nuevo|por fin|por último|de repente|en fin|de hecho|por cierto|por qué|al menos|por lo|a pesar|en serio|
muchas gracias|buenos días|buenas tardes|buenas noches|de pronto|a menudo|por poco|en realidad|en general|por nada
""".replace("\n", "").split("|")}
# Sustantivos que sí abren nombres («la Batalla de Lepanto», «el Tratado de Versalles») o los siguen
_ABREN_NOMBRE = _conjunto("""
batalla guerra tratado paz pacto acuerdo declaración carta edad era siglo imperio reino casa torre castillo palacio
puente puerta plaza calle avenida paseo valle sierra monte cabo golfo bahía mar río lago laguna isla islas playa costa
puerto canal estrecho cordillera desierto bosque parque jardín jardines campo campos ciudad villa pueblo barrio colonia
día noche fiesta fiestas feria festival semana año premio premios copa liga trofeo torneo campeonato gran rally tour
vuelta mundial juegos olimpiada orden cruz medalla libro cantar canción poema historia historias leyenda mito
diccionario enciclopedia biblia evangelio carnaval navidad pascua cuaresma domingo dios señor virgen cristo santo santa
santos espíritu cielo tierra sol luna rey reina príncipe princesa duque duquesa conde condesa marqués marquesa barón
papa obispo arzobispo cardenal caballero caballeros dama damas hombre mujer niño teoría principio ley teorema
servicio centro central oficina agencia comité comisión consejo delegación coordinadora sindicato frente movimiento
alianza coalición grupo equipo club compañía empresa banco bolsa caja caixa museo biblioteca archivo teatro ópera
auditorio orquesta coro escuela colegio instituto universidad facultad academia hospital clínica iglesia catedral
basílica capilla ermita monasterio convento abadía parroquia templo mezquita sinagoga santuario cementerio panteón
estación aeropuerto metro línea autopista carretera vía ruta camino circuito estadio arena pabellón palacete
ministerio secretaría dirección departamento sección sala corte tribunal audiencia juzgado fiscalía defensoría
procuraduría congreso senado cámara parlamento asamblea cortes gobierno estado república federación confederación
unión provincia municipio ayuntamiento alcaldía diputación generalitat junta comunidad región distrito nación
constitución código estatuto reglamento decreto plan programa proyecto operación campaña misión expediente informe
partido izquierda derecha ejército armada marina fuerza fuerzas brigada división regimiento batallón legión guardia
policía revolución independencia reforma renacimiento barroco ilustración edición colección serie saga trilogía
película novela obra revista diario periódico gaceta boletín radio televisión canal hotel restaurante café bar
fundación asociación sociedad organización cooperativa federal nacional internacional mundial general superior
mayor menor alto alta bajo baja norte sur este oeste occidental oriental antiguo antigua nuevo nueva viejo vieja
nobel oscar balón bota pichichi interior exterior defensa justicia hacienda cultura educación salud sanidad economía
trabajo turismo agricultura vivienda fomento industria internet red web nube estatua maestro maestra presidente
presidenta ministro ministra director directora secretario secretaria alcalde jefe jefa cruzada cruzadas nieves
rebelión generación conferencia hechos servicios padres salón tierras cátedra verano globo expedición acta
levantamiento monumento disco fama música igualdad fortificaciones conquista reconquista caída sitio asedio matanza
masacre incendio crisis caso escándalo pirámide faro coloso cumbre foro convención protocolo concilio escuadra
sublevación motín marcha toma liberación anexión compromiso convenio ducado condado marquesado principado reinado corona
trono códice manuscrito retablo virreinato capitanía intendencia gobernación señorío hermandad cofradía archidiócesis
diócesis obispado arzobispado rectoría mancomunidad observatorio laboratorio jornadas curso máster cátedras vírgenes
capital santuario cueva cuevas pico peña roca salto cascada fuente fuentes pozo minas mina ópera flauta réquiem
""")
_ADJETIVOS_DE_NOMBRE = _conjunto("""
católico católica popular nacional nacionales federal central general real reales grande santo santa rojo roja negro
negra blanco blanca azul verde muerto muerta frío fría universal civil internacional socialista comunista republicano
republicana demócrata democrático democrática autónomo autónoma metropolitano metropolitana municipal estatal
constitucional supremo suprema superior público pública media medio bueno buena común humano ártico antártico
""")
_ORDINALES = _conjunto("primera segunda tercera cuarta quinta sexta séptima octava novena décima")
_HORAS = _conjunto("una dos tres cuatro cinco seis siete ocho nueve diez once doce")
_COPULAS = _conjunto("""
soy eres es somos son era eras éramos eran fui fue fuimos fueron será serán sería serían estoy estás está estamos están
estaba estaban estuvo estuvieron parece parecen parecía parecían quedó quedaron sigue siguen seguía muy tan más menos
""")
_GRAMATICALES = _conjunto("""
que más menos bien mal como donde cuando porque pues sino ni o y e u entre sobre hacia hasta mientras
nada nadie algo alguien casi quizá quizás
aunque también tampoco luego entonces siempre nunca ya aquí allí ahí después antes
""")

# --------------------------------------------------------------------------
# Tildes diacríticas que sobran
# --------------------------------------------------------------------------
# Terminan en -e y casi nunca son un pretérito sin tilde
_NO_PRETERITO = _conjunto("entre sobre vete adelante delante baste pese aparte bastante mediante durante fuese")
_ANTES_DE_DE_VERBO = _conjunto("que me te le les se nos os lo la los las no ojalá quien quién Dios")
_PREPOSICIONES = _conjunto("a de con para por sin entre según ante contra hacia sobre tras desde hasta en")
_TRAS_PRONOMBRE = _conjunto("""
y e o u ni que no sí si también tampoco mismo misma mismos mismas solo sola solito solita sólo ya nunca
siempre jamás todavía aún se me te le lo la les los las nos primero primera antes después ahora aquí allí
ahí acá allá bien mal tan muy más menos casi apenas incluso aun nada nadie todo todos solamente
únicamente personalmente sabe como cuando mientras porque pero aunque sino entonces quien ni
""")
_ADVERBIOS_COMUNES = _conjunto("""
hoy ayer mañana ahora siempre nunca jamás ya aquí allí ahí allá acá también tampoco todavía aún solo sólo
apenas casi bien mal luego entonces antes después pronto tarde temprano incluso igual así quizá quizás
""")
_FINITOS_COMUNES = _conjunto("""
es son era eran fue fueron está están estaba estaban estuvo hay había habían hubo ha han hemos
tiene tienen tenía tenían tuvo puede pueden podía pudo debe deben debía va van iba iban dio dieron
hizo hace hacen hacía quedó queda quedan quedaba encuentra encuentran encontró llama llaman llamó
puso pone ponen ve ven vio siente sienten sintió nota notó cayó cae caen fue sigue siguen siguió
mueve mueven movió expande expanden expandió abre abren abrió cierra cierran cerró rompió rompe
""")
# Verbos de opinión o de existencia que no llevan coma antes de su «que»
_VERBOS_ANTES_DE_QUE = _conjunto("""
opino opina opinan opinamos opinaba creo cree creen creemos creía pienso piensa piensan pensamos pensaba
imagino imagina imaginan imaginaba considero considera consideran supongo supone suponen digo dice dicen
dijo dije dijeron decía tiene tienes tengo tenía tenemos tienen tenían hay había habrá espero espera
esperan sé sabe sabes saben parece parecía resulta resultó siento veo noto recuerdo quiero quiere quería
necesito necesita debo debe afirma afirmó asegura aseguró comenta comentó explica explicó propone propuso
sugiere sugirió pide pidió ordena ordenó prefiero prefiere
""")
# (sin demostrativos: «como esta, hablo de…», «de estas, danos cuatro» son pronombres)
_DETERMINANTES_COMA = _conjunto("""
el la los las un una unos unas mi mis tu tus su sus del al nuestro nuestra nuestros nuestras muy
""")
_NUMEROS_PALABRA = _conjunto("dos tres cuatro cinco seis siete ocho nueve diez")
_INCISOS = _conjunto("""
por sin es o en al a claro desde además incluso tal quizá quizás sobre de bueno pues entonces
""")

# --------------------------------------------------------------------------
# Palabras pegadas
# --------------------------------------------------------------------------
# Con minúsculas a los lados, estas nunca abren un nombre
_SUELTAS = _conjunto("contra ante sino solo sólo según durante mediante tras")
_DECENAS = _conjunto("treinta cuarenta cincuenta sesenta setenta ochenta noventa")
# Asignaturas, ministerios y departamentos: «licenciado en Derecho», «según fuentes de Interior»
_MATERIAS = _conjunto("""
derecho medicina filosofía historia física química biología matemáticas informática arquitectura ingeniería psicología
sociología periodismo letras artes arte música ciencias ciencia teología geografía lengua literatura educación economía sanidad
hacienda justicia trabajo agricultura pesca industria comercio energía vivienda seguridad transporte transportes comunicaciones
comunicación urbanismo deportes deporte cultura turismo interior exteriores defensa obras infancia juventud personal recursos
urgencias cuidados correos aduanas tráfico renta estadística contabilidad administración derechos humanidades religión ética
filología enfermería veterinaria farmacia odontología derecho empresariales magisterio pedagogía antropología arqueología
astronomía geología ecología política políticas relaciones asuntos internet diseño teatro danza cine televisión radio
primavera verano otoño invierno norte sur este oeste oriente occidente navidad pascua cuaresma dios cielo tierra luna sol
""")
_ESTUDIOS = _conjunto("""
doctor doctora doctorado licenciado licenciada licenciatura maestría máster ingeniero ingeniera ingeniería carrera facultad grado
especialidad posgrado título diplomado catedrático catedrática técnico técnica bachiller departamento
""")
_FUNCIONALES = _conjunto("""
a al de del el la lo los las le les me te se nos mi tu su mis tus sus un una unos unas y o e u ni no
que en con por para sin sobre entre es más muy ya como cada pero si tal qué cómo dónde cuándo quién
""")


_POR_PEGAR = tuple(sorted(_FUNCIONALES | {"quien", "donde", "cuando", "él", "tú", "hacia"}))     # en un orden fijo
_CLITICOS_FINALES = _conjunto("lo la le los las les me te se nos")
_INTERROGATIVAS_TILDE = _conjunto("qué cómo dónde cuándo quién")


# «fíjese», «siéntense», «dígame»: un mandato con su pronombre
_RE_MANDATO = re.compile(r"[áéíó][^\Wáéíóú]*[aeo]n?(?:se|me|nos|lo|la|le|los|las|les)$", re.IGNORECASE)


class ReglasExtra:
    """Se mezcla con ReglasContexto (usa sus ayudas: _valida, _es_pasado, es_infinitivo…)."""

    # ------------------------------------------------------------------
    # Ayudas
    # ------------------------------------------------------------------
    def _nombres(self) -> frozenset[str]:
        obtener = getattr(self, "_nombres_propios", None)
        return obtener() if obtener else frozenset()

    def _puede_ser_verbo(self, p: str) -> bool:
        """¿«p» puede ser un verbo conjugado? (en tercera persona, o un pasado, o muy común)."""
        if p in _FINITOS_COMUNES or self._es_pasado(p) or self._es_futuro(p):
            return True
        morfo = getattr(self, "_morfo", None)
        if morfo is not None and morfo.disponible and morfo.conocida(p):
            # «pudiera», «hubiese»: el léxico lo sabe (en tercera persona: «él juego» no es un verbo)
            return any(v.persona == "3" for v in morfo.verbos(p))
        for fin, infinitivos in (("an", ("ar",)), ("a", ("ar",)), ("en", ("er", "ir")), ("e", ("er", "ir"))):
            if p.endswith(fin) and len(p) > len(fin) + 1:
                raiz = p[:-len(fin)]
                for r in self._raices_verbales(raiz):
                    if any(self._valida(r + i) for i in infinitivos):
                        return True
                break
        return False

    def _morfo_disponible(self):
        m = getattr(self, "_morfo", None)
        return m if m is not None and m.disponible else None

    def _corta_comun(self, p: str) -> bool:
        """¿Una palabra de 2 a 4 letras tan común que en mayúsculas no será una sigla? («CON», «TREN»)."""
        if p in _CORTAS_EN_MAYUSCULAS:
            return True
        if len(p) < 3:
            return False
        m = self._morfo_disponible()
        return bool(m) and m.frecuencia(p) >= 9

    def _adverbio(self, p: str) -> bool:
        if p.endswith("mente") or p in _ADVERBIOS_COMUNES:
            return True
        m = self._morfo_disponible()
        return bool(m) and "ORG" in m.categorias(p) and not m.sustantivo(p)

    def _segunda_persona(self, p: str) -> bool:
        """«sal», «reserva», «dale», «siéntate»: imperativo o presente de «tú»."""
        m = self._morfo_disponible()
        if m is None:
            return False
        if any(v.persona == "2" and v.numero == "S" for v in m.verbos(p)):
            return True
        for e in ("lo", "la", "le", "me", "te", "nos", "los", "las", "les"):
            if p.endswith(e) and len(p) >= len(e) + 2:
                raiz = p[:-len(e)]
                if m.verbos(raiz) or m.verbos(raiz.translate(_SIN_TILDE)):
                    return True                              # «dale», «siéntate»
        return False

    def _solo_sustantivo(self, p: str) -> bool:
        """¿Solo puede ser un sustantivo? (para «con mí hermano»; no «en mí otro tipo»)."""
        m = self._morfo_disponible()
        if m is None:
            return True
        cats = {c[0] for c in m.categorias(p)}
        return "N" in cats and not cats & {"D", "A", "P", "O"}

    @staticmethod
    def _raices_verbales(raiz: str) -> list[str]:
        """La raíz y sus formas sin diptongo: «cuent» → «cont», «jueg» → «jug», «piens» → «pens»."""
        salida = [raiz]
        i = raiz.rfind("ue")
        if i >= 0:
            salida += [raiz[:i] + "o" + raiz[i + 2:], raiz[:i] + "u" + raiz[i + 2:]]
        i = raiz.rfind("ie")
        if i >= 0:
            salida += [raiz[:i] + "e" + raiz[i + 2:], raiz[:i] + "i" + raiz[i + 2:]]
        i = raiz.rfind("i")
        if i >= 0:
            salida.append(raiz[:i] + "e" + raiz[i + 1:])
        if raiz.endswith("g"):
            salida.append(raiz[:-1] + "gu")
        if raiz.endswith("c"):
            salida.append(raiz[:-1] + "z")
        return salida

    def _dentro_de_nombre(self, t, tokens, k) -> bool:
        """¿La palabra k es parte de un nombre de varias palabras con «de», «del», «la»…?
        («Secretaría de Educación», «Día de Muertos», «Museo de Arte»)."""
        for paso in (-1, 1):
            j = k + paso
            saltadas = 0
            while 0 <= j < len(tokens) and tokens[j][0].lower() in _FUNCIONALES_NOMBRE and saltadas < 2:
                j += paso
                saltadas += 1
            if saltadas and 0 <= j < len(tokens):
                w, a, _ = tokens[j]
                if w[:1].isupper() and not (paso < 0 and self._inicio_de_oracion(t, a) and w.lower() in _INICIO_ORACION):
                    return True
        return False

    @staticmethod
    def _dentro_de_comillas(t, i) -> bool:
        antes = t[:i]
        if antes.count('"') % 2 or antes.count("“") > antes.count("”"):
            return True
        return antes.rfind("«") > antes.rfind("»")

    @staticmethod
    def _inicio_de_oracion(t: str, i: int) -> bool:
        """¿La palabra que empieza en i abre una oración (o una cita, un inciso, una línea)?"""
        j = i - 1
        while j >= 0 and t[j] in " \t\xa0":
            j -= 1
        if j >= 1 and t[j] in "»”\"')" and t[j - 1] in ".!?…":
            return True                                      # «…a otro dueño.» Sea lo que Dios quiera»
        while j >= 0 and t[j] in " \t \"'«“(¿¡—–-*•[":
            j -= 1
        return j < 0 or t[j] in ".!?…:;\n"

    # ------------------------------------------------------------------
    # Abreviaturas de chat
    # ------------------------------------------------------------------
    def _chat(self, t, agregar):
        patron = r"(?<![\w@#.\-/])(" + "|".join(sorted(map(re.escape, _CHAT), key=len, reverse=True)) + r")(?![\w@\-/])"
        for m in re.finditer(patron, t, re.IGNORECASE):
            palabra = m.group(1)
            clave = palabra.lower()
            if palabra.isupper() and len(palabra) > 1 and clave not in ("xq", "pq", "tb", "ke"):
                continue                                     # siglas: «PK», «CN», «BN»
            if palabra in ("X", "Q", "K") and not self._inicio_de_oracion(t, m.start(1)):
                continue                                     # «León X», «los ejes X e Y»
            antes = t[max(0, m.start() - 25):m.start()]
            despues = t[m.end():m.end() + 3]
            previa = re.search(r"(\w+)\W*$", antes)
            previa = previa.group(1).lower() if previa else ""
            if len(clave) == 1:
                if re.search(r"\d\s*$", antes) or re.match(r"\s*\d", despues) or previa in _ANTES_DE_LETRA:
                    continue                                 # «3 x 4», «5 k», «la x»
                if not re.match(r"\s+\w", t[m.end():m.end() + 2]) or not previa:
                    continue                                 # letra suelta al final o al principio
                if re.match(r"[\s]*[=+*/<>^]", despues) or re.search(r"[=+*/<>^]\s*$", antes):
                    continue                                 # fórmula
            sug = _CHAT[clave]
            if sug == "porque" and (re.search(r"¿\s*(?:y\s+)?$", antes) or re.match(r"\s*\?", despues)):
                sug = "por qué"
            agregar(m.start(1), m.end(1), "ortografia",
                    f"Abreviatura de chat: en un texto se escribe completa, «{sug}».",
                    "CTX_ABREVIATURA_CHAT", [_igualar(palabra, sug)], "Abreviaturas de chat")

    # ------------------------------------------------------------------
    # Mayúsculas
    # ------------------------------------------------------------------
    def _mayusculas(self, t, agregar):
        tokens = [(m.group(), m.start(), m.end()) for m in RE_TOKEN.finditer(t)]
        if not tokens:
            return
        letras = [c for c in t if c.isalpha()]
        if letras and sum(c.isupper() for c in letras) > 0.5 * len(letras):
            # Título en mayúsculas: solo las palabras con minúsculas mezcladas («PRUEva» → «PRUEBA»)
            for w, a, b in tokens:
                if w.isalpha() and len(w) > 2 and not w.isupper() and not w.islower() and \
                        any(c.isupper() for c in w[1:]):
                    minus = w.lower()
                    if not self._valida(minus):
                        frec = self._morfo.frecuencia if getattr(self, "_morfo", None) and self._morfo.disponible \
                            else None
                        minus = (variantes_confusion(minus, self._valida, 1, frec) or [""])[0]
                    if minus:
                        agregar(a, b, "ortografia", "En un título en mayúsculas, toda la palabra va en mayúsculas.",
                                "CTX_MAYUSCULAS_INTERIORES", [minus.upper()], "Mayúsculas")
            return
        nombres = self._nombres()
        titulos = sum(1 for w, _, _ in tokens if w[:1].isupper())
        estilo_titulo = len(tokens) <= 12 and titulos > 0.5 * len(tokens)
        for k, (w, a, b) in enumerate(tokens):
            if not w.isalpha() or len(w) < 2:
                continue
            inicio = self._inicio_de_oracion(t, a)
            minus = w.lower()
            # 1) Mayúsculas por dentro: «jArrones», «lOs», «segUndos», «DEbes»
            if any(c.isupper() for c in w[1:]) and not w.isupper():
                vecinas = [tokens[j][0] for j in (k - 1, k + 1) if 0 <= j < len(tokens)]
                if w[0].isupper() and not inicio and sum(c.isupper() for c in w) == 2 and \
                        any(v[:1].isupper() for v in vecinas):
                    continue                                 # «Ellen DeGeneres», «Sammy SoSo»
                nombre = minus.capitalize()
                if w[:2].isupper() and w[2:].islower() and not self._valida(minus) and w not in nombres and \
                        nombre in NOMBRES_MUY_CONOCIDOS:
                    agregar(a, b, "ortografia", "Solo la primera letra va en mayúscula.",
                            "CTX_MAYUSCULAS_INTERIORES", [nombre], "Mayúsculas")       # «JUan»
                elif w[0].islower() or any(c.islower() for c in w[1:]):
                    if self._valida(minus) or minus in PALABRAS:
                        sug = minus[0].upper() + minus[1:] if (inicio or w[0].isupper()) else minus
                        agregar(a, b, "ortografia", "Hay mayúsculas en medio de la palabra.",
                                "CTX_MAYUSCULAS_INTERIORES", [sug], "Mayúsculas")
                continue
            # 2) Mayúsculas sostenidas en medio del texto: «te MARCO», «SIN embargo». Las cortas
            #    suelen ser siglas («la ESO», «el IRA», «SOS»): solo palabras gramaticales muy comunes
            if w.isupper():
                if re.fullmatch(r"[IVXLCDM]+", w) or w in nombres or w in _SIGLAS_QUE_SON_PALABRAS or \
                        not self._valida(minus) or (len(w) <= 4 and not self._corta_comun(minus)) or \
                        re.match(r"\s*[(\d]", t[b:b + 3]) or re.search(r"\(\s*$", t[max(0, a - 2):a]):
                    continue
                vecinas = [tokens[j][0] for j in (k - 1, k + 1) if 0 <= j < len(tokens)]
                if any(v.isupper() and len(v) > 1 for v in vecinas):
                    continue                                 # siglas seguidas o un título en mayúsculas
                sug = minus[0].upper() + minus[1:] if inicio else minus
                agregar(a, b, "ortografia",
                        "Palabra en mayúsculas sostenidas: dentro de un texto va en minúscula (salvo las siglas).",
                        "CTX_MAYUSCULAS_SOSTENIDAS", [sug], "Mayúsculas")
                continue
            # 3) Mayúscula en medio de la oración: «con toda la Familia», o falta un punto antes
            if inicio and minus in ("pero", "aunque", "porque", "sino") and k and w[0].isupper() and \
                    re.search(r"\w; ?$", t[max(0, a - 3):a]):
                agregar(a, b, "ortografia", "Tras un punto y coma se sigue en minúscula.",
                        "CTX_MAYUSCULA_INDEBIDA", [minus], "Mayúsculas")
            if inicio or not w[0].isupper() or estilo_titulo or k == 0:
                continue
            conocidos = [v for v in _variantes_tilde(minus) if v.capitalize() in NOMBRES_MUY_CONOCIDOS]
            if conocidos and w not in nombres and w not in NOMBRES_MUY_CONOCIDOS and self._valida(minus) and \
                    tokens[k - 1][0].lower() not in ("las", "los", "unas", "unos"):          # «las Cortes»
                siguiente = tokens[k + 1][0] if k + 1 < len(tokens) else ""
                if not siguiente[:1].isupper() or self._valida(siguiente):
                    agregar(a, b, "ortografia", f"El nombre lleva tilde: «{conocidos[0].capitalize()}».",
                            "CTX_NOMBRE_SIN_TILDE", [conocidos[0].capitalize()], "Tildes")
                continue                                     # «Lucia» → «Lucía», no «lucia»
            if k > 1 and tokens[k - 1][0] in ("en", "de") and tokens[k - 2][0].lower() in _ESTUDIOS:
                continue                                     # «doctora en Filosofía»: una carrera puede llevarla
            que = self._sobra_mayuscula(t, tokens, k, nombres) or self._mayuscula_de_mas(t, tokens, k, nombres) or \
                self._mayuscula_suelta(t, tokens, k, nombres)
            if que == "punto":
                # Se marca desde el espacio: así no tapa una falta en la palabra anterior
                agregar(tokens[k - 1][2], b, "puntuacion",
                        f"Parece que aquí empieza otra oración: falta un punto antes de «{w}».",
                        "CTX_PUNTO_FALTANTE", [f". {w}", f" {minus}"], "Punto")
            elif que:
                agregar(a, b, "ortografia",
                        "En medio de la oración va en minúscula (no es un nombre propio).",
                        "CTX_MAYUSCULA_INDEBIDA", [minus], "Mayúsculas")

    def _sobra_mayuscula(self, t, tokens, k, nombres) -> str | None:
        """La palabra k lleva mayúscula en medio de la oración: «sobra», «punto» (parece que
        empieza otra oración) o None si puede ser un nombre propio, una institución o un título."""
        w, a, b = tokens[k]
        minus = w.lower()
        previa, pa, pb = tokens[k - 1]
        p = previa.lower()
        hueco = t[pb:a]
        siguiente = tokens[k + 1][0] if k + 1 < len(tokens) and t[b:tokens[k + 1][1]].strip() == "" else ""
        suelta = hueco.strip() == "" and not siguiente[:1].isupper() and not self._dentro_de_comillas(t, a)
        if suelta and w not in nombres and self._valida(minus):
            if p == "las" and minus in _HORAS and (not siguiente or siguiente in _PREPOSICIONES | {"y", "o"}):
                return "sobra"                               # «el autobús de las Siete»
            if p in ("un", "una") and w in _COMUNES_TRAS_UN and not self._titulo_de_obra(t, tokens, k):
                return "sobra"                               # «una Exposición de pinturas», «una Red privada»
            if w == "Calle" and p in ("la", "esa", "esta") and siguiente not in ("de", "del") and \
                    not re.match(r"\s*\d", t[b:b + 3]):
                return "sobra"                               # «en la Calle y después…»
        if not self._valida(minus) or t[a - 1:a] in ("#", "@") or w in nombres or w in _NOMBRES_COMUNES or \
                w in _INSTITUCIONES or w in CON_MAYUSCULA or w in NOMBRES_MUY_CONOCIDOS:
            return None
        inicial = not previa[:1].isupper() or self._inicio_de_oracion(t, pa)
        if suelta and inicial and (p == "que" or p not in _FUNCIONALES) and len(w) >= 4 and \
                not self._en_otra_lengua(tokens, k) and self._solo_verbo(w, p == "que") and \
                not self._titulo_de_obra(t, tokens, k):
            return "sobra"                                   # «Ana Tiene que…», «mis hermanos Evitan…»
        if suelta and previa[:1].isupper() and self._inicio_de_oracion(t, pa) and minus in _NUNCA_NOMBRE:
            return "sobra"                                   # «Hac Muchos años»
        if siguiente[:1].isupper() or p in _ANTES_DE_NOMBRE:
            return None                                      # «Revolución Mexicana», «la calle Morelos»
        if previa[:1].isupper() and (not self._inicio_de_oracion(t, pa) or not self._valida(p) or previa in nombres or
                                     previa in _INSTITUCIONES or previa in _NOMBRES_COMUNES or
                                     previa in CON_MAYUSCULA):
            return None                                      # «Ana Flores», «Aitor Osa»
        if self._dentro_de_nombre(t, tokens, k) or self._dentro_de_comillas(t, a):
            return None                                      # «Secretaría de Educación», «Museo de Arte», títulos
        if re.search(r"[(\[—–«“\"/]$", t[max(0, a - 1):a]) or re.search(r"[)\]\d]\s*$", hueco) or \
                previa.isdigit() and not (len(previa) < 4 and w.endswith("s")):
            return None                                      # «(Los pescadores de perlas)», «el 5 Estrellas»
        if self._titulo_de_obra(t, tokens, k) or re.match(r"(?:\s+[\w-]+){0,3}\s*\([A-ZÁÉÍÓÚÑ]{2,}\)", t[b:b + 60]):
            return None                                      # «la película El aviador», «para las Aves (ZEPA)»
        if minus in _ORDINALES and re.match(r"\s*(?:,|y|e)\s*[A-ZÁÉÍÓÚÑ]", t[b:b + 6]):
            return None                                      # «sus sinfonías Cuarta, Quinta y Sexta»
        if w == "Era" and p in ("primera", "segunda", "tercera", "nueva", "última", "la", "una", "esta"):
            return None                                      # «la primera Era de los vikingos»
        m = self._morfo_disponible()
        repetida = sum(1 for x, i, _ in tokens if x == w and not self._inicio_de_oracion(t, i)) > 1
        # ¿Empieza otra oración sin punto? («un rato Mi madre»)
        if minus in _INICIO_ORACION and hueco.strip() == "" and previa.islower() and p not in _FUNCIONALES and \
                (p not in _DET or minus in _DET and p not in _DET_FIJOS or minus == "yo"):
            palabras_antes = 0
            for j in range(k - 1, -1, -1):
                if self._inicio_de_oracion(t, tokens[j][1]):
                    palabras_antes = k - j
                    break
            else:
                palabras_antes = k
            if palabras_antes >= 3:
                return "punto"
        tras = p in _PREPOSICIONES or p in ("y", "o", "e", "u") or bool(hueco.strip())
        if tras and hueco.strip() in ("", ",") and (siguiente and (
                minus in _NUNCA_NOMBRE or p == "a" and minus == "las" and (siguiente in _HORAS or siguiente.isdigit())
                or minus in ("las", "los") and m is not None and ("P" in {n for _, n in m.sustantivo(siguiente)}))
                or minus in ("ayer", "hoy")):
            return "sobra"                                   # «con Una calificación», «a Las cinco»
        if minus in _ARTICULOS:
            return None if tras else "sobra"
        if minus in _INICIO_ORACION or minus in _GRAMATICALES:
            return None if p in _PREPOSICIONES else "sobra"
        if repetida or m is not None and self._parece_nombre(m, w):
            return None
        if p in _ANTE_COMUN and hueco.strip() == "":
            return "sobra"                                   # «una Casa», «mis Amigos», «dos Veces»
        if p in ("todas", "todos") and hueco.strip() == "" and m is not None and m.sustantivo(minus):
            return "sobra"                                   # «a todas Partes»
        frecuencia = self._frecuencia_del_lema(m, minus) if m else 10
        if p in _ANTE_DEFINIDO:
            return "sobra" if frecuencia >= 10 else None     # «la Familia»; «el Trimotor» puede ser un nombre
        if p in _COPULAS and m is not None and m.adjetivo(minus) and hueco.strip() == "":
            return "sobra"                                   # «soy Feliz», «está Ligado»
        # Un verbo tampoco es un nombre («¿cómo se Llama?»), salvo tras una preposición («fuerzas de Lee»)
        if hueco.strip() == "" and p not in _PREPOSICIONES and p not in ("y", "e", "o", "u", "que") and \
                self._puede_ser_verbo(minus):
            return "sobra"
        return None

    def _mayuscula_de_mas(self, t, tokens, k, nombres) -> str | None:
        """Segunda vuelta de _sobra_mayuscula, con el sintagma entero a la vista: «zapatos Bonitos», «la única
        Indicación», «80 Personas», «un poco de Gramática», «la Presencia de Dios», «Por Favor»."""
        w, a, b = tokens[k]
        minus = w.lower()
        previa, pa, pb = tokens[k - 1]
        p = previa.lower()
        m = self._morfo_disponible()
        if m is None or t[pb:a] != " " or not w[1:].islower() or self._dentro_de_comillas(t, a):
            return None
        siguiente = tokens[k + 1][0] if k + 1 < len(tokens) and t[b:tokens[k + 1][1]] == " " else ""
        if siguiente[:1].isupper() or re.match(r"\s*(?:\(|[«“\"]|\d)", t[b:b + 3]) or t[a - 2:a - 1] in "“«\"":
            return None
        inicial = not previa[:1].isupper() or self._inicio_de_oracion(t, pa)
        if inicial and (p, minus) in _LOCUCIONES:
            return "sobra"                                   # «Por Favor, …», «¿De Verdad…?»
        if not inicial or w in NOMBRES_MUY_CONOCIDOS or w in CON_MAYUSCULA or minus in _ABREN_NOMBRE or \
                w in _INSTITUCIONES or w in _NOMBRES_COMUNES or m.frecuencia(minus) < 10 or \
                sum(1 for x, i, _ in tokens if x == w and not self._inicio_de_oracion(t, i)) > 1 or \
                m.nombre_hispano(w) >= 6 or self._en_otra_lengua(tokens, k) or self._titulo_de_obra(t, tokens, k):
            return None
        sust, adj = m.sustantivo(minus), m.adjetivo(minus)
        lecturas = m.lecturas(minus)
        antes = tokens[k - 2][0] if k >= 2 and t[tokens[k - 2][2]:pa] == " " else ""
        x = antes.lower()
        if antes[:1].isupper() and not self._inicio_de_oracion(t, tokens[k - 2][1]):
            return None
        # «ha sido Asociado», «habría Grabado», «ha vivido ya Nueve décadas»
        if any(l.startswith("P") for l in lecturas) and any(
                v.lema == "haber" for v in m.verbos(p)) or p in ("sido", "estado") and (adj or sust):
            return "sobra"
        if minus in self._NUMEROS_LISTA and siguiente and "P" in {n for _, n in m.sustantivo(siguiente)} and \
                p not in _ANTES_DE_NOMBRE:
            return "sobra"
        if minus in ("igual", "nada", "casi", "todavía", "incluso") and p not in _ANTES_DE_NOMBRE and p not in _DET:
            return "sobra"
        if p in _ANTES_DE_NOMBRE or p in _ABREN_NOMBRE:
            if not (w in ("Mayor", "Menor") and p in ("hermano", "hermana", "hijo", "hija")):
                return None
            return "sobra"
        nombre_previo, adj_previo = m.sustantivo(p), m.adjetivo(p)
        def concuerdan(uno, otro):
            return any((r[0] == s[0] or "C" in (r[0], s[0])) and (r[1] == s[1] or "N" in (r[1], s[1]))
                       for r in uno for s in otro)
        # «zapatos Bonitos», «derechos Humanos», «tamaño Máximo»
        if adj and nombre_previo and p not in _PREPOSICIONES and p not in _FUNCIONALES and p not in _GRAMATICALES and \
                concuerdan(nombre_previo, adj) and minus not in _ADJETIVOS_DE_NOMBRE and m.frecuencia(p) >= 10:
            return "sobra"
        if not sust:
            return None
        # «la única Indicación irrefutable», «diversas Variantes», «el difícil Matrimonio»
        if adj_previo and not nombre_previo and concuerdan(adj_previo, sust) and (
                x in _DET or not x or p in ("diversas", "diversos", "numerosos", "numerosas", "distintos", "distintas",
                                            "diferentes", "ciertos", "ciertas")):
            return "sobra"
        plural = "P" in {n for _, n in sust}
        # «80 Personas», «más de 80 Personas»
        if previa.isdigit() and plural and len(previa) < 5 and not self._inicio_de_oracion(t, pa):
            return "sobra"
        de_nombre = siguiente.lower() in ("de", "del") and k + 2 < len(tokens)
        # «la Presencia de Dios», «esta Iniciativa de Hacienda», «dos Años más»
        if p in _DET and m.frecuencia(minus) >= 12 and (de_nombre or p not in _ANTE_DEFINIDO) and \
                not m.es_nombre(w) and p not in ("nuestro", "nuestra", "al", "del"):
            q = k - 1
            while q > 0 and tokens[q][0].lower() in _FUNCIONALES_NOMBRE:
                q -= 1
            if p not in _ANTE_DEFINIDO or siguiente == "de" and tokens[k + 2][0][:1].isupper() and not (
                    q < k - 2 and tokens[q][0][:1].isupper()):
                return "sobra"
        verbo = any(True for _ in m.verbos(p)) or self.es_infinitivo(p) or re.search(r"[aei]r(?:nos|me|te|les?)$", p)
        # «duraron Décadas», «atraer Arrendatarios», «dais Importancia a»
        if verbo and not nombre_previo and not adj_previo and p not in _COPULAS and p not in _PREPOSICIONES and \
                (plural or minus.endswith(("ción", "sión", "dad", "cia", "miento"))) and not m.es_nombre(w):
            return "sobra"
        # «un poco de Gramática», «un saco con Ropa», «la temporada de Béisbol»
        if p in ("de", "con", "sin", "por", "para", "en") and not de_nombre and not m.es_nombre(w) and \
                m.frecuencia(minus) >= 12 and x and x not in _ABREN_NOMBRE and x not in _ANTES_DE_NOMBRE and \
                (m.sustantivo(x) or m.adjetivo(x) or any(True for _ in m.verbos(x)) or x in ("poco", "par", "más")):
            return "sobra"
        return None

    def _mayuscula_suelta(self, t, tokens, k, nombres) -> str | None:
        """Tercera vuelta: una palabra corriente con mayúscula, sola entre minúsculas, donde no cabe un nombre:
        «en Casa y…», «a Ratos», «no Recuerdo», «treinta y Seis», «tan Orgullosa»."""
        w, a, b = tokens[k]
        minus = w.lower()
        previa, pa, pb = tokens[k - 1]
        p = previa.lower()
        m = self._morfo_disponible()
        if m is None or t[pb:a] != " " or not w[1:].islower() or self._dentro_de_comillas(t, a) or \
                previa[:1].isupper() and not self._inicio_de_oracion(t, pa) or t[a - 2:a - 1] in "“«\"":
            return None
        siguiente = tokens[k + 1][0] if k + 1 < len(tokens) and t[b:tokens[k + 1][1]] == " " else ""
        if siguiente[:1].isupper() or re.match(r"\s*(?:\(|[«“\"]|\d)", t[b:b + 3]):
            return None
        x = tokens[k - 2][0].lower() if k >= 2 and t[tokens[k - 2][2]:pa] == " " else ""
        if minus in _SUELTAS and siguiente:
            return "sobra"                                   # «conspirando Contra el pueblo», «a Solo una milla»
        if p == "y" and (minus in self._NUMEROS_LISTA and x in _DECENAS or minus in ("media", "cuarto") and (
                x in _HORAS or x in ("una", "dos") or x.isdigit())):
            return "sobra"                                   # «treinta y Seis», «la una y Media»
        if minus == "mañana" and p in ("y", "que", "hasta", "para", "desde", "pero"):
            return "sobra"
        if m.nombre_hispano(w) >= 6 or w in nombres or w in NOMBRES_MUY_CONOCIDOS or w in _NOMBRES_COMUNES or m.es_nombre(w) or \
                self._en_otra_lengua(tokens, k):
            return None
        verbo = bool(m.verbos(minus)) or self.es_infinitivo(minus)
        if verbo and (p in ("no", "se", "me", "te", "le", "les", "nos") or p == "que" and x == "lo"):
            return "sobra"                                   # «no Recuerdo», «no Saber», «lo que Queda»
        sust, adj = m.sustantivo(minus), m.adjetivo(minus)
        if p in ("tan", "muy", "más", "menos", "bastante", "demasiado") and adj or p == "lo" and adj:
            return "sobra"                                   # «tan Orgullosa de Tom», «en lo Profundo de su corazón»
        if minus == "feliz" and p not in ("un", "el", "la"):
            return "sobra"
        if p in _COPULAS and minus == "hora" and siguiente in ("de", "que"):
            return "sobra"                                   # «es Hora de que…»
        frecuencia = m.frecuencia(minus)
        if not sust or w in _INSTITUCIONES or w in CON_MAYUSCULA or minus in _MATERIAS or frecuencia < 8 or \
                minus in _ARTICULOS or minus in _INICIO_ORACION or minus in _GRAMATICALES or minus in self._NUMEROS_LISTA or \
                k >= 2 and tokens[k - 2][0][:1].isupper() and not self._inicio_de_oracion(t, tokens[k - 2][1]) or \
                re.search(r"\(\s*(?:1[4-9]|20)\d\d\b", t[b:b + 60]):
            return None
        if minus in _ABREN_NOMBRE and (minus != "casa" or siguiente.lower() in ("de", "del", "la", "los")):
            return None
        plural = "P" in {n for _, n in sust}
        de_nombre = siguiente.lower() in ("de", "del") and k + 2 < len(tokens) and tokens[k + 2][0][:1].isupper()
        if de_nombre and not plural or p in _ANTES_DE_NOMBRE or x in _ANTES_DE_NOMBRE:
            return None
        antes = self._info(m, p)
        # Un singular puede ser un apellido o un lugar («a Solana», «en Tarifa»): solo los más corrientes
        if p in ("en", "a", "con", "por", "sin", "para", "entre", "desde", "hasta", "sobre") and (plural or frecuencia >= 14):
            return "sobra"                                   # «en Casa», «a Ratos», «por Pañuelos»
        if p == "de" and x and self._info(m, x).personas and not self._info(m, x).sust:
            return "sobra"                                   # «era de Complexión recia»
        if (antes.personas or self.es_infinitivo(p)) and not antes.sust and not antes.adj and p not in _FUNCIONALES and \
                p not in _COPULAS and (plural or self.es_infinitivo(p) or not antes.tercera) and (
                    plural or not any(v in VERBOS_DE_OBRAS for v in self._lemas_verbales(m, p)) or p == "ver" and frecuencia >= 12):
            return "sobra"                                   # «tener Sexo», «comprar Champú», «recibirás Jaque»
        if (plural or frecuencia >= 10) and (antes.adj and not antes.sust and not antes.personas or p.endswith(("ísimas", "ísimos", "ísima", "ísimo"))) and any(
                (g == h or "C" in (g, h)) and n == o for g, n, _ in antes.adj or {("C", "P" if p.endswith("s") else "S", "")}
                for h, o in sust):
            return "sobra"                                   # «verdadera Admiración», «las más finas Caricias»
        return None

    @staticmethod
    def _parece_nombre(m, w) -> bool:
        """¿La palabra, con mayúscula, es más un nombre que otra cosa? («Escocia», «el Atlántico»)."""
        if m.nombre_hispano(w) >= 8:
            return True
        if m.frecuencia(w.lower()) >= 14 and not m.sustantivo(w.lower()):
            return False                                     # «Poco» está en la lista de nombres, pero…
        return m.es_nombre(w) and (m.frecuencia(w.lower()) < 10 or not m.sustantivo(w.lower()))

    @staticmethod
    def _frecuencia_del_lema(m, p) -> int:
        """La de la palabra o la de su singular o su masculino («las Investigadoras»)."""
        formas = [p]
        if p.endswith("es"):
            formas.append(p[:-2])
        if p.endswith("s"):
            formas.append(p[:-1])
        for f in list(formas):
            if f.endswith("ora"):
                formas.append(f[:-1])
            elif f.endswith("a"):
                formas.append(f[:-1] + "o")
        return max(map(m.frecuencia, formas))

    def _solo_verbo(self, w, aunque_sea_sustantivo=False) -> bool:
        """¿La palabra solo puede ser un verbo conjugado (ni sustantivo, ni adjetivo, ni nombre)?"""
        m, p = self._morfo_disponible(), w.lower()
        if m is None or m.frecuencia(p) < 9 or m.es_nombre(w) or w in NOMBRES_MUY_CONOCIDOS:
            return False
        tipos = {l[0] for l in m.lecturas(p) if not l.startswith("N|")}
        return "V" in tipos and tipos <= ({"V", "N"} if aunque_sea_sustantivo else {"V"})

    def _en_otra_lengua(self, tokens, k) -> bool:
        """¿La palabra de al lado no es española? («Rock in Rio», «Asahi Shimbun y Times of India»)."""
        return any(0 <= j < len(tokens) and tokens[j][0].isalpha() and not self._valida(tokens[j][0].lower()) and
                   self._morfo_disponible() is not None and self._morfo.existe_en_ingles(tokens[j][0])
                   for j in (k - 1, k + 1))

    def _titulo_de_obra(self, t, tokens, k) -> bool:
        """¿La mayúscula puede abrir el título de una obra o el nombre de un lugar? («la comedia
        romántica La edad de la inocencia (1993)», «dirigió El gran pez»)."""
        w, a, b = tokens[k]
        minus = w.lower()
        funcional = minus in _INICIO_ORACION or minus in _GRAMATICALES
        if not funcional and tokens[k - 1][0].lower() in _ANTE_COMUN | _ANTE_DEFINIDO:
            return False                                     # «el concurso en 1951 y la Máquina»
        m = self._morfo_disponible()
        for j in range(k - 1, max(-1, k - (6 if funcional else 3)), -1):
            if re.search(r"[.!?;:]", t[tokens[j][2]:tokens[j + 1][1]]):
                break
            palabra = tokens[j][0].lower()
            if palabra in OBRAS and (j < k - 1 or minus in _INICIO_ORACION or not funcional):
                # «leer una novela de misterio No es fácil»: tras «una novela» no viene su título…
                antes = tokens[j - 1][0].lower() if j else ""
                return antes not in ("un", "una", "unos", "unas", "muy", "de") or not funcional
            if funcional and m is not None and any(v.persona == "3" for v in m.verbos(palabra)) and \
                    m.frecuencia(palabra) >= 12 and palabra not in _PREPOSICIONES:
                break                                        # «la pintura resulta realmente cara Mis…»
        if not funcional:
            return False
        if re.search(r"\(\s*(?:1[4-9]|20)\d\d\b", t[b:b + 90]):
            return True                                      # «… El lobo de Wall Street (2013)»
        p = tokens[k - 1][0].lower()
        if p in _COPULAS:                                    # «su obra más conocida es La casa de…»
            return any(x.lower() in OBRAS for x, _, _ in tokens[max(0, k - 9):k])
        if k >= 2 and tokens[k - 2][0].lower() in ("me", "te", "nos"):
            return False                                     # «hace mucho que no nos vemos El chef…»
        return p in VERBOS_DE_OBRAS or m is not None and any(v.lema in VERBOS_DE_OBRAS for v in m.verbos(p))

    # ------------------------------------------------------------------
    # Punto al final del párrafo
    # ------------------------------------------------------------------
    def _punto_final(self, t, agregar):
        texto = t.rstrip()
        m = re.search(r"([^\W\d_]+)$", texto)
        if not m:
            return
        palabras = RE_TOKEN.findall(texto)
        ultima = m.group(1)
        if ultima.lower() in _FUNCIONALES | _PREPOSICIONES | _conjunto("cual cuales cuyo cuya etc"):
            return                                           # línea cortada a media frase
        if not self._valida(ultima):
            return                                           # primero se corrige la palabra (luego se revisa de nuevo)
        internos = len(re.findall(r"[.!?…][\"'»”)]*\s+[¿¡\"«“(]*[A-ZÁÉÍÓÚÑ]", texto))
        lista_o_dialogo = re.match(r"\s*(?:\d{1,2}[.)]|[-•*–]|[A-ZÁÉÍÓÚÑ][\wáéíóúñ]{1,20}:)\s+", texto)
        if re.match(r"\s*(?:asunto|re|rv|fw|para|de|cc|cco|fecha|ref|referencia|tema)\s*:", texto, re.IGNORECASE):
            return                                           # encabezado de un correo
        if internos >= 1 and len(palabras) >= 10:
            pass                                             # párrafo de varias oraciones
        elif lista_o_dialogo and len(palabras) >= 8 and \
                any(self._puede_ser_verbo(p.lower()) for p in palabras[1:]):
            pass                                             # elemento de lista o línea de diálogo con su verbo
        else:
            return
        agregar(m.start(1), m.end(1), "puntuacion", "Falta el punto final.", "CTX_PUNTO_FINAL",
                [ultima + "."], "Punto")

    # ------------------------------------------------------------------
    # Tildes diacríticas que sobran
    # ------------------------------------------------------------------
    def _diacriticas_sobrantes(self, t, agregar):
        def previa_de(i):
            r = re.search(r"(\w+)([^\w]*)$", t[max(0, i - 25):i])
            if not r or re.search(r"[.!?;:\n]", r.group(2)):
                return ""
            return r.group(1).lower()

        def quitar(a, b, palabra, sin, mensaje):
            agregar(a, b, "ortografia", mensaje, "CTX_TILDE_SOBRANTE", [_igualar(palabra, sin)], "Tilde diacrítica")

        # «la carrera dé 5 km» → «de»
        for m in re.finditer(r"\b([Dd]é)\b(?=\s+\w)", t):
            previa = previa_de(m.start())
            siguiente = re.match(r"\s+(\w+)", t[m.end():m.end() + 30]).group(1).lower()
            if not previa or previa in _ANTES_DE_DE_VERBO or siguiente in ("usted", "ustedes", "a", "al"):
                continue
            if self._inicio_de_oracion(t, m.start()):
                continue                                     # «Dé la vuelta»: imperativo
            quitar(m.start(1), m.end(1), m.group(1), "de",
                   "Aquí es la preposición «de», sin tilde. «Dé» es del verbo «dar» (que me dé).")
        # «que sé había equivocado» → «se»
        for m in re.finditer(r"\b([Ss]é)\s+(\w+)", t):
            siguiente = m.group(2).lower()
            if siguiente in _TRAS_PRONOMBRE or siguiente in _PREPOSICIONES or self.es_infinitivo(siguiente) or \
                    siguiente.endswith("ndo"):
                continue
            if siguiente in _FINITOS_COMUNES or self._es_pasado(siguiente) or \
                    (self._puede_ser_verbo(siguiente) and siguiente not in ("nada", "mucho", "poco", "inglés")):
                quitar(m.start(1), m.end(1), m.group(1), "se",
                       "Aquí es el pronombre «se», sin tilde. «Sé» es del verbo «saber» (yo sé).")
        # «compré él juego» → «el»
        for m in re.finditer(r"\b([Éé]l)\s+(\w+)", t):
            siguiente = m.group(2)
            s = siguiente.lower()
            previa = previa_de(m.start())
            if previa in _PREPOSICIONES or s in _TRAS_PRONOMBRE or s in _PREPOSICIONES or siguiente[0].isupper():
                continue
            if self._puede_ser_verbo(s) or self.es_infinitivo(s) or s.endswith(("ndo", "ía", "ia")):
                continue
            if self._adverbio(s):
                continue                                     # «Él hoy también volverá», «él recientemente…»
            if not self._valida(s) and not s.endswith(("o", "os")):
                continue
            quitar(m.start(1), m.end(1), m.group(1), "el",
                   "Aquí es el artículo «el», sin tilde. «Él» es el pronombre (él vino).")
        # «tú casa» → «tu»
        for m in re.finditer(r"\b([Tt]ú)\s+(\w+)", t):
            s = m.group(2).lower()
            if s in _TRAS_PRONOMBRE or s in _PREPOSICIONES or s in _ARTICULOS or m.group(2)[0].isupper() or \
                    not self._valida(s):
                continue                                     # «yo la mitad y tú el resto»
            if s.endswith(("s", "aste", "iste", "ía", "ría")) or s in _FINITOS_COMUNES or self._es_pasado(s) or \
                    self.es_infinitivo(s) or s.endswith("ndo") or self._adverbio(s) or self._segunda_persona(s):
                continue                                     # «tú sabes», «tú dijiste», «tú sal», «yo que tú atendería»
            quitar(m.start(1), m.end(1), m.group(1), "tu",
                   "Aquí es el posesivo «tu», sin tilde (tu casa). «Tú» es el pronombre (tú vienes).")
        # «mí hermano» → «mi»
        for m in re.finditer(r"\b([Mm]í)\s+(\w+)", t):
            s = m.group(2).lower()
            if s in _TRAS_PRONOMBRE or s in _PREPOSICIONES or m.group(2)[0].isupper() or not self._valida(s):
                continue
            if self._puede_ser_verbo(s) or self.es_infinitivo(s) or s.endswith("ndo") or self._adverbio(s):
                continue                                     # «para mí es», «a mí me gusta»
            if previa_de(m.start()) in _PREPOSICIONES and not self._solo_sustantivo(s):
                continue                                     # «despertar en mí otro tipo de…», «a mí igual»
            quitar(m.start(1), m.end(1), m.group(1), "mi",
                   "Aquí es el posesivo «mi», sin tilde (mi casa). «Mí» va tras preposición (para mí).")
        # «ti» nunca lleva tilde
        for m in re.finditer(r"\b([Tt]í)\b", t):
            quitar(m.start(1), m.end(1), m.group(1), "ti", "«Ti» nunca lleva tilde.")

    # ------------------------------------------------------------------
    # Comas
    # ------------------------------------------------------------------
    def _comas_sobrantes(self, t, agregar):
        # «El, programa» → «El programa»
        for m in re.finditer(r"\b(\w+)(,)[ \t]+([a-záéíóúñ]\w*)", t):
            det = m.group(1).lower()
            if det not in _DETERMINANTES_COMA or m.group(3).lower() in _INCISOS | _NUMEROS_PALABRA | {det}:
                continue                                     # «muy, muy lejos»; «un, dos, tres»
            if det in ("un", "una", "nuestro", "nuestra", "nuestros", "nuestras"):
                morfo = self._morfo_disponible()
                if det.startswith("nuestr") or morfo and not morfo.sustantivo(m.group(3).lower()):
                    continue                                 # «no solo una, puede ayudarte», «padre nuestro, …»
            if det == "el" and m.group(3) in ("pero", "y", "porque", "aunque", "sino", "que", "como", "cuando", "me", "le", "se",
                                              "no", "entonces", "así"):
                continue                                     # «Fui con el, pero no estaba»: es «él»
            if det in ("la", "las", "los", "lo") and not self._inicio_de_oracion(t, m.start(1)):
                previa = re.search(r"(\w+)\W*$", t[max(0, m.start() - 20):m.start()])
                if previa and previa.group(1).lower() not in _PREPOSICIONES:
                    continue                                 # «cómprala, …», «se la, …»: pronombre
            agregar(m.start(1), m.end(2), "puntuacion",
                    f"No va coma entre «{m.group(1)}» y la palabra que acompaña.", "CTX_COMA_SOBRANTE",
                    [m.group(1)], "Comas")
        # «Yo opino, que…» → «Yo opino que…»
        for m in re.finditer(r"\b(\w+)(,)\s+(que)\b", t, re.IGNORECASE):
            if m.group(1).lower() not in _VERBOS_ANTES_DE_QUE or \
                    re.search(r"\bque\s+(?:\w+\s+){0,3}$", t[max(0, m.start() - 40):m.start()], re.IGNORECASE):
                continue                                     # «las cosas que allí había, que ya pasmaban»
            agregar(m.start(1), m.end(2), "puntuacion",
                    f"No va coma entre «{m.group(1)}» y su «que».", "CTX_COMA_SOBRANTE", [m.group(1)], "Comas")

    # ------------------------------------------------------------------
    # Palabras parecidas
    # ------------------------------------------------------------------
    def _parecidas(self, t, agregar):
        def previa_de(i):
            r = re.search(r"(\w+)\W*$", t[max(0, i - 20):i])
            return r.group(1).lower() if r else ""

        def poner(m, sug, mensaje, regla):
            agregar(m.start(1), m.end(1), "ortografia", mensaje, regla, [_igualar(m.group(1), sug)],
                    "Palabras que suenan igual")

        # «no savia si iba» → «sabía» (la savia es el líquido de las plantas)
        for m in re.finditer(r"\b(savia|savía)\b", t, re.IGNORECASE):
            if previa_de(m.start()) in ("la", "una", "su", "esta", "esa", "de", "con", "sin", "nueva", "toda",
                                        "poca", "mucha", "más", "y", "e", "o", "la", "esa", "aquella"):
                continue
            poner(m, "sabía", "Del verbo «saber» es «sabía», con b y tilde. «Savia» es el líquido de las plantas.",
                  "CTX_SABIA")
        # «solo avía unos voluntarios», «abia estado» → «había»
        for m in re.finditer(r"\b((?:h?avi|h?aví|abi|abí)(?:as|an|amos))\s+(\w+)", t, re.IGNORECASE):
            if self._es_participio(self._morfo_disponible(), m.group(2).lower()):      # «no me abias dicho»
                fin = re.search(r"(?:as|an|amos)$", m.group(1).lower()).group()
                poner(m, "habíamos" if fin == "amos" else "hab" + "í" + fin, "Del verbo «haber» va con h y b.", "CTX_HABIA")
        for m in re.finditer(r"\b(avía|avia|abía|abia|havia|havía)\s+(\w+)", t, re.IGNORECASE):
            siguiente = m.group(2).lower()
            if re.search(r"(?:ado|ada|ados|adas|ido|ida|idos|idas|to|cho|sto)$", siguiente) or siguiente in (
                    "un", "una", "unos", "unas", "mucho", "mucha", "muchos", "muchas", "poco", "poca", "pocos",
                    "pocas", "varios", "varias", "algún", "alguna", "algunos", "algunas", "nadie", "nada", "que",
                    "más", "menos", "tanto", "tanta", "tantos", "tantas", "demasiado", "demasiada", "gente"):
                poner(m, "había", "Del verbo «haber» es «había», con h y b.", "CTX_HABIA")
        # «"Animo, muchacho"» → «Ánimo» (como interjección)
        for m in re.finditer(r"(?:^|(?<=[¡\"«“\s]))([Aa]nimo)\b(?=\s*[,!.]|\s+(?:muchacho|muchachos|muchacha|amigo|"
                             r"amiga|amigos|chicos|chicas|equipo|campeón|campeona)\b)", t):
            if not self._inicio_de_oracion(t, m.start(1)) and t[max(0, m.start(1) - 1):m.start(1)] not in "¡\"«“":
                continue
            poner(m, "ánimo", "Como sustantivo o para dar aliento lleva tilde: «¡Ánimo!».", "CTX_ANIMO")
        # «hay mismo» → «ahí mismo»
        for m in re.finditer(r"\b(hay)\s+(?=(?:mismo|misma)\b)", t, re.IGNORECASE):
            poner(m, "ahí", "Para indicar un lugar se escribe «ahí»: «ahí mismo».", "CTX_AHI")
        for m in re.finditer(r"\b(asta)\s+(?=(?:que|mañana|luego|pronto|ahora|entonces|aquí|allí|ahí|acá|allá|"
                             r"cuando|donde|nunca|siempre|después|hoy|ayer|el|la|los|las|un|una|mi|su|tu|ese|esa|"
                             r"este|esta|\d)\b)", t, re.IGNORECASE):
            if previa_de(m.start()) in ("el", "la", "una", "un", "su", "mi", "tu", "del", "al", "cada", "esta", "esa"):
                continue                                     # «el asta de la bandera»
            poner(m, "hasta", "Es la preposición «hasta», con h. «Asta» es el palo de una bandera o un cuerno.",
                  "CTX_HASTA")
        for m in re.finditer(r"\b(ora)\b", t, re.IGNORECASE):
            siguiente = re.match(r"\s+(\w+)", t[m.end():m.end() + 20])
            siguiente = siguiente.group(1).lower() if siguiente else ""
            if previa_de(m.start()) in ("la", "una", "media", "cada", "qué", "que", "esa", "esta", "misma",
                                        "primera", "última", "buena", "mala", "tal", "cuarto", "plena") or \
                    siguiente in ("pico", "exacta", "libre", "de"):
                poner(m, "hora", "Se refiere al tiempo: «hora», con h. «Ora» es del verbo «orar».", "CTX_HORA")
        for m in re.finditer(r"\b(ay)\s+(?=(?:un|una|unos|unas|mucho|mucha|muchos|muchas|poco|poca|pocos|pocas|"
                             r"alguien|algo|nada|nadie|tiempo|dinero|gente|varios|varias|dos|tres|cuatro|cinco|"
                             r"demasiado|demasiada|demasiados|demasiadas|bastante|bastantes|otro|otra|otros|otras|"
                             r"\d+)\b)", t, re.IGNORECASE):
            if re.search(r"¡\s*$", t[max(0, m.start() - 3):m.start()]):
                continue
            poner(m, "hay", "Es del verbo «haber»: «hay». «Ay» es una exclamación.", "CTX_HAY")
        for m in re.finditer(r"\b(asia)\s+(?=(?:el|la|los|las|un|una|mi|su|tu|sus|mis|allá|acá|atrás|adelante|"
                             r"arriba|abajo|dentro|fuera|donde|dónde|nosotros|ellos|ellas|él|ella|mí|ti)\b)", t):
            poner(m, "hacia", "Es la preposición «hacia» (en dirección a).", "CTX_HACIA")
        for m in re.finditer(r"(?:^|(?<=[¡:]\s)|(?<=[.!?¡]\s)|(?<=¡))([Oo]la)\b(?=\s*[,!.]|\s+(?:a\s+todos|amigos|"
                             r"amigas|chicos|chicas|[A-ZÁÉÍÓÚÑ]))", t):
            poner(m, "hola", "Como saludo se escribe «hola», con h. «Ola» es una onda del mar.", "CTX_HOLA")
        for m in re.finditer(r"\b(tazas?)\s+de\s+(?:interés|interes|cambio|natalidad|mortalidad|desempleo|inflación|"
                             r"crecimiento|éxito|participación|retorno|rendimiento|fecundidad|alfabetización|"
                             r"descuento)\b", t, re.IGNORECASE):
            poner(m, "tasa" + ("s" if m.group(1).lower().endswith("s") else ""),
                  "Es «tasa» (índice, impuesto). «Taza» es el recipiente.", "CTX_TASA")
        for m in re.finditer(r"\b(tasas?)\s+de\s+(?:café|té|chocolate|leche|agua|caldo|atole|arroz|azúcar)\b",
                             t, re.IGNORECASE):
            poner(m, "taza" + ("s" if m.group(1).lower().endswith("s") else ""),
                  "Es «taza» (el recipiente). «Tasa» es un índice o impuesto.", "CTX_TASA")
        for m in re.finditer(r"\b(grav(?:ar|o|as|a|amos|an|é|aste|ó|aron|aba|aban|ando|ado|ada|ados|adas|ará|arán|"
                             r"e|en))\s+(?:(?:un|una|el|la|los|las|mi|su|tu|sus|mis|nuestro|nuestra|este|esta|ese|"
                             r"esa)\s+)?(?:video|vídeo|videos|vídeos|canción|canciones|audio|audios|clase|clases|"
                             r"reunión|película|programa|disco|mensaje|voz|pantalla|sesión|episodio|podcast|"
                             r"entrevista|concierto|partido|momento|escena|álbum)\b", t, re.IGNORECASE):
            palabra = m.group(1)
            poner(m, "grab" + palabra[4:], "Registrar sonido o imagen es «grabar», con b. «Gravar» es poner un "
                  "impuesto.", "CTX_GRABAR")

    # ------------------------------------------------------------------
    # «Debe de» + infinitivo (obligación)
    # ------------------------------------------------------------------
    def _deber_de(self, t, agregar):
        for m in re.finditer(r"\b(deb(?:e|es|en|emos|o|[ií]a|[ií]as|[ií]an|[ií]amos|er[ií]a|er[ií]as|er[ií]an|"
                             r"er[ií]amos))\s+(de)\s+(\w+)", t, re.IGNORECASE):
            infinitivo = m.group(3).lower()
            if not self.es_infinitivo(infinitivo) or infinitivo in ("haber", "ser", "estar", "andar", "rondar"):
                continue                                     # «debe de haber llegado», «debe de ser tarde»: suposición
            verbo = m.group(1)
            if not self._valida(verbo):
                verbo = _igualar(verbo, (self._con_tilde(verbo.lower()) or [verbo])[0])   # «deberian» → «deberían»
            agregar(m.start(1), m.end(2), "gramatica",
                    f"Para expresar obligación es «{verbo} {m.group(3)}», sin «de». «Deber de» indica "
                    "suposición («debe de estar en casa»).", "CTX_DEBER_DE", [verbo], "Perífrasis verbales")

    # ------------------------------------------------------------------
    # Pasado en primera persona al empezar una oración o un tramo: «desayune» → «desayuné»
    # ------------------------------------------------------------------
    def _preterito_inicio(self, t, agregar):
        """«Me levanté a las 5, desayune un plátano…», «Llegue a la meta en 52 minutos»: una forma
        que solo puede ser subjuntivo, al empezar la oración o tras una coma, en un párrafo que
        cuenta algo en pasado y en primera persona, casi siempre es el pretérito sin tilde."""
        m = self._morfo_disponible()
        if m is None:
            return
        tokens = [(x.group(), x.start(), x.end()) for x in RE_TOKEN.finditer(t)]
        narra = any(v.persona == "1" and v.clave[2:4] in ("IS", "II") for w, _, _ in tokens
                    for v in m.verbos(w.lower()) if w.lower().endswith(("é", "í", "aba", "ía")))
        if not narra:
            return
        for k, (w, a, b) in enumerate(tokens):
            p = w.lower()
            if len(p) < 4 or not p.endswith("e") or not w[1:].islower() or p in _NO_PRETERITO:
                continue
            if not (self._inicio_de_oracion(t, a) or re.search(r",\s*$", t[max(0, a - 3):a]) or
                    (k > 0 and tokens[k - 1][0].lower() in ("y", "e", "luego", "después", "entonces", "pero"))):
                continue
            lecturas = m.verbos(p)
            if not lecturas or any(v.clave[2] == "I" for v in lecturas) or m.sustantivo(p) or m.adjetivo(p):
                continue                                     # también puede ser presente, sustantivo…
            acentuada = p[:-1] + "é"
            if not any(v.clave[2:4] == "IS" and v.persona == "1" for v in m.verbos(acentuada)):
                continue
            siguiente = tokens[k + 1][0].lower() if k + 1 < len(tokens) else ""
            if siguiente in ("usted", "ustedes", "que", "si") or t[max(0, a - 1):a] == "¿" and t[b:b + 1] == "?" or \
                    any(_RE_MANDATO.search(x[0]) for x in tokens[max(0, k - 3):k + 4]):
                continue                                     # «Llame usted…», «¿Mande?», «reflexione, fíjese»: imperativo
            agregar(a, b, "ortografia", f"Cuenta algo que ya pasó: «{_igualar(w, acentuada)}», con tilde.",
                    "CTX_TILDE_PRETERITO", [_igualar(w, acentuada)], "Tildes según el contexto")

    # ------------------------------------------------------------------
    # Palabras pegadas («porkilómetro» → «por kilómetro») y partidas («kilóm etro» → «kilómetro»)
    # ------------------------------------------------------------------
    def _pegadas(self, t, agregar):
        for m in RE_TOKEN.finditer(t):
            w = m.group()
            if len(w) < 4 or not w.isalpha() or not w.islower() or w in PALABRAS or w in NOMBRES_EN_MINUSCULA or \
                    self._valida(w) or self._con_tilde(w):
                continue                                     # «ademas» es «además», no «a demás»
            if variantes_confusion(w, self._valida, maximo=1):
                continue                                     # «nobela» es «novela», no «nobel a»
            morfo = self._morfo_disponible()
            if morfo and (morfo.conocida(w) or morfo.irregular(w)):
                continue                                     # «laque» (de lacar) existe; «encontra» es «encuentra»
            if morfo and w not in ("nose", "nosé") and self._cerca_de_una_corriente(morfo, w):
                continue                                     # «suel» es «suelo», no «su el»: que decida el filtro
            if w in ("nose", "nosé"):
                agregar(m.start(), m.end(), "ortografia", "Son dos palabras: «no sé».", "CTX_PALABRAS_PEGADAS",
                        ["no sé"], "Palabras que van separadas")
                continue
            plano = w.translate(_SIN_TILDE)
            mejor = None
            for f in _POR_PEGAR:
                fp = f.translate(_SIN_TILDE)
                if len(fp) < 2 or len(fp) >= len(w):
                    continue                                 # sin «a», «o», «y»: «manana» no es «manan a»
                if plano.startswith(fp):
                    partes = (f, w[len(f):])
                elif plano.endswith(fp):
                    partes = (w[:-len(f)], f)
                else:
                    continue
                izq, der = partes
                if der == f and f in _CLITICOS_FINALES:
                    continue                                 # «desordenarla», «dímelo»: verbo + pronombre
                a = izq if izq == f else (self._con_tilde(izq) or [""])[0]
                b = der if der == f else (self._con_tilde(der) or [""])[0]
                if not a or not b:
                    continue
                contenido = b if a == f else a
                if len(contenido) < 4 and contenido not in _FUNCIONALES:
                    continue
                if morfo and contenido not in _FUNCIONALES and morfo.frecuencia(contenido) < 7:
                    continue                                 # «nos ostros», «de beis»: palabras rarísimas
                if morfo and a == f and f in ("le", "les", "se", "me", "te", "nos", "lo") and not morfo.verbos(b):
                    continue                                 # «le gato», «se manita»: el pronombre va con un verbo
                # «entendercómo» → «entender cómo» (pregunta indirecta) y no «entender como»
                interrogativa = f in _INTERROGATIVAS_TILDE
                pide_tilde = b == f and self._base_gatillo_extra(a)
                puntos = (len(contenido), a == f, interrogativa == pide_tilde, a + b == w)
                if mejor is None or puntos > mejor[0]:
                    mejor = (puntos, f"{a} {b}")
            if mejor:
                agregar(m.start(), m.end(), "ortografia", f"Parecen dos palabras pegadas: «{mejor[1]}».",
                        "CTX_PALABRAS_PEGADAS", [mejor[1]], "Palabras que van separadas")

    @staticmethod
    def _cerca_de_una_corriente(morfo, w) -> bool:
        """¿Hay una palabra muy usada a una errata de dedo? («decubre» → «descubre»)"""
        from .filtro import errores_de_dedo
        usadas = morfo.usadas()
        return any(x in usadas for x in errores_de_dedo(w))

    def _partidas(self, t, agregar):
        tokens = [(m.group(), m.start(), m.end()) for m in RE_TOKEN.finditer(t)]
        for (w1, a1, b1), (w2, a2, b2) in zip(tokens, tokens[1:]):
            if t[b1:a2] != " " or not (w1.isalpha() and w2.isalpha()) or w2[:1].isupper() or w1.isupper():
                continue
            if len(w1) < 2 or len(w2) < 2 or w1.lower() in _FUNCIONALES or w2.lower() in _FUNCIONALES:
                continue                                     # «Tom es», «post es», «super a», «com un»
            v1, v2 = self._valida(w1), self._valida(w2)
            if v1 and v2:
                continue                                     # «a donde», «de más»: dos palabras correctas
            if w1[:1].isupper() and (v1 or v2):
                continue                                     # «Tom adora»: un nombre seguido de una palabra
            junta = w1 + w2
            if len(junta) < 5:
                continue
            opciones = [junta] if self._valida(junta) else self._con_tilde(junta.lower())
            if not opciones:
                continue
            agregar(a1, b2, "ortografia", f"Parece una palabra partida en dos: «{_igualar(w1, opciones[0])}».",
                    "CTX_PALABRA_PARTIDA", [_igualar(w1, opciones[0])], "Palabras que van juntas")

    @staticmethod
    def _base_gatillo_extra(palabra: str) -> bool:
        """¿Es un verbo que introduce una pregunta indirecta? («entender», «saber», «preguntar»…)."""
        from .contexto import _base_gatillo
        return _base_gatillo(palabra) is not None

    def _con_tilde(self, palabra: str) -> list[str]:
        """La palabra tal cual y, si no existe, con una tilde («demas» → «demás»)."""
        if self._valida(palabra):
            return [palabra]
        salida = []
        for i, c in enumerate(palabra):
            if c in "aeiou":
                v = palabra[:i] + c.translate(_PONER_TILDE) + palabra[i + 1:]
                if self._valida(v):
                    salida.append(v)
        return salida[:1]
