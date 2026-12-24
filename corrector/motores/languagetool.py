"""
LanguageTool como servidor local.

Se ejecuta con el Java de engines\\java y escucha solo en 127.0.0.1 (sin --public no
acepta conexiones de otros equipos). El texto nunca sale de la PC: además, Java arranca
con un proxy inexistente, así que cualquier intento de conexión a internet fallaría.

La memoria se vigila con el registro de recolección de basura de Java (lt_gc.log): tras
cada limpieza indica cuánta memoria sigue ocupada. Si queda casi llena o Java se cierra
por falta de memoria, la app avisa para subirla.
"""
import bisect
import ctypes
import http.client
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from ctypes import wintypes
from pathlib import Path
from typing import Callable

from ..modelos import Hallazgo
from ..rutas import ruta_corta
from ..texto import MapaUTF16, largo_utf16

log = logging.getLogger(__name__)

CREATE_NO_WINDOW = 0x08000000
_REINTENTOS_CONEXION = 3          # si la conexión llega cortada y Java sigue vivo
_CONEXION_VIEJA = 20              # segundos sin usarse: LanguageTool cierra a los 30 las que están paradas

APAGADO, INICIANDO, LISTO, ERROR, NO_DISPONIBLE = "apagado", "iniciando", "listo", "error", "no_disponible"

# Variantes de Hunspell que usan voseo -> LanguageTool "es-AR"; el resto, "es"
_VOSEO = {"es_AR", "es_UY", "es_PY"}


def idioma_lt(variante: str) -> str:
    return "es-AR" if variante in _VOSEO else "es"


# --------------------------------------------------------------------------
# Windows: Job Object para que Java se cierre siempre junto con la app,
# incluso si la app termina de golpe (cierre forzado, error fatal...).
# --------------------------------------------------------------------------
class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _BASIC_LIMIT(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD)]


class _EXTENDED_LIMIT(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BASIC_LIMIT), ("IoInfo", _IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


_job = None


def _vincular_a_la_app(proceso: subprocess.Popen):
    global _job
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        if _job is None:
            k32.CreateJobObjectW.restype = wintypes.HANDLE
            k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
            k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
            job = k32.CreateJobObjectW(None, None)
            info = _EXTENDED_LIMIT()
            info.BasicLimitInformation.LimitFlags = 0x2000   # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not job or not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
                raise OSError(ctypes.get_last_error())
            _job = job
        k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        if not k32.AssignProcessToJobObject(_job, int(proceso._handle)):
            raise OSError(ctypes.get_last_error())
    except Exception as e:  # no es crítico: al cerrar normalmente también se detiene
        log.warning("No se pudo vincular Java al cierre de la app: %s", e)


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _CONTADORES_MEMORIA(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t)]


def _memoria_proceso_mb(proceso: subprocess.Popen) -> int:
    """Memoria privada del proceso de Java (montón + código + todo lo demás), en MB."""
    try:
        contadores = _CONTADORES_MEMORIA()
        contadores.cb = ctypes.sizeof(contadores)
        psapi = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        if psapi.K32GetProcessMemoryInfo(int(proceso._handle), ctypes.byref(contadores), contadores.cb):
            return int(contadores.PrivateUsage / (1 << 20))
    except Exception:
        pass
    return 0


# «[12.3s][info][gc] GC(7) Pause Young (Normal) (G1 Evacuation Pause) 230M->61M(512M) 4.1ms»
_RE_GC = re.compile(r"GC\(\d+\) (Pause [A-Za-z ]+?)(?: \([^)]*\))* (\d+)M->(\d+)M\((\d+)M\)")


