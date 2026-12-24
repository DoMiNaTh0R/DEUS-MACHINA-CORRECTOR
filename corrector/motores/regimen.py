"""
Reglas que dependen de lo que pide cada verbo: «que» o «de que», la preposición que lleva delante de
un infinitivo y el subjuntivo («quiero que vengas», «si tuviera»).

Usan el léxico (Morfologia) para reconocer cualquier forma de cada verbo; sin él no marcan nada.
Solo se señalan los casos en los que el verbo no admite otra construcción: «dudar que» y «dudar de
que», «informar que» e «informar de que», «dejar hacer» y «dejar de hacer» son todas correctas.
"""
import re

from .concordancia import _DET, _NUMERALES

_SIN_TILDE = str.maketrans("áéíóú", "aeiou")


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


def _igualar(original: str, sugerencia: str) -> str:
    return sugerencia[:1].upper() + sugerencia[1:] if original[:1].isupper() else sugerencia


def _con_ese(forma: str) -> list[str]:
    """«tuviera» → [«tuviera», «tuviese»]: las dos formas del imperfecto de subjuntivo."""
    x = re.search(r"r(a|as|an|amos)$", forma)
    return [forma, forma[:x.start()] + "s" + x.group(1).replace("a", "e", 1)] if x and len(forma) > 4 else [forma]


_RE_CLITICOS = re.compile(r"(?:me|te|se|nos|os)?(?:me|te|se|nos|os|lo|la|los|las|le|les)$")
_CLITICOS = _conjunto("me te se nos os le les lo la los las")
_REFLEXIVO = {"me": ("1", "S"), "te": ("2", "S"), "nos": ("1", "P"), "os": ("2", "P")}
# Lo que puede ir entre «que» y el verbo sin ser el sujeto
_ANTES_DEL_VERBO = _conjunto("así no ya también tampoco nunca jamás siempre todavía aún casi solo sólo me te se nos os le "
                             "les lo hoy ayer mañana ahora luego pronto aquí allí realmente")
_PRONOMBRES = _conjunto("yo tú él ella usted nosotros nosotras vosotros vosotras ellos ellas ustedes uno alguien nadie "
                        "todos todas todo nada algo esto eso aquello")
_COMPARATIVOS = _conjunto("más menos tan tanto igual mayor menor mejor peor")

# ------------------------------------------------------------------ dequeísmo
# Verbos cuyo «que» nunca lleva «de» delante
_SIN_DE = _conjunto("""
pensar creer opinar considerar suponer imaginar decir afirmar asegurar comentar señalar indicar manifestar declarar
aclarar explicar sostener negar reconocer admitir confesar anunciar contar asumir aceptar saber sentir ver oír notar
observar entender comprender esperar desear querer temer resultar parecer ocurrir suceder demostrar confirmar revelar
descubrir añadir agregar responder contestar insinuar sugerir proponer recomendar aconsejar pedir solicitar exigir
ordenar mandar prohibir permitir impedir evitar lograr conseguir necesitar preferir intentar procurar prometer jurar
recordar olvidar concluir deducir calcular estimar prever pronosticar sospechar intuir subrayar destacar resaltar
recalcar precisar matizar defender alegar argumentar argüir replicar exclamar gritar escribir publicar informar
constatar comprobar averiguar significar implicar suponer juzgar lamentar decidir acordar establecer determinar estipular
""") - {"informar"}                                          # «informar de que» es correcto
# Con «me», «te», «se»… son otro verbo que sí lleva «de»: «se aseguró de que», «me olvidé de que»
_PRONOMINALES_CON_DE = _conjunto("asegurar olvidar acordar")
_ADJETIVOS_QUE = _conjunto("""
posible probable imposible improbable necesario preciso importante evidente obvio cierto claro lógico normal natural
indudable innegable conveniente raro extraño curioso sabido increíble verdad mentira falso lamentable indispensable
imprescindible fundamental esencial patente notorio inevitable
""")
# «de que» = «de qué» («sabe de que habla») o parte de otra construcción: no es dequeísmo
_DE_QUE_PREGUNTA = _conjunto("""
manera modo forma lado color tamaño parte tipo clase trata trataba tratan trataban tratará tratar iba va van iban habla
hablas hablan hablo hablaba hablaban hablamos hablar sirve sirven depende dependen vive viven está estaba están estaban
murió reír reírse ríe ríen
""")

# «no sabía de qué estaban hablando», «dijo de qué iba a tratar»
_DE_ALGO = _conjunto("hablando charlando discutiendo tratando riendo conversando platicando viviendo muriendo huyendo")
_DE_ALGO_LEMAS = _conjunto("hablar tratar vivir ir morir reír servir disfrazar charlar platicar conversar acusar")

# ------------------------------------------------------------------ queísmo
_PRONOMINALES_QUE = _conjunto("""
alegrar enterar olvidar arrepentir convencer percatar quejar cerciorar jactar avergonzar vanagloriar sorprender
asombrar acordar asegurar fiar
""")
# En tercera persona «se acordó que» (pactaron), «se aseguró que» (dijeron) y «se sorprendió» no cuentan
_SE_IMPERSONAL = _conjunto("acordar asegurar sorprender asombrar")
_AFECTA_QUE = _conjunto("alegrar sorprender asombrar avergonzar")
_ADJETIVOS_DE_QUE = {                                        # con «estar» y parecidos
    "seguro", "convencido", "contento", "orgulloso", "harto", "cansado", "encantado", "satisfecho", "consciente",
    "temeroso", "deseoso", "ansioso", "persuadido", "partidario"}
_CON_SER = {"consciente", "partidario"}                      # «es seguro que viene» es correcto
_ESTADO = _conjunto("estar sentir mostrar quedar declarar manifestar confesar decir parecer")
_NOMBRES_SUBJ = _conjunto("""
posibilidad probabilidad riesgo peligro miedo temor esperanza condición intención necesidad deseo caso supuesto
hipótesis propósito objetivo pretexto excusa hecho idea hora
""")
_NOMBRES_TENER = _conjunto("""
sensación impresión certeza seguridad convicción intuición sospecha esperanza creencia suerte presentimiento
corazonada garantía miedo temor ganas
""")
_LOCUCIONES_QUE = {                                          # …que → …de que
    ("a", "condición"), ("la", "condición"), ("el", "caso"), ("el", "supuesto"), ("el", "pretexto"),
    ("la", "excusa"), ("el", "fin"), ("el", "propósito"), ("el", "objetivo"), ("en", "vista"), ("la", "esperanza"),
    ("a", "sabiendas"), ("a", "causa"),
}

