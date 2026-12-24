"""
Mide el corrector con textos de prueba que traen sus errores anotados en un .csv.

    .venv\\Scripts\\python.exe tools\\evaluar_textos.py                 los textos de tests\\
    .venv\\Scripts\\python.exe tools\\evaluar_textos.py --rapido        reutiliza LanguageTool guardado
    .venv\\Scripts\\python.exe tools\\evaluar_textos.py --salida DIR    dónde dejar los informes

Pasa cada texto por los mismos motores y con las mismas opciones que la app (Hunspell, reglas de
contexto, estilo y LanguageTool, con los ajustes predeterminados) y junta las marcas igual que el
editor (si dos motores marcan lo mismo, gana el de más prioridad). Después cruza cada marca con
los errores anotados:

    detectado     hay una marca encima del error
    1.ª correcta  aplicar la primera sugerencia deja el texto como el .csv dice que debe quedar
    corregible    alguna de las sugerencias lo deja bien

Formatos de .csv que entiende:
  - con posiciones: pos_inicio, pos_fin, error, correccion, categoria, tipo  (índices de Python)
  - por bloques:    bloque, tipo_de_error, original_correcto, con_error        (se buscan en el texto)

Los resultados de LanguageTool de cada párrafo se guardan en la carpeta de salida (lt_cache.json):
con --rapido se reutilizan, así se pueden probar cambios en las reglas propias en segundos.
"""
import argparse
import bisect
import csv
import json
import os
import re
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from corrector import rutas  # noqa: E402
from corrector.config import AJUSTES_PREDETERMINADOS  # noqa: E402
from corrector.modelos import PRIORIDAD_MOTOR, Hallazgo  # noqa: E402
from corrector.motores.analizador import MOTORES_LT, MOTORES_RAPIDOS, Analizador, OpcionesAnalisis, trocear  # noqa: E402
from corrector.motores.contexto import OpcionesContexto, ReglasContexto  # noqa: E402
from corrector.motores.estilo import AnalizadorEstilo, OpcionesEstilo  # noqa: E402
from corrector.motores.hunspell import CorrectorOrtografico  # noqa: E402
from corrector.motores.languagetool import ServidorLT, idioma_lt  # noqa: E402
from corrector.motores.morfologia import Morfologia  # noqa: E402
from corrector.texto import MapaUTF16  # noqa: E402

TEXTOS = [
    ("texto_con_errores.txt", None),
    ("2texto_con_errores_40000_palabras.txt", "2texto_con_errores_registro_de_errores.csv"),
    ("3texto_con_errores_70k.txt", "3errores_70k.csv"),
]

# Tipos del .csv por bloques cuyo «con_error» es una ventana de texto alrededor del error
_VENTANA = {"palabras pegadas", "palabra partida", "doble espacio", "coma sobrante", "coma omitida",
            "punto final omitido", "minúscula tras punto", "punto sin espacio", "puntuación duplicada",
            "espacio antes de coma", "coma sin espacio", "minúscula inicial"}
_NO_LOCALIZABLE = {"signo de apertura omitido", "signo de cierre omitido"}


# --------------------------------------------------------------------------
# Motores (como en la app, sin interfaz)
# --------------------------------------------------------------------------
class SinIgnoradas:
    def contiene(self, palabra):
        return False


class Marca:
    """Lo mínimo de ErrorEditor que necesita la regla de duplicados del editor."""
    __slots__ = ("h", "inicio", "fin")

    def __init__(self, h: Hallazgo, inicio: int, fin: int):
        self.h, self.inicio, self.fin = h, inicio, fin