class UsoMemoria:
    """Cuánta memoria le queda a LanguageTool, según su registro de recolección de basura."""

    def __init__(self, ocupada_mb: int, maxima_mb: int, limpiezas_completas: int, proceso_mb: int):
        self.ocupada_mb = ocupada_mb              # lo que sigue ocupado tras las últimas limpiezas
        self.maxima_mb = maxima_mb                # -Xmx
        self.limpiezas_completas = limpiezas_completas
        self.proceso_mb = proceso_mb              # memoria total del proceso de Java

    @property
    def proporcion(self) -> float:
        return self.ocupada_mb / self.maxima_mb if self.maxima_mb else 0.0

    @property
    def nivel(self) -> str:
        """ok | alto (conviene subirla si revisas textos así) | critico (le falta memoria)."""
        if self.proporcion >= 0.9 or self.limpiezas_completas >= 2:
            return "critico"
        if self.proporcion >= 0.75 or self.limpiezas_completas == 1:
            return "alto"
        return "ok"


class _Conexiones:
    """Conexiones con LanguageTool que se quedan abiertas y se vuelven a usar.

    No es solo por rapidez. Si LanguageTool cierra la conexión nada más contestar, el final de las respuestas de
    más de 64 KB a veces no llega (Windows o el antivirus lo descartan) y la petición se queda parada 19 segundos,
    hasta que el sistema la corta. Un trozo con muchas faltas pasa de sobra de ese tamaño."""

    def __init__(self):
        self._lock = threading.Lock()
        self._libres: list[tuple[http.client.HTTPConnection, float]] = []

    def pedir(self, puerto: int, ruta: str, cuerpo: bytes, cabeceras: dict, espera: float) -> tuple[int, bytes]:
        while True:
            conexion = self._tomar(puerto)
            usada = conexion is not None
            if usada:
                conexion.sock.settimeout(espera)
            else:
                conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=espera)
            try:
                conexion.request("POST", ruta, cuerpo, cabeceras)
                respuesta = conexion.getresponse()
                contenido = respuesta.read()
            except (ConnectionError, http.client.HTTPException):
                conexion.close()
                if usada:
                    continue                 # LanguageTool ya la había cerrado: se prueba con otra
                raise
            except BaseException:
                conexion.close()
                raise
            if conexion.sock is not None:    # None: la respuesta pedía cerrarla
                with self._lock:
                    self._libres.append((conexion, time.monotonic()))
            return respuesta.status, contenido

    def _tomar(self, puerto: int) -> http.client.HTTPConnection | None:
        while True:
            with self._lock:
                if not self._libres:
                    return None
                conexion, ultima = self._libres.pop()
            if conexion.port == puerto and time.monotonic() - ultima < _CONEXION_VIEJA:
                return conexion
            conexion.close()

    def cerrar(self):
        with self._lock:
            libres, self._libres = self._libres, []
        for conexion, _ in libres:
            conexion.close()


