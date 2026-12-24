"""
Tildes que dependen del papel de la palabra en la oración, y no solo de las palabras de al lado:

- «qué», «cómo» y «por qué» donde no se pregunta nada: «el libro qué leí», «creo qué sí viene»,
  «se fue por qué tenía sueño».
- Un verbo con tilde donde va un sustantivo, un adjetivo o una preposición: «una tardé espantosa»,
  «no fue tan gravé», «la relación entré ambos».
- Un pasado o un futuro sin la suya: «En 1929 acepto la invitación», «la cantante interpreto dos
  temas», «los comerciantes disfrutaran de una rebaja».

Usa el léxico (morfologia.py) y el lector de sujetos de concordancia.py. Sin léxico no hace nada.
"""
import re

_SIN_TILDE = str.maketrans("áéíóúÁÉÍÓÚ", "aeiouAEIOU")
_CON_TILDE = str.maketrans("aeio", "áéíó")


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


# Verbos y sustantivos que introducen una pregunta indirecta («no sé qué…», «explicó por qué…»)
_PREGUNTAN = _conjunto("""
saber preguntar decir explicar entender comprender averiguar ver mirar imaginar descubrir recordar olvidar contar
mostrar enseñar decidir adivinar ignorar desconocer elegir escoger pensar conocer discutir determinar definir depender
importar dudar aprender leer oír escuchar notar observar señalar indicar precisar aclarar revelar analizar estudiar
investigar plantear calcular predecir interrogar cuestionar debatir describir especificar detallar comentar confesar
exponer justificar reflexionar meditar considerar comprobar verificar examinar evaluar valorar consultar informar
advertir demostrar resolver acordar proponer sugerir intuir percibir captar interpretar razonar argumentar relatar
narrar dictar anunciar avisar confirmar probar buscar encontrar hallar fijar interesar preocupar extrañar intrigar
sorprender asombrar apreciar constatar documentar ilustrar reflejar pasar dar tener haber
""")
_NOMBRES_QUE_PREGUNTAN = _conjunto("""
idea pregunta preguntas duda dudas cuestión cuestiones claro razón razones motivo motivos causa causas misterio
explicación explicaciones respuesta respuestas incógnita incógnitas enigma problema importa título capítulo
""")
_INTERROGATIVOS = _conjunto("qué cómo cuándo dónde quién quiénes cuál cuáles cuánto cuánta cuántos cuántas adónde")
# Tras estos verbos va «que», no una pregunta («creo que», «espero que»)
_CREER = _conjunto("""
creer opinar sospechar esperar desear afirmar asegurar negar temer lograr conseguir parecer confiar suponer permitir
impedir evitar exigir insistir querer rogar suplicar poder
""")
_ANTECEDENTES = _conjunto("algo nada alguien nadie eso esto aquello todo único única primero último lo ello mismo otro otra "
                          "otros otras")
_ANTE_QUE = _conjunto("más menos mejor peor mayor menor igual así ya siempre puesto dado visto sino antes después mismo misma "
                      "mismos mismas")
# Verbos que solo introducen una pregunta si la llevan pegada: «aprendió cómo», «no tiene qué comer»
_PREGUNTAN_DE_CERCA = _conjunto("""
pasar dar tener haber aprender leer oír escuchar notar buscar encontrar hallar probar enseñar
""")
# «la manera en que», «el día en que»: con estos no hay pregunta que valga
_EN_QUE = _conjunto("""
manera forma modo momento día noche año época hora instante caso casos lugar sitio casa medida punto etapa situación país
ciudad mundo ocasión ocasiones mes semana siglo período periodo fecha sentido circunstancia circunstancias
""")
# Lo que puede ir justo antes del pronombre «te» y nunca antes de una taza de té
_ANTE_TE = _conjunto("""
que no ya si cuando seguro segura siempre también tampoco nunca aunque como porque donde quien yo él ella nadie todos todas
ellos ellas quizá quizás ojalá hoy ayer mañana ahora entonces luego jamás apenas casi mientras pues acaso solo sólo
""")
_AYER = _conjunto("ayer anoche anteayer antier")
_TENER_QUE = _conjunto("comer decir hacer ponerse ver leer beber llevar temer perder ofrecer contar envidiar darle")
_CLITICOS = _conjunto("me te se le les lo la los las nos os")
_NI_NO = _conjunto("no ni ya también nunca siempre todavía")

# Determinantes que no pueden ser pronombre («la tomé», «lo apoyó») ni confundirse con «él»
_DET_SEGUROS = _conjunto("""
un una este esta ese esa aquel aquella su mi tu nuestro nuestra vuestro vuestra cada otro otra ningún ninguna algún
alguna primer primera gran buen mal cierto cierta mucho mucha poco poca tanto tanta del al dicho dicha
""")
_PREPOSICIONES = _conjunto("a de en con por para sin desde hacia entre sobre ante contra durante mediante bajo")
_GRADO = _conjunto("tan muy más menos bastante demasiado poco algo")