def resolver_duplicado(h: Hallazgo, a: int, b: int, existentes: list) -> bool:
    """Copia de EditorCorrector._resolver_duplicado (sin importar la interfaz)."""
    for e in list(existentes):
        if e.h.amplio != h.amplio:
            continue
        if e.h.categoria != h.categoria and "contexto" not in (e.h.motor, h.motor) and not (
                {e.h.motor, h.motor} == {"languagetool", "hunspell"} and (e.inicio, e.fin) == (a, b) and
                {e.h.categoria, h.categoria} == {"ortografia", "gramatica"}):
            continue
        if e.inicio < b and a < e.fin:
            if e.h.motor == h.motor and (e.inicio, e.fin) != (a, b):
                continue
            if PRIORIDAD_MOTOR.get(h.motor, 0) > PRIORIDAD_MOTOR.get(e.h.motor, 0):
                existentes.remove(e)
            else:
                return False
    return True


def aplicar(quedan: list, hallazgos: list[Hallazgo], largo_parrafo: int) -> list:
    for h in hallazgos:
        if h.largo <= 0 or h.fin > largo_parrafo:
            continue
        if resolver_duplicado(h, h.inicio, h.fin, quedan):
            quedan.append(Marca(h, h.inicio, h.fin))
    return quedan


def opciones_app() -> OpcionesAnalisis:
    a = AJUSTES_PREDETERMINADOS
    return OpcionesAnalisis(
        usar_lt=True, idioma_lt=idioma_lt(a["variante"]), quisquilloso=a["lt_quisquilloso"],
        ignorar_mayusculas=a["ignorar_mayusculas"],
        estilo=OpcionesEstilo(redundancias=a["estilo_redundancias"], repeticiones=a["estilo_repeticiones"],
                              distancia_repeticion=int(a["estilo_distancia_repeticion"]),
                              oraciones_largas=a["estilo_oraciones_largas"],
                              max_palabras_oracion=int(a["estilo_max_palabras_oracion"]),
                              adverbios_mente=a["estilo_adverbios_mente"]),
        contexto=OpcionesContexto(tildes=a["contexto_tildes"], puntuacion=a["contexto_puntuacion"],
                                  mayusculas=a["contexto_mayusculas"], expresiones=a["contexto_expresiones"],
                                  numeros=a["contexto_numeros"], concordancia=a["contexto_concordancia"]),
        reglas_lt_desactivadas=("COMILLAS_TIPOGRAFICAS",))


