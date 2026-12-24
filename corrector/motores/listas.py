"""
Enumeraciones a las que les faltan las comas: «madera metal y plástico», «una casa grande bonita y barata»,
«me levanto me baño y desayuno», «dos camisas un pantalón y unos zapatos».

Solo se marcan las que no admiten otra lectura: tres palabras de la misma familia (comida, ropa, animales…), tres
cualidades que concuerdan con el mismo sustantivo, verbos seguidos con la misma persona y el mismo tiempo o grupos
con su número o su artículo.
"""
import re

from .sintagma import FUNCION, concuerda


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


_FAMILIAS = [_conjunto(x) for x in (
    # comida y bebida
    """
pan leche huevo huevos queso jamón crema mantequilla azúcar sal pimienta aceite vinagre arroz frijol frijoles lentejas garbanzos
pasta sopa carne pollo pescado atún salchichas tortilla tortillas chile chiles tomate tomates jitomate jitomates cebolla cebollas ajo
ajos papa papas zanahoria zanahorias lechuga lechugas pepino pepinos calabaza calabazas espinacas brócoli aguacate aguacates limón
limones naranja naranjas manzana manzanas pera peras uva uvas plátano plátanos fresa fresas piña piñas sandía sandías melón melones
mango mangos papaya papayas durazno duraznos ciruelas cerezas guayaba guayabas mandarina mandarinas toronja café té agua jugo jugos
refresco refrescos cerveza cervezas vino vinos hielo galletas dulces chocolate chocolates pastel pasteles helado helados cereal
cereales miel mermelada mayonesa mostaza salsa salsas botanas embutidos mariscos camarones verdura verduras fruta frutas legumbres
semillas nueces almendras cacahuates harina levadura canela vainilla orégano cilantro perejil tacos quesadillas tamales tortas
hamburguesas pizzas pizza postres ensalada ensaladas carnes quesos panes maíz trigo avena cebada soya
""",
    # animales
    """
perros gatos pájaros aves peces vacas toros caballos burros cerdos puercos gallinas pollos patos conejos ratones ratas ovejas
borregos cabras chivos leones tigres elefantes jirafas monos osos lobos zorros serpientes víboras tortugas ranas sapos lagartijas
iguanas arañas moscas mosquitos hormigas abejas mariposas tiburones ballenas delfines mulas bueyes camellos cocodrilos águilas
palomas loros crustáceos moluscos insectos reptiles mamíferos anfibios
""",
    # ropa y accesorios
    """
camisa camisas pantalón pantalones falda faldas vestido vestidos blusa blusas zapato zapatos tenis calcetines chamarra chamarras
suéter suéteres abrigo abrigos gorra gorras sombrero sombreros bufanda bufandas guantes corbata corbatas traje trajes playera
playeras botas sandalias cinturón cinturones bolsa bolsas lentes relojes aretes collares pulseras anillos cobijas toallas sábanas
almohadas
""",
    # casa, cocina y escuela
    """
plato platos vaso vasos cuchara cucharas cuchillo cuchillos tenedor tenedores taza tazas olla ollas sartenes servilletas manteles
mesa mesas silla sillas cama camas sillones puertas ventanas lámparas estufa refrigerador lavadora licuadora plancha escoba
cubeta jabón champú lápiz lápices pluma plumas cuaderno cuadernos libro libros libreta libretas gomas tijeras mochila mochilas
colores crayones hojas pegamento carpetas marcadores calculadora sacapuntas juguetes muñecas pelotas globos velas flores regalos
adornos cuadros herramientas clavos tornillos martillo
""",
    # materias y deportes
    """
matemáticas historia geografía física química biología arte música deportes literatura informática computación economía derecho
medicina psicología sociología religión danza teatro cine pintura escultura arquitectura ingeniería filosofía ciencias idiomas
fútbol básquetbol basquetbol baloncesto béisbol voleibol natación atletismo boxeo ciclismo gimnasia golf rugby hockey
""",
    # personas
    """
hombres mujeres niños niñas jóvenes adultos ancianos adolescentes bebés padres madres hijos hijas hermanos hermanas abuelos
abuelas tíos tías primos primas sobrinos amigos amigas vecinos vecinas mamá papá alumnos maestros profesores estudiantes
""",
    # oficios
    """
actor actriz director directora productor productora cantante compositor compositora escritor escritora poeta novelista
dramaturgo ensayista pintor pintora escultor escultora músico guitarrista pianista bailarín bailarina guionista fotógrafo
fotógrafa periodista filósofo filósofa matemático matemática astrónomo historiador historiadora arqueólogo arqueóloga
arquitecto arquitecta ingeniero ingeniera abogado abogada médico médica maestro maestra profesor profesora empresario empresaria
artistas arquitectos ingenieros abogados médicos enfermeras escritores poetas pintores escultores músicos actores directores
productores cantantes compositores periodistas fotógrafos filósofos científicos técnicos obreros campesinos comerciantes
empresarios políticos deportistas estudiantes investigadores jugadores entrenadores entrenador directivos aficionados
""",
    # materiales
    """
madera metal plástico vidrio cartón tela cuero acero hierro aluminio cobre oro plata bronce piedra piedras cemento arena
ladrillo ladrillos barro cerámica algodón lana seda hule concreto mármol yeso petróleo carbón perlas gemas joyas
""",
    # transportes
    """
coches carros autos camiones autobuses motos motocicletas bicicletas trenes aviones barcos taxis camionetas tractores
""",
    # cuerpo y sentidos
    """
cabeza cuello espalda brazos manos piernas pies dedos ojos nariz boca orejas hombros rodillas codos estómago pecho vista olfato
oído tacto gusto pelo uñas dientes labios cejas
""",
    # sentimientos y valores
    """
amor respeto paciencia esfuerzo dedicación honestidad responsabilidad confianza amistad lealtad solidaridad tolerancia justicia
libertad igualdad paz salud dinero trabajo felicidad alegría tristeza miedo enojo ira dolor odio envidia celos esperanza fe
humildad disciplina compromiso puntualidad constancia voluntad valor educación seguridad cultura vivienda empleo comida ropa
opiniones ideas propuestas experiencias vivencias
""",
    # formas y medidas
    "formas colores tamaños texturas estilos sabores olores diseños modelos materiales precios marcas",
    # nacionalidades
    """
mexicanos españoles argentinos chilenos peruanos colombianos venezolanos cubanos franceses italianos alemanes ingleses
portugueses rusos chinos japoneses coreanos brasileños canadienses estadounidenses griegos turcos árabes judíos armenios
georgianos polacos suecos holandeses indígenas mestizos criollos
""",
    # creencias
    "católicos protestantes ortodoxos evangélicos judíos musulmanes budistas hindúes ateos cristianos",
    # lugares
    """
México Guatemala Honduras Nicaragua Panamá Cuba Colombia Venezuela Ecuador Perú Bolivia Chile Argentina Uruguay Paraguay Brasil
Canadá España Portugal Francia Italia Alemania Inglaterra Irlanda Escocia Holanda Bélgica Suiza Austria Polonia Rusia Ucrania
Grecia Turquía Egipto Marruecos China Japón Corea India Australia
""",
    """
Puebla Oaxaca Veracruz Jalisco Sonora Chiapas Tabasco Yucatán Campeche Guerrero Michoacán Morelos Hidalgo Querétaro Guanajuato
Zacatecas Durango Coahuila Tamaulipas Sinaloa Nayarit Colima Tlaxcala Aguascalientes Chihuahua Monterrey Guadalajara Cancún
Tijuana Acapulco Toluca Cuernavaca Pachuca Mérida Hermosillo Culiacán Mazatlán Saltillo Torreón Celaya Irapuato Morelia
""",
)]
_FAMILIAS_DE: dict[str, set[int]] = {}
for _i, _f in enumerate(_FAMILIAS):
    for _w in _f:
        _FAMILIAS_DE.setdefault(_w, set()).add(_i)
