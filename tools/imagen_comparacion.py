"""
Guarda la tarjeta «Qué agrega esta app a LanguageTool y Hunspell» como imagen para el README de GitHub.

    .venv\\Scripts\\python.exe tools\\imagen_comparacion.py

Deja docs\\comparacion_claro.png y docs\\comparacion_oscuro.png. Es la tarjeta de «Acerca de» tal cual, con las
cifras de assets\\medicion.json: hay que repetirlo cuando cambien (tools\\informe_banco.py --guardar).
"""
import json
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = "2"                    # nítida también en pantallas de mucha resolución
ANCHO = 1230                                           # de la ventana: la tarjeta queda de unos 940


def main():
    os.environ["CORRECTOR_DATOS"] = tempfile.mkdtemp(prefix="imagen_")
    from PySide6.QtWidgets import QApplication

    from corrector.ui import tema
    from corrector.ui.comparacion import TarjetaComparacion
    from corrector.ui.ventana import VentanaPrincipal
    app = QApplication([])
    tema.cargar_fuentes()
    destino = RAIZ / "docs"
    destino.mkdir(exist_ok=True)
    for modo in ("claro", "oscuro"):
        datos = Path(tempfile.mkdtemp(prefix="imagen_"))
        (datos / "config.json").write_text(json.dumps({"usar_languagetool": False, "tema": modo}), "utf-8")
        ventana = VentanaPrincipal(app, datos)
        ventana.resize(ANCHO, 900)
        ventana.show()
        ventana._ir_a(ventana.paginas.indexOf(ventana.p_acerca))
        for _ in range(20):
            app.processEvents()
        imagen = ventana.p_acerca.findChild(TarjetaComparacion).grab()
        ruta = destino / f"comparacion_{modo}.png"
        imagen.save(str(ruta))
        print(f"{ruta.relative_to(RAIZ)}: {imagen.width()}×{imagen.height()}, {ruta.stat().st_size // 1024} KB")
        ventana.close()


if __name__ == "__main__":
    main()
