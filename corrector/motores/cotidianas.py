"""
Faltas muy corrientes al escribir a diario que ni LanguageTool ni Hunspell corrigen (o corrigen mal):

- «El limpia la casa» → «Él», «No hay de que preocuparse» → «de qué», «la razón por cual» → «por la cual».
- «Le dije a mis padres» → «Les», «La dije que viniera» → «Le».
- «Mi hermano y yo fueron» → «fuimos», «el problema es de que…» → «es que».
- «hemos planeado de ir», «decidió a cantar» (sobra la preposición), «por haciendo ruido» → «por hacer».
- «se convirtió un éxito» → «se convirtió en», «la primero vez» → «la primera».
- La pregunta sin abrir que además lleva mal la palabra: «Porque no viniste?» → «¿Por qué no viniste?».
- El pasado sin tilde tras un pronombre: «Se me olvido la tarea», «Mi jefe me llamo ayer», «Me gusto la
  película», «¿Qué paso?», «Me levante tarde».
"""
import re

from .palabras_extra import NOMBRES_DE_PILA
from .sintagma import FUNCION


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


_CLITICOS = _conjunto("me te se nos le les lo la los las os")
_DETERMINANTES = _conjunto("""
el la los las un una unos unas mi mis tu tus su sus nuestro nuestra nuestros nuestras este esta estos estas ese esa esos esas
aquel aquella algún alguna algunos algunas ningún ninguna otro otra otros otras cada mucho mucha muchos muchas poco pocos
""")
_UN_DET = _conjunto("el la mi tu su un una este esta ese esa nuestro nuestra")
_PLURALES = _conjunto("""
los las mis tus sus nuestros nuestras estos estas esos esas aquellos aquellas unos unas varios varias algunos algunas muchos
muchas todos todas ambos ambas dos tres cuatro cinco seis ellos ellas ustedes ustds vosotros
""")
# Con estos verbos, «a + persona» es a quien se le dice, da o gusta algo (no «le presentó a sus padres»)
_A_QUIEN = _conjunto("""
decir dar gustar pedir preguntar contar explicar regalar enviar escribir comprar ofrecer deber doler encantar interesar importar
parecer quitar prometer entregar agradecer avisar informar recomendar permitir prohibir ordenar comentar responder contestar
hablar leer cantar cocinar preparar servir prestar vender cobrar pagar mostrar enseñar faltar sobrar tocar corresponder aconsejar
suplicar rogar exigir comunicar
""")
_DE_PALABRA = _conjunto("decir preguntar pedir contar explicar avisar prometer comentar contestar responder")
# Verbos a los que el infinitivo se une sin preposición
_SIN_DE = _conjunto("""
planear decidir querer lograr intentar conseguir desear necesitar preferir procurar pretender prometer evitar permitir poder
soler pensar proponer sugerir recomendar aconsejar prohibir ordenar impedir
""")
_SIN_A = _conjunto("decidir querer lograr intentar desear necesitar preferir planear poder soler pensar prometer evitar permitir")
_DE_COMER = _conjunto("comer beber cenar desayunar almorzar tomar merendar ser haber")
_ACENTUADA = {"que": "qué", "como": "cómo", "cuando": "cuándo", "donde": "dónde", "quien": "quién", "quienes": "quiénes",
              "cual": "cuál", "cuales": "cuáles", "cuanto": "cuánto", "cuanta": "cuánta", "cuantos": "cuántos",
              "cuantas": "cuántas", "adonde": "adónde"}
_IDIOMAS = r"Español|Inglés|Ingles|Francés|Frances|Alemán|Aleman|Italiano|Portugués|Portugues|Chino|Japonés|Japones|Ruso|Náhuatl|Nahuatl|Maya|Latín|Latin|Coreano"
_RE_IDIOMA = re.compile(rf"\b(?:habl\w+|aprend\w+|estudi\w+|entend\w+|entiend\w+|traduc\w+(?: al)?|escri\w+ en|en|idioma|(?:[Ee]spañol|[Ii]nglés|"
                        rf"[Ii]ngles|[Ff]rancés|[Aa]lemán|[Ii]taliano|[Pp]ortugués) [yeo]) ({_IDIOMAS})\b(?! [A-ZÁÉÍÓÚ])")
_SIN_TILDE_IDIOMA = {"ingles": "inglés", "frances": "francés", "aleman": "alemán", "portugues": "portugués", "japones": "japonés",
                     "nahuatl": "náhuatl", "latin": "latín"}
_MAYUSCULAS_FIJAS = re.compile(r"\b(estados unidos|reino unido|puerto rico|costa rica(?! en)|buenos aires|nueva york|américa latina|navidad|(?<!una )(?<!esta )(?<!flor de )nochebuena|nochevieja|semana santa|viernes santo|jueves santo|día de (?:los )?muertos|"
                               r"día de la candelaria|feliz año nuevo)\b")
_FIJAS = {"estados unidos": "Estados Unidos", "reino unido": "Reino Unido", "puerto rico": "Puerto Rico",
          "costa rica": "Costa Rica", "buenos aires": "Buenos Aires", "nueva york": "Nueva York",
          "américa latina": "América Latina", "navidad": "Navidad", "nochebuena": "Nochebuena", "nochevieja": "Nochevieja", "semana santa": "Semana Santa",
          "viernes santo": "Viernes Santo", "jueves santo": "Jueves Santo", "día de muertos": "Día de Muertos",
          "día de los muertos": "Día de los Muertos", "día de la candelaria": "Día de la Candelaria",
          "feliz año nuevo": "feliz Año Nuevo"}


# «Me quedo chico el pantalón», «la falda me quedo grande»: a quien le queda la ropa no es quien habla
_TALLAS = _conjunto("""
chico chica grande grandes flojo floja apretado apretada ajustado ajustada pequeño pequeña ancho ancha perfecto perfecta rico rica
delicioso deliciosa bonito bonita padre increíble horrible feo fea excelente
""")
# Al empezar la oración, con lo que sigue solo pueden ser algo que ya hice: «Olvide mi mochila», «Saque diez en mate»
_RE_YA_LO_HICE = re.compile(
    r"^(?:Ayer |Hoy |Anoche |Ya |Otra vez |Creo que |Perdón, |Perdon, )?(?:"
    r"([Oo]lvide) (?:mi|mis|hacer|traer|decir\w*|comprar|poner|llevar|avisar\w*|mandar\w*|contar\w*|apagar|cerrar)|"
    r"([Ss]aque) (?:un |una )?(?:diez|nueve|ocho|siete|seis|cinco|cero|10|9|8|7|6|5|buena calificación|mala calificación|buenas calificaciones)|"
    r"([Dd]eje) (?:mi|mis)(?! .*\ben paz)|([Ee]ntre) (?:a|al|en|por)(?= .*\b(?:había|vi|vio|estaba|estaban|me|nadie|encontré)\b)|"
    r"([Cc]ompre|[Ll]lame|[Bb]usque|[Pp]regunte|[Ii]ntente|[Tt]rate|[Pp]robe|[Ee]spere|[Mm]ande|[Ll]leve|[Uu]se|[Pp]ague|[Oo]rdene)\b"
    r"(?=.*(?:,| y| pero| porque) (?:\w+ )?(?:me (?:quedó|salió|dio|dijo|dijeron|gustó|llegó|contestó|atendió|costó|cobraron|dieron|hizo|"
    r"trajeron|mandaron|sirvió|equivoqué|cansé|fui)|no (?:había|funcionó|pude|sirvió|contestó|estaba|llegó|me)|nadie)\b)"
    r")(?!\w)")
_PREGUNTAN = _conjunto("donde dónde como cómo cuando cuándo cuanto cuánto cuanta cuánta cuantos cuántos cuantas cuántas quien quién que "
                       "qué cual cuál si")
_SERES = _conjunto("""
niño niña perro perra gato gata viejo vieja vecino vecina amigo amiga hermano hermana novio novia hijo hija maestro maestra
compañero compañera primo prima tío tía sobrino sobrina abuelo abuela esposo esposa muchacho muchacha chico chica joven señor señora
doctor doctora padre madre hombre mujer alumno alumna jefe jefa director directora presidente presidenta actor actriz cantante
""")
_SER_DE = _conjunto("un una el la los las lo mi tu su más parte")
_ENTRE_VERBO = _conjunto("no ya también siempre nunca casi hoy ayer solo sólo todavía aún me te se le les lo la los las nos")
_LE_PASA = _conjunto("gustar encantar doler importar parecer faltar interesar molestar preocupar quedar tocar pasar ocurrir sobrar")