# «jugo naranja», «pastel chocolate»: ahí lo que falta es «de»
_LLEVAN_SABOR = _conjunto("""
jugo jugos agua pastel pasteles helado helados té sopa salsa crema refresco tortas tacos tamales galletas dulces mermelada
ensalada vaso vasos taza tazas plato platos olla ollas bolsa bolsas
""")
_NO_PAREJA = {
    ("queso", "crema"), ("geografía", "física"), ("hombres", "jóvenes"), ("mujeres", "jóvenes"), ("padres", "jóvenes"),
    ("madres", "jóvenes"), ("hombres", "adultos"), ("mujeres", "adultos"), ("hijos", "adultos"), ("hijos", "adolescentes"),
    ("hijas", "adolescentes"), ("madres", "adolescentes"), ("maestros", "jóvenes"), ("amigos", "jóvenes"), ("chile", "pasta"),
    ("maestro", "pintor"), ("maestro", "escultor"), ("médicos", "deportistas"), ("medicina", "deportes"), ("mesa", "camas"),
    ("vecinos", "jóvenes"), ("alumnos", "jóvenes"), ("alumnos", "adolescentes"), ("hermanos", "adolescentes"),
    ("director", "técnico"), ("directores", "técnicos"), ("perros", "lobos"), ("sala", "comedor"), ("carne", "molida"),
}

