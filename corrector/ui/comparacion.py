"""
Tarjeta «Qué agrega esta app»: la compara con LanguageTool y Hunspell por separado y dice qué
pone la app encima.

Las cifras salen de assets\\medicion.json, que escribe tools\\informe_banco.py con los resultados del
banco de pruebas (la mitad que no se usó para ajustar la app). Sin ese archivo, la tarjeta muestra
solo la lista.
"""
import json

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ..rutas import recurso
from . import tema
from .iconos import icono
from .widgets import Tarjeta, etiqueta, separador

MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
NOMBRES = (("hunspell", "Hunspell solo"), ("languagetool", "LanguageTool solo"), ("app", "Esta app"))

# (clave en medicion.json, título, cómo se lee, sufijo, máximo de la barra; 0 = el valor más alto)
METRICAS = (
    ("detecta", "Faltas que encuentra", "Más es mejor", " %", 100),
    ("primera_bien", "Faltas que corrige con la primera sugerencia", "Más es mejor", " %", 100),
    ("impecable", "Oraciones que quedan sin ninguna falta", "Más es mejor", " %", 100),
    ("avisos_de_mas", "Avisos por cada mil palabras bien escritas", "Menos es mejor", "", 0),
)

# Lo que la app pone encima: (ícono, título, explicación, ejemplos). Cada ejemplo es (frase, lo mal escrito, lo bueno):
# tests\\test_frases.py comprueba que la app los corrige así, y está mirado que ni LanguageTool 6.8 ni Hunspell los marcan solos.
AGREGA = (
    ("spellcheck", "Tildes que cambian el sentido", "Las dos formas existen: decide el resto de la oración.",
     (("Se me olvido la tarea", "olvido", "olvidó"), ("No sé dónde deje mis llaves", "deje", "dejé"))),
    ("record_voice_over", "Palabras que suenan igual", "También existen las dos, y ahí solo cabe una.",
     (("Quiero un baso de agua", "baso", "vaso"), ("No bale la pena enojarse", "bale", "vale"))),
    ("menu_book", "Concordancia y verbos", "Se apoya en un léxico de 718 mil formas.",
     (("Pedro y Juan juega en el parque", "juega", "juegan"), ("Si tendría dinero, viajaría", "tendría", "tuviera"))),
    ("edit_note", "Comas y palabras que faltan", "Lo que no está escrito también es una falta.",
     (("Compré leche pan y huevos", "leche pan", "leche, pan"), ("Nació el 11 junio de 1990", "11 junio", "11 de junio"))),
    ("text_fields", "Nombres propios", "Muchos son además palabras corrientes, y por eso pasan sin aviso.",
     (("Mi tía vive en argentina", "argentina", "Argentina"), ("Fui al cine con juan", "juan", "Juan"))),
    ("visibility_off", "Menos avisos falsos",
     "Reconoce palabras de México, nombres propios y otros idiomas. LanguageTool solo cambiaría «tianguis» por "
     "«tiangues» y «chambear» por «chambera».", ()),
    ("lightbulb", "La sugerencia buena, primero", "Ordena las propuestas según la oración{orden}.", ()),
    ("redo", "Segunda lectura y un solo aviso",
     "Vuelve a leer cada párrafo con lo demás ya corregido, para ver las faltas que otra tapaba, y junta en uno los "
     "avisos repetidos de los motores.", ()),
)


