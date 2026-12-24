"""
Comas que se deciden con el léxico:

- Vocativo: «Hola Juan» → «Hola, Juan»; «¿Puedes venir Ana?» → «venir, Ana»; «Mamá quiero ir».
- Enumeración a la que le falta la primera coma: «perros gatos y ratones», «comer beber y dormir».
- Coma entre el sujeto y su verbo: «El presidente del club, contestó que no».

Como en las demás reglas, solo se marca lo que no se puede leer de otra forma: «¿Te gusta Ana?» o
«¿Conoces a tu primo Luis?» no llevan coma.
"""
import re

from .listas import ReglasListas
from .palabras_extra import NOMBRES_DE_PILA, NOMBRES_DE_PILA_EXTRANJEROS
from .sintagma import _APOSICIONES, FUNCION, PREPOSICIONES, concuerda


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


_SIN_TILDE = str.maketrans("áéíóú", "aeiou")
_PILA = NOMBRES_DE_PILA | NOMBRES_DE_PILA_EXTRANJEROS
# Nombres de pila que también son lugares, obras o palabras corrientes
_PILA_AMBIGUOS = _conjunto("""
Santiago Sofía Florencia Valencia Victoria Asunción Rosario Concepción Carolina Virginia Georgia Israel Lourdes Fátima
Guadalupe América África Salvador León Abril Rosa Luz Flor Paz Clara Perla Pilar Mercedes Dolores Violeta Margarita
Gloria Domingo Esperanza Blanca Alma Consuelo Marina Ángel Ángeles Regina Constanza Montserrat Aurora Iris Jazmín
Esmeralda Celeste Benito Julio Augusto Marco Paloma Rocío Trinidad Will Mark Grace Rose Jordan Sydney Paris Amalia
""")
# Se usan para llamar a alguien sin decir su nombre
_VOCATIVOS = _conjunto("""
amigo amiga amigos amigas mamá papá mami papi abuela abuelo abuelita abuelito hijo hija hijos señor señora señorita
señores señoras doctor doctora profesor profesora profe maestro maestra licenciado licenciada ingeniero ingeniera
joven jóvenes jefe jefa compañero compañera compañeros compañeras chicos chicas muchachos muchachas hermano hermana
hermanos tío tía primo prima compadre comadre vecino vecina colega colegas güey wey cariño mijo mija compa familia
caballero damas capitán padre
""")
_VOCATIVOS_SINGULAR = _conjunto("""
amigo amiga mamá papá mami papi abuela abuelo abuelita abuelito hijo hija señor señora señorita doctor doctora
profesor profesora profe maestro maestra licenciado licenciada ingeniero ingeniera jefe jefa hermano hermana compadre
comadre
""")
# De estos no se puede decir «la empresa hija» o «el país vecino»: detrás de un sustantivo, llaman
_SOLO_VOCATIVOS = _conjunto("""
mamá papá mami papi abuelita abuelito profe profesor profesora doctor doctora señor señora señorita señores señoras
licenciado licenciada ingeniero ingeniera chicos chicas muchachos muchachas güey wey mijo mija cariño colegas
""")
_TITULOS = _conjunto("""
señor señora señorita doctor doctora profesor profesora maestro maestra licenciado licenciada ingeniero ingeniera tío
tía don doña capitán padre
""")
_SALUDOS = [tuple(s.split()) for s in (
    "hola", "adiós", "gracias", "felicidades", "perdón", "disculpa", "disculpe", "oye", "oiga", "buenos días",
    "buenas tardes", "buenas noches", "buen día", "muchas gracias", "mil gracias", "muchísimas gracias",
    "feliz cumpleaños", "feliz navidad", "feliz día", "feliz año", "feliz año nuevo", "hasta luego", "hasta mañana",
    "hasta pronto", "hasta la próxima", "muchas felicidades", "bienvenido", "bienvenida", "bienvenidos", "qué tal",
    "por favor", "claro que sí", "sí", "no", "ándale", "hey", "ey", "querido lector")]
