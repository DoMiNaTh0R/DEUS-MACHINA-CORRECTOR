"""Ventana principal: barra lateral, páginas y coordinación de los motores."""
import logging
import os
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QByteArray, QObject, QProcess, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QIcon, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                             QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from .. import APP_NOMBRE, APP_ROTULO, APP_VERSION, actualizador_hunspell
from ..config import Ajustes, PerfilesIgnoradas
from ..motores.analizador import Analizador
from ..motores.contexto import ReglasContexto
from ..motores.estilo import AnalizadorEstilo
from ..motores.hunspell import VARIANTES, CorrectorOrtografico, _Hunspell, carpeta_actualizaciones
from ..motores.languagetool import APAGADO, ERROR, INICIANDO, LISTO, NO_DISPONIBLE, ServidorLT, idioma_lt
from ..motores.morfologia import Morfologia
from ..rutas import dir_motores, recurso
from . import tema
from .actualizacion import ActualizacionApp
from .iconos import pixmap_punto
from .pagina_acerca import PaginaAcerca
from .pagina_ajustes import MEMORIAS, PaginaAjustes, memoria_fisica_mb, texto_memoria
from .pagina_corrector import PaginaCorrector
from .pagina_ignoradas import PaginaIgnoradas
from .widgets import Toast, actualizar_iconos, boton, poner_icono

log = logging.getLogger(__name__)

PAGINAS = [("Corrector", "edit_note"), ("Palabras ignoradas", "block"), ("Ajustes", "settings"),
           ("Acerca de", "info")]
AJUSTES_QUE_REANALIZAN = {"variante", "usar_languagetool", "lt_quisquilloso", "ignorar_mayusculas",
                          "estilo_redundancias", "estilo_repeticiones", "estilo_distancia_repeticion",
                          "estilo_oraciones_largas", "estilo_max_palabras_oracion", "estilo_adverbios_mente",
                          "contexto_tildes", "contexto_puntuacion", "contexto_mayusculas",
                          "contexto_expresiones", "contexto_numeros", "contexto_concordancia",
                          "comillas_tipograficas"}


class _Puente(QObject):
    """Lleva al hilo de la interfaz los avisos que llegan desde hilos de fondo."""
    estadoLT = Signal(str, str)
    hunspell = Signal(str, object)          # «busqueda» | «progreso» | «instalacion», datos


