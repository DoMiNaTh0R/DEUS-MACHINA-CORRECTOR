"""
Nombres propios escritos con minúscula: «vive en argentina», «soy de monterrey», «fui con juan».

El diccionario no los ve porque casi todos existen también como palabra común («la cantante argentina»,
«jugo de granada», «un león»): aquí se decide por lo que llevan delante.

    _LUGARES       tras una preposición sin artículo solo pueden ser el lugar («en argentina»)
    _LUGARES_DUDOSOS  además son otra cosa («de chile», «de león»): necesitan una pista más
    _PERSONAS      nombres de pila que no significan nada más («juan», «ana»)
    _PERSONAS_DUDOSAS / _SOLO_CON_PARENTESCO   «maría», «rosa»: tras «con», «mi hermana»…
"""
import re
import unicodedata

from ..texto import RE_TOKEN  # noqa: F401  (los tokens llegan ya hechos con ella)


def _sin_tilde(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if c != "\u0301")


def _formas(texto: str) -> dict[str, str]:
    """{"japón": "Japón", "japon": "Japón", …} a partir de la forma buena."""
    r = {}
    for w in texto.split():
        r[w.lower()] = w
        r.setdefault(_sin_tilde(w.lower()), w)
    return r


_LUGARES = _formas("""
Argentina Bolivia Brasil Colombia Cuba Ecuador España Guatemala Haití Honduras México Nicaragua Panamá Paraguay Perú Uruguay
Venezuela Belice Canadá Alemania Austria Bélgica Bulgaria Croacia Dinamarca Escocia Eslovaquia Eslovenia Finlandia Francia
Gales Grecia Holanda Hungría Inglaterra Irlanda Islandia Italia Noruega Polonia Portugal Rumania Rusia Serbia Suecia Suiza
Turquía Ucrania Afganistán Australia China Corea Filipinas India Indonesia Irak Irán Israel Japón Líbano Malasia Nepal
Pakistán Palestina Singapur Siria Tailandia Vietnam Angola Argelia Egipto Etiopía Kenia Libia Marruecos Nigeria Senegal
Sudáfrica Túnez
África América Asia Europa Oceanía Latinoamérica Centroamérica Sudamérica Norteamérica Iberoamérica Hispanoamérica
Aguascalientes Campeche Chiapas Chihuahua Coahuila Colima Durango Guanajuato Jalisco Michoacán Morelos Nayarit Oaxaca
Puebla Querétaro Sinaloa Sonora Tabasco Tamaulipas Tlaxcala Veracruz Yucatán Zacatecas
Monterrey Guadalajara Cancún Tijuana Acapulco Toluca Cuernavaca Mérida Mexicali Saltillo Culiacán Mazatlán Hermosillo
Morelia Xalapa Tampico Pachuca Tepic Iztapalapa Ecatepec Texcoco Coyoacán Xochimilco Tehuacán Taxco Zihuatanejo Cholula
Celaya Irapuato Reynosa Uruapan
Madrid Barcelona Sevilla Bilbao Zaragoza Málaga París Londres Roma Milán Venecia Florencia Berlín Viena Praga Moscú Atenas
Lisboa Tokio Pekín Chicago Miami Houston Dallas Texas California Washington Bogotá Medellín Cali Cartagena Caracas Quito
Guayaquil Santiago Montevideo Managua Tegucigalpa Cusco Arequipa Córdoba
""")
_LUGARES_DUDOSOS = _formas("""
Chile Guerrero Hidalgo León Lima Granada Florida Valencia Torreón Ensenada Manzanillo Matamoros Jamaica Asunción
""")
# De varias palabras: {primera: [(las demás, forma buena, ¿hace falta preposición?)]}
_VARIAS: dict[str, list[tuple[tuple[str, ...], str, bool]]] = {}
for _bueno, _con_prep in (
        ("La Habana", True), ("El Salvador", True), ("San Salvador", False), ("República Dominicana", False),
        ("Nuevo León", True), ("San Luis Potosí", False), ("Quintana Roo", False), ("Baja California", True),
        ("Nueva Zelanda", False), ("Arabia Saudita", False), ("Corea del Sur", False), ("Corea del Norte", False),
        ("Ciudad Juárez", False), ("San Francisco", False), ("San Diego", False),
        ("Santo Domingo", False), ("Playa del Carmen", False), ("Puerto Vallarta", False), ("Puerto Escondido", True),
        ("Las Vegas", True), ("Nuevo México", True), ("Nuevo Laredo", False), ("San Cristóbal", False),
        ("Sri Lanka", False), ("Medio Oriente", False), ("Nueva Jersey", False), ("Nueva Orleans", False)):
    _claves = _bueno.lower().split()
    for _c in {tuple(_claves), tuple(_sin_tilde(x) for x in _claves)}:
        _VARIAS.setdefault(_c[0], []).append((_c[1:], _bueno, _con_prep))

