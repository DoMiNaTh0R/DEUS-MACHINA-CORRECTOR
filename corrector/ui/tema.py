"""
Sistema de diseño: tokens (color, tipografía, espaciado, radios) y hojas de estilo
completas para el tema claro y el oscuro.
"""
import ctypes
import logging
from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QFontDatabase, QGuiApplication

from ..rutas import recurso
from .iconos import ruta_para_qss

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# TOKENS
# --------------------------------------------------------------------------
FUENTE_TITULOS = "Hanken Grotesk"
FUENTE_TEXTO = "Inter"

# (tamaño px, peso)
TIPO_TITULO_LG = (24, 600)
TIPO_TITULO_MD = (20, 600)
TIPO_TITULO_SM = (16, 600)
TIPO_CUERPO_LG = (15, 400)
TIPO_CUERPO_MD = (14, 400)
TIPO_CUERPO_SM = (13, 400)
TIPO_ETIQUETA_MD = (12, 600)
TIPO_ETIQUETA_SM = (11, 500)
TIPO_DATO = (22, 600)

# Rejilla de 4 px
ESP_XS, ESP_SM, ESP_MD, ESP_LG, ESP_XL = 4, 8, 16, 24, 32
RADIO_SM, RADIO, RADIO_MD, RADIO_LG, RADIO_XL = 2, 4, 6, 8, 12

ANCHO_BARRA_LATERAL = 232
ALTO_BOTON = 36
ALTO_CHIP = 28


@dataclass(frozen=True)
class Paleta:
    oscuro: bool
    fondo: str
    superficie: str
    superficie_baja: str
    superficie_media: str
    superficie_alta: str
    borde: str
    borde_fuerte: str
    texto: str
    texto_suave: str
    texto_tenue: str
    primario: str
    sobre_primario: str
    primario_hover: str
    primario_suave: str
    primario_texto: str
    peligro: str
    peligro_suave: str
    exito: str
    exito_suave: str
    aviso: str
    aviso_suave: str
    tooltip_fondo: str
    tooltip_texto: str
    seleccion: str
    # Medidor de legibilidad: acento -> aviso -> crítico
    medidor_bien: str
    medidor_aviso: str
    medidor_mal: str


CLARO = Paleta(
    oscuro=False,
    fondo="#faf9ff", superficie="#ffffff", superficie_baja="#f1f3ff", superficie_media="#e9edff",
    superficie_alta="#e1e8ff", borde="#c3c6d6", borde_fuerte="#737685",
    texto="#051a3e", texto_suave="#434654", texto_tenue="#8d90a0",
    primario="#003d9b", sobre_primario="#ffffff", primario_hover="#0052cc",
    primario_suave="#dae2ff", primario_texto="#003d9b",
    peligro="#ba1a1a", peligro_suave="#ffdad6", exito="#1e7d4a", exito_suave="#d1fae5",
    aviso="#b45309", aviso_suave="#fef3c7",
    tooltip_fondo="#1d3054", tooltip_texto="#edf0ff", seleccion="#b2c5ff",
    medidor_bien="#2a78d6", medidor_aviso="#fab219", medidor_mal="#d03b3b",
)

OSCURO = Paleta(
    oscuro=True,
    fondo="#0b121f", superficie="#161c27", superficie_baja="#1a2230", superficie_media="#1e2738",
    superficie_alta="#252d3d", borde="#2c3547", borde_fuerte="#3d4560",
    texto="#edf0ff", texto_suave="#9ca3b8", texto_tenue="#6b7287",
    primario="#b2c5ff", sobre_primario="#002a78", primario_hover="#cbd7ff",
    primario_suave="#1f3160", primario_texto="#cbd7ff",
    peligro="#ffb4ab", peligro_suave="#5c1d18", exito="#6ee7a8", exito_suave="#12372a",
    aviso="#fcd34d", aviso_suave="#3a2d0b",
    tooltip_fondo="#edf0ff", tooltip_texto="#1d3054", seleccion="#2f4a8a",
    medidor_bien="#3987e5", medidor_aviso="#fab219", medidor_mal="#d03b3b",
)


_paleta_activa = CLARO


def paleta() -> Paleta:
    """Paleta en uso (para los widgets que se dibujan a mano)."""
    return _paleta_activa


