"""Lista de errores (modelo + delegado dibujado a mano: fluida aunque haya miles)."""
from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QListView, QStyle, QStyledItemDelegate,
                             QVBoxLayout, QWidget)

from ..modelos import CATEGORIAS
from . import tema
from .editor import ErrorEditor, texto_sugerencia
from .widgets import boton, boton_icono, etiqueta

ALTO_FILA = 76


class ModeloErrores(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self._errores: list[ErrorEditor] = []

    def establecer(self, errores: list[ErrorEditor]):
        self.beginResetModel()
        self._errores = errores
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._errores)

    def data(self, indice, rol=Qt.ItemDataRole.DisplayRole):
        if not indice.isValid():
            return None
        error = self._errores[indice.row()]
        if rol == Qt.ItemDataRole.UserRole:
            return error
        if rol == Qt.ItemDataRole.ToolTipRole:
            return error.h.mensaje
        if rol == Qt.ItemDataRole.DisplayRole:
            return error.h.texto
        return None

    def fila_de(self, error) -> int:
        try:
            return self._errores.index(error)
        except ValueError:
            return -1


class DelegadoError(QStyledItemDelegate):
    def sizeHint(self, opcion, indice):
        # La lista estira cada fila a su ancho. Pedir aquí el ancho actual dejaba una barra horizontal de más
        # cuando la primera lista larga hacía aparecer la vertical
        return QSize(1, ALTO_FILA)

    def paint(self, pintor: QPainter, opcion, indice):
        error: ErrorEditor = indice.data(Qt.ItemDataRole.UserRole)
        if error is None:
            return
        p = tema.paleta()
        cat = CATEGORIAS[error.h.categoria]
        r = opcion.rect.adjusted(tema.ESP_XS, 2, -tema.ESP_XS, -2)
        pintor.save()
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)

        seleccionada = bool(opcion.state & QStyle.StateFlag.State_Selected)
        encima = bool(opcion.state & QStyle.StateFlag.State_MouseOver)
        if seleccionada or encima:
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(QColor(p.primario_suave if seleccionada else p.superficie_alta))
            pintor.drawRoundedRect(QRectF(r), tema.RADIO_MD, tema.RADIO_MD)

        # Barra de color de la categoría (la identidad también va escrita en texto)
        barra = QRectF(r.left() + tema.ESP_SM, r.top() + tema.ESP_SM + 2, 4, r.height() - 2 * tema.ESP_SM - 4)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(QColor(cat.color(p.oscuro)))
        pintor.drawRoundedRect(barra, 2, 2)

        x = int(barra.right()) + tema.ESP_SM + 4
        ancho = r.right() - x - tema.ESP_SM
        base = QFont(opcion.font)

        # Línea 1: categoría
        f1 = QFont(base)
        f1.setPixelSize(tema.TIPO_ETIQUETA_SM[0])
        f1.setWeight(QFont.Weight.DemiBold)
        pintor.setFont(f1)
        pintor.setPen(QColor(p.texto_suave))
        m1 = QFontMetrics(f1)
        y = r.top() + tema.ESP_SM + 2
        pintor.drawText(QRect(x, y, ancho, m1.height()), Qt.AlignmentFlag.AlignLeft, cat.nombre.upper())
        y += m1.height() + 2

        # Línea 2: «texto» → sugerencia
        f2 = QFont(base)
        f2.setPixelSize(tema.TIPO_CUERPO_MD[0])
        f2.setWeight(QFont.Weight.DemiBold)
        m2 = QFontMetrics(f2)
        texto = error.h.texto.replace(" ", " ")
        if error.h.amplio:
            principal = f"«{texto[:48]}…»" if len(texto) > 48 else f"«{texto}»"
        else:
            principal = f"«{texto if texto.strip() else '␣'}»"
            if error.h.sugerencias:
                principal += f"  →  {texto_sugerencia(error.h.sugerencias[0])}"
        pintor.setFont(f2)
        pintor.setPen(QColor(p.texto))
        pintor.drawText(QRect(x, y, ancho, m2.height()), Qt.AlignmentFlag.AlignLeft,
                        m2.elidedText(principal, Qt.TextElideMode.ElideRight, ancho))
        y += m2.height() + 2

        # Línea 3: explicación
        f3 = QFont(base)
        f3.setPixelSize(tema.TIPO_CUERPO_SM[0] - 1)
        m3 = QFontMetrics(f3)
        pintor.setFont(f3)
        pintor.setPen(QColor(p.texto_suave))
        mensaje = " ".join((error.h.mensaje or cat.descripcion).split())
        pintor.drawText(QRect(x, y, ancho, m3.height()), Qt.AlignmentFlag.AlignLeft,
                        m3.elidedText(mensaje, Qt.TextElideMode.ElideRight, ancho))
        pintor.restore()


