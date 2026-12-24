"""Componentes reutilizables del sistema de diseño."""
import weakref

from PySide6.QtCore import (QEasingCurve, QPoint, QPropertyAnimation, QRect, QRectF, QSize, Qt,
                          QTimer, Property)
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel,
                             QLayout, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from . import tema
from .iconos import icono

# --------------------------------------------------------------------------
# Íconos que siguen al tema
# --------------------------------------------------------------------------
_con_icono: dict[int, tuple] = {}


def _color_rol(rol: str) -> str:
    p = tema.paleta()
    return {"suave": p.texto_suave, "texto": p.texto, "primario": p.primario_texto,
            "sobre_primario": p.sobre_primario, "peligro": p.peligro, "exito": p.exito}.get(rol, p.texto_suave)


def poner_icono(widget, nombre: str, rol: str = "suave", tam: int = 18):
    widget.setIcon(icono(nombre, _color_rol(rol)))
    if hasattr(widget, "setIconSize"):          # las QAction no tienen tamaño de ícono
        widget.setIconSize(QSize(tam, tam))
    clave = id(widget)
    _con_icono[clave] = (weakref.ref(widget, lambda _r, c=clave: _con_icono.pop(c, None)), nombre, rol)


def actualizar_iconos():
    for clave, (ref, nombre, rol) in list(_con_icono.items()):
        widget = ref()
        try:
            if widget is not None:
                widget.setIcon(icono(nombre, _color_rol(rol)))
                continue
        except RuntimeError:       # el objeto de Qt ya se destruyó
            pass
        _con_icono.pop(clave, None)


def aplicar_clase(widget: QWidget, clase: str):
    widget.setProperty("clase", clase)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


# --------------------------------------------------------------------------
# Fábricas
# --------------------------------------------------------------------------
def etiqueta(texto: str = "", clase: str | None = None, ajuste: bool = False) -> QLabel:
    lbl = QLabel(texto)
    if clase:
        lbl.setProperty("clase", clase)
    lbl.setWordWrap(ajuste)
    return lbl


def boton(texto: str, nombre_icono: str | None = None, clase: str | None = None,
          ayuda: str | None = None) -> QPushButton:
    btn = QPushButton(texto)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if clase:
        btn.setProperty("clase", clase)
    if nombre_icono:
        rol = "sobre_primario" if clase == "primario" else "peligro" if clase == "peligro" else "suave"
        poner_icono(btn, nombre_icono, rol)
    if ayuda:
        btn.setToolTip(ayuda)
    return btn


def boton_icono(nombre_icono: str, ayuda: str, tam: int = 20) -> QToolButton:
    btn = QToolButton()
    btn.setProperty("clase", "icono")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setToolTip(ayuda)
    btn.setAutoRaise(True)
    poner_icono(btn, nombre_icono, "suave", tam)
    return btn


class EtiquetaElidida(QLabel):
    """Texto de una línea que se recorta con «…» si no cabe (el completo queda en la ayuda)."""

    def __init__(self, texto: str = "", parent=None):
        super().__init__(parent)
        self._completo = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)
        self.setText(texto)

    def setText(self, texto: str):
        self._completo = texto
        self.setToolTip(texto)
        self._recortar()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._recortar()

    def _recortar(self):
        super().setText(self.fontMetrics().elidedText(self._completo, Qt.TextElideMode.ElideRight,
                                                      max(0, self.width())))


def separador() -> QFrame:
    linea = QFrame()
    linea.setProperty("separador", True)
    linea.setFixedHeight(1)
    return linea


class Tarjeta(QFrame):
    """Superficie de nivel 1: fondo blanco, borde de 1 px y radio de 8 px."""

    def __init__(self, parent=None, margen: int = tema.ESP_MD, espacio: int = tema.ESP_SM):
        super().__init__(parent)
        self.setProperty("tarjeta", True)
        self.capa = QVBoxLayout(self)
        self.capa.setContentsMargins(margen, margen, margen, margen)
        self.capa.setSpacing(espacio)


# --------------------------------------------------------------------------
# Interruptor (toggle)
# --------------------------------------------------------------------------
class Interruptor(QAbstractButton):
    def __init__(self, marcado: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(marcado)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(44, 28)
        self._pos = 1.0 if marcado else 0.0
        self._anim = QPropertyAnimation(self, b"posicion", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animar)

    def _animar(self, marcado: bool):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if marcado else 0.0)
        self._anim.start()

    def _get_pos(self) -> float:
        return self._pos

    def _set_pos(self, valor: float):
        self._pos = valor
        self.update()

    posicion = Property(float, _get_pos, _set_pos)

    def sizeHint(self) -> QSize:
        return QSize(44, 28)

    def paintEvent(self, _evento):
        p = tema.paleta()
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            pintor.setOpacity(0.45)
        pista = QRectF(4, 5, 36, 18)
        encendido = QColor(p.primario)
        apagado = QColor(p.borde_fuerte if p.oscuro else p.borde)
        color = QColor(
            int(apagado.red() + (encendido.red() - apagado.red()) * self._pos),
            int(apagado.green() + (encendido.green() - apagado.green()) * self._pos),
            int(apagado.blue() + (encendido.blue() - apagado.blue()) * self._pos))
        if self.hasFocus():
            pintor.setPen(QPen(QColor(p.primario), 2))
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.drawRoundedRect(pista.adjusted(-3, -3, 3, 3), 12, 12)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(color)
        pintor.drawRoundedRect(pista, 9, 9)
        x = pista.left() + 2 + (pista.width() - 18) * self._pos
        pintor.setBrush(QColor(p.sobre_primario if self.isChecked() and p.oscuro else "#ffffff"))
        pintor.drawEllipse(QRectF(x, pista.top() + 2, 14, 14))
        pintor.end()


