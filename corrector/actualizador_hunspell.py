"""
Busca e instala versiones nuevas de Hunspell (la DLL de la ortografía instantánea).

- Versión publicada: Hunspell solo publica el código fuente (github.com/hunspell/hunspell).
- DLL para Windows: las compila MSYS2 (repo.msys2.org) para MinGW-w64 de 64 bits, igual que la que
  trae la app. Del índice del repositorio salen la versión, el archivo y su SHA-256; cada paquete
  descargado se comprueba con él antes de usarlo. MSYS2 reparte los paquetes en ramas y los va
  retirando de las antiguas (en 2026 sacó Hunspell de «mingw64»): se miran varias, en orden.

Dónde se instala: en la carpeta de datos del usuario (%LOCALAPPDATA%\\DEUS MACHINA\\CorrectorTextosLocal\\motores\\
hunspell\\<versión>). Ahí se puede escribir sin permisos de administrador tanto si la app se abre
desde el .py como desde el .exe instalado en «Archivos de programa». Al abrir, la app usa la
versión más nueva entre la que trae (engines\\hunspell) y las instaladas ahí, siempre que haya
pasado la prueba de carga.

Solo se conecta a internet cuando se busca o se instala una actualización, y nunca envía texto.
"""
import hashlib
import io
import json
import logging
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from . import APP_ID, APP_VERSION

log = logging.getLogger(__name__)

REPO = "https://repo.msys2.org/mingw/"
# Ramas de MSYS2 donde buscar (nombre, prefijo de sus paquetes). Las tres sirven en Windows 10 y 11 de
# 64 bits; la primera es la que MSYS2 usa por omisión
RAMAS = [("ucrt64", "mingw-w64-ucrt-x86_64-"), ("clang64", "mingw-w64-clang-x86_64-"), ("mingw64", "mingw-w64-x86_64-")]
GITHUB = "https://api.github.com/repos/hunspell/hunspell/releases/latest"
# Donde suelen estar las DLL de las que depende libhunspell (se miran primero); si no aparecen ahí,
# se recorre el árbol de dependencias del índice (MSYS2 reorganiza estos paquetes de vez en cuando:
# con GCC 16, «cc-libs» quedó vacío y depende de «libgcc» y «libstdc++»)
DEPENDENCIAS = ["libstdc++", "libgcc", "libwinpthread"]
_SISTEMA = {"kernel32.dll", "msvcrt.dll", "user32.dll", "advapi32.dll", "ucrtbase.dll", "ws2_32.dll",
            "shell32.dll", "ole32.dll", "oleaut32.dll", "gdi32.dll", "bcrypt.dll", "ntdll.dll", "shlwapi.dll",
            "crypt32.dll", "secur32.dll", "version.dll", "winmm.dll", "comdlg32.dll", "rpcrt4.dll"}
_CABECERAS = {"User-Agent": f"{APP_ID}/{APP_VERSION} (busqueda de actualizaciones de Hunspell)"}


class ErrorActualizacion(Exception):
    pass


class SinCompilar(ErrorActualizacion):
    """MSYS2 respondió, pero ninguna de sus ramas tiene Hunspell."""


@dataclass
class Disponible:
    version: str                       # Hunspell compilado para Windows (MSYS2), p. ej. «1.7.5»
    paquete: str                       # versión del paquete, p. ej. «1.7.5-2»
    publicada: str = ""                # la última que publicó Hunspell (puede no estar compilada aún)
    indice: dict = field(default_factory=dict, repr=False)
    rama: str = "ucrt64"               # rama de MSYS2 de la que sale
    prefijo: str = "mingw-w64-ucrt-x86_64-"


def comparar(a: str, b: str) -> int:
    """-1, 0 o 1 comparando versiones «1.7.2» y «1.7.5» (lo que no son números se ignora)."""
    def partes(v):
        return [int(x) for x in re.findall(r"\d+", v.split("-")[0])] or [0]
    pa, pb = partes(a), partes(b)
    largo = max(len(pa), len(pb))
    pa += [0] * (largo - len(pa))
    pb += [0] * (largo - len(pb))
    return (pa > pb) - (pa < pb)


def _descargar(url: str, espera: float = 30) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=_CABECERAS), timeout=espera) as r:
        return r.read()