class PanelErrores(QWidget):
    errorElegido = Signal(object)
    navegar = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, tema.ESP_SM, 0, 0)
        capa.setSpacing(tema.ESP_SM)

        self.b_uno_por_uno = boton("Corregir uno por uno", "auto_fix_high", None,
                                   "Recorre los errores en orden y muestra sus sugerencias (F8)")
        self.b_uno_por_uno.clicked.connect(lambda: self.navegar.emit(1))
        capa.addWidget(self.b_uno_por_uno)

        fila = QHBoxLayout()
        fila.setContentsMargins(tema.ESP_XS, 0, 0, 0)
        fila.setSpacing(tema.ESP_XS)
        self.resumen = etiqueta("Sin analizar", "suave")
        self.b_anterior = boton_icono("chevron_left", "Error anterior (Mayús+F8)")
        self.b_siguiente = boton_icono("chevron_right", "Error siguiente (F8)")
        self.b_anterior.clicked.connect(lambda: self.navegar.emit(-1))
        self.b_siguiente.clicked.connect(lambda: self.navegar.emit(1))
        fila.addWidget(self.resumen, 1)
        fila.addWidget(self.b_anterior)
        fila.addWidget(self.b_siguiente)
        capa.addLayout(fila)

        self.modelo = ModeloErrores()
        self.lista = QListView()
        self.lista.setObjectName("listaErrores")
        self.lista.setModel(self.modelo)
        self.lista.setItemDelegate(DelegadoError(self.lista))
        self.lista.setUniformItemSizes(True)
        self.lista.setMouseTracking(True)
        self.lista.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.lista.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lista.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.lista.clicked.connect(lambda i: self.errorElegido.emit(i.data(Qt.ItemDataRole.UserRole)))
        capa.addWidget(self.lista, 1)

        self.vacio = etiqueta("", "suave", ajuste=True)
        self.vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vacio.setContentsMargins(tema.ESP_LG, tema.ESP_XL, tema.ESP_LG, tema.ESP_XL)
        capa.addWidget(self.vacio)
        self.establecer([], analizado=False)

    def establecer(self, errores: list[ErrorEditor], analizado: bool):
        self.modelo.establecer(errores)
        n = len(errores)
        hay = n > 0
        self.lista.setVisible(hay)
        self.vacio.setVisible(not hay)
        for b in (self.b_anterior, self.b_siguiente, self.b_uno_por_uno):
            b.setEnabled(hay)
        if not analizado:
            self.resumen.setText("Sin analizar")
            self.vacio.setText("Pega tu texto y pulsa «Analizar».\nLos errores aparecerán aquí para "
                               "corregirlos uno por uno.")
        elif hay:
            self.resumen.setText(f"{n} {'error' if n == 1 else 'errores'}")
        else:
            self.resumen.setText("Sin errores")
            self.vacio.setText("No se encontraron errores en las categorías visibles. ✓")

    def seleccionar(self, error):
        fila = self.modelo.fila_de(error) if error is not None else -1
        if fila >= 0:
            indice = self.modelo.index(fila)
            self.lista.setCurrentIndex(indice)
            self.lista.scrollTo(indice, QAbstractItemView.ScrollHint.EnsureVisible)
        else:
            self.lista.clearSelection()

    def refrescar(self):
        self.lista.viewport().update()
