"""Página de ajustes: diccionario, motores, revisión, estilo y apariencia."""
import ctypes

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QProgressBar, QScrollArea, QSpinBox,
                             QVBoxLayout, QWidget)

from ..motores.hunspell import VARIANTES
from ..motores.languagetool import ERROR, INICIANDO, LISTO, NO_DISPONIBLE, UsoMemoria
from . import tema
from .pagina_ignoradas import abrir_carpeta
from .widgets import Interruptor, Tarjeta, boton, etiqueta, separador

MEMORIAS = [(512, "512 MB"), (768, "768 MB"), (1024, "1 GB"), (1536, "1.5 GB"), (2048, "2 GB"),
            (3072, "3 GB"), (4096, "4 GB")]


def texto_memoria(mb: int) -> str:
    return f"{mb / 1024:.1f} GB".replace(".0 GB", " GB") if mb >= 1024 else f"{mb} MB"


def memoria_fisica_mb() -> int:
    """RAM total de la PC (para no ofrecer más memoria de la razonable)."""
    class _Estado(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    estado = _Estado()
    estado.dwLength = ctypes.sizeof(estado)
    try:
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):
            return int(estado.ullTotalPhys / (1 << 20))
    except Exception:
        pass
    return 8192
TEMAS = [("sistema", "Igual que Windows"), ("claro", "Claro"), ("oscuro", "Oscuro")]
INSTALACIONES = [("silencioso", "Modo silencioso"), ("normal", "Modo normal")]
COMILLAS = [("", "No sugerir"), ("angulares", "Angulares « »"), ("inglesas", "Inglesas “ ”")]