_ANTE_LUGAR = frozenset("en de desde hacia a hasta para por sobre contra".split())
_IR = frozenset("ir viajar llegar volver regresar mudar venir volar marchar partir escapar huir emigrar llevar mandar enviar "
                "trasladar dirigir invitar".split())
_CONOCER = frozenset("visitar conocer recorrer".split())
_CAMBIAR = frozenset("convertir transformar disfrazar volver".split())
# «soy de león», «el gobernador de guerrero», «el sur de chile»
_ANTE_DE_LUGAR = frozenset("""
soy eres somos vengo vienes viene venimos vienen vine vino llegué llegó llegaron salí salió presidente presidenta capital gobierno
norte sur centro estado estados ciudad municipio república puerto costa costas selección embajada frontera gobernador gobernadora
universidad cerca lejos fuera dentro alrededores afueras originario originaria habitante habitantes gente provincia región
""".split())
_CON_CHILE = re.compile(r"verde|rojo|poblano|seco|ancho|pasilla|morita|guajillo|piquín|piquin|habanero|serrano|jalapeño|chipotle|"
                        r"molido|picante|dulce|y|con|o|en|güero|de")
_GUISO = re.compile(r"(?:bañ|cubiert|marinad|guisad|cocinad|ahogad|sumergid|remoj|empanizad|cocid|cocin|embarrad|envuelt|enchil|"
                    r"rebozad|dor|capead|nad)\w*")
# «agua de jamaica», «papel de china», «salsa de tabasco», «palo de campeche»: lo corriente es la minúscula
_COSAS = {"china": "traje trajes papel taza tazas vajilla plato platos muñeca muñecas porcelana juego", "tabasco": "salsa gotas gota poco "
          "chorrito chorro", "campeche": "palo", "roma": "jitomate tomate jitomates tomates", "holanda": "sábana sábanas camisa",
          "gales": "príncipe", "panamá": "sombrero sombreros", "corea": "enfermedad baile", "india": "caña hoja conejillo castaña",
          "chihuahua": "perro perra perrito perrita cachorro", "cuba": "vino"}
_COSAS = {k: frozenset(v.split()) for k, v in _COSAS.items()}

