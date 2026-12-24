"""Página «Acerca de»: versión, autor, qué agrega la app a sus motores, privacidad y licencias."""
import json
import platform
import subprocess

from PySide6 import __version__ as VERSION_PYSIDE
from PySide6.QtCore import QRectF, QSize, Qt, QTimer, QUrl, qVersion
from PySide6.QtGui import QDesktopServices, QFont, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QScrollArea,
                             QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .. import APP_ANIO, APP_AUTOR, APP_AUTOR_NOMBRE, APP_LICENCIA, APP_REPO, APP_ROTULO, APP_VERSION
from ..rutas import dir_ejecutable, dir_motores, dir_recursos, recurso
from . import tema
from .comparacion import TarjetaComparacion
from .iconos import icono
from .pagina_ignoradas import abrir_carpeta
from .widgets import Tarjeta, boton, etiqueta


def _pixmap_circular(ruta, lado: int, escala: float = 2.0) -> QPixmap:
    origen = QPixmap(str(ruta))
    tam = int(lado * escala)
    resultado = QPixmap(tam, tam)
    resultado.fill(Qt.GlobalColor.transparent)
    if origen.isNull():
        return resultado
    origen = origen.scaled(tam, tam, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                           Qt.TransformationMode.SmoothTransformation)
    p = QPainter(resultado)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    trazo = QPainterPath()
    trazo.addEllipse(QRectF(0, 0, tam, tam))
    p.setClipPath(trazo)
    p.drawPixmap((tam - origen.width()) // 2, (tam - origen.height()) // 2, origen)
    p.end()
    resultado.setDevicePixelRatio(escala)
    return resultado


def _logo(lado: int) -> QPixmap:
    mapa = QPixmap(str(recurso("logo_512.png")))
    mapa = mapa.scaled(lado * 2, lado * 2, Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
    mapa.setDevicePixelRatio(2.0)
    return mapa


def _info_motores() -> dict:
    carpeta = dir_motores()
    try:
        return json.loads((carpeta / "motores.json").read_text(encoding="utf-8")) if carpeta else {}
    except (OSError, ValueError):
        return {}


class PaginaAcerca(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        contenido = QWidget()
        contenido.setObjectName("pagina")
        self.setWidget(contenido)
        capa = QVBoxLayout(contenido)
        capa.setContentsMargins(tema.ESP_LG, tema.ESP_LG - 4, tema.ESP_LG, tema.ESP_LG)
        capa.setSpacing(tema.ESP_MD)
        capa.addWidget(etiqueta("Acerca de", "titulo-lg"))

        # --- Presentación ---
        fila = QHBoxLayout()
        fila.setSpacing(tema.ESP_MD)
        # Logo, nombre, versión y descripción centrados en su tarjeta (como la del autor)
        heroe = Tarjeta(margen=tema.ESP_LG, espacio=tema.ESP_SM)
        heroe.capa.addStretch()
        logo = QLabel()
        logo.setPixmap(_logo(88))
        nombre_app = etiqueta(" ".join(APP_ROTULO), "titulo-lg")
        version = etiqueta(f"Versión {APP_VERSION}", "etiqueta")
        descripcion = etiqueta("Corrector de ortografía, gramática y estilo en español, con estadísticas del "
                               "texto. Pensado para pegar un texto, analizarlo y corregirlo error por error.",
                               "suave", True)
        for w in (logo, nombre_app, version):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            heroe.capa.addWidget(w, 0, Qt.AlignmentFlag.AlignHCenter)
        descripcion.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heroe.capa.addSpacing(tema.ESP_XS)
        heroe.capa.addWidget(descripcion)              # todo el ancho, con el texto centrado
        heroe.capa.addStretch()
        fila.addWidget(heroe, 3)

        autor = Tarjeta(margen=tema.ESP_LG, espacio=tema.ESP_SM)
        avatar = QLabel()
        avatar.setPixmap(_pixmap_circular(recurso("avatar_DoMiN.jpg"), 88))
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        autor.capa.addWidget(avatar)
        creado = etiqueta("Creado por", "etiqueta")
        creado.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nombre = etiqueta(APP_AUTOR, "titulo-md")
        nombre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        real = etiqueta(f"{APP_AUTOR_NOMBRE} · © {APP_ANIO}", "suave")
        real.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dibujo = etiqueta("Avatar sobre un dibujo de Nathan Brown (Room122)", "etiqueta", True)
        dibujo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w in (creado, nombre, real, dibujo):
            autor.capa.addWidget(w)
        fila.addWidget(autor, 1)
        capa.addLayout(fila)

        # --- Qué agrega la app a LanguageTool y Hunspell ---
        self.comparacion = TarjetaComparacion()
        capa.addWidget(self.comparacion)

        # --- Privacidad ---
        privacidad = Tarjeta(margen=tema.ESP_LG - 4, espacio=tema.ESP_SM)
        cab = QHBoxLayout()
        self._icono_privacidad = QLabel()
        cab.addWidget(self._icono_privacidad)
        cab.addWidget(etiqueta("100 % local y privado", "titulo-sm"))
        cab.addStretch()
        privacidad.capa.addLayout(cab)
        privacidad.capa.addWidget(etiqueta(
            "Todo el análisis ocurre en tu computadora y funciona sin internet. La app no envía tus textos "
            "a ningún servidor y no tiene telemetría ni cuentas. Solo se conecta para mirar, una vez por semana, si "
            "hay una versión nueva de la app (en GitHub) o de Hunspell (en GitHub y MSYS2); no descarga nada si no "
            "lo pides, y las dos búsquedas se pueden apagar en Ajustes. El motor "
            "gramatical (LanguageTool) corre como un programa local que solo acepta conexiones desde esta "
            "misma PC (127.0.0.1), y Java arranca con un proxy inexistente: aunque algo intentara salir a "
            "internet, la conexión fallaría. Los registros de la carpeta de datos solo anotan cuántos "
            "caracteres se revisaron, nunca el texto.", "suave", True))
        capa.addWidget(privacidad)

        # --- Motores y licencias ---
        motores = Tarjeta(margen=tema.ESP_LG - 4, espacio=tema.ESP_SM + 4)
        motores.capa.addWidget(etiqueta("Motores, modelos y licencias", "titulo-sm"))
        info = _info_motores()
        lt, java = info.get("languagetool", {}), info.get("java", {})
        hun, dic = info.get("hunspell", {}), info.get("diccionarios", {})
        lex = info.get("lexico", {})
        filas = [
            (f"LanguageTool {lt.get('version', '')}".strip(), "Gramática, puntuación, tipografía y estilo",
             "LGPL 2.1 o posterior"),
            (f"Hunspell {hun.get('version', '')}".strip(), "Ortografía instantánea",
             "MPL 1.1 / GPL 2 / LGPL 2.1 (a elegir)"),
            (f"Diccionarios RLA-ES {dic.get('version', '')}".strip(),
             f"Diccionarios del español ({len(dic.get('variantes', [])) or 23} variantes regionales)",
             "GPL 3 / LGPL 3 / MPL 1.1 (a elegir)"),
            (f"Léxico morfológico {lex.get('version', '')}".strip(),
             "Género, número y persona de cada palabra (concordancias); de spanish-pos-dict y english-pos-dict", "LGPL 2.1"),
            (f"OpenJDK {java.get('version', '')} ({java.get('proveedor', 'Java')})",
             "Ejecuta LanguageTool (versión mínima con jlink)", "GPL 2 con excepción de classpath"),
            (f"Qt {qVersion()} · PySide6 {VERSION_PYSIDE}", "Interfaz gráfica", "LGPL 3"),
            (f"Python {platform.python_version()}", "Lenguaje de la app", "PSF License"),
            ("Reglas de contexto y filtro de avisos", "Tildes, concordancia, verbos, comas y palabras que suenan "
             "igual, según la oración (propio de la app)", APP_LICENCIA),
            ("Revisión de estilo y estadísticas", "Redundancias, repeticiones, legibilidad (propio de la app)",
             APP_LICENCIA),
            ("Inter · Hanken Grotesk", "Tipografías de la interfaz", "SIL Open Font License 1.1"),
            ("Material Symbols", "Íconos", "Apache 2.0"),
        ]
        tabla = QTableWidget(len(filas), 3)
        tabla.setHorizontalHeaderLabels(["Componente", "Para qué se usa", "Licencia"])
        tabla.verticalHeader().setVisible(False)
        tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tabla.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        tabla.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        tabla.setShowGrid(False)
        tabla.setWordWrap(True)
        for i, valores in enumerate(filas):
            for j, valor in enumerate(valores):
                celda = QTableWidgetItem(valor)
                if j == 0:
                    fuente = celda.font()
                    fuente.setWeight(QFont.Weight.DemiBold)
                    celda.setFont(fuente)
                tabla.setItem(i, j, celda)
        cabecera = tabla.horizontalHeader()
        cabecera.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        cabecera.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        cabecera.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        tabla.verticalHeader().setDefaultSectionSize(36)
        tabla.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        tabla.setFixedHeight(36 * len(filas) + 40)
        motores.capa.addWidget(tabla)
        capa.addWidget(motores)

        # --- Licencia de la app ---
        licencia = Tarjeta(margen=tema.ESP_LG - 4, espacio=tema.ESP_SM)
        licencia.capa.addWidget(etiqueta(f"Licencia de la app: {APP_LICENCIA}", "titulo-sm"))
        licencia.capa.addWidget(etiqueta(
            f"El código propio se distribuye bajo {APP_LICENCIA}. La interfaz usa Qt y PySide6 (© The Qt Company), "
            "bajo LGPL v3: van sin modificar, en bibliotecas aparte que puedes reemplazar. LanguageTool (LGPL), "
            "Hunspell y los diccionarios (triple licencia) también van sin modificar, y Java (GPL con excepción de "
            "classpath), reducido con jlink: son programas y datos independientes, cada uno con su licencia. El "
            "léxico es un extracto modificado de los diccionarios de LanguageTool y sigue bajo LGPL 2.1.", "suave", True))
        b_licencia = boton("Ver licencia AGPL v3", "description")
        b_licencia.clicked.connect(self._abrir_licencia)
        b_motores = boton("Abrir licencias de los motores", "folder_open")
        b_motores.clicked.connect(lambda: dir_motores() and abrir_carpeta(dir_motores()))
        b_motores.setEnabled(dir_motores() is not None)
        b_qt = boton("Licencias de Qt y Python", "folder_open")
        b_qt.clicked.connect(lambda: abrir_carpeta(recurso("licencias")))
        b_codigo = boton("Código y soporte en GitHub", "info")
        b_codigo.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(APP_REPO)))
        for pareja in ((b_licencia, b_codigo), (b_qt, b_motores)):      # en dos filas: caben con la ventana al mínimo
            botones = QHBoxLayout()
            for b in pareja:
                botones.addWidget(b)
            botones.addStretch()
            licencia.capa.addLayout(botones)
        capa.addWidget(licencia)
        capa.addStretch()
        self.refrescar_tema()

    def mostrar_comparacion(self):
        """Baja hasta la tarjeta que compara la app con cada motor por separado."""
        QTimer.singleShot(0, lambda: self.verticalScrollBar().setValue(self.comparacion.y() - tema.ESP_MD))

    def _abrir_licencia(self):
        for carpeta in (dir_ejecutable(), dir_recursos()):
            ruta = carpeta / "LICENSE"
            if ruta.exists():
                # Sin extensión Windows preguntaría con qué abrirlo: se usa el Bloc de notas
                subprocess.Popen(["notepad.exe", str(ruta)])
                return

    def refrescar_tema(self):
        p = tema.paleta()
        self._icono_privacidad.setPixmap(icono("shield_lock", p.exito).pixmap(QSize(22, 22)))
        self.comparacion.refrescar_tema()
