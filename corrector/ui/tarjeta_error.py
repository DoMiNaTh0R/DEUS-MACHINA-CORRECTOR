"""Tarjeta flotante con el error bajo el ratón: explicación, sugerencias y acciones."""
from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..modelos import CATEGORIAS
from . import tema
from .editor import ErrorEditor, texto_sugerencia
from .iconos import pixmap_punto
from .widgets import FlowLayout, boton, boton_icono, etiqueta, separador

ANCHO_MAX = 420
SOMBRA = 12


class TarjetaError(QWidget):
    elegirSugerencia = Signal(object, str)
    ignorar = Signal(object)
    agregarIgnorada = Signal(object)
    navegar = Signal(int)

    def __init__(self, parent=None):
        # Ventana auxiliar de la principal (queda sobre ella, no sobre otros programas) que
        # nunca se activa: hacer clic en ella no le quita el foco al editor ni hace creer a
        # Windows que la app pasó a segundo plano (eso la escondía de golpe).
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.NoDropShadowWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.error: ErrorEditor | None = None
        self.desde_navegacion = False
        # Fija (clic en la palabra o en la tarjeta): no se cierra al sacar el ratón ni al hacer
        # clic en otra parte del texto; solo con la ✕, Esc, una acción o un clic en otro error
        self.fijada = False
        self.pausada = False             # fija pero escondida: su palabra salió de la vista

        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(SOMBRA, SOMBRA - 4, SOMBRA, SOMBRA + 4)
        self.marco = QFrame()
        self.marco.setObjectName("tarjetaError")
        exterior.addWidget(self.marco)

        capa = QVBoxLayout(self.marco)
        capa.setContentsMargins(tema.ESP_MD, tema.ESP_SM + 4, tema.ESP_SM + 4, tema.ESP_SM + 4)
        capa.setSpacing(tema.ESP_SM)

        cabecera = QHBoxLayout()
        cabecera.setSpacing(tema.ESP_SM)
        self.punto = QLabel()
        self.categoria = etiqueta("", "etiqueta")
        self.cerrar = boton_icono("close", "Cerrar (Esc)", 18)
        self.cerrar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cerrar.clicked.connect(self.ocultar)
        cabecera.addWidget(self.punto)
        cabecera.addWidget(self.categoria)
        cabecera.addStretch()
        cabecera.addWidget(self.cerrar)
        capa.addLayout(cabecera)

        self.texto = QLabel()
        self.texto.setObjectName("textoError")
        self.texto.setTextFormat(Qt.TextFormat.PlainText)
        self.mensaje = QLabel()
        self.mensaje.setObjectName("mensajeError")
        self.mensaje.setWordWrap(True)
        self.mensaje.setTextFormat(Qt.TextFormat.PlainText)
        self.regla = etiqueta("", "mini", ajuste=True)
        capa.addWidget(self.texto)
        capa.addWidget(self.mensaje)
        capa.addWidget(self.regla)

        self.caja_sugerencias = QWidget()
        self.flujo = FlowLayout(self.caja_sugerencias, tema.ESP_SM - 2)
        self.sin_sugerencias = etiqueta("Sin sugerencias automáticas: corrígelo a mano o ignóralo.", "mini", True)
        capa.addWidget(self.caja_sugerencias)
        capa.addWidget(self.sin_sugerencias)

        capa.addSpacing(2)
        capa.addWidget(separador())
        acciones = QHBoxLayout()
        acciones.setSpacing(tema.ESP_XS)
        self.b_ignorar = boton("Ignorar", "visibility_off", "fantasma", "No marcar este error en esta sesión")
        self.b_agregar = boton("Añadir a ignoradas", "block", "fantasma",
                               "Guardar la palabra en tu lista de ignoradas: nunca se volverá a marcar")
        self.b_anterior = boton_icono("chevron_left", "Error anterior (Mayús+F8)", 20)
        self.b_siguiente = boton_icono("chevron_right", "Error siguiente (F8)", 20)
        self.posicion = etiqueta("", "mini")
        for b in (self.b_ignorar, self.b_agregar, self.b_anterior, self.b_siguiente):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.b_ignorar.clicked.connect(lambda: self.error and self.ignorar.emit(self.error))
        self.b_agregar.clicked.connect(lambda: self.error and self.agregarIgnorada.emit(self.error))
        self.b_anterior.clicked.connect(lambda: self.navegar.emit(-1))
        self.b_siguiente.clicked.connect(lambda: self.navegar.emit(1))
        acciones.addWidget(self.b_ignorar)
        acciones.addWidget(self.b_agregar)
        acciones.addStretch()
        acciones.addWidget(self.posicion)
        acciones.addWidget(self.b_anterior)
        acciones.addWidget(self.b_siguiente)
        capa.addLayout(acciones)

        # Margen para llevar el ratón de la palabra a la tarjeta sin que se cierre
        self._t_ocultar = QTimer(self, singleShot=True, interval=650, timeout=self._quizas_ocultar)

    # ------------------------------------------------------------------
    def mostrar(self, error: ErrorEditor, rect_global: QRect, modo: str,
                sugerencias: list[str], posicion: tuple[int, int]):
        """modo: «hover» (se va al sacar el ratón), «clic» o «navegacion» (quedan fijas)."""
        self._t_ocultar.stop()
        self.error = error
        self.desde_navegacion = modo == "navegacion"
        self.pausada = False
        self._poner_fijada(modo in ("clic", "navegacion"))
        p = tema.paleta()
        cat = CATEGORIAS[error.h.categoria]
        self.punto.setPixmap(pixmap_punto(cat.color(p.oscuro), 10))
        self.categoria.setText(cat.nombre.upper())

        texto = error.h.texto.replace(" ", " ")
        if error.h.amplio:
            texto = texto[:70] + ("…" if len(texto) > 70 else "")
        elif not texto.strip():
            texto = "(espacios)"
        self.texto.setText(f"«{texto}»")
        self.mensaje.setText(error.h.mensaje or cat.descripcion)
        detalle = error.h.descripcion if error.h.descripcion and error.h.descripcion not in error.h.mensaje else ""
        self.regla.setText(detalle)
        self.regla.setVisible(bool(detalle))

        while self.flujo.count():
            item = self.flujo.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for s in sugerencias[:6]:
            b = QPushButton(texto_sugerencia(s))
            b.setProperty("clase", "sugerencia")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setToolTip(f"Reemplazar por «{s}»" if s.strip() else "Aplicar la corrección")
            b.clicked.connect(lambda _=False, t=s: self.error and self.elegirSugerencia.emit(self.error, t))
            self.flujo.addWidget(b)
        self.caja_sugerencias.setVisible(bool(sugerencias))
        self.sin_sugerencias.setVisible(not sugerencias and not error.h.amplio)
        self.b_agregar.setVisible(error.h.categoria == "ortografia" and not error.h.amplio)
        actual, total = posicion
        self.posicion.setText(f"{actual} de {total}" if actual else "")

        self.marco.setMaximumWidth(ANCHO_MAX)
        self.mensaje.setMaximumWidth(ANCHO_MAX - 2 * tema.ESP_MD)
        self.adjustSize()
        self._colocar(rect_global)
        self.show()
        self.raise_()

    def _colocar(self, rect: QRect):
        pantalla = QGuiApplication.screenAt(rect.center()) or QGuiApplication.primaryScreen()
        area = pantalla.availableGeometry()
        tam = self.sizeHint().expandedTo(self.size())
        x = rect.left() - SOMBRA
        y = rect.bottom() + 2
        if y + tam.height() > area.bottom():                 # no cabe abajo: se muestra arriba
            y = rect.top() - tam.height() + 2
        x = max(area.left(), min(x, area.right() - tam.width()))
        y = max(area.top(), y)
        self.move(QPoint(x, y))

    def reubicar(self, rect_global: QRect):
        """Sigue a la palabra al desplazar el texto o mover la ventana."""
        self._colocar(rect_global)

    def ocultar(self):
        self._t_ocultar.stop()
        self.hide()
        self.error = None
        self.pausada = False
        self._poner_fijada(False)

    def pausar(self):
        """Se esconde sin olvidar el error (su palabra salió de la vista al desplazar el texto)."""
        self._t_ocultar.stop()
        self.pausada = True
        self.hide()

    @property
    def modo(self) -> str:
        return "navegacion" if self.desde_navegacion else ("clic" if self.fijada else "hover")

    @property
    def abierta(self) -> bool:
        """Visible, o fija y esperando a que su palabra vuelva a la vista."""
        return self.error is not None and (self.isVisible() or self.pausada)

    def _poner_fijada(self, valor: bool):
        if self.fijada == valor and self.marco.property("fijada") == valor:
            return
        self.fijada = valor
        self.marco.setProperty("fijada", valor)
        self.marco.style().unpolish(self.marco)
        self.marco.style().polish(self.marco)

    def salida_editor(self):
        """El ratón dejó el error: se oculta tras una pausa (si no entró en la tarjeta ni está fija)."""
        if self.isVisible() and not self.fijada:
            self._t_ocultar.start()

    def _quizas_ocultar(self):
        if not self.fijada and not self.geometry().contains(QCursor.pos()):
            self.ocultar()

    def enterEvent(self, evento):
        self._t_ocultar.stop()
        super().enterEvent(evento)

    def leaveEvent(self, evento):
        if not self.fijada:
            self._t_ocultar.start()
        super().leaveEvent(evento)

    def mousePressEvent(self, evento):
        """Un clic en la tarjeta (fuera de sus botones) la deja fija."""
        self._t_ocultar.stop()
        self._poner_fijada(True)
        super().mousePressEvent(evento)

    def paintEvent(self, _evento):
        """Sombra suave de nivel 2 dibujada a mano (nítida en cualquier escala de pantalla)."""
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(Qt.PenStyle.NoPen)
        caja = QRectF(self.marco.geometry())
        oscuro = tema.paleta().oscuro
        for i in range(SOMBRA, 0, -2):
            alfa = (0.10 if oscuro else 0.06) * (1 - i / SOMBRA) ** 1.6
            pintor.setBrush(QColor(0, 0, 0, int(255 * alfa)))
            pintor.drawRoundedRect(caja.adjusted(-i, -i + 4, i, i + 4), 8 + i, 8 + i)
        pintor.end()
