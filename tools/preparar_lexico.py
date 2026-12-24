"""
Arma engines\\lexico\\es_morfologia.sqlite con lo que las reglas necesitan saber de cada palabra:

- formas y flexion: género, número, persona y lema («los alumnos va», «la ahorro»).
- nombres: nombres propios de personas, lugares y marcas, para no tomarlos por faltas («Kahlo»,
  «Mandela») y para sugerir su tilde («Garcia» → «García»).
- extranjeras: palabras inglesas comunes, para reconocer un título o una frase en otro idioma.
- irregulares: verbos conjugados como si fueran regulares («rompido» → «roto», «andó» → «anduvo»,
  «puedemos» → «podemos»).

Sale de los diccionarios que LanguageTool ya trae (LGPL 2.1, en engines\\languagetool\\libs):
spanish-pos-dict y las listas de sus módulos de español, de inglés y común. Hace falta un JDK
completo (con compilador) para volcarlos; tools\\preparar_motores.py ya lo descarga en
tools\\descargas.

    .venv\\Scripts\\python.exe tools\\preparar_lexico.py
"""
import os
import re
import sqlite3
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENGINES = RAIZ / "engines"
LIBS = ENGINES / "languagetool" / "libs"
DESTINO = ENGINES / "lexico"
BASE = DESTINO / "es_morfologia.sqlite"
VERSION = 2                       # súbela si cambia el formato (la app comprueba esta versión)
CREATE_NO_WINDOW = 0x08000000

VOLCAR_JAVA = r"""
import java.io.*;
import java.net.URL;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import morfologik.stemming.*;

public class Volcar {
    static Dictionary abrir(String recurso) throws Exception {
        URL url = Volcar.class.getResource(recurso);
        if (url == null) throw new IllegalArgumentException("No se encontró " + recurso);
        return Dictionary.read(url);
    }
    static Writer escribir(String ruta) throws Exception {
        return new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ruta), StandardCharsets.UTF_8));
    }
    // args: diccionario morfológico, su salida, diccionario ortográfico (palabra+frecuencia), su salida
    public static void main(String[] args) throws Exception {
        try (Writer w = escribir(args[1])) {
            for (WordData wd : new DictionaryLookup(abrir(args[0]))) {
                w.write(wd.getWord().toString()); w.write('\t');
                w.write(wd.getStem() == null ? "" : wd.getStem().toString()); w.write('\t');
                w.write(wd.getTag() == null ? "" : wd.getTag().toString()); w.write('\n');
            }
        }
        Dictionary dic = abrir(args[2]);
        try (Writer w = escribir(args[3])) {
            for (ByteBuffer b : dic.fsa) {
                byte[] x = new byte[b.remaining()];
                b.get(x);
                w.write(new String(x, dic.metadata.getEncoding())); w.write('\n');
            }
        }
    }
}
"""

LEEME = """Léxico morfológico del español (género, número, persona y lema de cada forma)
==============================================================================

Lo usa Deus Machina Corrector para revisar concordancias («los alumnos va»,
«la ahorro»), reconocer nombres propios y palabras en inglés, y corregir verbos irregulares
(«rompido» → «roto»). Es un extracto de los diccionarios que LanguageTool incluye
(engines\\languagetool\\libs):

    spanish-pos-dict y english-pos-dict — Softcatalà / LanguageTool
    https://github.com/jaumeortola/spanish-dict-tools
    https://github.com/languagetool-org/english-pos-dict
    language-es, languagetool-core — LanguageTool
    https://github.com/languagetool-org/languagetool
    Licencia: GNU Lesser General Public License 2.1 (texto completo en LGPL-2.1.txt)

ARCHIVO MODIFICADO: es_morfologia.sqlite no es el diccionario original. El {fecha} se extrajeron
de esos .jar solo los datos que usa la app, se pasaron a SQLite y se ajustaron algunas frecuencias.
Esta versión modificada se distribuye bajo la misma LGPL 2.1.

Se genera con tools\\preparar_lexico.py a partir de esos .jar.
"""


def buscar_java_con_compilador() -> Path:
    candidatos = sorted((RAIZ / "tools" / "descargas").glob("**/bin/javac.exe"))
    for javac in candidatos:
        java = javac.with_name("java.exe")
        if java.exists():
            return java
    sys.exit("No encontré un JDK completo en tools\\descargas (ejecuta antes tools\\preparar_motores.py).")


