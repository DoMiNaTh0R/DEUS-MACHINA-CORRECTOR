"""Arranque de la aplicación."""
import ctypes
import logging
import sys
import traceback
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QLibraryInfo, QLocale, QTimer, QTranslator
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

from . import APP_AUTOR, APP_NOMBRE, APP_USER_MODEL_ID, APP_VERSION
from .rutas import dir_datos, dir_motores, mudar_datos

log = logging.getLogger("corrector")


def _configurar_registro(carpeta):
    carpeta_logs = carpeta / "logs"
    carpeta_logs.mkdir(parents=True, exist_ok=True)
    manejador = RotatingFileHandler(carpeta_logs / "app.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    raiz = logging.getLogger()
    raiz.setLevel(logging.INFO)
    raiz.addHandler(manejador)
    if sys.stderr is not None and getattr(sys.stderr, "isatty", lambda: False)():
        raiz.addHandler(logging.StreamHandler(sys.stderr))


def _traducciones_qt(app):
    """Textos estándar de Qt (botones de diálogos, etc.) en español, si están disponibles."""
    traductor = QTranslator(app)
    if traductor.load(QLocale("es"), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(traductor)


def ejecutar() -> int:
    mudanza = mudar_datos()
    datos = dir_datos()
    _configurar_registro(datos)
    log.info("%s %s | Python %s | motores: %s", APP_NOMBRE, APP_VERSION, sys.version.split()[0], dir_motores())
    if mudanza:
        log.info(mudanza)
    try:
        # Para que Windows muestre el ícono propio en la barra de tareas (y no el de Python)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass
    # Cambios de hilo más frecuentes: la interfaz sigue fluida mientras se analiza en segundo plano
    sys.setswitchinterval(0.002)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NOMBRE)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(APP_AUTOR)
    app.setStyle("Fusion")
    _traducciones_qt(app)

    from .ui import tema
    from .ui.ventana import VentanaPrincipal
    tema.cargar_fuentes()
    fuente = QFont(tema.FUENTE_TEXTO)
    fuente.setPixelSize(tema.TIPO_CUERPO_MD[0])
    app.setFont(fuente)

    ventana = VentanaPrincipal(app, datos)
    if "--autoprueba" in sys.argv:
        return _autoprueba(app, ventana, datos)

    def error_inesperado(tipo, valor, rastro):
        texto = "".join(traceback.format_exception(tipo, valor, rastro))
        log.error("Error no controlado:\n%s", texto)
        try:
            QMessageBox.warning(ventana, "Error inesperado",
                                f"Ocurrió un error inesperado:\n\n{valor}\n\n"
                                f"Detalles en {datos / 'logs' / 'app.log'}")
        except Exception:
            pass

    sys.excepthook = error_inesperado
    ventana.show()
    QTimer.singleShot(400, lambda: ventana.actualizacion.mostrar_resultado(sys.argv))
    codigo = app.exec()
    log.info("Cierre de la app (código %s)", codigo)
    return codigo


TEXTO_AUTOPRUEBA = ("Haiga sido como haiga sido, la niña estava contenta. Pienso de que es importante. "
                    "Habían muchas personas en la fiesta. Subimos arriba para ver el el paisaje.\n"
                    "Ayer no lo termine porque no sabía como hacerlo y la clase empezó alas 9:00.\n"
                    "Los alumnos va a escribir un ensayo porque el tarea es divertida.")


def _hay_zstd() -> bool:
    """El actualizador de Hunspell abre paquetes .tar.zst (hace falta en el .exe compilado)."""
    try:
        from compression import zstd  # noqa: F401
        return True
    except ImportError:
        return False


def _autoprueba(app, ventana, datos) -> int:
    """`DeusMachinaCorrector.exe --autoprueba`: comprueba sin mostrar la ventana que los motores,
    recursos y complementos de Qt funcionan (útil tras compilar). Deja un informe en autoprueba.json."""
    import json
    import time

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImageReader

    from .rutas import dir_ejecutable, dir_recursos, recurso
    from .ui import tema

    def esperar(segundos, condicion):
        limite = time.time() + segundos
        while time.time() < limite and not condicion():
            app.processEvents()
            time.sleep(0.02)
        return condicion()

    ventana.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    ventana.show()
    pagina = ventana.p_corrector
    lt_listo = esperar(120, lambda: ventana.servidor.estado not in ("iniciando", "apagado"))
    pagina.editor.reemplazar_todo(TEXTO_AUTOPRUEBA)
    pagina.analizar()
    esperar(90, lambda: pagina._trabajo_completo is None)
    esperar(1, lambda: False)
    conteo = pagina.editor.conteo()
    por_motor = pagina.editor.conteo_por_motor()
    formatos = {bytes(f).decode() for f in QImageReader.supportedImageFormats()}
    informe = {
        "version": APP_VERSION,
        "rutas": {"ejecutable": str(dir_ejecutable()), "recursos": str(dir_recursos()),
                  "motores": str(dir_motores()), "datos": str(datos)},
        "recursos_ok": recurso("logo_512.png").exists() and recurso("icons", "spellcheck.svg").exists(),
        "fuentes": [tema.FUENTE_TEXTO, tema.FUENTE_TITULOS],
        "formatos_imagen": sorted(formatos & {"jpg", "jpeg", "png", "svg", "ico"}),
        "hunspell": {"disponible": ventana.orto.disponible, "variante": ventana.orto.variante,
                     "version": ventana.orto.version_hunspell, "origen": ventana.orto.origen_hunspell,
                     "error": ventana.orto.error},
        "languagetool": {"estado": ventana.servidor.estado, "detalle": ventana.servidor.detalle,
                         "version": ventana.servidor.version, "listo_a_tiempo": lt_listo},
        "errores_por_categoria": conteo,
        "errores_por_motor": por_motor,
        "palabras": pagina._stats.palabras,
        "lexico": ventana.morfologia.disponible,
        "concordancia": sorted(e.h.texto for e in pagina.editor.errores_visibles()
                               if e.h.regla.startswith("CTX_CONCORDANCIA")),
        "zstd": _hay_zstd(),
    }
    # LanguageTool debe aportar algo propio (p. ej. «estava», «el el») y las reglas de contexto,
    # «termine», «como» y «alas»
    ok = (informe["recursos_ok"] and ventana.orto.disponible and ventana.servidor.estado == "listo"
          and conteo.get("ortografia", 0) >= 2 and conteo.get("gramatica", 0) >= 1
          and por_motor.get("languagetool", 0) >= 1 and por_motor.get("contexto", 0) >= 3
          and {"jpg", "svg"} <= formatos
          and informe["lexico"] and {"va", "el"} <= set(informe["concordancia"]) and informe["zstd"])
    informe["resultado"] = "OK" if ok else "FALLO"
    salida = datos / "autoprueba.json"
    salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Autoprueba: %s (%s)", informe["resultado"], salida)
    ventana.close()
    app.processEvents()
    return 0 if ok else 1