# ------------------------------------------------------------------ preposición delante de infinitivo
_PIDE_A = _conjunto("""
empezar comenzar volver aprender ayudar obligar invitar enseñar llegar incitar forzar proceder tender contribuir
aspirar renunciar atrever venir animar acceder
""")
_PIDE_A_REFLEXIVO = _conjunto("negar dedicar limitar resignar resistir apresurar arriesgar disponer comprometer aventurar")
_PIDE_A_YO = _conjunto("decidir acostumbrar")                # «se decidió hacer una fiesta» es correcto
_PIDE_DE = _conjunto("acabar tratar cesar")
_PIDE_DE_REFLEXIVO = _conjunto("acordar olvidar encargar arrepentir ocupar cansar")
_PIDE_EN = _conjunto("consistir insistir tardar")
_PIDE_CON = _conjunto("soñar")
_ADJ_A = _conjunto("dispuesto dispuesta dispuestos dispuestas acostumbrado acostumbrada acostumbrados acostumbradas")
_ADJ_DE = _conjunto("capaz capaces incapaz incapaces")
_SER_TRAS_DEJAR = _conjunto("ser existir funcionar haber pertenecer depender")
# preposición equivocada delante de infinitivo: lema → (buena, equivocadas)
_CAMBIADA_INF = {
    "empezar": ("a", "de en"), "comenzar": ("a", "de en"), "ayudar": ("a", "de en"), "aprender": ("a", "de en"),
    "enseñar": ("a", "de en"), "obligar": ("a", "de en"), "invitar": ("a", "de en"), "atrever": ("a", "de en por"),
    "negar": ("a", "de en por"), "dedicar": ("a", "de en por"), "dejar": ("de", "a en"), "tratar": ("de", "a en por"),
    "insistir": ("en", "a de"), "consistir": ("en", "a de con por"), "tender": ("a", "de en"),
    "acabar": ("de", "a en"), "terminar": ("de", "a"), "cesar": ("de", "a en"),
    "acostumbrar": ("a", "en"), "animar": ("a", "de en"), "forzar": ("a", "de en"), "condenar": ("a", "de en"),
    "contribuir": ("a", "de en"), "aspirar": ("a", "de en por"), "renunciar": ("a", "de en"), "acceder": ("a", "de en"),
    "incitar": ("a", "de en"), "impulsar": ("a", "de en"), "llegar": ("a", "en"), "volver": ("a", "en"),
    "disponer": ("a", "de en por"), "limitar": ("a", "de en por"), "resistir": ("a", "de en"),
    "resignar": ("a", "de en"), "arriesgar": ("a", "de en"), "apresurar": ("a", "de"), "decidir": ("a", "de en"),
    "poner": ("a", "de en"), "aventurar": ("a", "de"), "comprometer": ("a", "de"),
    "acordar": ("de", "a en por"), "olvidar": ("de", "a en por"), "encargar": ("de", "a en por"),
    "arrepentir": ("de", "a en"), "cansar": ("de", "a en"), "alegrar": ("de", "a en"), "avergonzar": ("de", "a en"),
    "hartar": ("de", "en"), "abstener": ("de", "a en"), "jactar": ("de", "a en con por"), "librar": ("de", "a en"),
    "tardar": ("en", "a de con"), "vacilar": ("en", "a de"), "confiar": ("en", "a de con por"),
    "empeñar": ("en", "a de con por"), "obstinar": ("en", "a de con por"), "persistir": ("en", "a de con"),
    "esforzar": ("por", "a de"), "optar": ("por", "de en"), "abogar": ("por", "a de en"),
    "amenazar": ("con", "a de en"), "bastar": ("con", "a en"), "conformar": ("con", "a de en"), "contentar": ("con", "a en"),
}
# De los de arriba, los que piden esa preposición solo con pronombre: «se limitó a leer», «me acordé de ir»
_DE_DAR = _conjunto("dar ofrecer vender ceder conceder otorgar negar permitir abrir")
# Con participio solo cuentan estos: «obligado de pagar», «condenado en pagar» (y no «cansado a…», «puesto en»)
_CAMBIADA_PARTICIPIO = _conjunto("obligar invitar condenar forzar acostumbrar empeñar resignar animar tratar")
_CAMBIADA_REFLEXIVO = _conjunto("""
negar dedicar disponer limitar resistir resignar arriesgar apresurar decidir poner aventurar comprometer acordar olvidar
encargar arrepentir cansar alegrar avergonzar hartar jactar librar empeñar obstinar esforzar conformar contentar
""")
# preposición equivocada delante de cualquier cosa
_CAMBIADA = {
    "consistir": ("en", "de con a por"), "insistir": ("en", "de"), "basar": ("en", "de a"), "soñar": ("con", "de"),
    "depender": ("de", "en a con"), "pertenecer": ("a", "de en"), "carecer": ("de", "a en con"),
}
# Ante «que» solo cabe una: «se fijó en que», «confío en que», «se acostumbró a que»
_CAMBIADA_QUE = {
    "confiar": ("en", "a con"), "insistir": ("en", "a de con"), "fijar": ("en", "de con a"), "acostumbrar": ("a", "en de con"),
    "oponer": ("a", "en de con"), "referir": ("a", "en de con"), "abogar": ("por", "en de a"),
}
# Infinitivos que también figuran como sustantivos, pero que casi siempre son verbos
_INFINITIVOS_CLAROS = _conjunto("""
ser haber poder deber saber ver decir parecer entender cantar querer despertar cultivar amanecer atardecer anochecer devenir
escalar articular anular andar valer plantar especular conciliar tutelar talar intercalar jubilar rotular gesticular proceder
""")
_LUGARES_JUNTO = _conjunto("""
ventana puerta mesa piscina sepultura tumba río mar lago laguna casa iglesia calle carretera árbol camino pared muro cama fuego
hoguera chimenea playa estación hotel parque plaza edificio fuente escalera entrada salida balcón orilla costa puente torre
castillo templo catedral escuela hospital aeropuerto puerto cocina jardín coche carro auto sofá silla sillón escritorio lámpara
teléfono televisor barra mostrador esquina acera banqueta vía vías verja reja valla estufa horno especie estatua cruz altar
""")
_COMPARADOS = _conjunto("superior superiores inferior inferiores")
# «junto a la puerta» (lugar) o «junto con sus amigos» (compañía)
_DE_LUGAR = _conjunto("""
estar sentar situar ubicar construir parar dormir vivir quedar colocar poner esperar detener acostar aparcar estacionar pasar
caminar acomodar arrodillar encontrar enterrar hallar levantar
""")
_TONICOS = _conjunto("mí ti él ella ellos ellas nosotros nosotras usted ustedes")
_VARIOS = _conjunto("otros otras varios varias numerosos numerosas algunos algunas muchos muchas diversos diversas dos tres cuatro cinco seis siete ocho nueve diez")
_DE_TIEMPO = _conjunto("""
vez veces edad año años mes meses día días semana semanas hora horas minuto minutos siglo década momento momentos época final
finales principio principios mediados inicio inicios mañana tarde noche actualidad larga postre par partir través pesar menudo
fuerza distancia tiempo lunes martes miércoles jueves viernes sábado domingo rato instante
""")
# Convertirse «a» una religión, una causa o una unidad; en lo demás, «en»
_SE_CONVIERTE_A = _conjunto("""
fe islam religión iglesia causa doctrina ideas verdad señor dios cristo jesús jesucristo evangelio luz bien idioma idiomas
euro euros dólar dólares peso pesos peseta pesetas metro metros kilómetros litros grados kilos formato texto binario decimal
moneda sistema escala unidades vista izquierda derecha lengua español inglés
""")
# «Se trata a una serie de…»: es «se trata de»
_COSAS = _conjunto("""
serie tipo especie forma zona cuestión problema caso conjunto sistema proyecto obra libro película novela proceso programa método
técnica edificio lugar sitio región área isla ciudad pueblo planta enfermedad empresa producto servicio plan modelo grupo moneda
modalidad concepto fenómeno término juego tema asunto cambio hecho situación medida actividad documento palabra canción
""")
_METAS = _conjunto("objetivo fin propósito intención finalidad idea misión meta ventaja tarea")
_RE_LO_CONVIERTE = re.compile(r"(?:se|me|te|nos|l[oa]s?)$")
# «depende en este caso de…», «depende a su vez de…»: el complemento con «de» viene después
_ENTRE_DEPENDER = _conjunto("""
actualidad momento momentos caso casos medida parte sentido instancia grado fondo realidad principio cambio vez veces
menudo época ocasión ocasiones mayoría situación día proporción
""")
_LOCUCIONES_PREP = {                                         # palabras: (buena, equivocadas)
    ("a", "través"): ("de", "a en con por"), ("en", "vez"): ("de", "a en por con"),
    ("a", "causa"): ("de", "a en por con"), ("a", "diferencia"): ("de", "a con en"), ("con", "motivo"): ("de", "a en"),
}