# «Palabras clave y conceptos», «papel periódico y cartón», «ciencia ficción y terror», «sabor fresa y limón»
_NO_ENCABEZAN = _conjunto("""
palabra palabras término términos nombre nombres letra letras número números color tono estilo estilos tipo tipos marca marcas grupo
grupos equipo equipos sistema sistemas proyecto operación caso casos clase clases modelo modelos tema temas categoría signo código
plan modo modos efecto factor sector área zona nivel niveles fase punto puntos línea líneas serie página páginas sitio sitios capítulo
sección programa programas concepto título lema revista periódico canción película libro obra papel ciencia sabor talla formato
hombre mujer niño niña hombres mujeres madre padre pez peces oso perro gato rana araña tiburón ciudad ciudades país países
estado estados calle avenida colonia barrio casa casas cuarto carro coche coches camión tren barco avión empresa empresas
compañía escuela hotel restaurante bar café centro sala mesa llave llaves cámara cámaras cuenta cuentas arte música rock pop
moneda peso pesos euro euros dólar dólares kilo kilos litro litros metro metros gramo gramos docena par millón millones
buen mal gran señor señora señorita don doña doctor doctora profesor profesora maestro maestra fútbol cine teatro sexo género
""")
_TRAS_NOMBRE = _conjunto("""
clave estrella modelo piloto líder insignia bomba récord base límite promesa sorpresa fantasma prodigio cumbre puente punta pico guía
testigo robot trampa refugio basura web internet diésel gasolina ficción periódico habitación comedor dormitorio araña lobo orquesta
tortuga león tigre espada gato vaca toro rosa naranja violeta café crema lila turquesa oro plata cielo esmeralda alfa beta gay macho
hembra adulto bebé niño niña mujer hombre digital dúo trío solista tenor soprano bajo barítono estéreo mono radio pirata pop rock punk
jazz blues folk disco hip hop rap metal reguetón cumbia salsa tango flamenco
""")

