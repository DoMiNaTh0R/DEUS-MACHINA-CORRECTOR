"""Ajustes (config.json) y palabras ignoradas (ignoradas.txt) en la carpeta de datos."""
import json
import logging
import os
import threading
from pathlib import Path

log = logging.getLogger(__name__)

AJUSTES_PREDETERMINADOS = {
    "variante": "es_MX",
    "tema": "sistema",                    # sistema | claro | oscuro
    "tam_fuente_editor": 15,
    "usar_languagetool": True,
    "lt_quisquilloso": False,
    "lt_memoria_mb": 1024,
    "revision_automatica": True,
    "ignorar_mayusculas": True,
    "estilo_redundancias": True,
    "estilo_repeticiones": True,
    "estilo_distancia_repeticion": 12,
    "estilo_oraciones_largas": False,
    "estilo_max_palabras_oracion": 40,
    "estilo_adverbios_mente": True,
    # Reglas de contexto propias
    "contexto_tildes": True,
    "contexto_puntuacion": True,
    "contexto_mayusculas": True,
    "contexto_expresiones": True,
    "contexto_numeros": True,
    "contexto_concordancia": True,
    # Actualización de Hunspell (se busca a lo más una vez por semana al abrir la app)
    "hunspell_buscar_actualizaciones": True,
    "hunspell_ultima_busqueda": 0.0,
    # Actualización de la propia app (también se busca a lo más una vez por semana)
    "app_buscar_actualizaciones": True,
    "app_ultima_busqueda": 0.0,
    "app_instalacion": "silencioso",      # silencioso | normal (con el asistente)
    "comillas_tipograficas": "",          # "" no sugerir | "angulares" «» | "inglesas" “”
    # Perfiles de palabras ignoradas (archivos en la carpeta «ignoradas»)
    "perfiles_activos": ["General"],
    "perfil_destino": "General",
    "categorias_visibles": [],            # vacío = todas
    "geometria_ventana": "",
    "divisor_corrector": [],
}


def escribir_atomico(ruta: Path, contenido: str):
    """Escribe en un temporal y lo reemplaza: el archivo nunca queda a medias."""
    temporal = ruta.with_name(ruta.name + ".tmp")
    with open(temporal, "w", encoding="utf-8", newline="\n") as f:
        f.write(contenido)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporal, ruta)


class Ajustes:
    def __init__(self, carpeta: Path):
        self.ruta = carpeta / "config.json"
        self._datos = dict(AJUSTES_PREDETERMINADOS)
        try:
            if self.ruta.exists():
                guardados = json.loads(self.ruta.read_text(encoding="utf-8"))
                if isinstance(guardados, dict):
                    self._datos.update({k: v for k, v in guardados.items() if k in AJUSTES_PREDETERMINADOS})
        except (OSError, ValueError) as e:
            log.warning("No se pudo leer %s (%s); se usan los ajustes predeterminados", self.ruta, e)

    def __getitem__(self, clave):
        return self._datos.get(clave, AJUSTES_PREDETERMINADOS.get(clave))

    def __setitem__(self, clave, valor):
        if clave not in AJUSTES_PREDETERMINADOS:
            raise KeyError(clave)
        self._datos[clave] = valor

    def guardar(self):
        try:
            escribir_atomico(self.ruta, json.dumps(self._datos, ensure_ascii=False, indent=2))
        except OSError as e:
            log.error("No se pudieron guardar los ajustes: %s", e)

    def restablecer(self):
        self._datos = dict(AJUSTES_PREDETERMINADOS)
        self.guardar()


