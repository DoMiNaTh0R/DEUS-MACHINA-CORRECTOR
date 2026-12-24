"""Actualización de la propia app desde Ajustes: busca, descarga y deja instalando la versión nueva.

El trabajo (GitHub, SHA-256, firma, instalador) está en corrector/actualizador_app.py; aquí va lo que se ve.
"""
import logging
import os
import sys
import threading
import time

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox

from .. import APP_AUTOR, APP_AUTOR_NOMBRE, APP_NOMBRE, APP_VERSION
from .. import actualizador_app as motor

log = logging.getLogger(__name__)

CADA = 7 * 86400                        # segundos entre búsquedas automáticas
MB = 1_000_000


class ActualizacionApp(QObject):
    _busqueda = Signal(object, bool)    # Publicada | None | Exception, manual
    _avance = Signal(int, int)
    _descarga = Signal(object)          # Path | Exception

    def __init__(self, ventana, ajustes, carpeta_datos):
        super().__init__(ventana)
        self.ventana, self.ajustes = ventana, ajustes
        self.datos = carpeta_datos
        self.carpeta = carpeta_datos / "actualizacion"
        self.pagina = None
        self.publicada: motor.Publicada | None = None
        self.instalador = None          # ya descargado y comprobado
        self._cancelar = threading.Event()
        self._ocupada = False
        self._estado = ("", "nada")
        self._busqueda.connect(self._buscada)
        self._avance.connect(self._descargando)
        self._descarga.connect(self._descargada)

    # ------------------------------------------------------------------
    def conectar(self, pagina):
        """Enlaza la página de Ajustes (que se vuelve a crear al restablecer los ajustes)."""
        self.pagina = pagina
        pagina.buscarApp.connect(lambda: self.buscar(manual=True))
        pagina.instalarApp.connect(self.instalar)
        pagina.cancelarApp.connect(self._cancelar.set)
        pagina.verVersion.connect(self.abrir_pagina)
        pagina.mostrar_app(self._estado[0] or f"Tienes la versión {APP_VERSION}.", self._estado[1])

    def _mostrar(self, texto: str, modo: str):
        self._estado = (texto, modo)
        self.pagina.mostrar_app(texto, modo)

    def al_abrir(self):
        """Quita instaladores viejos y, a lo más una vez por semana, busca (nunca en las pruebas automáticas)."""
        threading.Thread(target=motor.limpiar, args=(self.carpeta,), name="limpiar-actualizacion", daemon=True).start()
        ultima = float(self.ajustes["app_ultima_busqueda"] or 0)
        if self.ajustes["app_buscar_actualizaciones"] and not 0 <= time.time() - ultima < CADA and \
                "--autoprueba" not in sys.argv and os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            QTimer.singleShot(12000, lambda: self.buscar(manual=False))     # después del aviso de Hunspell

    def abrir_pagina(self):
        QDesktopServices.openUrl(QUrl(self.publicada.pagina if self.publicada else motor.PAGINA))

    # ------------------------------------------------------------------
    # Buscar
    # ------------------------------------------------------------------
    def buscar(self, manual: bool):
        if self._ocupada:
            return
        self._ocupada = True
        self._mostrar(f"Tienes la versión {APP_VERSION}. Buscando en GitHub…", "buscando")

        def trabajo():
            try:
                resultado = motor.buscar()
            except Exception as e:                # sin internet, GitHub caído…
                resultado = e
            self._busqueda.emit(resultado, manual)
        threading.Thread(target=trabajo, name="buscar-app", daemon=True).start()

    def _buscada(self, resultado, manual: bool):
        self._ocupada = False
        tengo = f"Tienes la versión {APP_VERSION}."
        if isinstance(resultado, Exception):
            log.info("No se pudo buscar una versión nueva de la app: %s", resultado)
            self._mostrar(f"{tengo} No se pudo buscar: {resultado}.", "nada")
            if manual:
                self.ventana.avisar("No se pudo buscar la versión nueva de la app.", "error", "peligro")
            return
        self.ajustes["app_ultima_busqueda"] = time.time()
        self.ajustes.guardar()
        self.publicada = resultado
        if resultado is None:
            self._mostrar(f"{tengo} Todavía no hay versiones publicadas en GitHub.", "nada")
            return
        diferencia = motor.comparar(resultado.version, APP_VERSION)
        if diferencia <= 0:
            self._mostrar(f"{tengo} Es la más reciente." if diferencia == 0 else
                          f"{tengo} Es más nueva que la última publicada ({resultado.version}).", "nada")
            return
        cuando = f", publicada el {resultado.fecha}" if resultado.fecha else ""
        texto = f"{tengo} Hay una versión nueva: {resultado.version}{cuando}"
        motivo = motor.impedimento(resultado)
        if motivo:
            self._mostrar(f"{texto}. {motivo}: descárgala desde su página de GitHub.", "pagina")
        else:
            self._mostrar(f"{texto} ({resultado.instalador.tamano / MB:.0f} MB).", "nueva")
        if not manual:
            self.ventana.toast.mostrar(f"Hay una versión nueva de {APP_NOMBRE} ({resultado.version}): "
                                       "puedes instalarla en Ajustes.", "download", "primario", 7000)

    # ------------------------------------------------------------------
    # Descargar e instalar
    # ------------------------------------------------------------------
    def instalar(self):
        if self._ocupada or self.publicada is None:
            return
        if self.instalador is not None:
            self._ofrecer()
            return
        self._ocupada = True
        self._cancelar.clear()
        self._mostrar(f"Descargando la versión {self.publicada.version}…", "descargando")
        self.pagina.barra_app.setValue(0)
        publicada, ultimo = self.publicada, [0.0]

        def avance(hecho, total):
            ahora = time.monotonic()
            if ahora - ultimo[0] > 0.1 or hecho == total:
                ultimo[0] = ahora
                self._avance.emit(hecho // 1000, total // 1000)     # en KB: un int de Qt no pasa de 2 GB

        def trabajo():
            try:
                resultado = motor.descargar(publicada, self.carpeta, avance, self._cancelar.is_set)
            except Exception as e:
                resultado = e
            self._descarga.emit(resultado)
        threading.Thread(target=trabajo, name="descargar-app", daemon=True).start()

    def _descargando(self, hecho: int, total: int):
        if not self._ocupada:
            return
        self.pagina.barra_app.setValue(round(hecho * 100 / max(1, total)))
        texto = f"Descargando la versión {self.publicada.version}: {hecho / 1000:.0f} de {total / 1000:.0f} MB."
        if hecho >= total:
            texto = "Comprobando el SHA-256 y la firma…"
        self._mostrar(texto, "descargando")

    def _descargada(self, resultado):
        self._ocupada = False
        version = self.publicada.version
        if isinstance(resultado, motor.Cancelada):
            self._mostrar(f"Descarga cancelada. Hay una versión nueva: {version}.", "nueva")
            return
        if isinstance(resultado, Exception):
            log.error("No se instaló la versión %s: %s", version, resultado)
            self._mostrar(f"No se instaló la versión {version}: {resultado}.", "nueva")
            self.ventana.avisar("No se pudo actualizar la app.", "error", "peligro")
            return
        self.instalador = resultado
        self._mostrar(f"La versión {version} está descargada y comprobada: coincide con el SHA-256 que publica "
                      f"GitHub y está firmada por {APP_AUTOR_NOMBRE} ({APP_AUTOR}).", "lista")
        self._ofrecer()

    def _ofrecer(self):
        silencioso = self.ajustes["app_instalacion"] != "normal"
        if not self._confirmar(silencioso):
            return
        try:
            motor.instalar_al_cerrar(self.instalador, self.publicada, silencioso, self.datos)
        except motor.ErrorActualizacion as e:
            self._mostrar(f"No se instaló la versión {self.publicada.version}: {e}.", "lista")
            self.ventana.avisar("No se pudo abrir el instalador.", "error", "peligro")
            return
        log.info("Se cierra la app para instalar la versión %s (%s)", self.publicada.version,
                 "silencioso" if silencioso else "con el asistente")
        self.ventana.close()

    def _confirmar(self, silencioso: bool) -> bool:
        caja = QMessageBox(self.ventana)
        caja.setWindowTitle(f"Instalar la versión {self.publicada.version}")
        caja.setIcon(QMessageBox.Icon.Question)
        caja.setText("La app se cerrará para instalar la versión nueva. ¿Continuar?")
        detalle = ("Windows pedirá permiso de administrador y se instalará sin más preguntas, con las mismas opciones "
                   "que ya tienes. Al terminar, la app se abre sola. Al instalarla aceptas la licencia (EULA) de la "
                   "versión nueva." if silencioso else
                   "Windows pedirá permiso de administrador y se abrirá el asistente de instalación.")
        if self.ventana.p_corrector.editor.toPlainText().strip():
            detalle += "\n\nEl texto del editor no se guarda: si lo necesitas, cópialo antes."
        caja.setInformativeText(detalle)
        si = caja.addButton("Cerrar e instalar", QMessageBox.ButtonRole.AcceptRole)
        caja.addButton("Ahora no", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        return caja.clickedButton() is si

    # ------------------------------------------------------------------
    def mostrar_resultado(self, argv: list[str]):
        """Cómo terminó la instalación, si la app se volvió a abrir después de ella."""
        hecho = motor.resultado(argv)
        if hecho is None:
            return
        version, codigo = hecho
        log.info("Instalación de la versión %s: código %s", version, codigo)
        if codigo == "0" and motor.comparar(version, APP_VERSION) == 0:
            self.ventana.toast.mostrar(f"{APP_NOMBRE} se actualizó a la versión {APP_VERSION}.", "check_circle",
                                       "exito", 7000)
            return
        motivo = motor.CODIGOS.get(codigo, f"el instalador terminó con el código {codigo}")
        QMessageBox.warning(self.ventana, "No se instaló la versión nueva",
                            f"No se instaló la versión {version}: {motivo}.\n\nSigues con la {APP_VERSION}. Puedes "
                            "intentarlo otra vez en Ajustes o descargarla desde GitHub.\n\nSi el instalador llegó a "
                            f"abrirse, los detalles están en {self.datos / 'logs' / 'instalacion.log'}")