class ReglasCotidianas:
    """Parte de ReglasContexto."""

    def _cotidianas(self, t, tokens, agregar):
        m = self._morfo_disponible()
        if m is None:
            return
        bajos = [x[0].lower() for x in tokens]
        self._pregunta_sin_abrir(m, t, tokens, bajos, agregar)
        self._que_paso(t, tokens, bajos, agregar)
        self._pasado_con_pronombre(m, t, tokens, bajos, agregar)
        self._yo_lo_hice(m, t, tokens, bajos, agregar)
        self._el_al_final(t, tokens, bajos, agregar)
        self._de_a_diario(m, t, tokens, bajos, agregar)
        self._sujeto_doble(m, t, tokens, bajos, agregar)
        self._no_se_donde(m, t, tokens, bajos, agregar)
        x = _RE_YA_LO_HICE.match(t[tokens[0][1]:tokens[-1][2]])
        if x and not any(w in ("usted", "ustedes", "favor") for w in bajos) and not re.search(
                r"\b(\w+) (?:lo que|donde|cuando|cuanto|como|a? ?quien) \1\b", " ".join(bajos)):       # «mande lo que mande»
            k = next(k for k in range(1, x.re.groups + 1) if x.group(k))
            bien = x.group(k)[:-1] + "é"
            agregar(tokens[0][1] + x.start(k), tokens[0][1] + x.end(k), "ortografia", f"Cuenta algo que ya pasó: «{bien}», con "
                    "tilde.", "CTX_TILDE_PRETERITO", [bien], "Tildes según el contexto")
        for i in range(len(tokens)):
            for regla in (self._el_verbo, self._de_que_cual, self._le_les, self._y_yo, self._sobra_preposicion,
                          self._preposicion_gerundio, self._convertirse, self._primero):
                if regla(m, t, tokens, bajos, i, agregar):
                    break
        for x in _MAYUSCULAS_FIJAS.finditer(t, tokens[0][1], tokens[-1][2]):
            bien = _FIJAS[x.group(1)]
            agregar(x.start(), x.end(), "ortografia", f"Es un nombre propio: lleva mayúscula, «{bien}».",
                    "CTX_NOMBRE_PROPIO", [bien], "Mayúsculas")
        x, desde = True, tokens[0][1]
        while x := _RE_IDIOMA.search(t, desde, tokens[-1][2]):
            desde = x.start(1)                               # «hablo Español e Inglés»
            bien = x.group(1).lower()
            bien = _SIN_TILDE_IDIOMA.get(bien, bien)
            agregar(x.start(1), x.end(1), "ortografia", f"Los idiomas se escriben con minúscula: «{bien}».",
                    "CTX_MAYUSCULA_INDEBIDA", [bien], "Mayúsculas")

    def _de_a_diario(self, m, t, tokens, bajos, agregar):
        """«Que dios los bendiga», «nos vemos a la 8», «feliz cumple años», «espero y te encuentres bien», «se me
        poncho la llanta», «mañana no abra clases», «ahora si llegue temprano»."""
        desde, hasta = tokens[0][1], tokens[-1][2]
        for x in _RE_DIOS.finditer(t, desde, hasta):
            a = x.start("dios") if x.group("dios") else x.start("dios2")
            if t[a:a + 4] != "dios":
                continue
            if re.search(r"\b(?:un|el|del|al|este|ese|cada|otro|su|nuestro|cualquier)\s*$", t[:a], re.IGNORECASE):
                continue
            agregar(a, a + 4, "ortografia", "Como nombre propio lleva mayúscula: «Dios».", "CTX_NOMBRE_PROPIO", ["Dios"], "Mayúsculas")
        for x in _RE_A_LA_HORA.finditer(t, desde, hasta):
            if x.group("fija") or _RE_HABLA_DE_HORAS.search(t, desde, hasta):
                agregar(x.start("la"), x.end("la"), "gramatica", f"Las horas van en plural, salvo la una: «las {x.group('hora')}».",
                        "CTX_CONCORDANCIA_DETERMINANTE", ["las"], "Concordancia")
        n = len(bajos)
        for i in range(n):
            w, a, b = tokens[i]
            p = bajos[i - 1] if i and self._seguidas(t, tokens, i - 1, i) else ""
            s = bajos[i + 1] if i + 1 < n and self._seguidas(t, tokens, i, i + 1) else ""
            if self._es_compuesta(m, t, tokens, i) and (p in _ANTE_COMPUESTA or p == "el" and w != "cumple"):
                bien = bajos[i] + bajos[i + 1][bajos[i][-1] == bajos[i + 1][0]:]           # «para aguas» → «paraguas»
                agregar(a, tokens[i + 1][2], "ortografia", f"Es una sola palabra: «{bien}».", "CTX_PALABRA_PARTIDA", [bien],
                        "Palabras que van juntas")
            elif bajos[i] == "y" and p in ("espero", "esperamos", "esperemos", "ojalá", "ojala") and s:
                k = i + 1
                while k < n - 1 and (bajos[k] in _CLITICOS or bajos[k] in ("no", "todo", "todos", "ya", "pronto", "algún", "día", "usted", "ustedes")):
                    k += 1
                verbos = m.verbos(bajos[k])
                if verbos and all(v.clave[2] in "SM" for v in verbos) and self._seguidas(t, tokens, i, k) and (
                        k > i + 1 or not m.sustantivo(bajos[k])):
                    if p in ("ojalá", "ojala"):
                        agregar(tokens[i - 1][1], b, "gramatica", "«Ojalá» va directo con el verbo o con «que»: sobra la «y».",
                                "CTX_CONECTOR", ["Ojalá" if tokens[i - 1][0][:1].isupper() else "ojalá"], "Conectores")
                    else:
                        agregar(a, b, "gramatica", f"Se dice «{p} que…», no «{p} y…».", "CTX_CONECTOR", ["que"], "Conectores")
            elif bajos[i] in _PEGADAS_A and self._va_separada(m, bajos, i, p, s):
                bien = _PEGADAS_A[bajos[i]]
                agregar(a, b, "ortografia", f"Son dos palabras: «{bien}».", "CTX_PALABRAS_PEGADAS",
                        [bien[:1].upper() + bien[1:] if w[:1].isupper() else bien], "Palabras que van separadas")
            elif bajos[i] == "bebe" and (p in _ANTE_BEBE or p == "el" and s in _TRAS_BEBE):
                agregar(a, b, "ortografia", "El niño recién nacido es el «bebé», con tilde.", "CTX_TILDE_VERBO", ["bebé"],
                        "Tildes según el contexto")
            elif bajos[i] == "haber" and p == "a" and i > 1 and bajos[i - 2] in _VOY_A_VER and s in _LO_QUE_SE_VE and \
                    self._seguidas(t, tokens, i - 2, i + 1):
                agregar(a, b, "gramatica", "Con los ojos es «ver»: «a ver». «Haber» es el verbo auxiliar.", "CTX_A_VER", ["ver"],
                        "Palabras que suenan igual")         # «vamos a haber una película»
            elif bajos[i] == "que" and p == "ver" and i > 1 and bajos[i - 2] in _ANTE_VER and any(
                    v.clave[2] == "I" for v in m.verbos(s)) and (
                        not m.sustantivo(s) or bajos[i - 2] in ("deja", "déjame", "dejame")):
                agregar(a, b, "ortografia", "Es una pregunta indirecta: lleva tilde, «qué».", "CTX_INTERROGATIVA_INDIRECTA", ["qué"],
                        "Tilde diacrítica")                  # «Hay que ver que dice el doctor»
            elif bajos[i] in _ACENTUADA and bajos[i] != "que" and s and (
                    p.startswith("acuerd") or p == "de" and i > 1 and bajos[i - 2].startswith("acuerd")) and \
                    "no" in bajos[max(0, i - 4):i] and w.islower():
                agregar(a, b, "ortografia", f"Es una pregunta indirecta: lleva tilde, «{_ACENTUADA[bajos[i]]}».",
                        "CTX_INTERROGATIVA_INDIRECTA", [_ACENTUADA[bajos[i]]], "Tilde diacrítica")    # «no me acuerdo como se llama»
            elif bajos[i] in ("son", "es", "eran", "era") and s in ("la", "las") and i + 2 < n and self._seguidas(t, tokens, i, i + 2) and (
                    i + 3 >= n or self._pausa(t, tokens, i + 2, i + 3) or bajos[i + 3] in ("de", "y", "en", "menos", "con")):
                una, plural = bajos[i + 2] in ("una", "1"), bajos[i] in ("son", "eran")
                horas = bajos[i + 2] in _HORAS_EN_PLURAL
                if una and (plural or s == "las") or horas and (not plural or s == "la"):
                    verbo = {"son": "es", "es": "es", "eran": "era", "era": "era"}[bajos[i]] if una else \
                        {"son": "son", "es": "son", "eran": "eran", "era": "eran"}[bajos[i]]
                    bien = f"{verbo} {'la' if una else 'las'}"
                    if w[:1].isupper():
                        bien = bien.capitalize()
                    agregar(a, tokens[i + 1][2], "gramatica", f"Solo la una va en singular: «{bien} {tokens[i + 2][0]}».",
                            "CTX_CONCORDANCIA_VERBO", [bien], "Concordancia")
            elif bajos[i] == "poncho" and p in _CLITICOS and w.islower():
                agregar(a, b, "ortografia", "Es el pasado de «ponchar»: «ponchó», con tilde.", "CTX_TILDE_PRETERITO_3", ["ponchó"],
                        "Tilde según el tiempo verbal")
            elif bajos[i] == "abra" and p in ("no", "ya", "también", "mañana", "hoy", "siempre", "siguiente", "tampoco") and s in _LO_QUE_HAY:
                agregar(a, b, "ortografia", "De «haber» (existir u ocurrir) es «habrá»; «abra» es de «abrir».", "CTX_SUENAN_IGUAL",
                        ["habrá"], "Palabras que suenan igual")
            elif bajos[i] == "si" and p in _ANTES_DE_SI_AFIRMATIVO and s:
                k = i + 1
                while k < n - 1 and bajos[k] in _CLITICOS | {"pude"}:
                    k += 1
                v, va, vb = tokens[k]
                con = v[:-1] + "é"
                verbos = m.verbos(v)
                if v.islower() and v.endswith("e") and verbos and all(x.clave[2] in "SM" for x in verbos) and \
                        self._seguidas(t, tokens, i, k) and any(x.clave[2:6] == "IS1S" for x in m.verbos(con)):
                    agregar(a, b, "ortografia", "Es una afirmación, no una condición: lleva tilde, «sí».", "CTX_SI_AFIRMATIVO", ["sí"],
                            "Tilde diacrítica")              # «Ahora si llegue temprano» → «sí llegué»
                    agregar(va, vb, "ortografia", f"Si cuentas algo que ya hiciste, lleva tilde: «{con}» (yo {con}).",
                            "CTX_TILDE_PRETERITO", [con], "Tilde según el tiempo verbal")

    def _va_separada(self, m, bajos, i, p, s) -> bool:
        """«Fui ala tienda», «llegamos alas 5», «alo mejor», «ami me gusta»: la «a» se pegó a lo que sigue."""
        w = bajos[i]
        if w == "alo":
            return s in ("mejor", "largo", "loco", "lejos", "que")
        if w in ("ami", "ati"):
            return s in ("me", "no", "si", "sí", "también", "tampoco", "nadie", "te", "nunca", "siempre") and p not in ("mon", "l")
        if w == "alas" and (s in _HORAS_EN_PLURAL or s.isdigit()):
            return p not in self._DETERMINANTES
        return bool(set(self._lemas_verbales(m, p)) & _DE_MOVIMIENTO) and any(
            g in "FC" and n == ("S" if w == "ala" else "P") for g, n in m.sustantivo(s))

    def _es_compuesta(self, m, t, tokens, i) -> bool:
        """¿Las palabras i e i + 1 son un compuesto partido? («saca puntas», «cumple años», «para aguas»)"""
        if i + 1 >= len(tokens) or t[tokens[i][2]:tokens[i + 1][1]] != " " or not tokens[i][0].islower() or \
                not tokens[i + 1][0].islower():
            return False
        w, s = tokens[i][0], tokens[i + 1][0]
        if w[-1] == s[0]:                                    # «para aguas» → «paraguas»
            return w == "para" and s == "aguas"
        return len(w) > 3 and len(s) > 3 and any(v.clave[2:6] == "IP3S" for v in m.verbos(w)) and \
            any(n == "P" for _, n in m.sustantivo(s)) and (self._valida(w + s) or m.conocida(w + s))

    # ------------------------------------------------------------------
    def _seguidas(self, t, tokens, i, k) -> bool:
        """¿Van seguidas, solo con espacios, las palabras i … k?"""
        return i >= 0 and k < len(tokens) and all(t[tokens[q][2]:tokens[q + 1][1]] == " " for q in range(i, k))

    @staticmethod
    def _es_gerundio(m, p) -> bool:
        return p.endswith("ndo") and not m.sustantivo(p) and any(l.startswith("G|") for l in m.lecturas(p))

    @staticmethod
    def _es_infinitivo(m, p) -> bool:
        return p == "ir" or any(l.startswith("N|") for l in m.lecturas(p))

    def _el_verbo(self, m, t, tokens, bajos, i, agregar):
        """«El limpia la casa», «El cocina muy bien»: sin sustantivo detrás, es el pronombre «él»."""
        w, a, b = tokens[i]
        if w != "El" or not self._seguidas(t, tokens, i, i + 2) or not self._inicio_de_oracion(t, a):
            return False
        p, s = tokens[i + 1][0], bajos[i + 2]
        x = self._info(m, p)
        if not p.islower() or not any(v.persona == "3" and v.numero == "S" and v.clave[2] == "I" for v in m.verbos(p)) or \
                x.cats & FUNCION or self.es_infinitivo(p) or "ORG" in x.cats and p != "limpia":
            return False
        con_objeto = s in ("la", "el", "los", "las", "un", "una", "su", "sus", "mi", "mis", "mucho", "muy") or \
            p == "cuenta" and s == "con" or p == "cocina" and s in ("para", "muy", "bien", "con") or \
            not m.adjetivo(s) and any(n == "P" or p in _CON_OBJETO for _, n in m.sustantivo(s))
        if any(g == "M" or g == "C" and not con_objeto for g, n in x.sust if n in "SN") or \
                any(g in "MC" and n in "SN" for g, n, _ in x.adj):
            return False
        if x.sust and not con_objeto:
            return False                                     # «El cuenta corriente»: puede ser «La cuenta»
        if m.conocida(p + s) or s[:1] in "aeiou" and m.conocida(p + _ACENTO_INICIAL[s[0]] + s[1:]):
            return False                                     # «El toca discos», «El corta uñas»: es una sola palabra
        agregar(a, b, "gramatica", "Es el pronombre personal: lleva tilde, «Él».", "CTX_TILDE_DIACRITICA", ["Él"],
                "Tilde diacrítica")
        return True

    def _de_que_cual(self, m, t, tokens, bajos, i, agregar):
        p, (w, a, b) = bajos[i], tokens[i]
        if p == "que" and i > 1 and bajos[i - 1] == "de" and self._seguidas(t, tokens, i - 2, i + 1):
            lemas = {v.lema for v in m.verbos(bajos[i - 2])}
            if (lemas & {"haber", "tener"} or bajos[i - 2] == "hay") and self._infinitivo_claro(m, bajos[i + 1]):
                agregar(a, b, "gramatica", "Con el sentido de «nada de lo que» lleva tilde: «de qué».", "CTX_TILDE_DIACRITICA",
                        ["qué"], "Tilde diacrítica")         # «no hay de que preocuparse»
                return True
            ser = bajos[i - 2] in ("es", "era", "fue", "sería") and i > 2 and (
                m.sustantivo(bajos[i - 3]) or m.adjetivo(bajos[i - 3])) and bajos[i - 3] not in ("hora", "tiempo", "momento", "que")
            if ser:                                          # «el problema es de que no hay»
                agregar(tokens[i - 1][1], b, "gramatica", "Sobra la preposición «de» (dequeísmo): «es que».", "CTX_DEQUEISMO",
                        ["que"], "Dequeísmo")
                return True
        if p in ("cual", "cuales") and i > 1 and bajos[i - 1] in ("por", "con", "en", "a", "de", "para", "sobre") and \
                self._seguidas(t, tokens, i - 2, i) and "¿" not in t[max(0, a - 80):a]:
            generos = {g for g, _ in m.sustantivo(bajos[i - 2])} & {"M", "F"}
            if not generos or m.verbos(bajos[i - 2]) and bajos[i - 3:i - 2] and bajos[i - 3] not in _DETERMINANTES:
                return False
            plural = p == "cuales"
            femenino = generos == {"F"}
            articulo = {(False, False): "el", (True, False): "la", (False, True): "los", (True, True): "las"}[(femenino, plural)]
            if bajos[i - 1] in ("a", "de") and articulo == "el":
                nuevo, desde = {"a": "al", "de": "del"}[bajos[i - 1]] + " " + p, tokens[i - 1][1]
            else:
                nuevo, desde = f"{articulo} {p}", a
            agregar(desde, b, "gramatica", f"Ante «{p}» falta el artículo: «{bajos[i - 1]} {articulo} {p}».", "CTX_FALTA_PALABRA",
                    [nuevo], "Falta una palabra")
            return True
        return False

    def _le_les(self, m, t, tokens, bajos, i, agregar):
        """«Le dije a mis padres» → «Les»; «La dije que viniera» → «Le»."""
        w, a, b = tokens[i]
        if bajos[i] not in ("le", "la", "las") or not self._seguidas(t, tokens, i, i + 2):
            return False
        k = i + 1
        if bajos[k] in ("he", "ha", "había", "han", "hemos", "voy", "va", "vamos", "iba", "van") and k + 1 < len(tokens):
            k += 2 if bajos[k + 1] == "a" else 1
        lemas = set(self._lemas_verbales(m, bajos[k])) if k < len(tokens) else set()
        if bajos[i] in ("la", "las"):
            if lemas & _DE_PALABRA and not any(g in "FC" for g, _ in m.sustantivo(bajos[i + 1])) and k + 1 < len(tokens) and bajos[k + 1] in ("que", "si") and \
                    (i == 0 or bajos[i - 1] not in ("de", "en", "a", "por", "con", "para", "todo", "toda")) and \
                    m.verbos(bajos[i + 1]):
                bien = "les" if bajos[i] == "las" else "le"
                agregar(a, b, "gramatica", f"Para decir a quién se le dice algo va «{bien}»: «{bien} {tokens[i + 1][0]}».",
                        "CTX_LE_LES", [bien.capitalize() if w[:1].isupper() else bien], "Pronombres")
                return True
            return False
        if not lemas & _A_QUIEN:
            return False
        for q in range(k + 1, min(len(tokens) - 1, k + 6)):
            if not self._seguidas(t, tokens, q - 1, q) or bajos[q] in ("que", "si", "y", "o", "pero", "porque", "cuando", "de"):
                break
            if bajos[q] == "a" and self._seguidas(t, tokens, q, q + 1):
                s = bajos[q + 1]
                otra = bajos[q + 2] if self._seguidas(t, tokens, q + 1, q + 2) else ""
                varios = s in _PLURALES and otra and otra not in _COSAS_Y_TIEMPOS and any(n == "P" for _, n in m.sustantivo(otra))
                if s in ("ellos", "ellas", "ustedes") or varios or s in _MUCHOS and not m.sustantivo(otra):
                    agregar(a, b, "gramatica", f"Son varias personas («{f'a {s} {otra}'.strip()}»): «les».",
                            "CTX_LE_LES", ["Les" if w[:1].isupper() else "les"], "Pronombres")
                    return True
                break
        return False

    def _no_se_donde(self, m, t, tokens, bajos, agregar):
        """«No sé dónde deje mis llaves», «no me acuerdo cuándo lo compre», «¿dónde deje mi bolsa?» → «dejé»."""
        for i in range(1, len(bajos)):
            w = tokens[i][0]
            if len(w) < 4 or w[-1] != "e" or not w.islower():
                continue
            k = i - 1
            while k > 0 and bajos[k] in _CLITICOS:
                k -= 1
            if bajos[k] not in _PREGUNTAN or not self._seguidas(t, tokens, k, i):
                continue
            con = w[:-1] + "é"
            if not any(v.clave[2:4] == "IS" and v.persona == "1" for v in m.verbos(con)) or any(
                    v.lema in ("quedar", "estar") or v.clave[2] == "I" for v in m.verbos(w)):
                continue                                     # «no sé dónde quede eso»
            j = k - 1 if k and bajos[k - 1] in ("a", "de", "con", "en", "por") else k                      # «a quién»
            antes = bajos[j - 1] if j and self._seguidas(t, tokens, j - 1, j) else ""
            recuerda = antes in ("acuerdo", "recuerdo", "olvidó", "olvido", "olvidé") or antes == "de" and j > 1 and \
                bajos[j - 2] == "acuerdo"
            no_se = antes in ("sé", "se") and j > 1 and bajos[j - 2] == "no" and bajos[k] not in ("si", "que", "qué", "cuando", "cuándo")
            pregunta = t[max(0, tokens[j][1] - 1):tokens[j][1]] == "¿" and bajos[k] not in ("si", "que", "qué")
            if recuerda or no_se or pregunta:
                agregar(tokens[i][1], tokens[i][2], "ortografia", f"Habla de algo que ya hiciste: «{con}», con tilde.",
                        "CTX_TILDE_PRETERITO", [con], "Tilde según el tiempo verbal")

    # ------------------------------------------------------------------ «Pedro y Juan juega»
    def _uno_de_los_dos(self, m, t, tokens, bajos, i) -> int | None:
        """Índice que sigue a «Pedro», «ella» o «mi papá», si es lo que hay en i."""
        n, w = len(bajos), tokens[i][0]
        if bajos[i] in ("tú", "él", "ella", "usted"):
            return i + 1
        if w[:1].isupper() and w[1:].islower() and w in NOMBRES_DE_PILA:
            return i + 1
        if bajos[i] in _UN_DET and i + 1 < n and self._seguidas(t, tokens, i, i + 1) and tokens[i + 1][0].islower():
            s = bajos[i + 1]
            if any(num == "S" for _, num in m.sustantivo(s)) and s not in self._TEMPORALES and not self.es_infinitivo(s) and \
                    (not m.adjetivo(s) or s in _SERES):
                return i + 2
        return None

    def _sujeto_doble(self, m, t, tokens, bajos, agregar):
        """«Pedro y Juan juega», «mi papá y mi mamá trabaja», «la niña y su mamá fue» → en plural; «mi hermano y yo
        fui», «tú y yo va» → «fuimos», «vamos»."""
        n = len(bajos)
        for i in range(n - 3):
            if i and not (bajos[i - 1] in ("cuando", "si", "porque", "que", "pero", "aunque", "mientras") and
                          self._seguidas(t, tokens, i - 1, i)):
                continue
            k = self._uno_de_los_dos(m, t, tokens, bajos, i)
            if k is None or k + 2 >= n or bajos[k] not in ("y", "e") or not self._seguidas(t, tokens, k - 1, k + 1):
                continue
            con_yo = bajos[k + 1] == "yo"
            v = k + 2 if con_yo else self._uno_de_los_dos(m, t, tokens, bajos, k + 1)
            se = None
            while v is not None and v < n and bajos[v] in _ENTRE_VERBO:
                se = v if bajos[v] == "se" else se
                v += 1
            if v is None or v >= n or not self._seguidas(t, tokens, k, v) or not tokens[v][0].islower():
                continue
            w, sigue = bajos[v], bajos[v + 1] if v + 1 < n and self._seguidas(t, tokens, v, v + 1) else ""
            formas = [x for x in m.verbos(w) if x.clave[2] in "IS"]
            if not formas or any(x.numero == "P" for x in formas) or not all(
                    x.persona == "3" or con_yo and x.persona == "1" or x.persona == "1" and any(
                        y.persona == "3" for y in formas) for x in formas) or m.adjetivo(w) or m.categorias(w) & FUNCION:
                continue
            lemas = {x.lema for x in formas}
            if "ser" in lemas and sigue in _SER_DE or lemas & _LE_PASA and v and bajos[v - 1] in ("me", "te", "le", "les", "nos") or \
                    lemas & {"hacer", "haber"} and self._info(m, sigue).sust and bajos[v + 1:v + 3] and any(
                        x in self._TEMPORALES for x in bajos[v + 1:v + 4]):
                continue                                     # «Romeo y Julieta es una tragedia», «hace años»
            persona = "1" if con_yo else "3"
            buenas = [f for f in (m.flexionar(x.lema, x.clave[:4] + persona + "P" + x.clave[6:]) for x in formas
                                  if x.persona == "3" or con_yo) if f and f != w]
            if not buenas:
                continue
            desde = tokens[se][1] if se is not None and con_yo else tokens[v][1]
            bien = ("nos" + t[tokens[se][2]:tokens[v][1]] if se is not None and con_yo else "") + buenas[0]
            quienes = "«… y yo» equivale a «nosotros»" if con_yo else "Son dos: el verbo va en plural"
            agregar(desde, tokens[v][2], "gramatica", f"{quienes}: «{bien}».", "CTX_CONCORDANCIA_VERBO", [bien], "Concordancia")

    def _y_yo(self, m, t, tokens, bajos, i, agregar):
        """«Mi hermano y yo fueron al cine» → «fuimos»."""
        if bajos[i] != "yo" or i < 2 or bajos[i - 1] != "y" or not self._seguidas(t, tokens, i - 1, i + 1) or \
                any(x in ("entre", "que", "como") for x in bajos[max(0, i - 5):i]):
            return False
        k, se = i + 1, None
        while k < len(tokens) and bajos[k] in ("no", "se", "ya", "siempre", "nunca", "también", "nos", "le", "les", "lo", "la"):
            se = k if bajos[k] == "se" else se
            k += 1
        if k >= len(tokens) or not self._seguidas(t, tokens, i, k) or tokens[k][0][:1].isupper():
            return False
        verbos = m.verbos(bajos[k])
        if not verbos or any(v.persona != "3" or v.numero != "P" for v in verbos) or m.sustantivo(bajos[k]):
            return False
        formas = [f for f in (m.flexionar(v.lema, v.clave[:4] + "1P" + v.clave[6:]) for v in verbos if v.clave[2] in "IS") if f]
        if not formas:
            return False
        desde = tokens[se][1] if se is not None else tokens[k][1]
        medio = t[tokens[se][2]:tokens[k][1]] if se is not None else ""
        bien = (f"nos{medio}" if se is not None else "") + formas[0]
        agregar(desde, tokens[k][2], "gramatica", f"«… y yo» equivale a «nosotros»: «{bien}».", "CTX_CONCORDANCIA_VERBO", [bien],
                "Concordancia")
        return True

    def _sobra_preposicion(self, m, t, tokens, bajos, i, agregar):
        """«Hemos planeado de ir» → «planeado ir»; «decidió a cantar» → «decidió cantar»."""
        if bajos[i] not in ("de", "a") or i == 0 or not self._seguidas(t, tokens, i - 1, i + 1) or \
                bajos[i + 1] in _DE_COMER or not self._es_infinitivo(m, bajos[i + 1]):
            return False
        p, previo = bajos[i - 1], bajos[i - 2] if i > 1 else ""
        lemas = self._lemas_verbales(m, p)
        if not lemas.keys() & (_SIN_DE if bajos[i] == "de" else _SIN_A) or m.sustantivo(p):
            return False
        if "P" in lemas.values() and "haber" not in self._lemas_verbales(m, previo):
            return False                                     # «está decidido a ir», «es prohibido de…»
        if previo in _CLITICOS and lemas.keys() & {"decidir", "pensar", "prometer"} or p.endswith(("se", "me", "te")) or \
                any(x in ("qué", "algo", "nada") for x in bajos[max(0, i - 5):i]):
            return False                                     # «se decidió a cantar»
        agregar(tokens[i - 1][1], tokens[i][2], "gramatica", f"Sobra la preposición «{bajos[i]}»: «{p} {bajos[i + 1]}».",
                "CTX_PREPOSICION", [tokens[i - 1][0]], "Preposición de más")
        return True

    def _preposicion_gerundio(self, m, t, tokens, bajos, i, agregar):
        """«Gracias por ayudando» → «por ayudar»: tras una preposición va el infinitivo."""
        if not i or bajos[i - 1] not in ("por", "para", "sin", "tras") and not (
                bajos[i - 1] == "de" and i > 1 and bajos[i - 2] in ("antes", "después", "capaz", "ganas", "además")) or \
                not self._seguidas(t, tokens, i - 1, i) or not self._es_gerundio(m, bajos[i]):
            return False
        lema = next(l.split("|", 1)[1] for l in m.lecturas(bajos[i]) if l.startswith("G|"))
        agregar(tokens[i][1], tokens[i][2], "gramatica", f"Tras «{bajos[i - 1]}» el verbo va en infinitivo: «{lema}».",
                "CTX_INFINITIVO", [lema], "Modo verbal")
        return True

    def _convertirse(self, m, t, tokens, bajos, i, agregar):
        """«Se convirtió un gran éxito», «se convirtió famoso» → «se convirtió en…»."""
        if not bajos[i].startswith(("conv", "conb")) or not self._seguidas(t, tokens, i, i + 1):
            return False
        if "convertir" not in self._lemas_verbales(m, bajos[i]) or not (
                self._reflexivo(m, bajos, i) or bajos[i].endswith(("se", "me", "te", "nos"))):
            return False
        cerca = []
        for k in range(i + 1, min(len(tokens), i + 12)):
            if k > i + 1 and self._pausa(t, tokens, k - 1, k):
                break
            cerca.append(bajos[k])
        s = bajos[i + 1]
        nucleo = cerca[1] if s in ("un", "una", "el", "la") and len(cerca) > 1 else s
        if "en" in cerca or "a" in cerca or "al" in cerca or s in ("así", "de", "por", "con", "para", "y", "cuando", "después", "poco") or \
                not (m.sustantivo(nucleo) or m.adjetivo(nucleo)) or m.verbos(nucleo) and not s != nucleo or \
                self._info(m, s).cats & {"ORG"} and s == nucleo:
            return False
        w = tokens[i][0]
        agregar(tokens[i][1], tokens[i][2], "gramatica", f"Se dice «convertirse en algo»: «{w} en».", "CTX_FALTA_PALABRA",
                [f"{w} en"], "Falta una palabra")
        return True

    def _primero(self, m, t, tokens, bajos, i, agregar):
        """«La primero vez» → «primera»; «el tercero día» → «tercer»."""
        p = bajos[i]
        if p not in ("primero", "tercero") or not i or bajos[i - 1] not in _DETERMINANTES | {"por"} or \
                not self._seguidas(t, tokens, i - 1, i + 1) or not tokens[i + 1][0].islower():
            return False
        s = bajos[i + 1]
        generos = m.sustantivo(s)
        if not generos or any(n != "S" for _, n in generos) or m.adjetivo(s) or m.verbos(s) and s not in ("vez", "parte"):
            return False
        femenino = {g for g, _ in generos} == {"F"}
        bien = p[:-1] + "a" if femenino else p[:-1]
        agregar(tokens[i][1], tokens[i][2], "gramatica", f"Delante de «{s}» se dice «{bien}».", "CTX_CONCORDANCIA_ADJETIVO", [bien],
                "Concordancia")
        return True

    # ------------------------------------------------------------------ el pasado sin tilde
    def _que_paso(self, t, tokens, bajos, agregar):
        """«¿Qué paso?», «no sé qué le paso», «lo que paso ayer» → «pasó»."""
        n = len(bajos)
        for i in range(1, n):
            # «¿Dónde quedo mi cartera?», «¿Cuándo llego tu hermano?»: el sujeto va detrás
            if bajos[i] in ("quedo", "llego", "entro") and bajos[i - 1] in ("donde", "dónde", "cómo", "como", "cuándo", "cuando") and \
                    "?" in t[tokens[-1][2]:tokens[-1][2] + 2] and i + 2 < n and self._seguidas(t, tokens, i - 1, i + 2) and \
                    bajos[i + 1] in ("mi", "tu", "su", "el", "la", "ese", "esa", "este", "esta") and i == 1:
                agregar(tokens[i][1], tokens[i][2], "ortografia", f"Habla de otra persona o cosa: «{bajos[i][:-1]}ó», con tilde.",
                        "CTX_TILDE_PRETERITO_3", [bajos[i][:-1] + "ó"], "Tilde según el tiempo verbal")
            if bajos[i] != "paso" or not tokens[i][0].islower():
                continue
            k = i - 1
            while k > 0 and bajos[k] in ("me", "te", "le", "nos", "les", "les"):
                k -= 1
            if not self._seguidas(t, tokens, k, i) or bajos[k] not in ("qué", "que"):
                continue
            antes = bajos[k - 1] if k and not self._pausa(t, tokens, k - 1, k) else ""
            sigue = bajos[i + 1] if i + 1 < n and not self._pausa(t, tokens, i, i + 1) else ""
            if antes in ("a", "de", "en", "con", "yo", "por") or "yo" in bajos[i:i + 3] or sigue not in _TRAS_PASO and k == i - 1 \
                    and antes != "lo":
                continue                                     # «¿a qué paso vamos?», «¿qué paso sigue?»
            if bajos[k] == "que" and not (k == 0 or antes == "lo" or antes in _SE_PREGUNTA or
                                          t[:tokens[k][1]].rstrip().endswith("¿")):
                continue                                     # «la calle que paso todos los días»
            if any(x in ("siempre", "diario", "cada", "todos", "todas") for x in bajos[i + 1:i + 4]) and not k < i - 1:
                continue                                     # «lo que paso todos los días»
            agregar(tokens[i][1], tokens[i][2], "ortografia", "Algo que ocurrió: «pasó», con tilde. «Paso» es presente (yo paso).",
                    "CTX_TILDE_PRETERITO_3", ["pasó"], "Tilde según el tiempo verbal")

    def _pasado_con_pronombre(self, m, t, tokens, bajos, agregar):
        n = len(bajos)
        for i in range(1, n):
            w, a, b = tokens[i]
            if len(w) < 4 or not w.islower() or w[-1] not in "oe" or bajos[i - 1] not in _CLITICOS or \
                    not self._seguidas(t, tokens, i - 1, i) or w in _DE_UNA_SILABA:
                continue
            k = i - 1                                        # donde empiezan los pronombres
            while k > 0 and bajos[k - 1] in _CLITICOS and self._seguidas(t, tokens, k - 1, k):
                k -= 1
            con = w[:-1] + ("ó" if w[-1] == "o" else "é")
            persona = "3" if w[-1] == "o" else "1"
            pasados = [v for v in m.verbos(con) if v.clave[2:4] == "IS" and v.persona == persona and v.numero == "S"]
            if not pasados or "yo" in bajos[i + 1:i + 3]:
                continue
            sigue = bajos[i + 1] if i + 1 < n and not self._pausa(t, tokens, i, i + 1) else ""
            if w[-1] == "o":
                bien = self._es_de_otro(m, t, tokens, bajos, k, i, sigue, {v.lema for v in pasados})
            else:
                bien = self._es_mio(m, t, tokens, bajos, k, i, sigue)
            if bien:
                explica = f"Si cuentas lo que hizo otra persona, lleva tilde: «{con}». Sin tilde es presente (yo {w})." \
                    if persona == "3" else f"Si cuentas algo que ya hiciste, lleva tilde: «{con}» (yo {con})."
                agregar(a, b, "ortografia", explica, "CTX_TILDE_PRETERITO_3" if persona == "3" else "CTX_TILDE_PRETERITO",
                        [con], "Tilde según el tiempo verbal")

    def _es_de_otro(self, m, t, tokens, bajos, k, i, sigue, lemas) -> bool:
        """¿El verbo en -o de «se me olvido», «mi jefe me llamo», «me gusto la película» es de otra persona?"""
        w, cadena = bajos[i], bajos[k:i]
        ultimo = cadena[-1]
        x = self._info(m, w)
        if w == "quedo" and sigue in _TALLAS:
            return True                                      # «me quedo chico el pantalón»
        if ultimo == "la" and ("F", "S") in x.sust:
            return False                                     # «échame la mano»: es el artículo
        mio = ("1", "S") in x.personas                       # «olvido» puede ser «yo olvido»; «costo», no
        if not mio and (not x.sust or x.cats & FUNCION or "ORG" in x.cats):
            return False
        antes = bajos[k - 1] if k and self._seguidas(t, tokens, k - 1, k) else ""
        if antes in ("yo", "si") and "se" not in cadena or antes == "yo":
            return False
        if "se" in cadena and ultimo not in ("lo", "la", "los", "las"):
            return w not in ("listo", "medio", "bueno")      # «yo» no cabe con «se»: «se me olvido», «se quedo»
        if ultimo in ("lo", "la", "los", "las") and not mio:
            return False                                     # «lo malo», «la costo»
        r = i + 1                                            # el sujeto, justo antes de los pronombres
        q = k
        while q > 0 and bajos[q - 1] in _ENTRE and self._seguidas(t, tokens, q - 1, q):
            q -= 1
        if q and self._seguidas(t, tokens, q - 1, q) and self._sujeto_de_persona(m, t, tokens, bajos, q, ultimo):
            return True
        if ultimo not in ("me", "te", "nos", "le", "les"):
            return False
        if not mio:
            return True                                      # «me costo mucho»
        hay_algo = sigue in self._DETERMINANTES or sigue == "que" or m.sustantivo(sigue) and not m.verbos(sigue) and \
            sigue not in ("a", "de", "con")
        if lemas & _LE_PASA:
            if sigue in ("al", "a", "del", "de") or r < len(bajos) and bajos[r:r + 2] in (["el", "respeto"], ["mis", "respetos"]):
                return False                                 # «les falto al respeto», «te llego a decir»
            return hay_algo or ultimo in ("me", "nos") and (sigue in ("mucho", "muchísimo", "bastante", "demasiado", "más") or
                                                            self._es_infinitivo(m, sigue))
        if ultimo == "nos":
            return not lemas & {"considerar", "imaginar", "preparar", "mirar", "comprar"}
        detras = bajos[i + 2] if i + 2 < len(bajos) and self._seguidas(t, tokens, i, i + 2) else ""
        if sigue in ("mi", "tu", "su", "el", "la", "un", "una") and detras in _GENTE_CERCANA:
            return True                                      # «el trabajo que me encargo mi jefa»: el sujeto va detrás
        if w == "toco":
            return self._es_infinitivo(m, sigue) or detras in _LO_QUE_TOCA
        if ultimo == "me" and w == "llamo":
            return sigue in _POSESIVOS | _AL_LLAMAR or sigue == "la" and bajos[i + 2:i + 3] == ["atención"]
        if ultimo == "me" and w == "dejo":
            return sigue in _ME_DEJO
        if w == "pregunto":
            return ultimo == "me" and sigue in self._DETERMINANTES         # «me pregunto si…» soy yo
        return ultimo == "me" and bool(lemas & _NO_A_UNO_MISMO) and sigue not in ("de", "con", "por", "cuenta")

    def _sujeto_de_persona(self, m, t, tokens, bajos, q, ultimo) -> bool:
        """¿Hasta q hay un sujeto en singular? («Mi jefe [me llamo]», «Juan», «nadie»); no «El lunes [me levanto]»."""
        previo, w = bajos[q - 1], tokens[q - 1][0]
        if previo in ("él", "ella", "usted", "alguien", "nadie", "quien", "quién"):
            return True
        if self._info(m, previo).cats & FUNCION:
            return False                                     # «En En los experimento»
        if self._nombre_sujeto(m, t, tokens, q):
            return w not in ("Dios",) and previo not in _TIEMPOS
        if not self._acaba_en_sujeto(m, t, tokens, q):
            return False
        for j in range(q - 1, max(-1, q - 12), -1):
            if bajos[j] in _TIEMPOS:
                return False                                 # «El lunes me levanto», «Esta noche te llamo»
            if bajos[j] in self._DETERMINANTES:
                break
        if ultimo in ("lo", "la", "los", "las"):             # «Esa casa la compro mañana»: puede ser el objeto
            g, n = {"lo": "MS", "la": "FS", "los": "MP", "las": "FP"}[ultimo]
            return not any(x in (g, "C") and y in (n, "N") for x, y in m.sustantivo(bajos[j + 1] if j + 1 < q else previo))
        return True

    def _yo_lo_hice(self, m, t, tokens, bajos, agregar):
        """«Yo compre unos tacos», «Ya pague la luz», «Ayer llegue tarde»: contado por uno mismo, es pasado."""
        w, a, b = tokens[0]
        if w[-1] == "e" and len(w) > 3 and w[1:].islower() and self._inicio_de_oracion(t, a) and self._ya_paso(m, t, tokens, bajos):
            con = w[:-1] + "é"                               # «Compre unos zapatos y me quedaron chicos»
            agregar(a, b, "ortografia", f"Si cuentas algo que ya hiciste, lleva tilde: «{con}» (yo {con.lower()}).",
                    "CTX_TILDE_PRETERITO", [con], "Tilde según el tiempo verbal")
        for i in range(1, len(tokens)):
            w, a, b = tokens[i]
            if len(w) < 4 or not w.islower() or w[-1] != "e" or not self._seguidas(t, tokens, i - 1, i):
                continue
            k = i
            while k > 0 and bajos[k - 1] in _ENTRE_YO and self._seguidas(t, tokens, k - 1, k):
                k -= 1
            guia = bajos[k] if bajos[k] == "ya" and k < i else bajos[k - 1] if k else ""
            if guia not in ("yo", "ya", "ayer", "anoche", "antier", "anteayer", "hoy"):
                continue
            q = k if guia == bajos[k] and guia == "ya" else k - 1
            antes = bajos[q - 1] if q and self._seguidas(t, tokens, q - 1, q) else ""
            if not (q == 0 or self._inicio_de_oracion(t, tokens[q][1]) or t[:tokens[q][1]].rstrip()[-1:] == "," or
                    antes in ("y", "pero", "pues", "entonces", "porque", "ayer", "hoy", "anoche", "bueno")):
                continue
            verbos = m.verbos(w)
            sigue = bajos[i + 1] if i + 1 < len(tokens) and not self._pausa(t, tokens, i, i + 1) else ""
            if not verbos or any(v.clave[2] == "I" for v in verbos) or m.adjetivo(w) or self._info(m, w).cats & FUNCION or sigue in ("usted", "ustedes") or \
                    "!" in t[b:b + 60].split(".")[0] or guia == "ya" and (not sigue or {v.lema for v in verbos} & _YA_BASTA) or \
                    guia == "hoy" and not sigue:
                continue
            con = w[:-1] + "é"
            if any(v.clave[2:6] == "IS1S" for v in m.verbos(con)):
                agregar(a, b, "ortografia", f"Si cuentas algo que ya hiciste, lleva tilde: «{con}» (yo {con}).",
                        "CTX_TILDE_PRETERITO", [con], "Tilde según el tiempo verbal")

    def _ya_paso(self, m, t, tokens, bajos) -> bool:
        """Empieza con un verbo en -e que solo puede ser «usted» o «yo» sin tilde: ¿se está contando algo pasado?"""
        w = bajos[0]
        verbos = m.verbos(w)
        if not verbos or any(v.clave[2] == "I" for v in verbos) or m.sustantivo(w) or m.adjetivo(w) or \
                w in ("entre", "sobre", "ante", "base") or self._info(m, w).cats & FUNCION or \
                not any(v.clave[2:6] == "IS1S" for v in m.verbos(w[:-1] + "é")) or \
                {"usted", "ustedes", "su", "sus", "favor"} & set(bajos) or "!" in t[tokens[0][1]:tokens[-1][2] + 2]:
            return False
        if {"ayer", "anoche", "antier", "anteayer"} & set(bajos) and "que" not in bajos:
            return True
        for j in range(2, len(bajos) - 1):
            if bajos[j] not in ("y", "pero", "porque") or any(x in ("que", "quien", "donde", "como", "si") for x in bajos[1:j]):
                continue
            for k in range(j + 1, min(len(bajos), j + 5)):
                pasado = [v for v in m.verbos(bajos[k]) if v.clave[2:4] in ("IS", "II")]
                if pasado and not m.sustantivo(bajos[k]) and all(v.clave[2:4] in ("IS", "II") for v in m.verbos(bajos[k])):
                    return True
                if bajos[k] not in _ENTRE_YO and not self._info(m, bajos[k]).sust:
                    break
        return False

    def _es_mio(self, m, t, tokens, bajos, k, i, sigue) -> bool:
        """«Me levante tarde», «La deje en la casa»: abre la oración con el pronombre y un verbo en -e."""
        w = bajos[i]
        x = self._info(m, w)
        if x.sust and m.frecuencia(w[:-1] + "é") < 4:
            return False                                     # «La pasaporte se ve largo»: es el sustantivo
        if not x.personas or not self._inicio_de_oracion(t, tokens[k][1]) or bajos[k] in ("se", "os") or \
                bajos[i - 1] in ("las", "los", "la") and ("M" if bajos[i - 1] == "la" else "-") not in {g for g, _ in x.sust} | {"-"}:
            return False
        if any(v.clave[2] == "I" for v in m.verbos(w)) or x.adj:
            return False                                     # «Me siente»: presente
        resto = bajos[i + 1:]
        if w in resto or "o" in resto[:4] or not sigue and "!" in t[tokens[i][2]:tokens[i][2] + 2] or sigue in ("usted", "quien"):
            return False                                     # «Le guste o no», «Le pese a quien le pese»
        if bajos[i - 1] in ("la", "los", "las") and x.sust and bajos[i - 1] != "la":
            return False
        return bool(sigue)

    def _el_al_final(self, t, tokens, bajos, agregar):
        """«Este regalo es para el.» → «para él»: el artículo nunca va al final."""
        for i in range(1, len(tokens)):
            w, a, b = tokens[i]
            if w != "el" or bajos[i - 1] not in _ANTE_EL or not self._seguidas(t, tokens, i - 1, i):
                continue
            detras = t[b:b + 4]
            if re.match(r"\s*(?:[.;?!)»”](?!\.)|$|\n)", detras) or re.match(r",\s", detras) and i + 1 < len(tokens) and (
                    bajos[i + 1] in ("pero", "y", "porque", "aunque", "sino", "que", "como", "cuando", "me", "le", "se", "no")):
                agregar(a, b, "ortografia", "Es el pronombre personal: lleva tilde, «él».", "CTX_TILDE_DIACRITICA", ["él"],
                        "Tilde diacrítica")

    def _pregunta_sin_abrir(self, m, t, tokens, bajos, agregar):
        """«Porque no viniste?» → «¿Por qué…»; «Como estas?» → «¿Cómo»: falta abrir y falta la tilde."""
        a, b = tokens[0][1], tokens[0][2]
        fin = re.match(r"[\s»\"”')]*([?])", t[tokens[-1][2]:])
        if not fin or "¿" in t[max(0, a - 3):tokens[-1][2]] or not self._inicio_de_oracion(t, a) or len(tokens) < 2:
            return
        p = bajos[0]
        if p == "porque" or p == "por" and bajos[1] in ("que", "qué") and self._seguidas(t, tokens, 0, 1):
            if p == "por":
                b = tokens[1][2]
            nuevo = "por qué"
        elif p in _ACENTUADA:
            nuevo = _ACENTUADA[p]
            if p == "que" and (bajos[1] in ("no", "me", "te", "se", "si") and len(tokens) < 4):
                return                                       # «Que no?»: dudoso
            if p in ("cuando", "como", "donde") and "," in t[b:tokens[-1][2]]:
                return                                       # «Cuando llegues, me avisas?»
        elif p in ("para", "de", "con", "en", "desde", "hasta", "a", "por") and bajos[1] in _ACENTUADA and \
                self._seguidas(t, tokens, 0, 1) and (p, bajos[1]) not in (("a", "que"), ("por", "cuando")) and len(tokens) > 2:
            # «Para que lo quieres?» → «¿Para qué»; «Para que vengas?», no
            k = 2
            while k < len(tokens) - 1 and (bajos[k] in _CLITICOS or bajos[k] == "no"):
                k += 1
            if not any(v.clave[2] == "I" for v in m.verbos(bajos[k])) and not (m.sustantivo(bajos[k]) and bajos[1] in (
                    "que", "cual", "cuanto", "cuanta", "cuantos", "cuantas")):
                return
            b, nuevo = tokens[1][2], f"{p} {_ACENTUADA[bajos[1]]}"
        else:
            return
        nuevo = "¿" + nuevo[:1].upper() + nuevo[1:]
        s = bajos[1]
        if p in ("como", "donde", "quien", "adonde") and s in _ESTAR and self._seguidas(t, tokens, 0, 1):
            nuevo, b = f"{nuevo} {_ESTAR[s]}", tokens[1][2]              # «Como estas?»
        agregar(a, b, "puntuacion", "La pregunta se abre con «¿» y su primera palabra lleva tilde.", "CTX_PREGUNTA",
                [nuevo], "Preguntas")


