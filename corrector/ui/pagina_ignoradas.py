"""Página de palabras ignoradas: perfiles (cuáles se usan) y las palabras de cada uno."""
import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QHBoxLayout, QInputDialog,
                             QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QVBoxLayout, QWidget)

from ..config import PerfilesIgnoradas
from . import tema
from .widgets import Tarjeta, boton, etiqueta, poner_icono


def abrir_carpeta(ruta: Path):
    try:
        os.startfile(str(ruta))          # Explorador de Windows
    except OSError:
        pass


def _palabras(n: int) -> str:
    return f"{n} {'palabra' if n == 1 else 'palabras'}"


class PaginaIgnoradas(QWidget):
    palabrasAgregadas = Signal()        # hay palabras nuevas que ignorar: se quitan sus marcas
    listaReducida = Signal()           # hay palabras que ya no se ignoran: conviene volver a analizar
    perfilesCambiados = Signal()       # cambió qué perfiles hay o cuáles están activos
    aviso = Signal(str, str, str)

    def __init__(self, perfiles: PerfilesIgnoradas, parent=None):
        super().__init__(parent)
        self.setObjectName("pagina")
        self.perfiles = perfiles
        self._refrescando = False
        capa = QVBoxLayout(self)
        capa.setContentsMargins(tema.ESP_LG, tema.ESP_LG - 4, tema.ESP_LG, tema.ESP_LG)
        capa.setSpacing(tema.ESP_MD)
        capa.addWidget(etiqueta("Palabras ignoradas", "titulo-lg"))
        capa.addWidget(etiqueta(
            "Nombres propios, tecnicismos o palabras que usas a propósito: nunca se marcan como error "
            "(sin distinguir mayúsculas). Sepáralas en perfiles —uno para la escuela, otro para el trabajo…— "
            "y activa los que necesites en cada texto.", "suave", True))

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(tema.ESP_MD)

        # --- Perfiles ---
        t_perfiles = Tarjeta(margen=tema.ESP_MD, espacio=tema.ESP_SM + 4)
        t_perfiles.setMaximumWidth(340)
        t_perfiles.setMinimumWidth(260)
        t_perfiles.capa.addWidget(etiqueta("Perfiles", "titulo-sm"))
        t_perfiles.capa.addWidget(etiqueta("Se ignoran las palabras de todos los perfiles marcados.", "mini", True))
        self.lista_perfiles = QListWidget()
        self.lista_perfiles.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lista_perfiles.itemChanged.connect(self._perfil_marcado)
        self.lista_perfiles.currentItemChanged.connect(lambda *_: self._mostrar_palabras())
        t_perfiles.capa.addWidget(self.lista_perfiles, 1)
        botones = QHBoxLayout()
        botones.setSpacing(tema.ESP_XS)
        self.b_nuevo = boton("Nuevo", "add", None, "Crear un perfil vacío")
        self.b_duplicar = boton("Duplicar", "content_copy", None, "Crear un perfil con las mismas palabras")
        self.b_renombrar = boton("Renombrar", "edit_note", None, "Cambiar el nombre del perfil")
        self.b_eliminar = boton("Eliminar", "delete", "peligro", "Borrar el perfil y sus palabras")
        self.b_nuevo.clicked.connect(self._nuevo)
        self.b_duplicar.clicked.connect(self._duplicar)
        self.b_renombrar.clicked.connect(self._renombrar)
        self.b_eliminar.clicked.connect(self._eliminar)
        for b in (self.b_nuevo, self.b_duplicar):
            botones.addWidget(b)
        botones.addStretch()
        t_perfiles.capa.addLayout(botones)
        botones2 = QHBoxLayout()
        botones2.setSpacing(tema.ESP_XS)
        botones2.addWidget(self.b_renombrar)
        botones2.addWidget(self.b_eliminar)
        botones2.addStretch()
        t_perfiles.capa.addLayout(botones2)
        t_perfiles.capa.addWidget(etiqueta("Las palabras que añadas desde un error se guardan en:", "mini", True))
        self.destino = QComboBox()
        self.destino.currentIndexChanged.connect(self._destino_elegido)
        t_perfiles.capa.addWidget(self.destino)
        cuerpo.addWidget(t_perfiles)

        # --- Palabras del perfil elegido ---
        tarjeta = Tarjeta(margen=tema.ESP_MD, espacio=tema.ESP_SM + 4)
        self.titulo_palabras = etiqueta("", "titulo-sm")
        tarjeta.capa.addWidget(self.titulo_palabras)
        fila = QHBoxLayout()
        fila.setSpacing(tema.ESP_SM)
        self.nueva = QLineEdit()
        self.nueva.setPlaceholderText("Escribe una palabra o expresión y pulsa Enter")
        self.nueva.returnPressed.connect(self._agregar)
        self.b_agregar = boton("Añadir", "add", "primario")
        self.b_agregar.clicked.connect(self._agregar)
        fila.addWidget(self.nueva, 1)
        fila.addWidget(self.b_agregar)
        tarjeta.capa.addLayout(fila)

        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar en el perfil…")
        self.buscar.setClearButtonEnabled(True)
        accion = self.buscar.addAction(self.b_agregar.icon(), QLineEdit.ActionPosition.LeadingPosition)
        poner_icono(accion, "search", "suave")
        self.buscar.textChanged.connect(self._mostrar_palabras)
        tarjeta.capa.addWidget(self.buscar)

        self.lista = QListWidget()
        self.lista.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.lista.setSortingEnabled(False)
        self.lista.itemSelectionChanged.connect(self._seleccion)
        tarjeta.capa.addWidget(self.lista, 1)
        self.vacia = etiqueta("Este perfil está vacío.\nAñade palabras aquí o desde la tarjeta de un error "
                              "con «Añadir a ignoradas».", "suave", True)
        self.vacia.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tarjeta.capa.addWidget(self.vacia, 1)

        acciones = QHBoxLayout()
        acciones.setSpacing(tema.ESP_SM)
        self.contador = etiqueta("", "suave")
        self.b_quitar = boton("Quitar seleccionadas", "delete", "peligro")
        self.b_quitar.clicked.connect(self._quitar)
        self.b_importar = boton("Importar…", "upload", None, "Añadir palabras desde un archivo .txt (una por línea)")
        self.b_importar.clicked.connect(self._importar)
        self.b_exportar = boton("Exportar…", "download", None, "Guardar las palabras del perfil en un .txt")
        self.b_exportar.clicked.connect(self._exportar)
        self.b_carpeta = boton("Abrir carpeta", "folder_open", None, "Abrir la carpeta donde se guardan los perfiles")
        self.b_carpeta.clicked.connect(lambda: abrir_carpeta(self.perfiles.carpeta))
        acciones.addWidget(self.contador, 1)
        for b in (self.b_quitar, self.b_importar, self.b_exportar, self.b_carpeta):
            acciones.addWidget(b)
        tarjeta.capa.addLayout(acciones)
        cuerpo.addWidget(tarjeta, 1)
        capa.addLayout(cuerpo, 1)

        self.ruta = etiqueta(f"Cada perfil es un archivo de texto en: {self.perfiles.carpeta}", "mini", True)
        self.ruta.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        capa.addWidget(self.ruta)
        self.refrescar()

    # ------------------------------------------------------------------
    # Perfiles
    # ------------------------------------------------------------------
    def perfil_actual(self) -> str:
        item = self.lista_perfiles.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else self.perfiles.destino

    def refrescar(self, elegir: str | None = None):
        """Vuelve a leer los perfiles (al entrar en la página o tras cambiarlos)."""
        elegido = elegir or (self.perfil_actual() if self.lista_perfiles.count() else self.perfiles.destino)
        activos = set(self.perfiles.activos())
        self._refrescando = True
        self.lista_perfiles.clear()
        self.destino.clear()
        fila_elegida = 0
        for i, nombre in enumerate(self.perfiles.perfiles()):
            lista = self.perfiles.lista(nombre)
            item = QListWidgetItem(f"{nombre}  ·  {len(lista)}")
            item.setData(Qt.ItemDataRole.UserRole, nombre)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if nombre in activos else Qt.CheckState.Unchecked)
            item.setToolTip(f"{_palabras(len(lista))}. Marca la casilla para usar este perfil.")
            self.lista_perfiles.addItem(item)
            self.destino.addItem(nombre, nombre)
            if nombre == elegido:
                fila_elegida = i
        self.destino.setCurrentIndex(max(0, self.destino.findData(self.perfiles.destino)))
        self.lista_perfiles.setCurrentRow(fila_elegida)
        self._refrescando = False
        self.b_eliminar.setEnabled(self.lista_perfiles.count() > 1)
        self._mostrar_palabras()

    def _perfil_marcado(self, item: QListWidgetItem):
        if self._refrescando:
            return
        nombre = item.data(Qt.ItemDataRole.UserRole)
        antes = set(self.perfiles.activos())
        marcados = {self.lista_perfiles.item(i).data(Qt.ItemDataRole.UserRole)
                    for i in range(self.lista_perfiles.count())
                    if self.lista_perfiles.item(i).checkState() == Qt.CheckState.Checked}
        self.perfiles.establecer_activos(marcados)
        self.perfilesCambiados.emit()
        if nombre in marcados and nombre not in antes:
            self.palabrasAgregadas.emit()
            self.aviso.emit(f"Perfil «{nombre}» activado.", "check_circle", "exito")
        elif nombre in antes and nombre not in marcados:
            self.listaReducida.emit()
            self.aviso.emit(f"Perfil «{nombre}» desactivado: sus palabras se vuelven a revisar.", "info", "suave")

    def _destino_elegido(self):
        if not self._refrescando and self.destino.currentData():
            self.perfiles.establecer_destino(self.destino.currentData())
            self.perfilesCambiados.emit()

    def _pedir_nombre(self, titulo: str, inicial: str = "") -> str | None:
        nombre, ok = QInputDialog.getText(self, titulo, "Nombre del perfil (p. ej. «Tesis», «Trabajo»):",
                                          QLineEdit.EchoMode.Normal, inicial)
        return nombre if ok else None

    def _nuevo(self, copiar_de: str | None = None):
        nombre = self._pedir_nombre("Duplicar perfil" if copiar_de else "Nuevo perfil",
                                    f"{copiar_de} (copia)" if copiar_de else "")
        if nombre is None:
            return
        try:
            nombre = self.perfiles.crear(nombre, copiar_de)
        except (ValueError, OSError) as e:
            self.aviso.emit(str(e), "error", "peligro")
            return
        self.refrescar(elegir=nombre)
        self.perfilesCambiados.emit()
        self.aviso.emit(f"Perfil «{nombre}» creado. Márcalo para usarlo.", "check_circle", "exito")
        self.nueva.setFocus()

    def _duplicar(self):
        self._nuevo(copiar_de=self.perfil_actual())

    def _renombrar(self):
        viejo = self.perfil_actual()
        nombre = self._pedir_nombre("Renombrar perfil", viejo)
        if nombre is None or nombre == viejo:
            return
        try:
            nombre = self.perfiles.renombrar(viejo, nombre)
        except (ValueError, OSError) as e:
            self.aviso.emit(str(e), "error", "peligro")
            return
        self.refrescar(elegir=nombre)
        self.perfilesCambiados.emit()

    def _eliminar(self):
        nombre = self.perfil_actual()
        lista = self.perfiles.lista(nombre)
        if lista is None:
            return
        caja = QMessageBox(self)
        caja.setWindowTitle("Eliminar perfil")
        caja.setIcon(QMessageBox.Icon.Warning)
        caja.setText(f"¿Eliminar el perfil «{nombre}» y sus {_palabras(len(lista))}?")
        caja.setInformativeText("No se puede deshacer. Si quieres conservarlas, expórtalas antes.")
        si = caja.addButton("Eliminar", QMessageBox.ButtonRole.DestructiveRole)
        caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        if caja.clickedButton() is not si:
            return
        estaba_activo = nombre in self.perfiles.activos()
        try:
            self.perfiles.eliminar(nombre)
        except ValueError as e:
            self.aviso.emit(str(e), "error", "peligro")
            return
        self.refrescar(elegir=self.perfiles.destino)
        self.perfilesCambiados.emit()
        if estaba_activo:
            self.listaReducida.emit()
        self.aviso.emit(f"Perfil «{nombre}» eliminado.", "delete", "suave")

    # ------------------------------------------------------------------
    # Palabras del perfil elegido
    # ------------------------------------------------------------------
    def _lista(self):
        return self.perfiles.lista(self.perfil_actual())

    def _perfil_activo(self) -> bool:
        return self.perfil_actual() in self.perfiles.activos()

    def _mostrar_palabras(self):
        lista = self._lista()
        nombre = self.perfil_actual()
        activo = self._perfil_activo()
        self.titulo_palabras.setText(f"Palabras de «{nombre}»" + ("" if activo else "  (perfil sin usar)"))
        filtro = self.buscar.text().strip().casefold()
        palabras = lista.todas() if lista else []
        visibles = [p for p in palabras if filtro in p.casefold()] if filtro else palabras
        self.lista.clear()
        self.lista.addItems(visibles)
        total = len(palabras)
        self.lista.setVisible(total > 0)
        self.vacia.setVisible(total == 0)
        texto = _palabras(total)
        if filtro:
            texto += f" · {len(visibles)} coinciden"
        self.contador.setText(texto)
        self._seleccion()

    def _actualizar_conteo_perfil(self):
        item = self.lista_perfiles.currentItem()
        lista = self._lista()
        if item and lista is not None:
            self._refrescando = True
            item.setText(f"{lista.nombre}  ·  {len(lista)}")
            self._refrescando = False

    def _seleccion(self):
        lista = self._lista()
        self.b_quitar.setEnabled(bool(self.lista.selectedItems()))
        self.b_exportar.setEnabled(bool(lista) and len(lista) > 0)

    def _agregar(self):
        palabra = " ".join(self.nueva.text().split())
        lista = self._lista()
        if not palabra or lista is None:
            return
        if lista.agregar(palabra):
            if self._perfil_activo():
                self.palabrasAgregadas.emit()
            self.aviso.emit(f"«{palabra}» añadida a «{lista.nombre}».", "check_circle", "exito")
        else:
            self.aviso.emit(f"«{palabra}» ya estaba en «{lista.nombre}».", "info", "suave")
        self.nueva.clear()
        self._mostrar_palabras()
        self._actualizar_conteo_perfil()

    def _quitar(self):
        lista = self._lista()
        palabras = [i.text() for i in self.lista.selectedItems()]
        if lista is not None and palabras and lista.quitar(palabras):
            self._mostrar_palabras()
            self._actualizar_conteo_perfil()
            if self._perfil_activo():
                self.listaReducida.emit()
            n = len(palabras)
            self.aviso.emit(f"Se {'quitó' if n == 1 else 'quitaron'} {_palabras(n)} de «{lista.nombre}».",
                            "delete", "suave")

    def _importar(self):
        lista = self._lista()
        if lista is None:
            return
        ruta, _ = QFileDialog.getOpenFileName(self, f"Importar palabras a «{lista.nombre}»", "",
                                              "Texto (*.txt);;Todos los archivos (*)")
        if not ruta:
            return
        try:
            lineas = Path(ruta).read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except OSError as e:
            self.aviso.emit(f"No se pudo leer el archivo: {e}", "error", "peligro")
            return
        nuevas = lista.agregar_varias(lineas)
        self._mostrar_palabras()
        self._actualizar_conteo_perfil()
        if nuevas and self._perfil_activo():
            self.palabrasAgregadas.emit()
        self.aviso.emit(f"Se importaron {_palabras(nuevas)} nuevas a «{lista.nombre}».", "check_circle", "exito")

    def _exportar(self):
        lista = self._lista()
        if lista is None:
            return
        ruta, _ = QFileDialog.getSaveFileName(self, f"Exportar «{lista.nombre}»", f"ignoradas_{lista.nombre}.txt",
                                              "Texto (*.txt)")
        if not ruta:
            return
        try:
            Path(ruta).write_text("\n".join(lista.todas()) + "\n", encoding="utf-8")
            self.aviso.emit("Perfil exportado.", "check_circle", "exito")
        except OSError as e:
            self.aviso.emit(f"No se pudo guardar: {e}", "error", "peligro")