class ServidorLT:
    """Arranca, vigila y consulta el servidor local de LanguageTool."""

    def __init__(self, dir_motores: Path | None, dir_datos: Path,
                 al_cambiar_estado: Callable[[str, str], None] | None = None):
        self._dir_lt = dir_motores / "languagetool" if dir_motores else None
        self._java = dir_motores / "java" / "bin" / "java.exe" if dir_motores else None
        self._datos = dir_datos
        self._avisar = al_cambiar_estado or (lambda estado, detalle: None)
        self._lock = threading.RLock()
        self._listo = threading.Event()
        self._proceso: subprocess.Popen | None = None
        self._puerto = 0
        self._conexiones = _Conexiones()
        self._sesion = 0              # cambia en cada arranque/parada (descarta arranques viejos)
        self.memoria_mb = 1024
        self.memoria_en_uso_mb = 0        # la -Xmx con la que arrancó el proceso actual
        self.idioma_calentar = "es"
        self.estado = APAGADO
        self.detalle = ""
        self.version = ""
        self.sin_memoria = False          # el último cierre fue por falta de memoria
        self._ruta_gc = dir_datos / "logs" / "lt_gc.log"

    # ------------------------------------------------------------------
    def _classpath(self) -> str | None:
        """LanguageTool 6.8 (módulos sueltos en libs\\) o el .jar único de versiones anteriores."""
        if not self._dir_lt:
            return None
        if any((self._dir_lt / "libs").glob("languagetool-server-*.jar")):
            return str(self._dir_lt / "libs" / "*")
        if (self._dir_lt / "languagetool-server.jar").exists():
            return str(self._dir_lt / "languagetool-server.jar")
        return None

    def disponible(self) -> bool:
        return bool(self._java and self._java.exists() and self._classpath())

    def _cambiar(self, estado: str, detalle: str = ""):
        self.estado, self.detalle = estado, detalle
        if estado == LISTO:
            self._listo.set()
        else:
            self._listo.clear()
        self._avisar(estado, detalle)

    def iniciar(self):
        with self._lock:
            if self.estado in (INICIANDO, LISTO):
                return
            if not self.disponible():
                self._cambiar(NO_DISPONIBLE, "Faltan Java o LanguageTool en la carpeta engines.")
                return
            self._sesion += 1
            sesion = self._sesion
            self._cambiar(INICIANDO, "Cargando el motor gramatical…")
        threading.Thread(target=self._arrancar, args=(sesion,), name="arranque-lt", daemon=True).start()

    def reiniciar(self):
        self.detener()
        self.iniciar()

    def detener(self):
        with self._lock:
            self._sesion += 1
            proceso, self._proceso = self._proceso, None
            if self.estado != NO_DISPONIBLE:
                self._cambiar(APAGADO, "")
        self._conexiones.cerrar()
        if proceso and proceso.poll() is None:
            proceso.terminate()
            try:
                proceso.wait(5)
            except subprocess.TimeoutExpired:
                proceso.kill()

    def esperar_listo(self, espera: float) -> bool:
        return self._listo.wait(espera)

    @property
    def listo(self) -> bool:
        return self._listo.is_set()

    # ------------------------------------------------------------------
    def _arrancar(self, sesion: int):
        carpeta_tmp = self._datos / "tmp"
        carpeta_tmp.mkdir(parents=True, exist_ok=True)
        carpeta_logs = self._datos / "logs"
        carpeta_logs.mkdir(parents=True, exist_ok=True)
        config = self._datos / "languagetool.properties"
        hilos = max(2, min(8, os.cpu_count() or 4))
        config.write_text(
            "# Generado por el corrector: cachés para que las revisiones repetidas sean instantáneas\n"
            "cacheSize=10000\ncacheTTLSeconds=3600\npipelineCaching=true\n"
            f"maxPipelinePoolSize=200\npipelineExpireTimeInSeconds=3600\nmaxCheckThreads={hilos}\n",
            encoding="utf-8")

        # Java 16+ comunica sus hilos de red con sockets AF_UNIX creados en esta carpeta, y en
        # algunos equipos fallan ("Unable to establish loopback connection": antivirus, rutas
        # con acentos...). Si la carpeta NO existe, Java usa en su lugar el canal TCP clásico
        # por 127.0.0.1, que funciona siempre: es la primera opción; las otras, de respaldo.
        sin_unix = carpeta_tmp / "sin-sockets-unix"
        if sin_unix.exists():
            shutil.rmtree(sin_unix, ignore_errors=True)
        candidatas = list(dict.fromkeys([str(sin_unix), str(carpeta_tmp), ruta_corta(carpeta_tmp)]))
        entorno = {k: v for k, v in os.environ.items()
                   if k.upper() not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH")}
        # Registro de la recolección de basura: de ahí sale cuánta memoria usa LanguageTool.
        # Ruta corta (8.3) y entre comillas: -Xlog separa sus opciones con «:» (C:\...).
        for viejo in self._ruta_gc.parent.glob(self._ruta_gc.name + "*"):
            try:
                viejo.unlink()
            except OSError:
                pass
        ruta_gc = ""
        try:
            self._ruta_gc.touch()
            ruta_gc = ruta_corta(self._ruta_gc)
        except OSError:
            pass
        registro_gc = (f'-Xlog:gc:file="{ruta_gc}":uptime:filecount=2,filesize=256k'
                       if ruta_gc and ruta_gc.isascii() else "")
        memoria = int(self.memoria_mb)
        self.sin_memoria = False
        ultimo_error = ""
        resultado = ""
        for intento in range(4):
            carpeta_socket = candidatas[min(intento, len(candidatas) - 1)]
            puerto = _puerto_libre()
            cmd = [str(self._java), "--enable-native-access=ALL-UNNAMED", "-Xms128m", f"-Xmx{memoria}m",
                   # Sin memoria, Java se cierra (en vez de quedarse lento y a medias) y la app avisa
                   "-XX:+ExitOnOutOfMemoryError", *([registro_gc] if registro_gc else []),
                   f"-Djdk.net.unixdomain.tmpdir={carpeta_socket}", f"-Djava.io.tmpdir={carpeta_tmp}",
                   "-Djava.net.preferIPv4Stack=true", "-Dfile.encoding=UTF-8",
                   # Manda cada respuesta sin esperar a juntar más datos: la conexión se queda abierta
                   "-Dsun.net.httpserver.nodelay=true",
                   # Ninguna conexión saliente: un proxy que no existe (puerto 9 de esta PC) hace
                   # fallar al instante cualquier intento de LanguageTool de llegar a internet
                   "-Djava.net.useSystemProxies=false",
                   "-Dhttp.proxyHost=127.0.0.1", "-Dhttp.proxyPort=9",
                   "-Dhttps.proxyHost=127.0.0.1", "-Dhttps.proxyPort=9",
                   "-cp", self._classpath(),
                   "org.languagetool.server.HTTPServer", "--port", str(puerto), "--config", str(config)]
            ruta_log = carpeta_logs / "languagetool.log"
            try:
                with open(ruta_log, "w", encoding="utf-8", errors="replace") as salida:
                    proceso = subprocess.Popen(cmd, cwd=str(self._dir_lt), stdout=salida,
                                               stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                               env=entorno, creationflags=CREATE_NO_WINDOW)
            except OSError as e:
                self._fallo(sesion, f"No se pudo ejecutar Java: {e}")
                return
            _vincular_a_la_app(proceso)
            with self._lock:
                if sesion != self._sesion:
                    proceso.kill()
                    return
                self._proceso, self._puerto = proceso, puerto

            resultado = self._esperar_arranque(proceso, puerto, sesion)
            if resultado in ("ok", "cancelado"):
                break
            registro = ruta_log.read_text(encoding="utf-8", errors="replace") if ruta_log.exists() else ""
            ultimo_error = self._resumir_error(registro) or resultado
            log.warning("LanguageTool no arrancó (intento %d): %s", intento + 1, ultimo_error)
            if registro_gc and "Xlog" in registro:
                registro_gc = ""                 # el registro de memoria es opcional: sin él
                continue
            # Solo se reintenta si falló el socket interno o el puerto (otro programa lo tomó)
            if not any(s in registro for s in ("loopback", "PortBindingException", "BindException")):
                break
        if resultado == "cancelado" or sesion != self._sesion:
            return
        if resultado != "ok":
            self._fallo(sesion, ultimo_error or resultado)
            return
        self.memoria_en_uso_mb = memoria

        # Primera revisión: carga las reglas del español (tarda 1-3 s la primera vez)
        try:
            datos = self._consultar("/v2/check", {"text": "Esto es una prueba del corrector.",
                                                  "language": self.idioma_calentar}, 180)
            self.version = (datos.get("software") or {}).get("version", "")
        except Exception as e:
            self._fallo(sesion, f"El motor no respondió: {e}")
            return
        with self._lock:
            if sesion == self._sesion:
                log.info("LanguageTool %s listo en el puerto %d", self.version, self._puerto)
                self._cambiar(LISTO, f"LanguageTool {self.version}")

    def _esperar_arranque(self, proceso, puerto, sesion) -> str:
        limite = time.monotonic() + 120
        while time.monotonic() < limite:
            if sesion != self._sesion:
                return "cancelado"
            if proceso.poll() is not None:
                return f"Java se cerró (código {proceso.returncode})"
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/v2/languages", timeout=2) as r:
                    r.read()
                return "ok"
            except (OSError, ValueError):
                time.sleep(0.15)
        proceso.kill()
        return "tiempo de espera agotado"

    @staticmethod
    def _resumir_error(registro: str) -> str:
        for linea in registro.splitlines():
            if "Exception" in linea or "Error" in linea:
                return linea.strip()[:300]
        return ""

    def _fallo(self, sesion, detalle):
        with self._lock:
            if sesion == self._sesion:
                log.error("LanguageTool no disponible: %s", detalle)
                self._cambiar(ERROR, detalle)

    # ------------------------------------------------------------------
    def _consultar(self, ruta: str, datos: dict, espera: float) -> dict:
        estado, contenido = self._conexiones.pedir(
            self._puerto, ruta, urllib.parse.urlencode(datos).encode("utf-8"),
            {"Content-Type": "application/x-www-form-urlencoded; charset=utf-8", "Accept": "application/json"}, espera)
        if estado != 200:
            raise RuntimeError(f"LanguageTool respondió {estado}: {contenido.decode('utf-8', 'replace')[:300]}")
        return json.loads(contenido.decode("utf-8"))

    def revisar(self, texto: str, idioma: str = "es", quisquilloso: bool = False,
                reglas_desactivadas: tuple[str, ...] = ()) -> list[dict]:
        """Devuelve los "matches" de LanguageTool (posiciones UTF-16 dentro de texto)."""
        if not self._listo.is_set():
            raise RuntimeError("LanguageTool no está listo")
        datos = {"text": texto, "language": idioma, "level": "picky" if quisquilloso else "default"}
        if reglas_desactivadas:
            datos["disabledRules"] = ",".join(reglas_desactivadas)
        # Un trozo de 6000 caracteres tarda 0.5-2 s; si no responde en ~30 s, Java quedó
        # congelado (p. ej. un antivirus lo suspendió) y conviene reiniciarlo.
        espera = 30 + len(texto) / 1000
        for intento in range(1, _REINTENTOS_CONEXION + 2):
            try:
                return self._consultar("/v2/check", datos, espera).get("matches", [])
            except TimeoutError:
                self._fallo(self._sesion, "El motor gramatical dejó de responder (¿lo bloqueó el antivirus?).")
                raise
            except (ConnectionError, http.client.HTTPException) as e:
                # La conexión llegó cortada: si Java sigue vivo, se repite
                proceso = self._proceso
                if (intento <= _REINTENTOS_CONEXION and proceso is not None and proceso.poll() is None
                        and self._listo.is_set()):
                    log.warning("LanguageTool cortó la conexión (%s); reintento %d", e, intento)
                    time.sleep(0.25 * intento)
                    continue
                self._diagnosticar_cierre()
                raise OSError(str(e)) from e
            except OSError:
                self._diagnosticar_cierre()
                raise
        raise RuntimeError("LanguageTool no respondió")

    def _diagnosticar_cierre(self):
        """Tras un fallo de conexión: si Java se cerró, explica por qué (falta de memoria u otro)."""
        proceso = self._proceso
        if proceso is None:
            return
        try:
            proceso.wait(2)             # si se está cerrando (p. ej. sin memoria), que termine
        except subprocess.TimeoutExpired:
            pass
        if proceso.poll() is not None:
            if self._cerro_sin_memoria():
                self.sin_memoria = True
                self._fallo(self._sesion, f"LanguageTool se quedó sin memoria ({self.memoria_en_uso_mb} MB) "
                                          "con este texto.")
            else:
                self._fallo(self._sesion, "El motor gramatical se cerró inesperadamente.")

    def _cerro_sin_memoria(self) -> bool:
        ruta = self._datos / "logs" / "languagetool.log"
        try:
            with open(ruta, "rb") as f:
                f.seek(max(0, ruta.stat().st_size - 20_000))
                return b"OutOfMemoryError" in f.read()
        except OSError:
            return False

    def uso_memoria(self) -> UsoMemoria | None:
        """Memoria ocupada tras las últimas limpiezas de Java (None si no hay datos todavía)."""
        proceso = self._proceso
        if proceso is None or proceso.poll() is not None or not self.memoria_en_uso_mb:
            return None
        eventos = []
        for ruta in (self._ruta_gc.with_name(self._ruta_gc.name + ".0"), self._ruta_gc):
            try:
                with open(ruta, "rb") as f:
                    f.seek(max(0, ruta.stat().st_size - 16_000))
                    texto = f.read().decode("utf-8", "replace")
            except OSError:
                continue
            eventos += [(m.group(1), int(m.group(3))) for m in _RE_GC.finditer(texto)]
        recientes = eventos[-8:]
        # Lo mínimo que quedó ocupado en las últimas limpiezas = lo que LanguageTool necesita de verdad
        ocupada = min(despues for _, despues in recientes) if recientes else 0
        completas = sum(1 for tipo, _ in recientes if tipo.startswith("Pause Full"))
        return UsoMemoria(ocupada, self.memoria_en_uso_mb, completas, _memoria_proceso_mb(proceso))


# --------------------------------------------------------------------------
# Conversión de resultados
# --------------------------------------------------------------------------
_CAT_ORTOGRAFIA = {"TYPOS", "MISSPELLING", "MULTITOKEN_SPELLING", "DIACRITICS", "DIACRITICS_EXPERIMENTAL",
                   "CASING", "CAMBIOS_NORMA", "COMPOUNDING"}
_CAT_REPETICION = {"REPETITIONS", "REPETITIONS_STYLE"}
_CAT_PUNTUACION = {"PUNCTUATION"}
_CAT_TIPOGRAFIA = {"TYPOGRAPHY", "ACCURATE_TYPOGRAPHY"}
_CAT_ESTILO = {"STYLE", "PREFERABLE_EXPRESSIONS", "REDUNDANCIES", "LANGUAGE_VARIANTS", "PROPER_NOUNS",
               "COLLOQUIALISMS", "REGIONALISMS", "PLAIN_ENGLISH", "WIKIPEDIA", "CREATIVE_WRITING"}


def categoria_lt(match: dict) -> str:
    regla = match.get("rule") or {}
    categoria = (regla.get("category") or {}).get("id", "")
    tipo = regla.get("issueType", "")
    if categoria in _CAT_ORTOGRAFIA or tipo == "misspelling":
        return "ortografia"
    if categoria in _CAT_REPETICION or tipo == "duplication" or "REPEAT" in regla.get("id", ""):
        return "repeticion"
    if categoria in _CAT_PUNTUACION:
        return "puntuacion"
    if categoria in _CAT_TIPOGRAFIA or tipo in ("typographical", "whitespace"):
        return "tipografia"
    if categoria in _CAT_ESTILO or tipo in ("style", "register", "locale-violation"):
        return "estilo"
    return "gramatica"


def repartir_resultados(matches: list[dict], bloques: list[tuple[int, str, int]]) -> dict[int, list[Hallazgo]]:
    """Asigna cada resultado de un trozo a su párrafo.

    bloques: (número de bloque, texto del párrafo, inicio UTF-16 dentro del trozo enviado).
    """
    inicios = [b[2] for b in bloques]
    mapas: dict[int, MapaUTF16] = {}
    salida: dict[int, list[Hallazgo]] = {b[0]: [] for b in bloques}
    for m in matches:
        desplazamiento, largo = m.get("offset", 0), max(1, m.get("length", 0))
        i = bisect.bisect_right(inicios, desplazamiento) - 1
        if i < 0:
            continue
        numero, texto, inicio = bloques[i]
        relativo = desplazamiento - inicio
        if relativo < 0 or relativo + largo > largo_utf16(texto):
            continue                     # cae en el separador entre párrafos
        mapa = mapas.get(numero) or mapas.setdefault(numero, MapaUTF16(texto))
        fragmento = texto[mapa.a_py(relativo):mapa.a_py(relativo + largo)]
        regla = m.get("rule") or {}
        salida[numero].append(Hallazgo(
            inicio=relativo,
            largo=largo if mapa.simple else largo_utf16(fragmento),
            categoria=categoria_lt(m),
            mensaje=(m.get("message") or m.get("shortMessage") or "").strip(),
            texto=fragmento,
            motor="languagetool",
            regla=regla.get("id", ""),
            descripcion=regla.get("description", ""),
            sugerencias=list(dict.fromkeys(v for v in (r.get("value", "") for r in (m.get("replacements") or [])[:8])
                                           if v != fragmento)),
        ))
    return salida