class ListaIgnoradas:
    """Palabras o expresiones que nunca se marcan. Sin distinguir mayúsculas.

    ruta: el archivo .txt de la lista (o una carpeta: se usa su «ignoradas.txt»)."""

    def __init__(self, ruta: Path):
        self.ruta = ruta / "ignoradas.txt" if ruta.suffix.lower() != ".txt" else ruta
        self._lock = threading.Lock()
        self._palabras: dict[str, str] = {}      # clave normalizada -> forma original
        self.cargar()

    @property
    def nombre(self) -> str:
        return self.ruta.stem

    @staticmethod
    def normalizar(palabra: str) -> str:
        return " ".join(palabra.split()).casefold()

    def cargar(self):
        palabras = {}
        try:
            if self.ruta.exists():
                for linea in self.ruta.read_text(encoding="utf-8-sig").splitlines():
                    linea = " ".join(linea.split())
                    if linea and not linea.startswith("#"):
                        palabras.setdefault(self.normalizar(linea), linea)
        except OSError as e:
            log.error("No se pudo leer %s: %s", self.ruta, e)
        with self._lock:
            self._palabras = palabras

    def guardar(self):
        with self._lock:
            lineas = sorted(self._palabras.values(), key=str.casefold)
        try:
            escribir_atomico(self.ruta, "\n".join(lineas) + ("\n" if lineas else ""))
        except OSError as e:
            log.error("No se pudo guardar %s: %s", self.ruta, e)

    def contiene(self, palabra: str) -> bool:
        return self.normalizar(palabra) in self._palabras

    def agregar(self, palabra: str) -> bool:
        palabra = " ".join(palabra.split())
        if not palabra:
            return False
        with self._lock:
            clave = self.normalizar(palabra)
            if clave in self._palabras:
                return False
            self._palabras[clave] = palabra
        self.guardar()
        return True

    def agregar_varias(self, palabras) -> int:
        nuevas = 0
        with self._lock:
            for palabra in palabras:
                palabra = " ".join(str(palabra).split())
                if palabra and not palabra.startswith("#"):
                    clave = self.normalizar(palabra)
                    if clave not in self._palabras:
                        self._palabras[clave] = palabra
                        nuevas += 1
        if nuevas:
            self.guardar()
        return nuevas

    def quitar(self, palabras) -> int:
        quitadas = 0
        with self._lock:
            for palabra in palabras:
                if self._palabras.pop(self.normalizar(palabra), None) is not None:
                    quitadas += 1
        if quitadas:
            self.guardar()
        return quitadas

    def todas(self) -> list[str]:
        with self._lock:
            return sorted(self._palabras.values(), key=str.casefold)

    def __len__(self):
        return len(self._palabras)


# --------------------------------------------------------------------------
# Perfiles de palabras ignoradas
# --------------------------------------------------------------------------
PERFIL_GENERAL = "General"
_PROHIBIDOS_EN_NOMBRE = set(r'\/:*?"<>|')
_RESERVADOS_WINDOWS = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def nombre_de_perfil_valido(nombre: str) -> str:
    """Devuelve el nombre limpio o lanza ValueError con el motivo (se usa como nombre de archivo)."""
    nombre = " ".join(nombre.split()).strip(" .")
    if not nombre:
        raise ValueError("Escribe un nombre.")
    if len(nombre) > 40:
        raise ValueError("Usa como mucho 40 caracteres.")
    if any(c in _PROHIBIDOS_EN_NOMBRE or ord(c) < 32 for c in nombre):
        raise ValueError(r'No puede llevar estos caracteres: \ / : * ? " < > |')
    if nombre.casefold() in _RESERVADOS_WINDOWS:
        raise ValueError("Ese nombre lo reserva Windows; elige otro.")
    return nombre