_DE_UNA_SILABA = _conjunto("guio frio crio hizo dijo vino puso trajo quiso pudo supo hubo tuvo anduvo cupo")
_ENTRE = _conjunto("no ya también nunca siempre finalmente además luego después entonces apenas casi solo sólo tampoco jamás")
_TRAS_PASO = _conjunto("con ayer anoche hoy en después aquí ahí allí allá cuando entonces realmente antes luego entre anteayer esa ese") | {""}
_SE_PREGUNTA = _conjunto("""
sé se saber sabes sabe saben sabemos supe supo dime dígame díganme cuéntame cuéntenme dijo dijeron explicó contó vi ver vio
entiendo entendí recuerdo pregunto preguntó pregunté imagino averiguar averigua explícame explicar cuenta adivina sabía a
""")
# Verbos de algo que le pasa a uno: el sujeto va detrás («me gusto la película»)
_LE_PASA = _conjunto("gustar encantar fascinar faltar sobrar llegar costar agradar impactar impresionar resultar")
# Lo que uno no se hace a sí mismo: «me mando un mensaje» es de otra persona
_NO_A_UNO_MISMO = _conjunto("""
mandar prestar invitar ayudar saludar avisar contestar entregar platicar enseñar gritar robar felicitar regañar golpear
acompañar visitar cobrar depositar abandonar asaltar atacar contagiar despedir pagar rechazar bloquear preguntar
solicitar recetar recomendar asignar otorgar contratar multar notificar comentar indicar heredar contactar mostrar adjuntar
proporcionar brindar autorizar aconsejar picar empujar jalar regalar
""")
_PEGADAS_A = {"ala": "a la", "alas": "a las", "alo": "a lo", "ami": "a mí", "ati": "a ti"}
_DE_MOVIMIENTO = _conjunto("""
ir llegar salir venir volver regresar entrar correr caminar pasar llevar subir bajar mandar asistir invitar acompañar viajar
""")
_HORAS_EN_PLURAL = _conjunto("dos tres cuatro cinco seis siete ocho nueve diez once doce 2 3 4 5 6 7 8 9 10 11 12")
_ANTE_BEBE = _conjunto("un mi tu su este ese nuestro al del otro cada primer lindo hermoso pequeño")
_TRAS_BEBE = _conjunto("""
no está esta ya se de del que tiene va es nació llora duerme y con necesita quiere fue ha estaba lloraba dormía tenía nacerá
""") | {""}
_VOY_A_VER = _conjunto("voy vas vamos fui fuiste fuimos ir ibas íbamos vine vinimos venimos vayamos vengan vamos")
_LO_QUE_SE_VE = _conjunto("una un la el los las a mi mis tu tus su sus películas televisión tele fútbol")
_ANTE_VER = _conjunto("que a deja déjame dejame quiero para quería voy vamos puedo puede falta debemos")
_GENTE_CERCANA = _conjunto("""
mamá papá mama papa jefe jefa maestro maestra profe profesor profesora doctor doctora hermano hermana tío tía abuelo abuela
primo prima esposo esposa novio novia amigo amiga vecino vecina cuñado cuñada suegro suegra compañero compañera licenciado
licenciada ingeniero director directora gerente patrón señor señora policía cliente clienta
""")
_LO_QUE_TOCA = _conjunto("parte turno suerte lugar premio asiento grupo equipo maestro maestra profesor profesora examen difícil peor")
_ANTE_COMPUESTA = _conjunto("""
un una mi mis tu tus su sus nuestro nuestra este esta ese esa del al los las unos unas otro otra feliz de con sin nuevo nueva
""")
_LO_QUE_HAY = _conjunto("""
clases clase servicio agua luz tiempo problema problemas junta reunión examen exámenes descuentos descuento fiesta lugar
muchos muchas mucho mucha nada nadie alguien algo más paso permiso transporte camiones misa función boletos dinero
""")
_ANTES_DE_SI_AFIRMATIVO = _conjunto("ahora final hoy ayer pero fin ya vez suerte yo afortunadamente bueno anoche obvio claro")
# «Que dios los bendiga», «gracias a dios», «si dios quiere»; no «el dios griego» ni «Marte, dios de la guerra»
_RE_DIOS = re.compile(
    r"\b(?:(?:gracias a|si|por|que|primero|primeramente|bendito sea|alabado sea|sea por|ay|creo en|cre\w+ en|quiera|con|ante|a) "
    r"(?P<dios>dios)\b(?! (?:de|del|griego|romano|maya|azteca|mexica|que))|"
    r"(?P<dios2>dios) (?:mío|mio|te|los|lo|la|le|nos|me|quiera|quiere|dirá|sabe|santo|es amor|está|bendiga|guarde)\\b)", re.IGNORECASE)
