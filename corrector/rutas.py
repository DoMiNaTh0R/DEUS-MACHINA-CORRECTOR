"""
Rutas de la app, válidas al ejecutar el .py y al compilar con PyInstaller o Nuitka.

- Recursos (assets\\): van dentro del paquete compilado.
- Motores (engines\\): carpeta junto al .exe (pesan ~180 MB; no conviene meterlos
  dentro de un onefile porque se extraerían en cada arranque).
- Datos del usuario (ajustes, palabras ignoradas, registros): %LOCALAPPDATA%\\DEUS MACHINA\\CorrectorTextosLocal.
  DEUS MACHINA la comparten otras apps del autor: de ahí solo se toca la carpeta de esta.
"""
import os
import shutil
import sys
from pathlib import Path

from . import APP_EDITOR, APP_ID

_RAIZ_FUENTE = Path(__file__).resolve().parent.parent


def es_nuitka() -> bool:
    return "__compiled__" in globals()


def congelado() -> bool:
    return bool(getattr(sys, "frozen", False)) or es_nuitka()


def dir_recursos() -> Path:
    """Carpeta que contiene assets\\ (PyInstaller la extrae en sys._MEIPASS)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return _RAIZ_FUENTE


def dir_ejecutable() -> Path:
    """Carpeta real del .exe (o del proyecto al ejecutar el código fuente)."""
    if getattr(sys, "frozen", False):                      # PyInstaller
        return Path(sys.executable).resolve().parent
    compilado = globals().get("__compiled__")
    if compilado is not None:                              # Nuitka
        contenedora = getattr(compilado, "containing_dir", None)
        if contenedora:
            return Path(contenedora)
        return Path(sys.argv[0]).resolve().parent
    return _RAIZ_FUENTE


def recurso(*partes: str) -> Path:
    return dir_recursos().joinpath("assets", *partes)


def dir_motores() -> Path | None:
    """Carpeta engines\\ con LanguageTool, Java, Hunspell y diccionarios."""
    candidatos = []
    if os.environ.get("CORRECTOR_MOTORES"):
        candidatos.append(Path(os.environ["CORRECTOR_MOTORES"]))
    candidatos += [dir_ejecutable() / "engines", dir_recursos() / "engines", _RAIZ_FUENTE / "engines"]
    for carpeta in candidatos:
        if carpeta.is_dir():
            return carpeta
    return None


def _local() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")


def dir_datos() -> Path:
    """Carpeta escribible del usuario (se puede cambiar con la variable CORRECTOR_DATOS)."""
    propia = os.environ.get("CORRECTOR_DATOS")
    base = Path(propia) if propia else _local() / APP_EDITOR / APP_ID
    base.mkdir(parents=True, exist_ok=True)
    return base


def _pasar(origen: Path, destino: Path):
    """Mueve lo de origen a destino sin pisar nada: lo que ya exista en destino se queda como está, y lo
    viejo no se toca."""
    for cosa in list(origen.iterdir()):
        nueva = destino / cosa.name
        try:
            if not nueva.exists():
                shutil.move(str(cosa), str(nueva))
            elif cosa.is_dir() and nueva.is_dir():
                _pasar(cosa, nueva)
        except OSError:
            pass                                   # en uso: por ejemplo, la versión anterior sigue abierta
    try:
        origen.rmdir()                             # solo si quedó vacía
    except OSError:
        pass


def mudar_datos() -> str:
    """Hasta la primera 1.3.0 los datos iban en %LOCALAPPDATA%\\CorrectorTextosLocal: al abrir la app se pasan
    a la carpeta de dir_datos(). Devuelve qué hizo, para el registro («» si no había nada que mudar)."""
    vieja, nueva = _local() / APP_ID, _local() / APP_EDITOR / APP_ID
    if os.environ.get("CORRECTOR_DATOS") or not vieja.is_dir():
        return ""
    for sobra in ("cache", "tmp"):                 # la app los vuelve a crear
        shutil.rmtree(vieja / sobra, ignore_errors=True)
    try:
        nueva.parent.mkdir(parents=True, exist_ok=True)
        try:
            if nueva.is_dir():
                nueva.rmdir()                      # solo si está vacía
            vieja.rename(nueva)                    # de un solo paso
        except OSError:                            # ya tiene algo, o hay un archivo abierto: uno por uno
            nueva.mkdir(exist_ok=True)
            _pasar(vieja, nueva)
    except OSError as e:
        return f"No se pudieron pasar los datos de «{vieja}» a «{nueva}»: {e}"
    if vieja.exists():
        return f"Los datos se pasaron a «{nueva}»; en «{vieja}» quedó lo que ya existía allí o estaba en uso."
    return f"Los datos se pasaron de «{vieja}» a «{nueva}»."


def ruta_corta(ruta: Path | str) -> str:
    """Ruta 8.3 de Windows (sin espacios ni acentos); si no existe, la original."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(str(ruta), buf, 1024):
            return buf.value
    except Exception:
        pass
    return str(ruta)