# Cualidades: dos seguidas y una tercera tras «y» son una lista («una casa grande ⟨,⟩ bonita y barata»)
_CALIDAD = """
grande chico pequeño mediano enorme gigante diminuto largo corto alto bajo ancho angosto estrecho delgado flaco gordo robusto
grueso fino nuevo viejo antiguo moderno joven bonito feo hermoso guapo lindo bello precioso horrible atractivo elegante sencillo
simple humilde modesto limpio sucio ordenado desordenado cómodo incómodo amplio espacioso luminoso oscuro brillante caliente frío
tibio fresco seco húmedo mojado duro blando suave áspero rugoso liso resistente fuerte débil frágil firme flexible rígido ligero
pesado rápido lento veloz ágil torpe barato caro económico costoso accesible fácil difícil complicado complejo divertido aburrido
interesante emocionante triste alegre feliz contento serio simpático antipático amable grosero educado maleducado respetuoso
responsable irresponsable honesto deshonesto sincero mentiroso leal fiel infiel trabajador flojo perezoso inteligente tonto listo
astuto sabio ignorante creativo curioso tímido atrevido valiente cobarde tranquilo nervioso inquieto paciente impaciente generoso
egoísta tacaño cariñoso cálido amargo salado ácido agrio picante rico sabroso delicioso insípido saludable sano enfermo peligroso
seguro ruidoso silencioso callado hablador puntual constante disciplinado dedicado profundo superficial intenso violento agresivo
pacífico tierno cruel malo bueno noble orgulloso arrogante vanidoso presumido celoso envidioso culto colorido solidario tolerante
empático comprensivo amigable sociable reservado introvertido extrovertido risueño juguetón travieso obediente desobediente
terco necio detallista romántico apasionado útil inútil práctico eficiente eficaz preciso conciso breve extenso denso espeso
cremoso crujiente jugoso maduro podrido espantoso maravilloso increíble fantástico excelente magnífico impresionante sorprendente
inolvidable pintoresco acogedor lujoso rústico solitario lluvioso nublado soleado ventoso caluroso pálido cansado agotado
hambriento vacío desierto pulcro hacendoso chismoso enredador encantador vulgar degradante viscoso pegajoso redondo cuadrado
ovalado puntiagudo afilado expresivo cautivador tenaz audaz prudente discreto formal informal cordial afable gentil bondadoso
""".split()
_COLORES = "negro blanco rojo azul verde amarillo gris rosa café morado naranja rubio moreno castaño pelirrojo dorado plateado".split()
_FIJOS = {                                                   # «clase media alta y culta», «vino blanco seco y afrutado»
    "clase": "alto bajo", "planta": "alto bajo", "caja": "fuerte negro", "plato": "fuerte", "mesa": "redondo", "agua": "dulce fresco frío",
    "aguas": "negro", "mar": "abierto", "sangre": "frío azul", "mano": "duro", "voz": "alto bajo", "temporada": "alto bajo",
    "vino": "blanco rosa", "vinos": "blanco", "carne": "rojo blanco", "carnes": "rojo", "luz": "verde rojo", "té": "verde negro",
    "arroz": "blanco", "mercado": "negro", "humor": "negro", "magia": "negro", "oveja": "negro", "edad": "antiguo", "noche": "bueno",
    "cajas": "negro", "tarjeta": "rojo amarillo", "oso": "pardo blanco", "osos": "blanco", "pimienta": "negro", "chile": "verde rojo",
    "salsa": "verde rojo", "raza": "blanco negro", "hombre": "blanco negro", "mujer": "blanco negro", "frijoles": "negro",
}
_VAN_SIN_NOMBRE = {"algo": ("M", "S"), "alguien": ("C", "S"), "todo": ("M", "S"), "nada": ("M", "S"), "nadie": ("C", "S")}


def _formas(lema: str) -> dict[str, tuple[str, str]]:
    """Las formas de un adjetivo con su género y su número."""
    llano = lema.translate(str.maketrans("áéíóú", "aeiou"))
    if lema.endswith("o"):
        r = lema[:-1]
        return {r + "o": ("M", "S"), r + "a": ("F", "S"), r + "os": ("M", "P"), r + "as": ("F", "P")}
    if lema.endswith("dor") or lema.endswith("ón"):
        r = lema if lema.endswith("dor") else llano
        return {lema: ("M", "S"), r + "a": ("F", "S"), r + "es": ("M", "P"), r + "as": ("F", "P")}
    if lema.endswith("z"):
        return {lema: ("C", "S"), lema[:-1] + "ces": ("C", "P")}
    if lema == "joven":
        return {"joven": ("C", "S"), "jóvenes": ("C", "P")}
    return {lema: ("C", "S"), lema + ("s" if lema[-1] in "aeé" else "es"): ("C", "P")}


_CUALIDADES = {f: (gn, lema) for lema in _CALIDAD for f, gn in _formas(lema).items()}
_DE_COLOR = {f: (gn, lema) for lema in _COLORES for f, gn in _formas(lema).items()}
_CUALIDADES |= {f: x for f, x in _DE_COLOR.items() if f not in _CUALIDADES}