def _leer_indice(datos: bytes) -> dict[str, dict[str, list[str]]]:
    """Índice de pacman (tar comprimido con zstd o gzip): nombre del paquete → campos de «desc»."""
    salida = {}
    modo = "r:zst" if datos[:4] == b"\x28\xb5\x2f\xfd" else "r:*"
    with tarfile.open(fileobj=io.BytesIO(datos), mode=modo) as tar:
        for miembro in tar.getmembers():
            if not miembro.name.endswith("/desc"):
                continue
            campos, clave = {}, None
            for linea in tar.extractfile(miembro).read().decode("utf-8", "replace").splitlines():
                if linea.startswith("%") and linea.endswith("%"):
                    clave = linea.strip("%")
                elif linea and clave:
                    campos.setdefault(clave, []).append(linea)
            if "NAME" in campos:
                salida[campos["NAME"][0]] = campos
    return salida


def buscar(espera: float = 30) -> Disponible:
    """Última versión de Hunspell para Windows (y la última publicada, si GitHub responde)."""
    encontrado = fallo = None
    for rama, prefijo in RAMAS:
        try:
            indice = _leer_indice(_descargar(f"{REPO}{rama}/{rama}.db", espera))
        except urllib.error.HTTPError as e:           # rama retirada (404) o caída: se prueba la siguiente
            log.info("MSYS2 no dio el índice de %s: %s", rama, e)
            fallo = fallo if e.code == 404 else e
            e.close()
            continue
        except Exception as e:
            raise ErrorActualizacion(f"No se pudo consultar el repositorio de MSYS2: {e}") from e
        if prefijo + "hunspell" in indice:
            encontrado = rama, prefijo, indice
            break
    publicada = ""
    try:
        publicada = json.loads(_descargar(GITHUB, espera)).get("tag_name", "").lstrip("vV")
    except Exception as e:                            # no es imprescindible
        log.info("No se pudo consultar la última versión publicada de Hunspell: %s", e)
    if encontrado is None:
        if fallo is not None:
            raise ErrorActualizacion(f"No se pudo consultar el repositorio de MSYS2: {fallo}")
        raise SinCompilar((f"La última publicada es la {publicada}, pero" if publicada else "Ahora mismo")
                          + " MSYS2 no la tiene compilada para Windows.")
    rama, prefijo, indice = encontrado
    paquete = indice[prefijo + "hunspell"]["VERSION"][0]
    return Disponible(version=paquete.split("-")[0], paquete=paquete, publicada=publicada, indice=indice,
                      rama=rama, prefijo=prefijo)


# ----------------------------------------------------------------------------
# Instalación
# ----------------------------------------------------------------------------
def importaciones_pe(datos: bytes) -> list[str]:
    """DLL que importa un ejecutable de Windows (lee la tabla de importaciones del formato PE)."""
    try:
        pe = struct.unpack_from("<I", datos, 0x3C)[0]
        if datos[pe:pe + 4] != b"PE\0\0":
            return []
        coff = pe + 4
        n_secciones, tam_opcional = struct.unpack_from("<H", datos, coff + 2)[0], struct.unpack_from("<H", datos, coff + 16)[0]
        opcional = coff + 20
        directorio = opcional + (112 if struct.unpack_from("<H", datos, opcional)[0] == 0x20B else 96)
        rva = struct.unpack_from("<I", datos, directorio + 8)[0]
        secciones = []
        for k in range(n_secciones):
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", datos, opcional + tam_opcional + 40 * k + 8)
            secciones.append((vaddr, max(vsize, rawsize), rawptr))

        def desplazamiento(r):
            for vaddr, tam, rawptr in secciones:
                if vaddr <= r < vaddr + tam:
                    return r - vaddr + rawptr
            return None

        nombres, pos = [], desplazamiento(rva)
        while pos is not None and pos + 20 <= len(datos):
            campos = struct.unpack_from("<IIIII", datos, pos)
            if not any(campos):
                break
            inicio = desplazamiento(campos[3])
            if inicio is None:
                break
            nombres.append(datos[inicio:datos.index(b"\0", inicio)].decode("ascii", "replace"))
            pos += 20
        return nombres
    except (struct.error, ValueError):
        return []