_PERSONAS = _formas("""
Juan Luis Pedro Ana Miguel Jorge Francisco Enrique Pablo Diego Martín Adrián Ramón Felipe Jesús Benito Teresa Luisa Samuel Germán
Pepe Paco Quique Laura Guadalupe Lupita Fernando Roberto Ricardo Eduardo Alejandro Alejandra Fernanda Gabriela Sofía Andrés Raúl
Sebastián Joaquín Agustín Nicolás Rubén Iván Héctor Gerardo Javier Sergio Mónica Beatriz Ximena Raquel Susana Inés Irene
Leticia Araceli Graciela Yolanda Lorena Adriana Daniela Karla Paola Leonel
""")
_PERSONAS_DUDOSAS = _formas("""
María José Patricia Marta Martha Verónica Juana Josefina Mariana Camila Valentina Angélica Julia Catalina Carolina Simón Víctor
César Cristina Lidia Magdalena Pamela Rebeca Óscar Mateo Rodrigo Reyna Lucía Tomás Lucas Hugo Mario Emilio Alicia Elena
Isabel Silvia Sandra Claudia Regina Renata Natalia Cecilia Liliana Miriam Esther Eva Sara Alberto Alfredo Arturo Ernesto Gustavo
Guillermo Jaime Rafael Gabriel Ignacio David Daniel Carlos Manuel Antonio Santiago Vianney Esteban
""")
_SOLO_CON_PARENTESCO = _formas("""
Rosa Carmen Rocío Rosario Dulce Blanca Clara Estela Perla Norma Aurora Mercedes Gloria Esperanza Dolores Luz Paz Sol Victoria
Margarita Azucena Violeta Socorro Consuelo Pilar Cruz Ángel Salvador Marina Diana Alba Iris Flor Lila Memo Nacho Pancho Chucho
Leo Max Bruno Marcos Máximo Justo Domingo Modesto Julio Armando Soledad Luna Paloma Celeste Abril Mar Amparo Remedios Fidel Tomas Cesar
Lucia Toño Beto Lalo Lupe Lola Chelo Chayo Kiko Rocky Firulais Pelusa
""")
_SOLO_CON_PARENTESCO.update(tomas="Tomás", cesar="César", lucia="Lucía")
for _w in ("tomas", "cesar"):                                # «con tomas falsas», «sin cesar»: sin tilde son otra cosa
    _PERSONAS_DUDOSAS.pop(_w, None)
NOMBRES_EN_MINUSCULA = frozenset(_PERSONAS) | frozenset(_PERSONAS_DUDOSAS) | frozenset(_LUGARES)
_ANTE_PERSONA = frozenset("con a para".split())
# «la calle hidalgo», «la colonia roma», «avenida reforma»
_VIAS = frozenset("calle avenida av colonia col bulevar boulevard calzada glorieta plaza".split())
_DE_CALLE = _formas("""
Juárez Madero Reforma Insurgentes Zaragoza Allende Aldama Carranza Villa Zapata Obregón Independencia Revolución Constitución Abasolo
Morelos Iturbide Cuauhtémoc Moctezuma Universidad Libertad Matamoros Escobedo Galeana Mina Rayón Bravo Victoria Ocampo Lerdo
Tacuba Polanco Narvarte Condesa Doctores Portales
""")
_PARENTESCO = frozenset("""
amigo amiga amiguito amiguita hermano hermana hermanito hermanita primo prima tío tía tio tia hijo hija hijito hijita novio novia
esposo esposa marido sobrino sobrina abuelo abuela abuelito abuelita vecino vecina compañero compañera jefe jefa maestro maestra
profesor profesora profe doctor doctora don doña señor señora señorita licenciado licenciada ingeniero ingeniera cuñado cuñada
suegro suegra padrino madrina comadre compadre nieto nieta ahijado ahijada
""".split())
_MASCOTA = frozenset("perro perra perrito perrita gato gata gatito gatita niño niña bebé".split())
_POSESIVOS = frozenset("mi tu su nuestro nuestra".split())
_SE_LLAMA = frozenset("llama llamo llamas llamaba llamará llame llamado llamada llamaban llamarlo llamarla pusieron".split())

_SER = frozenset("es soy eres era fue somos son eran ser sea seré será sería siendo sido fui".split())
_OFICIOS = frozenset("""
doctor doctora maestro maestra profesor profesora ingeniero ingeniera licenciado licenciada abogado abogada arquitecto arquitecta
enfermero enfermera contador contadora estudiante médico médica dentista policía cocinero cocinera mesero mesera chofer albañil
carpintero electricista plomero mecánico secretaria psicólogo psicóloga veterinario veterinaria periodista empresario empresaria
comerciante campesino obrero obrera soltero soltera casado casada viudo viuda católico católica cristiano cristiana judío judía
musulmán ateo atea
mexicano mexicana mexicanos mexicanas español española españoles argentino argentina argentinos colombiano colombiana colombianos
chileno chilena chilenos peruano peruana peruanos venezolano venezolana venezolanos cubano cubana cubanos ecuatoriano ecuatoriana
boliviano boliviana uruguayo uruguaya paraguayo paraguaya guatemalteco guatemalteca salvadoreño salvadoreña hondureño hondureña
nicaragüense costarricense panameño panameña dominicano dominicana puertorriqueño puertorriqueña estadounidense estadounidenses
americano americana americanos canadiense canadienses brasileño brasileña francés francesa franceses inglés inglesa ingleses alemán
alemana alemanes italiano italiana italianos portugués portuguesa chino chinos japonés japonesa japoneses coreano coreana ruso rusa
""".split())