class Motores:
    def __init__(self, cache: Path, rapido: bool):
        motores = rutas.dir_motores()
        if motores is None:
            sys.exit("Faltan los motores (engines\\). Ejecuta tools\\preparar_motores.py")
        self.orto = CorrectorOrtografico(motores)
        if not self.orto.cargar(AJUSTES_PREDETERMINADOS["variante"]):
            sys.exit(f"Hunspell no disponible: {self.orto.error}")
        self.estilo = AnalizadorEstilo(lambda p: self.orto.es_correcta(p))
        self.morfologia = Morfologia(motores)
        self.contexto = ReglasContexto(self.orto.es_correcta, self.orto.nombres_propios, self.morfologia)
        self.ignoradas = SinIgnoradas()
        self.opciones = opciones_app()
        self.cache_ruta = cache
        self.cache: dict[str, list] = {}
        if rapido and cache.exists():
            self.cache = json.loads(cache.read_text(encoding="utf-8"))
        self._datos = Path(tempfile.mkdtemp(prefix="evaluar_corrector_"))
        self.lt = ServidorLT(motores, self._datos)
        self.lt.memoria_mb = int(AJUSTES_PREDETERMINADOS["lt_memoria_mb"])
        self.analizador = Analizador(self.orto, self.lt, self.estilo, self.ignoradas, self.contexto)
        self.analizador.morfologia = self.morfologia

    def _arrancar_lt(self):
        if self.lt.listo:
            return
        print("  arrancando LanguageTool...", flush=True)
        self.lt.iniciar()
        if not self.lt.esperar_listo(180):
            sys.exit(f"LanguageTool no arrancó: {self.lt.estado} {self.lt.detalle}")

    def cerrar(self):
        self.lt.detener()
        self.cache_ruta.parent.mkdir(parents=True, exist_ok=True)
        self.cache_ruta.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")

    def _lt_parrafos(self, parrafos: list[tuple[int, str]]) -> dict[int, list[Hallazgo]]:
        """Resultados de LanguageTool (+ tildes de Hunspell) por párrafo, como _revisar_trozo."""
        faltan = [(n, t) for n, t in parrafos if t not in self.cache]
        if faltan:
            self._arrancar_lt()
            from corrector.motores.analizador import _Trabajo
            trabajo = _Trabajo(1, self.analizador.epoca, faltan, self.opciones, True)
            trozos = trocear(faltan)
            print(f"  LanguageTool: {len(faltan)} párrafos en {len(trozos)} trozos...", flush=True)
            inicio = time.perf_counter()
            with ThreadPoolExecutor(4) as pool:
                for salida in pool.map(lambda tr: self.analizador._revisar_trozo(trabajo, tr), trozos):
                    for _num, texto, _motores, hallazgos in salida or []:
                        self.cache[texto] = [asdict(h) for h in hallazgos]
            print(f"  LanguageTool terminó en {time.perf_counter() - inicio:.0f} s", flush=True)
        return {n: [Hallazgo(**d) for d in self.cache.get(t, [])] for n, t in parrafos}

    def revisar(self, texto: str) -> list[tuple[int, int, Hallazgo]]:
        """Marcas finales (inicio y fin en índices de Python del texto completo)."""
        op = self.opciones
        lineas = texto.split("\n")
        parrafos, inicios, pos = [], [], 0
        for n, linea in enumerate(lineas):
            inicios.append(pos)
            if linea.strip():
                parrafos.append((n, linea))
            pos += len(linea) + 1
        self.analizador._vocabulario = self.analizador.contar_vocabulario(parrafos)   # como en un análisis completo
        lt = self._lt_parrafos(parrafos)
        marcas = []
        for n, linea in parrafos:
            # 1) motores rápidos (análisis completo: con Hunspell)
            quedan = aplicar([], self.analizador.revisar_rapido(linea, op), len(linea) + 10_000)
            # 2) LanguageTool reemplaza a Hunspell
            quedan = [m for m in quedan if m.h.motor not in MOTORES_LT]
            mapa = MapaUTF16(linea)
            quedan = aplicar(quedan, lt[n], len(linea) + 10_000)
            for m in quedan:
                a, b = mapa.a_py(m.inicio), mapa.a_py(m.fin)
                marcas.append((inicios[n] + a, inicios[n] + b, m.h))
        marcas.sort(key=lambda x: (x[0], x[1]))
        return marcas


# --------------------------------------------------------------------------
# Errores anotados
# --------------------------------------------------------------------------
class Error:
    def __init__(self, id_, tipo, inicio, fin, error, correccion, localizado=True, ambiguo=False):
        self.id, self.tipo = id_, tipo
        self.inicio, self.fin, self.error, self.correccion = inicio, fin, error, correccion
        self.localizado, self.ambiguo = localizado, ambiguo
        self.nucleo = nucleo(inicio, error, correccion)
        self._candidatos = None          # posiciones posibles cuando el texto aparece varias veces


def nucleo(inicio: int, error: str, correcto: str) -> tuple[int, int]:
    """La parte que cambia dentro del error (sin el contexto común con la corrección)."""
    p = 0
    while p < min(len(error), len(correcto)) and error[p] == correcto[p]:
        p += 1
    s = 0
    while s < min(len(error), len(correcto)) - p and error[-1 - s] == correcto[-1 - s]:
        s += 1
    a, b = p, len(error) - s
    if a >= b:                                   # inserción: los caracteres de alrededor
        a, b = max(0, a - 1), min(len(error), a + 1)
        if a >= b:
            a, b = 0, len(error)
    return inicio + a, inicio + b


def leer_csv_posiciones(ruta: Path) -> list[Error]:
    filas = list(csv.DictReader(open(ruta, encoding="utf-8-sig")))
    return [Error(f["id"], f"{f['categoria']}: {f['tipo']}", int(f["pos_inicio"]), int(f["pos_fin"]),
                  f["error"], f["correccion"]) for f in filas]


def _trozos(texto: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"\S(?:.|\n(?!\s*\n))*", texto)]


