"""
Descarga los textos públicos con los que se mide el corrector (tools\\banco_pruebas.py).

    .venv\\Scripts\\python.exe -I -X utf8 tools\\descargar_corpus.py

Quedan en tools\\descargas\\corpus (unos 50 MB). No entran en la app ni en el instalador.

    cows\\        COWS-L2H, UC Davis (Apache 2.0): redacciones en español con errores reales y su
                 corrección hecha por profesores
    ud\\          Universal Dependencies AnCora (CC BY 4.0) y GSD (CC BY-SA 4.0): prensa y web con
                 análisis gramatical
    tatoeba\\     frases cotidianas (CC BY 2.0 FR)
    wikipedia\\   artículos destacados y ediciones que corrigen ortografía (CC BY-SA 4.0)
    gutenberg\\   novelas de dominio público

manifiesto.json guarda la dirección, la licencia, el tamaño y el SHA-256 de cada archivo.
"""
import hashlib
import html
import json
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "tools" / "descargas" / "corpus"
UA = {"User-Agent": "CorrectorTextosLocal/1.3 (evaluacion local de un corrector)"}
WIKI = "https://es.wikipedia.org/w/api.php?"
SEMILLA = 20261223
# Wikipedia limita las peticiones anónimas: se piden pocas y bien aprovechadas (las introducciones
# llegan de veinte en veinte) y, si pide esperar, se espera
N_ENTRADAS = 400                      # artículos de los que se toma la introducción
N_ARTICULOS = 30                      # y de los que se toma el texto completo
PAGINAS_CAMBIOS = 40                  # 500 ediciones por página
MAX_EDICIONES = 150
PAUSA_WIKI = 1.0                      # segundos entre peticiones a Wikipedia

UD = "https://raw.githubusercontent.com/UniversalDependencies/"
DIRECTOS = [
    ("ud", UD + "UD_Spanish-AnCora/master/es_ancora-ud-dev.conllu", "CC BY 4.0"),
    ("ud", UD + "UD_Spanish-AnCora/master/es_ancora-ud-test.conllu", "CC BY 4.0"),
    ("ud", UD + "UD_Spanish-GSD/master/es_gsd-ud-dev.conllu", "CC BY-SA 4.0"),
    ("ud", UD + "UD_Spanish-GSD/master/es_gsd-ud-test.conllu", "CC BY-SA 4.0"),
    ("tatoeba", "https://downloads.tatoeba.org/exports/per_language/spa/spa_sentences.tsv.bz2", "CC BY 2.0 FR"),
    ("gutenberg", "https://www.gutenberg.org/cache/epub/49836/pg49836.txt", "dominio público"),
    ("gutenberg", "https://www.gutenberg.org/cache/epub/13507/pg13507.txt", "dominio público"),
    ("gutenberg", "https://www.gutenberg.org/cache/epub/15725/pg15725.txt", "dominio público"),
    ("gutenberg", "https://www.gutenberg.org/cache/epub/17340/pg17340.txt", "dominio público"),
]
_RE_COMENTARIO = re.compile(r"ortograf|\btildes?\b|acentu|erratas?|typo|concordancia|gram[aá]tic", re.I)


def pedir(url: str, espera: float = 60, intentos: int = 3) -> bytes:
    for n in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=espera) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == intentos - 1:
                raise
            espera_429 = min(90, int(e.headers.get("Retry-After") or 0) or 10 * (n + 1))
            print(f"    el sitio pide esperar {espera_429} s", flush=True)
            time.sleep(espera_429 + 1)
        except OSError:
            if n == intentos - 1:
                raise
            time.sleep(1.5 * (n + 1))
    raise OSError(url)


_turno = threading.Lock()
_ultima = [0.0]
_hechas = [0]


def api(**parametros) -> dict:
    """Una petición a la API de Wikipedia, de una en una y con pausa entre ellas."""
    with _turno:
        falta = PAUSA_WIKI - (time.monotonic() - _ultima[0])
        if falta > 0:
            time.sleep(falta)
        r = _api(parametros)
        _ultima[0] = time.monotonic()
        _hechas[0] += 1
        if _hechas[0] % 10 == 0:
            print(f"    {_hechas[0]} peticiones a Wikipedia", flush=True)
        return r


def _api(parametros: dict) -> dict:
    return json.loads(pedir(WIKI + urllib.parse.urlencode({"format": "json", "formatversion": 2, **parametros}), intentos=6))


def guardar(carpeta: str, nombre: str, datos: bytes, url: str, licencia: str) -> dict:
    ruta = DESTINO / carpeta / nombre
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(datos)
    return {"archivo": f"{carpeta}/{nombre}", "url": url, "licencia": licencia, "bytes": len(datos),
            "sha256": hashlib.sha256(datos).hexdigest()}


def directo(carpeta, url, licencia):
    return [guardar(carpeta, url.rsplit("/", 1)[1], pedir(url, 120), url, licencia)]


def cows():
    lista = json.loads(pedir("https://api.github.com/repos/ucdaviscl/cowsl2h/contents/csv"))
    archivos = [(x["name"], x["download_url"]) for x in lista if x["name"].endswith(".csv")]
    with ThreadPoolExecutor(6) as pool:
        return list(pool.map(lambda x: guardar("cows", x[0], pedir(x[1], 120), x[1], "Apache 2.0"), archivos))