# Pasado sin tilde: lo que puede ir justo delante del verbo
_SUJETOS = _conjunto("él ella usted esto eso aquello alguien nadie quien")
_ENTRE_SUJETO_Y_VERBO = _conjunto("""
no ya también nunca siempre finalmente además luego después entonces apenas casi solo sólo tampoco jamás se le les lo
la los las
""")
_ENLACES = _conjunto("""
y e pero aunque cuando mientras donde que porque pues sino como hasta apenas luego entonces después además asimismo
finalmente posteriormente también incluso donde quien ya
""")
# Primera persona en -o que casi siempre lo es de verdad
_DE_VERDAD_YO = _conjunto("""
creo pienso digo quiero espero supongo recuerdo siento necesito puedo tengo hago vengo pongo salgo veo doy soy estoy
conozco parezco ofrezco agradezco deseo confieso reconozco prefiero entiendo sé temo juro prometo ruego lamento apuesto
opino considero imagino llamo hablo trabajo vivo gano como corro voy traigo llevo
""")
_PRIMERA = _conjunto("yo me mi mis mí conmigo mío mía míos mías nosotros nosotras nos nuestro nuestra nuestros nuestras")
# Con sustantivo homónimo hace falta ver algo detrás que pida verbo («Ford intento meter»)
_ABREN_SUBORDINADA = _conjunto("""
que si como cuando aunque ojalá quizá quizás para sin antes donde quien quienes cual cuales cuyo cuya cuyos cuyas
mientras hasta acaso posiblemente probablemente tal lo según apenas conforme cuanto cuantos cuanta cuantas porque pues
cualquiera cualesquiera así salvo excepto fuera sea más mejor antes
qué cómo cuándo dónde quién quiénes cuál cuáles cuánto cuánta cuántos cuántas adónde
""")
_LITERARIOS = _conjunto("quisiera debiera pudiera hubiera hubiese quisieran debieran pudieran hubieran fuera fueran dijera")
_AFIRMAN_FUTURO = _conjunto("creer pensar decir asegurar afirmar prometer anunciar confirmar prever estimar calcular")


