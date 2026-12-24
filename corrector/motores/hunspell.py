"""Ortografía instantánea con Hunspell (DLL nativa vía ctypes) y los diccionarios RLA-ES."""
import ctypes
import functools
import json
import logging
import os
import re
import threading
from ctypes import POINTER, c_char_p, c_int, c_void_p
from pathlib import Path

from ..modelos import Hallazgo
from ..rutas import dir_datos, ruta_corta
from ..texto import RE_TOKEN, MapaUTF16, enmascarar
from .sugerencias import variantes_confusion

log = logging.getLogger(__name__)

DLL = "libhunspell-1.7-0.dll"          # la que trae la app; las versiones nuevas pueden llamarse distinto


def dll_en(carpeta: Path) -> Path | None:
    """La DLL de Hunspell de una carpeta («libhunspell-1.7-0.dll» u otra versión)."""
    if (carpeta / DLL).exists():
        return carpeta / DLL
    return next(iter(sorted(carpeta.glob("libhunspell-*.dll"), reverse=True)), None)


def version_incluida(dir_motores: Path | None) -> str:
    """Versión de la DLL que trae la app (engines\\motores.json)."""
    try:
        info = json.loads((dir_motores / "motores.json").read_text(encoding="utf-8"))
        return str(info.get("hunspell", {}).get("version", "")) or "1.7.2"
    except (OSError, ValueError, TypeError):
        return "1.7.2"


def carpeta_actualizaciones() -> Path:
    """Donde se instalan las versiones nuevas: se puede escribir igual desde el .py que desde el .exe."""
    return dir_datos() / "motores" / "hunspell"


