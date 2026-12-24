"""
Orquesta los motores en hilos de fondo y entrega los resultados por párrafo.

1. Hunspell + estilo + reglas de contexto: instantáneo, se muestra enseguida.
2. LanguageTool: el texto se parte en trozos que se revisan en paralelo; cada trozo
   que termina reemplaza la ortografía provisional de sus párrafos (Hunspell solo
   conserva las palabras a las que les falta una tilde: «sandwich» → «sándwich»).

En las dos partes, filtro.py decide si una palabra desconocida es una falta de verdad (y no un
nombre propio, una sigla o una frase en otro idioma) y ordena sus sugerencias.
"""
import bisect
import logging
import re
import threading
import time
from collections import Counter
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from itertools import count

from PySide6.QtCore import QObject, Signal

from ..modelos import Hallazgo
from ..texto import ABREVIATURAS, RE_TOKEN, MapaUTF16, SinInvisibles, largo_utf16
from .contexto import OpcionesContexto, ReglasContexto
from .estilo import AnalizadorEstilo, OpcionesEstilo
from .filtro import FiltroOrtografia, tipo_errata
from .filtro_lt import FiltroLT
from .hunspell import CorrectorOrtografico
from .palabras_extra import PALABRAS
from .languagetool import INICIANDO, LISTO, ServidorLT, repartir_resultados
from .reglas_extra import ReglasExtra
from .sugerencias import variantes_confusion

log = logging.getLogger(__name__)

TAM_TROZO = 6000          # caracteres por petición a LanguageTool
HILOS_LT = 4              # peticiones a la vez (con 6 solo gana un 3 % y pide más memoria)

MOTORES_RAPIDOS = frozenset({"hunspell", "estilo", "contexto"})
MOTORES_LT = frozenset({"languagetool", "hunspell"})   # LanguageTool sustituye a Hunspell

# LanguageTool toma por faltas los trozos de fórmulas («E=mc2», «x^2», «a+b»)
_RE_FORMULA = re.compile(r"[=+^/\\_<>*]")
_RE_LETRAS_Y_DIGITOS = re.compile(r"(?=.*\d)(?=.*[^\W\d_])")
_ORDINALES = re.compile(r"^\d+(?:o|a|os|as|do|da|er|ra|ro|to|ta|vo|va|mo|no|na|º|ª)$", re.IGNORECASE)
_PONER_TILDE = str.maketrans("aeiou", "áéíóú")
_QUITAR_TILDE = str.maketrans("áéíóú", "aeiou")


@dataclass
class OpcionesAnalisis:
    usar_lt: bool = True
    idioma_lt: str = "es"
    quisquilloso: bool = False
    ignorar_mayusculas: bool = True
    estilo: OpcionesEstilo = field(default_factory=OpcionesEstilo)
    contexto: OpcionesContexto | None = field(default_factory=OpcionesContexto)   # None: desactivado
    reglas_lt_desactivadas: tuple[str, ...] = ()


def _es_formula(h: Hallazgo, texto: str, inicio_py: int, fin_py: int) -> bool:
    """¿Es una falta de ortografía de LanguageTool sobre una fórmula o un código?"""
    if h.categoria != "ortografia":
        return False
    vecinos = texto[max(0, inicio_py - 1):inicio_py] + texto[fin_py:fin_py + 1]
    if _RE_FORMULA.search(h.texto) or _RE_FORMULA.search(vecinos):
        return True
    return bool(_RE_LETRAS_Y_DIGITOS.match(h.texto)) and not _ORDINALES.match(h.texto)


def variantes_tilde(palabra: str):
    """La palabra con una tilde más o una menos («sandwich» → «sándwich», «pingüino»...)."""
    for i, letra in enumerate(palabra):
        if letra == "u" and 0 < i < len(palabra) - 1 and palabra[i - 1] == "g" and palabra[i + 1] in "eiéí":
            yield palabra[:i] + "ü" + palabra[i + 1:]
        if letra in "aeiou":
            yield palabra[:i] + letra.translate(_PONER_TILDE) + palabra[i + 1:]
        elif letra in "áéíóú":
            yield palabra[:i] + letra.translate(_QUITAR_TILDE) + palabra[i + 1:]