_CONJ = ("y", "e", "o", "u")
_CLITICOS = _conjunto("me te se nos os lo la los las le les")
_SER_ESTAR = _conjunto("ser estar parecer sido estado siendo estando era es son eran fue fueron está están estaba estaban soy eres somos")
# Con «que» callado: «creo me voy»; y auxiliares, que no son una acción de la lista
_NO_ACCION = _conjunto("creer pensar suponer esperar decir haber ser estar poder ir parecer querer deber temer rogar pedir sentir")
_SUBORDINAN = _conjunto("""
que quien quienes cuando si como donde mientras aunque porque pues cuanto cuantos cual cuales cuyo cuya según conforme apenas al
qué quién quiénes cuándo cómo dónde cuánto cuál y e o ni pero sino
""")
_CUENTAN = _conjunto("""
un una unos unas dos tres cuatro cinco seis siete ocho nueve diez doce varios varias algunos algunas muchos muchas otro otra
otros otras medio media
""")
_TIEMPO = _conjunto("""
lunes martes miércoles jueves viernes sábado domingo mañana tarde noche semana mes año años día días vez veces hora horas momento
minuto minutos segundos siglo semanas meses tardes noches mañanas parte lado
""")


class ReglasListas:
    """Parte de ReglasComas (usa _info, _pegados y _grupo_con_det de las reglas de concordancia)."""

    def _lista_cotidiana(self, m, t, tokens, k) -> bool:
        return self._de_la_misma_familia(t, tokens, k) or self._sustantivos_sueltos(m, t, tokens, k) or \
            self._cualidades_seguidas(m, t, tokens, k) or \
            self._acciones_seguidas(m, t, tokens, k) or self._grupos_contados(m, t, tokens, k)

    def _hasta_la_conjuncion(self, t, tokens, k, vale) -> int | None:
        """El índice de lo que va tras la «y» si desde k todo vale: «peras uvas y [melones]»."""
        j = k + 1
        while j < len(tokens) and self._pegados(t, tokens, j - 1, j):
            if tokens[j][0].lower() in _CONJ:
                return j + 1 if j + 1 < len(tokens) and self._pegados(t, tokens, j, j + 1) else None
            if not vale(j):
                return None
            j += 1
        return None

    def _de_la_misma_familia(self, t, tokens, k) -> bool:
        """«madera ⟨,⟩ metal y plástico», «Puebla ⟨,⟩ Oaxaca y Veracruz»."""
        a, b = tokens[k - 1][0], tokens[k][0]
        if a not in _FAMILIAS_DE and k == 1:
            a = a.lower()
        comunes = _FAMILIAS_DE.get(a, set()) & _FAMILIAS_DE.get(b, set())
        if not comunes or a == b or (a, b) in _NO_PAREJA or a in _LLEVAN_SABOR:
            return False
        r = self._hasta_la_conjuncion(t, tokens, k, lambda j: _FAMILIAS_DE.get(tokens[j][0], set()) & comunes)
        if r is not None:
            fin = tokens[r][0]
            return bool(_FAMILIAS_DE.get(fin, set()) & comunes) or fin in ("otros", "otras", "demás")
        return k + 1 < len(tokens) and t[tokens[k][2]:tokens[k + 1][1]] == ", " and \
            bool(_FAMILIAS_DE.get(tokens[k + 1][0], set()) & comunes) and a.endswith("s") == b.endswith("s")

    def _sustantivos_sueltos(self, m, t, tokens, k) -> bool:
        """«Hablamos de política ⟨,⟩ deportes y música»: tres sustantivos sin artículo aunque alguno tenga otra lectura
        (de adjetivo que no concuerda con el de al lado, de «yo hielo» o «que tú deportes»)."""
        if k + 2 >= len(tokens) or tokens[k + 1][0].lower() not in _CONJ or not self._pegados(t, tokens, k, k + 1) or \
                not self._pegados(t, tokens, k + 1, k + 2) or k < 2 or not self._pegados(t, tokens, k - 2, k - 1):
            return False
        tres = [tokens[q][0] for q in (k - 1, k, k + 2)]
        if not all(w.islower() and w.isalpha() and len(w) > 2 for w in tres) or tres[0] in _NO_ENCABEZAN or tres[1] in _TRAS_NOMBRE or \
                any(w in _TIEMPO for w in tres) or (tres[0], tres[1]) in _NO_PAREJA or tres[0] in _LLEVAN_SABOR:
            return False
        a, b, c = (self._info(m, w) for w in tres)
        for x in (a, b, c):
            if not x.sust or x.cats & FUNCION or x.cats & {"ORG", "D", "I"} or x.participio or any(
                    v.clave[2:6] != "IP1S" and v.persona != "2" for v in m.verbos(x.forma or "")):
                return False
        if any(concuerda(g, n, h, o) for g, n, _ in a.adj for h, o in b.sust) or \
                any(concuerda(g, n, h, o) for g, n, _ in b.adj for h, o in a.sust | c.sust):
            return False                                     # «pequeños detalles y gestos», «una plaza pública y…»
        previo = tokens[k - 2][0].lower()
        y = self._info(m, previo)
        if not (previo in ("de", "en", "con", "por", "para", "entre", "sin", "hay", "había", "hubo", "como", "muchas", "muchos", "varios",
                           "varias", "diversos", "diversas", "distintos", "distintas", "diferentes", "contra", "sobre") or
                y.personas and not (y.sust or y.adj or y.cats & FUNCION) and not {v.lema for v in m.verbos(previo)} & {"ser", "estar"}):
            return False
        numeros = [{n for _, n in x.sust} for x in (a, b, c)]
        return previo not in ("muchas", "muchos", "varios", "varias") or all(n & {"P", "N"} for n in numeros)

    def _cualidades_seguidas(self, m, t, tokens, k) -> bool:
        """«una casa grande ⟨,⟩ bonita y barata», «debemos ser responsables ⟨,⟩ respetuosos y puntuales»."""
        a, b = _CUALIDADES.get(tokens[k - 1][0]), _CUALIDADES.get(tokens[k][0])
        if not a or not b or k < 2 or a[1] == b[1]:
            return False
        r = self._hasta_la_conjuncion(t, tokens, k, lambda j: tokens[j][0] in _CUALIDADES)
        if r is None:
            return False
        r = self._saltar_grado(t, tokens, r)
        c = _CUALIDADES.get(tokens[r][0]) if r < len(tokens) else None
        tercero = {c[0]} if c else {(g, n) for g, n, _ in self._info(m, tokens[r][0]).adj} if r < len(tokens) else set()
        if not tercero or tokens[k][0] in _DE_COLOR and tokens[r][0] in _DE_COLOR or \
                not any(concuerda(*a[0], g, n) and concuerda(*b[0], g, n) for g, n in tercero) or not concuerda(*a[0], *b[0]):
            return False
        p = k - 2
        while p > 0 and (tokens[p][0].lower() in ("muy", "tan", "más", "bastante", "siempre", "súper") or
                         tokens[p][0].endswith("mente")) and self._pegados(t, tokens, p - 1, p):
            p -= 1
        if not self._pegados(t, tokens, p, p + 1):
            return False
        w = tokens[p][0].lower()
        if w in _SER_ESTAR:
            return True
        if w in _VAN_SIN_NOMBRE:
            return concuerda(*_VAN_SIN_NOMBRE[w], *a[0])
        x = self._info(m, w)
        if not x.sust or x.cats & FUNCION or tokens[p][0][:1].isupper() and p or a[1] in _FIJOS.get(w, "").split():
            return False
        return any(concuerda(g, n, *a[0]) and concuerda(g, n, *b[0]) for g, n in x.sust)

    def _acciones_seguidas(self, m, t, tokens, k) -> bool:
        """«me levanto ⟨,⟩ me baño y desayuno», «llegó ⟨,⟩ saludó y se sentó»."""
        previo = tokens[k - 2][0].lower() if k > 1 and self._pegados(t, tokens, k - 2, k - 1) else ""
        primero = tokens[k - 1][0].lower()
        if primero in _CLITICOS or primero in _CONJ:
            return False
        x = self._info(m, primero)
        if not x.personas or not (previo in _CLITICOS or not (x.sust or x.adj or x.cats & FUNCION or "ORG" in x.cats)):
            return False
        v = k                                                # el segundo verbo, quizá con su pronombre
        while v < len(tokens) - 1 and tokens[v][0].lower() in _CLITICOS and self._pegados(t, tokens, v, v + 1):
            v += 1
        y = self._info(m, tokens[v][0].lower())
        con_pronombre = v > k and tokens[k][0] in ("me", "te", "se", "nos", "le", "les")
        if not y.personas or tokens[v][0] != tokens[v][0].lower() or not con_pronombre and (
                y.sust or y.adj or y.cats & FUNCION or "ORG" in y.cats or v > k):
            return False
        comunes = {c.clave[2:6] for c in m.verbos(primero)} & {c.clave[2:6] for c in m.verbos(y.forma or "")}
        if not comunes or {c.lema for c in m.verbos(primero)} & _NO_ACCION or \
                {c.lema for c in m.verbos(primero)} & {c.lema for c in m.verbos(y.forma or "")}:
            return False
        # «Cuando llego me baño», «el que llegó se sentó»: ahí no es una lista
        q = k - 2
        while q >= 0 and self._pegados(t, tokens, q, q + 1):
            if tokens[q][0].lower() in _SUBORDINAN:
                return False
            q -= 1
        if con_pronombre:
            return any(c[2] == "1" for c in comunes) or self._sigue_la_lista(m, t, tokens, v, comunes)
        return self._sigue_la_lista(m, t, tokens, v, comunes)

    def _sigue_la_lista(self, m, t, tokens, v, comunes) -> bool:
        """Tras el segundo verbo viene «y» y otro verbo igual: «saludó y se sentó»."""
        r = v + 2
        if r >= len(tokens) or tokens[v + 1][0].lower() not in ("y", "e") or not self._pegados(t, tokens, v, v + 1) or \
                not self._pegados(t, tokens, v + 1, v + 2):
            return False
        while r < len(tokens) - 1 and tokens[r][0].lower() in _CLITICOS and self._pegados(t, tokens, r, r + 1):
            r += 1
        z = self._info(m, tokens[r][0].lower())
        return bool(comunes & {c.clave[2:6] for c in m.verbos(z.forma or "")}) and (
            r > v + 2 or not (z.sust or z.adj or z.cats & FUNCION))

    def _contado(self, m, t, tokens, i) -> int | None:
        """El final de «dos camisas blancas», «un pantalón», «3 libros»; None si no es un grupo así."""
        w = tokens[i][0].lower()
        if w not in _CUENTAN and not (w.isdigit() and len(w) < 4) or i + 1 >= len(tokens) or not self._pegados(t, tokens, i, i + 1):
            return None
        s = tokens[i + 1][0]
        x = self._info(m, s)
        if not s.islower() or not x.sust or x.cats & FUNCION or s in _TIEMPO or "ORG" in x.cats:
            return None
        plural = w.isdigit() and w != "1" or w.endswith("s") or w in ("cuatro", "cinco", "siete", "ocho", "nueve", "diez", "doce")
        validos = {(g, n) for g, n in x.sust if n in ("N", "P" if plural else "S")}
        if w in ("un", "una", "unos", "unas", "varios", "varias", "algunos", "algunas", "muchos", "muchas", "otro", "otra", "otros",
                 "otras", "medio", "media"):
            femenino = w in ("una", "media", "otra") or w.endswith("as")
            validos = {(g, n) for g, n in validos if g in ("C", "F" if femenino else "M") or w == "un" and self._tonica(s)}
        if not validos:
            return None
        fin = i + 2
        if fin < len(tokens) and self._pegados(t, tokens, fin - 1, fin) and tokens[fin][0].islower() and any(
                concuerda(g, n, h, o) for g, n in validos for h, o, _ in self._info(m, tokens[fin][0]).adj):
            fin += 1
        return fin

    def _grupos_contados(self, m, t, tokens, k) -> bool:
        """«Compré dos camisas ⟨,⟩ un pantalón y unos zapatos», «dos hijos ⟨,⟩ un niño y una niña»."""
        fin = self._contado(m, t, tokens, k)
        if fin is None or fin + 1 >= len(tokens) or tokens[fin][0].lower() not in ("y", "e") or \
                not self._pegados(t, tokens, fin - 1, fin) or not self._pegados(t, tokens, fin, fin + 1) or \
                self._contado(m, t, tokens, fin + 1) is None:
            return False
        for i in (k - 2, k - 3):
            if i >= 0 and self._contado(m, t, tokens, i) == k:
                break
        else:
            return False
        if i == 0:
            return True
        if not self._pegados(t, tokens, i - 1, i):
            return t[tokens[i - 1][2]:tokens[i][1]] == ": "
        x = self._info(m, tokens[i - 1][0].lower())
        return bool(x.personas or "I" in x.cats) and not (x.sust or x.cats & FUNCION) and not re.search(
            r"\b(?:es|son|era|eran|fue|fueron|es[ae]s?|dan?|di|dio|dimos)$", tokens[i - 1][0].lower())