def _ocurrencias(region: str, aguja: str, ventana: bool) -> list[int]:
    if not aguja:
        return []
    salida, i = [], region.find(aguja)
    while i >= 0:
        ok = True
        if not ventana:
            if aguja[0].isalnum() and i > 0 and region[i - 1].isalnum():
                ok = False
            fin = i + len(aguja)
            if aguja[-1].isalnum() and fin < len(region) and region[fin].isalnum():
                ok = False
        if ok:
            salida.append(i)
        i = region.find(aguja, i + 1)
    return salida


def leer_csv_bloques(ruta: Path, texto: str) -> list[Error]:
    """El .csv dice en qué bloque está cada error, pero no dónde: se asigna cada trozo del texto
    (separados por líneas en blanco) a un bloque, en orden, maximizando cuántos errores se
    encuentran, y dentro del bloque se busca el texto con error."""
    filas = list(csv.DictReader(open(ruta, encoding="utf-8-sig")))
    por_bloque = defaultdict(list)
    for f in filas:
        por_bloque[int(f["bloque"])].append(f)
    n_bloques = max(por_bloque)
    trozos = _trozos(texto)
    # puntuación de (bloque, trozo): cuántos errores del bloque aparecen en el trozo
    puntos = [[0] * len(trozos) for _ in range(n_bloques + 1)]
    inicios_trozos = [a for a, _ in trozos]
    for b, lista in por_bloque.items():
        for f in lista:
            aguja = f["con_error"]
            if len(aguja) < 3:
                continue
            vistos, i = set(), texto.find(aguja)
            while i >= 0:
                vistos.add(bisect.bisect_right(inicios_trozos, i) - 1)
                i = texto.find(aguja, i + 1)
            for t in vistos:
                if t >= 0:
                    puntos[b][t] += 1
    # programación dinámica: bloque(trozo) no decreciente
    inf = float("-inf")
    mejor = [[inf] * (n_bloques + 1) for _ in trozos]
    desde = [[0] * (n_bloques + 1) for _ in trozos]
    for i in range(len(trozos)):
        previo_max, previo_arg = (0, 1) if i == 0 else (inf, 1)
        for b in range(1, n_bloques + 1):
            if i > 0 and mejor[i - 1][b] > previo_max:
                previo_max, previo_arg = mejor[i - 1][b], b
            mejor[i][b] = previo_max + puntos[b][i]
            desde[i][b] = previo_arg
    b = max(range(1, n_bloques + 1), key=lambda k: mejor[-1][k])
    asignado = [0] * len(trozos)
    for i in range(len(trozos) - 1, -1, -1):
        asignado[i] = b
        b = desde[i][b]
    regiones = defaultdict(list)
    for i, b in enumerate(asignado):
        regiones[b].append(trozos[i])

    errores = []
    for b in sorted(por_bloque):
        spans = regiones.get(b, [])
        for k, f in enumerate(por_bloque[b]):
            tipo, mal, bien = f["tipo_de_error"], f["con_error"], f["original_correcto"]
            id_ = f"{b}.{k + 1}"
            candidatos = []
            if tipo not in _NO_LOCALIZABLE:
                for a, z in spans:
                    region = texto[a:z]
                    if tipo == "coma sin espacio":
                        pos = [m.start() for m in re.finditer(r",(?=[^\s\d])", region)]
                        largo = 1
                        candidatos += [(a + p, a + p + largo) for p in pos]
                    else:
                        candidatos += [(a + p, a + p + len(mal)) for p in _ocurrencias(region, mal, tipo in _VENTANA)]
            libres = sorted(set(candidatos))
            if not libres:
                errores.append(Error(id_, tipo, -1, -1, mal, bien, localizado=False))
                continue
            if tipo == "coma sin espacio":
                mal, bien = ",", ", "
            errores.append(Error(id_, tipo, libres[0][0], libres[0][1], mal, bien, ambiguo=len(libres) > 1))
            errores[-1]._candidatos = libres if len(libres) > 1 else None
    # Cada aparición se asigna a un solo error (la primera libre); las ambiguas se resuelven al
    # evaluar, eligiendo la aparición que tenga marca
    return errores