_RE_A_LA_HORA = re.compile(
    r"\b(?:a|de|desde|hasta|para|sobre|tipo|como a|entre) (?P<la>la) (?P<hora>[2-9]|1[0-2]|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)"
    r"(?:(?P<fija> (?:de la (?:mañana|tarde|noche|madrugada)|en punto|y media|y cuarto|[ap]\.? ?m\b|hrs?\b|horas\b)|:\d\d)|(?=\s*(?:[.,;!?]|$|\n)))")
_RE_HABLA_DE_HORAS = re.compile(
    r"\b(?:cita|junta|reunión|clase|vemos|quedamos|lleg\w+|sal\w+|abr\w+|cierr\w+|empiez\w+|empez\w+|comienz\w+|termin\w+|entr\w+|"
    r"hora|mañana|hoy|ayer|noche|tarde|lunes|martes|miércoles|jueves|viernes|sábado|domingo|vuelo|función|misa|partido|consulta)\b",
    re.IGNORECASE)
_POSESIVOS = _conjunto("mi tu su nuestro nuestra un una el")
_AL_LLAMAR = _conjunto("ayer anoche antier anteayer para temprano llorando varias dos tres")
_ME_DEJO = _conjunto("plantado plantada esperando solo sola en sin claro pensando helado helada tirado tirada embarazada")
_TIEMPOS = _conjunto("""
lunes martes miércoles jueves viernes sábado sábados domingo domingos semana semanas mes meses año años día días noche
noches tarde tardes mañana mañanas madrugada vez veces rato ratos momento momentos hora horas minuto minutos segundo
segundos verano invierno otoño primavera fin navidad vacaciones siglo temporada próxima próximo resto siguiente enero
febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre instante mediodía medianoche hoy ayer
""")
_ENTRE_YO = _conjunto("no ya también nunca siempre solo sólo hasta me te le les lo la los las nos se casi apenas")
_YA_BASTA = _conjunto("dejar parar callar olvidar bajar calmar soltar quitar levantar perdonar")
_ANTE_EL = _conjunto("para con de por sin sobre en hacia contra entre según y ni como que ante tras bajo es era eres")
_ESTAR = {"estas": "estás", "esta": "está", "estan": "están", "estás": "estás", "está": "está", "están": "están"}
_ACENTO_INICIAL = dict(zip("aeiou", "áéíóú"))
_CON_OBJETO = _conjunto("toca compra toma busca cocina pinta")
_MUCHOS = _conjunto("todos todas muchos muchas algunos algunas ambos ambas varios varias")
_COSAS_Y_TIEMPOS = _conjunto("dos tres cuatro cinco seis siete ocho nueve diez once doce veces horas días años minutos semanas meses noches tardes mañanas casas cosas partes lados")