_SALUDOS.sort(key=len, reverse=True)
_FORMULAS = _conjunto("hola gracias perdón disculpa disculpe disculpen adiós perdone oye oiga oigan")
_ANTE_PREGUNTA = _conjunto("oye oiga oigan bueno perdón disculpa disculpe disculpen hola mira mire entonces")
_IMPERSONALES = _conjunto("""
necesario importante mejor posible imposible probable improbable verdad cierto hora bueno malo raro extraño increíble
fácil difícil normal lógico preciso preferible conveniente obvio evidente
""")
_IMPERATIVOS = _conjunto("ten ven haz pon sal vete ponte dime dame oye")
_PRONOMBRES = _conjunto("yo tú ella ellos ellas nosotros nosotras usted ustedes eso")
_SEGUNDA = _conjunto("te ti tú contigo tuyo tuya usted ustedes vos os vosotros vosotras")
_NOMBRAR = _conjunto("ser llamar apellidar parecer conocer decir nombrar visitar ver leer")
_PARENTESCO = _conjunto("""
hermano hermana hermanito hermanita amigo amiga primo prima tío tía hijo hija padre madre papá mamá abuelo abuela esposo
esposa marido mujer novio novia cuñado cuñada suegro suegra sobrino sobrina nieto nieta vecino vecina compañero
compañera colega jefe jefa profesor profesora maestro maestra doctor doctora señor señora señorita don doña san santa
santo rey reina príncipe princesa presidente presidenta papa padre fray sor perro perra gato gata niño niña chico
chica hombre mujer joven actor actriz cantante escritor escritora poeta pintor pintora músico general capitán coronel
detective agente inspector ingeniero ingeniera licenciado licenciada tal
""")
# Sustantivos a los que otro sustantivo pone nombre: «la palabra amor», «el color sangre»
_NOMBRAN = _conjunto("""
palabra palabras término términos nombre nombres letra número color colores tono estilo tipo tipos marca grupo equipo
sistema proyecto operación caso clase modelo tema categoría opción signo código plan modo efecto factor sector área
zona nivel fase punto línea serie página capítulo sección vitamina programa concepto título lema revista periódico
canción película libro obra relación binomio dúo formato talla forma señor señora juego año años siglo parte
jóvenes amigos amigas compañeros compañeras colegas ciudadanos ciudadanas expertos hermanos hermanas cosa cosas
pez peces tiburón tiburones rana ranas mesa sillón coche ciudad ciudades país países
mitad resto vez veces lado hora horas día días hoy ayer mañana medio base heavy hard soft black pop punk folk
blues jazz rock indie glam dance house trash fútbol balón
""")
_TEMPORALES = _conjunto("""
lunes martes miércoles jueves viernes sábado sábados domingo domingos mañana tarde noche semana mes año años día días
vez veces hora horas momento minutos segundos siglo década época temporada invierno verano otoño primavera
""")
_SERIES = [                                                  # listas de palabras que también son otra cosa
    _conjunto("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"),
    _conjunto("lunes martes miércoles jueves viernes sábado domingo sábados domingos"),
    _conjunto("español inglés francés alemán italiano portugués chino japonés ruso árabe latín griego náhuatl maya "
              "catalán gallego euskera coreano hebreo holandés polaco sueco"),
    _conjunto("rojo azul verde amarillo negro blanco gris rosa morado naranja café dorado plateado violeta marrón"),
    _conjunto("dos tres cuatro cinco seis siete ocho nueve diez once doce"),
]
_ABSTRACTOS = ("dad", "tad", "ción", "sión", "ez", "eza", "cia", "ura", "ismo", "miento", "tud")
_CONECTORES = {("no", "obstante"), ("sin", "embargo"), ("por", "tanto"), ("por", "lo", "tanto"), ("en", "cambio"),
               ("por", "otra", "parte"), ("por", "otro", "lado"), ("de", "hecho"), ("en", "realidad"), ("asimismo",),
               ("por", "ejemplo"), ("además",), ("por", "último"), ("al", "final"), ("por", "eso")}
# Verbos que llevan otro infinitivo detrás: «hacer reír y llorar» no es una lista
_LLEVAN_INFINITIVO = _conjunto("""
hacer dejar poder querer deber soler ver oír saber ir venir volver mandar necesitar intentar lograr conseguir pensar
preferir esperar decidir prometer evitar permitir parecer sentir escuchar mirar procurar desear buscar tratar haber
resultar ordenar pedir aprender empezar comenzar acabar terminar poner echar estar ser
""")
_COPULAS = _conjunto("ser estar parecer")
# «El problema, dice, es otro»: verbos que también van en un inciso
# Quien no puede ser una aclaración de la cosa que se nombró antes: «Con regocijo, el primer ministro, …»
_PERSONAS = _conjunto("""
ministro ministra presidente presidenta director directora secretario secretaria consejero consejera portavoz jefe jefa delegado
delegada alcalde alcaldesa gobernador gobernadora diputado diputada senador senadora rey reina príncipe princesa papa obispo juez
jueza árbitro colegiado entrenador entrenadora técnico jugador jugadora piloto abogado abogada médico médica doctor doctora
maestro maestra profesor profesora alumno alumna estudiante niño niña hombre mujer señor señora hijo hija hermano hermana padre
madre abuelo abuela esposo esposa policía conductor chofer gerente dueño dueña vecino vecina escritor escritora autor autora
cantante actor actriz candidato candidata líder detenido acusado paciente cliente
""")
_ABREN_COMPLEMENTO = _conjunto("en con por para según durante ante tras desde hasta bajo mediante sobre sin a al de entre")
_DECIR = _conjunto("""
decir afirmar asegurar explicar añadir señalar pensar creer parecer opinar comentar indicar declarar recordar insistir
agregar contar saber entender considerar confesar advertir subrayar precisar reconocer admitir sostener responder
contestar preguntar exclamar gritar murmurar suponer imaginar ver haber hacer cabe caber decirse repetir concluir
apuntar destacar recalcar matizar aclarar argumentar apostillar resumir sentenciar proseguir continuar escribir
""")
_VERBOS_CLAROS = _conjunto("""
es son era eran fue fueron será serán sería serían está están estaba estaban estuvo estuvieron ha han había habían
tiene tienen tenía tenían tuvo tuvieron hizo hicieron puede pueden podía podían pudo pudieron debe deben va van iba
iban dio dieron quiere quieren quería sea sean
""")
_RE_ENCLITICO = re.compile(r"(.{2,}?)(?:(?:me|te|nos|se)(?:lo|la|los|las|le|les)?|lo|la|los|las|le|les)$")
_RE_LIMITE = re.compile(r"[.;:¿¡!?…()«»“”\"]")