# --------------------------------------------------------------------------
# Cruce de marcas y errores
# --------------------------------------------------------------------------
class Indice:
    def __init__(self, marcas):
        self.marcas = [m for m in marcas if not m[2].amplio]
        self.inicios = [m[0] for m in self.marcas]
        self.max_largo = max((m[1] - m[0] for m in self.marcas), default=0)

    def encima(self, a: int, b: int, holgura: int = 0) -> list[int]:
        a, b = a - holgura, b + holgura
        i = bisect.bisect_left(self.inicios, a - self.max_largo)
        salida = []
        while i < len(self.marcas) and self.marcas[i][0] < b:
            ma, mb, _ = self.marcas[i]
            if ma < b and a < mb or (ma == mb and a <= ma <= b):
                salida.append(i)
            i += 1
        return salida


def _aplicar_todos(texto, errores_en, lo, hi):
    partes, pos = [], lo
    for e in sorted(errores_en, key=lambda e: e.inicio):
        if e.inicio < pos:
            continue
        partes.append(texto[pos:e.inicio])
        partes.append(e.correccion)
        pos = e.fin
    partes.append(texto[pos:hi])
    return "".join(partes)


def evaluar(texto: str, errores: list[Error], marcas) -> dict:
    indice = Indice(marcas)
    loc = [e for e in errores if e.localizado]
    por_inicio = sorted(loc, key=lambda e: e.inicio)
    inicios_err = [e.inicio for e in por_inicio]

    def errores_entre(lo, hi):
        i = bisect.bisect_left(inicios_err, lo - 60)
        salida = []
        while i < len(por_inicio) and por_inicio[i].inicio < hi:
            e = por_inicio[i]
            if e.inicio >= lo and e.fin <= hi:
                salida.append(e)
            i += 1
        return salida

    def arreglo(e: Error, idx_marcas, todas: bool):
        """¿Alguna marca, con su 1.ª sugerencia (o cualquiera), deja bien este error?"""
        for i in idx_marcas:
            ma, mb, h = indice.marcas[i]
            lo, hi = min(ma, e.inicio), max(mb, e.fin)
            esperado = texto[lo:e.inicio] + e.correccion + texto[e.fin:hi]
            esperado_todo = _aplicar_todos(texto, errores_entre(lo, hi) or [e], lo, hi)
            for s in (h.sugerencias if todas else h.sugerencias[:1]):
                obtenido = texto[lo:ma] + s + texto[mb:hi]
                if obtenido in (esperado, esperado_todo):
                    return True
        return False

    usadas = set()
    ocupados = set()                       # apariciones ya asignadas a otro error
    resultado = []
    for e in errores:
        if not e.localizado:
            resultado.append((e, "no_localizado", False, False, []))
            continue
        candidatos = e._candidatos or [(e.inicio, e.fin)]
        candidatos = [c for c in candidatos if c not in ocupados] or candidatos[:1]
        mejor = None
        for a, b in candidatos:            # ambiguos: la aparición con marca (si alguna la tiene)
            e.inicio, e.fin = a, b
            e.nucleo = nucleo(a, texto[a:b], e.correccion)
            idx = indice.encima(*e.nucleo)
            cerca = idx or indice.encima(*e.nucleo, holgura=1)
            r = (bool(idx), bool(cerca), arreglo(e, cerca, False), arreglo(e, cerca, True), cerca, (a, b))
            if mejor is None or r[:4] > mejor[:4]:
                mejor = r
            if r[2]:
                break
        detectado, cerca, primera, alguna, idx, (a, b) = mejor
        ocupados.add((a, b))
        e.inicio, e.fin = a, b
        e.nucleo = nucleo(a, texto[a:b], e.correccion)
        usadas.update(idx)
        estado = "detectado" if detectado else ("cerca" if cerca else "no_detectado")
        resultado.append((e, estado, primera, alguna, idx))
    sobrantes = [indice.marcas[i] for i in range(len(indice.marcas)) if i not in usadas]
    return {"resultado": resultado, "sobrantes": sobrantes, "marcas": len(indice.marcas), "indice": indice}