class ReglasTildes:
    """Parte de ReglasContexto (usa self._info, self._sujeto, self._lemas_verbales, self._pausa…)."""

    def _tildes_lexico(self, t, tokens, agregar):
        m = self._morfo_disponible()
        if m is None or len(tokens) < 2:
            return
        bajos = [w.lower() for w, _, _ in tokens]
        self._que_sin_pregunta(m, t, tokens, bajos, agregar)
        self._por_que_sin_pregunta(m, t, tokens, bajos, agregar)
        self._pronombres_con_tilde(m, t, tokens, bajos, agregar)
        self._verbo_por_nombre(m, t, tokens, bajos, agregar)
        self._pasado_sin_tilde(m, t, tokens, bajos, agregar)
        self._futuro_sin_tilde(m, t, tokens, bajos, agregar)

    # ------------------------------------------------------------------ ayudas
    @staticmethod
    def _preguntando(t, i) -> bool:
        """¿La posición i está dentro de «¿…?» o «¡…!»?"""
        antes = t[max(0, i - 400):i]
        return antes.rfind("¿") > antes.rfind("?") or antes.rfind("¡") > antes.rfind("!")

    def _hay_pregunta_antes(self, m, bajos, i, desde=0, de_cerca=False) -> bool:
        """¿Algo antes del token i introduce una pregunta indirecta? («no sé…», «la duda de…»)"""
        for q in range(max(desde, i - 14), i):
            p = bajos[q]
            if p in _INTERROGATIVOS and q != i or p in _NOMBRES_QUE_PREGUNTAN:
                return True
            lemas = self._lemas_verbales(m, p).keys() & _PREGUNTAN
            if lemas and not (lemas <= {"pasar", "dar", "tener", "haber"} and i - q > 4) and \
                    not (de_cerca and lemas <= _PREGUNTAN_DE_CERCA and i - q > 1) and \
                    not (q + 1 < i and bajos[q + 1] == "que" and i - q > 3):
                return True
        return False

    def _verbo_en(self, m, bajos, q) -> bool:
        """¿En q empieza un predicado? («sabes», «no sabe», «le regaló», «se cobra»)"""
        while q < len(bajos) and (bajos[q] in _CLITICOS or bajos[q] in _NI_NO):
            q += 1
        return q < len(bajos) and any(True for _ in m.verbos(bajos[q]))

    # ------------------------------------------------------------------ «el libro qué leí»
    def _que_sin_pregunta(self, m, t, tokens, bajos, agregar):
        n = len(bajos)

        def quitar(i, bien, mensaje):
            w, a, b = tokens[i]
            agregar(a, b, "ortografia", mensaje, "CTX_TILDE_SOBRANTE", [bien], "Tilde diacrítica")

        for i in range(1, n - 1):
            w = tokens[i][0]
            if w not in ("qué", "cómo", "cuándo") or self._preguntando(t, tokens[i][1]):
                continue
            siguiente = bajos[i + 1]
            pausa_antes = self._pausa(t, tokens, i - 1, i)
            if self._pausa(t, tokens, i, i + 1):
                continue
            if w == "cuándo":
                # «aprendió a nadar cuándo tenía tres años»
                if not pausa_antes and self._verbo_en(m, bajos, i + 1) and not self.es_infinitivo(siguiente) and \
                        bajos[i - 1] not in _NI_NO | {"y", "o", "de", "desde", "hasta", "sobre", "según", "para", "sé"} and \
                        not self._hay_pregunta_antes(m, bajos, i, de_cerca=True):
                    quitar(i, "cuando", "Aquí no pregunta nada: «cuando», sin tilde.")
                continue
            if w == "cómo":
                if siguiente == "si" and i + 2 < n and any(self._subjuntivo_pasado(b) for b in bajos[i + 2:i + 6]) and \
                        not self._hay_pregunta_antes(m, bajos, i):
                    quitar(i, "como", "En una comparación va sin tilde: «como si…».")
                elif pausa_antes and siguiente in ("en", "el", "los", "un", "una", "por", "a", "para") and \
                        not self._hay_pregunta_antes(m, bajos, i):
                    quitar(i, "como", "Aquí no pregunta nada: «como», sin tilde.")
                continue
            p = bajos[i - 1]
            mensaje = "Aquí no pregunta ni exclama nada: «que», sin tilde."
            lemas = self._lemas_verbales(m, p)
            # «considerar qué la película», «Entonces, qué el último»: tras «qué» no cabe un artículo
            if siguiente in self._DETERMINANTES and siguiente not in ("al", "del", "poco", "mucho", "cada", "otro", "otra") \
                    and tokens[i + 1][0].islower():
                r = self._grupo_con_det(m, t, tokens, i + 1)
                ambiguo = siguiente in ("la", "los", "las", "lo") and (not r or self._verbo_en(m, bajos, i + 2))
                if r and not ambiguo and p != "por" and \
                        (p not in _PREPOSICIONES or not self._hay_pregunta_antes(m, bajos, i)) and \
                        not (self._verbo_en(m, bajos, i + 2) and self._hay_pregunta_antes(m, bajos, i)):
                    quitar(i, "que", mensaje)
                    continue
            if pausa_antes:
                # «Por él suspiró Yehudi Menuhin, qué elogió su sonoridad»: «el cual»
                x = self._info(m, p)
                if re.fullmatch(r"\s*,\s*", t[tokens[i - 1][2]:tokens[i][1]]) and "?" not in t[tokens[i][2]:tokens[-1][2] + 2] and (
                        tokens[i - 1][0][:1].isupper() and i > 1 or x.sust and not x.personas) and any(
                            v.persona == "3" and v.clave[2:4] in ("IS", "II") for v in m.verbos(siguiente)) and \
                        not self._info(m, siguiente).sust and not self._hay_pregunta_antes(m, bajos, i):
                    quitar(i, "que", mensaje)
                continue
            previa = bajos[i - 2] if i >= 2 and not self._pausa(t, tokens, i - 2, i - 1) else ""
            if (p == "a" and previa in ("debido", "gracias", "pese", "frente", "respecto") or
                p == "en" and previa in _EN_QUE and i >= 3 and bajos[i - 3] in self._DETERMINANTES) and \
                    not self._hay_pregunta_antes(m, bajos, i):
                quitar(i, "que", mensaje)                    # «debido a qué ese año», «la manera en qué hablas»
                continue
            if p == "lo" and self._verbo_en(m, bajos, i + 1):
                quitar(i, "que", "«Lo que», sin tilde.")
                continue
            if p in _ANTE_QUE and not self._hay_pregunta_antes(m, bajos, i):
                quitar(i, "que", mensaje)                    # «así qué», «más qué», «sino qué»
                continue
            # «tiene qué comprobar los números»
            objeto = bajos[i + 2] if i + 2 < n and not self._pausa(t, tokens, i + 1, i + 2) else ""
            if "tener" in lemas and self.es_infinitivo(siguiente) and (
                    objeto in ("el", "la", "los", "las", "un", "una", "mi", "tu", "su", "este", "esta") or
                    siguiente not in _TENER_QUE and
                    not any(b in ("no", "ni", "sin", "nada", "apenas", "nunca", "tampoco") for b in bajos[max(0, i - 5):i])):
                quitar(i, "que", "En «tener que» + infinitivo (obligación), «que» va sin tilde.")
                continue
            if not self._verbo_en(m, bajos, i + 1) or self.es_infinitivo(siguiente):
                continue
            # «creo qué sabes», «puede qué pases»
            if lemas.keys() & _CREER and "V" in lemas.values() and not m.sustantivo(p) and (
                    "creer" not in lemas or siguiente in _NI_NO or
                    not any(b in ("no", "ni") for b in bajos[max(0, i - 6):i])) and \
                    ("poder" not in lemas or p in ("puede", "podría", "pudiera")):
                quitar(i, "que", mensaje)
                continue
            # «algo qué tienes», «la botella de champaña qué había reservado»
            x = self._info(m, p)
            es_nombre = p in _ANTECEDENTES or x.sust and not (x.personas and (
                i < 2 or bajos[i - 2] not in self._DETERMINANTES and bajos[i - 2] not in _PREPOSICIONES)) or \
                x.adj and not x.personas and i >= 2 and (self._info(m, bajos[i - 2]).sust or bajos[i - 2] == "lo")
            if es_nombre and not self._hay_pregunta_antes(m, bajos, i):
                quitar(i, "que", mensaje)

    # ------------------------------------------------------------------ «se fue por qué tenía sueño»
    def _por_que_sin_pregunta(self, m, t, tokens, bajos, agregar):
        n = len(bajos)
        for i in range(n):
            w, a, b = tokens[i]
            if w == "porqué":
                p = bajos[i - 1] if i and not self._pausa(t, tokens, i - 1, i) else ""
                if p in self._DETERMINANTES or p in ("de", "sin", "con", "a") or \
                        i >= 2 and bajos[i - 2] in self._DETERMINANTES and self._info(m, p).adj and not self._info(m, p).sust:
                    continue                                 # «el porqué», «un buen porqué»
                abre = re.search(r"¿\s*(?:y\s+|pero\s+|entonces\s+)?$", t[max(0, a - 12):a])
                obliga = i and i + 1 < n and self.es_infinitivo(bajos[i + 1]) and \
                    self._lemas_verbales(m, p).keys() & {"tener", "haber"}      # «no tienes por qué ir»
                if abre or obliga or i and (self._pregunta_previa(t, tokens, bajos, i, estricto=False) or
                                            self._pregunto_a_alguien(m, t, tokens, bajos, i)):
                    agregar(a, b, "ortografia", "En una pregunta, directa o indirecta, se escribe separado: «por qué».",
                            "CTX_POR_QUE", ["por qué", "porque"], "Porque / por qué")
                elif i and i + 1 < n and not self._pausa(t, tokens, i, i + 1) or i and re.match(r"[,\s]", t[b:b + 1]):
                    agregar(a, b, "ortografia", "Para dar una causa se escribe junto y sin tilde: «porque» (= ya que).",
                            "CTX_POR_QUE", ["porque", "por qué"], "Porque / por qué")
                continue
            if w != "por" or i == 0 or i + 2 >= n or tokens[i + 1][0] != "qué" or \
                    self._pausa(t, tokens, i, i + 2) or self._preguntando(t, a):
                continue
            p = bajos[i - 1]
            verbo = self._lemas_verbales(m, p).keys()
            if i >= 2 and bajos[i - 2] in ("lo", "la", "los", "las") and verbo and not self.es_infinitivo(bajos[i + 2]) and \
                    not self._pausa(t, tokens, i - 2, i) and not self._info(m, p).sust or \
                    p == "sino" and not self._hay_pregunta_antes(m, bajos, i):
                agregar(a, tokens[i + 1][2], "ortografia",   # «Te lo digo por qué te quiero»
                        "Aquí da la causa: se escribe junto y sin tilde, «porque» (= ya que).",
                        "CTX_POR_QUE", ["porque", "por qué"], "Porque / por qué")
                continue
            if self._pausa(t, tokens, i - 1, i) or self.es_infinitivo(bajos[i + 2]) or \
                    p in ("y", "o", "e", "ni", "sino", "de", "del", "sobre", "he", "ahí", "aquí", "así", "es", "era", "fue",
                          "está", "según", "hay", "nada", "mucho", "ningún", "tan", "el", "un", "su", "este") and \
                    not (p in ("y", "o") and i > 5):
                continue
            if "haber" in verbo or self._hay_pregunta_antes(m, bajos, i, de_cerca=True) and "tener" not in verbo:
                continue
            agregar(a, tokens[i + 1][2], "ortografia",
                    "Aquí da la causa: se escribe junto y sin tilde, «porque» (= ya que).",
                    "CTX_POR_QUE", ["porque"], "Porque / por qué")

    def _pregunto_a_alguien(self, m, t, tokens, bajos, i) -> bool:
        """«Tom le preguntó a Mary porqué…», «no me ha dicho por que…»: el verbo que pregunta está algo antes."""
        for q in range(i - 1, max(-1, i - 5), -1):
            if self._pausa(t, tokens, q, q + 1):
                return False
            lemas = self._lemas_verbales(m, bajos[q]).keys()
            if "preguntar" in lemas and not m.sustantivo(bajos[q]):
                return True
            if lemas & {"decir", "saber", "explicar", "contar"} and q == i - 1 and \
                    any(b in ("no", "nunca", "ni", "nadie") for b in bajos[max(0, q - 4):q]):
                return not any(b in ("lo", "la") for b in bajos[max(0, q - 3):q])
        return False

    # ------------------------------------------------------------------ «en él que», «él PNV», «sé le da»
    def _pronombres_con_tilde(self, m, t, tokens, bajos, agregar):
        n = len(bajos)
        for i in range(n - 1):
            w, a, b = tokens[i]
            if self._pausa(t, tokens, i, i + 1):
                continue
            s = tokens[i + 1][0]
            if bajos[i] == "él" and (
                    s == "que" and i and bajos[i - 1] in ("en", "con", "por", "sobre", "tras", "desde", "hasta", "contra",
                                                          "bajo", "ante") and i + 2 < n
                    or len(s) > 1 and s.isupper() and s.isalpha()
                    # «acudir ante él Emperador», «se estableció en él Senado»
                    or s[:1].isupper() and s[1:].islower() and i and not m.es_nombre(s) and
                    m.frecuencia(s.lower()) >= 10 and ("M", "S") in m.sustantivo(s.lower())
                    # «quiero ser él que más se relaje»
                    or s == "que" and i and i + 2 < n and bajos[i + 2] in ("más", "menos", "mejor", "peor") and
                    "ser" in self._lemas_verbales(m, bajos[i - 1])):
                agregar(a, b, "ortografia", "Aquí es el artículo «el», sin tilde. «Él» es el pronombre (él vino).",
                        "CTX_TILDE_SOBRANTE", ["El" if w[0] == "É" else "el"], "Tilde diacrítica")
            elif bajos[i] == "té" and (i == 0 or bajos[i - 1] in _ANTE_TE or bajos[i - 1] in _CLITICOS):
                x = self._info(m, s)                         # «Seguro té has enterado», «que té amarán»
                if x.personas and not (x.sust or x.adj or x.cats & {"OSP"}) and not (
                        i and bajos[i - 1] == "que" and (self._preguntando(t, a) or ("2", "S") in x.personas and s != "has")) and \
                        not (i == 0 and x.tercera and s in ("es", "está", "era", "tiene", "cuesta", "sabe")):
                    agregar(a, b, "ortografia", "Aquí es el pronombre «te», sin tilde. «Té» es la bebida.",
                            "CTX_TILDE_SOBRANTE", ["Te" if w[0] == "T" else "te"], "Tilde diacrítica")
            elif w == "sé" and s in _CLITICOS and i + 2 < n and i:
                x = self._info(m, bajos[i + 2])
                if x.tercera and (s in ("le", "les", "me", "te", "nos") or not (x.sust or x.adj) and s != "lo" or
                                  s == "lo" and bajos[i + 2] != "que" and not (x.sust or x.adj)):
                    agregar(a, b, "ortografia", "Aquí es el pronombre «se», sin tilde. «Sé» es del verbo «saber» (yo sé).",
                            "CTX_TILDE_SOBRANTE", ["se"], "Tilde diacrítica")

    # ------------------------------------------------------------------ «una tardé espantosa»
    def _verbo_por_nombre(self, m, t, tokens, bajos, agregar):
        n = len(bajos)
        if tokens[0][0] == "Sobré" and bajos[1] in self._DETERMINANTES:
            self._sin_su_tilde(tokens[0], "Sobre", "Aquí es la preposición «sobre», sin tilde.", agregar)
        for i in range(1, n):
            w, a, b = tokens[i]
            if len(w) < 4 or not w.islower() or self._pausa(t, tokens, i - 1, i):
                continue
            p = bajos[i - 1]
            siguiente = bajos[i + 1] if i + 1 < n and not self._pausa(t, tokens, i, i + 1) else ""
            if w == "entré":
                # «la relación entré ambos»: «entrar» no lleva complemento directo
                if (siguiente in self._DETERMINANTES or siguiente in ("ambos", "ambas", "ellos", "ellas", "nosotros") or
                    siguiente in self._NUMEROS_LISTA or tokens[min(i + 1, n - 1)][0][:1].isupper() and "y" in bajos[i + 2:i + 6]) \
                        and siguiente not in ("al", "del") and p not in (
                            "que", "cuando", "yo", "no", "ya", "y", "si", "donde", "aunque", "como", "apenas", "después",
                            "luego", "también", "nunca", "ayer", "hoy", "allí", "solo", "sólo"):
                    self._sin_su_tilde(tokens[i], "entre", "Aquí es la preposición «entre», sin tilde.", agregar)
                continue
            if w == "sobré":                                 # casi nadie dice «yo sobré»
                if p not in ("yo", "me", "que", "no", "ya", "siempre", "nunca", "casi", "y") or siguiente in self._DETERMINANTES or \
                        siguiente == "todo":
                    self._sin_su_tilde(tokens[i], "sobre", "Aquí es la preposición «sobre», sin tilde.", agregar)
                continue
            if w[-1] not in "áéíó" or w in ("está", "aquí", "allí", "ahí", "así", "café", "allá", "acá", "quizá", "mamá",
                                            "papá", "también", "jamás", "sofá", "bebé"):
                continue
            sin = w[:-1] + w[-1].translate(_SIN_TILDE)
            x, y = self._info(m, w), self._info(m, sin)
            existe = m.conocida(w)
            if existe and (not x.personas or x.sust or x.adj or "ORG" in x.cats) or not existe and p != "a" or \
                    not m.conocida(sin):
                continue
            previa = bajos[i - 2] if i >= 2 and not self._pausa(t, tokens, i - 2, i - 1) else ""
            y_nombre = {g for g, num in y.sust if num in "SN"}
            bien = False
            verbo_antes = previa in ("es", "son", "era", "eran", "fue") or bool(previa) and not self._info(m, previa).sust and (
                self._info(m, previa).personas or self._info(m, previa).participio or self.es_infinitivo(previa))
            if p in _DET_SEGUROS or p == "el" and previa and (previa in _PREPOSICIONES or verbo_antes) or \
                    p in ("la", "los", "las") and (previa in _PREPOSICIONES or verbo_antes and previa not in ("ha", "ya") and
                                                   not self._info(m, previa).adj):
                g = self._DETERMINANTES[p][1] if p in self._DETERMINANTES else "M" if p in (
                    "primer", "buen", "mal", "tanto", "mucho", "poco", "cierto") else "C"
                bien = any(h in (g, "C") or g == "C" for h in y_nombre) or \
                    any(r[0] in (g, "C") or g == "C" for r in y.adj if r[1] in "SN") and bool(self._info(m, siguiente).sust)
                if p in ("mucho", "poco", "tanto", "mi", "tu") and not y_nombre or \
                        p in ("otro", "otra") and siguiente not in ("de", "que") and not self._info(m, siguiente).adj or \
                        p in ("este", "esta", "ese", "esa", "aquel", "aquella", "un", "una", "cada") and (
                            siguiente in ("a", "al") or siguiente in self._DETERMINANTES):
                    bien = False                             # «la vida de otro renunció a…»: pronombre
            elif p == "medio" and sin == "ambiente":
                bien = True                                  # «el medio ambienté»
            elif p == "a" and y_nombre and siguiente in ("de", "del"):
                bien = True                                  # «a puntó de»
            elif p in _GRADO and (y.adj or "ORG" in y.cats) and p not in ("algo", "poco"):
                bien = not (p in ("más", "menos") and previa in ("que", "lo", ""))
            elif p in _PREPOSICIONES and y_nombre and p not in ("a", "entre"):
                bien = True                                  # «16 de agostó», «en juegó»
            elif w in ("justó", "juntó") and siguiente == "a" and (
                    self.es_infinitivo(p) or self._lemas_verbales(m, p).keys() and p not in _CLITICOS):
                bien = True                                  # «llega justó a tiempo», «sentarme juntó a ti»
            if bien:
                self._sin_su_tilde(tokens[i], sin, f"Aquí no es un verbo («{w}»): «{sin}», sin tilde.", agregar)
        # «Los leonés suelen quedarse»
        for i in range(n - 1):
            w = tokens[i + 1][0]
            if bajos[i] in ("los", "unos", "estos", "esos", "sus", "mis", "tus", "aquellos") and w.endswith("és") and \
                    w.islower() and not self._pausa(t, tokens, i, i + 1):
                sin = w[:-2] + "es"
                if ("M", "P") in m.sustantivo(sin) and ("M", "P") not in m.sustantivo(w) and w != "bebés":
                    self._sin_su_tilde(tokens[i + 1], sin, f"En plural no lleva tilde: «{sin}».", agregar)

    @staticmethod
    def _sin_su_tilde(token, sin, mensaje, agregar):
        agregar(token[1], token[2], "ortografia", mensaje, "CTX_TILDE_VERBO", [sin], "Tildes según el contexto")

    # ------------------------------------------------------------------ «la cantante interpreto»
    def _pasado_sin_tilde(self, m, t, tokens, bajos, agregar):
        """Una primera persona en -o donde el sujeto es otro, o en una oración que cuenta en pasado lo que
        hizo otra persona."""
        n = len(bajos)
        for i in range(1, n):
            w, a, b = tokens[i]
            if len(w) < 4 or not w.islower() or w[-1] != "o" or w in _DE_VERDAD_YO and w not in ("llevo", "hablo", "gano"):
                continue
            con = w[:-1] + "ó"
            x = self._info(m, w)
            esdrujula = None if x.sust or x.adj else self._esdrujula(m, w, bajos, i)     # «un acto publico»
            if esdrujula:
                agregar(a, b, "ortografia", f"El adjetivo lleva tilde: «{esdrujula}». «{w}» es del verbo (yo {w}).",
                        "CTX_TILDE_VERBO", [esdrujula], "Tildes según el contexto")
                continue
            if ("1", "S") not in x.personas or x.tercera or not any(
                    v.persona == "3" and v.clave[2:4] == "IS" for v in m.verbos(con)):
                continue
            siguiente = bajos[i + 1] if i + 1 < n and not self._pausa(t, tokens, i, i + 1) else ""
            nominal = bool(x.sust or x.adj or x.cats - {"V"} & {"ORG", "OSP", "OCS", "OCC"})
            ayer = bajos[i - 1] in _AYER and not self._pausa(t, tokens, i - 1, i) or siguiente in _AYER
            segun = bajos[i - 1] == "según" and (siguiente in _AYER | {"hoy", "el", "la", "los", "las", "su", "un", "una"} or
                                                 i + 1 < n and tokens[i + 1][0][:1].isupper() or
                                                 siguiente == "a" and i + 2 < n and tokens[i + 2][0][:1].isupper())
            if (ayer or segun) and "yo" not in bajos[max(0, i - 6):i] and bajos[i - 1] not in ("me", "nos") and not (
                    nominal and (bajos[i - 1] in self._DETERMINANTES or bajos[i - 1] in _PREPOSICIONES or
                                 self._info(m, bajos[i - 1]).sust and siguiente in _AYER or
                                 any(self._info(m, x).personas and not self._info(m, x).sust for x in bajos[max(0, i - 9):i]))):
                agregar(a, b, "ortografia",                  # «ayer quedo patente», «según indico hoy el ministro»
                        f"Si cuentas lo que hizo otra persona en el pasado, lleva tilde: «{con}». Sin tilde, «{w}» es "
                        f"presente (yo {w}).", "CTX_TILDE_PRETERITO_3", [con], "Tilde según el tiempo verbal")
                continue
            if nominal and not self._pide_verbo(m, tokens, bajos, i, siguiente):
                continue
            if bajos[i - 1] in ("me", "te", "se", "le", "les", "nos"):
                nominal = False                              # «y le quito la licencia»: tras el pronombre va un verbo
            k = i                                            # el sujeto termina en k
            while k > 0 and bajos[k - 1] in _ENTRE_SUJETO_Y_VERBO and not self._pausa(t, tokens, k - 1, k):
                k -= 1
            if k == 0 or "yo" in bajos[max(0, i - 6):i]:
                continue
            pausa = self._pausa(t, tokens, k - 1, k)
            clitico_ambiguo = k < i and bajos[i - 1] in ("la", "los", "las", "lo") and nominal
            if clitico_ambiguo:
                continue
            otro = not pausa and (bajos[k - 1] in _SUJETOS or self._nombre_sujeto(m, t, tokens, k)) or \
                not pausa and self._acaba_en_sujeto(m, t, tokens, k) or pausa and self._sujeto_con_inciso(m, t, tokens, k)
            if otro and bajos[i - 1] in ("lo", "la", "los", "las") and k < i and bajos[k - 1] not in _SUJETOS and \
                    not self._nombre_sujeto(m, t, tokens, k) and self._es_el_objeto(m, bajos, k, bajos[i - 1]):
                continue                                     # «Esa casa la compro mañana»
            if not otro and not nominal:
                otro = self._cuenta_de_otro(m, t, tokens, bajos, i, k, pausa)
            if not otro:
                continue
            agregar(a, b, "ortografia",
                    f"Si cuentas lo que hizo otra persona en el pasado, lleva tilde: «{con}». Sin tilde, «{w}» es "
                    f"presente (yo {w}).", "CTX_TILDE_PRETERITO_3", [con], "Tilde según el tiempo verbal")

    def _pide_verbo(self, m, tokens, bajos, i, siguiente) -> bool:
        """«Ford intento meter», «Chipiez dibujo sorprendentes reconstrucciones», «Él logro finalmente su…»"""
        if bajos[i - 1] in ("lo", "le", "les", "se"):
            return True
        propio = self._info(m, bajos[i])
        if bajos[i] == "basto" and siguiente in ("para", "con"):
            return True
        if (propio.adj or propio.cats & {"ORG", "OSP"}) and bajos[i - 1] not in ("él", "ella", "usted", "esto", "eso"):
            return False                                     # «un espejo roto se…», «la Virgen bajo el dogma»
        if not siguiente or siguiente in ("de", "del", "y", "o", "en", "con", "por", "para"):
            return bajos[i - 1] in ("él", "ella", "usted", "esto", "eso")
        x = self._info(m, siguiente)
        return siguiente in self._DETERMINANTES or siguiente in _CLITICOS or siguiente == "que" or \
            self.es_infinitivo(siguiente) or siguiente.endswith("mente") or siguiente in ("a", "hoy", "también", "además") or \
            any(r[1] == "P" for r in x.adj) and not x.personas

    def _es_el_objeto(self, m, bajos, k, pronombre) -> bool:
        """¿El sustantivo que hay antes de k concuerda con lo/la/los/las? Entonces puede ser lo que se compra."""
        g, n = {"lo": "MS", "la": "FS", "los": "MP", "las": "FP"}[pronombre]
        for j in range(k - 1, max(-1, k - 12), -1):
            if bajos[j] in self._DETERMINANTES:
                return any(x in (g, "C") and y in (n, "N") for x, y in m.sustantivo(bajos[j + 1]))
        return False

    def _nombre_sujeto(self, m, t, tokens, k) -> bool:
        """«Ford intento…», «…el romano Pietro Della Valle visito»: acaba en un nombre propio."""
        w, a, _ = tokens[k - 1]
        if not w[:1].isupper() or not w[1:].islower() or w.lower() in ("dios",) and False:
            return False
        if self._inicio_de_oracion(t, a) and self._valida(w.lower()) and w not in self._PILA_CLARA:
            return False
        q = k - 1
        while q > 0 and tokens[q - 1][0][:1].isupper() and not self._pausa(t, tokens, q - 1, q):
            q -= 1
        antes = tokens[q - 1][0].lower() if q and not self._pausa(t, tokens, q - 1, q) else ""
        # «en España trabajo», «de Juan»: no es el sujeto
        return antes not in _PREPOSICIONES and antes not in ("del", "al", "y", "según", "hasta") and \
            not (antes and self._info(m, antes).personas and not self._info(m, antes).sust)

    def _acaba_en_sujeto(self, m, t, tokens, k) -> bool:
        """¿Hasta k hay un sujeto completo en singular? («la cantante», «El gran itinerario del viaje»)"""
        sub = tokens[:k]
        for i in range(k - 1, max(-1, k - 12), -1):
            hueco = t[sub[i - 1][2]:sub[i][1]] if i else ""
            if sub[i][0].lower() in self._DETERMINANTES and (
                    i == 0 or not hueco.strip() and self._abre_sujeto(t, sub, i) or hueco in (", ", ". ", "; ")):
                self._quiza_varios = False
                r = self._sujeto(m, t, sub, i)
                if r and r[0] == k and r[2] == "S" and not self._quiza_varios:
                    return True
            if re.search(r"[,;:.!?¿¡()«»“”\"—–]", hueco):
                return False
        return False

    def _sujeto_con_inciso(self, m, t, tokens, k) -> bool:
        """«La ministra de Sanidad, Celia Villalobos, recalco…», «Pío Cabanillas, director de RTVE, resalto…»"""
        for i in range(k - 1, -1, -1):
            if i and re.search(r"[;:.!?¿¡()«»“”\"—–]", t[tokens[i - 1][2]:tokens[i][1]]):
                break
        else:
            i = 0
        for j in range(i, k - 1):
            if tokens[j][0].lower() in self._DETERMINANTES and self._abre_sujeto(t, tokens, j):
                self._quiza_varios = False
                r = self._sujeto(m, t, tokens, j)
                if r and r[0] == k and r[2] == "S" and not self._quiza_varios:
                    return True
        # nombre propio al empezar y, entre comas, su cargo
        j = i
        while j < k and tokens[j][0][:1].isupper() and tokens[j][0][1:].islower() and not self._pausa(t, tokens, j, j + 1):
            j += 1
        if j < k and j > i and tokens[j][0][:1].isupper() and re.fullmatch(r",\s*", t[tokens[j][2]:tokens[j + 1][1]]) and j + 1 < k:
            cargo = self._info(m, tokens[j + 1][0])
            dentro = [w.lower() for w, _, _ in tokens[j + 1:k]]
            return bool(cargo.sust and not cargo.personas) and tokens[j + 1][0].islower() and not any(
                "," in t[tokens[q][2]:tokens[q + 1][1]] for q in range(j + 1, k - 1)) and not any(
                    self._info(m, w).personas and not self._info(m, w).sust and not self._info(m, w).adj for w in dentro)
        return False

    def _esdrujula(self, m, w, bajos, i) -> str | None:
        """«auténtico», «público», «práctico» si «autentico», «publico» o «practico» va pegado a un nombre con su
        determinante, donde no cabe un verbo."""
        for k in range(len(w) - 3, -1, -1):
            if w[k] in "aeiou":
                forma = w[:k] + w[k].translate(str.maketrans("aeiou", "áéíóú")) + w[k + 1:]
                if {("M", "S"), ("C", "S")} & ({(g, n) for g, n, _ in m.adjetivo(forma)} | m.sustantivo(forma)):
                    break
        else:
            return None
        siguiente = bajos[i + 1] if i + 1 < len(bajos) else ""
        y, antes = self._info(m, siguiente), self._info(m, bajos[i - 1])
        nombre = ("M", "S") in y.sust and "ORG" not in y.cats
        previa = bajos[i - 2] if i >= 2 else ""
        es_nombre = bool({("M", "S"), ("C", "S")} & m.sustantivo(forma)) and siguiente not in self._DETERMINANTES and siguiente not in _CLITICOS
        if bajos[i - 1] in _DET_SEGUROS | {"el"} and (nombre or es_nombre) or bajos[i - 1] in ("tan", "muy", "más") or \
                bajos[i - 1] in ("y", "e", "o") and nombre and self._info(m, previa).adj and siguiente not in self._DETERMINANTES or \
                previa in _DET_SEGUROS | {"el"} and ("M", "S") in antes.sust and not antes.adj and \
                siguiente not in self._DETERMINANTES and siguiente not in ("que", "a", "su", "hoy", "ayer"):
            return forma
        return None

    def _cuenta_de_otro(self, m, t, tokens, bajos, i, k, pausa) -> bool:
        """«perdió la oportunidad y empato a dos goles», «En 1929 acepto la invitación»: la oración cuenta en
        pasado y nadie habla en primera persona."""
        previo = bajos[k - 1]
        if not pausa and previo not in _ENLACES and not re.fullmatch(r"\d{4}", previo):
            return False
        if pausa and not re.search(r"[,:]\s*$", t[tokens[k - 1][2]:tokens[k][1]]):
            return False
        hay = bool(not pausa and re.fullmatch(r"1\d{3}|20[01]\d", previo) and k >= 2 and bajos[k - 2] in ("en", "de"))
        for q, p in enumerate(bajos):
            if q == i:
                continue
            if p in _PRIMERA:
                return False
            x = self._info(m, p)
            if x.personas and not (x.sust or x.adj) and all(per == "1" for per, _ in x.personas):
                return False                                 # hay otro «yo» o «nosotros» en la oración
            if any(v.persona == "3" and v.clave[2:4] in ("IS", "II") for v in m.verbos(p)) and not x.sust and \
                    not any(v.persona == "1" for v in m.verbos(p) if v.clave[2:4] == "IS"):
                hay = True
        return hay

    # ------------------------------------------------------------------ «los comerciantes disfrutaran»
    def _futuro_sin_tilde(self, m, t, tokens, bajos, agregar):
        n = len(bajos)
        for i in range(1, n):
            w, a, b = tokens[i]
            if not w.islower() or not re.search(r"[aei]ran?s?$", w) or len(w) < 6 or w in _LITERARIOS:
                continue
            if self._info(m, w).sust or self._info(m, w).adj:
                continue
            for final in ("ara", "aran", "aras"):
                if w.endswith(final):
                    con = w[:-len(final)] + {"ara": "ará", "aran": "arán", "aras": "arás"}[final]
                    break
            else:
                continue
            if not any(v.clave[2:4] == "IF" for v in m.verbos(con)) or \
                    not all(v.clave[2:4] == "SI" for v in m.verbos(w)) or self._preguntando(t, a):
                continue
            nombre = next((v for v in (w[:k] + c.translate(str.maketrans("aeiou", "áéíóú")) + w[k + 1:]
                                       for k, c in enumerate(w) if c in "aeiou")
                           if m.sustantivo(v) or m.adjetivo(v)), None)
            if nombre and m.frecuencia(nombre) >= m.frecuencia(con):
                if bajos[i - 1] in _DET_SEGUROS | _PREPOSICIONES | {"dos", "tres", "cuatro", "cinco", "las", "los", "la", "muchas",
                                                                    "varias", "algunas"} or re.fullmatch(r"\d+", bajos[i - 1]) or \
                        t[max(0, a - 2):a].strip().isdigit():
                    agregar(a, b, "ortografia", f"Lleva tilde: «{nombre}». «{w}» sería una forma de un verbo muy poco usado.",
                            "CTX_TILDE_VERBO", [nombre], "Tildes según el contexto")
                continue                                     # «casa con 3 recamaras»
            ini = i                                          # hasta dónde llega la oración hacia atrás
            while ini > 0 and not re.search(r"[;:.!?()«»“”\"—–]", t[tokens[ini - 1][2]:tokens[ini][1]]):
                ini -= 1
            antes = bajos[ini:i]
            # «Mientras duren los trabajos, los comerciantes disfrutaran…»: la principal empieza tras la coma
            coma = next((q for q in range(i - 1, ini, -1) if "," in t[tokens[q - 1][2]:tokens[q][1]]), None)
            if coma and antes[0] in ("mientras", "cuando", "aunque", "cuanto", "donde") and \
                    sum("," in t[tokens[q - 1][2]:tokens[q][1]] for q in range(ini + 1, i)) == 1 and i - coma >= 2 and \
                    not any(p in _ABREN_SUBORDINADA for p in bajos[coma:i]) and any(
                        v.clave[3] == "P" for p in bajos[ini:coma] for v in m.verbos(p)) and not any(
                            v.clave[2:4] in ("IS", "II", "SI", "IC") for p in bajos[ini:coma] for v in m.verbos(p)):
                antes = bajos[coma:i]
            if any(p in _ABREN_SUBORDINADA for p in antes):
                # «Creo que pronto nos alcanzara»: afirma algo que va a pasar
                q = max((x for x in range(ini, i) if bajos[x] == "que"), default=-1)
                if q < 1 or sum(p in _ABREN_SUBORDINADA for p in antes) > 1 or \
                        any(p in ("no", "ni", "nunca", "nadie") for p in bajos[ini:q]) or \
                        not any(v.lema in _AFIRMAN_FUTURO and v.clave[2:4] == "IP" for v in m.verbos(bajos[q - 1])):
                    continue
            elif i - ini < 2 or any(p in ("hubiera", "habría", "hubiese", "había") for p in bajos) or \
                    any(p.endswith(("ría", "rían")) for p in bajos):
                continue
            agregar(a, b, "ortografia",
                    f"Si va a pasar, es futuro y lleva tilde: «{con}». Sin tilde, «{w}» es subjuntivo (si {w}).",
                    "CTX_TILDE_FUTURO", [con], "Tilde según el tiempo verbal")