class PerfilesIgnoradas:
    """Listas de palabras ignoradas organizadas en perfiles («General», «Tesis», «Trabajo»...).

    Cada perfil es un .txt en la carpeta «ignoradas». Se ignoran las palabras de todos los
    perfiles activos a la vez; las que se añaden desde un error van al perfil de destino.
    Para los motores se comporta como una sola lista (contiene, agregar...).
    """

    def __init__(self, carpeta_datos: Path, ajustes: Ajustes):
        self.carpeta = carpeta_datos / "ignoradas"
        self._ajustes = ajustes
        self._lock = threading.RLock()
        self._listas: dict[str, ListaIgnoradas] = {}
        self._activas: tuple[ListaIgnoradas, ...] = ()
        self._migrar(carpeta_datos)
        self.cargar()

    def _migrar(self, carpeta_datos: Path):
        """La lista única de la versión 1.0 (ignoradas.txt) pasa a ser el perfil «General»."""
        self.carpeta.mkdir(parents=True, exist_ok=True)
        antigua = carpeta_datos / "ignoradas.txt"
        general = self.carpeta / f"{PERFIL_GENERAL}.txt"
        if antigua.exists() and not general.exists():
            try:
                os.replace(antigua, general)
                log.info("Lista de ignoradas migrada al perfil «%s»", PERFIL_GENERAL)
            except OSError as e:
                log.error("No se pudo migrar %s: %s", antigua, e)
        if not any(self.carpeta.glob("*.txt")):
            general.touch()

    def cargar(self):
        with self._lock:
            self._listas = {}
            for ruta in sorted(self.carpeta.glob("*.txt"), key=lambda r: r.stem.casefold()):
                self._listas[ruta.stem] = ListaIgnoradas(ruta)
            self._actualizar_activas()

    def _actualizar_activas(self):
        activos = [n for n in (self._ajustes["perfiles_activos"] or []) if n in self._listas]
        if list(self._ajustes["perfiles_activos"] or []) != activos:
            self._ajustes["perfiles_activos"] = activos
        if self._ajustes["perfil_destino"] not in self._listas:
            self._ajustes["perfil_destino"] = activos[0] if activos else self.perfiles()[0]
        self._activas = tuple(self._listas[n] for n in activos)

    # --- Perfiles ---
    def perfiles(self) -> list[str]:
        with self._lock:
            nombres = sorted(self._listas, key=str.casefold)
        if PERFIL_GENERAL in nombres:                      # «General» siempre primero
            nombres.remove(PERFIL_GENERAL)
            nombres.insert(0, PERFIL_GENERAL)
        return nombres

    def lista(self, nombre: str) -> ListaIgnoradas | None:
        return self._listas.get(nombre)

    def activos(self) -> list[str]:
        return [l.nombre for l in self._activas]

    def establecer_activos(self, nombres):
        with self._lock:
            self._ajustes["perfiles_activos"] = [n for n in self.perfiles() if n in set(nombres)]
            self._actualizar_activas()
        self._ajustes.guardar()

    @property
    def destino(self) -> str:
        return self._ajustes["perfil_destino"]

    def establecer_destino(self, nombre: str):
        if nombre in self._listas:
            self._ajustes["perfil_destino"] = nombre
            self._ajustes.guardar()

    def crear(self, nombre: str, copiar_de: str | None = None) -> str:
        nombre = nombre_de_perfil_valido(nombre)
        with self._lock:
            if any(n.casefold() == nombre.casefold() for n in self._listas):
                raise ValueError(f"Ya existe un perfil llamado «{nombre}».")
            ruta = self.carpeta / f"{nombre}.txt"
            lista = ListaIgnoradas(ruta)
            if copiar_de and copiar_de in self._listas:
                lista.agregar_varias(self._listas[copiar_de].todas())
            lista.guardar()
            self._listas[nombre] = lista
        return nombre

    def renombrar(self, viejo: str, nuevo: str) -> str:
        nuevo = nombre_de_perfil_valido(nuevo)
        with self._lock:
            if viejo not in self._listas:
                raise ValueError("Ese perfil ya no existe.")
            if nuevo != viejo and any(n.casefold() == nuevo.casefold() for n in self._listas if n != viejo):
                raise ValueError(f"Ya existe un perfil llamado «{nuevo}».")
            ruta_nueva = self.carpeta / f"{nuevo}.txt"
            os.replace(self._listas[viejo].ruta, ruta_nueva)
            del self._listas[viejo]
            self._listas[nuevo] = ListaIgnoradas(ruta_nueva)
            self._ajustes["perfiles_activos"] = [nuevo if n == viejo else n for n in self._ajustes["perfiles_activos"]]
            if self._ajustes["perfil_destino"] == viejo:
                self._ajustes["perfil_destino"] = nuevo
            self._actualizar_activas()
        self._ajustes.guardar()
        return nuevo

    def eliminar(self, nombre: str):
        with self._lock:
            if nombre not in self._listas:
                return
            if len(self._listas) == 1:
                raise ValueError("Tiene que quedar al menos un perfil.")
            ruta = self._listas.pop(nombre).ruta
            try:
                ruta.unlink()
            except OSError as e:
                self._listas[nombre] = ListaIgnoradas(ruta)
                raise ValueError(f"No se pudo borrar el archivo: {e}") from None
            self._ajustes["perfiles_activos"] = [n for n in self._ajustes["perfiles_activos"] if n != nombre]
            self._actualizar_activas()
        self._ajustes.guardar()

    # --- Lo que usan los motores: todas las listas activas como una sola ---
    def contiene(self, palabra: str) -> bool:
        clave = ListaIgnoradas.normalizar(palabra)
        return any(clave in l._palabras for l in self._activas)

    def agregar(self, palabra: str) -> bool:
        """Añade al perfil de destino (y lo activa si no lo estaba, para que se note el cambio)."""
        lista = self._listas.get(self.destino)
        if lista is None:
            return False
        nueva = lista.agregar(palabra)
        if self.destino not in self.activos():
            self.establecer_activos(self.activos() + [self.destino])
        return nueva

    def __len__(self):
        return sum(len(l) for l in self._activas)
