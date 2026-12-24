"""
Editor con los errores resaltados.

Cada error guarda un QTextCursor con su selección: Qt ajusta solo esas posiciones
cuando el texto cambia, así los resaltados siguen en su sitio mientras se edita.
Se dibujan con ExtraSelections (no tocan el documento ni el historial de deshacer).
"""
from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QTextBlockFormat, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QFrame, QMenu, QTextEdit

from ..modelos import CATEGORIAS, ORDEN_CATEGORIAS, PRIORIDAD_MOTOR, Hallazgo
from . import tema
from .iconos import icono

_SUBRAYADOS = {
    "onda": QTextCharFormat.UnderlineStyle.WaveUnderline,
    "linea": QTextCharFormat.UnderlineStyle.SingleUnderline,
    "puntos": QTextCharFormat.UnderlineStyle.DotLine,
}
MAX_PARRAFOS_REVISION = 3000


def texto_sugerencia(sugerencia: str) -> str:
    """Cómo se muestra una sugerencia (los espacios no se ven)."""
    if sugerencia == "":
        return "(eliminar)"
    if sugerencia.strip() == "":
        return "(un espacio)" if sugerencia == " " else "(espacios)"
    return sugerencia


class ErrorEditor:
    __slots__ = ("h", "cursor")

    def __init__(self, hallazgo: Hallazgo, cursor: QTextCursor):
        self.h = hallazgo
        self.cursor = cursor

    @property
    def inicio(self) -> int:
        return self.cursor.selectionStart()

    @property
    def fin(self) -> int:
        return self.cursor.selectionEnd()

    def vigente(self) -> bool:
        return self.cursor.selectedText() == self.h.texto


