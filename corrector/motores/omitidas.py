"""
Palabras que faltan y verbos mal conjugados.

- Una palabra corta que se quedó en el teclado: «tengo ganas ir» → «ganas de ir», «tengo ir» → «tengo que ir»,
  «de vez cuando», «una las casas», «fin semana», «a través la ventana». Solo los casos en que la oración sin
  esa palabra no puede ser correcta; en general, una palabra que falta no se puede adivinar con reglas.
- Verbos irregulares conjugados como regulares: «se encontra» → «encuentra», «ha tuvido» → «tenido».
"""
import re

from .sintagma import FUNCION

_RE_FIN = re.compile(r"[,;:.!?()«»\"“”—–]")


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


_CON_DE = _conjunto("""
ganas oportunidad posibilidad necesidad intención capacidad costumbre obligación esperanza deseo temor miedo ilusión manera
forma derecho
""")
# «se forma…», «de esta manera evitar…», «por necesidad vender»
_SIN_DE = _conjunto("se que de por esta esa otra misma dicha cualquier tal igual ninguna alguna aquella") | {""}
_CAPAZ = _conjunto("capaz capaces incapaz incapaces")
_UNO = _conjunto("uno una alguno alguna ninguno ninguna cualquiera")
_LOS = _conjunto("los las mis tus sus nuestros nuestras estos estas esos esas aquellos aquellas")
_CANTIDAD = _conjunto("""
par montón docena serie botella vaso taza litro litros kilo kilos gramos botellas vasos tazas docenas pedazo trozo rebanada
millón millones montones centenar centenares
""")
_ARTICULOS = _conjunto("el la los las un una unos unas mi mis tu tus su sus este esta estos estas ese esa nuestro nuestra")
_DIAS = _conjunto("lunes martes miércoles jueves viernes sábado domingo ayer hoy mañana")
# (primera, segunda): la última palabra de la locución pide «de»
_LOCUCIONES = {
    ("a", "través"), ("a", "causa"), ("lo", "largo"), ("en", "vez"), ("en", "lugar"), ("a", "pesar"), ("por", "parte"),
    ("a", "favor"), ("en", "contra"), ("al", "lado"), ("a", "mediados"), ("a", "finales"), ("a", "principios"),
    ("en", "nombre"), ("a", "partir"),
}
_MESES = _conjunto("enero febrero marzo abril mayo junio julio agosto septiembre setiembre octubre noviembre diciembre")
_DE = {                                                      # «fin semana» → «fin de semana»
    "fin fines": "semana año curso", "punto puntos": "vista partida encuentro", "obra obras": "arte teatro",
    "dolor dolores": "cabeza estómago garganta espalda muelas", "sala salas": "espera estar juntas reuniones",
    "luna": "miel", "cuarto cuartos": "baño", "tarjeta tarjetas": "crédito débito presentación",
    "número números": "teléfono cuenta", "código códigos": "barras", "agencia agencias": "viajes",
    "casa casas": "campo empeño", "país países": "origen", "lugar lugares": "trabajo nacimiento origen",
    "fecha fechas": "nacimiento entrega vencimiento", "medio medios": "transporte comunicación",
    "compañero compañera compañeros compañeras": "clase trabajo cuarto piso equipo", "ama amas": "casa",
    "golpe golpes": "estado", "jefe jefes": "estado", "pasta": "dientes", "cepillo cepillos": "dientes",
    "silla sillas": "ruedas", "sentido": "humor", "estado estados": "ánimo", "campo campos": "batalla fútbol",
    "falta": "respeto", "partido partidos": "fútbol béisbol tenis", "dolorcito": "cabeza", "salto": "altura longitud",
    "rueda ruedas conferencia conferencias": "prensa", "línea líneas ruta rutas": "autobús autobuses camiones",
    "copa copas": "vino", "hora horas": "comida clase trabajo", "viaje viajes": "negocios trabajo", "libro libros": "texto cocina",
    "maestro maestra": "primaria matemáticas inglés", "centro centros": "salud trabajo", "ropa": "cama", "lentes": "sol contacto",
    "gafas": "sol", "bloqueador protector": "sol", "boleto boletos": "avión autobús camión", "chofer": "taxi camión",
    "parada paradas": "autobús camión", "cinturón cinturones guardia guardias": "seguridad", "cámara cámaras": "seguridad",
    "puesto puestos": "trabajo", "tienda tiendas": "campaña abarrotes ropa", "caja": "ahorro ahorros", "carta cartas": "amor recomendación",
    "película películas": "terror acción", "vestido": "novia", "dama damas": "honor", "acta actas": "nacimiento matrimonio defunción",
    "ataque ataques": "pánico nervios ansiedad", "equipo equipos": "fútbol trabajo sonido", "cancha canchas balón balones": "fútbol tenis",
    "juego juegos": "mesa video", "regalo regalos fiesta fiestas pastel": "cumpleaños", "árbol": "navidad", "examen": "matemáticas inglés",
    "tarea": "matemáticas inglés español", "gota gotas vaso vasos botella botellas litro litros jarra garrafón": "agua leche",
    "traje trajes": "baño", "permiso": "conducir", "director directora": "escuela cine", "año años": "edad",
    "clase clases": "matemáticas historia inglés español física química", "profesor profesora": "matemáticas inglés historia",
}
_COMPUESTOS = {a: _conjunto(v) for k, v in _DE.items() for a in k.split()}
_ENLAZAN = _conjunto("""
en para cuando si por con a al pronto solo sólo también tampoco se no aún todavía hoy ya desde durante tras según aunque como
mientras después antes entre es hay me te le les nos ante sobre hasta sin quien donde nada nadie todo cabe
""")

