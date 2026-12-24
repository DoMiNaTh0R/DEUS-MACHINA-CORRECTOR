"""
Mide el corrector con el banco de pruebas (tests\\banco\\, lo arma tools\\banco_pruebas.py).

    .venv\\Scripts\\python.exe tools\\medir_banco.py                                desarrollo, versión actual
    .venv\\Scripts\\python.exe tools\\medir_banco.py --version respaldos\\v1.2.0      otra versión guardada
    .venv\\Scripts\\python.exe tools\\medir_banco.py --motores                      cada motor solo y combinado
    .venv\\Scripts\\python.exe tools\\medir_banco.py --mitad prueba                 la mitad apartada (solo al final)

Cada texto pasa por el mismo código que usa la app, con los ajustes predeterminados. Las respuestas de
LanguageTool se guardan tal como llegan (tools\\descargas\\cache_lt.sqlite) y sirven para todas las
versiones, así que probar un cambio en las reglas propias tarda segundos.

Qué cuenta como qué:
    error       marca de ortografía, gramática, puntuación, tipografía o palabra duplicada
    consejo     marca de estilo (redundancias, adverbios en -mente, repeticiones cercanas): va aparte
    detectado   hay una marca de error encima del error
    corregido   aplicar la primera sugerencia deja la oración como debe quedar
    precisión   de cada 100 marcas de error, cuántas caen en un error (el resto sobra)
    F0.5        junta precisión y detección, y da más peso a no marcar de más

De la mitad «prueba» solo se imprimen totales: no se guardan ejemplos, para no ajustar reglas con ella.
"""
import argparse
import gzip
import hashlib
import json
import os
import random
import sqlite3
import sys
import tempfile
import time
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "tests" / "banco"
RESULTADOS = RAIZ / "tests" / "resultados" / "banco"
CACHE = RAIZ / "tools" / "descargas" / "cache_lt.sqlite"
PROCESOS = max(1, min(6, (os.cpu_count() or 4) // 2))
HILOS_LT = 8
CONSEJOS = {"ESTILO_REPETICION_CERCANA"}
sys.path.insert(0, str(RAIZ / "tools"))


# --------------------------------------------------------------------------
# Respuestas de LanguageTool guardadas
# --------------------------------------------------------------------------
def clave_lt(texto: str, idioma: str, quisquilloso: bool, reglas) -> str:
    return hashlib.sha1(f"{idioma}|{quisquilloso}|{','.join(reglas)}|{texto}".encode("utf-8")).hexdigest()


def _reducir(m: dict) -> dict:
    """Lo que la app usa de cada resultado de LanguageTool."""
    regla = m.get("rule") or {}
    return {"offset": m.get("offset", 0), "length": m.get("length", 0), "message": m.get("message", ""),
            "shortMessage": m.get("shortMessage", ""),
            "replacements": [{"value": r.get("value", "")} for r in (m.get("replacements") or [])[:8]],
            "rule": {"id": regla.get("id", ""), "subId": regla.get("subId", ""), "description": regla.get("description", ""),
                     "issueType": regla.get("issueType", ""), "category": {"id": (regla.get("category") or {}).get("id", "")}}}


class LTGuardado:
    """Hace de ServidorLT, pero responde con lo guardado."""

    def __init__(self, ruta: Path):
        self.con = sqlite3.connect(ruta, check_same_thread=False)
        self.con.execute("CREATE TABLE IF NOT EXISTS lt (clave TEXT PRIMARY KEY, valor BLOB) WITHOUT ROWID")
        self.listo, self.estado = True, "listo"

    def tiene(self, clave: str) -> bool:
        return self.con.execute("SELECT 1 FROM lt WHERE clave = ?", (clave,)).fetchone() is not None

    def revisar(self, texto, idioma="es", quisquilloso=False, reglas=()):
        fila = self.con.execute("SELECT valor FROM lt WHERE clave = ?",
                                (clave_lt(texto, idioma, quisquilloso, reglas),)).fetchone()
        if fila is None:
            raise KeyError(f"sin respuesta guardada de LanguageTool: {texto[:60]!r}")
        return json.loads(zlib.decompress(fila[0]))

    def guardar(self, filas):
        self.con.executemany("INSERT OR REPLACE INTO lt VALUES (?, ?)", filas)
        self.con.commit()


def texto_para_lt(trozo: list[tuple[int, str]]) -> tuple[str, list]:
    """Lo que esa versión del corrector le manda a LanguageTool, y dónde empieza cada párrafo."""
    from corrector.motores.analizador import Analizador
    from corrector.texto import largo_utf16
    if hasattr(Analizador, "texto_para_lt"):
        junto, bloques = Analizador.texto_para_lt(trozo)
        return junto, [(n, limpio.texto, pos) for n, limpio, pos in bloques]
    bloques, pos = [], 0
    for n, t in trozo:
        bloques.append((n, t, pos))
        pos += largo_utf16(t) + 2
    return "\n\n".join(t.replace("\u2028", "\n") for _, t in trozo), bloques


def parrafos_de(texto: str) -> list[tuple[int, str]]:
    return [(n, linea) for n, linea in enumerate(texto.split("\n")) if linea.strip()]


def completar_cache(textos: list[str], version: Path, quisquilloso: bool, datos: Path):
    """Pregunta a LanguageTool lo que falte (varias peticiones a la vez) y lo guarda."""
    ev = _cargar_version(version)
    from corrector.motores.analizador import trocear
    from corrector.motores.languagetool import ServidorLT
    op, cache = ev.opciones_app(), LTGuardado(CACHE)
    pedidos = {}
    for texto in textos:
        for trozo in trocear(parrafos_de(texto)):
            junto, _ = texto_para_lt(trozo)
            pedidos.setdefault(clave_lt(junto, op.idioma_lt, quisquilloso, op.reglas_lt_desactivadas), junto)
    faltan = [(k, t) for k, t in pedidos.items() if not cache.tiene(k)]
    if not faltan:
        return
    print(f"  LanguageTool: faltan {len(faltan)} de {len(pedidos)} textos...", flush=True)
    inicio = time.perf_counter()
    lt = ServidorLT(ev.rutas.dir_motores(), datos)
    lt.iniciar()
    if not lt.esperar_listo(180):
        sys.exit(f"LanguageTool no arrancó: {lt.estado} {lt.detalle}")
    try:
        def uno(x):
            m = lt.revisar(x[1], op.idioma_lt, quisquilloso, op.reglas_lt_desactivadas)
            return x[0], zlib.compress(json.dumps([_reducir(i) for i in m], ensure_ascii=False).encode("utf-8"))
        with ThreadPoolExecutor(HILOS_LT) as pool:
            lote = []
            for fila in pool.map(uno, faltan):
                lote.append(fila)
                if len(lote) >= 500:
                    cache.guardar(lote)
                    lote = []
            cache.guardar(lote)
    finally:
        lt.detener()
    print(f"  LanguageTool terminó en {time.perf_counter() - inicio:.0f} s", flush=True)


# --------------------------------------------------------------------------
# Motores (en varios procesos)
# --------------------------------------------------------------------------
_e = {}


def _cargar_version(version: Path):
    """Importa el corrector de esa carpeta (una versión por proceso)."""
    if "ev" not in _e:
        os.environ["CORRECTOR_MOTORES"] = str(RAIZ / "engines")
        sys.path.insert(0, str(version / "tools"))
        sys.path.insert(0, str(version))
        import evaluar_textos as ev
        if not str(Path(ev.__file__).resolve()).startswith(str(version.resolve())):
            raise RuntimeError(f"se importó {ev.__file__}, no la versión de {version}")
        _e["ev"] = ev
    return _e["ev"]


def _iniciar(version: str, datos: str, quisquilloso: bool, motores: bool):
    os.environ["CORRECTOR_DATOS"] = datos
    ev = _cargar_version(Path(version))
    from corrector import rutas
    from corrector.motores.analizador import Analizador
    from corrector.motores.contexto import ReglasContexto
    from corrector.motores.estilo import AnalizadorEstilo
    from corrector.motores.hunspell import CorrectorOrtografico
    from corrector.motores.morfologia import Morfologia
    carpeta = rutas.dir_motores()
    orto = CorrectorOrtografico(carpeta)
    if not orto.cargar("es_MX"):
        raise RuntimeError(orto.error)
    propio = Path(version) / "engines"                       # el léxico con el que salió esa versión
    morfologia = Morfologia(propio if (propio / "lexico").exists() else carpeta)
    estilo = AnalizadorEstilo(lambda p: orto.es_correcta(p))
    contexto = ReglasContexto(orto.es_correcta, orto.nombres_propios, morfologia)
    an = Analizador(orto, LTGuardado(CACHE), estilo, ev.SinIgnoradas(), contexto)
    an.morfologia = morfologia
    op = ev.opciones_app()
    op.quisquilloso = quisquilloso
    _e.update(orto=orto, estilo=estilo, contexto=contexto, an=an, op=op, motores=motores)


def _crudo(texto: str) -> list[dict]:
    """Lo que encuentra cada motor en cada párrafo, antes de juntarlo."""
    from corrector.motores.analizador import _Trabajo, trocear
    from corrector.motores.languagetool import repartir_resultados
    an, op, orto = _e["an"], _e["op"], _e["orto"]
    parrafos = parrafos_de(texto)
    an._vocabulario = an.contar_vocabulario(parrafos)
    trabajo = _Trabajo(1, an.epoca, parrafos, op, True)
    lt, lt_puro = {}, {}
    for trozo in trocear(parrafos):
        for n, _t, _m, hallazgos in an._revisar_trozo(trabajo, trozo):
            lt[n] = hallazgos
        if _e["motores"]:
            junto, bloques = texto_para_lt(trozo)
            matches = an._lt.revisar(junto, op.idioma_lt, op.quisquilloso, op.reglas_lt_desactivadas)
            lt_puro.update(repartir_resultados(matches, bloques))
    salida = []
    for n, linea in parrafos:
        if hasattr(an, "revisar_rapido"):
            rapidos = an.revisar_rapido(linea, op)
        else:                                                # hasta la 1.2.0
            rapidos = orto.revisar(linea, an._ignoradas, op.ignorar_mayusculas) + \
                _e["estilo"].revisar(linea, op.estilo, respaldo=False) + _e["contexto"].revisar(linea, op.contexto)
        r = {"n": n, "linea": linea, "lt": lt.get(n, []),
             **{motor: [h for h in rapidos if h.motor == motor] for motor in ("hunspell", "estilo", "contexto")}}
        if _e["motores"]:
            r["lt_puro"] = lt_puro.get(n, [])
            r["respaldo"] = _e["estilo"].revisar(linea, op.estilo, respaldo=True)
            for h in r["hunspell"]:
                h.sugerencias = h.sugerencias or orto.sugerir(h.texto)
        salida.append(r)
    return salida


def _juntar(crudo: list[dict], receta: str, texto: str) -> list[tuple]:
    """Marcas finales de una combinación de motores: (inicio, fin, motor, regla, categoría, sugerencias, amplio)."""
    ev = _e["ev"]
    from corrector.modelos import PRIORIDAD_MOTOR
    from corrector.motores.analizador import MOTORES_LT
    from corrector.texto import MapaUTF16
    inicios, pos = [], 0
    for linea in texto.split("\n"):
        inicios.append(pos)
        pos += len(linea) + 1
    marcas = []
    previa = dict(PRIORIDAD_MOTOR)
    if receta == "app, LanguageTool primero":
        PRIORIDAD_MOTOR.update(languagetool=5)
    try:
        for r in crudo:
            tope = len(r["linea"]) + 10_000
            if receta.startswith("app"):
                quedan = ev.aplicar([], r["hunspell"] + r["estilo"] + r["contexto"], tope)
                if receta == "app sin LanguageTool":
                    quedan = ev.aplicar([], r["hunspell"] + r["respaldo"] + r["contexto"], tope)
                elif receta == "app + todo Hunspell":
                    quedan = ev.aplicar(quedan, r["lt"], tope)
                else:
                    quedan = [m for m in quedan if m.h.motor not in MOTORES_LT]
                    quedan = ev.aplicar(quedan, r["lt"], tope)
            else:
                piezas = {"Hunspell": ["hunspell"], "LanguageTool": ["lt_puro"], "reglas de contexto": ["contexto"],
                          "estilo": ["estilo"], "Hunspell + contexto": ["hunspell", "contexto"],
                          "LanguageTool + Hunspell": ["lt"], "LanguageTool + contexto": ["contexto", "lt_puro"]}[receta]
                quedan = []
                for p in piezas:
                    quedan = ev.aplicar(quedan, r[p], tope)
            mapa, base = MapaUTF16(r["linea"]), inicios[r["n"]]
            marcas += [(base + mapa.a_py(m.inicio), base + mapa.a_py(m.fin), m.h.motor, m.h.regla, m.h.categoria,
                        tuple(m.h.sugerencias[:5]), m.h.amplio) for m in quedan]
    finally:
        PRIORIDAD_MOTOR.update(previa)
    return sorted(marcas, key=lambda m: m[:2])


def _procesar(textos: list[str], recetas: list[str]) -> list[dict]:
    salida = []
    for texto in textos:
        crudo = _crudo(texto)
        salida.append({receta: _juntar(crudo, receta, texto) for receta in recetas})
    return salida


# --------------------------------------------------------------------------
# Puntuación
# --------------------------------------------------------------------------
def es_consejo(m) -> bool:
    return m[4] == "estilo" or m[3] in CONSEJOS


def aplicar_primeras(texto: str, marcas) -> str:
    """El texto con la primera sugerencia de cada marca de error (sin encimarse)."""
    partes, pos = [], 0
    for a, b, _motor, _regla, _cat, sug, amplio in marcas:
        if amplio or not sug or a < pos:
            continue
        partes += [texto[pos:a], sug[0]]
        pos = b
    return "".join(partes) + texto[pos:]


_DOBLETES = str.maketrans({"’": "'", "“": '"', "”": '"', "«": '"', "»": '"'})


def igual(a: str, b: str) -> bool:
    """¿Son la misma oración? No distingue comillas ni «sólo»/«solo»."""
    a, b = (x.translate(_DOBLETES).replace("sólo", "solo").replace("Sólo", "Solo") for x in (a, b))
    return a == b


class Suma:
    """Aciertos, omisiones y marcas de más."""

    def __init__(self):
        self.n = self.detectados = self.primera = self.alguna = self.de_mas = self.limpios = 0

    def recall(self):
        return self.detectados / self.n if self.n else 0.0


def f_beta(p: float, r: float, beta: float) -> float:
    return (1 + beta ** 2) * p * r / (beta ** 2 * p + r) if p + r else 0.0


def puntuar_error(e: dict, marcas: list[tuple]) -> dict:
    from evaluar_textos import nucleo
    texto, a, b = e["texto"], e["inicio"], e["fin"]
    zonas = [nucleo(a, texto[a:b], e["bien"])] + [tuple(z) for z in e.get("zonas", [])]
    aceptables = [e["correcto"], *e.get("otras", [])]
    errores = [m for m in marcas if not m[6] and not es_consejo(m)]

    def deja_bien(m, s):
        nuevo = texto[:m[0]] + s + texto[m[1]:]
        return any(igual(nuevo, c) for c in aceptables)
    primera = [m for m in errores if m[5] and deja_bien(m, m[5][0])]
    alguna = primera or [m for m in errores if any(deja_bien(m, s) for s in m[5])]
    tocan = [m for m in errores if any(m[0] < zb + 1 and za - 1 < m[1] for za, zb in zonas)]
    buenas = {id(m) for m in tocan + primera + alguna}
    return {"detectado": bool(tocan or alguna), "primera": bool(primera), "alguna": bool(alguna),
            "de_mas": [m for m in errores if id(m) not in buenas], "tocan": tocan,
            "limpio": any(igual(aplicar_primeras(texto, errores), c) for c in aceptables)}


def puntuar_real(x: dict, marcas: list[tuple]) -> dict:
    """Compara los cambios que haría el corrector con los de cada persona; queda la que más se parece."""
    from banco_pruebas import cambios
    texto = x["texto"]
    errores = [m for m in marcas if not m[6] and not es_consejo(m)]
    hechos = set(cambios(texto, aplicar_primeras(texto, errores)))
    mejor = None
    for ref in x["referencias"]:
        pedidos = set(cambios(texto, ref))
        aciertos = len(hechos & pedidos)
        encima = sum(1 for a, b, _ in pedidos if any(m[0] < max(b, a + 1) and a < m[1] for m in errores))
        utiles = sum(1 for m in errores if any(m[0] < max(b, a + 1) and a < m[1] for a, b, _ in pedidos))
        r = {"pedidos": len(pedidos), "hechos": len(hechos), "aciertos": aciertos, "encima": encima,
             "marcas": len(errores), "utiles": utiles}
        p = aciertos / len(hechos) if hechos else 1.0
        rec = aciertos / len(pedidos) if pedidos else 1.0
        if mejor is None or f_beta(p, rec, 0.5) > mejor[0]:
            mejor = (f_beta(p, rec, 0.5), r)
    return mejor[1]


# --------------------------------------------------------------------------
# Banco
# --------------------------------------------------------------------------
def leer(nombre: str) -> list[dict]:
    with gzip.open(BANCO / f"{nombre}.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def leer_tsv(nombre: str, mitad: str) -> list[list[str]]:
    filas = [x.split("\t") for x in (BANCO / nombre).read_text(encoding="utf-8").splitlines()[1:] if x.strip()]
    return [f for f in filas if f[0] == mitad[0]]


def cargar_banco(mitad: str) -> dict:
    return {"correctos": leer(f"correctos_{mitad}"), "errores": leer(f"errores_{mitad}"), "reales": leer(f"reales_{mitad}"),
            "mexico": [{"fuente": f"escritas a mano: {f[1]}", "texto": f[2]} for f in leer_tsv("correctas_mexico.tsv", mitad)],
            "pares": [{"tema": f[1], "texto": f[2], "referencias": [f[2]] if f[3] == "=" else f[3].split(" || "),
                       "correcta": f[3] == "="} for f in leer_tsv("pares_minimos.tsv", mitad)]}


def medir(banco: dict, resultados: dict[str, dict], receta: str) -> dict:
    """Todas las cifras de una combinación de motores."""
    r = {}
    # 1) Texto correcto: cuánto se marca de más
    por_fuente, por_regla, sobrantes = defaultdict(Counter), Counter(), []
    for x in banco["correctos"] + banco["mexico"]:
        marcas = resultados[x["texto"]][receta]
        c = por_fuente["escritas a mano" if x["fuente"].startswith("escritas") else x["fuente"]]
        errores = [m for m in marcas if not m[6] and not es_consejo(m)]
        c["textos"] += 1
        c["palabras"] += len(x["texto"].split())
        c["errores"] += len(errores)
        c["consejos"] += sum(1 for m in marcas if not m[6] and es_consejo(m))
        c["tocados"] += bool(errores)
        for m in errores:
            por_regla[f"{m[2]}/{m[3]}"] += 1
            sobrantes.append((x["fuente"], x["texto"], m))
    total = Counter()
    for c in por_fuente.values():
        total.update(c)
    r["correctos"] = {k: dict(v) for k, v in por_fuente.items()} | {"total": dict(total)}
    # 2) Errores metidos por programa
    por_tipo, por_categoria, por_dificultad, suma = defaultdict(Suma), defaultdict(Suma), defaultdict(Suma), Suma()
    fallos, aciertos_regla, de_mas_regla = [], Counter(), Counter()
    for e in banco["errores"]:
        p = puntuar_error(e, resultados[e["texto"]][receta])
        for s in (por_tipo[e["tipo"]], por_categoria[e["categoria"]], por_dificultad[e["dificultad"]], suma):
            s.n += 1
            s.detectados += p["detectado"]
            s.primera += p["primera"]
            s.alguna += p["alguna"]
            s.de_mas += len(p["de_mas"])
            s.limpios += p["limpio"]
        for m in p["tocan"]:
            aciertos_regla[f"{m[2]}/{m[3]}"] += 1
        for m in p["de_mas"]:
            de_mas_regla[f"{m[2]}/{m[3]}"] += 1
            sobrantes.append((f"junto a un error ({e['tipo']})", e["texto"], m))
        if not p["primera"]:
            fallos.append((e, p))
    fp = total["errores"] + suma.de_mas
    marcas_error = suma.detectados + fp
    def cifras(aciertos, marcas):
        p, rec = (aciertos / marcas if marcas else 0.0), aciertos / suma.n
        return {"precision": p, "recall": rec, "f1": f_beta(p, rec, 1), "f05": f_beta(p, rec, 0.5)}
    r["deteccion"] = cifras(suma.detectados, marcas_error)
    r["correccion"] = cifras(suma.primera, marcas_error)
    r["errores"] = {"n": suma.n, "detectados": suma.detectados, "primera": suma.primera, "alguna": suma.alguna,
                    "limpios": suma.limpios, "de_mas": suma.de_mas}
    for nombre, grupo in (("tipos", por_tipo), ("categorias", por_categoria), ("dificultades", por_dificultad)):
        r[nombre] = {k: {"n": s.n, "detectados": s.detectados, "primera": s.primera, "alguna": s.alguna,
                         "limpios": s.limpios, "de_mas": s.de_mas} for k, s in grupo.items()}
    # 3) Errores de personas
    grupos = defaultdict(Counter)
    for x in banco["reales"]:
        c = grupos[x["grupo"]]
        c["textos"] += 1
        c.update(puntuar_real(x, resultados[x["texto"]][receta]))
    r["reales"] = {}
    for g, c in grupos.items():
        p = c["aciertos"] / c["hechos"] if c["hechos"] else 0.0
        rec = c["aciertos"] / c["pedidos"] if c["pedidos"] else 0.0
        r["reales"][g] = dict(c) | {"precision": p, "recall": rec, "f05": f_beta(p, rec, 0.5),
                                    "encima_pct": c["encima"] / c["pedidos"] if c["pedidos"] else 0.0,
                                    "utiles_pct": c["utiles"] / c["marcas"] if c["marcas"] else 0.0}
    # 4) Pares mínimos
    pares = Counter()
    malos = []
    for x in banco["pares"]:
        errores = [m for m in resultados[x["texto"]][receta] if not m[6] and not es_consejo(m)]
        queda = aplicar_primeras(x["texto"], errores)
        ok = not errores if x["correcta"] else any(igual(queda, ref) for ref in x["referencias"])
        clase = "correctas" if x["correcta"] else "con_error"
        pares[clase] += 1
        pares[clase + "_bien"] += ok
        pares["con_error_vistas"] += (not x["correcta"]) and bool(errores)
        if not ok:
            malos.append((x, errores, queda))
    r["pares"] = dict(pares)
    r["reglas"] = {k: {"aciertos": aciertos_regla[k], "en_correcto": por_regla[k], "junto_a_error": de_mas_regla[k]}
                   for k in set(aciertos_regla) | set(por_regla) | set(de_mas_regla)}
    r["_detalle"] = {"sobrantes": sobrantes, "fallos": fallos, "malos": malos}
    return r


def pct(a, b):
    return f"{100 * a / b:.1f} %" if b else "—"


def resumen(r: dict) -> list[str]:
    t, e, d, c = r["correctos"]["total"], r["errores"], r["deteccion"], r["correccion"]
    lineas = [
        f"Texto correcto: {t['errores']} marcas de error en {t['palabras']} palabras "
        f"({1000 * t['errores'] / t['palabras']:.2f} por mil); {pct(t['tocados'], t['textos'])} de {t['textos']} textos con "
        f"alguna; consejos de estilo: {1000 * t['consejos'] / t['palabras']:.2f} por mil",
        f"Errores fabricados ({e['n']}): detectados {pct(e['detectados'], e['n'])}, 1.ª sugerencia correcta "
        f"{pct(e['primera'], e['n'])}, alguna {pct(e['alguna'], e['n'])}, oración impecable {pct(e['limpios'], e['n'])}, "
        f"{e['de_mas']} marcas de más",
        f"Detección: precisión {100 * d['precision']:.1f}, recall {100 * d['recall']:.1f}, F1 {100 * d['f1']:.1f}, "
        f"F0.5 {100 * d['f05']:.1f} | Corrección: precisión {100 * c['precision']:.1f}, recall {100 * c['recall']:.1f}, "
        f"F1 {100 * c['f1']:.1f}, F0.5 {100 * c['f05']:.1f}"]
    for g, x in r["reales"].items():
        lineas.append(f"Errores reales, {g} ({x['textos']} textos, {x['pedidos']} cambios): marcados {100 * x['encima_pct']:.1f} %, "
                      f"arreglados igual {100 * x['recall']:.1f} %, marcas que caen en un cambio {100 * x['utiles_pct']:.1f} %, "
                      f"F0.5 {100 * x['f05']:.1f}")
    p = r["pares"]
    lineas.append(f"Pares mínimos: correctas sin tocar {p.get('correctas_bien', 0)}/{p.get('correctas', 0)}, "
                  f"con error arregladas {p.get('con_error_bien', 0)}/{p.get('con_error', 0)} (marcadas {p.get('con_error_vistas', 0)})")
    return lineas


def tablas(r: dict) -> list[str]:
    lineas = ["", "| Categoría | Errores | Detectados | 1.ª bien | Alguna bien | Oración impecable |", "|---|---:|---:|---:|---:|---:|"]
    for k, s in sorted(r["categorias"].items(), key=lambda x: -x[1]["n"]):
        lineas.append(f"| {k} | {s['n']} | {pct(s['detectados'], s['n'])} | {pct(s['primera'], s['n'])} | "
                      f"{pct(s['alguna'], s['n'])} | {pct(s['limpios'], s['n'])} |")
    lineas += ["", "| Tipo de error | Errores | Detectados | 1.ª bien | Alguna bien |", "|---|---:|---:|---:|---:|"]
    for k, s in sorted(r["tipos"].items(), key=lambda x: -x[1]["primera"] / x[1]["n"]):
        lineas.append(f"| {k} | {s['n']} | {pct(s['detectados'], s['n'])} | {pct(s['primera'], s['n'])} | {pct(s['alguna'], s['n'])} |")
    lineas += ["", "| Texto correcto | Textos | Palabras | Marcas de error por mil | Textos con alguna | Consejos por mil |",
               "|---|---:|---:|---:|---:|---:|"]
    for k, c in r["correctos"].items():
        lineas.append(f"| {k} | {c['textos']} | {c['palabras']} | {1000 * c['errores'] / c['palabras']:.2f} | "
                      f"{pct(c['tocados'], c['textos'])} | {1000 * c['consejos'] / c['palabras']:.2f} |")
    return lineas


def guardar_detalle(r: dict, ruta: Path):
    """Ejemplos para revisar a mano (solo con la mitad de desarrollo)."""
    def marca(texto, m, ancho=60):
        a, b = m[0], m[1]
        return (f"{texto[max(0, a - ancho):a]}⟦{texto[a:b]}⟧{texto[b:b + ancho]}".replace("\n", " ⏎ ")
                + f"  → {list(m[5][:3])}  [{m[2]}/{m[3]}]")
    d = r["_detalle"]
    with open(f"{ruta}.sobrantes.txt", "w", encoding="utf-8") as f:
        grupos = defaultdict(list)
        for fuente, texto, m in d["sobrantes"]:
            grupos[f"{m[2]}/{m[3]}"].append((fuente, texto, m))
        for regla, lista in sorted(grupos.items(), key=lambda x: -len(x[1])):
            f.write(f"\n=== {regla}: {len(lista)}\n")
            for fuente, texto, m in lista:
                f.write(f"({fuente}) {marca(texto, m)}\n")
    with open(f"{ruta}.fallos.txt", "w", encoding="utf-8") as f:
        for e, p in sorted(d["fallos"], key=lambda x: x[0]["tipo"]):
            estado = "sin marca" if not p["detectado"] else ("otra sugerencia" if p["alguna"] else "mal corregido")
            t, a, b = e["texto"], e["inicio"], e["fin"]
            f.write(f"[{e['tipo']}] {estado}: {e['mal']!r} → {e['bien']!r}\n    {t[max(0, a - 70):a]}⟦{t[a:b]}⟧{t[b:b + 70]}\n")
            for m in p["tocan"][:2]:
                f.write(f"    marca {m[2]}/{m[3]}: {t[m[0]:m[1]]!r} → {list(m[5][:3])}\n")
    with open(f"{ruta}.pares.txt", "w", encoding="utf-8") as f:
        for x, errores, queda in d["malos"]:
            f.write(f"[{x['tema']}] {'CORRECTA' if x['correcta'] else 'CON ERROR'}: {x['texto']}\n    queda: {queda}\n")
            if not x["correcta"]:
                f.write(f"    debía: {' || '.join(x['referencias'])}\n")
            for m in errores:
                f.write(f"    marca {m[2]}/{m[3]}: {x['texto'][m[0]:m[1]]!r} → {list(m[5][:3])}\n")


RECETAS_MOTORES = ["Hunspell", "LanguageTool", "reglas de contexto", "Hunspell + contexto", "LanguageTool + Hunspell",
                   "LanguageTool + contexto", "app sin LanguageTool", "app, LanguageTool primero", "app + todo Hunspell", "app"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mitad", choices=("desarrollo", "desarrollo2", "prueba"), default="desarrollo")
    p.add_argument("--version", default=str(RAIZ), help="carpeta con la versión que se mide (con corrector\\ y tools\\)")
    p.add_argument("--nombre", default="", help="nombre para los archivos de resultados")
    p.add_argument("--motores", action="store_true", help="mide cada motor solo y varias combinaciones")
    p.add_argument("--quisquilloso", action="store_true", help="LanguageTool en modo quisquilloso")
    p.add_argument("--tablas", action="store_true", help="imprime también las tablas por categoría y tipo")
    args = p.parse_args()
    version = Path(args.version).resolve()
    nombre = args.nombre or (version.name if version != RAIZ else "actual")
    inicio = time.perf_counter()
    datos = Path(tempfile.mkdtemp(prefix="medir_banco_"))      # sin las actualizaciones instaladas: motores de fábrica
    os.environ["CORRECTOR_DATOS"] = str(datos)
    banco = cargar_banco(args.mitad)
    textos = list(dict.fromkeys(x["texto"] for grupo in banco.values() for x in grupo))
    completar_cache(textos, version, args.quisquilloso, datos)
    recetas = RECETAS_MOTORES if args.motores else ["app"]
    orden = list(textos)
    random.Random(1).shuffle(orden)                            # reparte los textos largos entre los procesos
    lotes = [orden[i:i + 120] for i in range(0, len(orden), 120)]
    resultados = {}
    with ProcessPoolExecutor(PROCESOS, initializer=_iniciar,
                             initargs=(str(version), str(datos), args.quisquilloso, args.motores)) as pool:
        for lote, salida in zip(lotes, pool.map(_procesar, lotes, [recetas] * len(lotes))):
            resultados.update(zip(lote, salida))
    print(f"{nombre}, mitad «{args.mitad}»: {len(textos)} textos en {time.perf_counter() - inicio:.0f} s\n", flush=True)
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    todo = {}
    for receta in recetas:
        r = medir(banco, resultados, receta)
        if args.motores:
            print(f"--- {receta}")
        print("\n".join(resumen(r) + (tablas(r) if args.tablas and receta == "app" else [])), flush=True)
        base = RESULTADOS / f"{nombre}_{args.mitad}"
        if receta == "app" and args.mitad != "prueba":       # de «prueba» solo se miran los totales
            guardar_detalle(r, base)
        r.pop("_detalle")
        todo[receta] = r
    sufijo = ("_motores" if args.motores else "") + ("_quisquilloso" if args.quisquilloso else "")
    (RESULTADOS / f"{nombre}_{args.mitad}{sufijo}.json").write_text(
        json.dumps(todo, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