def _nombre_dependencia(dependencia: str) -> str:
    """«mingw-w64-ucrt-x86_64-libgcc=16.2.0-6» → «mingw-w64-ucrt-x86_64-libgcc»."""
    return re.split(r"[<>=]", dependencia, maxsplit=1)[0].strip()


def paquetes_candidatos(indice: dict, prefijo: str) -> list[str]:
    """Dónde buscar las DLL que falten: primero los paquetes de siempre y después todo el árbol de
    dependencias de Hunspell, en anchura (también por los nombres «virtuales» de PROVIDES)."""
    inicio = prefijo + "hunspell"
    provee = {}
    for nombre, campos in indice.items():
        for virtual in campos.get("PROVIDES", []):
            provee.setdefault(_nombre_dependencia(virtual), nombre)
    orden, vistos, cola = [], set(), [inicio]
    while cola:
        nombre = cola.pop(0)
        nombre = nombre if nombre in indice else provee.get(nombre, nombre)
        if nombre in vistos or nombre not in indice:
            continue
        vistos.add(nombre)
        orden.append(nombre)
        cola += [_nombre_dependencia(d) for d in indice[nombre].get("DEPENDS", [])]
    primero = [prefijo + p for p in DEPENDENCIAS if prefijo + p in indice]
    return primero + [p for p in orden if p not in primero and p != inicio]


def _es_del_sistema(dll: str) -> bool:
    d = dll.lower()
    return d in _SISTEMA or d.startswith(("api-ms-win-", "ext-ms-"))


def _paquete_verificado(disponible: Disponible, nombre: str, progreso) -> tarfile.TarFile:
    campos = disponible.indice[nombre]
    archivo, sha = campos["FILENAME"][0], campos["SHA256SUM"][0]
    if progreso:
        progreso(f"Descargando {archivo}…")
    datos = _descargar(f"{REPO}{disponible.rama}/{archivo}", 120)
    if hashlib.sha256(datos).hexdigest() != sha.lower():
        raise ErrorActualizacion(f"El SHA-256 de {archivo} no coincide con el del índice: no se instala.")
    return tarfile.open(fileobj=io.BytesIO(datos), mode="r:zst" if datos[:4] == b"\x28\xb5\x2f\xfd" else "r:*")


def codigo_fuente(disponible: Disponible, nombre: str) -> str:
    """Dirección del código exacto con el que MSYS2 compiló un paquete (con sus parches y su receta)."""
    campos = disponible.indice[nombre]
    base = campos.get("BASE", [nombre])[0]
    return f"{REPO}sources/{base}-{campos['VERSION'][0]}.src.tar.zst"


def _dlls_de(tar: tarfile.TarFile) -> dict[str, bytes]:
    salida = {}
    for miembro in tar.getmembers():
        if re.fullmatch(r"\w+/bin/[^/]+\.dll", miembro.name):         # ucrt64/bin/libhunspell-1.7-0.dll
            salida[miembro.name.rsplit("/", 1)[1]] = tar.extractfile(miembro).read()
    return salida