# Verbos irregulares que el léxico no trae como error porque existen con otro sentido o no son de una conjugación
_IRREGULARES = {
    "tuvido": "tenido", "hubido": "habido", "pudido": "podido", "supido": "sabido", "quisido": "querido", "hicido": "hecho",
    "vinido": "venido", "dijido": "dicho", "traducí": "traduje", "conducí": "conduje", "producí": "produje",
    "conducieron": "condujeron", "conduciste": "condujiste", "tradució": "tradujo", "traducieron": "tradujeron",
    "producieron": "produjeron", "produció": "produjo", "condució": "condujo", "reducieron": "redujeron", "redució": "redujo",
    "satisfació": "satisfizo", "andaron": "anduvieron",
}


_DE_MASA = _conjunto("agua leche vino cerveza aceite sal carne azúcar harina café jugo pan queso arroz pollo gente ayuda")
_SUBORDINAN = _conjunto("que quien quienes cuando si como donde mientras aunque porque pues cuanto al sin para por según")
_ANTE_NOMBRE = {"a": ("al", "a la", "a los", "a las"), "de": ("del", "de la", "de los", "de las")}
_HORAS = _conjunto("dos tres cuatro cinco seis siete ocho nueve diez once doce 2 3 4 5 6 7 8 9 10 11 12")
_MOMENTOS = _conjunto("mañana tarde noche madrugada")
_SON_VARIOS = _conjunto("mayores mejores peores primeros primeras principales últimos últimas")
_ENTRE_LO_Y_VERBO = _conjunto("no me te se nos le les ya siempre nunca también tampoco realmente")
_PEGADOS_AL_VERBO = _conjunto("me te se nos le les")
_COPULA = _conjunto("es son era eran fue fueron será serán sería sean sea está están estaba estaban estuvo quedó quedaron")
_CUANTIFICAN = _conjunto("semana mes año")
_QUE_PASO = {"semana": ("pasada", "que", "próxima", "anterior", "siguiente", "entrante"),
             "mes": ("pasado", "que", "próximo", "anterior", "siguiente", "entrante"),
             "año": ("pasado", "que", "próximo", "anterior", "siguiente", "entrante")}