# ------------------------------------------------------------------ subjuntivo
_PIDE_SUBJUNTIVO = _conjunto("""
querer desear preferir necesitar pedir exigir ordenar mandar prohibir permitir impedir evitar lograr conseguir dejar
hacer rogar suplicar recomendar aconsejar proponer procurar intentar esperar
""")
_NEGADO_SUBJUNTIVO = _conjunto("creer pensar parecer opinar imaginar suponer considerar")
_GUSTAR = _conjunto("gustar encantar molestar extrañar sorprender alegrar disgustar entristecer importar convenir")
_ADJETIVOS_SUBJUNTIVO = _conjunto("""
posible probable imposible improbable necesario preciso importante conveniente lógico normal natural raro extraño justo
injusto esencial fundamental imprescindible indispensable vital deseable aconsejable recomendable preferible urgente
difícil lástima pena vergüenza dudoso inaceptable intolerable admirable terrible horrible triste maravilloso genial
suficiente común habitual frecuente inevitable inútil absurdo ridículo sorprendente asombroso comprensible aceptable
increíble mejor bueno malo
""")
_GATILLO_SI = _conjunto("""
saber preguntar ver dudar ignorar decir averiguar comprobar mirar decidir explicar contar recordar entender adivinar
imaginar pensar considerar verificar discutir debatir
""")