def cargar_medicion() -> dict:
    try:
        return json.loads(recurso("medicion.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _cifra(valor: float, sufijo: str) -> str:
    return f"{valor:.0f}{sufijo}" if sufijo else f"{valor:.1f}"


class _Barra(QWidget):
    """Barra horizontal: base recta a la izquierda y punta redondeada."""

    def __init__(self, proporcion: float, destacada: bool, parent=None):
        super().__init__(parent)
        self._proporcion = max(0.0, min(1.0, proporcion))
        self._destacada = destacada
        self.setFixedHeight(12)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, _evento):
        p = tema.paleta()
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(QColor(p.medidor_bien if self._destacada else p.texto_tenue))
        ancho = max(4.0, self.width() * self._proporcion)
        forma = QPainterPath()
        forma.addRoundedRect(QRectF(-4, 0, ancho + 4, self.height()), 4, 4)     # la base queda fuera: recta
        pintor.setClipRect(QRectF(0, 0, ancho, self.height()))
        pintor.drawPath(forma)
        pintor.end()


class _Metrica(QWidget):
    """Una medida con sus tres barras: el nombre a la izquierda y la cifra a la derecha."""

    def __init__(self, titulo: str, lectura: str, valores: dict, sufijo: str, maximo: float, parent=None):
        super().__init__(parent)
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(2)
        nombre = etiqueta(titulo, ajuste=True)
        nombre.setStyleSheet("font-weight: 600;")
        capa.addWidget(nombre)
        capa.addWidget(etiqueta(lectura, "mini"))
        capa.addSpacing(tema.ESP_XS)
        rejilla = QGridLayout()
        rejilla.setContentsMargins(0, 0, 0, 0)
        rejilla.setHorizontalSpacing(tema.ESP_SM + 4)
        rejilla.setVerticalSpacing(tema.ESP_SM - 2)
        rejilla.setColumnStretch(1, 1)
        rejilla.setColumnMinimumWidth(0, 122)
        maximo = maximo or max(valores.values())
        for fila, (clave, quien) in enumerate(NOMBRES):
            propia = clave == "app"
            cifra = _cifra(valores[clave], sufijo)
            rotulo, numero = etiqueta(quien, "suave"), etiqueta(cifra, "suave")
            if propia:
                for w in (rotulo, numero):
                    w.setProperty("clase", "")
                    w.setStyleSheet("font-weight: 600;")
            numero.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            numero.setMinimumWidth(44)
            barra = _Barra(valores[clave] / maximo if maximo else 0, propia)
            ayuda = f"{quien}: {cifra} · {titulo.lower()} ({lectura.lower()})"
            for w in (rotulo, barra, numero):
                w.setToolTip(ayuda)
            barra.setAccessibleName(ayuda)
            for columna, w in enumerate((rotulo, barra, numero)):
                rejilla.addWidget(w, fila, columna)
        capa.addLayout(rejilla)
        capa.addStretch()


class TarjetaComparacion(Tarjeta):
    def __init__(self, medicion: dict | None = None, parent=None):
        super().__init__(parent, margen=tema.ESP_LG - 4, espacio=tema.ESP_SM + 4)
        datos = cargar_medicion() if medicion is None else medicion
        completa = all(set(datos.get(m[0], {})) >= {n for n, _ in NOMBRES} for m in METRICAS)
        self.capa.addWidget(etiqueta("Qué agrega esta app a LanguageTool y Hunspell", "titulo-sm"))
        self.capa.addWidget(etiqueta(self._resumen(datos if completa else {}), "suave", True))
        if completa:
            self.capa.addSpacing(tema.ESP_XS)
            self.capa.addLayout(self._graficas(datos))
            self.capa.addSpacing(tema.ESP_XS)
            self.capa.addWidget(separador())
        self._iconos: list[tuple[QLabel, str]] = []
        self._ejemplos: list[tuple[QLabel, tuple]] = []
        encabezado = QVBoxLayout()
        encabezado.setSpacing(2)
        encabezado.addWidget(etiqueta("Lo que la app pone encima", "etiqueta"))
        encabezado.addWidget(etiqueta("Ni LanguageTool ni Hunspell ven por su cuenta las faltas de estos ejemplos.", "mini", True))
        self.capa.addLayout(encabezado)
        self.capa.addLayout(self._lista(datos if completa else {}))
        if completa:
            self.capa.addWidget(separador())
            self.capa.addWidget(etiqueta(self._como_se_midio(datos), "mini", True))
        self.refrescar_tema()

    # ------------------------------------------------------------------
    @staticmethod
    def _resumen(d: dict) -> str:
        base = ("Por dentro trabajan dos motores libres: Hunspell, que revisa palabra por palabra, y LanguageTool, "
                "que mira la gramática. La app los junta y les pone encima sus propias reglas.")
        if not d:
            return base
        halla, avisos = d["detecta"], d["avisos_de_mas"]
        return (f"{base} Con ella se encuentran {halla['app']:.0f} de cada 100 faltas (LanguageTool solo, "
                f"{halla['languagetool']:.0f}; Hunspell solo, {halla['hunspell']:.0f}), y en texto bien escrito salen "
                f"{avisos['app']:.0f} avisos por cada mil palabras en vez de {avisos['languagetool']:.0f} o "
                f"{avisos['hunspell']:.0f}.")

    @staticmethod
    def _graficas(d: dict) -> QGridLayout:
        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(tema.ESP_XL)
        rejilla.setVerticalSpacing(tema.ESP_MD + 4)
        for i, (clave, titulo, lectura, sufijo, maximo) in enumerate(METRICAS):
            rejilla.addWidget(_Metrica(titulo, lectura, d[clave], sufijo, maximo), i // 2, i % 2)
        rejilla.setColumnStretch(0, 1)
        rejilla.setColumnStretch(1, 1)
        return rejilla

    def _lista(self, d: dict) -> QGridLayout:
        orden = ""
        if d.get("primera_de_halladas"):
            x = d["primera_de_halladas"]
            orden = (f": en {x['app']:.0f} de cada 100 faltas encontradas, la primera es la correcta "
                     f"(LanguageTool solo, {x['languagetool']:.0f})")
        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(tema.ESP_XL)
        rejilla.setVerticalSpacing(tema.ESP_SM + 4)
        for i, (nombre_icono, titulo, texto, ejemplos) in enumerate(AGREGA):
            fila = QHBoxLayout()
            fila.setSpacing(tema.ESP_SM + 4)
            dibujo = QLabel()
            dibujo.setFixedSize(20, 20)
            self._iconos.append((dibujo, nombre_icono))
            fila.addWidget(dibujo, 0, Qt.AlignmentFlag.AlignTop)
            textos = QVBoxLayout()
            textos.setSpacing(2)
            nombre = etiqueta(titulo)
            nombre.setStyleSheet("font-weight: 600;")
            textos.addWidget(nombre)
            textos.addWidget(etiqueta(texto.replace("{orden}", orden), "mini", True))
            for ejemplo in ejemplos:
                linea = etiqueta("", "suave", True)
                linea.setTextFormat(Qt.TextFormat.RichText)
                linea.setAccessibleName(f"«{ejemplo[0]}»: en vez de «{ejemplo[1]}», «{ejemplo[2]}»")
                self._ejemplos.append((linea, ejemplo))
                textos.addWidget(linea)
            textos.addStretch()
            fila.addLayout(textos, 1)
            rejilla.addLayout(fila, i // 2, i % 2)
        rejilla.setColumnStretch(0, 1)
        rejilla.setColumnStretch(1, 1)
        return rejilla

    @staticmethod
    def _como_se_midio(d: dict) -> str:
        anio, mes, dia = d["fecha"].split("-")
        fecha = f"{int(dia)} de {MESES[int(mes) - 1]} de {anio}"
        return (f"Cómo se midió ({fecha}, versión {d['version']}): {d['faltas']:,} faltas puestas a propósito en "
                f"oraciones reales y {d['textos_correctos']:,} textos bien escritos ({d['palabras_correctas']:,} "
                f"palabras de prensa, novelas, Wikipedia y frases de diario) que no se usaron para ajustar la app. "
                f"LanguageTool {d['languagetool']} y Hunspell {d['hunspell']} con el diccionario de México, sin las "
                f"reglas ni los filtros de la app. Alrededor de un tercio de los avisos de la app en los textos «bien escritos» son "
                f"faltas que ya traían. Ningún corrector por reglas entiende el significado: una palabra que falta o "
                f"una que existe pero no es la que querías se le puede escapar, así que relee lo importante.")

    def refrescar_tema(self):
        p = tema.paleta()
        color = p.primario_texto
        for linea, (frase, mal, bien) in self._ejemplos:
            marcada = frase.replace(mal, f'<span style="color:{p.peligro}; text-decoration:underline;">{mal}</span>', 1)
            linea.setText(f'{marcada} → <span style="color:{p.exito}; font-weight:600;">{bien}</span>')
        for dibujo, nombre in self._iconos:
            dibujo.setPixmap(icono(nombre, color).pixmap(QSize(20, 20)))