# --------------------------------------------------------------------------
# Distribución en flujo (para las sugerencias)
# --------------------------------------------------------------------------
class FlowLayout(QLayout):
    def __init__(self, parent=None, espacio: int = tema.ESP_SM):
        super().__init__(parent)
        self._items = []
        self._espacio = espacio
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, ancho):
        return self._distribuir(QRect(0, 0, ancho, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._distribuir(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        tam = QSize()
        for item in self._items:
            tam = tam.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return tam + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _distribuir(self, rect, solo_medir):
        x, y, alto_fila = rect.x(), rect.y(), 0
        for item in self._items:
            tam = item.sizeHint()
            if x + tam.width() > rect.right() + 1 and alto_fila > 0:
                x = rect.x()
                y += alto_fila + self._espacio
                alto_fila = 0
            if not solo_medir:
                item.setGeometry(QRect(QPoint(x, y), tam))
            x += tam.width() + self._espacio
            alto_fila = max(alto_fila, tam.height())
        return y + alto_fila - rect.y()


# --------------------------------------------------------------------------
# Medidor y tarjetas de dato (estadísticas)
# --------------------------------------------------------------------------
class Medidor(QWidget):
    """Barra 0-100. El relleno indica el estado (acento, aviso, crítico) y la pista
    es un tono más claro del mismo color; siempre va junto a una etiqueta de texto."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._valor = 0.0
        self._color = "bien"
        self.setFixedHeight(8)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def establecer(self, valor: float, estado: str):
        self._valor = max(0.0, min(100.0, valor))
        self._color = estado
        self.update()

    def paintEvent(self, _evento):
        p = tema.paleta()
        color = QColor({"bien": p.medidor_bien, "aviso": p.medidor_aviso, "mal": p.medidor_mal}[self._color])
        pista = QColor(color)
        pista.setAlphaF(0.22)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(Qt.PenStyle.NoPen)
        r = QRectF(self.rect())
        pintor.setBrush(pista)
        pintor.drawRoundedRect(r, 4, 4)
        if self._valor > 0:
            relleno = QRectF(r.left(), r.top(), max(8.0, r.width() * self._valor / 100), r.height())
            pintor.setBrush(color)
            pintor.drawRoundedRect(relleno, 4, 4)
        pintor.end()


class TarjetaDato(QFrame):
    """Etiqueta + valor grande (+ detalle opcional)."""

    def __init__(self, titulo: str, detalle: str = "", parent=None):
        super().__init__(parent)
        self.setProperty("tarjeta", True)
        capa = QVBoxLayout(self)
        capa.setContentsMargins(tema.ESP_MD - 4, tema.ESP_SM + 4, tema.ESP_MD - 4, tema.ESP_SM + 4)
        capa.setSpacing(2)
        self.titulo = etiqueta(titulo, "etiqueta")
        self.valor = etiqueta("0", "dato")
        self.detalle = etiqueta(detalle, "mini")
        capa.addWidget(self.titulo)
        capa.addWidget(self.valor)
        capa.addWidget(self.detalle)
        # Después de meterla en la capa: un setVisible(True) sobre un widget sin padre lo abre
        # como ventana suelta (parpadeaba una ventanita por tarjeta al abrir la app)
        self.detalle.setVisible(bool(detalle))

    def establecer(self, valor: str, detalle: str | None = None, ayuda: str | None = None):
        self.valor.setText(valor)
        if detalle is not None:
            self.detalle.setText(detalle)
            self.detalle.setVisible(bool(detalle))
        if ayuda is not None:
            self.setToolTip(ayuda)


# --------------------------------------------------------------------------
# Aviso temporal
# --------------------------------------------------------------------------
class Toast(QFrame):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        capa = QHBoxLayout(self)
        capa.setContentsMargins(tema.ESP_MD, tema.ESP_SM + 2, tema.ESP_MD, tema.ESP_SM + 2)
        capa.setSpacing(tema.ESP_SM)
        self._icono = QLabel()
        self._texto = QLabel()
        capa.addWidget(self._icono)
        capa.addWidget(self._texto)
        self._efecto = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._efecto)
        self._anim = QPropertyAnimation(self._efecto, b"opacity", self)
        self._anim.setDuration(220)
        self._anim.finished.connect(self._fin_animacion)
        self._temporizador = QTimer(self, singleShot=True, timeout=self._ocultar)
        self.hide()

    def mostrar(self, texto: str, nombre_icono: str = "check_circle", rol: str = "exito", ms: int = 2600):
        self._icono.setPixmap(icono(nombre_icono, _color_rol(rol)).pixmap(QSize(18, 18)))
        self._texto.setText(texto)
        self.adjustSize()
        padre = self.parentWidget()
        self.move((padre.width() - self.width()) // 2, padre.height() - self.height() - tema.ESP_LG)
        opacidad_inicial = self._efecto.opacity() if self.isVisible() else 0.0
        self.raise_()
        self.show()
        self._anim.stop()
        self._anim.setStartValue(opacidad_inicial)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._temporizador.start(ms)

    def _ocultar(self):
        self._anim.stop()
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _fin_animacion(self):
        if self._efecto.opacity() < 0.01:
            self.hide()