def cargar_fuentes():
    """Registra Inter y Hanken Grotesk; si fallan se usa Segoe UI."""
    global FUENTE_TEXTO, FUENTE_TITULOS
    for archivo, destino in (("Inter.ttf", "texto"), ("HankenGrotesk.ttf", "titulos")):
        fid = QFontDatabase.addApplicationFont(str(recurso("fonts", archivo)))
        familias = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        familia = familias[0] if familias else "Segoe UI"
        if destino == "texto":
            FUENTE_TEXTO = familia
        else:
            FUENTE_TITULOS = familia
    log.info("Fuentes: texto=%s, títulos=%s", FUENTE_TEXTO, FUENTE_TITULOS)


# --------------------------------------------------------------------------
# HOJA DE ESTILO (una completa por tema)
# --------------------------------------------------------------------------
def construir_qss(p: Paleta, tam_editor: int) -> str:
    flecha_abajo = ruta_para_qss("keyboard_arrow_down", p.texto_suave)
    flecha_arriba = ruta_para_qss("keyboard_arrow_up", p.texto_suave)
    palomita = ruta_para_qss("check", p.sobre_primario)
    return f"""
/* ─── Base ─────────────────────────────────────────── */
QWidget {{
    font-family: '{FUENTE_TEXTO}';
    font-size: {TIPO_CUERPO_MD[0]}px;
    color: {p.texto};
}}
QMainWindow, QDialog, QStackedWidget#paginas, QWidget#pagina {{
    background-color: {p.fondo};
}}
QScrollArea, QScrollArea > QWidget > QWidget#contenidoScroll {{
    background: transparent;
    border: none;
}}

/* ─── Barra lateral ────────────────────────────────── */
QFrame#barraLateral {{
    background-color: {p.superficie_baja};
    border: none;
    border-right: 1px solid {p.borde};
}}
QLabel#marcaTitulo {{
    font-family: '{FUENTE_TITULOS}';
    font-size: {TIPO_TITULO_SM[0]}px;
    font-weight: {TIPO_TITULO_SM[1]};
    color: {p.texto};
}}
QLabel#marcaSub {{
    font-size: {TIPO_ETIQUETA_SM[0]}px;
    font-weight: {TIPO_ETIQUETA_SM[1]};
    color: {p.texto_suave};
}}
QPushButton[nav="true"] {{
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 0px;
    padding: {ESP_SM}px {ESP_MD}px {ESP_SM}px {ESP_MD - 3}px;
    text-align: left;
    color: {p.texto_suave};
    font-size: {TIPO_CUERPO_MD[0]}px;
    font-weight: 500;
    min-height: 40px;
}}
QPushButton[nav="true"]:hover {{
    background-color: {p.superficie_alta};
    color: {p.texto};
}}
QPushButton[nav="true"]:checked {{
    background-color: {p.primario_suave};
    color: {p.primario_texto};
    border-left: 3px solid {p.primario};
    font-weight: 600;
}}
QPushButton[nav="true"]:focus {{
    outline: none;
}}
QLabel#estadoMotor {{
    font-size: {TIPO_ETIQUETA_SM[0]}px;
    color: {p.texto_suave};
}}

/* ─── Tipografía ───────────────────────────────────── */
QLabel[clase="titulo-lg"] {{
    font-family: '{FUENTE_TITULOS}';
    font-size: {TIPO_TITULO_LG[0]}px;
    font-weight: {TIPO_TITULO_LG[1]};
}}
QLabel[clase="titulo-md"] {{
    font-family: '{FUENTE_TITULOS}';
    font-size: {TIPO_TITULO_MD[0]}px;
    font-weight: {TIPO_TITULO_MD[1]};
}}
QLabel[clase="titulo-sm"] {{
    font-family: '{FUENTE_TITULOS}';
    font-size: {TIPO_TITULO_SM[0]}px;
    font-weight: {TIPO_TITULO_SM[1]};
}}
QLabel[clase="etiqueta"] {{
    font-size: {TIPO_ETIQUETA_MD[0]}px;
    font-weight: {TIPO_ETIQUETA_MD[1]};
    color: {p.texto_suave};
}}
QLabel[clase="suave"] {{
    color: {p.texto_suave};
}}
QLabel[clase="mini"] {{
    font-size: {TIPO_ETIQUETA_SM[0]}px;
    color: {p.texto_suave};
}}
QLabel[clase="dato"] {{
    font-size: {TIPO_DATO[0]}px;
    font-weight: {TIPO_DATO[1]};
    color: {p.texto};
}}
QLabel[clase="enlace"] {{
    color: {p.primario_texto};
}}
QLabel[clase="aviso"] {{
    background-color: {p.aviso_suave};
    color: {p.aviso};
    border-radius: {RADIO_MD}px;
    padding: {ESP_SM}px {ESP_MD}px;
}}

/* ─── Tarjetas ─────────────────────────────────────── */
QFrame[tarjeta="true"] {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: {RADIO_LG}px;
}}
QFrame[tarjeta="true"] QLabel {{
    background: transparent;
}}
QFrame[separador="true"] {{
    background-color: {p.borde};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

/* ─── Botones ──────────────────────────────────────── */
QPushButton {{
    font-size: {TIPO_ETIQUETA_MD[0] + 1}px;
    font-weight: {TIPO_ETIQUETA_MD[1]};
    padding: 0px {ESP_MD}px;
    min-height: {ALTO_BOTON - 2}px;
    border-radius: {RADIO}px;
    border: 1px solid {p.borde};
    background-color: {p.superficie};
    color: {p.texto};
}}
QPushButton:hover {{
    background-color: {p.superficie_baja};
    border-color: {p.borde_fuerte};
}}
QPushButton:pressed {{
    background-color: {p.superficie_media};
}}
QPushButton:focus {{
    border: 1px solid {p.primario};
}}
QPushButton:disabled {{
    color: {p.texto_tenue};
    border-color: {p.borde};
    background-color: {p.superficie_baja};
}}
QPushButton[clase="primario"] {{
    background-color: {p.primario};
    color: {p.sobre_primario};
    border: 1px solid {p.primario};
}}
QPushButton[clase="primario"]:hover {{
    background-color: {p.primario_hover};
    border-color: {p.primario_hover};
}}
QPushButton[clase="primario"]:pressed {{
    background-color: {p.primario};
}}
QPushButton[clase="primario"]:disabled {{
    background-color: {p.borde};
    border-color: {p.borde};
    color: {p.superficie};
}}
QPushButton[clase="fantasma"] {{
    background: transparent;
    border: 1px solid transparent;
    color: {p.texto_suave};
    padding: 0px {ESP_SM + 2}px;
}}
QPushButton[clase="fantasma"]:hover {{
    background-color: {p.superficie_alta};
    color: {p.texto};
}}
QPushButton[clase="fantasma"]:pressed {{
    background-color: {p.superficie_media};
}}
QPushButton[clase="fantasma"]:disabled {{
    color: {p.texto_tenue};
    background: transparent;
}}
QPushButton[clase="peligro"] {{
    background-color: {p.superficie};
    color: {p.peligro};
    border: 1px solid {p.peligro};
}}
QPushButton[clase="peligro"]:hover {{
    background-color: {p.peligro_suave};
}}
QPushButton[clase="peligro"]:disabled {{
    color: {p.texto_tenue};
    border-color: {p.borde};
    background-color: {p.superficie_baja};
}}
QPushButton[clase="sugerencia"] {{
    background-color: {p.primario_suave};
    color: {p.primario_texto};
    border: 1px solid transparent;
    font-size: {TIPO_CUERPO_MD[0]}px;
    font-weight: 600;
    min-height: 28px;
    padding: 0px {ESP_MD - 4}px;
}}
QPushButton[clase="sugerencia"]:hover {{
    background-color: {p.primario};
    color: {p.sobre_primario};
}}
QPushButton[clase="chip"] {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: {ALTO_CHIP // 2}px;
    min-height: {ALTO_CHIP - 2}px;
    max-height: {ALTO_CHIP}px;
    padding: 0px {ESP_SM + 4}px 0px {ESP_SM + 2}px;
    font-size: {TIPO_ETIQUETA_MD[0]}px;
    font-weight: 600;
    color: {p.texto};
}}
QPushButton[clase="chip"]:hover {{
    border-color: {p.borde_fuerte};
    background-color: {p.superficie_baja};
}}
QPushButton[clase="chip"]:!checked {{
    color: {p.texto_tenue};
    background-color: transparent;
    border-style: dashed;
}}
QToolButton[clase="icono"] {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: {RADIO}px;
    padding: {ESP_XS + 2}px;
}}
QToolButton[clase="icono"]:hover {{
    background-color: {p.superficie_alta};
}}
QToolButton[clase="icono"]:pressed {{
    background-color: {p.superficie_media};
}}
QToolButton[clase="icono"]:disabled {{
    background: transparent;
}}

/* ─── Campos ───────────────────────────────────────── */
QLineEdit, QSpinBox, QComboBox {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: {RADIO}px;
    padding: 0px {ESP_SM + 4}px;
    min-height: {ALTO_BOTON - 2}px;
    selection-background-color: {p.seleccion};
    selection-color: {p.texto};
}}
QLineEdit:hover, QSpinBox:hover, QComboBox:hover {{
    border-color: {p.borde_fuerte};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border: 1px solid {p.primario};
}}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{
    background-color: {p.superficie_baja};
    color: {p.texto_tenue};
}}
QComboBox::drop-down {{
    border: none;
    width: {ESP_LG + 4}px;
}}
QComboBox::down-arrow {{
    image: url("{flecha_abajo}");
    width: 18px;
    height: 18px;
}}
QComboBox QAbstractItemView {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: {RADIO_LG}px;
    padding: {ESP_XS}px;
    outline: none;
    selection-background-color: {p.primario_suave};
    selection-color: {p.primario_texto};
}}
QComboBox QAbstractItemView::item {{
    min-height: 32px;
    padding: 0px {ESP_SM}px;
    border-radius: {RADIO}px;
}}
QSpinBox {{
    padding-right: 24px;
}}
QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border;
    width: 22px;
    border: none;
    background: transparent;
}}
QSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-arrow {{ image: url("{flecha_arriba}"); width: 16px; height: 16px; }}
QSpinBox::down-arrow {{ image: url("{flecha_abajo}"); width: 16px; height: 16px; }}

/* ─── Editor ───────────────────────────────────────── */
QFrame#marcoEditor {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: {RADIO_LG}px;
}}
QTextEdit#editor {{
    background-color: {p.superficie};
    border: none;
    border-radius: {RADIO_LG}px;
    font-family: '{FUENTE_TEXTO}';
    font-size: {tam_editor}px;
    color: {p.texto};
    selection-background-color: {p.seleccion};
    selection-color: {p.texto};
}}
QLabel#barraDatos {{
    color: {p.texto_suave};
    font-size: {TIPO_CUERPO_SM[0]}px;
    background: transparent;
}}

/* ─── Pestañas ─────────────────────────────────────── */
QTabWidget::pane {{
    border: none;
    background: transparent;
    top: 0px;
}}
QTabBar {{
    background: transparent;
}}
QTabBar::tab {{
    background: transparent;
    color: {p.texto_suave};
    padding: {ESP_SM}px {ESP_MD}px;
    margin-right: {ESP_XS}px;
    border: none;
    border-bottom: 2px solid transparent;
    font-size: {TIPO_ETIQUETA_MD[0] + 1}px;
    font-weight: 600;
    min-width: 72px;
}}
QTabBar::tab:selected {{
    color: {p.primario_texto};
    border-bottom: 2px solid {p.primario};
}}
QTabBar::tab:hover:!selected {{
    color: {p.texto};
    border-bottom: 2px solid {p.borde};
}}

/* ─── Listas y tablas ──────────────────────────────── */
QListView#listaErrores {{
    background: transparent;
    border: none;
    outline: none;
}}
QListWidget {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: {RADIO_LG}px;
    padding: {ESP_XS}px;
    outline: none;
}}
QListWidget::item {{
    min-height: 32px;
    padding: 0px {ESP_SM}px;
    border-radius: {RADIO}px;
    color: {p.texto};
}}
QListWidget::item:hover {{
    background-color: {p.superficie_baja};
}}
QListWidget::item:selected {{
    background-color: {p.primario_suave};
    color: {p.primario_texto};
}}
QListWidget::indicator {{
    width: 16px;
    height: 16px;
    border: 1.5px solid {p.borde_fuerte};
    border-radius: 4px;
    background-color: {p.superficie};
}}
QListWidget::indicator:hover {{
    border-color: {p.primario};
}}
QListWidget::indicator:checked {{
    border-color: {p.primario};
    background-color: {p.primario};
    image: url("{palomita}");
}}
QTableWidget {{
    background-color: {p.superficie};
    border: none;
    gridline-color: {p.borde};
    outline: none;
    font-size: {TIPO_CUERPO_SM[0]}px;
    selection-background-color: {p.primario_suave};
    selection-color: {p.texto};
}}
QTableWidget::item {{
    padding: 0px {ESP_SM}px;
    border-bottom: 1px solid {p.borde};
}}
QHeaderView::section {{
    background-color: {p.superficie_baja};
    color: {p.texto_suave};
    font-size: {TIPO_ETIQUETA_MD[0]}px;
    font-weight: {TIPO_ETIQUETA_MD[1]};
    padding: {ESP_SM}px;
    border: none;
    border-bottom: 1px solid {p.borde};
}}

/* ─── Barras de desplazamiento ─────────────────────── */
QScrollBar:vertical {{
    background: transparent;
    width: 12px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {p.borde};
    border-radius: 4px;
    min-height: 32px;
    margin: 0px 2px;
}}
QScrollBar::handle:vertical:hover {{
    background: {p.borde_fuerte};
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 12px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {p.borde};
    border-radius: 4px;
    min-width: 32px;
    margin: 2px 0px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {p.borde_fuerte};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0px;
    height: 0px;
}}
QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
}}

/* ─── Menús, avisos y progreso ─────────────────────── */
QMenu {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: {RADIO_LG}px;
    padding: {ESP_XS}px;
}}
QMenu::item {{
    padding: {ESP_SM}px {ESP_LG}px {ESP_SM}px {ESP_MD}px;
    border-radius: {RADIO}px;
    color: {p.texto};
}}
QMenu::item:selected {{
    background-color: {p.primario_suave};
    color: {p.primario_texto};
}}
QMenu::item:disabled {{
    color: {p.texto_tenue};
}}
QMenu::separator {{
    height: 1px;
    background: {p.borde};
    margin: {ESP_XS}px {ESP_SM}px;
}}
QToolTip {{
    background-color: {p.tooltip_fondo};
    color: {p.tooltip_texto};
    border: none;
    padding: {ESP_XS + 2}px {ESP_SM}px;
    font-size: {TIPO_CUERPO_SM[0] - 1}px;
}}
QProgressBar#progreso {{
    background: transparent;
    border: none;
    max-height: 3px;
    min-height: 3px;
}}
QProgressBar#progreso::chunk {{
    background-color: {p.primario};
    border-radius: 1px;
}}
QProgressBar[clase="barra"] {{
    background-color: {p.superficie_media};
    border: none;
    border-radius: 3px;
    max-height: 6px;
    min-height: 6px;
}}
QProgressBar[clase="barra"]::chunk {{
    background-color: {p.medidor_bien};
    border-radius: 3px;
}}
QProgressBar[clase="barra"][nivel="alto"]::chunk {{
    background-color: {p.medidor_aviso};
}}
QProgressBar[clase="barra"][nivel="critico"]::chunk {{
    background-color: {p.medidor_mal};
}}
QSplitter::handle {{
    background: transparent;
}}

/* ─── Tarjeta flotante de error y avisos ───────────── */
QFrame#tarjetaError, QFrame#toast {{
    background-color: {p.superficie};
    border: 1px solid {p.borde};
    border-radius: {RADIO_LG}px;
}}
QFrame#tarjetaError[fijada="true"] {{
    border: 1px solid {p.primario};
}}
QFrame#toast QLabel {{
    background: transparent;
}}
QLabel#textoError {{
    font-size: {TIPO_TITULO_SM[0]}px;
    font-weight: 600;
    background: transparent;
}}
QLabel#mensajeError {{
    color: {p.texto_suave};
    background: transparent;
}}
"""