# Las palabras repetidas («el perro perro») y las reglas cuyas marcas sirven tras arreglar lo de alrededor
_RE_MEDIO_EMOJI = re.compile("[\ud800-\udfff]")
_RE_REPETIDA = re.compile(r"\b(\w{3,}) (\1)\b", re.IGNORECASE)
_EN_LO_ARREGLADO = ("CTX_",)


def _ARREGLA(h: Hallazgo) -> bool:
    return " " not in h.texto or h.motor == "hunspell"


class _Entorno:
    """Lo que rodea a cada palabra de un párrafo (se calcula solo si hay alguna falta que juzgar)."""

    def __init__(self, texto: str, filtro: FiltroOrtografia):
        self.texto = texto
        self._filtro = filtro
        self._palabras = None
        self._extranjeros = None

    def de(self, a: int, b: int) -> dict:
        t = self.texto
        if self._palabras is None:
            self._palabras = [(m.start(), m.end(), m.group()) for m in RE_TOKEN.finditer(t)]
            self._extranjeros = self._filtro.tramos_extranjeros(t)
            letras = [c for c in t if c.isalpha()]
            self._mayusculas = sum(c.isupper() for c in letras) > 0.6 * len(letras)
        i = bisect.bisect_right(self._palabras, (a, len(t) + 1, "")) - 1
        previa = siguiente = ""
        if i > 0 and t[self._palabras[i - 1][1]:self._palabras[i][0]] == " ":
            previa = self._palabras[i - 1][2]
        if 0 <= i < len(self._palabras) - 1 and t[self._palabras[i][1]:self._palabras[i + 1][0]] == " ":
            siguiente = self._palabras[i + 1][2]
        # «Creep», «Sonite»: tras unas comillas que no abren la oración, un título
        titulo = t[max(0, a - 1):a] in ("«", "“", '"') and not ReglasExtra._inicio_de_oracion(t, a - 1)
        cerca = []                                           # «Secretaría de Relaziones Exteriores»
        for paso in (-1, 1):
            j, saltadas = i + paso, 0
            while 0 <= j < len(self._palabras) and saltadas < 3:
                x, y, w = self._palabras[j]
                if re.search(r"[.!?;:()]", t[min(y, b):max(x, a)]):
                    break
                if w[:1].isupper():
                    cerca.append(w)
                    break
                if w not in ("de", "del", "la", "las", "los", "el", "y", "e", "en"):
                    break
                j, saltadas = j + paso, saltadas + 1
        return {"previa": previa, "siguiente": siguiente, "cerca": tuple(cerca),
                "al_inicio": not titulo and ReglasExtra._inicio_de_oracion(t, a),
                "tras_signo": t[max(0, a - 1):a] in ("¿", "¡"),
                "en_otro_idioma": any(x <= a and b <= y for x, y in self._extranjeros),
                "titulo_en_mayusculas": self._mayusculas}


@dataclass
class _Trabajo:
    id: int
    epoca: int
    parrafos: list[tuple[int, str]]
    opciones: OpcionesAnalisis
    completo: bool
    # Lo que se le ha preguntado a LanguageTool y aún no se ha enviado: {respuesta: hasta qué párrafo llega}
    pendientes: dict[Future, int] = field(default_factory=dict)
    trozos: int = 0
    fallidos: int = 0


def trocear(parrafos: list[tuple[int, str]], tam: int = TAM_TROZO) -> list[list[tuple[int, str]]]:
    trozos, actual, largo = [], [], 0
    for num, texto in parrafos:
        if actual and largo + len(texto) > tam:
            trozos.append(actual)
            actual, largo = [], 0
        actual.append((num, texto))
        largo += len(texto) + 2
    if actual:
        trozos.append(actual)
    return trozos


