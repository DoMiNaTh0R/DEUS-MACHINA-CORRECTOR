"""Página principal: editor, filtros por tipo de error, lista de errores y estadísticas."""
import threading
import time

from PySide6.QtCore import QObject, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QMenu, QProgressBar, QPushButton, QSplitter,
                             QTabWidget, QVBoxLayout, QWidget)

from ..estadisticas import Estadisticas, calcular, formato_duracion
from ..modelos import CATEGORIAS, ORDEN_CATEGORIAS
from ..motores.analizador import Analizador, OpcionesAnalisis
from ..motores.contexto import OpcionesContexto
from ..motores.estilo import OpcionesEstilo
from ..motores.languagetool import idioma_lt
from . import tema
from .editor import EditorCorrector, ErrorEditor
from .iconos import pixmap_punto
from .panel_errores import PanelErrores
from .panel_estadisticas import PanelEstadisticas, numero
from .tarjeta_error import TarjetaError
from .widgets import EtiquetaElidida, boton, boton_icono, etiqueta


COMILLAS = {"angulares": "«»", "inglesas": "“”"}


class FiltroCategorias(QWidget):
    """Chips de colores que muestran/ocultan cada tipo de error (con su conteo)."""

    cambiado = Signal(set)

    def __init__(self, visibles: set[str], parent=None):
        super().__init__(parent)
        capa = QHBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(tema.ESP_SM)
        self.chips: dict[str, QPushButton] = {}
        for clave in ORDEN_CATEGORIAS:
            cat = CATEGORIAS[clave]
            chip = QPushButton(cat.nombre)
            chip.setProperty("clase", "chip")
            chip.setCheckable(True)
            chip.setChecked(clave in visibles)
            chip.setIconSize(QSize(10, 10))
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.setToolTip(f"{cat.descripcion}.\nClic para mostrar u ocultar este tipo de error.")
            chip.toggled.connect(self._avisar)
            capa.addWidget(chip)
            self.chips[clave] = chip
        capa.addStretch()
        self.refrescar_tema()

    def visibles(self) -> set[str]:
        return {k for k, chip in self.chips.items() if chip.isChecked()}

    def _avisar(self):
        self.cambiado.emit(self.visibles())

    def actualizar(self, conteo: dict[str, int]):
        for clave, chip in self.chips.items():
            chip.setText(f"{CATEGORIAS[clave].nombre}  {conteo.get(clave, 0)}")

    def refrescar_tema(self):
        p = tema.paleta()
        for clave, chip in self.chips.items():
            chip.setIcon(QIcon(pixmap_punto(CATEGORIAS[clave].color(p.oscuro), 10)))


class _Calculadora(QObject):
    """Calcula estadísticas en segundo plano (textos muy largos no bloquean la escritura)."""

    listo = Signal(int, object)

    def calcular(self, generacion: int, texto: str):
        threading.Thread(target=lambda: self.listo.emit(generacion, calcular(texto)),
                         name="estadisticas", daemon=True).start()