class ReglasNombresPropios:
    """Parte de ReglasContexto."""

    def _nombres_en_minuscula(self, t, tokens, agregar):
        m = self._morfo_disponible()
        if m is None or len(tokens) < 2:
            return
        bajos = [x[0].lower() for x in tokens]
        lugares: set[int] = set()                            # índices donde acaba un lugar reconocido
        personas: set[int] = set()
        for i, p in enumerate(bajos):
            w = tokens[i][0]
            if p in _VARIAS and self._lugar_de_varias(t, tokens, bajos, i, lugares, agregar):
                continue
            if i == 0:
                continue
            if bajos[i - 1] in _VIAS and w.islower() and self._seguidas(t, tokens, i - 1, i):
                bien = _DE_CALLE.get(p) or _LUGARES.get(p) or _LUGARES_DUDOSOS.get(p) or _PERSONAS.get(p)
                if bien and not (i + 1 < len(bajos) and self._seguidas(t, tokens, i, i + 1) and self._info(m, bajos[i + 1]).adj):
                    self._con_mayuscula(tokens[i], bien, agregar)
                    continue
            bien = _LUGARES.get(p) or _LUGARES_DUDOSOS.get(p)
            if bien and self._es_el_lugar(m, t, tokens, bajos, i, p in _LUGARES, lugares):
                lugares.add(i)
                if w.islower():
                    self._con_mayuscula(tokens[i], bien, agregar)
                continue
            bien = _PERSONAS.get(p) or _PERSONAS_DUDOSAS.get(p) or _SOLO_CON_PARENTESCO.get(p)
            if bien and self._es_la_persona(t, tokens, bajos, i, personas):
                personas.add(i)
                if w.islower():
                    self._con_mayuscula(tokens[i], bien, agregar)
                continue
            if p in _OFICIOS and w[:1].isupper() and w[1:].islower() and bajos[i - 1] in _SER and \
                    t[tokens[i - 1][2]:tokens[i][1]] == " " and not re.match(
                        r" (?:[A-ZÁÉÍÓÚÑ]|(?:en|de|del|de la|de los|y|e) [A-ZÁÉÍÓÚÑ])", t[tokens[i][2]:tokens[i][2] + 12]):
                agregar(tokens[i][1], tokens[i][2], "ortografia", f"Va con minúscula: «{p}».", "CTX_MAYUSCULA_INDEBIDA", [p],
                        "Mayúsculas")

    @staticmethod
    def _con_mayuscula(token, bien, agregar):
        agregar(token[1], token[2], "ortografia", f"Es un nombre propio: lleva mayúscula, «{bien}».", "CTX_NOMBRE_PROPIO", [bien],
                "Mayúsculas")

    # ------------------------------------------------------------------ lugares
    def _lugar_de_varias(self, t, tokens, bajos, i, lugares, agregar) -> bool:
        for resto, bien, con_prep in _VARIAS[bajos[i]]:
            j = i + len(resto)
            if tuple(bajos[i + 1:j + 1]) != resto or not self._seguidas(t, tokens, i, j):
                continue
            previo = bajos[i - 1] if i and self._seguidas(t, tokens, i - 1, i) else ""
            if con_prep and previo not in _ANTE_LUGAR and not self._sigue_lista(t, tokens, bajos, i, lugares):
                continue
            if resto == ("salvador",) and i > 1 and re.match(r"cre|conf|fe\b|esper", bajos[i - 2]):
                continue                                     # «creen en el salvador»
            if bien == "Las Vegas" and j + 1 < len(bajos) and bajos[j + 1] in ("de", "del", "altas", "bajas"):
                continue                                     # «en las vegas del río»
            if not all(x[:1].isupper() for x, _, _ in tokens[i:j + 1] if x.lower() not in ("de", "del", "la", "el", "las")):
                agregar(tokens[i][1], tokens[j][2], "ortografia", f"Es un nombre propio: lleva mayúscula, «{bien}».",
                        "CTX_NOMBRE_PROPIO", [bien], "Mayúsculas")
            lugares.add(j)
            return True
        return False

    @staticmethod
    def _sigue_lista(t, tokens, bajos, i, vistos) -> bool:
        """«en argentina, chile y perú»: el anterior de la lista ya era un nombre."""
        if i and i - 1 in vistos and t[tokens[i - 1][2]:tokens[i][1]] == ", ":
            return True
        return i > 1 and bajos[i - 1] in ("y", "e", "o", "u", "ni") and i - 2 in vistos

    def _es_el_lugar(self, m, t, tokens, bajos, i, claro, lugares) -> bool:
        if self._sigue_lista(t, tokens, bajos, i, lugares):
            return True
        if not self._seguidas(t, tokens, i - 1, i):
            return False
        p, previo = bajos[i], bajos[i - 1]
        antes = bajos[i - 2] if i > 1 and self._seguidas(t, tokens, i - 2, i - 1) else ""
        sigue = bajos[i + 1] if i + 1 < len(bajos) and self._seguidas(t, tokens, i, i + 1) else ""
        lemas = self._lemas_verbales(m, antes).keys() if antes else ()
        if previo not in _ANTE_LUGAR:
            return claro and bool(self._lemas_verbales(m, previo).keys() & _CONOCER) and not m.verbos(p)
        if antes in _COSAS.get(p, ()):
            return False
        if claro:
            return not (previo == "de" and p in ("china", "india") and tokens[i][0].islower() and antes in ("tinta", "piedra"))
        if previo == "en":
            if lemas and lemas & _CAMBIAR or _GUISO.fullmatch(antes) or p in ("chile", "lima", "granada") and \
                    _CON_CHILE.fullmatch(sigue):
                return False                                 # «se convirtió en león», «carne en chile verde»
            return True
        if previo in ("desde", "hacia"):
            return True
        if previo == "a":
            return bool(lemas & _IR) if lemas else False
        return previo == "de" and antes in _ANTE_DE_LUGAR

    # ------------------------------------------------------------------ personas
    def _es_la_persona(self, t, tokens, bajos, i, personas) -> bool:
        p, previo = bajos[i], bajos[i - 1]
        if self._sigue_lista(t, tokens, bajos, i, personas) and p not in _SOLO_CON_PARENTESCO:
            return True
        if not self._seguidas(t, tokens, i - 1, i):
            return False
        sigue = bajos[i + 1] if i + 1 < len(bajos) and self._seguidas(t, tokens, i, i + 1) else ""
        antes = bajos[i - 2] if i > 1 and self._seguidas(t, tokens, i - 2, i - 1) else ""
        if p == "martín" and sigue == "pescador":
            return False
        if previo in _SE_LLAMA or antes in ("nombre",) and previo == "es":     # «la planta se llama rosa»
            return p not in _SOLO_CON_PARENTESCO or any(
                x in ("me", "te", "ella", "él", "niña", "niño") or x in _PARENTESCO or x in _MASCOTA for x in bajos[:i])
        if previo in _PARENTESCO or previo in _MASCOTA and antes in _POSESIVOS:
            return not (p in _SOLO_CON_PARENTESCO and sigue in ("y", "e", "pero"))      # «su hija dulce y tierna»
        if p in _PERSONAS:
            return previo not in ("un", "una", "unos", "unas", "los", "las", "cada", "otro", "otra")
        return p in _PERSONAS_DUDOSAS and previo in _ANTE_PERSONA
