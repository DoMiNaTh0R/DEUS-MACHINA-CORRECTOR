"""
Concordancia dentro del grupo nominal (determinante, adjetivos y sustantivo), con el léxico:

- Sustantivo + adjetivo: «los socialistas vasco» → «vascos», «una gama muy variadas» → «variada».
- Adjetivo + sustantivo: «un larga periodo» → «largo», «la octavas prueba» → «octava».
- Determinante con un adjetivo en medio: «el rancia nobleza» → «la», «su rudos secretos» → «sus».
- El sustantivo que no va con nada de lo que lo rodea: «las escultura antiguas» → «esculturas».

Se corrige la palabra que se queda sola contra las demás. Un adjetivo detrás de un sustantivo puede
ir con otro anterior («el líder de los socialistas vasco»), con el siguiente («hay en la ciudad
antiguos edificios») o con quien hace la acción («llegaron a casa cansados»): entonces no se marca.
"""
import re

FUNCION = frozenset("OCC OCS OSP OPP OPI OPR OPD OPT OPX OP0".split())
PREPOSICIONES = frozenset("""
a ante bajo con contra de desde durante en entre hacia hasta mediante para por según sin sobre tras del al
""".split())
_GRADO = frozenset("""
muy más menos tan bastante demasiado poco algo nada casi recién medio súper super bien mal siempre
todavía aún cada_vez
""".split())
# Como adverbios no concuerdan («hablan claro», «la casa junto al río», «viven solo de eso»), o no son
# el adjetivo del sustantivo que va delante («ayer mismo», «la mujer primero»)
_ADVERBIALES = frozenset("""
alto bajo claro rápido lento fuerte directo derecho recto junto incluso salvo excepto temprano cierto seguro
primero segundo tercero solo mismo exacto fijo hondo duro limpio raro distinto igual medio pronto quieto
adentro afuera cerca lejos dado visto puesto supuesto debido hecho dicho excepto inclusive gratis barato
mejor peor mayor menor mejores peores mayores menores caro bonito feo lindo sucio parejo suave tanto cuanto todo tal demasiado bastante mucho poco último contrario
continuo próximo próximos pasados últimos
""".split())
_NO_ADJETIVOS = frozenset("""
quedo
mil cien ciento medio media todo toda todos todas mismo misma mismos mismas propio propia tal tales cual cuales
demás ambos ambas sendos sendas varios varias cierto cierta ciertos ciertas dado dada dados dadas visto vista
excepto salvo incluso incluido incluida incluidos incluidas junto debido sí no
tanto tanta tantos tantas cuanto cuanta cuantos cuantas demasiado demasiada demasiados demasiadas bastante
bastantes mucho mucha muchos muchas poco poca pocos pocas cada ni para como
""".split())
# Estados: pueden ir con quien hace la acción («volvió a casa contento», «vive en la calle solo»)
_ESTADOS = frozenset("""
contento contenta contentos contentas enfermo enferma enfermos enfermas triste tristes feliz felices furioso
furiosa furiosos furiosas borracho borracha borrachos borrachas desnudo desnuda desnudos desnudas vivo viva
vivos vivas muerto muerta muertos muertas sano sana sanos sanas loco loca locos locas lleno llena llenos llenas
vacío vacía vacíos vacías listo lista listos listas serio seria serios serias tranquilo tranquila tranquilos
tranquilas nervioso nerviosa nerviosos nerviosas orgulloso orgullosa orgullosos orgullosas solo sola solos solas
satisfecho satisfecha satisfechos satisfechas descalzo descalza descalzos descalzas mojado ileso ilesa ilesos
ilesas intacto intacta intactos intactas sediento hambriento exhausto exhausta exhaustos exhaustas pálido pálida
inmóvil inmóviles alegre alegres atento atenta atentos atentas libre libres limpio limpia limpios limpias
juntos juntas ansioso ansiosa ansiosos ansiosas temeroso temerosa curioso curiosa silencioso silenciosa
silenciosos silenciosas campante absorto absorta absortos absortas lívido lívida lívidos lívidas pensativo
pensativa pensativos pensativas atónito atónita atónitos atónitas perplejo perpleja perplejos perplejas cabizbajo
cabizbaja jadeante jadeantes tembloroso temblorosa temblorosos temblorosas lloroso llorosa llorosos llorosas mudo
muda mudos mudas sereno serena serenos serenas sonriente sonrientes victorioso victoriosa victoriosos victoriosas
rabioso rabiosa colérico colérica harto harta hartos hartas estupefacto estupefacta inerte inertes helado helada
sudoroso sudorosa sudorosos sudorosas trémulo trémula sombrío sombría taciturno taciturna altivo altiva
""".split())
# Participios que se dicen de personas: «dejó la sala enfadado» (no «la función dominado por…»)
_PARTICIPIOS_ESTADO = frozenset("""
abatir abrazar abrumar aburrir acompañar acosar acostar afligir agachar agobiar agotar aliviar angustiar animar
apoyar apurar arrepentir arrodillar asombrar asustar aterrar aterrorizar avergonzar cansar casar cegar conmover
confiar confundir convencer decepcionar decidir derrotar desanimar desconcertar desesperar desmayar desolar
desorientar despertar disfrazar disgustar distraer divertir dormir emocionar empapar enamorar encantar encerrar
encoger enfadar enojar entristecer entusiasmar equivocar esconder esposar excitar extrañar fascinar fatigar
frustrar helar herir horrorizar humillar ilusionar impresionar indignar inspirar intrigar irritar jubilar
lesionar maravillar marear molestar motivar obsesionar ofender parar perder preocupar quemar rendir resfriar
resignar rodear sentar sofocar sonrojar sorprender tumbar vencer vestir
""".split())
_MOVIMIENTO = frozenset("""
andar aparecer bajar caer caminar correr despertar dormir encontrar entrar escapar estar hallar huir ir irse
levantar llegar marchar morir nacer pasar permanecer quedar regresar retirar sacar salir seguir sentar sentir subir
terminar venir ver vivir volver yacer
""".split())
_COLORES = frozenset("""
rojo azul verde amarillo negro blanco gris rosa violeta morado naranja marrón café beige turquesa dorado
plateado celeste lila malva púrpura granate crema carmesí escarlata ocre
""".split())
_MATICES = frozenset("""
claro oscuro marino celeste cielo pastel intenso vivo pálido brillante mate eléctrico turquesa limón oliva
botella perla fuerte apagado rey cobalto acero metálico chillón fosforescente
""".split())
# «Su ejecutivo estrella», «el joven promesa»: sustantivos en aposición tras otro sustantivo
_APOSICIONES = frozenset("""
estrella clave modelo piloto líder insignia bomba récord base límite promesa sorpresa fantasma prodigio cumbre
puente punta pico madre padre hermano hermana hijo hija maestro maestra guía testigo robot trampa refugio basura
""".split())
# «la etapa más bonito»: con «más» detrás de un sustantivo no son adverbios
_ADJETIVOS_CON_GRADO = frozenset("bonito feo lindo raro distinto".split())
# «en la zona alto», «por la banda derecho»: dentro de un complemento de lugar tampoco
_ADJETIVOS_DE_LUGAR = frozenset("alto derecho".split())
_INSTITUCION = frozenset("""
Gobierno Estado Ministerio Congreso Senado Parlamento Ejército Consejo Tribunal Iglesia Constitución Policía Administración
Embajada Universidad Cámara Presidente Presidenta Ministro Ministra Rey Reina Papa Ayuntamiento Federación Asociación
""".split())
_IDIOMAS = frozenset("""
español inglés francés alemán italiano portugués ruso chino japonés árabe griego latín catalán gallego euskera hebreo turco
polaco sueco danés noruego holandés coreano rumano húngaro checo
""".split())
_DE_HABLAR = frozenset("""
hablar aprender estudiar saber enseñar entender practicar traducir escribir leer dominar pronunciar chapurrear conversar
""".split())
# «Enseña en la escuela música»: singulares que valen sin determinante
_DE_MASA = frozenset("""
gas oro plata arena sal agua ciego líquido sólido plástico público secreto dulce frío seguro bien mal deporte derecho
""".split())
# «tren de alto velocidad», «en alto voz», «de bajo calidad»: lo de detrás dice que es femenino
_ALTO_BAJO = {"alto": "alta", "bajo": "baja"}
_TRAS_ALTA = frozenset("""
velocidad calidad definición tensión mar voz costura resolución traición montaña gama fidelidad tecnología sociedad edad
escuela competición cocina dirección presión temperatura intensidad densidad estatura demanda frecuencia seguridad
rentabilidad participación concentración cualificación cuna alcurnia peligrosidad autoestima productividad inflación potencia
""".split())
_APOCOPE = {"bueno": "buen", "malo": "mal", "primero": "primer", "tercero": "tercer", "postrero": "postrer",
            "grande": "gran", "alguno": "algún", "ninguno": "ningún", "santo": "san"}