# «Es español nativo y…», «fue primer actor y director»: el segundo adjetivo precisa al primero
_NO_LISTA = _conjunto("""
español española mexicano mexicana inglés inglesa francés francesa alemán alemana italiano italiana primero primer
mejor peor mayor menor mismo misma propio propia único única todo toda solo sola igual otro otra hijo hija
""")


class ReglasComas(ReglasListas):
    _PILA_CLARA = _PILA - _PILA_AMBIGUOS
    """Se mezcla con ReglasContexto (usa _info, _pegados y _sujeto de las reglas de concordancia)."""

    def _comas_lexico(self, t, tokens, agregar):
        m = self._morfo_disponible()
        if m is None or len(tokens) < 2:
            return
        self._vocativo(m, t, tokens, agregar)
        self._enumeracion(m, t, tokens, agregar)
        self._coma_sujeto(m, t, tokens, agregar)

    # ------------------------------------------------------------------
    # Vocativo
    # ------------------------------------------------------------------
    @staticmethod
    def _coma_tras(t, tokens, k, mensaje, agregar):
        w, a, b = tokens[k]
        agregar(a, b, "puntuacion", mensaje, "CTX_COMA_VOCATIVO", [w + ","], "Comas")

    def _llama_a(self, m, tokens, k) -> bool:
        """¿El token k es un nombre de pila o una palabra con la que se llama a alguien?"""
        w = tokens[k][0]
        if w in _PILA:
            return True
        return w.lower() in _VOCATIVOS and (w.islower() or k == 0 or w[1:].islower())

    def _imperativo(self, m, w: str) -> bool:
        """«dime», «déjame», «ayúdennos», «ten»… (no «parte», «clase»)."""
        if w in _IMPERATIVOS:
            return True
        r = _RE_ENCLITICO.match(w)
        if not r or m.sustantivo(w) or m.adjetivo(w):
            return False
        return any(v.clave[2] == "M" for v in m.verbos(r.group(1).translate(_SIN_TILDE)))

    def _vocativo(self, m, t, tokens, agregar):
        bajos = [w.lower() for w, _, _ in tokens]
        if self._vocativo_inicial(m, t, tokens, bajos, agregar):
            return
        for k in range(1, len(tokens)):
            if self._llama_a(m, tokens, k) and self._pegados(t, tokens, k - 1, k) and \
                    (tokens[k][0] in _PILA or tokens[k][0].islower()) and \
                    re.match(r"\s*(?:[.!?…,]|$)", t[tokens[k][2]:tokens[k][2] + 3]) and \
                    self._vocativo_final(m, t, tokens, bajos, k):
                self._coma_tras(t, tokens, k - 1, f"Le hablas a «{tokens[k][0]}»: su nombre se separa con coma.",
                                agregar)
                return

    def _vocativo_inicial(self, m, t, tokens, bajos, agregar) -> bool:
        n = len(tokens)
        antes = t[max(0, tokens[0][1] - 3):tokens[0][1]]
        if antes.rstrip()[-1:] in tuple(",;:—–-("):
            return False
        # «Hola Juan», «Buenas tardes doctora»
        for saludo in _SALUDOS:
            k = len(saludo)
            if tuple(bajos[:k]) != saludo or k >= n:
                continue
            if any(not self._pegados(t, tokens, q, q + 1) for q in range(k)):
                break
            w = tokens[k][0]
            if saludo in (("sí",), ("no",)) and (w.lower() not in _VOCATIVOS_SINGULAR or not re.match(
                    r"\s*[.,!?…]|\s*$", t[tokens[k][2]:tokens[k][2] + 3])):
                break
            if self._llama_a(m, tokens, k) and not (w.lower() == "padre" or w == "Dios"):
                sigue = bajos[k + 1] if k + 1 < n and self._pegados(t, tokens, k, k + 1) else ""
                if sigue in ("de", "del", "que") and w.islower():
                    break                                    # «Hola señores del jurado» sí, pero dudoso
                self._coma_tras(t, tokens, k - 1, f"Le hablas a «{w}»: se separa con coma.", agregar)
                return True
            break
        # «Hola soy Ana», «Perdón no puedo ir»
        if bajos[0] in _FORMULAS and self._pegados(t, tokens, 0, 1):
            k = 1
            while k < n - 1 and (bajos[k] in ("no", "me", "te", "se", "nos", "le", "les", "ya", "yo", "lo")) and \
                    self._pegados(t, tokens, k, k + 1):
                k += 1
            x = self._info(m, tokens[k][0])
            claro = bajos[0] == "hola" and tokens[1][0].islower() and bajos[1] not in (
                "a", "y", "de", "en", "con", "para", "por", "hola", "que") or x.personas and not x.sust and not x.adj and not x.cats & FUNCION and "ORG" not in x.cats or \
                bajos[1] == "pero" or bajos[:2] == ["adiós", "que"]
            if (claro and tokens[1][0].islower() or bajos[1] in ("buenas", "buenos", "buen") and bajos[0] == "hola") and \
                    not (bajos[0].startswith("disculp") and claro and bajos[1] != "no" and k == 1):
                self._coma_tras(t, tokens, 0, f"Después de «{bajos[0]}» va una coma.", agregar)
                return True
            return False
        u = 0                                                # último token del vocativo: «Señor Pérez»
        while bajos[0] in _TITULOS and u + 2 < n and tokens[u + 1][0][:1].isupper() and tokens[u + 1][0][1:].islower() and \
                self._pegados(t, tokens, u, u + 1):
            u += 1
        if u:
            tokens, bajos, n = tokens[u:], bajos[u:], n - u
        hueco = t[tokens[0][2]:tokens[1][1]]
        w = tokens[0][0]
        if hueco.strip() in ("¿", "¡") and hueco[:1] == " ":
            if u or self._llama_a(m, tokens, 0) or bajos[0] in _ANTE_PREGUNTA:
                self._coma_tras(t, tokens, 0, f"Después de «{w}» va una coma antes de la pregunta o la exclamación.",
                                agregar)
                return True
            return False
        if hueco != " " or not (u or w in _PILA and w not in _PILA_AMBIGUOS or bajos[0] in _VOCATIVOS_SINGULAR):
            return False
        lexico = self._info(m, bajos[0])
        if w in _PILA and (lexico.adj or lexico.personas):
            return False                                     # «Linda yo», «Clara…»
        siguiente = 2 if bajos[1] == "no" and n > 4 else 1
        impersonal = n > siguiente + 2 and bajos[siguiente] in ("es", "será", "era") and \
            bajos[siguiente + 1] in _IMPERSONALES and (bajos[siguiente + 2] == "que" or self.es_infinitivo(bajos[siguiente + 2]))
        grupo = bajos[0] in _VOCATIVOS_SINGULAR and bajos[1] in self._DETERMINANTES and \
            self._grupo_con_det(m, t, tokens, 1)             # «Mamá la comida está lista»
        if bajos[1] in _PRONOMBRES and n > 2 or impersonal or grupo and grupo[0] < n and \
                self._info(m, tokens[grupo[0]][0]).tercera and not self._info(m, tokens[grupo[0]][0]).sust:
            self._coma_tras(t, tokens, 0, f"Le hablas a «{w}»: su nombre se separa con coma.", agregar)
            return True
        # «Tom quiero que me escuches», «Mamá mira», «Señor dame fuerza»: el verbo no es de tercera
        for k in range(1, min(n, 7)):
            p = bajos[k]
            if not self._pegados(t, tokens, k - 1, k) or p in ("y", "e", "o", "ni", "que", "como", "u"):
                return False
            x = self._info(m, tokens[k][0])
            verbal = k > 1 and bajos[k - 1] in ("me", "te", "nos", "le", "les", "no")
            if self._imperativo(m, p) and k <= 2 or x.personas and (verbal or not x.sust and not x.adj) and \
                    not x.cats & FUNCION and "ORG" not in x.cats and all(per in "12" for per, _ in x.personas):
                self._coma_tras(t, tokens, 0, f"Le hablas a «{w}»: se separa con coma.", agregar)
                return True
            if x.personas and not (x.sust or x.adj or x.cats & FUNCION):
                return False
            if p in PREPOSICIONES and k == 1:
                return False                                 # «Señor de los cielos…»
        return False

    def _vocativo_final(self, m, t, tokens, bajos, k) -> bool:
        """«¿Crees que puedas hacer eso Tom?»: se habla de «tú» y el nombre no es de la oración."""
        ini = k                                              # principio de la cláusula
        while ini > 0 and not _RE_LIMITE.search(t[tokens[ini - 1][2]:tokens[ini][1]]):
            ini -= 1
        if k - ini < 2:
            return False
        w, previa = tokens[k][0], bajos[k - 1]
        x = self._info(m, previa)
        if previa in PREPOSICIONES or x.cats & (FUNCION - {"OPP", "OPD", "OPI", "OPX"}) or \
                tokens[k - 1][0][:1].isupper() or previa in ("un", "una", "el", "la", "los", "las", "mi", "tu", "su", "otro",
                                                             "este", "ese", "aquel", "otra", "esta", "esa", "como"):
            return False
        if x.personas and not (x.sust or x.adj):
            if any(per == "3" for per, _ in x.personas) or w in _PILA_AMBIGUOS or \
                    w.islower() and not (k >= 2 and bajos[k - 2] == "te") or \
                    any(v.lema in _NOMBRAR for v in m.verbos(previa)):
                return False                                 # «¿Te gusta Ana?», «¿Eres Tom?», «¿Tienes hijos?»
        elif (w in _PILA_AMBIGUOS or w.islower() and w not in _SOLO_VOCATIVOS) and (
                x.cats & {"I", "G"} or "OPP" not in x.cats and x.sust):
            return False                                     # «visitar Santiago», «un país vecino»
        if x.sust and (previa in _PARENTESCO or k >= 2 and bajos[k - 2] in _PARENTESCO):
            return False                                     # «a tu hermano Tom», «el príncipe consorte Alberto»
        if w.islower() and (x.adj or previa in self._DETERMINANTES or previa in ("mis", "tus", "sus")):
            return False                                     # «el nuevo jefe», «buenos amigos»
        if x.sust and k >= 2 and bajos[k - 2] in ("mi", "tu", "su", "mis", "tus", "sus", "al", "del", "nuestro", "nuestra",
                                                  "un", "una") and re.search(r"[oa]r?$|ista$|nte$", previa) and \
                any(g == "C" for g, _ in x.sust):
            return False                                     # «tu dentista Tom»
        dentro = range(ini, k)
        segunda = bajos[ini] in _FORMULAS or any(bajos[q] in _SEGUNDA or bajos[q] in ("tu", "tus") or
                      (y := self._info(m, tokens[q][0])).personas and not y.sust and not y.adj and
                      not y.cats & FUNCION and all(per == "2" for per, _ in y.personas) or
                      self._imperativo(m, bajos[q]) or
                      re.search(r"[aeií]rte(?:l[oae]s?)?$", bajos[q]) and self.es_infinitivo(bajos[q]) for q in dentro)
        return segunda

    # ------------------------------------------------------------------
    # Enumeraciones
    # ------------------------------------------------------------------
    def _nombre_en_lista(self, m, tokens, k):
        """Las lecturas del token k si es un sustantivo sin otra lectura que estorbe."""
        w = tokens[k][0]
        if not w.isalpha() or not w.islower() or len(w) < 3 or w in self._NUMEROS_LISTA:
            return None
        x = self._info(m, w)
        if not m.conocida(w) or not x.sust or x.adj or x.participio or x.cats & FUNCION or "ORG" in x.cats or \
                "D" in x.cats or "I" in x.cats or "OI" in x.cats or any(per != "2" for per, _ in x.personas):
            return None
        return x.sust

    def _enumeracion(self, m, t, tokens, agregar):
        for k in range(1, len(tokens) - 2):
            if not self._pegados(t, tokens, k - 1, k):
                continue
            if self._lista_de_nombres(m, t, tokens, k) or self._lista_de_infinitivos(m, t, tokens, k) or \
                    self._lista_de_adjetivos(m, t, tokens, k) or self._lista_de_verbos(m, t, tokens, k) or \
                    self._lista_con_articulos(m, t, tokens, k) or self._lista_cotidiana(m, t, tokens, k):
                w, a, b = tokens[k - 1]
                agregar(a, b, "puntuacion", f"En una enumeración, «{w}» y «{tokens[k][0]}» se separan con coma.",
                        "CTX_COMA_ENUMERACION", [w + ","], "Comas")

    @staticmethod
    def _serie(t, tokens, k) -> bool:
        """«marzo ⟨,⟩ abril y mayo», «inglés ⟨,⟩ francés y chino»."""
        if k + 2 >= len(tokens) or tokens[k + 1][0].lower() not in ("y", "e", "o") or \
                t[tokens[k][2]:tokens[k + 2][1]] not in (" y ", " e ", " o "):
            return False
        return any(all(tokens[q][0] in serie for q in (k - 1, k, k + 2)) for serie in _SERIES)

    def _lista_de_nombres(self, m, t, tokens, k) -> bool:
        """«formas ⟨,⟩ colores y tamaños», «perlas ⟨,⟩ collares, anillos y gemas»."""
        if self._serie(t, tokens, k):
            return True
        segundo = self._nombre_en_lista(m, tokens, k)
        if not segundo or tokens[k][0] in _APOSICIONES or tokens[k][0] in _NOMBRAN:
            return False
        # Lo de delante: un sustantivo, quizá con su adjetivo («glóbulos rojos»)
        p = k - 1
        primero = self._nombre_en_lista(m, tokens, p)
        if not primero:
            y = self._info(m, tokens[p][0])
            if p < 1 or not y.adj or not tokens[p][0].islower() or \
                    not self._pegados(t, tokens, p - 1, p):
                return False
            primero = self._nombre_en_lista(m, tokens, p - 1)
            if not primero or not any(concuerda(g, n, ga, na) for g, n in primero for ga, na, _ in y.adj) or \
                    any(concuerda(g, n, ga, na) for g, n in segundo for ga, na, _ in y.adj):
                return False                                 # «con buenas maneras»: el adjetivo puede ir con el 2.º
            p -= 1
        if tokens[p][0] in _NOMBRAN or tokens[p][0] in _TEMPORALES and tokens[k][0] not in _TEMPORALES:
            return False
        numero = {n for _, n in primero}
        previo = tokens[p - 1][0].lower() if p and self._pegados(t, tokens, p - 1, p) else ""
        if numero == {"S"} and previo == "de" and p > 1:     # «doblones de oro ⟨,⟩ perlas y gemas»
            numero |= {n for _, n in self._info(m, tokens[p - 2][0]).sust}
        if previo not in self._DETERMINANTES:
            numero = {"S", "P", "N"}                         # sin artículo: «con tierra ⟨,⟩ piedras y lodo»
        if numero & {"S"} and previo in self._DETERMINANTES and not (
                tokens[p][0].endswith(_ABSTRACTOS) and tokens[k][0].endswith(_ABSTRACTOS)):
            return False                                     # «el coche patrulla y agentes»
        # Lo de detrás: «y» + sustantivo, u otra coma
        q = k + 1
        while q < len(tokens) and self._pegados(t, tokens, q - 1, q) and tokens[q][0].islower() and \
                any(concuerda(g, n, ga, na) for g, n in segundo for ga, na, _ in self._info(m, tokens[q][0]).adj):
            q += 1
        if q >= len(tokens) - 1:
            return False
        hueco = t[tokens[q - 1][2]:tokens[q][1]]
        if hueco == ", ":
            tercero = self._nombre_en_lista(m, tokens, q)
            if not tercero or not numero & {n for _, n in tercero}:
                return False
            final = t[tokens[q][2]:tokens[q + 1][1]] if q + 1 < len(tokens) else ""
            return final == ", " or final == " " and tokens[q + 1][0].lower() in ("y", "e", "o")
        if hueco != " " or tokens[q][0].lower() not in ("y", "e", "o") or not self._pegados(t, tokens, q, q + 1):
            return False
        tercero = self._nombre_en_lista(m, tokens, q + 1)
        if not tercero:
            return False
        return bool(numero & {n for _, n in segundo}) and bool(numero & {n for _, n in tercero})

    def _lista_con_articulos(self, m, t, tokens, k) -> bool:
        """«explicó la suma ⟨,⟩ la resta y la multiplicación», «el perro ⟨,⟩ el gato y el ratón»."""
        det = self._DETERMINANTES
        if tokens[k][0] not in det or tokens[k][0] in ("al", "del"):
            return False
        # El segundo grupo y, tras la «y», el tercero
        r = self._grupo_con_det(m, t, tokens, k)
        if not r or r[0] + 2 >= len(tokens) or tokens[r[0]][0].lower() not in ("y", "e") or \
                not self._pegados(t, tokens, r[0] - 1, r[0]) or not self._pegados(t, tokens, r[0], r[0] + 1) or \
                not self._grupo_con_det(m, t, tokens, r[0] + 1):
            return False
        # El primero: determinante + sustantivo (+ adjetivo), justo antes
        for i in range(k - 2, max(-1, k - 5), -1):
            if tokens[i][0].lower() in det:
                break
        else:
            return False
        s = self._grupo_con_det(m, t, tokens, i) if tokens[i][0].lower() not in ("al", "del") else None
        if not s or s[0] != k or s[3].lower() in self._TEMPORALES or r[3].lower() in self._TEMPORALES or \
                det[tokens[i][0].lower()][0] != det[tokens[k][0].lower()][0]:
            return False
        if i == 0:
            return True
        x = self._info(m, tokens[i - 1][0])
        return self._pegados(t, tokens, i - 1, i) and bool(x.personas or "I" in x.cats) and not x.sust and \
            not x.cats & FUNCION and tokens[i - 1][0].lower() not in PREPOSICIONES

    def _lista_de_infinitivos(self, m, t, tokens, k) -> bool:
        """«comer ⟨,⟩ beber y dormir», «reciclarla ⟨,⟩ guardarla y volverla a calentar»."""
        if k + 2 >= len(tokens) or tokens[k + 1][0].lower() not in ("y", "e", "o") or \
                not self._pegados(t, tokens, k, k + 1) or not self._pegados(t, tokens, k + 1, k + 2):
            return False
        tres = [tokens[q][0].lower() for q in (k - 1, k, k + 2)]
        if not all(self.es_infinitivo(w) and not m.sustantivo(w) for w in tres):
            return False
        return not self._lemas_verbales(m, tres[0]).keys() & _LLEVAN_INFINITIVO and \
            not any(tres[0].startswith(v) for v in ("hacer", "dejar", "ver", "oír"))

    def _lista_de_verbos(self, m, t, tokens, k) -> bool:
        """«La flor vive ⟨,⟩ ama y habla»: tres verbos con la misma persona y el mismo tiempo."""
        if k + 2 >= len(tokens) or tokens[k + 1][0].lower() not in ("y", "e", "o") or \
                not self._pegados(t, tokens, k, k + 1) or not self._pegados(t, tokens, k + 1, k + 2):
            return False
        tres = [self._info(m, tokens[q][0]) for q in (k - 1, k, k + 2)]
        claros = [bool(x.personas) and not (x.sust or x.adj or x.cats & FUNCION or "ORG" in x.cats) for x in tres]
        if not claros[0] or not claros[1]:
            return False
        claves = [{v.clave[2:6] for v in m.verbos(x.forma or "")} for x in tres]
        return bool(claves[0] & claves[1] & claves[2]) and not any(
            v.lema in ("haber", "ser", "parecer", "poder") for v in m.verbos(tres[0].forma))

    def _lista_de_adjetivos(self, m, t, tokens, k) -> bool:
        """«era alto ⟨,⟩ delgado y serio»: tras «ser», «estar» o «parecer»."""
        if k < 2 or k + 2 >= len(tokens):
            return False
        q = k + 1
        if tokens[q][0].lower() not in ("y", "e") or not self._pegados(t, tokens, k, q) or \
                not self._pegados(t, tokens, q, q + 1):
            return False
        r = self._saltar_grado(t, tokens, q + 1)
        if r >= len(tokens):
            return False
        a1, a2, a3 = (self._info(m, tokens[z][0]) for z in (k - 1, k, r))
        if not (a1.adj and a2.adj and a3.adj) or a1.participio or tokens[k - 1][0].lower() in _NO_LISTA or \
                a1.cats & FUNCION or a2.cats & FUNCION or "ORG" in a1.cats or "ORG" in a2.cats:
            return False
        if not any(concuerda(g, n, h, o) and concuerda(g, n, i, u) for g, n, _ in a1.adj for h, o, _ in a2.adj
                   for i, u, _ in a3.adj):
            return False
        p = k - 2
        while p > 0 and (tokens[p][0].lower() in ("muy", "tan", "más", "bastante", "siempre") or
                         tokens[p][0].endswith("mente")):
            p -= 1
        if not any(v.lema in _COPULAS for v in m.verbos(tokens[p][0].lower())) and not (
                p == k - 2 and ":" in t[tokens[p][2]:tokens[k - 1][1]]):
            return False                                     # («tiene efectos: analgésicos, antitérmicos y…»)
        return not (r + 1 < len(tokens) and self._pegados(t, tokens, r, r + 1) and self._info(m, tokens[r + 1][0]).sust)

    # ------------------------------------------------------------------
    # Coma entre sujeto y verbo
    # ------------------------------------------------------------------
    def _coma_sujeto(self, m, t, tokens, agregar):
        for k in range(2, len(tokens)):
            if t[tokens[k - 1][2]:tokens[k][1]] != ", ":
                continue
            v = k
            while v < len(tokens) - 1 and tokens[v][0].lower() in ("no", "se", "ya", "le", "les", "me", "te", "nos", "lo",
                                                                   "también", "siempre", "nunca", "aún", "todavía",
                                                                   "sólo", "solo", "apenas", "casi", "tampoco") and \
                    self._pegados(t, tokens, v, v + 1):
                v += 1
            w = tokens[v][0].lower()
            if tokens[v][0] != w or not m.conocida(w):
                continue
            x = self._info(m, w)
            numeros = {n for per, n in x.personas if per == "3"}
            if not numeros or w not in _VERBOS_CLAROS and v == k and (x.sust or x.adj or x.cats & FUNCION or "ORG" in x.cats):
                continue
            if not self._inciso_con_verbo(m, t, tokens, v, w):
                self._coma_tras_sujeto(m, t, tokens, k, numeros, agregar)

    def _inciso_con_verbo(self, m, t, tokens, v, w) -> bool:
        """«El problema, dice, es otro», «el club, hace tres años, …»: el verbo va en un inciso."""
        sigue = t[tokens[v][2]:tokens[v + 1][1]] if v + 1 < len(tokens) else "."
        siguiente = tokens[v + 1][0].lower() if v + 1 < len(tokens) else ""
        lemas = {x.lema for x in m.verbos(w)}
        if sigue.strip()[:1] == "," and not lemas & _DECIR and siguiente not in ("que", "y", "e"):
            return self._otro_verbo(m, t, tokens, v + 1)     # «El problema, dice, es otro»; «la calle, se incorpora, de este modo, a…»
        otra_coma = "," in t[tokens[v][2]:tokens[-1][1]]
        if sigue != " " and not (sigue in (' "', " «", " “") and not otra_coma):
            return True
        if lemas & _DECIR and otra_coma and (siguiente in self._DETERMINANTES or siguiente in _PRONOMBRES or siguiente == "él" or
                                             tokens[v + 1][0][:1].isupper()):
            return True                                      # «El presidente, dijo el portavoz, …»
        if "hacer" in lemas and (siguiente in ("un", "una", "unos", "unas", "poco", "mucho", "tiempo", "años") or
                                 siguiente.isdigit() or siguiente in self._NUMEROS_LISTA):
            return True
        if (w, siguiente) in (("es", "decir"), ("es", "verdad"), ("es", "cierto"), ("está", "claro"), ("es", "que")):
            return True
        # Otra coma cerca y detrás un verbo: lo de en medio era un inciso
        for q in range(v + 1, min(len(tokens), v + 13)):
            if "," in t[tokens[q - 1][2]:tokens[q][1]]:
                z = q
                while z < len(tokens) - 1 and tokens[z][0].lower() in ("no", "se", "ya", "le", "les", "también"):
                    z += 1
                y = self._info(m, tokens[z][0])
                return y.tercera and not y.sust and not y.adj and not y.cats & FUNCION
        return False

    def _otro_verbo(self, m, t, tokens, v) -> bool:
        """¿Hay otro verbo conjugado desde v hasta el final, sin un «que», «y», «si»… que lo explique?"""
        for q in range(v, len(tokens)):
            p = tokens[q][0].lower()
            if p in ("que", "y", "e", "si", "cuando", "donde", "aunque", "porque", "pero", "quien", "como", "mientras"):
                return False
            y = self._info(m, p)
            if y.personas and not (y.sust or y.adj or y.cats & FUNCION):
                return True
        return False

    def _no_es_aposicion(self, m, t, tokens, i, g, n, nucleo) -> bool:
        """«Durante la etapa de aceleración, los científicos, pudieron…»: tras un complemento con el que no concuerda
        nada de lo de antes; en «En Madrid, la capital, llovía» sí podría ser una aclaración."""
        ini = i - 1
        while ini > 0 and not re.search(r"[,.;:¿¡!?…()«»“”\"—–]", t[tokens[ini - 1][2]:tokens[ini][1]]):
            ini -= 1
        if ini > 0 or tokens[0][0].lower() not in _ABREN_COMPLEMENTO or any(
                self._info(m, tokens[q][0]).tercera and not self._info(m, tokens[q][0]).sust and not self._info(m, tokens[q][0]).adj and
                not self._info(m, tokens[q][0]).cats & FUNCION for q in range(i)):
            return False
        nombres = [q for q in range(i) if tokens[q][0][:1].isupper() and q or self._info(m, tokens[q][0]).sust]
        if not nombres:
            return False
        if nucleo.lower() in _PERSONAS and tokens[nombres[-1]][0].islower():
            return True                                      # «Con regocijo, el primer ministro, desmenuzó…»
        for q in nombres:
            x = self._info(m, tokens[q][0])
            if tokens[q][0][:1].isupper() and q and n == "S" or any(
                    (h == g or "C" in (h, g)) and (o == n or "N" in (o, n)) for h, o in x.sust):
                return False
        return True

    def _tras_circunstancia(self, m, t, tokens, i) -> bool:
        """«Al terminar la Navidad, una tienda, ofreció…»: lo de antes de la coma abre la oración."""
        ini = i - 1
        while ini > 0 and not re.search(r"[,.;:¿¡!?…()«»“”\"—–]", t[tokens[ini - 1][2]:tokens[ini][1]]):
            ini -= 1
        if ini > 0 and tokens[ini - 1][0].lower() != "que":
            return False
        w = tokens[ini][0].lower()
        if tuple(x[0].lower() for x in tokens[ini:i]) in _CONECTORES:
            return True
        return w in ("ayer", "hoy", "anoche", "actualmente", "finalmente", "además", "entonces", "ahora", "después",
                     "cuando", "mientras") or w == "al" and self.es_infinitivo(tokens[ini + 1][0]) or \
            w == "en" and tokens[ini + 1][0].isdigit() and ini + 2 == i or w == "a" and tokens[ini + 1][0].lower() in (
                "diferencia", "pesar", "partir")

    @staticmethod
    def _tanto_como(t, tokens, i):
        """«Tanto los familiares como sus amistades»."""
        bajos = [w.lower() for w, _, _ in tokens]
        if i == 0 and bajos[0] == "tanto" and "como" in bajos[2:-1] and \
                not re.search(r"[,;:]", t[tokens[0][2]:tokens[-1][2]]):
            return len(tokens), "C", "P", t[tokens[0][1]:tokens[-1][2]], bajos[1]
        return None

    def _sujeto_con_relativo(self, m, t, tokens, i):
        """«La persona que pide sus datos»: hasta el final hay un solo verbo, el de «que»."""
        r = self._grupo_con_det(m, t, tokens, i)
        if not r or r[0] >= len(tokens) - 1 or tokens[r[0]][0].lower() != "que" or r[1] == "N" or r[2] == "N" or \
                r[3].lower() in self._TEMPORALES:
            return None
        verbos = 0
        for q in range(r[0] + 1, len(tokens)):
            if not self._pegados(t, tokens, q - 1, q) or tokens[q][0].lower() in ("que", "y", "e", "o", "ni", "si"):
                return None
            x = self._info(m, tokens[q][0])
            verbos += bool(x.personas) and not (x.sust or x.adj or x.cats & FUNCION or "ORG" in x.cats)
        return (len(tokens), r[1], r[2], t[tokens[i][1]:tokens[-1][2]], r[3]) if verbos == 1 else None

    def _falta_el_adjetivo(self, m, tokens, j, numero) -> bool:
        x, previo = self._info(m, tokens[j][0]), self._info(m, tokens[j - 1][0])
        return any((g == h or "C" in (g, h)) and (n == o or "N" in (n, o)) for g, n, _ in x.adj for h, o in previo.sust) and \
            not any(num == numero for per, num in x.personas if per == "3")

    def _coma_tras_sujeto(self, m, t, tokens, k, numeros, agregar):
        sub = tokens[:k]
        for i in range(k - 1, -1, -1):
            hueco = t[sub[i - 1][2]:sub[i][1]] if i else ""
            if sub[i][0].lower() not in self._DETERMINANTES and i > 0 and sub[i][0].lower() not in ("ambos", "ambas"):
                if re.search(r"[,;:.!?¿¡()«»“”\"—–]", hueco) and not (hueco in (".", ",") and sub[i][0].isdigit()):
                    return
                continue
            self._quiza_varios = False
            if i and hueco == " " and self._info(m, sub[i - 1][0]).participio and (
                    i == 1 or [x[0].lower() for x in sub[max(0, i - 3):i - 1]] == ["una", "vez"]):
                return                                       # «Una vez hecha la masa, se deja reposar»
            if i == 0 or not hueco.strip() and self._abre_sujeto(t, sub, i) or hueco == ", ":
                r = self._sujeto(m, t, sub, i) or self._sujeto_con_relativo(m, t, sub, i) or \
                    self._tanto_como(t, sub, i)
                if r and r[0] == k - 1 and r[4] and self._falta_el_adjetivo(m, sub, k - 1, r[2]):
                    r = (k, r[1], r[2], t[sub[i][1]:sub[k - 1][2]], r[4])                    # «los vecinos de la planta baja»
                if hueco == ", " and not (self._tras_circunstancia(m, t, sub, i) or r and r[0] == k and r[4] and
                                          self._no_es_aposicion(m, t, sub, i, r[1], r[2], r[4])):
                    return
                if r and r[0] == k and r[4] and r[2] in numeros and (
                        not self._quiza_varios or r[2] == "P" and numeros == {"P"} and i == 0):
                    w, a, b = sub[k - 1]
                    agregar(a, tokens[k][1] - 1, "puntuacion",
                            f"Entre el sujeto («{r[3]}») y su verbo no va coma.", "CTX_COMA_SUJETO", [w], "Comas")
                    return
            if re.search(r"[,;:.!?¿¡()«»“”\"—–]", hueco):
                return
