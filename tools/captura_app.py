"""
Guarda capturas de la app con un texto de ejemplo ya revisado, para el README de GitHub.

    .venv\\Scripts\\python.exe tools\\captura_app.py

Deja docs\\captura_claro.png y docs\\captura_oscuro.png. No abre ninguna ventana y usa una carpeta de datos
temporal: no salen tus ajustes, tus palabras ni tus textos.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = "2"                    # nítida también en pantallas de mucha resolución
TAMANO = (1440, 830)
TARJETA_EN = "olvido"                                  # la falta que sale con su tarjeta abierta
TEXTO = """El sabado fuimos al tianguis con mi tía Rosa. Habían muchas personas y casi no se podía caminar, pero encontramos todo lo que buscabamos.

Mi hermano quería un baso de agua de jamaica, y yo compré leche pan y huevos para el desayuno. Se me olvido la lista en la mesa, así que tuvimos que llamar a casa.

Pienso de que la próxima vez deberíamos subir arriba, donde venden la fruta más fresca. Si tendría más tiempo, iría todos los domingos.

Al final regresamos temprano, cansados pero contentos. La comida quedó buenísima y toda la familia se quedó platicando hasta la noche."""


def main():
    os.environ["CORRECTOR_DATOS"] = tempfile.mkdtemp(prefix="captura_")
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QPainter, QTextCursor
    from PySide6.QtWidgets import QApplication

    from corrector.ui import tema
    from corrector.ui.tarjeta_error import SOMBRA
    from corrector.ui.ventana import VentanaPrincipal
    app = QApplication([])
    app.setStyle("Fusion")
    tema.cargar_fuentes()

    def esperar(condicion, segundos: float):
        limite = time.time() + segundos
        while not condicion():
            if time.time() > limite:
                raise SystemExit("La app tardó demasiado en responder.")
            app.processEvents()
            time.sleep(0.02)

    for modo in ("claro", "oscuro"):
        datos = Path(tempfile.mkdtemp(prefix="captura_"))
        (datos / "config.json").write_text(json.dumps({
            "usar_languagetool": True, "tema": modo, "hunspell_buscar_actualizaciones": False,
            "app_buscar_actualizaciones": False}), "utf-8")
        ventana = VentanaPrincipal(app, datos)
        ventana.resize(*TAMANO)
        ventana.show()
        esperar(lambda: ventana.servidor.listo, 60)
        pagina, editor = ventana.p_corrector, ventana.p_corrector.editor
        editor.reemplazar_todo(TEXTO)
        pagina.analizar()
        esperar(lambda: pagina._trabajo_completo is None, 60)
        ahora = time.time()
        esperar(lambda: time.time() - ahora > 4.5, 6)      # que se vaya el aviso y se asienten las cifras
        error = next(e for e in editor._errores if e.h.texto == TARJETA_EN)
        cursor = QTextCursor(editor.document())
        cursor.setPosition(error.inicio)
        r = editor.cursorRect(cursor)
        cursor.setPosition(error.fin)
        zona = QRect(r.topLeft(), editor.cursorRect(cursor).bottomRight())
        zona.moveTopLeft(editor.viewport().mapTo(ventana, zona.topLeft()))
        pagina._mostrar_tarjeta(error, zona, "clic")
        ahora = time.time()
        esperar(lambda: time.time() - ahora > 0.6, 3)
        imagen = ventana.grab()
        # La tarjeta es una ventana aparte: se dibuja encima, justo debajo de su palabra (como TarjetaError._colocar,
        # que aquí no sirve porque la pantalla de mentira es más pequeña que la app)
        pintor = QPainter(imagen)
        pintor.drawPixmap(QPoint(zona.left() - SOMBRA, zona.bottom() + 2), pagina.tarjeta.grab())
        pintor.end()
        ruta = RAIZ / "docs" / f"captura_{modo}.png"
        imagen.save(str(ruta))
        print(f"{ruta.relative_to(RAIZ)}: {imagen.width()}×{imagen.height()}, {ruta.stat().st_size // 1024} KB, "
              f"{len(editor._errores)} faltas: {[(e.h.texto, e.h.categoria) for e in editor._errores]}")
        pagina.tarjeta.ocultar()
        ventana.close()
        app.processEvents()


if __name__ == "__main__":
    main()