class PaginaCorrector(QWidget):
    aviso = Signal(str, str, str)       # texto, ícono, rol (para el toast de la ventana)
    perfilesCambiados = Signal()        # se activó o desactivó un perfil de ignoradas
    administrarPerfiles = Signal()      # ir a la página de palabras ignoradas

    def __init__(self, ajustes, ignoradas, ortografia, servidor, analizador: Analizador, parent=None):
        super().__init__(parent)
        self.setObjectName("pagina")
        self.ajustes = ajustes
        self.ignoradas = ignoradas
        self.orto = ortografia
        self.servidor = servidor
        self.analizador = analizador
        self._trabajo_completo = None       # (época, id) del análisis completo en curso
        self._inicio_analisis = 0.0
        self._estado_texto = ""
        self._gen_stats = 0
        self._stats = Estadisticas()

        capa = QVBoxLayout(self)
        capa.setContentsMargins(tema.ESP_LG, tema.ESP_LG - 4, tema.ESP_LG, tema.ESP_MD)
        capa.setSpacing(tema.ESP_SM + 4)

        # --- Encabezado y acciones ---
        encabezado = QHBoxLayout()
        encabezado.setSpacing(tema.ESP_SM)
        titulos = QVBoxLayout()
        titulos.setSpacing(0)
        titulos.addWidget(etiqueta("Corrector", "titulo-lg"))
        titulos.addWidget(etiqueta("Ortografía, gramática y estilo en español. Todo se revisa en tu equipo.",
                                   "suave"))
        encabezado.addLayout(titulos)
        encabezado.addStretch()
        self.b_pegar = boton("Pegar y analizar", "content_paste_go", None,
                             "Reemplaza el texto por lo que tengas copiado y lo analiza (Ctrl+Mayús+V)")
        self.b_copiar = boton("Copiar texto", "content_copy", None, "Copia el texto corregido (Ctrl+Mayús+C)")
        self.b_limpiar = boton("Limpiar", "delete_sweep", None, "Borra el texto (se puede deshacer con Ctrl+Z)")
        self.b_deshacer = boton_icono("undo", "Deshacer (Ctrl+Z)")
        self.b_rehacer = boton_icono("redo", "Rehacer (Ctrl+Y)")
        self.b_analizar = boton("Analizar", "spellcheck", "primario", "Revisar todo el texto (Ctrl+Enter)")
        self.b_analizar.setMinimumWidth(128)
        for w in (self.b_pegar, self.b_copiar, self.b_limpiar):
            encabezado.addWidget(w)
        encabezado.addSpacing(tema.ESP_XS)
        encabezado.addWidget(self.b_deshacer)
        encabezado.addWidget(self.b_rehacer)
        encabezado.addSpacing(tema.ESP_SM)
        encabezado.addWidget(self.b_analizar)
        capa.addLayout(encabezado)

        # --- Filtros y perfiles de palabras ignoradas ---
        visibles = set(ajustes["categorias_visibles"] or ORDEN_CATEGORIAS) & set(ORDEN_CATEGORIAS)
        self.filtro = FiltroCategorias(visibles)
        fila_filtros = QHBoxLayout()
        fila_filtros.setSpacing(tema.ESP_SM)
        fila_filtros.addWidget(self.filtro, 1)
        self.b_perfiles = boton("", "block", "fantasma", "Perfiles de palabras ignoradas que se usan")
        self.menu_perfiles = QMenu(self.b_perfiles)
        self.menu_perfiles.aboutToShow.connect(self._llenar_menu_perfiles)
        self.b_perfiles.setMenu(self.menu_perfiles)
        fila_filtros.addWidget(self.b_perfiles)
        capa.addLayout(fila_filtros)
        self.actualizar_perfiles()

        # --- Editor + panel lateral ---
        self.divisor = QSplitter(Qt.Orientation.Horizontal)
        self.divisor.setChildrenCollapsible(False)
        self.divisor.setHandleWidth(tema.ESP_MD)

        marco = QFrame()
        marco.setObjectName("marcoEditor")
        capa_editor = QVBoxLayout(marco)
        capa_editor.setContentsMargins(1, 1, 1, 1)
        capa_editor.setSpacing(0)
        self.progreso = QProgressBar()
        self.progreso.setObjectName("progreso")
        self.progreso.setTextVisible(False)
        self.progreso.setRange(0, 0)
        self.progreso.setVisible(False)
        capa_editor.addWidget(self.progreso)
        self.editor = EditorCorrector()
        self.editor.revision_automatica = ajustes["revision_automatica"]
        self.editor.establecer_visibles(visibles)
        capa_editor.addWidget(self.editor, 1)
        pie = QHBoxLayout()
        pie.setContentsMargins(tema.ESP_MD, tema.ESP_SM, tema.ESP_MD, tema.ESP_SM)
        pie.setSpacing(tema.ESP_MD)
        self.barra_datos = EtiquetaElidida()
        self.barra_datos.setObjectName("barraDatos")
        self.estado = etiqueta("")
        self.estado.setObjectName("barraDatos")
        pie.addWidget(self.barra_datos, 1)
        pie.addWidget(self.estado)
        linea = QFrame()
        linea.setProperty("separador", True)
        linea.setFixedHeight(1)
        capa_editor.addWidget(linea)
        capa_editor.addLayout(pie)
        self.divisor.addWidget(marco)

        self.pestanas = QTabWidget()
        self.panel_errores = PanelErrores()
        self.panel_stats = PanelEstadisticas()
        self.pestanas.addTab(self.panel_errores, "Errores")
        self.pestanas.addTab(self.panel_stats, "Estadísticas")
        self.pestanas.setMinimumWidth(300)
        self.divisor.addWidget(self.pestanas)
        self.divisor.setStretchFactor(0, 1)
        self.divisor.setStretchFactor(1, 0)
        tamanos = ajustes["divisor_corrector"]
        self.divisor.setSizes(tamanos if isinstance(tamanos, list) and len(tamanos) == 2 else [760, 360])
        capa.addWidget(self.divisor, 1)

        # --- Tarjeta flotante ---
        self.tarjeta = TarjetaError(self)

        # --- Conexiones ---
        self.b_analizar.clicked.connect(self.analizar)
        self.b_pegar.clicked.connect(self.pegar_y_analizar)
        self.b_copiar.clicked.connect(self.copiar)
        self.b_limpiar.clicked.connect(self.limpiar)
        self.b_deshacer.clicked.connect(self.editor.undo)
        self.b_rehacer.clicked.connect(self.editor.redo)
        self.editor.undoAvailable.connect(self.b_deshacer.setEnabled)
        self.editor.redoAvailable.connect(self.b_rehacer.setEnabled)
        self.b_deshacer.setEnabled(False)
        self.b_rehacer.setEnabled(False)
        self.filtro.cambiado.connect(self._filtrar)

        self.editor.erroresCambiados.connect(self._errores_cambiados)
        self.editor.parrafosEditados.connect(self._revisar_parrafos)
        self.editor.errorActivo.connect(self.panel_errores.seleccionar)
        self.editor.pedirTarjeta.connect(self._mostrar_tarjeta)
        self.editor.salioDeError.connect(self.tarjeta.salida_editor)
        self.editor.cerrarTarjeta.connect(self.tarjeta.ocultar)
        self.editor.clicFuera.connect(self._clic_fuera)
        self.editor.agregarIgnorada.connect(self.agregar_a_ignoradas)
        self.editor.verticalScrollBar().valueChanged.connect(self._al_desplazar)
        self.editor.textChanged.connect(self._texto_cambiado)
        self.editor.accionPedida.connect(lambda accion: {
            "analizar": self.analizar, "pegar": self.pegar_y_analizar,
            "siguiente": lambda: self.navegar(1), "anterior": lambda: self.navegar(-1)}[accion]())

        self.tarjeta.elegirSugerencia.connect(self._aplicar_sugerencia)
        self.tarjeta.ignorar.connect(self._ignorar)
        self.tarjeta.agregarIgnorada.connect(self.agregar_a_ignoradas)
        self.tarjeta.navegar.connect(self.navegar)

        self.panel_errores.errorElegido.connect(lambda e: self.editor.ir_a_error(e))
        self.panel_errores.navegar.connect(self.navegar)

        self.analizador.resultados.connect(self._resultados)
        self.analizador.progreso.connect(self._progreso)
        self.analizador.terminado.connect(self._terminado)

        self._calculadora = _Calculadora()
        self._calculadora.listo.connect(self._stats_listas)
        self._t_stats = QTimer(self, singleShot=True, interval=250, timeout=self._pedir_stats)

        atajos = (
            ("Ctrl+Return", self.analizar), ("Ctrl+Enter", self.analizar), ("F5", self.analizar),
            ("Ctrl+Shift+V", self.pegar_y_analizar), ("Ctrl+Shift+C", self.copiar),
            ("F8", lambda: self.navegar(1)), ("Shift+F8", lambda: self.navegar(-1)),
        )
        for secuencia, funcion in atajos:
            atajo = QShortcut(QKeySequence(secuencia), self)
            atajo.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            atajo.activated.connect(funcion)

        QGuiApplication.instance().applicationStateChanged.connect(self._estado_app)
        self._actualizar_barra_datos()

    # ------------------------------------------------------------------
    # Opciones
    # ------------------------------------------------------------------
    def opciones(self) -> OpcionesAnalisis:
        a = self.ajustes
        contexto = OpcionesContexto(
            tildes=a["contexto_tildes"],
            puntuacion=a["contexto_puntuacion"],
            mayusculas=a["contexto_mayusculas"],
            expresiones=a["contexto_expresiones"],
            numeros=a["contexto_numeros"],
            concordancia=a["contexto_concordancia"],
            comillas=COMILLAS.get(a["comillas_tipograficas"], ""),
        )
        return OpcionesAnalisis(
            usar_lt=a["usar_languagetool"],
            idioma_lt=idioma_lt(a["variante"]),
            quisquilloso=a["lt_quisquilloso"],
            ignorar_mayusculas=a["ignorar_mayusculas"],
            estilo=OpcionesEstilo(
                redundancias=a["estilo_redundancias"],
                repeticiones=a["estilo_repeticiones"],
                distancia_repeticion=int(a["estilo_distancia_repeticion"]),
                oraciones_largas=a["estilo_oraciones_largas"],
                max_palabras_oracion=int(a["estilo_max_palabras_oracion"]),
                adverbios_mente=a["estilo_adverbios_mente"],
            ),
            contexto=contexto,
            # Las comillas tipográficas las sugieren las reglas propias, siempre en pares del
            # mismo estilo: la regla de LanguageTool proponía «“» o «« sueltos y mezclaba pares
            reglas_lt_desactivadas=("COMILLAS_TIPOGRAFICAS",),
        )

    # ------------------------------------------------------------------
    # Acciones principales
    # ------------------------------------------------------------------
    def analizar(self):
        if not self.isVisible():
            return
        self.tarjeta.ocultar()
        parrafos = self.editor.parrafos()
        if not any(t.strip() for _, t in parrafos):
            self.aviso.emit("No hay texto para analizar: pega o escribe algo primero.", "info", "suave")
            return
        self.editor.limpiar_errores()
        self.editor.analisis_activo = True
        self._inicio_analisis = time.perf_counter()
        self._trabajo_completo = self.analizador.analizar(parrafos, self.opciones(), completo=True)
        self.progreso.setRange(0, 0)
        self.progreso.setVisible(True)
        self._poner_estado("Analizando…")

    def reanalizar_si_hay_resultados(self):
        """Tras cambiar ajustes o la lista de ignoradas."""
        if self.editor.analisis_activo and self.editor.toPlainText().strip():
            self.analizar()

    def pegar_y_analizar(self):
        texto = QGuiApplication.clipboard().text()
        if not texto.strip():
            self.aviso.emit("El portapapeles no tiene texto.", "info", "suave")
            return
        self.editor.reemplazar_todo(texto)
        self.editor.setFocus()
        self.analizar()

    def copiar(self):
        QGuiApplication.clipboard().setText(self.editor.toPlainText())
        self.aviso.emit("Texto copiado al portapapeles.", "content_copy", "exito")

    def limpiar(self):
        if not self.editor.toPlainText():
            return
        self.analizador.cancelar_todo()
        self.tarjeta.ocultar()
        self.editor.limpiar()
        self.progreso.setVisible(False)
        self._poner_estado("")
        self.editor.setFocus()
        self.aviso.emit("Texto borrado. Pulsa Ctrl+Z para recuperarlo.", "delete_sweep", "suave")

    def navegar(self, paso: int):
        if self.editor.navegar(paso) is None and self.editor.analisis_activo:
            self.aviso.emit("No hay errores en las categorías visibles.", "check_circle", "exito")

    # ------------------------------------------------------------------
    # Resultados del analizador
    # ------------------------------------------------------------------
    def _resultados(self, epoca: int, _id: int, lote):
        if epoca == self.analizador.epoca and self.editor.analisis_activo:
            self.editor.aplicar_lote(lote)

    def _progreso(self, epoca: int, id_: int, hechos: int, total: int):
        if (epoca, id_) != self._trabajo_completo:
            return
        if total < 0:
            self._poner_estado("Esperando al motor gramatical…")
            self.progreso.setRange(0, 0)
        else:
            self.progreso.setRange(0, total)
            self.progreso.setValue(hechos)
            self._poner_estado(f"Revisando gramática y estilo… {round(100 * hechos / max(total, 1))} %")

    def _terminado(self, epoca: int, id_: int, segundos: float, aviso: str, completo: bool):
        if not completo or (epoca, id_) != self._trabajo_completo:
            if aviso and epoca == self.analizador.epoca:
                self._poner_estado(aviso, alerta=True)
            return
        self._trabajo_completo = None
        self.progreso.setVisible(False)
        total = time.perf_counter() - self._inicio_analisis
        if aviso:
            self._poner_estado(aviso, alerta=True)
            self.aviso.emit(aviso, "error", "peligro")
        else:
            self._poner_estado(f"Análisis completo en {total:.1f} s")

    def _revisar_parrafos(self, numeros: list[int]):
        """Revisión automática de los párrafos que el usuario acaba de editar."""
        if not self.editor.analisis_activo or not self.editor.revision_automatica:
            return
        parrafos = self.editor.parrafos(numeros)
        if parrafos:
            self.analizador.analizar(parrafos, self.opciones(), completo=False)

    # ------------------------------------------------------------------
    # Errores: lista, filtros y tarjeta
    # ------------------------------------------------------------------
    def _errores_cambiados(self):
        self.filtro.actualizar(self.editor.conteo())
        self.panel_errores.establecer(self.editor.errores_visibles(), self.editor.analisis_activo)
        self.panel_errores.seleccionar(self.editor.activo)
        n = sum(self.editor.conteo().values())
        self.pestanas.setTabText(0, f"Errores ({n})" if self.editor.analisis_activo else "Errores")
        self._reenganchar_tarjeta()

    def _reenganchar_tarjeta(self):
        """Al volver a revisar un párrafo sus marcas se reemplazan por otras nuevas: la tarjeta
        abierta pasa a la marca equivalente (misma palabra) en vez de cerrarse."""
        t = self.tarjeta
        if not t.abierta or self.editor.contiene(t.error):
            return
        nuevo = self.editor.equivalente(t.error)
        if nuevo is None:
            t.ocultar()
            return
        if t.pausada:
            t.error = nuevo
            return
        rect = self.editor.rect_error(nuevo)
        if rect is None:
            t.ocultar()
        else:
            t.mostrar(nuevo, rect, t.modo, self._sugerencias_de(nuevo), self.editor.posicion_de(nuevo))

    def _clic_fuera(self):
        """Clic en el texto fuera de los errores: la tarjeta que se abrió al pasar el ratón se
        cierra; la fija se queda hasta que la cierres o elijas algo."""
        if self.tarjeta.isVisible() and not self.tarjeta.fijada:
            self.tarjeta.ocultar()

    def _filtrar(self, visibles: set[str]):
        self.editor.establecer_visibles(visibles)
        self.ajustes["categorias_visibles"] = [c for c in ORDEN_CATEGORIAS if c in visibles]
        self.ajustes.guardar()

    def _sugerencias_de(self, error: ErrorEditor) -> list[str]:
        if not error.h.sugerencias and error.h.motor == "hunspell":
            error.h.sugerencias = self.orto.sugerir(error.h.texto)
        return error.h.sugerencias

    def _mostrar_tarjeta(self, error: ErrorEditor, rect: QRect, modo: str):
        if not self.editor.contiene(error):
            return
        if modo == "hover" and self.tarjeta.isVisible() and self.tarjeta.fijada:
            return                     # una tarjeta fija no se cambia por pasar el ratón por otra palabra
        self.tarjeta.mostrar(error, rect, modo, self._sugerencias_de(error),
                             self.editor.posicion_de(error))
        if modo == "navegacion":
            self.panel_errores.seleccionar(error)

    def _despues_de_accion(self, desde_navegacion: bool):
        if desde_navegacion and self.editor.errores_visibles():
            self.editor.navegar(1)
        else:
            self.tarjeta.ocultar()

    def _aplicar_sugerencia(self, error: ErrorEditor, texto: str):
        desde_navegacion = self.tarjeta.desde_navegacion
        if self.editor.reemplazar(error, texto):
            self._despues_de_accion(desde_navegacion)
        else:
            self.tarjeta.ocultar()

    def _ignorar(self, error: ErrorEditor):
        desde_navegacion = self.tarjeta.desde_navegacion
        self.editor.ignorar(error)
        self._despues_de_accion(desde_navegacion)

    def agregar_a_ignoradas(self, error: ErrorEditor):
        desde_navegacion = self.tarjeta.desde_navegacion and self.tarjeta.isVisible()
        palabra = error.h.texto.strip()
        activos_antes = self.ignoradas.activos()
        if self.ignoradas.agregar(palabra):
            self.aviso.emit(f"«{palabra}» se añadió al perfil «{self.ignoradas.destino}».", "check_circle", "exito")
        if self.ignoradas.activos() != activos_antes:
            self.actualizar_perfiles()
            self.perfilesCambiados.emit()
        self.editor.ignorar_palabra(palabra)
        self._despues_de_accion(desde_navegacion)

    # ------------------------------------------------------------------
    # Perfiles de palabras ignoradas (menú rápido)
    # ------------------------------------------------------------------
    def actualizar_perfiles(self):
        activos = self.ignoradas.activos()
        if not activos:
            texto = "Sin palabras ignoradas"
        elif len(activos) <= 2:
            texto = "Ignoradas: " + ", ".join(activos)
        else:
            texto = f"Ignoradas: {len(activos)} perfiles"
        self.b_perfiles.setText(texto)
        self.b_perfiles.setToolTip(f"Perfiles de palabras ignoradas en uso: {', '.join(activos) or 'ninguno'}.\n"
                                   f"Las nuevas se guardan en «{self.ignoradas.destino}».")

    def _llenar_menu_perfiles(self):
        self.menu_perfiles.clear()
        self.menu_perfiles.addSection("Usar las palabras de")
        activos = set(self.ignoradas.activos())
        for nombre in self.ignoradas.perfiles():
            lista = self.ignoradas.lista(nombre)
            accion = self.menu_perfiles.addAction(f"{nombre}  ({len(lista)})")
            accion.setCheckable(True)
            accion.setChecked(nombre in activos)
            accion.toggled.connect(lambda marcado, n=nombre: self._alternar_perfil(n, marcado))
        self.menu_perfiles.addSeparator()
        self.menu_perfiles.addAction("Administrar perfiles…", self.administrarPerfiles.emit)

    def _alternar_perfil(self, nombre: str, marcado: bool):
        activos = [n for n in self.ignoradas.activos() if n != nombre] + ([nombre] if marcado else [])
        self.ignoradas.establecer_activos(activos)
        self.actualizar_perfiles()
        self.perfilesCambiados.emit()
        if marcado:
            self.quitar_marcas_ignoradas()
            self.aviso.emit(f"Perfil «{nombre}» activado.", "check_circle", "exito")
        else:
            self.reanalizar_si_hay_resultados()
            self.aviso.emit(f"Perfil «{nombre}» desactivado: sus palabras se vuelven a revisar.", "info", "suave")

    def quitar_marcas_ignoradas(self):
        """Tras añadir palabras a la lista: se quitan sus marcas sin volver a analizar."""
        self.editor.quitar_si(lambda e: e.h.categoria == "ortografia" and self.ignoradas.contiene(e.h.texto))

    def _al_desplazar(self):
        self.reubicar_tarjeta()

    def reubicar_tarjeta(self):
        """Al desplazar el texto o mover la ventana: la tarjeta fija sigue a su palabra (si sale de
        la vista se esconde y vuelve cuando reaparece); la que se abrió al pasar el ratón se cierra."""
        t = self.tarjeta
        if not t.abierta:
            return
        if not t.fijada:
            t.ocultar()
            return
        error = self.editor.equivalente(t.error)
        if error is None:
            t.ocultar()
            return
        t.error = error
        rect = self.editor.rect_error(error) if self.isVisible() else None
        if rect is None:
            t.pausar()
        else:
            t.pausada = False
            t.reubicar(rect)
            if not t.isVisible():
                t.show()

    def _estado_app(self, estado):
        """Si cambias de programa, la tarjeta del ratón se cierra; la fija se queda con la ventana."""
        if estado != Qt.ApplicationState.ApplicationActive and self.tarjeta.isVisible() and not self.tarjeta.fijada:
            self.tarjeta.ocultar()

    # ------------------------------------------------------------------
    # Estadísticas y barra inferior
    # ------------------------------------------------------------------
    def _texto_cambiado(self):
        self._t_stats.start()

    def _pedir_stats(self):
        self._gen_stats += 1
        self._calculadora.calcular(self._gen_stats, self.editor.toPlainText())

    def _stats_listas(self, generacion: int, e: Estadisticas):
        if generacion != self._gen_stats:
            return
        self._stats = e
        self.panel_stats.establecer(e)
        self._actualizar_barra_datos()

    def _actualizar_barra_datos(self):
        e = self._stats
        if not e.palabras:
            self.barra_datos.setText("0 palabras · 0 caracteres")
            return
        partes = [f"{numero(e.palabras)} palabras", f"{numero(e.caracteres)} caracteres",
                  f"{numero(e.caracteres_sin_espacios)} sin espacios", f"{numero(e.oraciones)} oraciones",
                  f"{numero(e.parrafos)} párrafos", f"{formato_duracion(e.lectura_seg)} de lectura"]
        self.barra_datos.setText("  ·  ".join(partes))

    def _poner_estado(self, texto: str, alerta: bool = False):
        self.estado.setText(texto)
        self.estado.setStyleSheet(f"color: {tema.paleta().aviso};" if alerta else "")

    # ------------------------------------------------------------------
    def refrescar_tema(self):
        self.filtro.refrescar_tema()
        self.editor.refrescar_tema()
        self.panel_errores.refrescar()
        self.panel_stats.establecer(self._stats)
        self.tarjeta.ocultar()

    def guardar_estado(self):
        self.ajustes["divisor_corrector"] = self.divisor.sizes()