def instalar(disponible: Disponible, carpeta_base: Path, progreso=None) -> Path:
    """Descarga, comprueba y deja la DLL de Hunspell y sus dependencias en carpeta_base\\<versión>.
    Devuelve esa carpeta (todavía sin probar: ver probar_en_proceso_aparte)."""
    destino = carpeta_base / disponible.version
    temporal = carpeta_base / f"{disponible.version}.descarga"
    shutil.rmtree(temporal, ignore_errors=True)
    temporal.mkdir(parents=True)
    try:
        archivos = {}
        dll_hunspell = None
        for nombre, datos in _dlls_de(
                _paquete_verificado(disponible, disponible.prefijo + "hunspell", progreso)).items():
            if nombre.lower().startswith("libhunspell"):
                dll_hunspell = nombre
                archivos[nombre] = datos
        if not dll_hunspell:
            raise ErrorActualizacion("El paquete de Hunspell no trae la DLL.")
        # Dependencias: lo que importe cada DLL y no sea de Windows, buscado en los paquetes de MSYS2
        pendientes = [dll_hunspell]
        cargados = {}
        usados = [disponible.prefijo + "hunspell"]
        candidatos = paquetes_candidatos(disponible.indice, disponible.prefijo)
        while pendientes:
            dll = pendientes.pop()
            for importada in importaciones_pe(archivos[dll]):
                if _es_del_sistema(importada) or importada in archivos:
                    continue
                encontrada = None
                for paquete in candidatos:
                    if paquete not in cargados:
                        cargados[paquete] = _dlls_de(_paquete_verificado(disponible, paquete, progreso))
                    if importada in cargados[paquete]:
                        encontrada = cargados[paquete][importada]
                        if paquete not in usados:
                            usados.append(paquete)
                        break
                if encontrada is None:
                    raise ErrorActualizacion(f"Falta {importada}, de la que depende {dll}.")
                archivos[importada] = encontrada
                pendientes.append(importada)
        for nombre, datos in archivos.items():
            (temporal / nombre).write_bytes(datos)
        (temporal / "version.json").write_text(json.dumps({
            "version": disponible.version, "paquete": disponible.paquete, "origen": f"{REPO}{disponible.rama}/",
            "archivos": {n: hashlib.sha256(d).hexdigest() for n, d in archivos.items()},
            "fuentes": list(dict.fromkeys(codigo_fuente(disponible, p) for p in usados)),
            "probada": False}, ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.rmtree(destino, ignore_errors=True)
        temporal.rename(destino)
    except Exception:
        shutil.rmtree(temporal, ignore_errors=True)
        raise
    return destino


def comando_de_prueba(carpeta: Path) -> list[str]:
    """La propia app, sin ventana, con --probar-hunspell (sirve igual desde el .exe que desde el .py)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--probar-hunspell", str(carpeta)]
    principal = Path(__file__).resolve().parent.parent / "main.py"
    return [sys.executable, str(principal), "--probar-hunspell", str(carpeta)]


def probar_en_proceso_aparte(carpeta: Path, espera: float = 60) -> bool:
    """Carga la DLL nueva en otro proceso (la de este ya está cargada) y revisa unas palabras.
    Si funciona, la marca como probada para que la app la use al reiniciar."""
    try:
        r = subprocess.run(comando_de_prueba(carpeta), timeout=espera, capture_output=True,
                           creationflags=0x08000000)             # CREATE_NO_WINDOW
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("No se pudo probar Hunspell %s: %s", carpeta, e)
        return False
    ok = r.returncode == 0
    archivo = carpeta / "version.json"
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        datos["probada"] = ok
        archivo.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    except (OSError, ValueError):
        return False
    if not ok:
        log.warning("Hunspell %s no pasó la prueba: %s", carpeta, (r.stdout + r.stderr)[-500:])
    return ok


def probar_carpeta(carpeta: Path) -> int:
    """Lo que hace `--probar-hunspell <carpeta>` en el proceso aparte: carga esa DLL con el
    diccionario es_MX y revisa unas palabras. Código 0 si funciona."""
    from .motores.hunspell import _Hunspell
    from .rutas import dir_motores
    motores = dir_motores()
    if motores is None:
        return 2
    try:
        h = _Hunspell(carpeta, motores / "diccionarios" / "es_MX.aff", motores / "diccionarios" / "es_MX.dic")
        ok = h.correcta("casa") and h.correcta("cansadas") and not h.correcta("kasa") and \
            "casa" in [s.lower() for s in h.sugerencias("kasa")]
        h.cerrar()
        return 0 if ok else 1
    except OSError as e:
        print(e)
        return 1


def limpiar_viejas(carpeta_base: Path, conservar: int = 2, en_uso: Path | None = None):
    """Borra las versiones que no pasaron la prueba y deja solo las `conservar` más nuevas que sí
    (nunca la que se está usando: su DLL está cargada)."""
    buenas = []
    for c in carpeta_base.glob("*"):
        if not c.is_dir() or (en_uso and c.resolve() == en_uso.resolve()):
            continue
        try:
            probada = json.loads((c / "version.json").read_text(encoding="utf-8")).get("probada")
        except (OSError, ValueError):
            probada = False
        if probada:
            buenas.append(c)
        else:
            shutil.rmtree(c, ignore_errors=True)
    buenas.sort(key=lambda c: [int(x) for x in re.findall(r"\d+", c.name)] or [0], reverse=True)
    for c in buenas[conservar:]:
        shutil.rmtree(c, ignore_errors=True)