class GestorTema(QObject):
    """Aplica el tema (sistema, claro u oscuro) y avisa a los widgets que dibujan a mano."""

    cambiado = Signal(object)   # Paleta

    def __init__(self, app, modo: str = "sistema", tam_editor: int = 15):
        super().__init__()
        self._app = app
        self._modo = modo
        self._tam_editor = tam_editor
        self.paleta = CLARO
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(lambda _esquema: self._modo == "sistema" and self.aplicar())

    def _sistema_oscuro(self) -> bool:
        try:
            return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        except AttributeError:
            return False

    def configurar(self, modo: str | None = None, tam_editor: int | None = None):
        if modo is not None:
            self._modo = modo
        if tam_editor is not None:
            self._tam_editor = tam_editor
        self.aplicar()

    def aplicar(self):
        global _paleta_activa
        oscuro = self._modo == "oscuro" or (self._modo == "sistema" and self._sistema_oscuro())
        self.paleta = _paleta_activa = OSCURO if oscuro else CLARO
        self._app.setStyleSheet(construir_qss(self.paleta, self._tam_editor))
        for ventana in self._app.topLevelWidgets():
            barra_de_titulo_oscura(ventana, oscuro)
        self.cambiado.emit(self.paleta)


def barra_de_titulo_oscura(ventana, oscuro: bool):
    """Windows 10/11: barra de título oscura (DWMWA_USE_IMMERSIVE_DARK_MODE)."""
    try:
        if not ventana.isWindow() or not ventana.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
            return
        valor = ctypes.c_int(1 if oscuro else 0)
        hwnd = int(ventana.winId())
        for atributo in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, atributo, ctypes.byref(valor),
                                                          ctypes.sizeof(valor)) == 0:
                break
    except Exception:
        pass