_PREPOSICIONES = _conjunto("a de en con por para desde hasta sobre entre contra")
_LLEVAN_DE = _conjunto("dentro fuera cerca lejos debajo encima detrás delante enfrente alrededor")
_CON_PRONOMBRE_NEUTRO = _conjunto("saber hacer entender ver escuchar oír recordar olvidar leer comprar tomar ser comprender imaginar")
_QUIZA_INCOMPLETAS = _MESES | _CUANTIFICAN | _PREPOSICIONES | _LLEVAN_DE | _COPULA | _conjunto("""
hora total uno una lo vez punto poco millón millones lleno llena llenos llenas contra dividido dividida divididos divididas próxima
próximo el la los las
""")


class ReglasOmitidas:
    """Parte de ReglasContexto."""

    def _incompletas(self, m, t, tokens, bajos, agregar):
        """Lo que sin esa palabra no puede ser correcto: «el 11 junio», «a la hora comer», «uno de mejores», «es lo quiero»,
        «son cinco de la tarde», «en mismo lugar», «nos vemos semana que viene», «debajo la mesa»."""
        n = len(tokens)

        def junto(j):
            return 0 <= j < n - 1 and t[tokens[j][2]:tokens[j + 1][1]] == " "

        def falta(j, texto, que, *otras):
            w, a, b = tokens[j]
            opciones = [x[:1].upper() + x[1:] if w[:1].isupper() else x for x in (texto, *otras)]
            agregar(a, b, "gramatica", f"Parece que falta «{que}»: «{opciones[0]}».", "CTX_FALTA_PALABRA", opciones, "Falta una palabra")

        def nombre(j):
            """¿Es un sustantivo sin otra lectura?"""
            if j >= n or not tokens[j][0].islower() or not tokens[j][0].isalpha():
                return False
            x = self._info(m, bajos[j])
            return bajos[j] in _DE_MASA or len(bajos[j]) > 2 and bool(x.sust) and not (
                x.adj or x.participio or "ORG" in x.cats or "I" in x.cats or x.cats & FUNCION or
                any(per != "2" for per, _ in x.personas)) and bajos[j] not in self._NUMEROS_LISTA

        def verbo(j):
            if j >= n or not tokens[j][0].islower():
                return False
            x = self._info(m, bajos[j])
            return bool(x.personas) and (not (x.sust or x.adj or x.participio or "ORG" in x.cats) or bajos[j - 1] in _PEGADOS_AL_VERBO and
                                         junto(j - 1))

        def otra_es_sustantivo(j):
            x = self._info(m, bajos[j]) if j < n else None
            return x is not None and tokens[j][0].islower() and bool(x.sust or x.participio) and not x.personas

        def accion(j):
            """¿Es aquí un verbo? «vemos», «te pago», «salir»."""
            if j < 0:
                return False
            x = self._info(m, bajos[j])
            return bool(x.personas or "I" in x.cats) and (
                not (x.sust or x.adj or x.cats & FUNCION) or junto(j - 1) and bajos[j - 1] in _PEGADOS_AL_VERBO)

        for i in range(n - 1):
            p = bajos[i]
            if p not in _QUIZA_INCOMPLETAS and not p[:1].isdigit():
                continue
            s, hueco = bajos[i + 1], t[tokens[i][2]:tokens[i + 1][1]]
            if hueco in ("% ", " % "):
                if s in _LOS and otra_es_sustantivo(i + 2):  # «el 25 % los encuestados»
                    a, b = tokens[i + 1][1], tokens[i + 1][2]
                    agregar(a, b, "gramatica", f"Parece que falta «de»: «% de {tokens[i + 1][0]}».", "CTX_FALTA_PALABRA",
                            [f"de {tokens[i + 1][0]}"], "Falta una palabra")
                continue
            if hueco != " ":
                continue
            antes = bajos[i - 1] if junto(i - 1) else ""
            otra = bajos[i + 2] if junto(i + 1) else ""
            if p[:1].isdigit():
                if s in _MESES and p.isdigit() and int(p) < 32 and len(p) < 3 and (
                        antes in ("el", "al", "del", "día") or otra in ("de", "del") and i + 3 < n and bajos[i + 3].isdigit()):
                    falta(i, f"{p} de", "de")                # «el 11 junio»
            elif p in _MESES:
                if re.fullmatch(r"(?:19|20)\d\d", s) and antes in ("de", "en", "desde", "hasta"):
                    falta(i, f"{p} de", "de")                # «en mayo 2019»
            elif p == "hora" or p == "punto":
                if (antes == "la" and i > 1 and bajos[i - 2] == "a" if p == "hora" else antes == "a") and (
                        self.es_infinitivo(s) and self._infinitivo_claro(m, s) or re.search(r"[aei]r(?:me|te|se|nos|l[oae]s?)$", s) and
                        not m.sustantivo(s) and s != "parte"):
                    falta(i, f"{p} de", "de")                # «a la hora comer», «a punto irnos»
            elif p == "total":
                if antes == "un" and (s.isdigit() or s in self._NUMEROS_LISTA):
                    falta(i, "total de", "de")
            elif p in ("uno", "una") and s == "de" and (
                    otra in _SON_VARIOS or otra == "más" and i + 3 < n and bajos[i + 3].endswith("s") and self._info(m, bajos[i + 3]).adj):
                art = "los" if p == "uno" else "las"         # «uno de mejores», «una de más caras»
                falta(i + 1, f"de {art}", art)
            elif p == "lo":
                self._falta_que(m, t, tokens, bajos, i, junto, verbo, falta)
            elif p == "a" and s == "vez" and otra != "que":
                agregar(tokens[i][1], tokens[i + 1][2], "gramatica", "Es «a la vez» (al mismo tiempo) o «a veces» (de vez en cuando).",
                        "CTX_FALTA_PALABRA", ["A veces", "A la vez"] if tokens[i][0] == "A" else ["a la vez", "a veces"], "Falta una palabra")
            elif p == "a" and s == "edad" and otra == "de":
                falta(i, "a la", "la")                       # «a edad de 39 años»
            elif p in ("son", "eran", "a") and s in _HORAS and otra == "de" and i + 4 < n and bajos[i + 3] == "la" and \
                    bajos[i + 4] in _MOMENTOS and not (p == "a" and i and re.search(r"\bde(?:sde)?(?: las?)?\s+\S+\s+$", t[:tokens[i][1]])):
                falta(i, f"{p} las", "las")                  # «son cinco de la tarde»
            elif p in _PREPOSICIONES and s in ("mismo", "misma", "mismos", "mismas") and otra and nombre(i + 2):
                k = ("mismo", "misma", "mismos", "mismas").index(s)
                art = ("el", "la", "los", "las")[k]          # «en mismo lugar», «de misma familia»
                falta(i, _ANTE_NOMBRE[p][k] if p in _ANTE_NOMBRE else f"{p} {art}", art)
            elif p in _CUANTIFICAN and s in _QUE_PASO[p] and (s != "que" or otra in ("viene", "entra", "entró", "pasó")):
                art = "la" if p == "semana" else "el"
                if i == 0:                                   # «Semana pasada fuimos»
                    falta(i, f"{art} {p}", art)
                elif antes in ("de", "desde", "hasta", "para", "en", "por") and (i < 2 or bajos[i - 2] != "fin"):
                    falta(i - 1, "del" if antes == "de" and art == "el" else f"{antes} {art}", art)
                elif antes and accion(i - 1):
                    falta(i - 1, f"{antes} {art}", art)      # «nos vemos semana que viene»
            elif p in ("próxima", "próximo") and s in ("semana", "mes", "año", "fin", *_DIAS) and antes:
                art = "la" if p == "próxima" else "el"
                if antes in ("de", "desde", "hasta", "para", "en", "por") or accion(i - 1):
                    falta(i - 1, "del" if antes == "de" and art == "el" else f"{antes} {art}", art)
            elif p == "poco":
                if antes == "un" and nombre(i + 1) and any(num == "S" for _, num in m.sustantivo(s)) and not (
                        i > 1 and set(self._lemas_verbales(m, bajos[i - 2])) & {"ser", "estar", "parecer", "sentir", "volver", "quedar"}):
                    falta(i, "poco de", "de")                # «un poco ejercicio»
            elif p in ("millón", "millones"):
                if nombre(i + 1) and not re.search(r"(?:cient|quinient)[oa]s$|^mil$", s) and any(num in "PN" for _, num in m.sustantivo(s)) and (
                        antes[:1].isdigit() or antes in self._NUMEROS_LISTA or antes in ("un", "varios", "unos", "algunos") or
                        t[tokens[i - 1][2]:tokens[i][1]] == " "):
                    falta(i, f"{p} de", "de")                # «nueve millones habitantes»
            elif p.startswith("llen"):
                if antes in _COPULA and nombre(i + 1):
                    falta(i, f"{p} de", "de")                # «está lleno gente»
            elif p == "vez":
                if s == "en" and otra == "cuando" and antes not in ("de", "que", "otra", "tal", "alguna"):
                    falta(i, "de vez", "de")                 # «lo veo vez en cuando»
            elif p == "contra":
                if s in ("de", "del") and antes not in ("en", "la", "una", "a", "su"):
                    falta(i, "en contra", "en")              # «está contra del aborto»
            elif p.startswith("dividid"):
                if antes in _COPULA and (s in self._NUMEROS_LISTA or s.isdigit()) and s != "un" and otra.endswith("s"):
                    falta(i, f"{p} en", "en")                # «está dividido tres partes»
            elif p in _LLEVAN_DE:
                r = self._grupo_con_det(m, t, tokens, i + 1) if s in _ARTICULOS else None
                x = self._info(m, antes) if antes else None
                if p == "fuera" and not (accion(i - 1) and antes not in ("si", "que")):
                    continue                                 # «como si fuera un adulto»
                if r and r[3] and (r[0] >= n or not junto(r[0] - 1) or bajos[r[0]] in ("y", "porque", "cuando", "para")) and x and (
                        x.personas or x.sust or antes in ("más", "muy", "justo", "por")) and r[3].lower() not in _GENTE | self._TEMPORALES and \
                        not (r[0] < n and bajos[r[0]] == "y"):
                    if s == "el":                            # «dentro el cajón» → «dentro del cajón»
                        agregar(tokens[i][1], tokens[i + 1][2], "gramatica", f"Parece que falta «de»: «{p} del».", "CTX_FALTA_PALABRA",
                                [f"{tokens[i][0]} del"], "Falta una palabra")
                    else:
                        falta(i, f"{p} de", "de")            # «está debajo la mesa»
            elif p in ("el", "la", "los", "las") and antes in _COPULA and s in _PEGADOS_AL_VERBO and otra and verbo(i + 2) and \
                    (antes in ("son", "eran", "fueron")) == p.endswith("s"):
                falta(i, f"{p} que", "que")                  # «son los celos los nos revelan», «es el me gusta»

    def _falta_que(self, m, t, tokens, bajos, i, junto, verbo, falta):
        """«No sé de lo hablas», «es lo quiero», «puedes hacer lo quieras» → «lo que»."""
        j, antes = i + 1, bajos[i - 1] if junto(i - 1) else ""
        if i + 2 < len(tokens) and bajos[i + 1] == "más" and bajos[i + 2] in _PEGADOS_AL_VERBO and junto(i) and junto(i + 1) and \
                verbo(i + 3) and antes != "a":
            falta(i, "lo que", "que")                        # «Lo más me gusta es el mar»
            return
        while j < len(tokens) - 1 and junto(j) and (bajos[j] in _ENTRE_LO_Y_VERBO or bajos[j] == "más" and
                                                    bajos[j + 1] in _PEGADOS_AL_VERBO):
            j += 1
        if not antes or not junto(j - 1) or not verbo(j):
            return
        if antes == "todo" and junto(i - 2):
            antes = bajos[i - 2]
            if antes not in _COPULA and antes not in _PREPOSICIONES:
                return
        if antes in _PREPOSICIONES:
            if bajos[i + 1] != "más":
                falta(i, "lo que", "que")
            return
        previas = bajos[max(0, i - 6):i - 1]
        if set(previas) & _SUBORDINAN or junto(i - 2) and bajos[i - 2] == "lo":
            return                                           # «lo que sabe lo sabe bien», «si no lo eran lo parecían»
        subjuntivo = any(v.clave[2] == "S" for v in m.verbos(bajos[j]))
        if antes in _COPULA or self.es_infinitivo(antes) and not m.sustantivo(antes) and subjuntivo or \
                set(self._lemas_verbales(m, antes)) & _CON_PRONOMBRE_NEUTRO and not self._info(m, antes).sust and antes != "sé":
            falta(i, "lo que", "que", "que lo")

    def _irregulares(self, t, tokens, agregar):
        for w, a, b in tokens:
            p = w.lower()
            if len(p) < 4 or not p.isalpha() or w[1:] != w[1:].lower() or w[:1].isupper() and not self._inicio_de_oracion(t, a):
                continue
            bien = _IRREGULARES.get(p)                       # (los demás los corrige ya el filtro de ortografía)
            if bien:
                bien = bien[:1].upper() + bien[1:] if w[:1].isupper() else bien
                agregar(a, b, "gramatica", f"Verbo irregular mal conjugado: es «{bien}».", "CTX_VERBO_IRREGULAR", [bien],
                        "Verbo mal conjugado")

    def _no_obstante_enlaza(self, resto: str) -> bool:
        """«No obstante pronto se vio…»: conector (con coma); «No obstante las dificultades, siguió»: preposición."""
        m = self._morfo_disponible()
        palabras = re.findall(r"\w+|[,;:.!?]", resto)[:14]
        if not palabras or palabras[0].lower() == "lo":
            return False
        if palabras[0].lower() in _ENLAZAN or m is None:
            return palabras[0].lower() in _ENLAZAN
        for k, w in enumerate(palabras):
            p = w.lower()
            if not p.isalpha() or p in ("que", "cuyo", "cuya"):
                return False
            x = self._info(m, p)
            if x.tercera and not x.sust and not x.adj or k and p in ("es", "fue", "era", "son", "se"):
                return True
        return False

    def _faltan_palabras(self, t, tokens, agregar):
        m = self._morfo_disponible()
        if m is None:
            return

        def poner(k, texto, falta):
            w, a, b = tokens[k]
            agregar(a, b, "gramatica", f"Parece que falta «{falta}»: «{texto}».", "CTX_FALTA_PALABRA", [texto], "Falta una palabra")

        bajos = [x[0].lower() for x in tokens]
        n = len(tokens)
        self._incompletas(m, t, tokens, bajos, agregar)
        for i in range(n - 1):
            p, s = bajos[i], bajos[i + 1]
            if t[tokens[i][2]:tokens[i + 1][1]] != " ":
                continue
            w = tokens[i][0]
            previo = bajos[i - 1] if i and t[tokens[i - 1][2]:tokens[i][1]] == " " else ""
            otra = bajos[i + 2] if i + 2 < n and t[tokens[i + 1][2]:tokens[i + 2][1]] == " " else ""
            infinitivo = s == "ir" or self._infinitivo_claro(m, s)
            if infinitivo:
                if p in _CAPAZ or p in _CON_DE and previo not in _SIN_DE and not (
                        p in ("deseo", "temor", "miedo", "ilusión") and
                        previo not in ("el", "un", "mi", "su", "tu", "tengo", "tiene", "tienes", "tenía", "tienen", "la", "mucho")):
                    poner(i, f"{w} de", "de")                # «tengo ganas ir», «es capaz hacer»
                elif p in ("antes", "después") and previo not in ("", "y", "e", "o", "luego", "u") and \
                        not any(self.es_infinitivo(x) for x in bajos[:i]):
                    poner(i, f"{w} de", "de")                # «antes comer»
                elif any(v.lema == "tener" for v in m.verbos(p)) or p == "hay" and previo != "no":
                    poner(i, f"{w} que", "que")              # «tengo ir», «hay hacer»
                continue
            if p in _UNO and s in _LOS and otra and previo not in ("cada", "ni", "de", "y") and \
                    any(num == "P" for _, num in m.sustantivo(otra)) and all(v.persona == "2" for v in m.verbos(otra)) and \
                    (previo or i == 0):
                poner(i, f"{w} de", "de")                    # «una las casas»
            elif p in _CANTIDAD and previo in ("un", "una", "dos", "tres", "cuatro", "cinco", "medio", "media", "unos") and \
                    m.sustantivo(s) and not m.adjetivo(s) and not m.verbos(s) and (
                        any(num == "P" for _, num in m.sustantivo(s)) or p not in ("par", "docena", "serie", "millón")):
                poner(i, f"{w} de", "de")                    # «un par zapatos»
            elif (previo, p) in _LOCUCIONES and s in _ARTICULOS and not (
                    p in ("lado", "nombre", "largo", "favor") and (i < 2 or bajos[i - 2] not in ("a", "hacia") and p == "largo")):
                if p in ("partir", "parte", "lado", "contra") and m.verbos(otra) and not m.sustantivo(otra) or \
                        p == "partir" and otra not in _FECHAS:
                    continue
                if s == "el":                                # «a través el cristal» → «del»
                    agregar(tokens[i][1], tokens[i + 1][2], "gramatica", f"Parece que falta «de»: «{w} del».",
                            "CTX_FALTA_PALABRA", [f"{w} del"], "Falta una palabra")
                else:
                    poner(i, f"{w} de", "de")
            elif p == "por" and s in ("mañana", "tarde") and previo in _DIAS and otra != "que":
                poner(i, f"{w} la", "la")                    # «el lunes por tarde»
            elif p == "vez" and s == "cuando" and previo == "de":
                poner(i, f"{w} en", "en")
            elif s in _COMPUESTOS.get(p, ()) and tokens[i + 1][0].islower():
                poner(i, f"{w} de", "de")                    # «fin semana»
            elif p in ("todos", "todas") and previo not in _TRAS_PREPOSICION and tokens[i + 1][0].islower() and \
                    len(s) > 3 and s != p and m.sustantivo(s) and not m.verbos(s) and not m.adjetivo(s) and \
                    {(g, num) for g, num in m.sustantivo(s)} <= {("M" if p == "todos" else "F", "P"), ("C", "P")}:
                poner(i, f"{w} {'los' if p == 'todos' else 'las'}", "los" if p == "todos" else "las")


_GENTE = _conjunto("""
gente niño niña niños niñas hombre mujer hombres mujeres señor señora señores hijo hija hijos hermano hermana mamá papá madre padre
abuelo abuela tío tía primo prima amigo amiga amigos vecino vecina maestro maestra profesor doctor policía perro gato familia
""")
_FECHAS = _conjunto("día lunes martes miércoles jueves viernes sábado domingo mes año semana siglo década momento fecha instante")
_TRAS_PREPOSICION = _conjunto("a de en por con para contra entre sobre ante según desde hacia sin y ni")