def volcar(destino: Path, jdk: Path | None = None) -> tuple[Path, Path]:
    """(volcado morfológico del español, palabras inglesas con su frecuencia)."""
    jar = next(LIBS.glob("spanish-pos-dict-*.jar"), None)
    ingles = next(LIBS.glob("english-pos-dict-*.jar"), None)
    if jar is None or ingles is None:
        sys.exit("Falta spanish-pos-dict-*.jar o english-pos-dict-*.jar en engines\\languagetool\\libs.")
    clases = [jar, ingles] + sorted(LIBS.glob("morfologik-*.jar")) + sorted(LIBS.glob("hppc-*.jar"))
    fuente = destino / "Volcar.java"
    fuente.write_text(VOLCAR_JAVA, encoding="utf-8")
    salida, salida_en = destino / "es_volcado.tsv", destino / "en_palabras.txt"
    java = jdk / "bin" / "java.exe" if jdk and (jdk / "bin" / "javac.exe").exists() else buscar_java_con_compilador()
    print(f"Volcando {jar.name} y {ingles.name} con {java.parent.parent.name}...", flush=True)
    r = subprocess.run([str(java), "-cp", os.pathsep.join(map(str, clases)), str(fuente),
                        "/org/languagetool/resource/es/es-ES.dict", str(salida),
                        "/org/languagetool/resource/en/hunspell/en_US.dict", str(salida_en)],
                       capture_output=True, text=True, creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0 or not salida.exists() or not salida_en.exists():
        sys.exit(f"No se pudieron volcar los diccionarios:\n{r.stderr[-2000:]}")
    return salida, salida_en


def _recurso(patron: str, nombre: str) -> list[str]:
    """Las líneas de un archivo de texto de un .jar de LanguageTool (sin comentarios)."""
    with zipfile.ZipFile(next(LIBS.glob(patron))) as z:
        lineas = z.read("org/languagetool/resource/" + nombre).decode("utf-8").splitlines()
    return [x.split("#", 1)[0].rstrip() for x in lineas if x and not x.startswith("#")]


_RE_NOMBRE = re.compile(r"[^\W\d_][^\W\d_'’\-]*(?:['’\-][^\W\d_]+)*")


def reunir_nombres(propios: dict[str, int], ingles: Path, formas: dict) -> list[tuple[str, int, int]]:
    """(nombre, frecuencia, hispano). «hispano»: viene del diccionario español (para sugerir tildes
    solo hacia nombres que se usan en español); los demás solo sirven para no marcarlos."""
    filas = {n: (f, 1) for n, f in propios.items()}

    def agregar(palabra):
        # «Santa», «Nueva», «Casa»: parte de un nombre compuesto, pero también palabras comunes
        if len(palabra) > 1 and palabra[0].isupper() and palabra not in filas and palabra.lower() not in formas:
            filas[palabra] = (1, 0)
    for linea in _recurso("language-es-*.jar", "es/multiwords.txt"):
        nombre, _, etiqueta = linea.replace("\t", ";").partition(";")
        if etiqueta.strip().startswith("NP"):
            for m in _RE_NOMBRE.finditer(nombre):
                agregar(m.group())
    for linea in _recurso("languagetool-core-*.jar", "spelling_global.txt"):
        for m in _RE_NOMBRE.finditer(linea):
            agregar(m.group())
    with open(ingles, encoding="utf-8") as f:
        for linea in f:
            agregar(linea.rstrip("\n").rsplit("+", 1)[0])
    return [(n, f, h) for n, (f, h) in sorted(filas.items())]


def reunir_extranjeras(ingles: Path, formas: dict) -> list[tuple[str, int, int]]:
    """(palabra inglesa, frecuencia de 1 a 26, ¿también existe en español?)."""
    salida = {}
    with open(ingles, encoding="utf-8") as f:
        for linea in f:
            palabra, _, letra = linea.rstrip("\n").rpartition("+")
            if palabra.isalpha() and palabra.islower() and letra >= "D":
                salida[palabra] = ord(letra[0]) - 64
    return [(p, f, int(p in formas)) for p, f in sorted(salida.items())]


# Terminaciones regulares: {(modo y tiempo, persona, número): terminación} (o varias)
_AR = {"IP": "o as a amos áis an", "IS": "é aste ó amos asteis aron", "II": "aba abas aba ábamos abais aban",
       "IF": "aré arás ará aremos aréis arán", "IC": "aría arías aría aríamos aríais arían",
       "SP": "e es e emos éis en", "SI": "ara aras ara áramos arais aran"}
_ER = {"IP": "o es e emos éis en", "IS": "í iste ió imos isteis ieron", "II": "ía ías ía íamos íais ían",
       "IF": "eré erás erá eremos eréis erán", "IC": "ería erías ería eríamos eríais erían",
       "SP": "a as a amos áis an", "SI": "iera ieras iera iéramos ierais ieran"}
_IR = {**_ER, "IP": "o es e imos ís en", "IF": "iré irás irá iremos iréis irán",
       "IC": "iría irías iría iríamos iríais irían"}
_PERSONAS = ("1S", "2S", "3S", "1P", "2P", "3P")
_PARTICIPIOS = {"SM": "o", "SF": "a", "PM": "os", "PF": "as"}


def reunir_irregulares(verbos: dict[tuple[str, str], list[str]], formas: dict, frecuencia: dict) -> list[tuple[str, str]]:
    """{forma mal conjugada: la buena}: el verbo irregular conjugado como regular («rompido», «andó»,
    «sabo», «empezé») o con el diptongo donde no va («puedemos», «juegar», «encuentré»)."""
    salida: dict[str, tuple[int, str]] = {}

    def anotar(mal, lema, clave, seguro=True):
        buenas = verbos.get((lema, clave))
        if not buenas or mal in formas:
            return                                           # existe: puede ser otra palabra
        buena = max(buenas, key=lambda f: frecuencia.get(f, 0))
        puntos = frecuencia.get(buena, 0) + (100 if seguro else 0)
        if puntos % 100 >= 1 and puntos > salida.get(mal, (-1, ""))[0]:
            salida[mal] = (puntos, buena)

    for lema in {l for l, _ in verbos}:
        fin = lema[-2:].replace("í", "i")
        if fin not in ("ar", "er", "ir") or len(lema) < 3:
            continue
        raiz = lema[:-2]
        terminaciones = {"ar": _AR, "er": _ER, "ir": _IR}[fin]
        ado = "ad" if fin == "ar" else "id"
        ando = "ando" if fin == "ar" else "iendo"
        tercera = verbos.get((lema, "IP3S"), [""])[0]
        otra = tercera[:-1] if tercera[:-1] != raiz else ""  # «juega» → «jueg», «pide» → «pid»
        for r in dict.fromkeys((raiz, otra) if otra else (raiz,)):
            for tiempo, lista in terminaciones.items():
                for persona, f in zip(_PERSONAS, lista.split()):
                    anotar(r + f, lema, tiempo + persona, r == raiz)
            for genero, f in _PARTICIPIOS.items():
                anotar(r + ado + f, lema, "P" + genero, r == raiz)
            anotar(r + ando, lema, "G", r == raiz)
        if otra:
            anotar(otra + fin, lema, "N", False)
        # «trajieron», «dijieron», «condujieron»; «trajiera»
        for clave, de, a in (("IS3P", "jeron", "jieron"), ("SI3S", "jera", "jiera"), ("SI3P", "jeran", "jieran")):
            for forma in verbos.get((lema, clave), []):
                if forma.endswith(de):
                    anotar(forma[:-len(de)] + a, lema, clave)
        # «dijistes», «fuistes», «comistes»
        for forma in verbos.get((lema, "IS2S"), []):
            if forma.endswith("te"):
                anotar(forma + "s", lema, "IS2S")
    for mal, buena in {"haiga": "haya", "haigas": "hayas", "haigan": "hayan", "haigamos": "hayamos", "trayó": "trajo",
                       "trayeron": "trajeron", "veistes": "viste", "vistes": "viste"}.items():
        if mal not in formas:
            salida[mal] = (999, buena)
    return sorted((mal, buena) for mal, (_, buena) in salida.items())


# El diccionario de LanguageTool pone la frecuencia mínima a palabras corrientes que en algún
# contexto suenan mal («perro», «caliente», «amarillo», «serie») y a muchas de uso diario en México
_FRECUENCIAS = {w: f for f, lista in {
    16: "serie",
    14: "perro chino video sexual",
    13: "caliente huevo polvo amarillo sexo escolar homosexual desnudo",
    12: "élite gallina conejo inútil maduro madura tonto estúpido tele abuelita abuelito futbol maldito moro pasivo bruja",
    11: "calientes tonta idiota estúpida paja flauta desnuda mango gay calvo guion chef blog show whisky maldita melón fans "
        "coronavirus amerindio chamarra banqueta playera mesero mesera jitomate cacahuate licuadora lavadora llanta piñata "
        "pozole nopales elote guajolote ahorita hermanito hermanita gatito perra lesbiana",
    10: "gatita gatitos perrito perrita perritos casita carnet covid élites hobby hockey cómics superhéroes shock email mail "
        "laptop app jeans selfie celular chido cuate güero quesadilla quesadillas pizarrón popote secadora calcetín arete "
        "aretes audífonos bocinas papelería cochera champú enchufe toallas villancico villancicos plomero regadera "
        "brasier pajarito pollito ratoncito vecinito niñito niñita chiquito chiquita poquito cafecito cosita manita "
        "zombi zombis vegano vegana sushi karaoke profe peli bici",
    8: "trapeador huarache rarito cajita rabo polluelo polluelos patito náhuatl ovni palta birome ananá sándwiches",
}.items() for w in lista.split()}

# Las formas de «yo» y «tú» apenas salen en los textos con los que se calcularon las frecuencias,
# pero sí al conversar: cuentan al menos lo que el verbo menos esto
_MENOS = {"IP": (4, 5, 2, 4, 9, 2), "IS": (4, 5, 1, 4, 9, 2), "II": (3, 6, 3, 5, 9, 3), "IF": (5, 6, 4, 5, 9, 5),
          "IC": (5, 7, 5, 6, 10, 6), "SP": (4, 5, 4, 5, 9, 5), "SI": (5, 6, 5, 7, 10, 6)}


def corregir_frecuencias(verbos: dict[tuple[str, str], list[str]], formas: dict, frecuencia: dict):
    """Sube las frecuencias que el diccionario deja demasiado bajas (no baja ninguna)."""
    por_lema: dict[str, dict[str, list[str]]] = {}
    for (lema, clave), lista in verbos.items():
        por_lema.setdefault(lema, {})[clave] = lista
    minimos = {}
    for lema, claves in por_lema.items():
        solo_verbo = {frecuencia.get(f, 0): f for lista in claves.values() for f in lista
                      if all(l[0] in "VPG" or l.startswith("N|") for l in formas.get(f, ()))}
        if len(solo_verbo) < 3:
            continue
        fuerza = sorted(solo_verbo)[-2]                      # la segunda: una sola puede ser casualidad
        for clave, lista in claves.items():
            menos = _MENOS.get(clave[:2])
            if menos is None or clave[2:] not in _PERSONAS:
                continue
            for f in lista:
                minimos[f] = max(minimos.get(f, 0), fuerza - menos[_PERSONAS.index(clave[2:])])
    for f, minimo in minimos.items():
        frecuencia[f] = max(frecuencia.get(f, 0), minimo)
    for f, valor in _FRECUENCIAS.items():
        if f in formas:
            frecuencia[f] = max(frecuencia.get(f, 0), valor)


def lectura(lema: str, etiqueta: str) -> tuple[str, tuple | None] | None:
    """(lectura compacta, fila de flexión o None). None si la etiqueta no interesa."""
    e = etiqueta
    if e.startswith("NC"):                                   # sustantivo: NCFS000
        return f"N{e[2]}{e[3]}", None
    if e.startswith(("AQ", "AO")):                           # adjetivo: AQ0FS0
        return f"A{e[3]}{e[4]}|{lema}", (lema, f"A{e[3]}{e[4]}")
    if e.startswith("V"):
        modo = e[2]
        if modo == "P":                                      # participio: VMP00SF
            return f"P{e[6]}{e[5]}|{lema}", (lema, f"P{e[6]}{e[5]}")
        if modo in "ISM":                                    # conjugado: VMIP3S0 (solo se conjugan la 3.ª y «nosotros»)
            return f"V{e[1:7]}|{lema}", ((lema, f"V{e[1:7]}") if e[4] == "3" or e[4:6] == "1P" else None)
        if modo in "NG":                                     # infinitivo o gerundio
            return f"{modo}|{lema}", None
        return None
    if e.startswith("D"):                                    # determinante: DA0MS0
        return f"D{e[1]}{e[3]}{e[4]}", None
    if e.startswith("NP"):
        return None
    return f"O{e[:2]}", None                                 # preposición, pronombre, adverbio…


def construir(volcado: Path, ingles: Path, base: Path):
    formas: dict[str, set[str]] = {}
    frecuencia: dict[str, int] = {}
    flexion: set[tuple[str, str, str]] = set()
    propios: dict[str, int] = {}
    verbos: dict[tuple[str, str], list[str]] = {}            # (lema, «IP3S», «PSM», «G», «N»): formas
    with open(volcado, encoding="utf-8") as f:
        for linea in f:
            partes = linea.rstrip("\n").split("\t")
            if len(partes) != 3:
                continue
            forma, lema, etiqueta = partes
            if forma[:1].isupper() and forma.replace("-", "").isalpha() and ":" not in etiqueta:
                letra = etiqueta[-1:]
                propios[forma] = max(propios.get(forma, 1), ord(letra) - 64 if letra.isupper() else 1)
            if ":" in etiqueta or not forma or forma != forma.lower() or not forma.replace("-", "").isalpha():
                continue                                     # pronombres pegados, nombres propios, siglas
            base_etiqueta, letra = etiqueta[:-1], etiqueta[-1]
            r = lectura(lema, base_etiqueta)
            if r is None:
                continue
            compacta, fila = r
            formas.setdefault(forma, set()).add(compacta)
            frecuencia[forma] = max(frecuencia.get(forma, 0), ord(letra) - 64 if letra.isupper() else 0)
            if fila:
                flexion.add((fila[0], fila[1], forma))
            if base_etiqueta.startswith("V"):
                modo = base_etiqueta[2]
                clave = {"P": "P" + base_etiqueta[5:7], "G": "G", "N": "N"}.get(modo, base_etiqueta[2:6])
                verbos.setdefault((lema, clave), []).append(forma)
    nombres = reunir_nombres(propios, ingles, formas)
    extranjeras = reunir_extranjeras(ingles, formas)
    corregir_frecuencias(verbos, formas, frecuencia)
    irregulares = reunir_irregulares(verbos, formas, frecuencia)
    temporal = base.with_suffix(".tmp")
    if temporal.exists():
        temporal.unlink()
    con = sqlite3.connect(temporal)
    con.executescript("""
        PRAGMA journal_mode = OFF;
        PRAGMA synchronous = OFF;
        CREATE TABLE info (clave TEXT PRIMARY KEY, valor TEXT) WITHOUT ROWID;
        CREATE TABLE formas (forma TEXT PRIMARY KEY, lecturas TEXT NOT NULL, frecuencia INTEGER NOT NULL) WITHOUT ROWID;
        CREATE TABLE flexion (lema TEXT NOT NULL, clave TEXT NOT NULL, forma TEXT NOT NULL,
                              PRIMARY KEY (lema, clave, forma)) WITHOUT ROWID;
        CREATE TABLE nombres (nombre TEXT PRIMARY KEY, frecuencia INTEGER NOT NULL, hispano INTEGER NOT NULL) WITHOUT ROWID;
        CREATE TABLE extranjeras (palabra TEXT PRIMARY KEY, frecuencia INTEGER NOT NULL, tambien INTEGER NOT NULL) WITHOUT ROWID;
        CREATE TABLE irregulares (mal TEXT PRIMARY KEY, bien TEXT NOT NULL) WITHOUT ROWID;
    """)
    con.executemany("INSERT INTO formas VALUES (?, ?, ?)",
                    ((f, ";".join(sorted(l)), frecuencia[f]) for f, l in formas.items()))
    con.executemany("INSERT INTO flexion VALUES (?, ?, ?)", sorted(flexion))
    con.executemany("INSERT INTO nombres VALUES (?, ?, ?)", nombres)
    con.executemany("INSERT INTO extranjeras VALUES (?, ?, ?)", extranjeras)
    con.executemany("INSERT INTO irregulares VALUES (?, ?)", irregulares)
    con.executemany("INSERT INTO info VALUES (?, ?)", [("version", str(VERSION)),
                                                       ("fuente", "spanish-pos-dict, english-pos-dict y LanguageTool (LGPL 2.1)")])
    con.commit()
    con.execute("VACUUM")
    con.close()
    if base.exists():
        base.unlink()
    temporal.rename(base)
    print(f"{len(formas):,} formas, {len(flexion):,} flexiones, {len(nombres):,} nombres, {len(extranjeras):,} palabras "
          f"inglesas y {len(irregulares):,} verbos mal conjugados → {base} ({base.stat().st_size / 1e6:.0f} MB)")


def escribir_licencia():
    """El texto de la LGPL 2.1 junto al léxico (el mismo que trae LanguageTool)."""
    shutil.copy2(LIBS.parent / "COPYING.txt", DESTINO / "LGPL-2.1.txt")


def preparar(jdk: Path | None = None) -> dict:
    """Arma el léxico (lo llama también tools\\preparar_motores.py) y devuelve sus datos para motores.json."""
    DESTINO.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lexico_") as tmp:
        construir(*volcar(Path(tmp), jdk), BASE)
    escribir_licencia()
    (DESTINO / "LEEME.txt").write_text(LEEME.replace("{fecha}", date.today().isoformat()), encoding="utf-8")
    jar = next(LIBS.glob("spanish-pos-dict-*.jar"), None)
    version = jar.stem.rsplit("-", 1)[-1] if jar else ""
    return {"nombre": "Léxico morfológico (spanish-pos-dict y english-pos-dict)", "version": version,
            "licencia": "LGPL-2.1", "web": "https://github.com/jaumeortola/spanish-dict-tools"}


def main():
    preparar()


if __name__ == "__main__":
    main()
