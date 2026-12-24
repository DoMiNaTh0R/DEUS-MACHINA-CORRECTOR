"""Panel de estadísticas: conteos, tiempos de lectura, legibilidad y palabras más usadas."""
from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QScrollArea,
                             QVBoxLayout, QWidget)

from ..estadisticas import (PALABRAS_POR_MINUTO_HABLA, PALABRAS_POR_MINUTO_LECTURA, Estadisticas,
                            etiqueta_fernandez_huerta, etiqueta_inflesz, formato_duracion)
from . import tema
from .widgets import Medidor, Tarjeta, TarjetaDato, etiqueta

_LOCAL = QLocale.system()


def numero(n: int) -> str:
    return _LOCAL.toString(int(n))


def decimal(x: float, decimales: int = 1) -> str:
    return _LOCAL.toString(float(x), "f", decimales)


class PanelEstadisticas(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        contenido = QWidget()
        contenido.setObjectName("contenidoScroll")
        self.setWidget(contenido)
        capa = QVBoxLayout(contenido)
        capa.setContentsMargins(tema.ESP_XS, tema.ESP_SM, tema.ESP_MD, tema.ESP_SM)
        capa.setSpacing(tema.ESP_SM + 4)

        rejilla = QGridLayout()
        rejilla.setSpacing(tema.ESP_SM)
        self.palabras = TarjetaDato("Palabras", " ")
        self.caracteres = TarjetaDato("Caracteres", " ")
        self.oraciones = TarjetaDato("Oraciones", " ")
        self.parrafos = TarjetaDato("Párrafos", " ")
        self.lectura = TarjetaDato("Tiempo de lectura", f"a {PALABRAS_POR_MINUTO_LECTURA} palabras/min")
        self.habla = TarjetaDato("Leído en voz alta", f"a {PALABRAS_POR_MINUTO_HABLA} palabras/min")
        for i, tarjeta in enumerate((self.palabras, self.caracteres, self.oraciones,
                                     self.parrafos, self.lectura, self.habla)):
            rejilla.addWidget(tarjeta, i // 2, i % 2)
        capa.addLayout(rejilla)

        # Legibilidad
        leg = Tarjeta(margen=tema.ESP_MD - 4)
        leg.capa.addWidget(etiqueta("Legibilidad", "etiqueta"))
        fila = QHBoxLayout()
        self.leg_valor = etiqueta("—", "dato")
        self.leg_texto = etiqueta("", "titulo-sm")
        fila.addWidget(self.leg_valor)
        fila.addSpacing(tema.ESP_SM)
        fila.addWidget(self.leg_texto)
        fila.addStretch()
        leg.capa.addLayout(fila)
        self.medidor = Medidor()
        leg.capa.addWidget(self.medidor)
        self.leg_detalle = etiqueta("", "mini", ajuste=True)
        leg.capa.addWidget(self.leg_detalle)
        capa.addWidget(leg)

        # Otros datos
        otros = Tarjeta(margen=tema.ESP_MD - 4, espacio=tema.ESP_XS + 2)
        otros.capa.addWidget(etiqueta("Más datos", "etiqueta"))
        self._filas_otros = {}
        for clave, nombre in (("unicas", "Palabras distintas"), ("promedio", "Palabras por oración"),
                              ("larga", "Oración más larga"), ("letras", "Letras por palabra"),
                              ("silabas", "Sílabas"), ("densidad", "Densidad léxica")):
            f = QHBoxLayout()
            f.addWidget(etiqueta(nombre, "suave"))
            f.addStretch()
            valor = QLabel("—")
            f.addWidget(valor)
            otros.capa.addLayout(f)
            self._filas_otros[clave] = valor
        self._filas_otros["densidad"].setToolTip("Porcentaje de palabras con contenido propio "
                                                 "(sin artículos, preposiciones, etc.)")
        capa.addWidget(otros)

        # Palabras más usadas
        usadas = Tarjeta(margen=tema.ESP_MD - 4, espacio=tema.ESP_XS + 2)
        usadas.capa.addWidget(etiqueta("Palabras más repetidas", "etiqueta"))
        self.caja_usadas = QVBoxLayout()
        self.caja_usadas.setSpacing(tema.ESP_XS + 2)
        usadas.capa.addLayout(self.caja_usadas)
        self.sin_usadas = etiqueta("Aún no hay palabras que se repitan.", "mini")
        usadas.capa.addWidget(self.sin_usadas)
        capa.addWidget(usadas)
        capa.addStretch()

        self.establecer(Estadisticas())

    def establecer(self, e: Estadisticas):
        self.palabras.establecer(numero(e.palabras), f"{numero(e.palabras_unicas)} distintas")
        self.caracteres.establecer(numero(e.caracteres), f"{numero(e.caracteres_sin_espacios)} sin espacios")
        self.oraciones.establecer(numero(e.oraciones if e.palabras else 0),
                                  f"{decimal(e.promedio_palabras_oracion)} palabras de media" if e.palabras else " ")
        self.parrafos.establecer(numero(e.parrafos), f"{numero(e.lineas)} líneas" if e.lineas else " ")
        self.lectura.establecer(formato_duracion(e.lectura_seg))
        self.habla.establecer(formato_duracion(e.habla_seg))

        if e.fernandez_huerta is None:
            self.leg_valor.setText("—")
            self.leg_texto.setText("")
            self.medidor.establecer(0, "bien")
            self.leg_detalle.setText("Escribe al menos 10 palabras para calcularla.")
        else:
            fh = e.fernandez_huerta
            estado = "bien" if fh >= 60 else "aviso" if fh >= 50 else "mal"
            self.leg_valor.setText(decimal(fh, 0))
            self.leg_texto.setText(etiqueta_fernandez_huerta(fh))
            self.medidor.establecer(fh, estado)
            self.medidor.setToolTip(f"Fernández Huerta: {decimal(fh)} de 100")
            self.leg_detalle.setText(
                f"Índice de Fernández Huerta (0 = muy difícil, 100 = muy fácil). "
                f"INFLESZ: {decimal(e.inflesz, 0)} · {etiqueta_inflesz(e.inflesz)}.")

        o = self._filas_otros
        o["unicas"].setText(numero(e.palabras_unicas))
        o["promedio"].setText(decimal(e.promedio_palabras_oracion) if e.palabras else "—")
        o["larga"].setText(f"{numero(e.oracion_mas_larga)} palabras" if e.oracion_mas_larga else "—")
        o["letras"].setText(decimal(e.promedio_letras_palabra) if e.palabras else "—")
        o["silabas"].setText(numero(e.silabas))
        o["densidad"].setText(f"{decimal(e.densidad_lexica * 100, 0)} %" if e.palabras else "—")

        while self.caja_usadas.count():
            item = self.caja_usadas.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        maximo = e.mas_usadas[0][1] if e.mas_usadas else 1
        for palabra, veces in e.mas_usadas[:8]:
            fila = QWidget()
            capa = QVBoxLayout(fila)
            capa.setContentsMargins(0, 0, 0, 0)
            capa.setSpacing(2)
            textos = QHBoxLayout()
            textos.addWidget(QLabel(palabra))
            textos.addStretch()
            textos.addWidget(etiqueta(f"{veces} veces", "mini"))
            capa.addLayout(textos)
            barra = QProgressBar()
            barra.setProperty("clase", "barra")
            barra.setTextVisible(False)
            barra.setRange(0, maximo)
            barra.setValue(veces)
            fila.setToolTip(f"«{palabra}» aparece {veces} veces")
            capa.addWidget(barra)
            self.caja_usadas.addWidget(fila)
        self.sin_usadas.setVisible(not e.mas_usadas)