_PONER_TILDE = str.maketrans("aeiou", "áéíóú")
_QUITAR_TILDE = str.maketrans("áéíóú", "aeiou")
_RE_NOMINAL = re.compile(r"(?:únic|primer|segund|tercer|cuart|quint|últim)[oa]s?$")
_COMILLAS = "\"«»“”'‘’"
_NUMERALES = frozenset("""
dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince veinte treinta cuarenta cincuenta
sesenta setenta ochenta noventa cien doscientos doscientas trescientos trescientas quinientos quinientas mil
""".split())
_LOCUCIONES = frozenset({("de", "nuevo"), ("de", "pronto"), ("en", "serio"), ("de", "inmediato"), ("por", "completo"),
                         ("en", "breve"), ("de", "antiguo"), ("en", "vivo"), ("en", "directo"), ("por", "entero"),
                         ("en", "general"), ("en", "particular"), ("en", "especial"), ("en", "secreto"),
                         ("en", "público"), ("en", "privado"), ("por", "último"), ("en", "absoluto")})
_COPULAS = frozenset("ser estar parecer resultar quedar seguir permanecer volver".split())


def concuerda(g1: str, n1: str, g2: str, n2: str) -> bool:
    return (g1 == "C" or g2 == "C" or g1 == g2) and (n1 == n2 or "N" in (n1, n2))


# Están en el diccionario, pero en la práctica siempre son una falta («abia» por «había», «boy» por «voy»)
_SOLO_FALTAS = frozenset("abia abias ba bas bino boy".split())


class Info:
    """Lo que el léxico dice de una palabra (o de su corrección evidente, si es una falta)."""

    __slots__ = ("forma", "sust", "adj", "cats", "personas")

    def __init__(self, m, forma: str | None):
        self.forma = forma
        self.sust = m.sustantivo(forma) if forma else set()
        self.adj = m.adjetivo(forma) if forma else set()
        self.cats = m.categorias(forma) if forma else set()
        self.personas = {(v.persona, v.numero) for v in m.verbos(forma)} if forma else set()

    @property
    def tercera(self) -> bool:
        return any(p == "3" for p, _ in self.personas)

    @property
    def participio(self) -> bool:
        return "P" in self.cats


# Verbos sin duda, aunque también puedan ser otra cosa («o sea», «de resultas»)
_COPULAS = frozenset("es son era eran fue fueron sea sean será serán resulta resultan resultó parece parecen está están".split())