class EditorCorrector(QTextEdit):
    erroresCambiados = Signal()
    parrafosEditados = Signal(list)            # números de bloque a revisar de nuevo
    errorActivo = Signal(object)               # ErrorEditor o None
    pedirTarjeta = Signal(object, QRect, str)   # error, rectángulo global, "hover" | "clic" | "navegacion"
    cerrarTarjeta = Signal()                    # Esc
    clicFuera = Signal()                        # clic en el texto, fuera de los errores
    salioDeError = Signal()
    agregarIgnorada = Signal(object)           # ErrorEditor
    accionPedida = Signal(str)                 # analizar | siguiente | anterior | pegar

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("editor")
        self.setAcceptRichText(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.setPlaceholderText("Pega o escribe aquí tu texto y pulsa «Analizar» (Ctrl+Enter).\n\n"
                                "Atajo: Ctrl+Mayús+V pega lo que tengas copiado y lo analiza al instante.")
        self.viewport().setMouseTracking(True)
        self.document().setDocumentMargin(tema.ESP_LG)

        self._errores: list[ErrorEditor] = []
        self._indice: dict[int, list[ErrorEditor]] | None = None
        self._visibles = set(ORDEN_CATEGORIAS)
        self._activo: ErrorEditor | None = None
        self._ignorados_sesion: set[tuple[str, str]] = set()
        self._formatos: dict[tuple, QTextCharFormat] = {}
        self._interno = False
        self._sucios: list[tuple[QTextCursor, QTextCursor]] = []
        self._candidato: ErrorEditor | None = None
        self.analisis_activo = False
        self.revision_automatica = True

        self._t_pintar = QTimer(self, singleShot=True, interval=25, timeout=self._pintar_errores)
        self._t_avisar = QTimer(self, singleShot=True, interval=80, timeout=self.erroresCambiados.emit)
        self._t_sucios = QTimer(self, singleShot=True, interval=700, timeout=self._emitir_sucios)
        self._t_hover = QTimer(self, singleShot=True, interval=320, timeout=self._hover_cumplido)

        self.document().contentsChange.connect(self._al_cambiar)
        self._aplicar_interlineado()

    # ------------------------------------------------------------------
    # Texto
    # ------------------------------------------------------------------
    def _aplicar_interlineado(self):
        """Interlineado de 1.5 para leer cómodo (sin dejar rastro en deshacer)."""
        doc = self.document()
        self._interno = True
        doc.setUndoRedoEnabled(False)
        cursor = QTextCursor(doc)
        cursor.select(QTextCursor.SelectionType.Document)
        formato = QTextBlockFormat()
        formato.setLineHeight(150, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        cursor.mergeBlockFormat(formato)
        doc.setUndoRedoEnabled(True)
        self._interno = False

    @staticmethod
    def normalizar(texto: str) -> str:
        return texto.replace("\r\n", "\n").replace("\r", "\n").replace("\x0b", "\n").replace("\f", "\n")

    def insertFromMimeData(self, origen):
        if origen.hasText():
            self.textCursor().insertText(self.normalizar(origen.text()))
            self.ensureCursorVisible()
        else:
            super().insertFromMimeData(origen)

    def reemplazar_todo(self, texto: str):
        """Sustituye todo el texto (se puede deshacer con Ctrl+Z)."""
        cursor = QTextCursor(self.document())
        cursor.beginEditBlock()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.insertText(self.normalizar(texto))
        cursor.endEditBlock()
        self.moveCursor(QTextCursor.MoveOperation.Start)

    def limpiar(self):
        cursor = QTextCursor(self.document())
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.removeSelectedText()
        self.limpiar_errores()
        self.analisis_activo = False

    def parrafos(self, numeros=None) -> list[tuple[int, str]]:
        doc = self.document()
        if numeros is None:
            salida, bloque = [], doc.begin()
            while bloque.isValid():
                salida.append((bloque.blockNumber(), bloque.text()))
                bloque = bloque.next()
            return salida
        salida = []
        for n in sorted(set(numeros)):
            bloque = doc.findBlockByNumber(n)
            if bloque.isValid():
                salida.append((n, bloque.text()))
        return salida

    # ------------------------------------------------------------------
    # Modelo de errores
    # ------------------------------------------------------------------
    def limpiar_errores(self):
        self._errores.clear()
        self._activo = None
        self._sucios.clear()
        self._programar()

    def reiniciar_ignorados_sesion(self):
        self._ignorados_sesion.clear()

    def _por_bloque(self) -> dict[int, list[ErrorEditor]]:
        """Errores agrupados por párrafo (se recalcula solo cuando algo cambia)."""
        if self._indice is None:
            indice: dict[int, list[ErrorEditor]] = {}
            for e in self._errores:
                indice.setdefault(e.cursor.block().blockNumber(), []).append(e)
            self._indice = indice
        return self._indice

    def aplicar_lote(self, lote) -> int:
        """lote: [(número de bloque, texto, motores que reemplaza, hallazgos)]. Devuelve cuántos se aplicaron."""
        doc = self.document()
        por_bloque = {n: list(l) for n, l in self._por_bloque().items()}
        aplicados = 0
        for numero, texto, motores, hallazgos in lote:
            bloque = doc.findBlockByNumber(numero)
            if not bloque.isValid() or bloque.text() != texto:
                continue                                    # el párrafo cambió mientras se revisaba
            inicio = bloque.position()
            fin = inicio + bloque.length() - 1
            quedan = [e for e in por_bloque.get(numero, []) if e.h.motor not in motores]
            for h in hallazgos:
                if h.largo <= 0 or (h.regla, h.texto.casefold()) in self._ignorados_sesion:
                    continue
                a, b = inicio + h.inicio, inicio + h.fin
                if b > fin or not self._resolver_duplicado(h, a, b, quedan):
                    continue
                cursor = QTextCursor(doc)
                cursor.setPosition(a)
                cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
                quedan.append(ErrorEditor(h, cursor))
            por_bloque[numero] = quedan
            aplicados += 1
        if aplicados:
            self._errores = [e for lista in por_bloque.values() for e in lista]
            if self._activo is not None and self._activo not in self._errores:
                self._activo = None
            self._programar()
        return aplicados

    @staticmethod
    def _resolver_duplicado(h: Hallazgo, a: int, b: int, existentes: list[ErrorEditor]) -> bool:
        """Si otro motor ya marcó lo mismo (misma categoría y se solapan) gana el de más prioridad.
        Las reglas de contexto compiten con cualquier categoría: «enoje» puede ser «gramática»
        para LanguageTool y «ortografía» para ellas, y dos marcas sobre la misma palabra confunden.
        Lo mismo si dos motores marcan justo las mismas letras («Mandame»)."""
        for e in list(existentes):
            if e.h.amplio != h.amplio:
                continue
            if e.h.categoria != h.categoria and "contexto" not in (e.h.motor, h.motor) and not (
                    {e.h.motor, h.motor} == {"languagetool", "hunspell"} and (e.inicio, e.fin) == (a, b) and
                    {e.h.categoria, h.categoria} == {"ortografia", "gramatica"}):
                continue
            if e.inicio < b and a < e.fin:
                if e.h.motor == h.motor and (e.inicio, e.fin) != (a, b):
                    continue
                if PRIORIDAD_MOTOR.get(h.motor, 0) > PRIORIDAD_MOTOR.get(e.h.motor, 0):
                    existentes.remove(e)
                else:
                    return False
        return True

    def quitar_error(self, error: ErrorEditor):
        if error in self._errores:
            self._errores.remove(error)
            if error is self._activo:
                self._activo = None
            self._programar()

    def quitar_si(self, condicion) -> int:
        antes = len(self._errores)
        self._errores = [e for e in self._errores if not condicion(e)]
        if self._activo is not None and self._activo not in self._errores:
            self._activo = None
        if len(self._errores) != antes:
            self._programar()
        return antes - len(self._errores)

    def ignorar(self, error: ErrorEditor):
        """Ignora este error (misma regla y mismo texto) durante la sesión."""
        clave = (error.h.regla, error.h.texto.casefold())
        self._ignorados_sesion.add(clave)
        self.quitar_si(lambda e: (e.h.regla, e.h.texto.casefold()) == clave)

    def ignorar_palabra(self, palabra: str):
        clave = palabra.casefold()
        self.quitar_si(lambda e: e.h.categoria == "ortografia" and e.h.texto.casefold() == clave)

    def contiene(self, error) -> bool:
        return error in self._errores

    def equivalente(self, error: ErrorEditor | None) -> ErrorEditor | None:
        """La marca que ocupa hoy el lugar de 'error'. Al volver a revisar un párrafo (p. ej.
        tras corregir otra palabra) sus marcas se reemplazan por otras nuevas: así la tarjeta
        abierta sigue con su palabra. None si el texto de esa marca cambió o ya no hay error."""
        if error is None:
            return None
        if error in self._errores:
            return error
        if not error.vigente():
            return None
        a, b = error.inicio, error.fin
        candidatos = [e for e in self._por_bloque().get(self.document().findBlock(a).blockNumber(), ())
                      if e.inicio < b and a < e.fin and e.h.categoria in self._visibles]
        if not candidatos:
            return None
        return max(candidatos, key=lambda e: ((e.inicio, e.fin) == (a, b), e.h.regla == error.h.regla,
                                              e.h.texto == error.h.texto, -abs(e.inicio - a) - abs(e.fin - b)))

    def errores_visibles(self) -> list[ErrorEditor]:
        return sorted((e for e in self._errores if e.h.categoria in self._visibles), key=lambda e: e.inicio)

    def conteo_por_motor(self) -> dict[str, int]:
        cuenta: dict[str, int] = {}
        for e in self._errores:
            cuenta[e.h.motor] = cuenta.get(e.h.motor, 0) + 1
        return cuenta

    def conteo(self) -> dict[str, int]:
        cuenta = dict.fromkeys(ORDEN_CATEGORIAS, 0)
        for e in self._errores:
            cuenta[e.h.categoria] = cuenta.get(e.h.categoria, 0) + 1
        return cuenta

    def establecer_visibles(self, categorias):
        self._visibles = set(categorias)
        if self._activo is not None and self._activo.h.categoria not in self._visibles:
            self._activo = None
        self._programar()

    @property
    def activo(self) -> ErrorEditor | None:
        return self._activo

    def refrescar_tema(self):
        self._formatos.clear()
        self._pintar_errores()

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def _programar(self):
        self._indice = None
        self._t_pintar.start()
        self._t_avisar.start()

    def _formato(self, categoria: str, amplio: bool, activo: bool) -> QTextCharFormat:
        p = tema.paleta()
        clave = (categoria, amplio, activo, p.oscuro)
        formato = self._formatos.get(clave)
        if formato is None:
            cat = CATEGORIAS[categoria]
            color = QColor(cat.color(p.oscuro))
            fondo = QColor(color)
            if amplio:
                fondo.setAlphaF(0.16 if activo else 0.07)
            elif activo:
                fondo.setAlphaF(0.45 if p.oscuro else 0.36)
            else:
                fondo.setAlphaF(0.24 if p.oscuro else 0.15)
            formato = QTextCharFormat()
            formato.setBackground(fondo)
            if not amplio:
                formato.setUnderlineColor(color)
                formato.setUnderlineStyle(_SUBRAYADOS[cat.subrayado])
            self._formatos[clave] = formato
        return formato

    def _pintar_errores(self):
        selecciones = []
        visibles = [e for e in self._errores if e.h.categoria in self._visibles]
        visibles.sort(key=lambda e: not e.h.amplio)        # las oraciones largas, debajo
        for e in visibles:
            sel = QTextEdit.ExtraSelection()
            sel.cursor = e.cursor
            sel.format = self._formato(e.h.categoria, e.h.amplio, False)
            selecciones.append(sel)
        if self._activo is not None and self._activo in visibles:
            sel = QTextEdit.ExtraSelection()
            sel.cursor = self._activo.cursor
            sel.format = self._formato(self._activo.h.categoria, self._activo.h.amplio, True)
            selecciones.append(sel)
        self.setExtraSelections(selecciones)

    # ------------------------------------------------------------------
    # Cambios del texto
    # ------------------------------------------------------------------
    def _al_cambiar(self, posicion: int, quitados: int, agregados: int):
        if self._interno or (quitados == 0 and agregados == 0):
            return
        self._indice = None                                # los números de párrafo pueden cambiar
        fin = posicion + agregados
        antes = len(self._errores)
        self._errores = [e for e in self._errores
                         if not (e.fin >= posicion and e.inicio <= fin and not e.vigente())]
        if self._activo is not None and self._activo not in self._errores:
            self._activo = None
        if len(self._errores) != antes:
            self._programar()
        if self.document().isEmpty():
            self.analisis_activo = False
            self._errores.clear()
            self._sucios.clear()
            self._programar()
            return
        if self.analisis_activo and self.revision_automatica:
            doc = self.document()
            limite = max(0, doc.characterCount() - 1)
            a = QTextCursor(doc)
            a.setPosition(min(posicion, limite))
            b = QTextCursor(doc)
            b.setPosition(min(fin, limite))
            self._sucios.append((a, b))
            self._t_sucios.start()

    def _emitir_sucios(self):
        numeros = set()
        for a, b in self._sucios:
            primero, ultimo = a.block().blockNumber(), b.block().blockNumber()
            if primero > ultimo:
                primero, ultimo = ultimo, primero
            numeros.update(range(primero, min(ultimo, primero + MAX_PARRAFOS_REVISION) + 1))
        self._sucios.clear()
        if numeros:
            self.parrafosEditados.emit(sorted(numeros))

    # ------------------------------------------------------------------
    # Ratón: tarjeta al pasar por encima, menú contextual
    # ------------------------------------------------------------------
    def _caracter_en(self, punto: QPoint) -> int:
        """Índice del carácter que está exactamente bajo el ratón (-1 si ninguno)."""
        punto_doc = QPointF(punto.x() + self.horizontalScrollBar().value(),
                            punto.y() + self.verticalScrollBar().value())
        pos = self.document().documentLayout().hitTest(punto_doc, Qt.HitTestAccuracy.ExactHit)
        if pos < 0:
            return -1
        cursor = QTextCursor(self.document())
        maximo = self.document().characterCount() - 1
        for i in (pos - 1, pos):
            if i < 0 or i >= maximo:
                continue
            cursor.setPosition(i)
            r1 = self.cursorRect(cursor)
            cursor.setPosition(i + 1)
            r2 = self.cursorRect(cursor)
            if r1.top() == r2.top() and r1.left() <= punto.x() <= r2.left() and r1.top() <= punto.y() <= r1.bottom():
                return i
        return -1

    def error_en(self, indice: int, incluir_amplios: bool = False) -> ErrorEditor | None:
        if indice < 0:
            return None
        mejor = None
        bloque = self.document().findBlock(indice).blockNumber()
        for e in self._por_bloque().get(bloque, ()):
            if e.h.categoria not in self._visibles or (e.h.amplio and not incluir_amplios):
                continue
            a, b = e.inicio, e.fin
            if a <= indice < b and (mejor is None or b - a < mejor.fin - mejor.inicio):
                mejor = e
        return mejor

    def mouseMoveEvent(self, evento):
        super().mouseMoveEvent(evento)
        if evento.buttons() != Qt.MouseButton.NoButton:
            return
        error = self.error_en(self._caracter_en(evento.position().toPoint()))
        if error is not self._candidato:
            self._candidato = error
            if error is None:
                self._t_hover.stop()
                self.salioDeError.emit()
            else:
                self._t_hover.start()
        cursor = Qt.CursorShape.PointingHandCursor if error else Qt.CursorShape.IBeamCursor
        if self.viewport().cursor().shape() != cursor:
            self.viewport().setCursor(cursor)

    def leaveEvent(self, evento):
        super().leaveEvent(evento)
        self._candidato = None
        self._t_hover.stop()
        self.salioDeError.emit()

    def _hover_cumplido(self):
        if self._candidato is not None and self._candidato in self._errores:
            self.mostrar_tarjeta(self._candidato, "hover")

    def mousePressEvent(self, evento):
        super().mousePressEvent(evento)
        if evento.button() == Qt.MouseButton.LeftButton:
            error = self.error_en(self._caracter_en(evento.position().toPoint()), incluir_amplios=True)
            if error is not None:
                self.mostrar_tarjeta(error, "clic")        # con clic, la tarjeta queda fija
            else:
                self.clicFuera.emit()

    def keyPressEvent(self, evento):
        tecla = evento.key()
        mods = evento.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        mayus = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        if tecla == Qt.Key.Key_Escape:
            self.cerrarTarjeta.emit()
            self._activo = None
            self._programar()
            return
        # Atajos atendidos aquí también (así funcionan aunque la ventana no tenga el foco del sistema)
        if ctrl and tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.accionPedida.emit("analizar")
            return
        if tecla == Qt.Key.Key_F8:
            self.accionPedida.emit("anterior" if mayus else "siguiente")
            return
        if ctrl and mayus and tecla == Qt.Key.Key_V:
            self.accionPedida.emit("pegar")
            return
        super().keyPressEvent(evento)

    def mostrar_tarjeta(self, error: ErrorEditor, modo: str):
        rect = self.rect_error(error)
        if rect is not None:
            self.pedirTarjeta.emit(error, rect, modo)

    def rect_error(self, error: ErrorEditor) -> QRect | None:
        """Rectángulo (en coordenadas de pantalla) del error, o None si no está a la vista."""
        cursor = QTextCursor(self.document())
        cursor.setPosition(error.inicio)
        r1 = self.cursorRect(cursor)
        cursor.setPosition(error.fin)
        r2 = self.cursorRect(cursor)
        if r2.top() == r1.top():
            rect = QRect(r1.topLeft(), QPoint(max(r2.left(), r1.left() + 8), r1.bottom()))
        else:
            rect = QRect(r1.topLeft(), QSize(24, r1.height()))
        if not self.viewport().rect().intersects(rect):
            return None
        return QRect(self.viewport().mapToGlobal(rect.topLeft()), rect.size())

    def contextMenuEvent(self, evento):
        menu = QMenu(self)
        p = tema.paleta()
        error = self.error_en(self._caracter_en(evento.pos()), incluir_amplios=True)
        if error is not None:
            cabecera = menu.addAction(f"{CATEGORIAS[error.h.categoria].nombre}: {error.h.texto[:40]}")
            cabecera.setEnabled(False)
            sugerencias = error.h.sugerencias[:6]
            for s in sugerencias:
                accion = menu.addAction(icono("auto_fix_high", p.primario_texto), texto_sugerencia(s))
                accion.triggered.connect(lambda _=False, e=error, t=s: self.reemplazar(e, t))
            if not sugerencias and not error.h.amplio:
                menu.addAction("Sin sugerencias").setEnabled(False)
            menu.addSeparator()
            menu.addAction(icono("visibility_off", p.texto_suave), "Ignorar", lambda e=error: self.ignorar(e))
            if error.h.categoria == "ortografia":
                menu.addAction(icono("block", p.texto_suave), "Añadir a palabras ignoradas",
                               lambda e=error: self.agregarIgnorada.emit(e))
            menu.addSeparator()
        seleccion = self.textCursor().hasSelection()
        editable = not self.isReadOnly()
        for texto, nombre, activo, funcion in (
                ("Deshacer", "undo", self.document().isUndoAvailable(), self.undo),
                ("Rehacer", "redo", self.document().isRedoAvailable(), self.redo)):
            menu.addAction(icono(nombre, p.texto_suave), texto, funcion).setEnabled(activo and editable)
        menu.addSeparator()
        menu.addAction("Cortar", self.cut).setEnabled(seleccion and editable)
        menu.addAction(icono("content_copy", p.texto_suave), "Copiar", self.copy).setEnabled(seleccion)
        menu.addAction(icono("content_paste", p.texto_suave), "Pegar", self.paste).setEnabled(self.canPaste())
        menu.addSeparator()
        menu.addAction("Seleccionar todo", self.selectAll)
        self.salioDeError.emit()
        menu.exec(evento.globalPos())

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def reemplazar(self, error: ErrorEditor, texto: str) -> bool:
        if error not in self._errores or not error.vigente():
            self.quitar_error(error)
            return False
        cursor = QTextCursor(error.cursor)
        cursor.beginEditBlock()
        cursor.insertText(texto)
        cursor.endEditBlock()
        self.quitar_error(error)
        return True

    def ir_a_error(self, error: ErrorEditor, abrir_tarjeta: bool = True):
        if error not in self._errores:
            return
        self._activo = error
        cursor = QTextCursor(self.document())
        cursor.setPosition(error.inicio)
        self.setTextCursor(cursor)
        rect = self.cursorRect(cursor)
        alto = self.viewport().height()
        if rect.top() < alto * 0.2 or rect.bottom() > alto * 0.75:
            barra = self.verticalScrollBar()
            barra.setValue(barra.value() + rect.center().y() - alto // 3)
        self._pintar_errores()
        self._t_avisar.start()
        self.errorActivo.emit(error)
        if abrir_tarjeta:
            QTimer.singleShot(0, lambda e=error: e in self._errores and self.mostrar_tarjeta(e, "navegacion"))

    def navegar(self, paso: int) -> ErrorEditor | None:
        """Va al error siguiente (paso=1) o anterior (paso=-1), dando la vuelta al final."""
        visibles = self.errores_visibles()
        if not visibles:
            return None
        if self._activo is not None and self._activo in visibles:
            error = visibles[(visibles.index(self._activo) + paso) % len(visibles)]
        else:
            ref = self.textCursor().position()
            if paso > 0:
                error = next((e for e in visibles if e.fin > ref), visibles[0])
            else:
                error = next((e for e in reversed(visibles) if e.inicio < ref), visibles[-1])
        self.ir_a_error(error)
        return error

    def posicion_de(self, error: ErrorEditor) -> tuple[int, int]:
        visibles = self.errores_visibles()
        try:
            return visibles.index(error) + 1, len(visibles)
        except ValueError:
            return 0, len(visibles)