class ReglasRegimen:
    """Parte de ReglasContexto (usa self._valida, self.es_infinitivo, self._pausa…)."""

    # ------------------------------------------------------------------ ayudas
    def _lemas_verbales(self, m, palabra: str) -> dict[str, str]:
        """{lema: tipo} de las lecturas verbales (V conjugado, I infinitivo, G gerundio, P
        participio); también con pronombres pegados: «acordarme», «dándose»."""
        cache = self._cache_lemas
        r = cache.get(palabra)
        if r is None:
            r = self._lemas_de(m, palabra)
            if not r and len(palabra) > 3:
                x = _RE_CLITICOS.search(palabra)
                if x and len(palabra) - len(x.group()) >= 2:
                    base = palabra[:x.start()].translate(_SIN_TILDE)
                    r = {k: v for k, v in self._lemas_de(m, base).items() if v in "IGV"}
            if len(cache) > 100_000:
                cache.clear()
            cache[palabra] = r
        return r

    @staticmethod
    def _lemas_de(m, palabra) -> dict[str, str]:
        r = {}
        for l in m.lecturas(palabra):
            if "|" not in l:
                continue
            rasgos, lema = l.split("|", 1)
            tipo = "I" if rasgos == "N" else rasgos[0]
            if tipo in "VIGP" and r.get(lema) != "V":
                r[lema] = tipo
        return r

    @staticmethod
    def _en_pregunta(t, i) -> bool:
        k = t.rfind("¿", max(0, i - 300), i)
        return k >= 0 and "?" not in t[k:i]

    def _parece_sustantivo(self, m, tokens, bajos, i) -> bool:
        """«la espera de que», «una gran base de», «Trato hecho»: tiene lectura de sustantivo y nada
        delante dice que aquí sea verbo («Narváez espera», «me cuenta», «no cree», «ha afirmado»)."""
        if not m.sustantivo(bajos[i]):
            return False
        if i == 0:
            return True
        w, p = tokens[i - 1][0], bajos[i - 1]
        if len(p) > 2 and p not in _DET and m.sustantivo(p) and not m.adjetivo(p) and not m.verbos(p):
            return False                                     # «el veneno deja a ser…»: tras un sustantivo, un verbo
        return not (p in _CLITICOS - {"la", "las", "los", "lo"} or p in _PRONOMBRES or p in ("no", "que", "y", "también") or
                    w[:1].isupper() and i > 1 or w[:1].isupper() and not self._valida(p) or
                    "haber" in self._lemas_de(m, p))

    def _conjugado(self, m, p) -> bool:
        return any(True for _ in m.verbos(p))

    def _reflexivo(self, m, bajos, i) -> str:
        """El pronombre de «me acuerdo», «se niega», «nos dedicamos» si concuerda con el verbo i
        («me aseguró» no: es «él a mí»); con infinitivo o gerundio, el que lleve pegado."""
        p = bajos[i]
        x = _RE_CLITICOS.search(p) if not m.lecturas(p) else None
        if x:
            return x.group()[:3] if x.group().startswith("nos") else x.group()[:2]
        k = i - 1
        if k >= 0 and self._lemas_de(m, bajos[k]).keys() & {"haber", "estar", "ir", "poder", "querer"}:
            p, k = bajos[k], k - 1                           # «se ha negado», «me voy a olvidar»
        if k < 0:
            return ""
        c = bajos[k]
        if c == "se":
            return "se" if any(v.persona in "30" for v in m.verbos(p)) else ""
        if c in _REFLEXIVO and any((v.persona, v.numero) == _REFLEXIVO[c] for v in m.verbos(p)):
            return c
        return ""

    def _fin_sintagma(self, m, t, tokens, bajos, i):
        """Tras un determinante en i, el índice donde acaba «los vecinos nuevos de la calle»; None si
        no se entiende."""
        n, j = len(bajos), i + 1
        while j < n and j - i < 4 and (bajos[j] in _DET or bajos[j] in _NUMERALES or bajos[j].isdigit()):
            j += 1
        if j >= n or self._pausa(t, tokens, j - 1, j):
            return None
        if j > i + 1 and bajos[j - 1] in _NUMERALES and self._conjugado(m, bajos[j]) and not m.sustantivo(bajos[j]):
            return j                                         # «las dos tienen»
        if tokens[j][0][:1].isupper():
            return self._fin_nombre(t, tokens, bajos, j)
        if j + 1 < n and m.adjetivo(bajos[j]) and not m.sustantivo(bajos[j]) and m.sustantivo(bajos[j + 1]):
            j += 1                                           # «los grandes problemas»
        if not m.sustantivo(bajos[j]) and not m.adjetivo(bajos[j]):
            return None
        j += 1
        while j < n and not self._pausa(t, tokens, j - 1, j):
            p = bajos[j]
            if p in ("de", "del"):
                k = j + 1
                if k < n and bajos[k] in _DET:
                    k += 1
                if k < n and tokens[k][0][:1].isupper():
                    j = self._fin_nombre(t, tokens, bajos, k)
                    continue
                if k < n and m.sustantivo(bajos[k]):
                    j = k + 1
                    continue
                return None
            if m.adjetivo(p) and not self._conjugado(m, p):
                j += 1
                continue
            break
        return j

    def _fin_nombre(self, t, tokens, bajos, j) -> int:
        """Índice tras un nombre propio: «Juan», «María de la Luz», «San José»."""
        n = len(bajos)
        j += 1
        while j < n and not self._pausa(t, tokens, j - 1, j):
            if tokens[j][0][:1].isupper():
                j += 1
            elif bajos[j] in ("de", "del", "y") and any(
                    k < n and tokens[k][0][:1].isupper() for k in ((j + 1,) if bajos[j] != "de" else (j + 1, j + 2))):
                j += 1 if tokens[j + 1][0][:1].isupper() else 2
            else:
                break
        return min(j, n)

    def _verbo_tras(self, m, t, tokens, bajos, k, maximo=9):
        """Índice del verbo conjugado de la oración que empieza en k, saltando «no», pronombres,
        adverbios y el sujeto («que tus hermanos no lo sepan»); None si no se ve claro."""
        n, i, sujeto = len(bajos), k, False
        while i < n and i - k < maximo:
            if i > k and self._pausa(t, tokens, i - 1, i):
                return None
            p, w = bajos[i], tokens[i][0]
            if p == "como":
                return None                                  # «es probable que, como dice…»
            if p in _ANTES_DEL_VERBO or p.endswith("mente"):
                i += 1
            elif p in ("la", "los", "las") and i + 1 < n and self._conjugado(m, bajos[i + 1]) and \
                    not m.sustantivo(bajos[i + 1]) and not m.adjetivo(bajos[i + 1]):
                i += 1                                       # «que la visiten»
            elif p in ("estas", "esta", "estan") and i + 1 < n and not self._pausa(t, tokens, i, i + 1) and (
                    bajos[i + 1] in ("bien", "mal", "aquí", "ahí", "allí", "en", "muy", "listo", "lista", "listos", "listas") or
                    bajos[i + 1].endswith("ndo")):
                return i                                     # «espero que estas bien»: falta la tilde de «estás»
            elif p in _DET and p not in ("al", "del") and not sujeto:
                i, sujeto = self._fin_sintagma(m, t, tokens, bajos, i), True
                if i is None:
                    return None
            elif p in _PRONOMBRES and not sujeto:
                i, sujeto = i + 1, True
            elif w[:1].isupper() and not sujeto and i > 0:
                i, sujeto = self._fin_nombre(t, tokens, bajos, i), True
            else:
                return i if self._conjugado(m, p) else None
        return None

    def _a_subjuntivo(self, m, p) -> str | None:
        """«viene» → «venga», «tenía» → «tuviera»; None si ya puede ser subjuntivo o no es verbo."""
        if p in ("estas", "esta", "estan"):
            return {"estas": "estés", "esta": "esté", "estan": "estén"}[p]
        verbos = m.verbos(p)
        if not verbos or any(v.clave[2] == "S" or v.clave[2:5] == "M03" for v in verbos):
            return None
        for v in verbos:
            if v.clave[2] == "I" and v.lema != "podrir":
                tiempo = "P" if v.clave[3] in "PF" else "I"
                forma = m.flexionar(v.lema, v.clave[:2] + "S" + tiempo + v.clave[4:])
                if forma is None and v.clave[4:6] in ("1S", "2S"):         # la 1.ª es igual a la 3.ª y la 2.ª añade -s
                    forma = m.flexionar(v.lema, v.clave[:2] + "S" + tiempo + "3" + v.clave[5:])
                    forma = forma and forma + ("s" if v.clave[4] == "2" else "")
                if forma and forma != p:
                    return forma
        return None

    # ------------------------------------------------------------------ entrada
    def _regimen(self, t, tokens, agregar):
        m = self._morfo_disponible()
        if m is None or len(tokens) < 3:
            return
        bajos = [w.lower() for w, _, _ in tokens]
        self._de_que(m, t, tokens, bajos, agregar)
        self._falta_de_que(m, t, tokens, bajos, agregar)
        self._preposicion_infinitivo(m, t, tokens, bajos, agregar)
        self._preposicion_cambiada(m, t, tokens, bajos, agregar)
        self._modo(m, t, tokens, bajos, agregar)
        self._si_condicional(m, t, tokens, bajos, agregar)

    # ------------------------------------------------------------------ «pienso de que»
    def _de_que(self, m, t, tokens, bajos, agregar):
        n = len(bajos)
        for i in range(n - 2):
            if bajos[i + 1] != "de" or bajos[i + 2] != "que" or self._pausa(t, tokens, i, i + 2):
                continue
            p = bajos[i]
            sigue = bajos[i + 4] if i + 4 < n else ""
            if i + 3 < n and bajos[i + 3] in _DE_QUE_PREGUNTA and not (
                    bajos[i + 3].startswith("est") and ("saber" not in self._lemas_verbales(m, p) or
                                                        sigue.endswith("ndo") and sigue not in _DE_ALGO)) and not (
                    bajos[i + 3] in ("va", "van", "iba", "iban") and sigue == "a" and i + 5 < n and
                    not self._lemas_verbales(m, bajos[i + 5]).keys() & _DE_ALGO_LEMAS):
                continue                                     # («no dijo de qué iba» sí es pregunta; «dijo de que iba a ir», no)
            corte = i
            while corte > max(0, i - 5) and not self._pausa(t, tokens, corte - 1, corte):
                corte -= 1
            previos = bajos[corte:i]
            if self._opina_de_algo(m, bajos, i, previos):
                continue                                     # «eso que dicen de que…», «¿qué opinas de que…?»
            lemas = self._lemas_verbales(m, p)
            mal = False
            if lemas.keys() & _SIN_DE and (i == 0 and p in ("pienso", "creo", "opino", "digo", "supongo") or
                                           not self._parece_sustantivo(m, tokens, bajos, i)):
                mal = not (lemas.keys() & _PRONOMINALES_CON_DE and self._reflexivo(m, bajos, i))
                if lemas.keys() & {"ver", "sentir", "contar"} and self._reflexivo(m, bajos, i):
                    mal = False
                if "P" in lemas.values() and not self._participio_verbal(m, bajos, i):
                    mal = False                              # «la noticia esperada de que…»
            elif p in _ADJETIVOS_QUE:
                k = i - 1
                while k >= 0 and (bajos[k] in ("muy", "más", "tan", "bastante", "poco", "casi", "un", "una", "también", "ya",
                                               "siempre", "todavía", "aún") or bajos[k].endswith("mente")):
                    k -= 1
                mal = k >= 0 and bool(self._lemas_verbales(m, bajos[k]).keys() & {"ser", "parecer", "resultar", "estar"})
            elif p == "cuenta" and i >= 2 and bajos[i - 1] == "en" and any(
                    self._lemas_verbales(m, x).keys() & {"tener", "tomar", "llevar"} for x in bajos[max(0, i - 4):i - 1]):
                mal = True                                   # «teniendo en cuenta de que»
            if mal:
                agregar(tokens[i + 1][1], tokens[i + 2][2], "gramatica",
                        f"Dequeísmo: «{tokens[i][0]}» no lleva «de» delante de «que».", "CTX_DEQUEISMO", ["que"],
                        "Dequeísmo y queísmo")

    def _opina_de_algo(self, m, bajos, i, previos) -> bool:
        """¿El «de que» que sigue al verbo i es «acerca de que»? «Eso que dicen de que…», «¿qué opinas de que…?»"""
        for k, x in enumerate(previos):
            tras = previos[k - 1] if k else ""
            if x == "qué" and tras not in ("por", "para") or \
                    x in ("cómo", "eso", "esto", "algo", "nada", "mucho", "poco") and k >= len(previos) - 3:
                return True
            if x == "que" and k >= len(previos) - 3:
                if tras in ("lo", "por", "con", "así", "ya", "es") and k >= 2 and previos[k - 2] in ("por", "con") or \
                        tras in ("así", "ya", "porque"):
                    continue                                 # «por lo que consideraban que era…»
                verbos = m.verbos(bajos[i])
                if verbos and all(v.clave[2] == "S" for v in verbos):
                    continue                                 # «que afirme que…», «hacer que piensen que…»
                if tras in ("los", "las", "quienes", "el", "la") and k == len(previos) - 1 and any(
                        v.persona == "3" and v.numero == ("P" if tras.endswith("s") else "S") for v in verbos):
                    continue                                 # «los que creen que…»: ellos son los que creen
                return True
        return False

    def _participio_verbal(self, m, bajos, i) -> bool:
        """«ha dicho», «es sabido», «fue confirmado» (y no «la noticia dada»)."""
        return any(self._lemas_de(m, x).keys() & {"haber", "ser"} for x in bajos[max(0, i - 2):i])

    # ------------------------------------------------------------------ «me alegro que»
    def _falta_de_que(self, m, t, tokens, bajos, agregar):
        n = len(bajos)

        def marcar(i, expresion):
            agregar(tokens[i][1], tokens[i][2], "gramatica",
                    f"Queísmo: se dice «{expresion} de que», con «de».", "CTX_QUEISMO", ["de que"],
                    "Dequeísmo y queísmo")

        for i in range(1, n - 1):
            if bajos[i] != "que" or self._pausa(t, tokens, i - 1, i):
                continue
            p = bajos[i - 1]
            previo = bajos[i - 2] if i >= 2 else ""
            lemas = self._lemas_verbales(m, p)
            if p == "pesar" and previo == "a":
                marcar(i, "a pesar")                         # «a pesar que llovía»: siempre lleva «de»
                continue
            # «darse cuenta que», «se ha dado cuenta que»
            if p == "cuenta" and "dar" in self._lemas_verbales(m, previo):
                marcar(i, f"{tokens[i - 2][0]} cuenta")
                continue
            if p == "duda" and any(self._lemas_verbales(m, x).keys() & {"haber", "caber"} for x in bajos[max(0, i - 4):i - 1]):
                marcar(i, "duda")                            # «no cabe la menor duda que»
                continue
            # «me alegro que», «se enteró que», «arrepentirse que»
            pronominal = lemas.keys() & _PRONOMINALES_QUE
            if pronominal and "P" not in lemas.values():
                c = self._reflexivo(m, bajos, i - 1)
                antes = bajos[i - 3] if i >= 3 else ""
                if c == "me" and pronominal & _AFECTA_QUE and any(v.persona == "3" for v in m.verbos(p)):
                    continue                                 # «me sorprendería que viniera»: es lo que sorprende
                if c and not (c in ("se", "sel") and (pronominal & _SE_IMPERSONAL or antes == "se")) and \
                        not (previo in ("me", "te", "le", "les", "nos") and antes == "se"):
                    marcar(i, f"{tokens[i - 2][0].lower()} {p}" if previo in _CLITICOS else p)   # «se me olvidó que» sí
                    continue
            # «está totalmente seguro que», «se mostró convencido que»
            singular = re.sub(r"(?:as|a|os)$", "o", p)
            singular = singular[:-1] if singular.endswith("ntes") else singular
            if singular in _ADJETIVOS_DE_QUE:
                k = i - 2
                while k >= 0 and (bajos[k] in ("muy", "bastante", "casi", "ya", "también", "todavía", "no", "poco", "usted",
                                               "ustedes", "tú") or bajos[k].endswith("mente")):
                    k -= 1
                verbo = self._lemas_verbales(m, bajos[k]).keys() if k >= 0 else set()
                comparado = any(x in _COMPARATIVOS for x in bajos[max(0, i - 4):i - 1])
                if not comparado and (verbo & _ESTADO or singular in _CON_SER and "ser" in verbo or
                                      singular == "convencido" and (k < 0 or not m.sustantivo(bajos[k])) and
                                      "haber" not in verbo):
                    marcar(i, p)
                    continue
            if p in _NOMBRES_TENER or p in _NOMBRES_SUBJ:
                if self._nombre_completivo(m, t, tokens, bajos, i, p, previo):
                    marcar(i, p)

    def _nombre_completivo(self, m, t, tokens, bajos, i, p, previo) -> bool:
        """¿El «que» de «la sensación que», «el hecho que» introduce lo que se siente o se afirma
        (queísmo) y no un relativo («la sensación que me dejó»)?"""
        n = len(bajos)
        siguiente = bajos[i + 1]
        con_sujeto = siguiente in _DET and siguiente not in ("al", "del", "los", "las", "la") or \
            siguiente in ("los", "las", "la") and i + 2 < n and bool(m.sustantivo(bajos[i + 2])) or \
            siguiente in _PRONOMBRES or tokens[i + 1][0][:1].isupper() or siguiente == "a" and \
            i + 3 < n and any(x in ("me", "te", "le", "nos", "les") for x in bajos[i + 2:i + 6])
        v = self._verbo_tras(m, t, tokens, bajos, i + 1)
        subjuntivo = v is not None and any(x.clave[2] == "S" for x in m.verbos(bajos[v])) and \
            (con_sujeto or not any(x.clave[2] == "I" for x in m.verbos(bajos[v])))
        if p == "hecho":
            return previo in ("el", "al", "del") and (con_sujeto or subjuntivo and siguiente not in ("se",))
        if p == "caso" and previo == "en":
            return subjuntivo                                # «en caso que llueva»
        if p == "hora":
            return bool(self._lemas_verbales(m, previo).keys() & {"ser"}) and subjuntivo      # «ya es hora que»
        if (previo, p) in _LOCUCIONES_QUE and (con_sujeto or subjuntivo) and v is not None and \
                (previo != "la" and previo != "el" or i >= 3 and bajos[i - 3] in ("en", "con", "bajo", "por")):
            return True
        if p in _NOMBRES_SUBJ and subjuntivo and previo in ("la", "el", "al", "del", "existe", "hay", "tener", "tengo",
                                                            "tiene", "tenía") and (
                con_sujeto or p in ("miedo", "temor", "posibilidad", "probabilidad", "riesgo", "peligro")):
            return True
        if p not in _NOMBRES_TENER:
            return False
        k = i - 2
        while k >= 0 and (bajos[k] in _DET or bajos[k] in ("muy", "tanto", "tanta", "gran", "plena", "total", "clara",
                                                           "mala", "buena", "ligera", "vaga", "firme")):
            k -= 1
        verbo = self._lemas_verbales(m, bajos[k]).keys() if k >= 0 else set()
        # «la impresión que tengo», «la suerte que tuvo»: relativo si sigue directamente un verbo de «tener»
        relativo = v is not None and self._lemas_verbales(m, bajos[v]).keys() & {"tener", "dar", "causar", "producir",
                                                                               "dejar", "provocar", "sentir"}
        return bool(verbo & {"tener", "dar", "llevar", "quedar"}) and not (relativo and not con_sujeto) and \
            (con_sujeto or v is not None)

    # ------------------------------------------------------------------ «empezó llover», «insiste pagar»
    def _preposicion_infinitivo(self, m, t, tokens, bajos, agregar):
        def poner(i, prep, que=False):
            w, s = tokens[i][0], tokens[i + 1][0]
            agregar(tokens[i][1], tokens[i + 1][2], "gramatica",
                    f"Falta «{prep}»: «{w.lower()} {prep} {s}».", "CTX_FALTA_PREPOSICION", [f"{w} {prep} {s}"],
                    "Preposición que falta")

        for i in range(len(bajos) - 1):
            p, s = bajos[i], bajos[i + 1]
            if self._pausa(t, tokens, i, i + 1) or not self._infinitivo_claro(m, s):
                continue
            previo = bajos[i - 1] if i else ""
            lemas = self._lemas_verbales(m, p)
            if p in _ADJ_A:
                poner(i, "a")
            elif p == "dejar" and previo == "sin":
                poner(i, "de")                               # «pasó sin dejar mirar el edificio»
                continue
            elif p in _ADJ_DE:
                poner(i, "de")
            elif p == "antes" and "que" not in bajos[i + 2:i + 6]:
                poner(i, "de")
            elif p in ("vez", "lugar") and previo == "en":
                poner(i, "de")
            if not lemas or m.sustantivo(p) and (previo in _DET or previo in ("de", "sin", "con", "en", "por", "y", "")):
                continue                                     # «el trato», «de comienzo»
            claves = lemas.keys()
            reflexivo = self._reflexivo(m, bajos, i) if claves & (_PIDE_A_REFLEXIVO | _PIDE_A_YO |
                                                                 _PIDE_DE_REFLEXIVO) else ""
            if claves & _PIDE_A and p not in ("ven", "vengan", "ve"):
                poner(i, "a")
            elif claves & _PIDE_A_REFLEXIVO and reflexivo and s != "haber" and p not in ("dispuso", "comprometido"):
                poner(i, "a")
            elif claves & _PIDE_A_YO and reflexivo in ("me", "te", "nos"):
                poner(i, "a")
            elif claves & _PIDE_DE or claves & _PIDE_DE_REFLEXIVO and reflexivo in ("me", "te", "nos"):
                poner(i, "de")
            elif claves & _PIDE_EN:
                poner(i, "en")
            elif claves & _PIDE_CON:
                poner(i, "con")
            elif "dejar" in claves and s in _SER_TRAS_DEJAR and previo not in _CLITICOS and "I" not in lemas.values() \
                    and not _RE_CLITICOS.search(p[-3:]):
                poner(i, "de")
            elif "tener" in claves and any(v.clave[2] in "ISC" for v in m.verbos(p)) and s != "haber":
                poner(i, "que")

    def _infinitivo_claro(self, m, p) -> bool:
        """Infinitivo que no es también sustantivo o adjetivo corriente («lugar», «militar», «bar»)."""
        if not self.es_infinitivo(p):
            return False
        return not m.lecturas(p) or any(l.startswith("N|") for l in m.lecturas(p)) and \
            (p in _INFINITIVOS_CLAROS or not m.sustantivo(p) and not m.adjetivo(p))

    def _segun_lo_que_sigue(self, m, t, tokens, bajos, i, prep, base, infinitivo):
        """(preposiciones buenas, expresión) cuando la preposición i depende también de lo que viene detrás:
        «se convirtió a un ídolo» → «en» (pero «se convirtió al islam»); None si está bien."""
        n = len(bajos)
        previo, p, s = bajos[i - 2] if i >= 2 else "", bajos[i - 1], bajos[i + 1]
        original = tokens[i + 1][0]
        con_det = s in _DET or prep != base
        nombre = original[:1].isupper() and original[1:].islower()
        detras = bajos[i + 2] if i + 2 < n and self._pegados(t, tokens, i + 1, i + 2) else ""
        nucleo = detras if s in _DET else s
        tiempo = nucleo in _DE_TIEMPO or nucleo.isdigit()
        cerca = []
        for k in range(i + 1, min(n, i + 10)):
            if self._pausa(t, tokens, k - 1, k):
                break
            cerca.append(bajos[k])
        if p == "junto" and base in ("de", "en") and previo != "todo" and (
                con_det or nombre or s in _TONICOS or s in _VARIOS or s.isdigit()):
            lugar = s in _TONICOS or nucleo in _LUGARES_JUNTO or \
                any(self._lemas_verbales(m, x).keys() & _DE_LUGAR for x in bajos[max(0, i - 4):i - 1])
            return (["a", "con"] if lugar else ["con", "a"]), "junto"
        if p in ("dependiente", "dependientes") and base in ("en", "a", "con") and con_det and not tiempo and (
                not {"de", "del"} & set(cerca) or nucleo not in _ENTRE_DEPENDER and s in _DET):
            return "de", p
        if s == "que" and prep == "a" and p in ("confianza", "interés"):
            return "en", p                                   # «su confianza a que ganará»
        if base == "a" and p == "participación" and previo in ("la", "su", "mi", "tu", "nuestra", "sus") and con_det and \
                not tiempo and not any(self._lemas_verbales(m, x).keys() & _DE_DAR for x in bajos[max(0, i - 8):i - 1]):
            return "en", p                                   # «concluyó su participación a la feria»
        if infinitivo and p in _METAS:
            k = i - 2
            while k >= 1 and (bajos[k] in ("único", "única", "principal", "primer", "primera", "gran", "claro", "clara")):
                k -= 1
            det = bajos[k] if k >= 0 else ""
            # «el objetivo a batir» está bien; «cumplió su objetivo a llegar a la final», no
            completo = i + 2 < n and self._pegados(t, tokens, i + 1, i + 2) and (
                bajos[i + 2] in _DET or bajos[i + 2] in ("a", "al", "en")) and not (
                    i + 3 < n and (bajos[i + 3] in _DE_TIEMPO or bajos[i + 3].startswith("próxim")))
            if base == "en" and det in ("el", "la", "su", "nuestro", "nuestra", "mi", "tu") or \
                    base == "a" and det in ("el", "la", "su", "mi", "tu", "nuestro", "nuestra") and (
                        k >= 1 and bajos[k - 1] == "con" or completo):
                return "de", p
        if p in ("casado", "casada", "casados", "casadas") and base == "a" and (
                s in ("un", "una", "su", "mi", "tu") and not tiempo or s in _TONICOS or nombre):
            return "con", p
        if p in ("enamorado", "enamorada", "enamorados", "enamoradas") and base == "con":
            return "de", p
        lemas = self._lemas_verbales(m, p)
        if not lemas:
            return None
        reflexivo = self._reflexivo(m, bajos, i - 1) or p.endswith(("se", "me", "te", "nos")) and "V" not in lemas.values()
        if "convertir" in lemas and base in ("a", "de") and "en" not in cerca and not tiempo and (
                reflexivo or previo in ("lo", "la", "los", "las", "nos", "me", "te") or _RE_LO_CONVIERTE.search(p)):
            if nucleo in _SE_CONVIERTE_A or nucleo.endswith("ismo") or base == "de" and (not con_det or "a" in cerca):
                return None
            return ("en", p) if con_det or nombre or m.sustantivo(s) and original.islower() else None
        if "casar" in lemas and base in ("a", "de") and reflexivo and (
                nombre or base == "a" and (s in _TONICOS or con_det and s not in ("la", "los", "las") and not tiempo)):
            return "con", p
        if "enamorar" in lemas and base == "a" and reflexivo and not tiempo and (
                con_det and detras not in ("primera", "locura") or s in ("casi", "todo", "todos", "todas", "alguien", "quien")):
            return "de", p
        if "participar" in lemas and base == "a" and con_det and not tiempo and "en" not in cerca and \
                not self._lemas_verbales(m, previo).keys() & {"hacer", "dejar", "ver", "permitir", "invitar"}:
            return "en", p
        if s == "que" and prep == base and not self._parece_sustantivo(m, tokens, bajos, i - 1):
            for lema in lemas.keys() & _CAMBIADA_QUE.keys():
                buena, malas = _CAMBIADA_QUE[lema]
                if base in malas.split() and (lema in ("confiar", "insistir", "abogar") or reflexivo or
                                              lema == "acostumbrar" and "P" in lemas.values()):
                    return buena, p
        if "confiar" in lemas and base == "a" and s in ("mí", "ti") and "V" in lemas.values() and (
                i + 2 >= n or self._pausa(t, tokens, i + 1, i + 2)) and previo not in _CLITICOS:
            return "en", p                                   # «¡Confía a mí!»
        if "acostumbrar" in lemas and base == "en" and reflexivo and con_det and not tiempo and \
                not {"a", "al"} & set(cerca) and not any(self.es_infinitivo(x) for x in cerca):
            return "a", p                                    # «se acostumbra en esta vida»
        if "dedicar" in lemas and base in ("en", "de") and con_det and not tiempo and not {"a", "al"} & set(cerca) and \
                nucleo not in ("honor", "memoria", "totalidad", "exclusiva", "cuerpo", "ciudad", "calle", "plaza") and \
                (reflexivo or "P" in lemas.values()):
            return "a", p
        if "tratar" in lemas and previo == "se" and (
                base == "a" and (s in ("un", "una") and (detras in _COSAS or detras == "de") or s in _COSAS) or
                base == "en" and s in ("uno", "una") and detras == "de"):
            return "de", "se " + p
        return None

    # ------------------------------------------------------------------ «consiste de», «debido por»
    def _preposicion_cambiada(self, m, t, tokens, bajos, agregar):
        n = len(bajos)

        def poner(i, buenas, expresion):
            buenas = [buenas] if isinstance(buenas, str) else buenas
            mal, fin, sugerencias = tokens[i][0], tokens[i][2], buenas
            contraida = mal.lower() in ("al", "del")         # «participó al torneo» → «en el torneo»
            if contraida or i + 1 < n and tokens[i + 1][0] == "el" and {"a", "de"} & set(buenas):
                fin = fin if contraida else tokens[i + 1][2]
                sugerencias = [{"a": "al", "de": "del"}.get(x, x + " el") for x in buenas]
            agregar(tokens[i][1], fin, "gramatica",
                    "Se dice " + " o ".join(f"«{expresion} {x}»" for x in buenas) + f", no «{expresion} {mal.lower()}».",
                    "CTX_PREPOSICION", sugerencias, "Preposición cambiada")

        for i in range(1, n - 1):
            prep = bajos[i]
            if prep not in ("a", "de", "en", "con", "por", "para", "al", "del") or self._pausa(t, tokens, i - 1, i):
                continue
            base = {"al": "a", "del": "de"}.get(prep, prep)
            p, s = bajos[i - 1], bajos[i + 1]
            previo = bajos[i - 2] if i >= 2 else ""
            infinitivo = prep == base and self._infinitivo_claro(m, s)
            buena = expresion = None
            otra = self._segun_lo_que_sigue(m, t, tokens, bajos, i, prep, base, infinitivo)
            if otra:
                poner(i, *otra)
                continue
            if (previo, p) in _LOCUCIONES_PREP:
                correcta, malas = _LOCUCIONES_PREP[(previo, p)]
                if base in malas.split() and not (i >= 3 and self._conjugado(m, bajos[i - 3]) and previo == "a"):
                    buena, expresion = correcta, f"{previo} {p}"
            elif p == "debido" and base in ("de", "por", "en", "con") and not infinitivo and \
                    not self._lemas_verbales(m, previo).keys() & {"haber", "ser", "estar", "tener"}:
                buena, expresion = "a", "debido"
                generos = m.sustantivo(s) if prep == base and s not in _DET and tokens[i + 1][0].islower() else set()
                if generos in ({("M", "S")}, {("F", "S")}):  # «debido de lanzamiento» → «debido al lanzamiento»
                    agregar(tokens[i][1], tokens[i][2], "gramatica", f"Se dice «debido a», no «debido {base}».",
                            "CTX_PREPOSICION", ["al" if generos == {("M", "S")} else "a la", "a"], "Preposición cambiada")
                    continue
            elif p == "gracias" and base == "de" and (s in _DET or s == "que" or prep == "del") and previo not in (
                    "muchas", "mil", "las", "de", "dar", "da", "dio", "damos", "dan", "dieron", "infinitas") and i > 1:
                buena, expresion = "a", "gracias"
            elif p == "frente" and base in ("de", "con") and tokens[i - 1][0] == "frente" and s != "frente" and (
                    s in _DET or prep == "del" or tokens[i + 1][0][:1].isupper() or s in _VARIOS or
                    any(x == "P" for _, x in m.sustantivo(s))) and previo not in _DET and (
                        self._pausa(t, tokens, i - 2, i - 1) or
                        previo not in ("de", "en", "con", "sin", "y", "") and not m.adjetivo(previo)):
                buena, expresion = "a", "frente"             # «ganó frente de Rusia»
            elif p in _ADJ_DE and base in ("a", "en", "para", "por") and s == "no" and i + 2 < n and \
                    self._infinitivo_claro(m, bajos[i + 2]):
                buena, expresion = "de", p                   # «será capaz para no dejar…»
            elif p in _ADJ_DE and infinitivo and base in ("a", "en", "para", "por"):
                buena, expresion = "de", p
            elif p in _ADJ_A and infinitivo and base in ("de", "en", "por"):
                buena, expresion = "a", p
            else:
                lemas = self._lemas_verbales(m, p)
                if not lemas or self._parece_sustantivo(m, tokens, bajos, i - 1):
                    continue
                if base in ("a", "de") and "casar" in lemas and self._reflexivo(m, bajos, i - 1) and (
                        s in ("un", "una", "su", "mi", "tu") and i + 2 < n and
                        bajos[i + 2] not in ("vez", "edad", "forma", "manera", "modo", "día") or
                        prep == base and tokens[i + 1][0][:1].isupper() and base == "a"):
                    poner(i, "con", p)                       # «se casó a su novia»
                    continue
                if base == "con" and "enamorar" in lemas and ("P" in lemas.values() or self._reflexivo(m, bajos, i - 1)):
                    poner(i, "de", p)                        # «enamorado con ella»
                    continue
                if base == "de" and lemas.keys() & {"renunciar", "dedicar"} and s in _DET and (
                        "renunciar" in lemas or self._reflexivo(m, bajos, i - 1)):
                    poner(i, "a", p)                         # «renunció de su cargo», «se dedica de la venta»
                    continue
                if prep == "de" and "convertir" in lemas and s in ("un", "una") and self._reflexivo(m, bajos, i - 1) and \
                        i + 2 < n and bajos[i + 2] not in ("día", "momento", "vez", "golpe", "plumazo", "salto", "modo", "forma"):
                    poner(i, "en", p)                        # «se convirtió de una estrella»
                    continue
                for lema in lemas:
                    if infinitivo and lema in _CAMBIADA_INF and base in _CAMBIADA_INF[lema][1].split():
                        if lema in _CAMBIADA_REFLEXIVO and not self._reflexivo(m, bajos, i - 1) or \
                                lema == "dejar" and (previo in _CLITICOS or s == "deber" or "P" in lemas.values() or
                                                     base == "a" and s == "ver") or \
                                "P" in lemas.values() and lema not in _CAMBIADA_PARTICIPIO and \
                                "haber" not in self._lemas_verbales(m, previo):
                            continue
                        buena, expresion = _CAMBIADA_INF[lema][0], p
                    elif lema in _CAMBIADA and base in _CAMBIADA[lema][1].split():
                        cerca = bajos[i + 1:i + (4 if lema == "basar" else 7)]
                        if lema in ("pertenecer", "carecer") and (
                                s not in _DET or {"a", "al"} & set(cerca) and lema == "pertenecer" or
                                {"de", "del"} & set(cerca) and lema == "carecer" or
                                i + 2 < n and bajos[i + 2] in _DE_TIEMPO | _ENTRE_DEPENDER) or lema == "depender" and any(x in ("de", "del") for x in cerca) and not (
                                s in _DET and i + 2 < n and bajos[i + 2] not in _ENTRE_DEPENDER) or \
                                lema == "consistir" and "en" in cerca or \
                                lema == "basar" and ("en" in cerca or bajos[i - 1] == "baso" and previo not in ("me", "yo")) or \
                                lema == "insistir" and infinitivo is False and s not in ("que", "la", "el") or \
                                lema == "soñar" and s in ("día", "noche", "niño", "niña", "nuevo"):
                            continue                         # «depende en gran medida de»
                        buena, expresion = _CAMBIADA[lema][0], p
            if buena and buena != base:
                poner(i, buena, expresion)

        for i in range(1, n - 2):                            # «es superior que el del año pasado»
            if bajos[i + 1] == "que" and bajos[i] in _COMPARADOS and bajos[i + 2] in _DET and \
                    not self._pausa(t, tokens, i, i + 2):
                k = i - 1
                while k > 0 and (bajos[k] in ("muy", "mucho", "bastante", "algo", "ligeramente", "no") or bajos[k].endswith("mente")):
                    k -= 1
                if self._lemas_verbales(m, bajos[k]).keys() & {"ser", "parecer", "resultar", "considerar"}:
                    contraida = bajos[i + 2] == "el"
                    agregar(tokens[i + 1][1], tokens[i + 2 if contraida else i + 1][2], "gramatica",
                            f"Se dice «{bajos[i]} a», no «{bajos[i]} que».", "CTX_PREPOSICION", ["al" if contraida else "a"],
                            "Preposición cambiada")

    # ------------------------------------------------------------------ «quiero que vienes»
    def _modo(self, m, t, tokens, bajos, agregar):
        n = len(bajos)
        for i in range(n - 1):
            p = bajos[i]
            expresion = ""
            presente = False                                 # solo se marca el presente de indicativo
            if p == "ojalá":
                k = i + 2 if bajos[i + 1] == "que" else i + 1
                expresion = "ojalá"
            elif p != "que" or i == 0 or self._pausa(t, tokens, i - 1, i):
                continue
            else:
                k = i + 1
                previo, antes = bajos[i - 1], bajos[i - 2] if i >= 2 else ""
                lemas = self._lemas_verbales(m, previo)
                negado = any(x in ("no", "nunca", "tampoco", "jamás") for x in bajos[max(0, i - 4):i - 1])
                pregunta = self._en_pregunta(t, tokens[i][1])
                if previo == "para":
                    if t[:tokens[i - 1][1]].rstrip().endswith("¿") or i >= 2 and (
                            self._lemas_verbales(m, antes).keys() & _GATILLO_SI):
                        continue                             # «¿Para que sirve?», «no sé para que sirve»: «para qué»
                    expresion = "para que"
                elif previo == "sin":
                    expresion = "sin que"
                elif previo == "de" and antes in ("antes", "caso", "fin", "tal"):
                    expresion = {"antes": "antes de que", "caso": "en caso de que", "fin": "a fin de que",
                                 "tal": "con tal de que"}[antes]
                elif previo == "menos" and antes == "a":
                    expresion = "a menos que"
                elif previo == "ser" and antes == "no":
                    expresion = "a no ser que"
                elif previo in _ADJETIVOS_SUBJUNTIVO:
                    j = i - 2
                    while j >= 0 and (bajos[j] in ("muy", "poco", "bastante", "casi", "una", "un", "más", "menos", "tan")
                                      or bajos[j].endswith("mente")):
                        j -= 1
                    if j < 0 or not self._lemas_verbales(m, bajos[j]).keys() & {"ser", "parecer", "resultar"}:
                        continue
                    expresion = f"{tokens[j][0].lower()} {previo} que"
                elif lemas.keys() & _GUSTAR and antes in ("me", "te", "le", "nos", "les") and \
                        "V" in lemas.values() and any(v.persona == "3" for v in m.verbos(previo)):
                    expresion, presente = f"{antes} {previo} que", True
                elif "dudar" in lemas and not negado and (not m.sustantivo(previo) or antes in _CLITICOS):
                    expresion, presente = f"{previo} que", True
                elif lemas.keys() & _NEGADO_SUBJUNTIVO and negado and not pregunta and \
                        any(v.clave[2:4] == "IP" for v in m.verbos(previo)) and antes in ("no", "me", "nunca", "tampoco"):
                    expresion, presente = f"no {previo} que", True
                elif lemas.keys() & _PIDE_SUBJUNTIVO and "P" not in lemas.values():
                    if i > 1 and self._parece_sustantivo(m, tokens, bajos, i - 1) and not self._pausa(t, tokens, i - 2, i - 1):
                        continue
                    if "hacer" in lemas and (previo in ("hace", "hacía", "hacen") and any(
                            x in ("cuánto", "cuanto", "mucho", "tiempo", "poco", "tanto", "años", "días", "meses")
                            for x in bajos[max(0, i - 5):i - 1]) or pregunta):
                        continue                             # «¿cuánto hace que vives aquí?»
                    if "hacer" in lemas and antes in ("me", "te", "le", "nos", "les") and i >= 3 and bajos[i - 3] == "se":
                        continue                             # «se me hace que va a llover»: me parece que
                    if "querer" in lemas and (antes in ("quiera", "quieras") or previo == "quiera" and antes in (
                            "do", "donde", "como", "cuando", "cual", "quien", "a")):
                        continue                             # «do quiera que voy»
                    expresion, presente = f"{previo} que", "esperar" in lemas or "intentar" in lemas
                else:
                    continue
            v = self._verbo_tras(m, t, tokens, bajos, k)
            if v is None or tokens[v][0][:1].isupper():
                continue
            if expresion == "para que" and bajos[:2] == ["para", "que"] and "?" in t[tokens[-1][2]:tokens[-1][2] + 3]:
                continue                                     # «Para que lo quieres?» es «¿Para qué…»
            w = bajos[v]
            if m.sustantivo(w) and w not in ("son", "es", "era") and v + 1 < n and self._conjugado(m, bajos[v + 1]) and \
                    not m.sustantivo(bajos[v + 1]):
                continue                                     # «quiero que gente viene»
            nueva = self._a_subjuntivo(m, w)
            if nueva is None:
                continue
            indicativos = [x for x in m.verbos({"estas": "estás", "esta": "está", "estan": "están"}.get(w, w)) if x.clave[2] == "I"]
            if presente and not any(x.clave[3] == "P" for x in indicativos):
                continue                                     # «espero que vendrá» es correcto
            if all(x.clave[3] in "FC" for x in indicativos) and expresion not in ("para que", "ojalá"):
                continue
            agregar(tokens[v][1], tokens[v][2], "gramatica",
                    f"Tras «{expresion}» el verbo va en subjuntivo: «{nueva}».", "CTX_SUBJUNTIVO", _con_ese(nueva),
                    "Modo verbal")

    # ------------------------------------------------------------------ «si tendría»
    def _si_condicional(self, m, t, tokens, bajos, agregar):
        n = len(bajos)
        for i in range(n - 1):
            if bajos[i] != "si" or bajos[i + 1] in ("bien", "acaso"):
                continue
            previo = bajos[i - 1] if i else ""
            pausa = i == 0 or self._pausa(t, tokens, i - 1, i)
            comparado = previo == "que" and any(x in ("más", "menos", "mismo", "misma", "mismos", "mismas", "igual", "mejor",
                                                      "peor", "mayor", "menor", "tan") for x in bajos[max(0, i - 9):i - 1])
            if previo in ("de", "en", "sobre", "que", "acerca") and not pausa and not comparado:
                continue                                     # «la duda de si vendría», «dijo que si vendría»
            if not comparado and any(self._lemas_verbales(m, x).keys() & _GATILLO_SI for x in bajos[max(0, i - (2 if pausa else 6)):i]):
                continue                                     # «no sé si vendría»
            otro = any(v.clave[2:4] in ("IC", "SI") for x in bajos[:i] for v in m.verbos(x))
            if not (pausa or previo in ("como", "y", "incluso", "pero", "porque", "aun", "por") or otro or comparado):
                continue
            v = self._verbo_tras(m, t, tokens, bajos, i + 1)
            if v is None:
                continue
            lecturas = [x for x in m.verbos(bajos[v]) if x.lema != "podrir"]       # «podría» también es de «podrir»
            if not lecturas or any(x.clave[2:4] != "IC" for x in lecturas):
                continue
            nueva = self._a_subjuntivo(m, bajos[v])
            if nueva:
                agregar(tokens[v][1], tokens[v][2], "gramatica",
                        f"Tras «si» no va el condicional: «si {nueva}…, …».", "CTX_SI_CONDICIONAL", _con_ese(nueva),
                        "Modo verbal")