class PaginaAjustes(QScrollArea):
    cambiado = Signal(str)          # clave del ajuste que cambió
    reiniciarMotor = Signal()
    restablecer = Signal()
    buscarHunspell = Signal()
    actualizarHunspell = Signal()
    reiniciarApp = Signal()
    buscarApp = Signal()
    instalarApp = Signal()
    cancelarApp = Signal()
    verVersion = Signal()           # la página de GitHub de la versión nueva
    verComparacion = Signal()       # «Acerca de», en la tarjeta que compara la app con cada motor

    def mostrar_hunspell(self, texto: str, actualizar: bool, reiniciar: bool, ocupado: bool):
        """Estado de la sección de Hunspell: el texto y qué botones se ven."""
        if texto:
            self.estado_hunspell.setText(texto)
        self.b_buscar_hunspell.setEnabled(not ocupado)
        self.b_actualizar_hunspell.setVisible(actualizar)
        self.b_actualizar_hunspell.setEnabled(not ocupado)
        self.b_reiniciar_app.setVisible(reiniciar)

    def mostrar_app(self, texto: str, modo: str):
        """Estado de la sección de actualizaciones de la app. Modo: «nada», «buscando», «nueva», «pagina» (hay una
        nueva, pero esta copia no puede instalarla sola), «descargando» o «lista» (descargada y comprobada)."""
        self.estado_app.setText(texto)
        self.barra_app.setVisible(modo == "descargando")
        self.b_buscar_app.setVisible(modo in ("nada", "buscando"))
        self.b_buscar_app.setEnabled(modo == "nada")
        self.b_instalar_app.setVisible(modo in ("nueva", "lista"))
        self.b_instalar_app.setText("Instalar" if modo == "lista" else "Descargar e instalar")
        self.b_cancelar_app.setVisible(modo == "descargando")
        self.b_ver_version.setVisible(modo in ("nueva", "pagina", "lista"))
        self.b_ver_version.setText("Abrir en GitHub" if modo == "pagina" else "Ver novedades")

    def __init__(self, ajustes, variantes_disponibles: list[str], carpeta_datos, parent=None):
        super().__init__(parent)
        self.ajustes = ajustes
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        contenido = QWidget()
        contenido.setObjectName("pagina")
        self.setWidget(contenido)
        capa = QVBoxLayout(contenido)
        capa.setContentsMargins(tema.ESP_LG, tema.ESP_LG - 4, tema.ESP_LG, tema.ESP_LG)
        capa.setSpacing(tema.ESP_MD)
        capa.addWidget(etiqueta("Ajustes", "titulo-lg"))
        capa.addWidget(etiqueta("Los cambios se guardan al momento.", "suave"))

        columnas = QHBoxLayout()
        columnas.setSpacing(tema.ESP_MD)
        izquierda = QVBoxLayout()
        izquierda.setSpacing(tema.ESP_MD)
        derecha = QVBoxLayout()
        derecha.setSpacing(tema.ESP_MD)
        columnas.addLayout(izquierda, 1)
        columnas.addLayout(derecha, 1)
        capa.addLayout(columnas)

        # --- Idioma ---
        idioma = self._seccion(izquierda, "Idioma")
        self.variante = QComboBox()
        for codigo in variantes_disponibles:
            self.variante.addItem(VARIANTES.get(codigo, codigo), codigo)
        indice = self.variante.findData(ajustes["variante"])
        self.variante.setCurrentIndex(max(0, indice))
        self.variante.currentIndexChanged.connect(lambda: self._guardar("variante", self.variante.currentData()))
        self._fila(idioma, "Variante del español",
                   "Diccionario regional para la ortografía. La gramática usa el español general "
                   "(o el voseo en Argentina, Uruguay y Paraguay).", self.variante)

        # --- Motores ---
        motores = self._seccion(izquierda, "Motores de revisión")
        self.usar_lt = self._interruptor("usar_languagetool")
        self._fila(motores, "Gramática y estilo con LanguageTool",
                   "Concordancia, tildes diacríticas, puntuación, confusiones y más. "
                   "Usa unos 400 MB de memoria mientras la app está abierta.", self.usar_lt)
        self.quisquilloso = self._interruptor("lt_quisquilloso")
        self._fila(motores, "Modo exigente",
                   "Reglas más estrictas de estilo y tipografía de LanguageTool (abreviaturas, "
                   "espacios, mayúsculas en días y meses…). Puede marcar cosas que no son errores.",
                   self.quisquilloso)
        self.memoria = QComboBox()
        limite = memoria_fisica_mb() // 2
        for valor, texto in MEMORIAS:
            if valor <= max(limite, 1024) or valor == int(ajustes["lt_memoria_mb"]):
                self.memoria.addItem(texto, valor)
        self.memoria.setCurrentIndex(max(0, self.memoria.findData(int(ajustes["lt_memoria_mb"]))))
        self.memoria.currentIndexChanged.connect(lambda: self._guardar("lt_memoria_mb", self.memoria.currentData()))
        self._fila(motores, "Memoria para LanguageTool",
                   "Si se queda corta, la app te avisa. Se aplica al reiniciar el motor.", self.memoria)
        # Uso de memoria en vivo (lo actualiza la ventana cada 2 s mientras esta página está a la vista)
        uso = QVBoxLayout()
        uso.setSpacing(4)
        self.barra_memoria = QProgressBar()
        self.barra_memoria.setProperty("clase", "barra")
        self.barra_memoria.setRange(0, 100)
        self.barra_memoria.setTextVisible(False)
        self.barra_memoria.setFixedHeight(6)
        self.texto_memoria = etiqueta("", "mini", True)
        uso.addWidget(self.barra_memoria)
        uso.addWidget(self.texto_memoria)
        motores.capa.addLayout(uso)
        self.mostrar_memoria(None)
        estado = QHBoxLayout()
        self.estado_lt = etiqueta("", "suave", ajuste=True)
        self.b_reiniciar = boton("Reiniciar motor", "restart_alt")
        self.b_reiniciar.clicked.connect(self.reiniciarMotor.emit)
        estado.addWidget(self.estado_lt, 1)
        estado.addWidget(self.b_reiniciar)
        motores.capa.addLayout(estado)
        self.b_comparacion = boton("Ver", "bar_chart")
        self.b_comparacion.clicked.connect(self.verComparacion.emit)
        self._fila(motores, "Qué agrega esta app a los motores",
                   "Cuántas faltas encuentra y cuántos avisos falsos da, comparada con LanguageTool y Hunspell "
                   "por separado.", self.b_comparacion)

        # --- Hunspell: versión y actualización ---
        orto = self._seccion(izquierda, "Ortografía (Hunspell)")
        self.estado_hunspell = etiqueta("", "suave", ajuste=True)
        orto.capa.addWidget(self.estado_hunspell)
        self.buscar_hunspell = self._interruptor("hunspell_buscar_actualizaciones")
        self._fila(orto, "Buscar versiones nuevas al abrir la app",
                   "Una vez por semana consulta la última versión publicada (github.com/hunspell) y la "
                   "compilada para Windows (repo.msys2.org). Nunca envía tus textos.", self.buscar_hunspell)
        botones_hunspell = QHBoxLayout()
        self.b_buscar_hunspell = boton("Buscar actualización", "search")
        self.b_buscar_hunspell.clicked.connect(self.buscarHunspell.emit)
        self.b_actualizar_hunspell = boton("Actualizar", "download", "primario")
        self.b_actualizar_hunspell.clicked.connect(self.actualizarHunspell.emit)
        self.b_reiniciar_app = boton("Reiniciar la app", "restart_alt", "primario")
        self.b_reiniciar_app.clicked.connect(self.reiniciarApp.emit)
        botones_hunspell.addWidget(self.b_buscar_hunspell)
        botones_hunspell.addWidget(self.b_actualizar_hunspell)
        botones_hunspell.addWidget(self.b_reiniciar_app)
        botones_hunspell.addStretch()
        orto.capa.addLayout(botones_hunspell)
        self.mostrar_hunspell("", actualizar=False, reiniciar=False, ocupado=False)

        # --- Reglas de contexto (motor propio) ---
        contexto = self._seccion(izquierda, "Correcciones por contexto")
        contexto.capa.addWidget(etiqueta(
            "Errores que el diccionario no ve porque la palabra existe: dependen de la oración. "
            "Funcionan aunque LanguageTool esté apagado.", "mini", True))
        self._fila(contexto, "Tildes según el contexto",
                   "«ayer lo termine» → terminé, «no sé como» → cómo, «que si» → sí, «a mi» → mí, «tu eres» → tú…",
                   self._interruptor("contexto_tildes"))
        self._fila(contexto, "Comas y puntos",
                   "Coma antes de «aunque» y «pero», después de «Por ejemplo» o «Bueno», "
                   "dos puntos al citar…", self._interruptor("contexto_puntuacion"))
        self._fila(contexto, "Mayúsculas",
                   "Al empezar cada oración, también tras un punto («todavía. yo voy»); y las que sobran: "
                   "«con toda la Familia», «te MARCO», «jArrones».",
                   self._interruptor("contexto_mayusculas"))
        self._fila(contexto, "Concordancia",
                   "«el tarea» → la tarea, «los alumnos va» → van, «la exposición es famoso» → famosa. "
                   "Usa el diccionario morfológico de LanguageTool.",
                   self._interruptor("contexto_concordancia"))
        self._fila(contexto, "Expresiones y gramática",
                   "«alas 9:00» → a las, «pm» → p. m., «volví abrir» → volví a abrir, «hacen dos años» → hace, "
                   "«haber si» → a ver si, dequeísmo y queísmo…", self._interruptor("contexto_expresiones"))
        self._fila(contexto, "Números con letra",
                   "«5 minutos» → cinco minutos (recomendación de la RAE para textos no técnicos).",
                   self._interruptor("contexto_numeros"))
        self.comillas = QComboBox()
        for valor, texto in COMILLAS:
            self.comillas.addItem(texto, valor)
        self.comillas.setCurrentIndex(max(0, self.comillas.findData(ajustes["comillas_tipograficas"])))
        self.comillas.currentIndexChanged.connect(
            lambda: self._guardar("comillas_tipograficas", self.comillas.currentData()))
        self._fila(contexto, "Comillas tipográficas",
                   "Sugiere cambiar las comillas rectas (\") por las tipográficas, siempre en pares del "
                   "mismo estilo.", self.comillas)

        # --- Revisión ---
        revision = self._seccion(izquierda, "Revisión")
        self._fila(revision, "Revisar automáticamente lo que edites",
                   "Después de analizar, cada párrafo que cambies se vuelve a revisar solo.",
                   self._interruptor("revision_automatica"))
        self._fila(revision, "Ignorar palabras en MAYÚSCULAS",
                   "Siglas y acrónimos como ONU, PDF o CURP.", self._interruptor("ignorar_mayusculas"))
        izquierda.addStretch()

        # --- Estilo ---
        estilo = self._seccion(derecha, "Estilo")
        self._fila(estilo, "Redundancias y expresiones mejorables",
                   "«Subir arriba», «hace años atrás», «en base a», «a nivel de»…",
                   self._interruptor("estilo_redundancias"))
        self._fila(estilo, "Palabras repetidas muy cerca", "Marca la misma palabra repetida en pocas palabras.",
                   self._interruptor("estilo_repeticiones"))
        self.distancia = self._numero("estilo_distancia_repeticion", 3, 60, " palabras")
        self._fila(estilo, "Distancia para considerarlas cercanas", "", self.distancia)
        self._fila(estilo, "Oraciones demasiado largas",
                   "Se resaltan suavemente para que las dividas.",
                   self._interruptor("estilo_oraciones_largas"))
        self.max_palabras = self._numero("estilo_max_palabras_oracion", 15, 120, " palabras")
        self._fila(estilo, "Largo máximo de una oración", "", self.max_palabras)
        self._fila(estilo, "Abuso de adverbios en -mente",
                   "«Rápidamente y eficazmente» → «rápida y eficazmente».",
                   self._interruptor("estilo_adverbios_mente"))

        # --- Apariencia ---
        apariencia = self._seccion(derecha, "Apariencia")
        self.tema = QComboBox()
        for valor, texto in TEMAS:
            self.tema.addItem(texto, valor)
        self.tema.setCurrentIndex(max(0, self.tema.findData(ajustes["tema"])))
        self.tema.currentIndexChanged.connect(lambda: self._guardar("tema", self.tema.currentData()))
        self._fila(apariencia, "Tema", "", self.tema)
        self.fuente = self._numero("tam_fuente_editor", 12, 26, " px")
        self._fila(apariencia, "Tamaño de letra del editor", "", self.fuente)

        # --- Actualizaciones de la app ---
        version = self._seccion(derecha, "Actualizaciones de la app")
        self.estado_app = etiqueta("", "suave", ajuste=True)
        version.capa.addWidget(self.estado_app)
        self.barra_app = QProgressBar()
        self.barra_app.setProperty("clase", "barra")
        self.barra_app.setRange(0, 100)
        self.barra_app.setTextVisible(False)
        self.barra_app.setFixedHeight(6)
        version.capa.addWidget(self.barra_app)
        self._fila(version, "Buscar versiones nuevas al abrir la app",
                   "Una vez por semana consulta la última versión publicada en GitHub. Nunca envía tus textos.",
                   self._interruptor("app_buscar_actualizaciones"))
        self.instalacion = QComboBox()
        for valor, texto in INSTALACIONES:
            self.instalacion.addItem(texto, valor)
        self.instalacion.setCurrentIndex(max(0, self.instalacion.findData(ajustes["app_instalacion"])))
        self.instalacion.currentIndexChanged.connect(
            lambda: self._guardar("app_instalacion", self.instalacion.currentData()))
        self._fila(version, "Cómo instalarla",
                   "Silencioso: sin preguntas y con tus mismas opciones. Normal: con el asistente, paso a paso.",
                   self.instalacion)
        botones_app = QHBoxLayout()
        self.b_buscar_app = boton("Buscar actualización", "search")
        self.b_buscar_app.clicked.connect(self.buscarApp.emit)
        self.b_instalar_app = boton("Descargar e instalar", "download", "primario",
                                    "Antes de instalarla se comprueban su SHA-256 y su firma digital")
        self.b_instalar_app.clicked.connect(self.instalarApp.emit)
        self.b_cancelar_app = boton("Cancelar", "close")
        self.b_cancelar_app.clicked.connect(self.cancelarApp.emit)
        self.b_ver_version = boton("Ver novedades", "description")
        self.b_ver_version.clicked.connect(self.verVersion.emit)
        for b in (self.b_buscar_app, self.b_instalar_app, self.b_cancelar_app, self.b_ver_version):
            botones_app.addWidget(b)
        botones_app.addStretch()
        version.capa.addLayout(botones_app)
        self.mostrar_app("", "nada")

        # --- Datos ---
        datos = self._seccion(derecha, "Tus datos")
        ruta = etiqueta(str(carpeta_datos), "mini", True)
        ruta.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        datos.capa.addWidget(etiqueta("Ajustes, palabras ignoradas y registros se guardan en:", "suave", True))
        datos.capa.addWidget(ruta)
        botones = QHBoxLayout()
        b_carpeta = boton("Abrir carpeta", "folder_open")
        b_carpeta.clicked.connect(lambda: abrir_carpeta(carpeta_datos))
        b_restablecer = boton("Restablecer ajustes", "restart_alt", "peligro",
                              "Vuelve a los valores iniciales (no borra tus palabras ignoradas)")
        b_restablecer.clicked.connect(self.restablecer.emit)
        botones.addWidget(b_carpeta)
        botones.addWidget(b_restablecer)
        botones.addStretch()
        datos.capa.addLayout(botones)
        derecha.addStretch()
        capa.addStretch()

    # ------------------------------------------------------------------
    def _seccion(self, destino, titulo: str) -> Tarjeta:
        tarjeta = Tarjeta(margen=tema.ESP_MD + 4, espacio=tema.ESP_SM + 4)
        tarjeta.capa.addWidget(etiqueta(titulo, "titulo-sm"))
        destino.addWidget(tarjeta)
        return tarjeta

    def _fila(self, tarjeta: Tarjeta, titulo: str, descripcion: str, control: QWidget):
        if tarjeta.capa.count() > 1:
            tarjeta.capa.addWidget(separador())
        fila = QHBoxLayout()
        fila.setSpacing(tema.ESP_MD)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        nombre = etiqueta(titulo, ajuste=True)      # sin ajuste, con la ventana al mínimo no cabían las dos columnas
        nombre.setStyleSheet("font-weight: 600;")
        textos.addWidget(nombre)
        if descripcion:
            textos.addWidget(etiqueta(descripcion, "mini", ajuste=True))
        fila.addLayout(textos, 1)
        fila.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        tarjeta.capa.addLayout(fila)

    def _interruptor(self, clave: str) -> Interruptor:
        control = Interruptor(bool(self.ajustes[clave]))
        control.toggled.connect(lambda valor, c=clave: self._guardar(c, valor))
        return control

    def _numero(self, clave: str, minimo: int, maximo: int, sufijo: str) -> QSpinBox:
        control = QSpinBox()
        control.setRange(minimo, maximo)
        control.setSuffix(sufijo)
        control.setValue(int(self.ajustes[clave]))
        control.setMinimumWidth(128)
        control.setKeyboardTracking(False)
        control.valueChanged.connect(lambda valor, c=clave: self._guardar(c, valor))
        return control

    def _guardar(self, clave: str, valor):
        self.ajustes[clave] = valor
        self.ajustes.guardar()
        self.cambiado.emit(clave)

    def mostrar_memoria(self, uso: UsoMemoria | None):
        if uso is None or not uso.ocupada_mb:
            self.barra_memoria.setValue(0)
            self.barra_memoria.setProperty("nivel", "ok")
            self.texto_memoria.setText("Uso de memoria: se mide cuando el motor gramatical está en marcha.")
        else:
            self.barra_memoria.setValue(min(100, round(uso.proporcion * 100)))
            self.barra_memoria.setProperty("nivel", uso.nivel)
            consejos = {"ok": "Va sobrada.",
                        "alto": "Va justa: súbela si revisas textos más largos.",
                        "critico": "Le falta memoria: súbela y reinicia el motor."}
            self.texto_memoria.setText(
                f"En uso: {texto_memoria(uso.ocupada_mb)} de {texto_memoria(uso.maxima_mb)} "
                f"({uso.proporcion:.0%}). {consejos[uso.nivel]} "
                f"El proceso de Java ocupa {texto_memoria(uso.proceso_mb)} en total.")
        self.barra_memoria.style().unpolish(self.barra_memoria)
        self.barra_memoria.style().polish(self.barra_memoria)

    def mostrar_estado_lt(self, estado: str, detalle: str):
        textos = {
            LISTO: f"Motor gramatical listo ({detalle})." if detalle else "Motor gramatical listo.",
            INICIANDO: "El motor gramatical se está cargando…",
            ERROR: f"El motor gramatical falló: {detalle}",
            NO_DISPONIBLE: "LanguageTool no está instalado en la carpeta engines "
                           "(ejecuta tools\\preparar_motores.py).",
        }
        self.estado_lt.setText(textos.get(estado, "El motor gramatical está apagado."))
        self.b_reiniciar.setEnabled(estado != NO_DISPONIBLE and bool(self.ajustes["usar_languagetool"]))