def contexto_de(texto, a, b, ancho=60):
    ini = max(0, a - ancho)
    fin = min(len(texto), b + ancho)
    return (texto[ini:a] + "⟦" + texto[a:b] + "⟧" + texto[b:fin]).replace("\n", " ⏎ ")


def informe(nombre: str, texto: str, ev: dict, salida: Path) -> list[str]:
    filas = defaultdict(Counter)
    for e, estado, primera, alguna, _ in ev["resultado"]:
        c = filas[e.tipo]
        c["total"] += 1
        if estado == "no_localizado":
            c["no_localizado"] += 1
            continue
        c["localizados"] += 1
        c["detectado"] += estado in ("detectado", "cerca")
        c["primera"] += primera
        c["alguna"] += alguna
    lineas = [f"## {nombre}", "",
              "| Tipo de error | Errores | Detectados | 1.ª sugerencia correcta | Alguna sugerencia correcta |",
              "|---|---:|---:|---:|---:|"]

    def pct(a, b):
        return f"{a} ({100 * a / b:.0f} %)" if b else "—"

    tot = Counter()
    for tipo, c in sorted(filas.items(), key=lambda x: -x[1]["total"]):
        tot.update(c)
        n = c["localizados"]
        extra = f" (+{c['no_localizado']} sin ubicar)" if c["no_localizado"] else ""
        lineas.append(f"| {tipo} | {n}{extra} | {pct(c['detectado'], n)} | {pct(c['primera'], n)} | "
                      f"{pct(c['alguna'], n)} |")
    n = tot["localizados"]
    lineas.append(f"| **Total** | **{n}** | **{pct(tot['detectado'], n)}** | **{pct(tot['primera'], n)}** | "
                  f"**{pct(tot['alguna'], n)}** |")
    lineas.append("")
    lineas.append(f"Marcas del corrector: {ev['marcas']}; sin error anotado debajo: {len(ev['sobrantes'])}.")
    lineas.append("")

    # Detalle para revisar a mano
    salida.mkdir(parents=True, exist_ok=True)
    base = salida / Path(nombre).stem
    indice = ev["indice"]
    with open(base.with_suffix(".fallos.txt"), "w", encoding="utf-8") as f:
        for e, estado, primera, alguna, idx in sorted(ev["resultado"], key=lambda r: (r[0].tipo, r[0].inicio)):
            if estado == "no_localizado" or primera:
                continue
            f.write(f"[{e.tipo}] {texto[e.inicio:e.fin]!r} → {e.correccion!r}  "
                    f"({estado}{', alguna' if alguna else ''})\n")
            f.write(f"    {contexto_de(texto, e.inicio, e.fin)}\n")
            for i in idx[:3]:
                ma, mb, h = indice.marcas[i]
                f.write(f"    marca {h.motor}/{h.regla}: {texto[ma:mb]!r} → {h.sugerencias[:3]}\n")
    with open(base.with_suffix(".sobrantes.txt"), "w", encoding="utf-8") as f:
        for a, b, h in ev["sobrantes"]:
            f.write(f"[{h.motor}/{h.regla}] {texto[a:b]!r} → {h.sugerencias[:3]}\n")
            f.write(f"    {contexto_de(texto, a, b)}\n")
    return lineas