class ReglasSintagma:
    """Se mezcla con ReglasConcordancia: usa self._forma, self._nombres y self._valida."""

    def _info(self, m, palabra: str) -> Info:
        cache = self._cache_info
        x = cache.get(palabra)
        if x is None:
            if len(cache) > 60_000:
                cache.clear()
            x = cache[palabra] = Info(m, "" if palabra in _SOLO_FALTAS else self._forma(m, palabra))
        return x

    # ------------------------------------------------------------------
    # Piezas
    # ------------------------------------------------------------------
    @staticmethod
    def _pegados(t, tokens, a, b) -> bool:
        """¿Solo hay un espacio (y quizá una comilla) entre los tokens seguidos a y b?"""
        hueco = t[tokens[a][2]:tokens[b][1]]
        return hueco == " " or len(hueco) == 2 and hueco.strip() in _COMILLAS and hueco.strip() != "" or \
            hueco in (".", ",", "-", "–", "/") and tokens[a][0].isdigit() and tokens[b][0].isdigit()   # «1.300», «1999-2000»

    def _nombre_propio(self, m, w: str) -> bool:
        nombres = self._nombres() if hasattr(self, "_nombres") else frozenset()
        return w in nombres or m.es_nombre(w) and m.frecuencia(w.lower()) < 12

    def _ancla(self, m, t, tokens, j, det) -> set[tuple[str, str]] | None:
        """{(género, número)} si el token j es aquí un sustantivo sin duda; si no, None.
        det: los determinantes, {palabra: (familia, género, número)}."""
        w, wa, _ = tokens[j]
        lw = w.lower()
        if len(lw) < 3 or not w.isalpha() or lw in det or lw in self._NO_NUCLEOS:
            return None
        if w[:1].isupper() and (j > 0 or not w[1:].islower() or self._nombre_propio(m, w)) and not (
                j > 0 and w in _INSTITUCION and tokens[j - 1][0].lower() in det and self._pegados(t, tokens, j - 1, j)):
            return None                                      # (sí en «el Gobierno francesa»)
        x = self._info(m, w)
        if not x.sust or x.cats & FUNCION:
            return None
        previo = tokens[j - 1][0].lower() if j and self._pegados(t, tokens, j - 1, j) else ""
        if "I" in x.cats and (previo not in det or previo == "al"):
            return None                                      # «sin ser alterados», «al ser debutantes»
        if x.personas or x.adj or "ORG" in x.cats or "I" in x.cats or "OI" in x.cats:
            delante = self._info(m, tokens[j - 1][0]) if previo else None
            tras_adjetivo = j > 1 and bool(delante) and bool(delante.adj) and not delante.sust and not x.adj and \
                not x.tercera and self._pegados(t, tokens, j - 2, j - 1) and tokens[j - 2][0].lower() in det
            tras_verbo = bool(delante) and bool(delante.personas) and not (delante.sust or delante.adj or
                                                                           delante.cats & FUNCION) and \
                previo not in _COPULAS and not self._lemas_verbales(m, previo).keys() & {"haber", "ser", "estar"} or \
                previo in ("hay", "hubo", "había", "habrá")      # «vendo coches usado»: tras un verbo no va otro
            if not (previo in det or previo in PREPOSICIONES or previo.isdigit() or previo in _NUMERALES or
                    tras_adjetivo or tras_verbo):
                return None
        sust = x.sust
        if x.adj and previo in PREPOSICIONES and j + 1 < len(tokens) and self._info(m, tokens[j + 1][0]).sust and not (
                previo in ("del", "al") and self._info(m, tokens[j + 1][0]).adj):
            return None                                      # «en constante estado de naufragio»
        if previo in det:
            _, dg, dn = det[previo]
            sust = {(dg if g == "C" else g, dn if n == "N" else n) for g, n in sust if concuerda(dg, dn, g, n)} or sust
            if x.adj and not {(g, n) for g, n in x.sust if concuerda(dg, dn, g, n)}:
                return None                                  # «el primera vuelta»: ahí es adjetivo
        elif previo and any(g == "C" for g, _ in sust):      # «dos prestigiosos periodistas alemanes»
            y = self._info(m, tokens[j - 1][0])
            generos = {g for g, n, _ in y.adj if g != "C" and any(n == ns for _, ns in sust)}
            if len(generos) == 1 and not y.sust and not y.personas:
                sust = {(next(iter(generos)) if g == "C" else g, n) for g, n in sust}
        return sust

    def _adjetivo_en(self, m, tokens, k, det, delante=False, tras_grado=False) -> set[tuple[str, str, str]] | None:
        """Las lecturas de adjetivo o participio del token k, si ahí puede ser un adjetivo.
        delante: va entre el determinante y el sustantivo, donde no cabe un verbo ni un adverbio.
        tras_grado: va tras «más», «muy», «tan», donde tampoco cabe un verbo."""
        if k >= len(tokens):
            return None
        w = tokens[k][0]
        if not w.isalpha() or not w.islower() or w in det or w in _NO_ADJETIVOS:
            return None
        x = self._info(m, w)
        if not x.adj or x.cats & FUNCION or "I" in x.cats or x.forma in _NO_ADJETIVOS:
            return None
        if delante:
            return x.adj
        siguiente = tokens[k + 1][0].lower() if k + 1 < len(tokens) else ""
        if w in _ADVERBIALES or x.forma in _ADVERBIALES:
            de_lugar = w in _ADJETIVOS_DE_LUGAR and k >= 3 and tokens[k - 3][0].lower() in ("en", "por", "de", "desde", "hacia") \
                and tokens[k - 2][0].lower() in det and siguiente in ("de", "del", "y", "")
            return x.adj if tras_grado and w in _ADJETIVOS_CON_GRADO and siguiente != "que" or de_lugar else None
        if x.tercera and not tras_grado and not self._sigue_un_verbo(m, tokens, k):
            return None                                      # «la lluvia limpia…»: es el verbo
        return x.adj

    def _sigue_un_verbo(self, m, tokens, k) -> bool:
        """«Estas disfunciones interna han convertido…»: el verbo es el de después."""
        q = k + 1
        while q < len(tokens) and tokens[q][0].lower() in ("no", "se", "ya", "le", "les", "me", "te", "nos", "lo"):
            q += 1
        if q >= len(tokens):
            return False
        y = self._info(m, tokens[q][0])
        if q == k + 1 and tokens[q][0].islower() and y.adj and not (y.sust or y.personas or y.participio or "ORG" in y.cats) and \
                tokens[q][0] not in _ADVERBIALES and not (
                    q + 1 < len(tokens) and self._info(m, tokens[q + 1][0]).sust):
            return True                                      # «la población activa femenina»: otro adjetivo detrás
        return tokens[q][0].lower() in _COPULAS or \
            y.tercera and not y.sust and not y.adj and not y.cats & FUNCION

    def _saltar_grado(self, t, tokens, k) -> int:
        """Salta «muy», «más», «poco», «políticamente»… delante de un adjetivo."""
        n = 0
        while k < len(tokens) and n < 3 and (tokens[k][0].lower() in _GRADO or
                                             tokens[k][0].endswith("mente") and len(tokens[k][0]) > 7):
            if k + 1 >= len(tokens) or not self._pegados(t, tokens, k, k + 1):
                return k
            k += 1
            n += 1
        return k

    def _flexion_adjetivo(self, m, lecturas, g: str, n: str, delante: bool = False) -> str | None:
        """El adjetivo en otro género y número, cambiando lo menos posible."""
        for ga, na, lema in sorted(lecturas, key=lambda x: x[2].startswith("P:")):
            letra = "P" if lema.startswith("P:") else "A"
            gen, num = (g if g != "C" else ga), (n if n != "N" else na)
            forma = m.flexionar(lema, letra + gen + num) or m.flexionar(lema, letra + "C" + num)
            if gen == "C" and not forma:
                forma = m.flexionar(lema, letra + "M" + num)
            if forma:
                if delante and num == "S" and (gen == "M" or lema == "grande"):
                    return _APOCOPE.get(lema, forma)
                return forma
        return None

    def _otro_numero(self, m, palabra: str, g: str, n: str) -> str | None:
        """El sustantivo en el número n: «escultura» → «esculturas», «razones» → «razón»."""
        p = palabra.lower()
        if n == "P":
            sin = re.sub(r"[áéíóú](?=[nsz]$)", lambda x: x.group().translate(_QUITAR_TILDE), p)
            candidatas = [p + "s", sin + "es", p[:-1] + "ces" if p.endswith("z") else "", p + "es"]
        else:
            con = re.sub(r"[aeiou](?=[ns]$)", lambda x: x.group().translate(_PONER_TILDE), p[:-2])
            candidatas = [p[:-1], p[:-3] + "z" if p.endswith("ces") else "", con, p[:-2]]
        for c in candidatas:
            if c and any(nc == n and (g == "C" or gc in (g, "C")) for gc, nc in m.sustantivo(c)):
                return c
        return None

    # ------------------------------------------------------------------
    # Reglas
    # ------------------------------------------------------------------
    def _grupo_nominal(self, m, t, tokens, det, agregar):
        for i in range(len(tokens) - 1):
            self._adjetivo_delante(m, t, tokens, i, det, agregar)
            self._adjetivo_suelto(m, t, tokens, i, det, agregar)
            self._superlativo(m, t, tokens, i, det, agregar)
        for j in range(len(tokens) - 1):
            sust = self._ancla(m, t, tokens, j, det)
            if sust:
                self._adjetivos_detras(m, t, tokens, j, sust, det, agregar)

    def _adjetivos_detras(self, m, t, tokens, j, sust, det, agregar):
        k, tras_y = j + 1, False
        while k < len(tokens):
            if not self._pegados(t, tokens, k - 1, k):
                self._participio_tras_coma(m, t, tokens, j, k, sust, det, agregar)
                return
            inicio = k
            k = self._saltar_grado(t, tokens, k)
            lecturas = self._adjetivo_en(m, tokens, k, det, tras_grado=k > inicio and
                                         tokens[k - 1][0].lower() in ("más", "menos", "muy", "tan"))
            if not lecturas:
                return
            x = self._info(m, tokens[k][0])
            if tras_y and (x.sust or x.participio or self._sigue_su_nombre(m, t, tokens, k, lecturas)):
                return                                       # «una casa grande y buenos muebles»
            compatibles = {(g, n) for g, n in sust if any(concuerda(g, n, ga, na) for ga, na, _ in lecturas)}
            if compatibles:
                sust = compatibles
                k += 1
                tras_y = k < len(tokens) and tokens[k][0].lower() in ("y", "e", "o", "u") and \
                    self._pegados(t, tokens, k - 1, k)
                k += tras_y
                continue
            if not self._excusa(m, t, tokens, j, k, sust, x, lecturas, det):
                self._marcar_adjetivo(m, t, tokens, j, k, sust, lecturas, det, agregar, k > inicio)
            return

    def _participio_tras_coma(self, m, t, tokens, j, k, sust, det, agregar):
        """«El penalti, lanzados por el mismo Soto»: el participio va con el sujeto que abre la
        oración, justo antes de la coma."""
        if t[tokens[k - 1][2]:tokens[k][1]] != ", " or k + 1 >= len(tokens) or not self._pegados(t, tokens, k, k + 1):
            return
        x = self._info(m, tokens[k][0])
        if not x.participio or "A" in x.cats or x.sust or x.personas or not tokens[k][0].islower() or \
                tokens[k + 1][0].lower() not in ("por", "en", "de", "a", "al", "el", "con", "para", "desde", "durante") or \
                any(concuerda(g, n, ga, na) for g, n in sust for ga, na, _ in x.adj):
            return
        i = j - 1                                            # solo «El penalti, …» al empezar
        while i > 0 and self._info(m, tokens[i][0]).adj:
            i -= 1
        if i != 0 or tokens[i][0].lower() not in det:
            return
        self._marcar_adjetivo(m, t, tokens, j, k, sust, x.adj, det, agregar, False)

    def _marcar_adjetivo(self, m, t, tokens, j, k, sust, lecturas, det, agregar, con_grado):
        nombre, na, nb = tokens[j]
        w, a, b = tokens[k]
        # El que se queda solo es el sustantivo: «las escultura antiguas»
        if j > 0 and tokens[j - 1][0].lower() in det and self._pegados(t, tokens, j - 1, j):
            _, dg, dn = det[tokens[j - 1][0].lower()]
            for ga, nad, _ in lecturas:
                if dn == nad and concuerda(dg, dn, ga, nad) and not any(concuerda(dg, dn, g, n) for g, n in sust):
                    g = next((g for g, n in sust if g == "C" or ga == "C" or g == ga), None)
                    otro = self._otro_numero(m, self._info(m, nombre).forma, g, dn) if g else None
                    if otro:
                        agregar(na, nb, "gramatica",
                                f"«{nombre}» no concuerda con «{tokens[j - 1][0]}» ni con «{w}»: «{otro}».",
                                "CTX_CONCORDANCIA_SUSTANTIVO", [_igualar(nombre, otro)], "Concordancia")
                        return
        opciones = []
        for g, n in sorted(sust):
            forma = self._flexion_adjetivo(m, lecturas, g, n)
            if forma and forma != w.lower() and forma not in opciones:
                opciones.append(forma)
        if not opciones:
            return
        g, n = sorted(sust)[0]
        agregar(a, b, "gramatica",
                f"El adjetivo no concuerda con «{nombre}» ({_rasgos(g, n)}): «{opciones[0]}».",
                "CTX_CONCORDANCIA_ADJETIVO", opciones[:2], "Concordancia")

    def _sigue_su_nombre(self, m, t, tokens, k, lecturas) -> bool:
        """¿Detrás viene un sustantivo que va con el adjetivo? («en la ciudad antiguos edificios»)."""
        n = 0
        for q in range(k + 1, min(k + 4, len(tokens))):
            if not self._pegados(t, tokens, q - 1, q):
                return False
            x = self._info(m, tokens[q][0])
            if len(tokens[q][0]) > 2 and not x.cats & FUNCION and not x.tercera and \
                    any(concuerda(ga, na, g, nu) for ga, na, _ in lecturas for g, nu in x.sust):
                return True
            if not x.adj and tokens[q][0].lower() not in ("y", "e", "o", "u") and tokens[q][0].lower() not in _GRADO:
                return False
            n += 1
        return False

    def _excusa(self, m, t, tokens, j, k, sust, x, lecturas, det) -> bool:
        """¿Puede el adjetivo k no ir con el sustantivo j?"""
        w = tokens[k][0].lower()
        if self._sigue_su_nombre(m, t, tokens, k, lecturas):
            return True
        siguiente = tokens[k + 1][0].lower() if k + 1 < len(tokens) else ""
        if t[tokens[k][1] - 1:tokens[k][1]] in tuple(_COMILLAS) and t[tokens[k][2]:tokens[k][2] + 1] in tuple(_COMILLAS):
            return True                                      # la etiqueta «posthumano»
        previo = tokens[j - 1][0].lower() if j else ""
        if tokens[j][0].lower() in self._TEMPORALES and x.forma in ("pasado", "pasada", "pasados", "pasadas") and \
                k == j + 1:
            return False                                     # «en diciembre del año pasada»
        if k > j + 1 and tokens[k - 1][0].lower() in ("más", "menos") and (previo in _NUMERALES or previo.isdigit() or
                                                                          previo in ("unos", "unas", "algo", "varios")):
            return True                                      # «dos años más joven que él»
        if previo in PREPOSICIONES and j > 1 and any(v.lema in _COPULAS for v in m.verbos(tokens[j - 2][0].lower())):
            return True                                      # «no son por naturaleza inferiores»
        if x.sust:                                           # «hay en la sociedad enemigos muy crueles»
            q = self._saltar_grado(t, tokens, k + 1)
            if q < len(tokens) and self._pegados(t, tokens, q - 1, q):
                propio = self._adjetivo_en(m, tokens, q, det)
                if propio and any(concuerda(g, n, ga, na) for g, n in x.sust for ga, na, _ in propio):
                    return True
            if previo in PREPOSICIONES and self._sin_determinante(m, t, tokens, j, w, x, lecturas, previo) and not (
                    k == j + 1 and all(n == "P" for _, n in sust) and
                    any(concuerda(g, "S", ga, na) for g, _ in sust for ga, na, _ in lecturas) and
                    (siguiente in PREPOSICIONES or siguiente in ("", "que", "y", "pero", "se", "no") or
                     not self._pegados(t, tokens, k, k + 1))):
                return True                                  # «poner en marcha medidas de refuerzo»
        singular = all(na == "S" for _, na, _ in lecturas)
        plural = any(na == "P" for _, na, _ in lecturas)
        # «los gobiernos español y francés», «las selecciones sub-20, femenina y…»
        if singular and any(n == "P" for _, n in sust):
            tras = [q.lower() for q, _, _ in tokens[k + 1:k + 4]]
            entre = t[tokens[k][2]:tokens[k + 3][1]] if k + 3 < len(tokens) else t[tokens[k][2]:]
            if ("y" in tras or "e" in tras or "o" in tras or "," in entre[:2]) and any(
                    any(na == "S" for _, na, _ in self._info(m, q).adj) for q in tras) and not (
                        tras[:1] and tras[0] in det):        # (no en «las instituciones democrática, el Estado…»)
                return True
            if w in _COLORES and siguiente in _MATICES:
                return True                                  # «ojos azul claro»
        if w in _COLORES and (siguiente in _MATICES or tokens[j][0].lower() in ("color", "tono")):
            return True
        if x.participio and siguiente in ("el", "la", "los", "las", "un", "una", "unos", "unas", "su", "sus") and \
                not any(p in PREPOSICIONES for p in (siguiente,)):
            return True                                      # «terminado el partido», «incluidos los niños»
        if w in _IDIOMAS and any(self._lemas_verbales(m, tokens[q][0].lower()).keys() & _DE_HABLAR
                                 for q in range(max(0, j - 8), j)):
            return True                                      # «aprendió en la escuela inglés»
        estado = x.participio or w in _ESTADOS or x.forma in _ESTADOS
        if self._va_con_otro(m, t, tokens, j, lecturas, det, estado or siguiente in PREPOSICIONES, plural):
            return True
        # «Llegaron a casa cansados», «dejó la sala furioso»: va con quien hace la acción
        if estado:
            if tokens[j][0].lower() in self._TEMPORALES:
                return x.forma not in ("pasado", "pasada", "pasados", "pasadas")       # «la semana pasado»
            for q in range(j - 1, max(-1, j - 13), -1):
                if re.search(r"[;:.!?¿¡]", t[tokens[q][2]:tokens[q + 1][1]]):
                    break
                y = self._info(m, tokens[q][0])
                antes = tokens[q - 1][0].lower() if q else ""
                if y.personas and tokens[q][0].lower() not in det and not y.cats & FUNCION and \
                        not (y.sust and (antes in det or antes in PREPOSICIONES)):
                    animado = w in _ESTADOS or any(lema[2:] in _PARTICIPIOS_ESTADO for _, _, lema in lecturas)
                    lemas = {v.lema for v in m.verbos(y.forma)}
                    if "ser" in lemas:                       # «fueron los obstáculos señalados»: es «ser», no «ir»
                        lemas -= {"ir"}
                    return any(n == "P" if plural else n == "S" for _, n in y.personas) and (
                        animado or bool(lemas & _MOVIMIENTO))
        return False

    def _sin_determinante(self, m, t, tokens, j, w, x, lecturas, previo) -> bool:
        """¿Puede la palabra que sigue al sustantivo j ser otro sustantivo, sin determinante? «Poner en marcha
        medidas» sí; «el prestigio del técnico argentina» no: en singular casi ninguno va solo."""
        if w in ("amigo", "amiga", "amigos", "amigas", "hermano", "hermana", "hijo", "hija"):
            return True                                      # «Feliz cumpleaños amiga»: es a quien se le habla
        if all(n == "S" for _, n, _ in lecturas) and "A" in x.cats and not x.participio:
            return w.endswith(("ica", "ía", "ismo")) or w in _DE_MASA
        if previo in ("del", "al"):
            for q in range(j - 1, -1, -1):
                y = self._info(m, tokens[q][0])
                if y.personas and not (y.sust or y.adj or y.cats & FUNCION):
                    return True
                if re.search(r"[,;:.!?¿¡]", t[tokens[q][2]:tokens[q + 1][1]]):
                    break
            return False                                     # «Antes del fracaso colectivos de…»: no hay verbo
        return True

    def _va_con_otro(self, m, t, tokens, j, lecturas, det, estado, plural) -> bool:
        """¿El adjetivo va con otro sustantivo anterior del mismo grupo? «El ministro de Asuntos
        Exteriores ruso», «lengua y cultura españolas», «una serie de actos dirigida a…»."""
        q, saltos = j, 0
        while saltos < 4:
            p = q - 1                                        # delante del determinante y sus adjetivos
            while p >= 0 and q - p <= 4 and (tokens[p][0].lower() in det or tokens[p][0].isdigit() or
                                             tokens[p][0].lower() in _GRADO or tokens[p][0].lower() in
                                             ("todo", "toda", "todos", "todas", "dos", "tres", "cuatro", "cinco") or
                                             self._info(m, tokens[p][0]).adj and tokens[p][0].islower() and (
                                                 not self._info(m, tokens[p][0]).sust or p > 0 and (
                                                     tokens[p - 1][0].lower() in det or
                                                     tokens[p - 1][0].lower() in PREPOSICIONES))):
                if tokens[p][0].lower() in ("del", "al"):
                    break
                p -= 1
            if p < 0 or re.search(r"[;:.!?¿¡]", t[tokens[p][2]:tokens[q][1]]):
                return False
            enlace = tokens[p][0].lower()
            coma = "," in t[tokens[p][2]:tokens[q][1]]
            if enlace in ("y", "e", "o", "u", "ni") or coma:
                if plural and not coma:                      # «lengua y cultura españolas»; con un
                    masculino = any(ga in "MC" for ga, _, _ in lecturas)       # masculino, «españoles»
                    return masculino or all(g != "M" for g, _ in self._info(m, tokens[j][0]).sust)
                if coma and not estado:
                    return False
            elif enlace not in PREPOSICIONES:
                # Dos sustantivos seguidos: «el coche patrulla blanco»
                y = self._info(m, tokens[p][0])
                return p == q - 1 and any(concuerda(g, n, ga, na) for g, n in y.sust for ga, na, _ in lecturas)
            elif enlace not in ("de", "del") and not estado and saltos == 0 and enlace not in ("para", "en", "con"):
                return False
            r = p if coma and enlace not in PREPOSICIONES | {"y", "e", "o", "u", "ni"} else p - 1
            pasos = 0
            while r >= 0 and pasos < 5:                      # el sustantivo anterior, con sus adjetivos detrás
                y = self._info(m, tokens[r][0])
                lr = tokens[r][0].lower()
                if re.search(r"[;:.!?¿¡]" if estado else r"[,;:.!?¿¡()]", t[tokens[r][2]:tokens[r + 1][1]]):
                    return False
                if len(lr) > 2 and y.sust and not y.cats & FUNCION and lr not in det:
                    if any(concuerda(g, n, ga, na) for g, n in y.sust for ga, na, _ in lecturas):
                        return True
                    if not y.adj:
                        break
                elif tokens[r][0][:1].isupper():
                    if any(na == "S" for _, na, _ in lecturas):
                        return True                          # «la España de Franco aislada»
                elif not y.adj and lr not in _GRADO and lr not in ("y", "e"):
                    return False
                r -= 1
                pasos += 1
            else:
                return False
            q = r
            saltos += 1
        return False

    def _adjetivo_delante(self, m, t, tokens, i, det, agregar):
        """Determinante + adjetivo + sustantivo, con uno de los tres en desacuerdo."""
        d, da, db = tokens[i]
        ld = d.lower()
        if ld not in det or d[1:] and not d[1:].islower():
            return
        k = i + 1
        if k < len(tokens) and (tokens[k][0].lower() in _NUMERALES or tokens[k][0].isdigit()):
            k += 1                                           # «los seis primeras tramos»
        if k + 1 >= len(tokens) or any(not self._pegados(t, tokens, q, q + 1) for q in range(i, k + 1)):
            return
        w, a, b = tokens[k]
        nombre, na, nb = tokens[k + 1]
        if w.endswith(("ésimo", "ésima", "décimo", "décima")):
            return                                           # «la nonagésimo tercera edición»
        lecturas = self._adjetivo_en(m, tokens, k, det, delante=True) if w.islower() else None
        if not lecturas and w in ("mismo", "misma", "mismos", "mismas", "propio", "propia"):
            lecturas = self._info(m, w).adj
        previo = tokens[i - 1][0].lower() if i and self._pegados(t, tokens, i - 1, i) else ""
        if ld in ("la", "los", "las") and self._info(m, w).tercera and previo not in PREPOSICIONES:
            return                                           # «la limpia Juan»: es el verbo
        if not lecturas or not nombre.islower() or len(nombre) < 3 or nombre in self._NO_NUCLEOS:
            return
        x, y = self._info(m, w), self._info(m, nombre)
        if not y.sust or y.cats & FUNCION or "ORG" in y.cats or nombre in _APOSICIONES or nombre in det:
            return
        fam, dg, dn = det[ld]
        x_sust = any(concuerda(dg, dn, g, n) for g, n in x.sust)       # ¿el primero puede ser el sustantivo?
        if x_sust and (y.adj or y.personas):
            return                                           # «el ciego cuenta», «la joven rusa»
        if any(concuerda(dg, dn, ga, nad) for ga, nad, _ in y.adj) and not y.participio and \
                any(concuerda(dg, dn, ga, nad) for ga, nad, _ in lecturas):
            return                                           # «el aproximante alveolar»
        if x.forma in _COLORES or i > 0 and tokens[i - 1][0].lower() in ("y", "e", "sobre") and ld in ("un", "una"):
            return                                           # «el verde oliva», «treinta y un viejos barcos»
        a_tonica = ld in ("el", "un", "algún", "ningún", "del", "al") and self._tonica(nombre) and ("F", "S") in y.sust
        det_y = a_tonica or any(concuerda(dg, dn, g, n) for g, n in y.sust)
        x_y = any(concuerda(g, n, ga, nad) for g, n in y.sust for ga, nad, _ in lecturas)
        det_x = any(concuerda(dg, dn, ga, nad) for ga, nad, _ in lecturas)
        if x_y and det_y:
            return
        if x_sust and (not det_y or dg == "C" and det_x):
            # El primero también es sustantivo y va con el determinante: «la joven promesa», «un rojo
            # sangre». Solo si el número no cuadra y el segundo no puede ser una aposición
            return
        if det_y:                                            # «un larga periodo», «la octavas prueba»
            compatibles = [(g, n) for g, n in sorted(y.sust) if a_tonica or concuerda(dg, dn, g, n)]
            g, n = compatibles[0]
            forma = self._flexion_adjetivo(m, lecturas, g if g != "C" else dg, n if n != "N" else dn, delante=True)
            if forma and forma != w.lower():
                agregar(a, b, "gramatica", f"«{w}» no concuerda con «{nombre}» ({_rasgos(g, n)}): «{forma} {nombre}».",
                        "CTX_CONCORDANCIA_ADJETIVO", [forma], "Concordancia")
            return
        if x_y:                                              # «el rancia nobleza», «su rudos secretos»
            if "A" in y.cats and k + 2 < len(tokens) and self._info(m, tokens[k + 2][0]).sust:
                return                                       # «la nonagésimo tercera edición»
            pares = {(g if g != "C" else ga, n if n != "N" else nad) for g, n in y.sust for ga, nad, _ in lecturas
                     if concuerda(g, n, ga, nad)}
            if len(pares) != 1:
                return
            g, n = pares.pop()
            if g == "C":
                g = dg if dg != "C" else "M"
            nuevo = self._determinante(fam, g, n)
            if nuevo and nuevo != ld:
                agregar(da, db, "gramatica",
                        f"«{d}» no concuerda con «{nombre}», que es {_rasgos(g, n)}: «{nuevo} {w} {nombre}».",
                        "CTX_CONCORDANCIA_DETERMINANTE", [_igualar(d, nuevo)], "Concordancia")
            return
        if det_x and not x.sust and not y.adj and not y.personas:     # «las viejas fotografía», «sus propias pirámide»
            generos = [ga for ga, nad, _ in lecturas if concuerda(dg, dn, ga, nad)]
            g = next((g for g, n in y.sust if n != dn and any(ga in ("C", g) or g == "C" for ga in generos)), None)
            otro = self._otro_numero(m, y.forma, g, dn) if g and dn in "SP" else None
            if otro:
                agregar(na, nb, "gramatica", f"«{nombre}» no concuerda con «{d} {w}»: «{otro}».",
                        "CTX_CONCORDANCIA_SUSTANTIVO", [_igualar(nombre, otro)], "Concordancia")


    def _superlativo(self, m, t, tokens, i, det, agregar):
        """«La más antiguas de la red», «es la único que…», «el primera de todos»: el adjetivo va con
        el artículo, porque el sustantivo no está."""
        d, da, db = tokens[i]
        if d.lower() not in ("el", "la", "los", "las") or i + 1 >= len(tokens) or not self._pegados(t, tokens, i, i + 1):
            return
        _, dg, dn = det[d.lower()]
        k = i + 1
        if tokens[k][0].lower() in ("más", "menos"):
            k += 1
            if k >= len(tokens) or not self._pegados(t, tokens, k - 1, k):
                return
            lecturas = self._adjetivo_en(m, tokens, k, det)
        elif _RE_NOMINAL.match(tokens[k][0]):
            lecturas = self._info(m, tokens[k][0]).adj
        else:
            return
        w, a, b = tokens[k]
        siguiente = tokens[k + 1][0].lower() if k + 1 < len(tokens) else ""
        if not lecturas or not w.islower() or any(concuerda(dg, dn, ga, na) for ga, na, _ in lecturas) or \
                k == i + 1 and siguiente not in ("que", "de", "del", "en", "entre", "junto", "con", "y") and \
                re.match(r"\s*[.,;:)]|\s*$", t[b:]) is None or self._sigue_su_nombre(m, t, tokens, k, lecturas):
            return
        forma = self._flexion_adjetivo(m, lecturas, dg, dn)
        if not forma or forma == w:
            return
        otro = {("M", "S"): "el", ("F", "S"): "la", ("M", "P"): "los", ("F", "P"): "las"}
        g, n, _ = sorted(lecturas)[0]
        agregar(a, b, "gramatica", f"«{w}» no concuerda con «{d}»: «{d} {t[tokens[i + 1][1]:a]}{forma}»" +
                (f" (o «{otro[(g, n)]} {t[tokens[i + 1][1]:a]}{w}»)." if (g, n) in otro else "."),
                "CTX_CONCORDANCIA_ADJETIVO", [forma], "Concordancia")

    def _adjetivo_suelto(self, m, t, tokens, k, det, agregar):
        """Adjetivo + sustantivo sin determinante: «por quinto vez», «presenta auténticas joya»,
        «mediante gruesa capas»."""
        if k == 0 or not self._pegados(t, tokens, k - 1, k) or not self._pegados(t, tokens, k, k + 1):
            return
        p = k - 1
        while p > 0 and tokens[p][0].lower() in ("muy", "tan", "más"):
            p -= 1
        previo, (w, a, b), (nombre, na, nb) = tokens[p][0].lower(), tokens[k], tokens[k + 1]
        if (previo, w) in _LOCUCIONES:
            return                                           # «establecer de nuevo paralelismos»
        z = self._info(m, previo)
        plural = previo in _NUMERALES or previo.isdigit() and previo != "1"
        if previo in det or not (previo in PREPOSICIONES - {"a"} or plural or
                                 z.personas and not z.sust and not z.adj and not z.cats & FUNCION):
            return
        if w in _ALTO_BAJO and nombre in _TRAS_ALTA and previo in ("de", "en", "a", "con", "por"):
            agregar(a, b, "gramatica", f"«{nombre}» es femenino: «{_ALTO_BAJO[w]} {nombre}».", "CTX_CONCORDANCIA_ADJETIVO",
                    [_ALTO_BAJO[w]], "Concordancia")         # «el tren de alto velocidad»
            return
        lecturas = self._adjetivo_en(m, tokens, k, det, delante=True)
        if not lecturas or not nombre.islower() or len(nombre) < 3 or nombre in self._NO_NUCLEOS:
            return
        x, y = self._info(m, w), self._info(m, nombre)
        ordinal = bool(_RE_NOMINAL.match(w))                 # «de terceras equipos»
        if x.sust and not ordinal or x.personas or x.participio or "ORG" in x.cats or w in _ADVERBIALES and not ordinal or \
                w in _ESTADOS or not y.sust or y.adj or y.cats & FUNCION or "ORG" in y.cats or "I" in y.cats or \
                y.personas and not (previo in PREPOSICIONES and not x.sust):          # («en numerosa especies»)
            return
        if any(concuerda(g, n, ga, nad) and (not plural or n in "PN") for g, n in y.sust for ga, nad, _ in lecturas):
            return
        g, n = sorted(y.sust)[0]
        if len(y.sust) > 1 or x.forma in _COLORES:
            return
        na_ = {nad for _, nad, _ in lecturas}
        if n == "S" and (plural or na_ == {"P"}) and w not in ("plenas", "plenos"):
            otro = self._otro_numero(m, y.forma, g, "P")
            if otro and (plural or m.frecuencia(otro) >= m.frecuencia(y.forma) - 3):
                if any(concuerda(g, "P", ga, nad) for ga, nad, _ in lecturas):
                    agregar(na, nb, "gramatica", f"«{nombre}» no concuerda con «{w}»: «{w} {otro}».",
                            "CTX_CONCORDANCIA_SUSTANTIVO", [otro], "Concordancia")
                return
        forma = self._flexion_adjetivo(m, lecturas, g, n, delante=True)
        if forma and forma != w:
            agregar(a, b, "gramatica", f"«{w}» no concuerda con «{nombre}» ({_rasgos(g, n)}): «{forma} {nombre}».",
                    "CTX_CONCORDANCIA_ADJETIVO", [forma], "Concordancia")


def _rasgos(g: str, n: str) -> str:
    genero = {"M": "masculino", "F": "femenino"}.get(g, "")
    numero = {"S": "singular", "P": "plural"}.get(n, "")
    return " ".join(x for x in (genero, numero) if x)


def _igualar(original: str, sugerencia: str) -> str:
    return sugerencia[:1].upper() + sugerencia[1:] if original[:1].isupper() else sugerencia
