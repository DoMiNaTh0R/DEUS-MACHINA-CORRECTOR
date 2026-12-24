"""Pruebas de la tarjeta de errores sin mostrar ventanas (plataforma «offscreen») y con una
carpeta de datos temporal: no tocan tus ajustes ni tus palabras ignoradas.

    .venv\\Scripts\\python.exe -m unittest tests.test_interfaz

Usan solo los motores rápidos (Hunspell y reglas de contexto), sin LanguageTool.
"""
import json
import logging
import os
import random
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PySide6.QtGui import QTextCursor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from corrector import rutas  # noqa: E402
from corrector.texto import largo_utf16  # noqa: E402

TEXTO = ("cuando llegue ala escuela habia muchisima jente y nadie sabia como hacerlo, pero al final "
         "lo termine porque no habia otra opcion.")


@unittest.skipUnless(rutas.dir_motores() is not None, "faltan los motores de engines\\")
class PruebasTarjeta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        from corrector.ui import tema
        tema.cargar_fuentes()
        from corrector.ui.ventana import VentanaPrincipal
        datos = Path(tempfile.mkdtemp(prefix="prueba_interfaz_"))
        (datos / "config.json").write_text(json.dumps({"usar_languagetool": False}), encoding="utf-8")
        cls.ventana = VentanaPrincipal(cls.app, datos)
        cls.ventana.resize(1300, 800)
        cls.ventana.show()
        cls.pagina = cls.ventana.p_corrector
        cls.editor = cls.pagina.editor
        cls.tarjeta = cls.pagina.tarjeta

    @classmethod
    def tearDownClass(cls):
        cls.ventana.close()
        cls.app.processEvents()

    # ------------------------------------------------------------------
    def esperar(self, condicion, segundos=5.0):
        limite = time.time() + segundos
        while time.time() < limite:
            self.app.processEvents()
            if condicion():
                return True
            time.sleep(0.02)
        return condicion()

    def analizar(self, texto=TEXTO):
        self.tarjeta.ocultar()
        self.editor.reemplazar_todo(texto)
        self.pagina.analizar()
        self.assertTrue(self.esperar(lambda: self.pagina._trabajo_completo is None, 30))
        self.esperar(lambda: False, 0.3)

    def error(self, texto):
        return next(e for e in self.editor._errores if e.h.texto == texto)

    def punto(self, error, desplazamiento=1):
        cursor = QTextCursor(self.editor.document())
        cursor.setPosition(error.inicio + desplazamiento)
        r = self.editor.cursorRect(cursor)
        return QPoint(r.left() + 1, r.center().y())

    def clic(self, punto):
        QTest.mouseClick(self.editor.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, punto)
        self.app.processEvents()

    # ------------------------------------------------------------------
    def test_clic_fija_y_no_se_cierra_al_salir(self):
        self.analizar()
        self.clic(self.punto(self.error("habia")))
        self.assertTrue(self.tarjeta.isVisible() and self.tarjeta.fijada)
        self.tarjeta.leaveEvent(QEvent(QEvent.Type.Leave))
        self.editor.salioDeError.emit()
        self.esperar(lambda: False, 0.9)
        self.assertTrue(self.tarjeta.isVisible())
        QTest.mouseMove(self.editor.viewport(), self.punto(self.error("jente")))
        self.esperar(lambda: False, 0.6)
        self.assertEqual(self.tarjeta.error.h.texto, "habia")       # pasar por otra palabra no la cambia

    def test_sigue_abierta_tras_la_revision_automatica(self):
        """El bug: al corregir una palabra se vuelve a revisar su párrafo y las marcas se
        reemplazan; la tarjeta fija de otra palabra del mismo párrafo se cerraba sola."""
        self.analizar()
        self.clic(self.punto(self.error("llegue")))
        boton = self.tarjeta.flujo.itemAt(0).widget()
        QTest.mouseClick(boton, Qt.MouseButton.LeftButton)
        self.assertTrue(self.esperar(lambda: "cuando llegué" in self.editor.toPlainText(), 2))
        habia = self.error("habia")
        self.clic(self.punto(habia))
        self.assertTrue(self.tarjeta.isVisible())
        self.assertTrue(self.esperar(lambda: habia not in self.editor._errores, 5), "no hubo revisión automática")
        self.esperar(lambda: False, 0.5)
        self.assertTrue(self.tarjeta.isVisible())
        self.assertEqual(self.tarjeta.error.h.texto, "habia")
        self.assertIn(self.tarjeta.error, self.editor._errores)

    def test_clic_fuera_y_esc(self):
        self.analizar()
        jente = self.error("jente")
        self.clic(self.punto(jente))
        self.clic(self.punto(jente, len("jente") + 1))                 # junto a la palabra
        self.assertTrue(self.tarjeta.isVisible(), "un clic fuera cerró la tarjeta fija")
        QTest.keyClick(self.editor, Qt.Key.Key_Escape)
        self.assertFalse(self.tarjeta.isVisible())
        # La que se abre al pasar el ratón sí se cierra con un clic fuera
        QTest.mouseMove(self.editor.viewport(), QPoint(3, 3))
        self.esperar(lambda: False, 0.1)
        QTest.mouseMove(self.editor.viewport(), self.punto(jente))
        self.assertTrue(self.esperar(lambda: self.tarjeta.isVisible(), 2))
        self.assertFalse(self.tarjeta.fijada)
        self.clic(self.punto(jente, len("jente") + 1))
        self.assertFalse(self.tarjeta.isVisible())

    def test_desplazar_esconde_y_devuelve_la_fija(self):
        self.analizar("\n\n".join([TEXTO] + ["Este párrafo está bien escrito y no tiene errores."] * 60))
        self.clic(self.punto(self.error("habia")))
        self.assertTrue(self.tarjeta.isVisible() and self.tarjeta.fijada)
        barra = self.editor.verticalScrollBar()
        barra.setValue(barra.maximum())
        self.app.processEvents()
        self.assertFalse(self.tarjeta.isVisible())
        self.assertTrue(self.tarjeta.pausada)
        barra.setValue(0)
        self.app.processEvents()
        self.assertTrue(self.tarjeta.isVisible())
        self.assertEqual(self.tarjeta.error.h.texto, "habia")

    def test_que_agrega_la_app(self):
        """El botón «Ver» de Ajustes lleva a la tarjeta, y la tarjeta enseña las cifras medidas."""
        from PySide6.QtWidgets import QLabel

        from corrector.ui.comparacion import METRICAS, TarjetaComparacion, cargar_medicion
        ventana = self.ventana
        self.addCleanup(ventana._ir_a, 0)
        ventana.p_ajustes.b_comparacion.click()
        self.esperar(lambda: False, 0.2)
        self.assertIs(ventana.paginas.currentWidget(), ventana.p_acerca)
        tarjeta = ventana.p_acerca.comparacion
        self.assertGreater(tarjeta.visibleRegion().boundingRect().height(), 200)
        datos = cargar_medicion()
        self.assertTrue(datos, "falta assets\\medicion.json (tools\\informe_banco.py --guardar)")
        textos = " ".join(x.text() for x in tarjeta.findChildren(QLabel))
        for clave, titulo, *_ in METRICAS:
            self.assertIn(titulo, textos)
            for quien in ("hunspell", "languagetool", "app"):
                cifra = datos[clave][quien]
                self.assertIn(f"{cifra:.1f}" if clave == "avisos_de_mas" else f"{cifra:.0f} %", textos)
        vacia = TarjetaComparacion({})
        sin_medir = " ".join(x.text() for x in vacia.findChildren(QLabel))
        self.assertIn("Lo que la app pone encima", sin_medir)     # sin el archivo queda la lista
        self.assertNotIn("Cómo se midió", sin_medir)

    def test_paginas_caben_a_lo_ancho(self):
        """Con la ventana al mínimo no hay que desplazarse de lado en ninguna página."""
        ventana, tam = self.ventana, self.ventana.size()
        self.addCleanup(ventana._ir_a, 0)
        self.addCleanup(ventana.resize, tam)
        ventana.resize(ventana.minimumSize())
        for pagina in (ventana.p_ajustes, ventana.p_acerca):
            ventana._ir_a(ventana.paginas.indexOf(pagina))
            self.esperar(lambda: False, 0.2)
            with self.subTest(pagina=type(pagina).__name__):
                self.assertEqual(pagina.horizontalScrollBar().maximum(), 0)

    def test_editar_mientras_se_analiza(self):
        """Escribir, borrar, pegar y deshacer con el análisis en marcha: ninguna marca acaba en otro sitio."""
        fallos = []

        class Avisos(logging.Handler):
            def emit(self, registro):
                fallos.append(registro.getMessage())
        avisos = Avisos(logging.ERROR)
        logging.getLogger().addHandler(avisos)
        gancho, threading.excepthook = threading.excepthook, lambda a: fallos.append(repr(a.exc_value))
        analizador, ajustes = self.ventana.analizador, self.ventana.ajustes
        servidor, antes = analizador._lt, ajustes["usar_languagetool"]
        analizador._lt, ajustes["usar_languagetool"] = _LTLento(), True
        try:
            azar = random.Random(5)
            self.editor.reemplazar_todo("\n".join(f"{TEXTO} Párrafo {n}, aveces 😀 con habia." for n in range(120)))
            self.pagina.analizar()
            for paso in range(60):
                cursor = QTextCursor(self.editor.document())
                cursor.setPosition(azar.randrange(self.editor.document().characterCount() - 1))
                que = paso % 6
                if que == 0:
                    cursor.insertText("haiga ")
                elif que == 1:
                    cursor.insertText("Otro párrafo.\nY uno más con jente 👩‍👧.\n")
                elif que == 2:
                    cursor.movePosition(QTextCursor.MoveOperation.NextWord, QTextCursor.MoveMode.KeepAnchor, 9)
                    cursor.removeSelectedText()
                elif que == 3:
                    self.editor.undo()
                elif que == 4:
                    self.pagina.analizar()
                else:
                    QTest.keyClicks(self.editor, " habia")
                self.app.processEvents()
                time.sleep(0.005)
            self.pagina.analizar()
            self.assertTrue(self.esperar(lambda: self.pagina._trabajo_completo is None, 60), "no terminó")
            self.esperar(lambda: False, 1.2)
            texto = self.editor.document()
            vistas = set()
            for e in self.editor._errores:
                cursor = QTextCursor(texto)
                cursor.setPosition(e.inicio)
                cursor.setPosition(e.fin, QTextCursor.MoveMode.KeepAnchor)
                self.assertEqual(cursor.selectedText(), e.h.texto, e.h)
                clave = (e.inicio, e.fin, e.h.categoria)
                self.assertNotIn(clave, vistas, "marcada dos veces")
                vistas.add(clave)
            habia = len(re.findall(r"\bhabia\b", self.editor.toPlainText()))
            faltas = sum(e.h.texto == "habia" and e.h.categoria == "ortografia" for e in self.editor._errores)
            self.assertEqual(faltas, habia)
            self.assertEqual(fallos, [])
        finally:
            analizador._lt, ajustes["usar_languagetool"] = servidor, antes
            threading.excepthook = gancho
            logging.getLogger().removeHandler(avisos)


class _LTLento:
    """Hace de LanguageTool: tarda un poco y marca cada «habia»."""
    estado, listo = "listo", True
    _reglas = {"id": "MORFOLOGIK_RULE_ES", "description": "Ortografía", "issueType": "misspelling",
               "category": {"id": "TYPOS", "name": "Ortografía"}}

    @staticmethod
    def esperar_listo(_espera):
        return True

    def revisar(self, texto, *_):
        time.sleep(0.03)
        return [{"offset": largo_utf16(texto[:m.start()]), "length": 5, "message": "Falta la tilde", "rule": self._reglas,
                 "replacements": [{"value": "había"}]} for m in re.finditer(r"\bhabia\b", texto)]


if __name__ == "__main__":
    unittest.main()