def falsos_positivos(motores, ruta: Path, texto: str, errores: list[Error], salida: Path) -> list[str]:
    """Revisa el texto con todas las correcciones del .csv aplicadas: lo que se marque ahí sobra
    (o es un error que el .csv no anotó)."""
    correcto = _aplicar_todos(texto, [e for e in errores if e.localizado], 0, len(texto))
    print(f"  texto corregido: {len(correcto.split())} palabras", flush=True)
    marcas = [m for m in motores.revisar(correcto) if not m[2].amplio]
    por_regla = Counter(f"{h.motor}/{h.regla}" for _, _, h in marcas)
    palabras = len(correcto.split())
    lineas = [f"### Falsas alarmas en {ruta.name} ya corregido", "",
              f"{len(marcas)} marcas en {palabras} palabras ({1000 * len(marcas) / palabras:.1f} por mil).", "",
              "| Regla | Marcas |", "|---|---:|"]
    lineas += [f"| {r} | {n} |" for r, n in por_regla.most_common(40)]
    lineas.append("")
    with open(salida / f"{ruta.stem}.falsas_alarmas.txt", "w", encoding="utf-8") as f:
        for a, b, h in sorted(marcas, key=lambda m: (m[2].motor, m[2].regla, m[0])):
            f.write(f"[{h.motor}/{h.regla}] {correcto[a:b]!r} → {h.sugerencias[:3]}\n")
            f.write(f"    {contexto_de(correcto, a, b)}\n")
    print("\n".join(lineas), flush=True)
    return lineas


def texto_corregido(texto: str, marcas) -> str:
    """El texto con la primera sugerencia de cada marca aplicada (sin solapes)."""
    partes, pos = [], 0
    for a, b, h in marcas:
        if h.amplio or not h.sugerencias or a < pos:
            continue
        partes.append(texto[pos:a])
        partes.append(h.sugerencias[0])
        pos = b
    partes.append(texto[pos:])
    return "".join(partes)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rapido", action="store_true", help="reutiliza los resultados guardados de LanguageTool")
    p.add_argument("--salida", default=str(RAIZ / "tests" / "resultados"), help="carpeta de los informes")
    p.add_argument("--correctos", action="store_true",
                   help="también revisa el texto ya corregido (con las correcciones del .csv): lo que marque "
                        "ahí son falsas alarmas")
    p.add_argument("textos", nargs="*", help="solo estos textos (nombres de tests\\)")
    args = p.parse_args()
    salida = Path(args.salida)
    motores = Motores(salida / "lt_cache.json", args.rapido)
    todo = ["# Evaluación del corrector", ""]
    try:
        for nombre, nombre_csv in TEXTOS:
            if args.textos and nombre not in args.textos:
                continue
            ruta = RAIZ / "tests" / nombre
            texto = ruta.read_text(encoding="utf-8").replace("\r\n", "\n")
            print(f"{nombre}: {len(texto.split())} palabras", flush=True)
            inicio = time.perf_counter()
            marcas = motores.revisar(texto)
            print(f"  {len(marcas)} marcas en {time.perf_counter() - inicio:.0f} s", flush=True)
            salida.mkdir(parents=True, exist_ok=True)
            (salida / f"{ruta.stem}.corregido.txt").write_text(texto_corregido(texto, marcas), encoding="utf-8")
            with open(salida / f"{ruta.stem}.marcas.txt", "w", encoding="utf-8") as f:
                for a, b, h in marcas:
                    f.write(f"{a}\t{b}\t{h.motor}/{h.regla}\t{texto[a:b]!r}\t{h.sugerencias[:3]}\n")
            if not nombre_csv:
                todo += [f"## {nombre}", "", f"Sin .csv: {len(marcas)} marcas (ver {ruta.stem}.corregido.txt).", ""]
                continue
            ruta_csv = RAIZ / "tests" / nombre_csv
            cabecera = ruta_csv.read_text(encoding="utf-8-sig").split("\n", 1)[0]
            errores = (leer_csv_posiciones(ruta_csv) if "pos_inicio" in cabecera
                       else leer_csv_bloques(ruta_csv, texto))
            ev = evaluar(texto, errores, marcas)
            lineas = informe(nombre, texto, ev, salida)
            print("\n".join(lineas), flush=True)
            todo += lineas
            if args.correctos and "pos_inicio" in cabecera:
                todo += falsos_positivos(motores, ruta, texto, errores, salida)
    finally:
        motores.cerrar()
    (salida / "informe.md").write_text("\n".join(todo) + "\n", encoding="utf-8")
    print(f"\nInformes en {salida}")


if __name__ == "__main__":
    main()