class VentanaPrincipal(QMainWindow):
    def __init__(self, app, carpeta_datos):
        super().__init__()
        self.app = app
        self.carpeta_datos = carpeta_datos
        self.setWindowTitle(f"{APP_NOMBRE} {APP_VERSION}")
        self.setWindowIcon(QIcon(str(recurso("app.ico"))))
        self.setMinimumSize(QSize(1080, 660))

        # --- Servicios ---
        self.ajustes = Ajustes(carpeta_datos)
        self.ignoradas = PerfilesIgnoradas(carpeta_datos, self.ajustes)
        motores = dir_motores()
        self.orto = CorrectorOrtografico(motores)
        if not self.orto.cargar(self.ajustes["variante"]):
            log.error("Hunspell no disponible: %s", self.orto.error)
        elif self.orto.variante != self.ajustes["variante"]:
            self.ajustes["variante"] = self.orto.variante
        self._puente = _Puente()
        self._puente.estadoLT.connect(self._estado_lt)
        self._puente.hunspell.connect(self._respuesta_hunspell)
        self._hunspell_ocupado = False
        self._hunspell_reinicio = False           # ya hay una versión nueva instalada: falta reiniciar
        self._hunspell_disponible = None
        self.servidor = ServidorLT(motores, carpeta_datos, self._puente.estadoLT.emit)
        self.servidor.memoria_mb = int(self.ajustes["lt_memoria_mb"])
        self.servidor.idioma_calentar = idioma_lt(self.ajustes["variante"])
        # Sin diccionario no se puede saber si la raíz de un adverbio en -mente es una palabra real
        self.estilo = AnalizadorEstilo(lambda palabra: self.orto.disponible and self.orto.es_correcta(palabra))
        self.morfologia = Morfologia(motores)
        self.contexto = ReglasContexto(self.orto.es_correcta, self.orto.nombres_propios, self.morfologia)
        self.analizador = Analizador(self.orto, self.servidor, self.estilo, self.ignoradas, self.contexto)
        self.analizador.morfologia = self.morfologia
        self._estado_anterior_lt = APAGADO
        self._reinicios_automaticos = 0

        self.tema = tema.GestorTema(app, self.ajustes["tema"], int(self.ajustes["tam_fuente_editor"]))

        # --- Interfaz ---
        central = QWidget()
        raiz = QHBoxLayout(central)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(self._crear_barra_lateral())
        self.paginas = QStackedWidget()
        self.paginas.setObjectName("paginas")
        self.p_corrector = PaginaCorrector(self.ajustes, self.ignoradas, self.orto, self.servidor, self.analizador)
        self.p_ignoradas = PaginaIgnoradas(self.ignoradas)
        self.actualizacion = ActualizacionApp(self, self.ajustes, carpeta_datos)
        self.p_ajustes = self._crear_pagina_ajustes()
        self.p_acerca = PaginaAcerca()
        for pagina in (self.p_corrector, self.p_ignoradas, self.p_ajustes, self.p_acerca):
            self.paginas.addWidget(pagina)
        raiz.addWidget(self.paginas, 1)
        self.setCentralWidget(central)
        self.toast = Toast(central)

        # --- Conexiones ---
        self.p_corrector.aviso.connect(self.avisar)
        self.p_ignoradas.aviso.connect(self.avisar)
        self.p_ignoradas.palabrasAgregadas.connect(self.p_corrector.quitar_marcas_ignoradas)
        self.p_ignoradas.listaReducida.connect(self._programar_reanalisis)
        self.p_ignoradas.perfilesCambiados.connect(self.p_corrector.actualizar_perfiles)
        self.p_corrector.perfilesCambiados.connect(lambda: self.p_ignoradas.refrescar())
        self.p_corrector.administrarPerfiles.connect(lambda: self._ir_a(1))
        self._t_reanalisis = QTimer(self, singleShot=True, interval=500,
                                    timeout=self.p_corrector.reanalizar_si_hay_resultados)
        self.tema.cambiado.connect(self._tema_cambiado)
        # Memoria de LanguageTool: se revisa al terminar cada análisis y, en Ajustes, cada 2 s
        self.analizador.terminado.connect(self._analisis_terminado)
        self._t_memoria = QTimer(self, interval=2000, timeout=self._mostrar_memoria_en_ajustes)
        self._t_memoria.start()
        self._nivel_memoria_avisado = "ok"

        self.tema.aplicar()
        self._ir_a(0)
        self._restaurar_geometria()
        self._estado_lt(APAGADO, "")
        self.actualizacion.al_abrir()
        if self.ajustes["usar_languagetool"]:
            QTimer.singleShot(250, self.servidor.iniciar)

    # ------------------------------------------------------------------
    # Barra lateral
    # ------------------------------------------------------------------
    def _crear_barra_lateral(self) -> QFrame:
        barra = QFrame()
        barra.setObjectName("barraLateral")
        barra.setFixedWidth(tema.ANCHO_BARRA_LATERAL)
        capa = QVBoxLayout(barra)
        capa.setContentsMargins(0, tema.ESP_LG - 4, 0, tema.ESP_MD)
        capa.setSpacing(2)

        marca = QHBoxLayout()
        marca.setContentsMargins(tema.ESP_MD, 0, tema.ESP_MD, 0)
        marca.setSpacing(tema.ESP_SM + 4)
        logo = QLabel()
        mapa = QPixmap(str(recurso("logo_256.png"))).scaled(80, 80, Qt.AspectRatioMode.KeepAspectRatio,
                                                             Qt.TransformationMode.SmoothTransformation)
        mapa.setDevicePixelRatio(2.0)
        logo.setPixmap(mapa)
        marca.addWidget(logo)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        titulo = QLabel(APP_ROTULO[0])
        titulo.setObjectName("marcaTitulo")
        sub = QLabel(APP_ROTULO[1])
        sub.setObjectName("marcaSub")
        textos.addWidget(titulo)
        textos.addWidget(sub)
        marca.addLayout(textos, 1)
        capa.addLayout(marca)
        capa.addSpacing(tema.ESP_LG)

        self._nav = QButtonGroup(self)
        self._nav.setExclusive(True)
        self._botones_nav: list[QPushButton] = []
        for i, (texto, _icono) in enumerate(PAGINAS):
            b = QPushButton(texto)
            b.setProperty("nav", True)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self._nav.addButton(b, i)
            self._botones_nav.append(b)
            capa.addWidget(b)
        self._nav.idClicked.connect(self._ir_a)
        capa.addStretch()

        estado = QVBoxLayout()
        estado.setContentsMargins(tema.ESP_MD, 0, tema.ESP_MD, tema.ESP_SM)
        estado.setSpacing(tema.ESP_XS + 2)
        self._punto_orto, self._texto_orto = QLabel(), QLabel()
        self._punto_lt, self._texto_lt = QLabel(), QLabel()
        for punto, texto in ((self._punto_orto, self._texto_orto), (self._punto_lt, self._texto_lt)):
            fila = QHBoxLayout()
            fila.setSpacing(tema.ESP_SM)
            texto.setObjectName("estadoMotor")
            texto.setWordWrap(True)
            fila.addWidget(punto, 0, Qt.AlignmentFlag.AlignTop)
            fila.addWidget(texto, 1)
            estado.addLayout(fila)
        capa.addLayout(estado)

        self.b_tema = boton("Tema oscuro", "dark_mode", "fantasma", "Cambiar entre tema claro y oscuro")
        self.b_tema.setStyleSheet("text-align: left;")
        self.b_tema.clicked.connect(self._alternar_tema)
        fila_tema = QHBoxLayout()
        fila_tema.setContentsMargins(tema.ESP_SM, 0, tema.ESP_SM, 0)
        fila_tema.addWidget(self.b_tema)
        capa.addLayout(fila_tema)
        return barra

    def _ir_a(self, indice: int):
        self.paginas.setCurrentIndex(indice)
        for i, b in enumerate(self._botones_nav):
            b.setChecked(i == indice)
            poner_icono(b, PAGINAS[i][1], "primario" if i == indice else "suave", 20)
        if indice == 0:
            self.p_corrector.editor.setFocus()
        else:
            self.p_corrector.tarjeta.ocultar()
        if indice == 1:
            self.p_ignoradas.refrescar()

    def _ver_comparacion(self):
        self._ir_a(self.paginas.indexOf(self.p_acerca))
        self.p_acerca.mostrar_comparacion()

    def _crear_pagina_ajustes(self) -> PaginaAjustes:
        pagina = PaginaAjustes(self.ajustes, self.orto.variantes_disponibles() or list(VARIANTES),
                               self.carpeta_datos)
        pagina.cambiado.connect(self._ajuste_cambiado)
        pagina.reiniciarMotor.connect(self._reiniciar_motor)
        pagina.restablecer.connect(self._restablecer_ajustes)
        pagina.buscarHunspell.connect(lambda: self._buscar_hunspell(manual=True))
        pagina.actualizarHunspell.connect(self._actualizar_hunspell)
        pagina.reiniciarApp.connect(self._reiniciar_app)
        pagina.verComparacion.connect(self._ver_comparacion)
        pagina.mostrar_estado_lt(self.servidor.estado, self.servidor.detalle)
        pagina.mostrar_hunspell(self._texto_hunspell(), actualizar=False, reiniciar=False, ocupado=False)
        self.actualizacion.conectar(pagina)
        # Una vez por semana, unos segundos después de abrir (nunca en las pruebas automáticas)
        ultima = float(self.ajustes["hunspell_ultima_busqueda"] or 0)
        if self.ajustes["hunspell_buscar_actualizaciones"] and time.time() - ultima > 7 * 86400 and \
                "--autoprueba" not in sys.argv and os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            QTimer.singleShot(8000, lambda: self._buscar_hunspell(manual=False))
        return pagina

    # ------------------------------------------------------------------
    # Actualización de Hunspell (actualizador_hunspell.py)
    # ------------------------------------------------------------------
    def _texto_hunspell(self) -> str:
        if not self.orto.disponible:
            return "Hunspell no está disponible."
        origen = "actualizado desde la app" if self.orto.origen_hunspell == "actualizada" else "incluido con la app"
        return f"Usando Hunspell {self.orto.version_hunspell or '?'} ({origen})."

    def _buscar_hunspell(self, manual: bool):
        if self._hunspell_ocupado:
            return
        self._hunspell_ocupado = True
        self.p_ajustes.mostrar_hunspell(f"{self._texto_hunspell()} Buscando versiones nuevas…",
                                        actualizar=False, reiniciar=self._hunspell_reinicio, ocupado=True)

        def trabajo():
            try:
                resultado = actualizador_hunspell.buscar()
            except Exception as e:                # sin internet, repositorio caído…
                resultado = e
            self._puente.hunspell.emit("busqueda", (resultado, manual))
        threading.Thread(target=trabajo, name="buscar-hunspell", daemon=True).start()

    def _actualizar_hunspell(self):
        disponible = self._hunspell_disponible
        if disponible is None or self._hunspell_ocupado:
            return
        self._hunspell_ocupado = True
        self.p_ajustes.mostrar_hunspell(f"Descargando Hunspell {disponible.version}…",
                                        actualizar=True, reiniciar=False, ocupado=True)

        def trabajo():
            try:
                base = carpeta_actualizaciones()
                carpeta = actualizador_hunspell.instalar(
                    disponible, base, lambda texto: self._puente.hunspell.emit("progreso", texto))
                self._puente.hunspell.emit("progreso", "Probando la versión nueva…")
                ok = actualizador_hunspell.probar_en_proceso_aparte(carpeta)
                actualizador_hunspell.limpiar_viejas(base, en_uso=_Hunspell.carpeta)
                resultado = (ok, disponible.version)
            except Exception as e:
                log.exception("No se pudo actualizar Hunspell")
                resultado = e
            self._puente.hunspell.emit("instalacion", resultado)
        threading.Thread(target=trabajo, name="instalar-hunspell", daemon=True).start()

    def _respuesta_hunspell(self, tipo: str, datos):
        actual = self.orto.version_hunspell or "0"
        if tipo == "progreso":
            self.p_ajustes.mostrar_hunspell(str(datos), actualizar=True, reiniciar=False, ocupado=True)
            return
        self._hunspell_ocupado = False
        if tipo == "busqueda":
            resultado, manual = datos
            self.ajustes["hunspell_ultima_busqueda"] = time.time()
            self.ajustes.guardar()
            if isinstance(resultado, Exception):
                self.p_ajustes.mostrar_hunspell(f"{self._texto_hunspell()} {resultado}", actualizar=False,
                                                reiniciar=self._hunspell_reinicio, ocupado=False)
                if manual:
                    if isinstance(resultado, actualizador_hunspell.SinCompilar):
                        self.avisar("No hay un Hunspell nuevo compilado para Windows.", "info", "primario")
                    else:
                        self.avisar("No se pudo buscar la actualización de Hunspell (¿hay internet?).", "error", "peligro")
                return
            self._hunspell_disponible = resultado
            nueva = actualizador_hunspell.comparar(resultado.version, actual) > 0 and not self._hunspell_reinicio
            if nueva:
                texto = f"{self._texto_hunspell()} Hay una versión nueva para Windows: Hunspell {resultado.version}."
            else:
                texto = f"{self._texto_hunspell()} Es la más reciente compilada para Windows."
            if resultado.publicada and actualizador_hunspell.comparar(resultado.publicada, resultado.version) > 0:
                texto += (f" La última publicada es la {resultado.publicada}; cuando la compilen para Windows "
                          "aparecerá aquí.")
            self.p_ajustes.mostrar_hunspell(texto, actualizar=nueva, reiniciar=self._hunspell_reinicio, ocupado=False)
            if nueva and not manual:
                self.avisar(f"Hay una versión nueva de Hunspell ({resultado.version}): puedes instalarla en Ajustes.",
                            "download", "primario")
        elif tipo == "instalacion":
            if isinstance(datos, Exception):
                self.p_ajustes.mostrar_hunspell(f"No se pudo actualizar: {datos}", actualizar=True,
                                                reiniciar=False, ocupado=False)
                self.avisar("No se pudo actualizar Hunspell.", "error", "peligro")
                return
            ok, version = datos
            if ok:
                self._hunspell_reinicio = True
                self.p_ajustes.mostrar_hunspell(
                    f"Hunspell {version} quedó instalado y probado. Reinicia la app para usarlo.",
                    actualizar=False, reiniciar=True, ocupado=False)
                self.avisar(f"Hunspell {version} instalado. Reinicia la app para usarlo.", "check_circle", "exito")
            else:
                self.p_ajustes.mostrar_hunspell(
                    f"Hunspell {version} no funcionó en esta PC: se sigue usando la {actual}.",
                    actualizar=False, reiniciar=False, ocupado=False)
                self.avisar(f"Hunspell {version} no pasó la prueba; no se usará.", "error", "peligro")

    def _reiniciar_app(self):
        """Abre otra vez la app (el .exe o main.py con pythonw) y cierra esta."""
        if getattr(sys, "frozen", False):
            programa, argumentos = sys.executable, []
        else:
            ejecutable = Path(sys.executable)
            pythonw = ejecutable.with_name("pythonw.exe")
            programa = str(pythonw if pythonw.exists() else ejecutable)
            argumentos = [str(Path(__file__).resolve().parents[2] / "main.py")]
        ok, _ = QProcess.startDetached(programa, argumentos, str(Path.cwd()))
        if ok:
            self.close()
        else:
            self.avisar("No se pudo reiniciar: ciérrala y ábrela de nuevo.", "error", "peligro")

    # ------------------------------------------------------------------
    # Estado de los motores
    # ------------------------------------------------------------------
    def _estado_lt(self, estado: str, detalle: str):
        p = tema.paleta()
        if self.orto.disponible:
            self._punto_orto.setPixmap(pixmap_punto(p.exito, 8))
            self._texto_orto.setText(f"Ortografía: {VARIANTES.get(self.orto.variante, self.orto.variante)}")
        else:
            self._punto_orto.setPixmap(pixmap_punto(p.peligro, 8))
            self._texto_orto.setText("Ortografía no disponible")
            self._texto_orto.setToolTip(self.orto.error)
        textos = {LISTO: ("Gramática lista", p.exito), INICIANDO: ("Cargando gramática…", p.aviso),
                  ERROR: ("Gramática con error", p.peligro), NO_DISPONIBLE: ("Gramática no instalada", p.peligro),
                  APAGADO: ("Gramática desactivada", p.texto_tenue)}
        texto, color = textos.get(estado, textos[APAGADO])
        self._punto_lt.setPixmap(pixmap_punto(color, 8))
        self._texto_lt.setText(texto)
        self._texto_lt.setToolTip(detalle)
        self.p_ajustes.mostrar_estado_lt(estado, detalle)

        # Sin memoria: reiniciarlo igual volvería a fallar con el mismo texto; se ofrece subirla
        if estado == ERROR and self.servidor.sin_memoria and self._estado_anterior_lt == LISTO:
            self._estado_anterior_lt = estado
            QTimer.singleShot(0, self._ofrecer_mas_memoria)
            return
        # Si el motor falla después de haber funcionado (se cerró o se congeló), se reinicia solo
        if (estado == ERROR and self._estado_anterior_lt == LISTO and self.ajustes["usar_languagetool"]
                and self._reinicios_automaticos < 2):
            self._reinicios_automaticos += 1
            log.warning("Reinicio automático de LanguageTool: %s", detalle)
            self.avisar("El motor gramatical dejó de responder; se está reiniciando.", "restart_alt", "suave")
            QTimer.singleShot(800, self.servidor.reiniciar)
        elif estado == LISTO and self._estado_anterior_lt == INICIANDO and self._reinicios_automaticos:
            self.p_corrector.reanalizar_si_hay_resultados()
        self._estado_anterior_lt = estado

    def _reiniciar_motor(self):
        self.servidor.memoria_mb = int(self.ajustes["lt_memoria_mb"])
        self._nivel_memoria_avisado = "ok"
        self.servidor.reiniciar()

    # ------------------------------------------------------------------
    # Memoria de LanguageTool
    # ------------------------------------------------------------------
    def _siguiente_memoria(self) -> int | None:
        actual = int(self.ajustes["lt_memoria_mb"])
        mayores = [m for m, _ in MEMORIAS if m > actual and m <= memoria_fisica_mb() // 2]
        return mayores[0] if mayores else None

    def _ofrecer_mas_memoria(self):
        actual = int(self.ajustes["lt_memoria_mb"])
        siguiente = self._siguiente_memoria()
        caja = QMessageBox(self)
        caja.setWindowTitle("LanguageTool se quedó sin memoria")
        caja.setIcon(QMessageBox.Icon.Warning)
        caja.setText(f"El motor gramatical se quedó sin memoria ({texto_memoria(actual)}) con este texto "
                     "y se cerró. La ortografía, el estilo y las reglas de contexto siguen funcionando.")
        subir = None
        if siguiente:
            caja.setInformativeText(f"¿Subirla a {texto_memoria(siguiente)} y volver a revisar? "
                                    "Se guarda en Ajustes y puedes cambiarla cuando quieras.")
            subir = caja.addButton(f"Subir a {texto_memoria(siguiente)}", QMessageBox.ButtonRole.AcceptRole)
        else:
            caja.setInformativeText("Ya tiene la máxima recomendada para esta PC. Prueba a revisar el texto "
                                    "por partes.")
        reiniciar = caja.addButton("Reiniciar igual", QMessageBox.ButtonRole.ActionRole)
        caja.addButton("Ahora no", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        if subir is not None and caja.clickedButton() is subir:
            indice = self.p_ajustes.memoria.findData(siguiente)
            self.p_ajustes.memoria.setCurrentIndex(indice)   # guarda el ajuste
            self._reiniciar_motor()
            self._reinicios_automaticos = 1                  # al quedar listo, se vuelve a revisar
        elif caja.clickedButton() is reiniciar:
            self._reiniciar_motor()
            self._reinicios_automaticos = 1

    def _analisis_terminado(self, *_):
        # Método de la ventana (no una lambda): así la señal, que llega de un hilo de fondo,
        # se atiende en el hilo de la interfaz, donde pueden usarse temporizadores
        QTimer.singleShot(1500, self._revisar_memoria)

    def _revisar_memoria(self):
        """Tras un análisis: si la memoria de LanguageTool quedó casi llena, se avisa una vez."""
        uso = self.servidor.uso_memoria()
        if uso is None or uso.nivel == "ok":
            return
        orden = {"ok": 0, "alto": 1, "critico": 2}
        if orden[uso.nivel] <= orden[self._nivel_memoria_avisado]:
            return
        self._nivel_memoria_avisado = uso.nivel
        siguiente = self._siguiente_memoria()
        consejo = f" Súbela a {texto_memoria(siguiente)} en Ajustes si revisas textos así de largos." if siguiente else ""
        self.toast.mostrar(f"LanguageTool usa {texto_memoria(uso.ocupada_mb)} de {texto_memoria(uso.maxima_mb)} "
                           f"de memoria.{consejo}", "memory", "aviso" if uso.nivel == "alto" else "peligro", 7000)

    def _mostrar_memoria_en_ajustes(self):
        if self.paginas.currentWidget() is self.p_ajustes and self.isVisible():
            self.p_ajustes.mostrar_memoria(self.servidor.uso_memoria())

    # ------------------------------------------------------------------
    # Ajustes
    # ------------------------------------------------------------------
    def _ajuste_cambiado(self, clave: str):
        valor = self.ajustes[clave]
        if clave == "variante":
            self.orto.cargar(valor)
            self.contexto.limpiar_cache()
            self.analizador.limpiar_cache()
            self.servidor.idioma_calentar = idioma_lt(valor)
            self._estado_lt(self.servidor.estado, self.servidor.detalle)
        elif clave == "usar_languagetool":
            if valor:
                self.servidor.iniciar()
            else:
                self.servidor.detener()
        elif clave == "lt_memoria_mb":
            self.servidor.memoria_mb = int(valor)
            if self.servidor.estado in (LISTO, INICIANDO):
                self.avisar("La nueva memoria se aplicará al reiniciar el motor.", "info", "suave")
        elif clave == "revision_automatica":
            self.p_corrector.editor.revision_automatica = bool(valor)
        elif clave == "tema":
            self.tema.configurar(modo=valor)
        elif clave == "tam_fuente_editor":
            self.tema.configurar(tam_editor=int(valor))
        if clave in AJUSTES_QUE_REANALIZAN:
            self._programar_reanalisis()

    def _programar_reanalisis(self):
        self._t_reanalisis.start()

    def _restablecer_ajustes(self):
        caja = QMessageBox(self)
        caja.setWindowTitle("Restablecer ajustes")
        caja.setIcon(QMessageBox.Icon.Question)
        caja.setText("¿Volver a los ajustes iniciales?")
        caja.setInformativeText("Tus perfiles de palabras ignoradas no se borran (vuelve a usarse solo «General»).")
        si = caja.addButton("Restablecer", QMessageBox.ButtonRole.AcceptRole)
        caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        if caja.clickedButton() is not si:
            return
        self.ajustes.restablecer()
        self.ignoradas.cargar()                 # vuelve a «General» como perfil activo
        self.p_ignoradas.refrescar()
        self.p_corrector.actualizar_perfiles()
        indice = self.paginas.indexOf(self.p_ajustes)
        self.paginas.removeWidget(self.p_ajustes)
        self.p_ajustes.deleteLater()
        self.p_ajustes = self._crear_pagina_ajustes()
        self.paginas.insertWidget(indice, self.p_ajustes)
        self.paginas.setCurrentIndex(indice)
        self.orto.cargar(self.ajustes["variante"])
        self.contexto.limpiar_cache()
        self.analizador.limpiar_cache()
        self.servidor.memoria_mb = int(self.ajustes["lt_memoria_mb"])
        self.p_corrector.editor.revision_automatica = self.ajustes["revision_automatica"]
        self.p_corrector.filtro.setEnabled(True)
        for chip in self.p_corrector.filtro.chips.values():
            chip.setChecked(True)
        self.tema.configurar(modo=self.ajustes["tema"], tam_editor=int(self.ajustes["tam_fuente_editor"]))
        if self.servidor.estado in (APAGADO, ERROR):
            self.servidor.iniciar()
        self._programar_reanalisis()
        self.avisar("Ajustes restablecidos.", "check_circle", "exito")

    # ------------------------------------------------------------------
    # Tema
    # ------------------------------------------------------------------
    def _alternar_tema(self):
        nuevo = "claro" if tema.paleta().oscuro else "oscuro"
        indice = self.p_ajustes.tema.findData(nuevo)
        self.p_ajustes.tema.setCurrentIndex(indice)       # guarda el ajuste y aplica el tema

    def _tema_cambiado(self, paleta):
        actualizar_iconos()
        oscuro = paleta.oscuro
        self.b_tema.setText("Tema claro" if oscuro else "Tema oscuro")
        poner_icono(self.b_tema, "light_mode" if oscuro else "dark_mode", "suave")
        self.p_corrector.refrescar_tema()
        self.p_acerca.refrescar_tema()
        self._estado_lt(self.servidor.estado, self.servidor.detalle)
        tema.barra_de_titulo_oscura(self, oscuro)

    # ------------------------------------------------------------------
    def avisar(self, texto: str, nombre_icono: str = "check_circle", rol: str = "exito"):
        self.toast.mostrar(texto, nombre_icono, rol)

    def _restaurar_geometria(self):
        guardada = self.ajustes["geometria_ventana"]
        if guardada and self.restoreGeometry(QByteArray.fromBase64(guardada.encode("ascii"))):
            return
        pantalla = QGuiApplication.primaryScreen().availableGeometry()
        ancho = min(1440, int(pantalla.width() * 0.88))
        alto = min(900, int(pantalla.height() * 0.88))
        self.resize(ancho, alto)
        self.move(pantalla.center().x() - ancho // 2, pantalla.center().y() - alto // 2)

    def showEvent(self, evento):
        super().showEvent(evento)
        QTimer.singleShot(0, lambda: tema.barra_de_titulo_oscura(self, tema.paleta().oscuro))

    def moveEvent(self, evento):
        super().moveEvent(evento)
        self.p_corrector.reubicar_tarjeta()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self.p_corrector.reubicar_tarjeta()
        if self.toast.isVisible():
            self.toast.move((self.centralWidget().width() - self.toast.width()) // 2,
                            self.centralWidget().height() - self.toast.height() - tema.ESP_LG)

    def closeEvent(self, evento):
        self.p_corrector.tarjeta.ocultar()
        self.p_corrector.guardar_estado()
        self.ajustes["geometria_ventana"] = bytes(self.saveGeometry().toBase64()).decode("ascii")
        self.ajustes.guardar()
        self.analizador.cerrar()
        self.servidor.detener()
        self.orto.cerrar()
        super().closeEvent(evento)