def articulos():
    """Prosa de una muestra fija (con semilla) de los artículos destacados."""
    titulos, sigue = [], {}
    while True:
        d = api(action="query", list="categorymembers", cmtitle="Categoría:Wikipedia:Artículos destacados",
                cmnamespace=0, cmlimit=500, **sigue)
        titulos += [x["title"] for x in d["query"]["categorymembers"]]
        sigue = d.get("continue", {})
        if not sigue:
            break
    muestra = random.Random(SEMILLA).sample(sorted(titulos), min(N_ENTRADAS + N_ARTICULOS, len(titulos)))
    datos = []
    for i in range(N_ARTICULOS, len(muestra), 20):            # introducciones: hasta 20 por petición
        d = api(action="query", prop="extracts|info", explaintext=1, exintro=1, exlimit=20,
                titles="|".join(muestra[i:i + 20]))
        datos += [{"titulo": p["title"], "revision": p.get("lastrevid"), "texto": p.get("extract", "")}
                  for p in d["query"]["pages"]]
    for titulo in muestra[:N_ARTICULOS]:                      # texto completo: de uno en uno
        p = api(action="query", prop="extracts|info", explaintext=1, titles=titulo)["query"]["pages"][0]
        datos.append({"titulo": titulo, "revision": p.get("lastrevid"), "texto": p.get("extract", "")})
    datos = [x for x in datos if len(x["texto"]) > 300]
    contenido = json.dumps(datos, ensure_ascii=False, indent=1).encode("utf-8")
    return [guardar("wikipedia", "destacados.json", contenido, WIKI, "CC BY-SA 4.0")]


def _diferencias(tabla: str) -> list[tuple[str, str]]:
    """Pares (línea antes, línea después) de las filas modificadas de un diff de MediaWiki."""
    pares = []
    for fila in re.findall(r"<tr>(.*?)</tr>", tabla, re.S):
        antes = re.search(r'<td class="diff-deletedline[^"]*"[^>]*>(.*?)</td>', fila, re.S)
        despues = re.search(r'<td class="diff-addedline[^"]*"[^>]*>(.*?)</td>', fila, re.S)
        if antes and despues:
            pares.append(tuple(html.unescape(re.sub(r"<[^>]+>", "", x.group(1))).strip() for x in (antes, despues)))
    return pares


def ediciones():
    """Ediciones recientes cuyo resumen dice que corrigen ortografía o gramática."""
    candidatas, sigue = [], {}
    for _ in range(PAGINAS_CAMBIOS):
        d = api(action="query", list="recentchanges", rcnamespace=0, rctype="edit", rcshow="!bot",
                rcprop="ids|comment|sizes|tags", rclimit=500, **sigue)
        for c in d["query"]["recentchanges"]:
            if _RE_COMENTARIO.search(c.get("comment", "")) and abs(c["newlen"] - c["oldlen"]) < 60 \
                    and "mw-reverted" not in c.get("tags", []):
                candidatas.append((c["old_revid"], c["revid"]))
        sigue = d.get("continue", {})
        if not sigue:
            break

    def una(par):
        try:
            d = api(action="compare", fromrev=par[0], torev=par[1], prop="diff")
            return {"de": par[0], "a": par[1], "pares": _diferencias(d["compare"]["body"])}
        except (OSError, KeyError):
            return None
    print(f"    {len(candidatas)} ediciones que dicen corregir ortografía", flush=True)
    datos = [x for x in map(una, candidatas[:MAX_EDICIONES]) if x and x["pares"]]
    contenido = json.dumps(datos, ensure_ascii=False, indent=1).encode("utf-8")
    return [guardar("wikipedia", "ediciones_ortografia.json", contenido, WIKI, "CC BY-SA 4.0")]


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
    tareas = {url.rsplit("/", 1)[1]: (lambda c=c, u=url, l=lic: directo(c, u, l)) for c, url, lic in DIRECTOS}
    tareas |= {"COWS-L2H": cows, "Wikipedia: artículos destacados": articulos,
               "Wikipedia: ediciones de ortografía": ediciones}
    solo = [a for a in sys.argv[1:] if not a.startswith("-")]
    if solo:
        tareas = {k: v for k, v in tareas.items() if any(s.lower() in k.lower() for s in solo)}
    ruta_manifiesto = DESTINO / "manifiesto.json"
    manifiesto = json.loads(ruta_manifiesto.read_text(encoding="utf-8")) if ruta_manifiesto.exists() else {}
    t0 = time.perf_counter()
    with ThreadPoolExecutor(8) as pool:
        futuros = {pool.submit(f): k for k, f in tareas.items()}
        for futuro, nombre in futuros.items():
            try:
                filas = futuro.result()
            except Exception as e:
                print(f"  FALLÓ {nombre}: {e}", flush=True)
                continue
            for fila in filas:
                fila["fecha"] = time.strftime("%Y-%m-%d")
                manifiesto[fila["archivo"]] = fila
            print(f"  {nombre}: {len(filas)} archivo(s), {sum(f['bytes'] for f in filas) / 1e6:.1f} MB "
                  f"[{time.perf_counter() - t0:.0f} s]", flush=True)
    ruta_manifiesto.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(manifiesto)} archivos, {sum(f['bytes'] for f in manifiesto.values()) / 1e6:.1f} MB en {DESTINO}")


if __name__ == "__main__":
    main()