def carpetas_hunspell(dir_motores: Path | None) -> list[tuple[str, Path, str]]:
    """(versión, carpeta, origen) de cada Hunspell utilizable, de la más nueva a la más vieja:
    las actualizaciones instaladas que pasaron la prueba y la incluida en engines\\hunspell."""
    from ..actualizador_hunspell import comparar
    candidatas = []
    if dir_motores and dll_en(dir_motores / "hunspell"):
        candidatas.append((version_incluida(dir_motores), dir_motores / "hunspell", "incluida"))
    base = carpeta_actualizaciones()
    for carpeta in base.glob("*") if base.exists() else []:
        try:
            info = json.loads((carpeta / "version.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if info.get("probada") and dll_en(carpeta):
            candidatas.append((str(info.get("version", "")), carpeta, "actualizada"))
    orden = sorted(candidatas, key=functools.cmp_to_key(lambda a, b: comparar(a[0], b[0])), reverse=True)
    return orden

VARIANTES = {
    "es_MX": "Español (México)", "es_ES": "Español (España)", "es_AR": "Español (Argentina)",
    "es_BO": "Español (Bolivia)", "es_CL": "Español (Chile)", "es_CO": "Español (Colombia)",
    "es_CR": "Español (Costa Rica)", "es_CU": "Español (Cuba)", "es_DO": "Español (Rep. Dominicana)",
    "es_EC": "Español (Ecuador)", "es_GQ": "Español (Guinea Ecuatorial)", "es_GT": "Español (Guatemala)",
    "es_HN": "Español (Honduras)", "es_NI": "Español (Nicaragua)", "es_PA": "Español (Panamá)",
    "es_PE": "Español (Perú)", "es_PH": "Español (Filipinas)", "es_PR": "Español (Puerto Rico)",
    "es_PY": "Español (Paraguay)", "es_SV": "Español (El Salvador)", "es_US": "Español (Estados Unidos)",
    "es_UY": "Español (Uruguay)", "es_VE": "Español (Venezuela)",
}

_RE_APOSTROFO = re.compile(r"['’]")
_RE_SUPERLATIVO = re.compile(r"^(.{2,}?)(?:ísim|isim)(?:o|a|os|as)$", re.IGNORECASE)
_TILDES = str.maketrans("aeiou", "áéíóú")


def _bases_superlativo(raiz: str) -> list[str]:
    """Palabras de las que puede venir un superlativo: cansad-ísimo → cansado; riqu-ísimo → rico;
    amabil-ísimo → amable; felic-ísimo → feliz; rapid-ísimo → rápido; facil-ísimo → fácil."""
    raices = [raiz]
    if raiz.endswith("qu"):
        raices += [raiz[:-2] + "c", raiz[:-2] + "gu"]        # riqu → ric(o); antiqu → antigu(o)
    if raiz.endswith("gu"):
        raices.append(raiz[:-1])                             # largu → larg(o)
    if raiz.endswith("c"):
        raices += [raiz[:-1] + "z", raiz[:-1]]               # felic → feliz; jovenc → joven
    if raiz.endswith("bil"):
        raices.append(raiz[:-3] + "bl")                      # amabil → amabl(e)
    for vocal, diptongo in (("e", "ie"), ("o", "ue")):       # fort → fuert(e); nov → nuev(o)
        i = raiz.rfind(vocal)
        if i > 0:
            raices.append(raiz[:i] + diptongo + raiz[i + 1:])
    candidatas = []
    for r in raices:
        candidatas += [r + "o", r + "a", r + "e", r + "os", r]
    # Con tilde en alguna vocal: «rapid» + o → «rápido», «facil» → «fácil»
    con_tilde = []
    for c in candidatas:
        for i, letra in enumerate(c):
            if letra in "aeiou":
                con_tilde.append(c[:i] + letra.translate(_TILDES) + c[i + 1:])
    return candidatas + con_tilde


def _ruta_bytes(ruta: Path) -> bytes:
    """Hunspell abre archivos con fopen (ANSI): si la ruta tiene caracteres que no
    caben en la página de códigos de Windows se usa su forma corta 8.3."""
    try:
        return str(ruta).encode("mbcs")
    except UnicodeEncodeError:
        return ruta_corta(ruta).encode("mbcs", errors="replace")


class _Hunspell:
    """Envoltorio mínimo de la API C de Hunspell."""

    _lib = None
    carpeta: Path | None = None          # de dónde se cargó la DLL (una sola vez por proceso)

    @classmethod
    def _biblioteca(cls, carpeta: Path):
        if cls._lib is None:
            ruta = dll_en(carpeta)
            if ruta is None:
                raise OSError(f"No hay ninguna DLL de Hunspell en {carpeta}")
            try:
                os.add_dll_directory(str(carpeta))
            except (OSError, AttributeError):
                pass
            # Con la ruta completa, Windows busca sus dependencias (libstdc++, libgcc) en esa carpeta
            lib = ctypes.CDLL(str(ruta))
            cls.carpeta = carpeta
            lib.Hunspell_create.restype = c_void_p
            lib.Hunspell_create.argtypes = [c_char_p, c_char_p]
            lib.Hunspell_destroy.restype = None
            lib.Hunspell_destroy.argtypes = [c_void_p]
            lib.Hunspell_spell.restype = c_int
            lib.Hunspell_spell.argtypes = [c_void_p, c_char_p]
            lib.Hunspell_suggest.restype = c_int
            lib.Hunspell_suggest.argtypes = [c_void_p, POINTER(POINTER(c_char_p)), c_char_p]
            lib.Hunspell_free_list.restype = None
            lib.Hunspell_free_list.argtypes = [c_void_p, POINTER(POINTER(c_char_p)), c_int]
            lib.Hunspell_get_dic_encoding.restype = c_char_p
            lib.Hunspell_get_dic_encoding.argtypes = [c_void_p]
            cls._lib = lib
        return cls._lib

    def __init__(self, carpeta_dll: Path, aff: Path, dic: Path):
        self._lib = self._biblioteca(carpeta_dll)
        self._h = self._lib.Hunspell_create(_ruta_bytes(aff), _ruta_bytes(dic))
        if not self._h:
            raise OSError("Hunspell no pudo crear el corrector")
        codificacion = (self._lib.Hunspell_get_dic_encoding(self._h) or b"UTF-8").decode("ascii", "replace")
        self._cod = "utf-8" if codificacion.upper().replace("-", "") == "UTF8" else codificacion

    def correcta(self, palabra: str) -> bool:
        try:
            datos = palabra.encode(self._cod)
        except (UnicodeEncodeError, LookupError):
            return False
        return self._lib.Hunspell_spell(self._h, datos) != 0

    def sugerencias(self, palabra: str) -> list[str]:
        try:
            datos = palabra.encode(self._cod)
        except (UnicodeEncodeError, LookupError):
            return []
        lista = POINTER(c_char_p)()
        n = self._lib.Hunspell_suggest(self._h, ctypes.byref(lista), datos)
        try:
            return [lista[i].decode(self._cod, "replace") for i in range(n)]
        finally:
            if n:
                self._lib.Hunspell_free_list(self._h, ctypes.byref(lista), n)

    def cerrar(self):
        if self._h:
            self._lib.Hunspell_destroy(self._h)
            self._h = None


class CorrectorOrtografico:
    """Hunspell con caché de palabras y sugerencias. Seguro para usar desde varios hilos."""

    def __init__(self, dir_motores: Path | None):
        self._dir = dir_motores
        self._lock = threading.RLock()
        self._hunspell: _Hunspell | None = None
        self._cache: dict[str, bool] = {}
        self._cache_sug: dict[str, list[str]] = {}
        self._nombres: tuple[str, frozenset[str]] = ("", frozenset())
        self.variante = ""
        self.error = ""
        self.version_hunspell = ""        # la versión de la DLL que se está usando
        self.origen_hunspell = ""         # «incluida» (engines\hunspell) o «actualizada»

    def nombres_propios(self) -> frozenset[str]:
        """Entradas del diccionario que empiezan con mayúscula: nombres, apellidos, lugares y siglas
        («Flores», «Victoria», «ADN»). Sirve para no tomarlas por mayúsculas de más."""
        variante = self.variante
        if not variante or not self._dir:
            return frozenset()
        if self._nombres[0] == variante:
            return self._nombres[1]
        nombres = set()
        try:
            with open(self._dir / "diccionarios" / f"{variante}.dic", encoding="utf-8", errors="replace") as f:
                next(f, None)                                # la primera línea es el número de entradas
                for linea in f:
                    entrada = linea.split("/", 1)[0].strip()
                    if entrada[:1].isupper():
                        nombres.add(entrada)
        except OSError as e:
            log.warning("No se pudieron leer los nombres propios del diccionario: %s", e)
        self._nombres = (variante, frozenset(nombres))
        return self._nombres[1]

    @property
    def disponible(self) -> bool:
        return self._hunspell is not None

    def variantes_disponibles(self) -> list[str]:
        if not self._dir:
            return []
        carpeta = self._dir / "diccionarios"
        return [v for v in VARIANTES if (carpeta / f"{v}.aff").exists() and (carpeta / f"{v}.dic").exists()]

    def cargar(self, variante: str) -> bool:
        with self._lock:
            if self._hunspell and variante == self.variante:
                return True
            disponibles = self.variantes_disponibles()
            if not disponibles:
                self.error = "No se encontraron los diccionarios (carpeta engines\\diccionarios)."
                return False
            if variante not in disponibles:
                variante = "es_MX" if "es_MX" in disponibles else disponibles[0]
            # La DLL se carga una sola vez por proceso: la primera que funcione, de la más nueva
            # (una actualización ya probada) a la que trae la app
            if _Hunspell._lib is not None:
                opciones = [(self.version_hunspell, _Hunspell.carpeta, self.origen_hunspell)]
            else:
                opciones = carpetas_hunspell(self._dir)
            if not opciones:
                self.error = "No se encontró Hunspell (carpeta engines\\hunspell)."
                return False
            nuevo, fallos = None, []
            for version, carpeta_dll, origen in opciones:
                try:
                    nuevo = _Hunspell(carpeta_dll, self._dir / "diccionarios" / f"{variante}.aff",
                                      self._dir / "diccionarios" / f"{variante}.dic")
                    if not nuevo.correcta("casa"):
                        raise OSError("el diccionario no se cargó correctamente")
                    self.version_hunspell, self.origen_hunspell = version, origen
                    break
                except OSError as e:
                    fallos.append(f"{carpeta_dll}: {e}")
                    log.warning("Hunspell %s (%s) no funcionó: %s", version, carpeta_dll, e)
                    nuevo = None
            try:
                if nuevo is None:
                    raise OSError("; ".join(fallos))
            except OSError as e:
                self.error = f"No se pudo iniciar Hunspell: {e}"
                log.exception("Error al cargar Hunspell")
                return False
            if self._hunspell:
                self._hunspell.cerrar()
            self._hunspell = nuevo
            self.variante = variante
            self._cache.clear()
            self._cache_sug.clear()
            self.error = ""
            log.info("Hunspell listo con %s", variante)
            return True

    def es_correcta(self, palabra: str) -> bool:
        resultado = self._cache.get(palabra)
        if resultado is None:
            with self._lock:
                resultado = self._verificar(palabra)
                if len(self._cache) > 300_000:
                    self._cache.clear()
                self._cache[palabra] = resultado
        return resultado

    def _verificar(self, palabra: str) -> bool:
        h = self._hunspell
        if h is None or h.correcta(palabra):
            return True
        if "-" in palabra:
            partes = [p for p in palabra.split("-") if p]
            if partes and all(h.correcta(p) for p in partes):
                return True
        if _RE_APOSTROFO.search(palabra):
            partes = [p for p in _RE_APOSTROFO.split(palabra) if len(p) > 1]
            if partes and all(h.correcta(p) for p in partes):
                return True
        return self._superlativo_valido(palabra)

    def _superlativo_valido(self, palabra: str) -> bool:
        """«cansadísimo», «riquísimo», «facilísimo»: el diccionario no trae todos los superlativos.
        Solo vale con tilde (sin ella, «cansadisimo» es una falta)."""
        m = _RE_SUPERLATIVO.match(palabra)
        if not m or "ísim" not in palabra.lower():
            return False
        h = self._hunspell
        raiz = m.group(1).lower()
        return any(h.correcta(c) for c in _bases_superlativo(raiz))

    def sugerir(self, palabra: str, maximo: int = 8) -> list[str]:
        if palabra in self._cache_sug:
            return self._cache_sug[palabra]
        with self._lock:
            h = self._hunspell
            if h is None:
                return []
            sugerencias = h.sugerencias(palabra)
            # «cansadisimo» → «cansadísimo» (el diccionario no trae todos los superlativos)
            con_tilde = re.sub(r"isim(?=(?:o|a|os|as)$)", "ísim", palabra)
            if con_tilde != palabra and self._superlativo_valido(con_tilde):
                sugerencias = [con_tilde] + sugerencias
            # «yegar» → «llegar», «nobela» → «novela»: confusiones típicas de letras, delante
            confusiones = variantes_confusion(palabra, self.es_correcta, 2)
            sugerencias = confusiones + [s for s in sugerencias if s not in confusiones]
            # "mexico" -> "México": nombres propios que solo aparecen al probar con mayúscula
            if palabra.islower() and not any(s[:1].isupper() for s in sugerencias):
                mayuscula = palabra[0].upper() + palabra[1:]
                extra = [mayuscula] if h.correcta(mayuscula) else h.sugerencias(mayuscula)[:3]
                ya = {s.lower() for s in sugerencias}
                sugerencias = [s for s in extra if s[:1].isupper() and s.lower() not in ya] + sugerencias
            unicas = list(dict.fromkeys(s for s in sugerencias if s and s != palabra))[:maximo]
            self._cache_sug[palabra] = unicas
            return unicas

    def revisar(self, texto: str, ignoradas, ignorar_mayusculas: bool = True) -> list[Hallazgo]:
        """Palabras desconocidas de un párrafo (posiciones UTF-16, sin sugerencias aún)."""
        if self._hunspell is None or not texto.strip():
            return []
        mapa = MapaUTF16(texto)
        hallazgos = []
        for m in RE_TOKEN.finditer(enmascarar(texto)):
            token = m.group()
            if len(token) < 2 or "_" in token or any(c.isdigit() for c in token):
                continue
            if ignorar_mayusculas and token.isupper():
                continue
            if self.es_correcta(token) or ignoradas.contiene(token):
                continue
            inicio = mapa.a_utf16(m.start())
            hallazgos.append(Hallazgo(
                inicio=inicio,
                largo=mapa.a_utf16(m.end()) - inicio,
                categoria="ortografia",
                mensaje="Posible error ortográfico: la palabra no está en el diccionario.",
                texto=token,
                motor="hunspell",
                regla="HUNSPELL",
                descripcion="Diccionario Hunspell",
            ))
        return hallazgos

    def cerrar(self):
        with self._lock:
            if self._hunspell:
                self._hunspell.cerrar()
                self._hunspell = None
