"""Íconos Material Symbols (Apache 2.0) en SVG, coloreados al vuelo y nítidos en cualquier DPI."""
import re
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QIconEngine, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..rutas import dir_datos, recurso

_RE_SVG = re.compile(r"<svg\b")


@lru_cache(maxsize=None)
def _svg(nombre: str) -> str:
    ruta = recurso("icons", f"{nombre}.svg")
    try:
        return ruta.read_text(encoding="utf-8")
    except OSError:
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -960 960 960"></svg>'


def svg_coloreado(nombre: str, color: str) -> bytes:
    return _RE_SVG.sub(f'<svg fill="{color}"', _svg(nombre), count=1).encode("utf-8")


class _MotorSVG(QIconEngine):
    """Dibuja el SVG al tamaño exacto que pide Qt (sin reescalar mapas de bits)."""

    def __init__(self, datos: bytes):
        super().__init__()
        self._datos = datos
        self._render = QSvgRenderer(QByteArray(datos))

    def paint(self, painter: QPainter, rect: QRect, mode: QIcon.Mode, state: QIcon.State):
        if mode == QIcon.Mode.Disabled:
            painter.setOpacity(0.38)
        self._render.render(painter, QRectF(rect))

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QPixmap:
        mapa = QPixmap(size)
        mapa.fill(Qt.GlobalColor.transparent)
        pintor = QPainter(mapa)
        self.paint(pintor, QRect(QPoint(0, 0), size), mode, state)
        pintor.end()
        return mapa

    def clone(self) -> QIconEngine:
        return _MotorSVG(self._datos)


@lru_cache(maxsize=512)
def icono(nombre: str, color: str) -> QIcon:
    return QIcon(_MotorSVG(svg_coloreado(nombre, color)))


def pixmap_punto(color: str, diametro: int = 10, escala: float = 2.0) -> QPixmap:
    """Círculo de color (identifica la categoría junto a su nombre)."""
    lado = int(diametro * escala)
    mapa = QPixmap(lado, lado)
    mapa.fill(Qt.GlobalColor.transparent)
    p = QPainter(mapa)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawEllipse(0, 0, lado, lado)
    p.end()
    mapa.setDevicePixelRatio(escala)
    return mapa


def ruta_para_qss(nombre: str, color: str) -> str:
    """Los QSS solo aceptan archivos para flechas y marcas: se guardan coloreados en la carpeta de datos."""
    carpeta = dir_datos() / "cache" / "qss"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta: Path = carpeta / f"{nombre}_{color.lstrip('#')}.svg"
    if not ruta.exists():
        ruta.write_bytes(svg_coloreado(nombre, color))
    return ruta.as_posix()