class Analizador(QObject):
    # (época, id, [(número de bloque, texto, motores que reemplaza, hallazgos)])
    resultados = Signal(int, int, object)
    progreso = Signal(int, int, int, int)          # época, id, hechos, total (-1 = esperando motor)
    terminado = Signal(int, int, float, str, bool)  # época, id, segundos, aviso, completo

    def __init__(self, ortografia: CorrectorOrtografico, servidor: ServidorLT,
                 estilo: AnalizadorEstilo, ignoradas, contexto: ReglasContexto | None = None):
        super().__init__()
        self._orto = ortografia
        self._lt = servidor
        self._estilo = estilo
        self._ignoradas = ignoradas
        self._contexto = contexto
        self._epoca = 0
        self._ids = count(1)
        self._pool = ThreadPoolExecutor(max_workers=HILOS_LT, thread_name_prefix="lt")
        # Palabras correctas que se repiten en el texto (del último análisis completo): ordenan las
        # sugerencias («liro» → «libro» si el texto habla de libros, no «lira»)
        self._vocabulario: dict[str, int] = {}
        self._cache_confusiones: dict[str, list[str]] = {}
        self._morfologia = None
        self._filtro: FiltroOrtografia | None = None
        self._filtro_lt: FiltroLT | None = None

    @property
    def morfologia(self):
        """El léxico (opcional): sin él no se filtran los nombres propios ni se ordena por frecuencia."""
        return self._morfologia

    @morfologia.setter
    def morfologia(self, valor):
        self._morfologia = valor
        filtro = FiltroOrtografia(self._orto.es_correcta, self._orto.nombres_propios, valor)
        self._filtro = filtro if filtro.disponible else None
        self._filtro_lt = FiltroLT(self._orto.es_correcta, valor) if filtro.disponible else None

    def limpiar_cache(self):
        """Al cambiar de diccionario (otra variante del español)."""
        self._cache_confusiones = {}
        if self._filtro:
            self._filtro.limpiar_cache()

    def contar_vocabulario(self, parrafos: list[tuple[int, str]]) -> dict[str, int]:
        """Palabras correctas que se repiten (en minúscula) y nombres que se repiten (con mayúscula en
        medio de una oración: «Sinembargo» también se repite, pero siempre al principio)."""
        conteo, nombres = Counter(), Counter()
        for _, texto in parrafos:
            for m in RE_TOKEN.finditer(texto):
                w = m.group()
                if len(w) >= 3 and w.isalpha():
                    conteo[w.lower()] += 1
                    if w[0].isupper() and w[1:].islower() and not ReglasExtra._inicio_de_oracion(texto, m.start()):
                        nombres[w] += 1
        vocabulario = {w: n for w, n in conteo.items() if n >= 2 and self._orto.es_correcta(w)}
        vocabulario.update((w, n) for w, n in nombres.items() if n >= 2)
        return vocabulario

    def ordenar_sugerencias(self, hallazgos: list[Hallazgo], vocabulario: dict[str, int] | None = None):
        """Ordena las sugerencias de las faltas de ortografía:
        1. Si la primera no aparece en el texto y otra de las primeras sí (al menos dos veces), esa
           pasa a ser la primera («liro» → «libro» en un texto sobre libros).
        2. Las que salen de una confusión típica de letras van delante («Yegar» → «Llegar»)."""
        vocab = self._vocabulario if vocabulario is None else vocabulario
        for h in hallazgos:
            if h.categoria != "ortografia":
                continue
            if vocab and len(h.sugerencias) >= 2:
                mejor_i, mejor_n = 0, vocab.get(h.sugerencias[0].lower(), 0)
                if mejor_n < 2:
                    for i, s in enumerate(h.sugerencias[1:6], 1):
                        n = vocab.get(s.lower(), 0)
                        if n >= 2 and n > mejor_n:
                            mejor_i, mejor_n = i, n
                    if mejor_i:
                        h.sugerencias.insert(0, h.sugerencias.pop(mejor_i))
            if h.texto.isalpha() and self._orto.disponible and not self._orto.es_correcta(h.texto):
                confusiones = self._confusiones(h.texto)
                if confusiones:
                    if vocab:
                        confusiones = sorted(confusiones, key=lambda s: -vocab.get(s.lower(), 0))
                    h.sugerencias = confusiones + [s for s in h.sugerencias if s not in confusiones]

    def _frecuencia(self):
        m = self.morfologia
        return m.frecuencia if m is not None and m.disponible else None

    def _confusiones(self, palabra: str) -> list[str]:
        r = self._cache_confusiones.get(palabra)
        if r is None:
            r = variantes_confusion(palabra, self._orto.es_correcta, 2, self._frecuencia())
            if len(self._cache_confusiones) > 50_000:
                self._cache_confusiones.clear()
            self._cache_confusiones[palabra] = r
        return r

    @property
    def epoca(self) -> int:
        return self._epoca

    def cancelar_todo(self):
        self._epoca += 1

    def analizar(self, parrafos: list[tuple[int, str]], opciones: OpcionesAnalisis, completo: bool) -> tuple[int, int]:
        """Lanza un análisis. 'completo' cancela los anteriores; si no, es una revisión parcial."""
        if completo:
            self._epoca += 1
        trabajo = _Trabajo(next(self._ids), self._epoca, [p for p in parrafos if p[1].strip()], opciones, completo)
        threading.Thread(target=self._trabajar, args=(trabajo,), name=f"analisis-{trabajo.id}", daemon=True).start()
        return trabajo.epoca, trabajo.id

    def cerrar(self):
        self._epoca += 1
        self._pool.shutdown(wait=False, cancel_futures=True)

    # ------------------------------------------------------------------
    def _vigente(self, t: _Trabajo) -> bool:
        return t.epoca == self._epoca

    def _trabajar(self, t: _Trabajo):
        inicio = time.perf_counter()
        op = t.opciones
        usar_lt = op.usar_lt and self._lt.estado in (INICIANDO, LISTO)
        # En revisiones de pocos párrafos con LanguageTool listo, su respuesta llega en
        # milisegundos: se omite Hunspell para que no parpadeen marcas que LT descartaría.
        con_hunspell = t.completo or not (usar_lt and self._lt.listo)
        motores_rapidos = MOTORES_RAPIDOS if con_hunspell else MOTORES_RAPIDOS - {"hunspell"}
        aviso = ""
        try:
            if t.completo:
                self._vocabulario = self.contar_vocabulario(t.parrafos)
            # LanguageTool trabaja en otro proceso: se le va preguntando mientras se hace lo rápido
            if usar_lt and t.completo and self._lt.listo:
                self._preguntar_a_lt(t)
            # 1) Ortografía, estilo y contexto al instante: lo primero que haya, en menos de medio segundo, y luego
            # cada segundo. Con cada tanda va la gramática ya contestada de los párrafos que se están viendo.
            lote, siguiente = [], inicio + 0.4
            for hechos, (num, texto) in enumerate(t.parrafos, 1):
                if not self._vigente(t):
                    return
                hallazgos = self.revisar_rapido(texto, op, con_hunspell, respaldo=not usar_lt)
                lote.append((num, texto, motores_rapidos, hallazgos))
                if len(lote) >= 150 or time.perf_counter() > siguiente:
                    self.resultados.emit(t.epoca, t.id, lote)
                    for futuro in [f for f, hasta in t.pendientes.items() if hasta <= hechos and f.done()]:
                        self._entregar(t, futuro)
                    lote, siguiente = [], time.perf_counter() + 1
                    time.sleep(0)          # cede el turno a la interfaz
            if lote:
                self.resultados.emit(t.epoca, t.id, lote)

            # 2) LanguageTool: lo que falte
            if usar_lt:
                aviso = self._revisar_con_lt(t)
            else:
                self._precalcular_sugerencias(t)
        except Exception as e:
            log.exception("Error durante el análisis")
            aviso = f"Error durante el análisis: {e}"
        if self._vigente(t):
            self.terminado.emit(t.epoca, t.id, time.perf_counter() - inicio, aviso, t.completo)

    def revisar_rapido(self, texto: str, op: OpcionesAnalisis, con_hunspell: bool = True,
                       respaldo: bool = False) -> list[Hallazgo]:
        """Lo que se sabe de un párrafo al instante: ortografía, estilo y reglas de contexto.
        respaldo: no hay LanguageTool (el estilo hace también lo que haría él)."""
        limpio = SinInvisibles(texto)
        # Las reglas de contexto confirman sus correcciones con el diccionario: sin él, no se usan
        con_reglas = bool(self._contexto and op.contexto and self._orto.disponible)
        faltas = self._faltas_hunspell(limpio.texto, op.ignorar_mayusculas) if con_hunspell or con_reglas else []
        hallazgos = list(faltas) if con_hunspell else []
        hallazgos += self._estilo.revisar(limpio.texto, op.estilo, respaldo=respaldo)
        if con_reglas:
            marcas = self._contexto.revisar(limpio.texto, op.contexto)
            hallazgos += marcas + self._con_lo_demas_arreglado(limpio.texto, faltas, marcas, op.contexto)
        return limpio.devolver(hallazgos)

    def _con_lo_demas_arreglado(self, texto: str, faltas: list[Hallazgo], marcas: list[Hallazgo],
                                opciones) -> list[Hallazgo]:
        """Una palabra mal escrita esconde los errores de las de al lado: en «la kometa parece algo lejano» no se
        ve que «la» no concuerda. Se corrigen las faltas ya encontradas, se vuelve a mirar el párrafo y se
        añaden las marcas nuevas que caen en palabras que no se han tocado."""
        arreglos = {}
        mapa = MapaUTF16(texto)
        for h in marcas + faltas:
            if h.sugerencias and _ARREGLA(h):
                arreglos.setdefault(mapa.a_py(h.inicio), (mapa.a_py(h.fin), h.sugerencias[0]))
        for m in _RE_REPETIDA.finditer(texto):               # «el perro perro ladran»
            arreglos.setdefault(m.end(1), (m.end(), ""))
        if not arreglos:
            return []
        partes, tocado, hasta, largo = [], [], 0, 0          # tocado: (inicio y fin en el nuevo, desfase)
        for a in sorted(arreglos):
            b, bien = arreglos[a]
            if a < hasta:
                continue
            partes += [texto[hasta:a], bien]
            largo += a - hasta + len(bien)
            tocado.append((largo - len(bien), largo, b - largo))
            hasta = b
        nuevo = "".join(partes) + texto[hasta:]
        otro, salida = MapaUTF16(nuevo), []
        ocupado = [(mapa.a_py(h.inicio), mapa.a_py(h.fin)) for h in marcas + faltas]
        for h in self._contexto.revisar(nuevo, opciones, solo=[(x, y) for x, y, _ in tocado]):
            if not h.regla.startswith(_EN_LO_ARREGLADO):
                continue
            a, b = otro.a_py(h.inicio), otro.a_py(h.fin)
            if h.regla == "CTX_CONCORDANCIA_DETERMINANTE" and " " in h.texto:
                self._solo_el_determinante(h, otro)          # «las pistá»: el sustantivo ya tiene su marca
                b = otro.a_py(h.fin)
            if any(a < y and x < b or a == x == y or x == y and a <= x <= b for x, y, _ in tocado):
                continue
            desfase = next((d for x, y, d in reversed(tocado) if y <= a), 0)
            a, b = a + desfase, b + desfase
            if texto[a:b] != nuevo[otro.a_py(h.inicio):otro.a_py(h.fin)] or any(a < y and x < b for x, y in ocupado):
                continue
            h.inicio = mapa.a_utf16(a)
            h.largo = mapa.a_utf16(b) - h.inicio
            salida.append(h)
        return salida

    @staticmethod
    def _solo_el_determinante(h: Hallazgo, mapa: MapaUTF16):
        """«los razón» → [«la razón», «las razones»] se queda en «los» → «la»."""
        det, _, resto = h.texto.partition(" ")
        h.sugerencias = [s.partition(" ")[0] for s in h.sugerencias if s.partition(" ")[2] == resto]
        h.largo, h.texto = mapa.a_utf16(mapa.a_py(h.inicio) + len(det)) - h.inicio, det

    def _faltas_hunspell(self, texto: str, ignorar_mayusculas: bool) -> list[Hallazgo]:
        """Las palabras desconocidas que de verdad parecen faltas."""
        hallazgos = self._orto.revisar(texto, self._ignoradas, ignorar_mayusculas)
        if not self._filtro or not hallazgos:
            return hallazgos
        mapa, entorno, salida = MapaUTF16(texto), _Entorno(texto, self._filtro), []
        for h in hallazgos:
            if texto[mapa.a_py(h.fin):mapa.a_py(h.fin) + 1] == "." and h.texto.lower() in ABREVIATURAS:
                continue                                     # «la Mtra. Ruiz», «edif. 5»
            alrededor = entorno.de(mapa.a_py(h.inicio), mapa.a_py(h.fin))
            if self._morfologia.conocida(h.texto) and self._tilde_o_confusion(h.texto, alrededor) is None:
                continue                                     # Hunspell no la trae, pero existe
            sugerencias = self._filtro.juzgar(h.texto, [], vocabulario=self._vocabulario, **alrededor)
            if sugerencias is not None:
                h.sugerencias = sugerencias
                salida.append(h)
        return salida

    def _preguntar_a_lt(self, t: _Trabajo):
        """Manda el texto por trozos y apunta hasta qué párrafo llega cada uno: la gramática de un párrafo se envía
        después de sus marcas rápidas, porque sustituye a parte de ellas."""
        hasta = 0
        for trozo in trocear(t.parrafos):
            hasta += len(trozo)
            t.pendientes[self._pool.submit(self._revisar_trozo, t, trozo)] = hasta
        t.trozos = len(t.pendientes)

    def _entregar(self, t: _Trabajo, futuro: Future):
        """Envía a la ventana lo que LanguageTool contestó de un trozo."""
        del t.pendientes[futuro]
        try:
            resultado = futuro.result()
        except Exception as e:
            t.fallidos += 1
            log.warning("LanguageTool falló en un trozo: %s", e)
            resultado = None
        if resultado:
            self.resultados.emit(t.epoca, t.id, resultado)
        if t.completo:
            self.progreso.emit(t.epoca, t.id, t.trozos - len(t.pendientes), t.trozos)

    def _revisar_con_lt(self, t: _Trabajo) -> str:
        """Pregunta a LanguageTool, si no se había hecho ya, y envía cada respuesta según llega."""
        if not self._lt.listo:
            if t.completo:
                self.progreso.emit(t.epoca, t.id, 0, -1)
            while not self._lt.esperar_listo(0.25):
                if not self._vigente(t):
                    return ""
                if self._lt.estado != INICIANDO:
                    return "El motor gramatical no está disponible: solo se revisó ortografía y estilo."
        if not t.trozos:
            self._preguntar_a_lt(t)
        for futuro in as_completed(list(t.pendientes)):
            if not self._vigente(t):
                for f in t.pendientes:
                    f.cancel()
                return ""
            self._entregar(t, futuro)
        if t.fallidos:
            return f"El motor gramatical no pudo revisar {t.fallidos} de {t.trozos} partes del texto."
        return ""

    @staticmethod
    def texto_para_lt(trozo: list[tuple[int, str]]) -> tuple[str, list[tuple[int, SinInvisibles, int]]]:
        """El texto que se manda a LanguageTool y, de cada párrafo, su número, su texto y dónde empieza."""
        bloques, partes, posicion = [], [], 0
        for num, texto in trozo:
            limpio = SinInvisibles(texto)
            bloques.append((num, limpio, posicion))
            # El salto de línea manual de Qt, y medio emoji suelto (no se puede enviar)
            partes.append(_RE_MEDIO_EMOJI.sub("\ufffd", limpio.texto.replace("\u2028", "\n")))
            posicion += largo_utf16(limpio.texto) + 2
        return "\n\n".join(partes), bloques

    def _revisar_trozo(self, t: _Trabajo, trozo: list[tuple[int, str]]):
        if not self._vigente(t):
            return None
        junto, bloques = self.texto_para_lt(trozo)
        matches = self._lt.revisar(junto, t.opciones.idioma_lt, t.opciones.quisquilloso,
                                   t.opciones.reglas_lt_desactivadas)
        por_bloque = repartir_resultados(matches, [(num, limpio.texto, pos) for num, limpio, pos in bloques])
        salida = []
        for num, limpio, _ in bloques:
            texto = limpio.texto
            mapa = MapaUTF16(texto)
            entorno = _Entorno(texto, self._filtro) if self._filtro else None
            hallazgos = []
            for h in por_bloque.get(num, []):
                if h.categoria == "ortografia" and self._ignoradas.contiene(h.texto):
                    continue
                a, b = mapa.a_py(h.inicio), mapa.a_py(h.fin)
                if _es_formula(h, texto, a, b):
                    continue
                if entorno:
                    alrededor = entorno.de(a, b)
                    if h.regla in ("PRONOMBRE_SIN_VERBO", "HA_A") and h.texto.strip() and \
                            not self._conocida(h.texto.split()[-1]):
                        # «Te page»: es «pagué», no «De page»; «no ha slido»: es «salido»
                        h.regla, h.categoria = "MORFOLOGIK_RULE_ES", "ortografia"
                    if h.regla.startswith("MORFOLOGIK_RULE"):
                        if texto[b:b + 1] == "." and h.texto.lower() in ABREVIATURAS:
                            continue                         # «la Mtra. Ruiz», «edif. 5»
                        if " " in h.texto:                   # «contadora save» → «contadoras ave»
                            a, b = self._solo_la_mala(h, texto, a, b, mapa)
                            alrededor = entorno.de(a, b)
                        if " " not in h.texto:
                            sugerencias = self._filtro.juzgar(h.texto, h.sugerencias, vocabulario=self._vocabulario,
                                                              **alrededor)
                            if sugerencias is None:
                                continue                     # un nombre propio, una sigla, otro idioma…
                            h.sugerencias = sugerencias[:8]
                    elif not self._filtro_lt.admitir(h, texto, a, b, alrededor["en_otro_idioma"],
                                                     alrededor["al_inicio"]):
                        continue
                    elif h.categoria == "ortografia" and h.texto.isalpha() and h.sugerencias and \
                            h.regla != "ENVIO_ACENTO" and \
                            not self._orto.es_correcta(h.texto) and not self._morfologia.conocida(h.texto):
                        # «le envio un saludo» → «envío»; «¿Serrá verdad…?» → «Será»
                        orden = self._filtro.ordenar(h.texto, h.sugerencias, alrededor["previa"],
                                                     vocabulario=self._vocabulario, siguiente=alrededor["siguiente"],
                                                     al_inicio=alrededor["al_inicio"], tras_signo=alrededor["tras_signo"])
                        h.sugerencias = [c for c, _ in orden][:8]
                hallazgos.append(h)
            tildes = self._faltas_de_tilde(texto, t.opciones.ignorar_mayusculas, entorno)
            if not entorno:
                self.ordenar_sugerencias(hallazgos)
            self._preferir_tildes(hallazgos, tildes, texto, mapa, ordenadas=bool(entorno))
            hallazgos += tildes
            salida.append((num, limpio.original, MOTORES_LT, limpio.devolver(hallazgos)))
        return salida

    def _conocida(self, palabra: str) -> bool:
        return self._orto.es_correcta(palabra) or self._morfologia.conocida(palabra.lower())

    def _solo_la_mala(self, h: Hallazgo, texto: str, a: int, b: int, mapa: MapaUTF16) -> tuple[int, int]:
        """LanguageTool a veces marca dos palabras juntas cuando solo una está mal: se queda con ella."""
        partes = [(m.start() + a, m.end() + a, m.group()) for m in RE_TOKEN.finditer(h.texto)]
        malas = [p for p in partes if not self._orto.es_correcta(p[2]) and not self._morfologia.conocida(p[2])]
        if len(malas) != 1 or not malas[0][2].isalpha() or any(" " not in s for s in h.sugerencias[:3]):
            return a, b                                      # «algu nos» → «algunos»: van juntas
        x, y, palabra = malas[0]
        antes, despues = h.texto[:x - a], h.texto[y - a:]
        sirven = [s[len(antes):len(s) - len(despues)] for s in h.sugerencias
                  if s.startswith(antes) and s.endswith(despues) and len(s) > len(antes) + len(despues)]
        h.inicio, h.largo, h.texto = mapa.a_utf16(x), mapa.a_utf16(y) - mapa.a_utf16(x), palabra
        h.sugerencias = [s for s in sirven if " " not in s]
        return x, y

    @staticmethod
    def _preferir_tildes(hallazgos: list[Hallazgo], tildes: list[Hallazgo], texto: str, mapa: MapaUTF16,
                         ordenadas: bool = False):
        """Si a una palabra solo le falta la tilde («sente» → «senté»), esa es la primera sugerencia
        de la marca de LanguageTool que la contiene («me sente»: «me senté», no «mes ente»)."""
        for h in hallazgos:
            if h.categoria != "ortografia":
                continue
            for f in tildes:
                if not (h.inicio <= f.inicio and f.fin <= h.fin) or not f.sugerencias:
                    continue
                if ordenadas and (h.inicio, h.fin) == (f.inicio, f.fin):
                    continue                                 # «deven»: el filtro ya puso «deben» primero
                a, b = mapa.a_py(h.inicio), mapa.a_py(h.fin)
                fa, fb = mapa.a_py(f.inicio), mapa.a_py(f.fin)
                candidata = texto[a:fa] + f.sugerencias[0] + texto[fb:b]
                h.sugerencias = [candidata] + [s for s in h.sugerencias if s != candidata]
                break

    def _faltas_de_tilde(self, texto: str, ignorar_mayusculas: bool, entorno: _Entorno | None) -> list[Hallazgo]:
        """Palabras que Hunspell no conoce y LanguageTool sí, porque su diccionario incluye
        extranjerismos sin adaptar y palabras rarísimas, pero que casi seguro son una falta:
        les falta o les sobra una tilde («sandwich» → «sándwich») o están a una letra de una
        palabra muy usada («abia» → «había»)."""
        if not self._orto.disponible:
            return []
        salida = []
        mapa = MapaUTF16(texto)
        for h in self._orto.revisar(texto, self._ignoradas, ignorar_mayusculas):
            alrededor = entorno.de(mapa.a_py(h.inicio), mapa.a_py(h.fin)) if entorno else None
            r = self._tilde_o_confusion(h.texto, alrededor)
            if r is None:
                continue
            h.regla, h.sugerencias = r
            if h.regla == "HUNSPELL_TILDE":
                h.mensaje = f"Falta o sobra una tilde: se escribe «{h.sugerencias[0]}»."
            else:
                h.mensaje = f"Posible error ortográfico: ¿quisiste decir «{h.sugerencias[0]}»?"
            salida.append(h)
        return salida

    def _tilde_o_confusion(self, palabra: str, alrededor: dict | None) -> tuple[str, list[str]] | None:
        """(regla, sugerencias) si a la palabra le falta una tilde o es una confusión de letras clara."""
        frecuencia = self._frecuencia()
        if alrededor:
            if alrededor["en_otro_idioma"] or self._morfologia.extranjera(palabra):
                return None
            if palabra[:1].isupper() and not alrededor["al_inicio"]:
                r = self._filtro.juzgar(palabra, [], **alrededor)
                if r and tipo_errata(palabra, r[0]) == "tilde":
                    return "HUNSPELL_TILDE", r[:1]
                return None                                  # un nombre propio
        if palabra.lower() in PALABRAS or palabra.lower() == "compas" and alrededor and \
                alrededor["previa"][-1:].lower() == "s":     # «mis compas»: los amigos
            return None                                      # «púlsar»: Hunspell solo trae el verbo «pulsar»
        opciones = [v for v in variantes_tilde(palabra) if self._orto.es_correcta(v)]
        if len(opciones) == 1:
            if frecuencia and frecuencia(palabra) > frecuencia(opciones[0]):
                return None
            # «podés» no es «podes» (de podar); «deven» es «deben» antes que «devén»
            dudosa = frecuencia and frecuencia(opciones[0]) < 4
            if not dudosa or not any(c in "áéíóú" for c in palabra) and not self._confusiones(palabra)[1:]:
                return "HUNSPELL_TILDE", opciones
        if frecuencia and palabra.isalpha():
            confusiones = self._confusiones(palabra)
            if confusiones and frecuencia(confusiones[0].lower()) >= 12:
                return "HUNSPELL_CONFUSION", confusiones
        return None

    def _precalcular_sugerencias(self, t: _Trabajo):
        """Sin LanguageTool las sugerencias vienen de Hunspell: se calculan de antemano."""
        vistas = set()
        for _, texto in t.parrafos:
            for h in self._faltas_hunspell(SinInvisibles(texto).texto, t.opciones.ignorar_mayusculas):
                if not h.sugerencias and h.texto not in vistas and len(vistas) < 400:
                    if not self._vigente(t):
                        return
                    vistas.add(h.texto)
                    self._orto.sugerir(h.texto)
