"""
Prepara la carpeta 'engines' con los motores locales del corrector.

Uso (en la carpeta del proyecto):
    python tools\\preparar_motores.py              (todo, recomendado)
    python tools\\preparar_motores.py --solo java  (solo una parte)
    python tools\\preparar_motores.py --solo licencias   (volver a poner los textos de licencia)
    python tools\\preparar_motores.py --jdk "C:\\Program Files\\...\\jdk-25"   (usar un JDK ya instalado)

Qué deja en engines\\ (se copia junto al .exe al compilar):
    languagetool\\   LanguageTool 6.8 (gramática, estilo, puntuación): español + lo mínimo que su
                     código necesita de inglés, catalán y portugués para arrancar
    java\\           Java 25 mínimo (jlink desde Microsoft Build of OpenJDK, con las firmas
                     digitales originales para que los antivirus no lo congelen)
    hunspell\\       libhunspell (DLL) para la ortografía instantánea: la última versión que MSYS2 tenga
                     compilada para Windows, con el mismo código que la actualiza desde la app
    diccionarios\\   Diccionarios RLA-ES (es_MX, es_ES, es_AR, ...)
    lexico\\         Género, número y persona de cada palabra (para las concordancias), sacado
                     del diccionario morfológico de LanguageTool (tools\\preparar_lexico.py)
    motores.json    Versiones y licencias (las muestra la pestaña "Acerca de")

LanguageTool 6.8 no se publica como .zip para descargar: sus módulos están en Maven Central.
El script usa Maven (se descarga solo, a tools\\descargas) para bajar exactamente esos .jar.

Las descargas se guardan en tools\\descargas\\ para no repetirlas. Solo se descarga
software; la app nunca envía texto a internet.
"""
import argparse
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(RAIZ))
import preparar_lexico  # noqa: E402
from corrector import actualizador_hunspell  # noqa: E402

DESCARGAS = RAIZ / "tools" / "descargas"
ENGINES = RAIZ / "engines"
LICENCIAS = RAIZ / "tools" / "licencias"         # textos completos que los motores no traen dentro

LT_VERSION = "6.8"
# Español y los idiomas cuyo código usa el español al arrancar: el detector de palabras comunes
# registra catalán y portugués, y el filtro de palabras inglesas necesita el etiquetador inglés
LT_IDIOMAS = ["es", "en", "ca", "pt"]
LT_LICENCIA_URLS = [
    "https://raw.githubusercontent.com/languagetool-org/languagetool/master/COPYING.txt",
    "https://www.gnu.org/licenses/old-licenses/lgpl-2.1.txt",
]

MAVEN_VERSION = "3.9.16"
MAVEN_URLS = [
    f"https://dlcdn.apache.org/maven/maven-3/{MAVEN_VERSION}/binaries/apache-maven-{MAVEN_VERSION}-bin.zip",
    f"https://archive.apache.org/dist/maven/maven-3/{MAVEN_VERSION}/binaries/apache-maven-{MAVEN_VERSION}-bin.zip",
]
PLUGIN_DEPENDENCIAS = "org.apache.maven.plugins:maven-dependency-plugin:3.8.1"

JDK_VERSION = "25"
JDK_URL = f"https://aka.ms/download-jdk/microsoft-jdk-{JDK_VERSION}-windows-x64.zip"

# Las bibliotecas cuyas licencias están en tools\licencias\hunspell; si un día MSYS2 añade otra, se avisa
HUNSPELL_DLLS = {"libhunspell-1.7-0.dll", "libstdc++-6.dll", "libgcc_s_seh-1.dll", "libwinpthread-1.dll"}

DIC_BASE = "https://raw.githubusercontent.com/LibreOffice/dictionaries/master/es/"
DIC_VARIANTES = [
    "es_MX", "es_ES", "es_AR", "es_BO", "es_CL", "es_CO", "es_CR", "es_CU", "es_DO",
    "es_EC", "es_GQ", "es_GT", "es_HN", "es_NI", "es_PA", "es_PE", "es_PH", "es_PR",
    "es_PY", "es_SV", "es_US", "es_UY", "es_VE",
]
DIC_EXTRAS = ["LICENSE.md", "README_hunspell_es.txt", "description.xml"]

# Módulos de Java que se incluyen siempre, además de los que detecta jdeps en los .jar
# (localedata para los formatos en español, charsets y zipfs para leer recursos)
MODULOS_JAVA_BASE = [
    "java.base", "java.compiler", "java.datatransfer", "java.desktop", "java.instrument",
    "java.logging", "java.management", "java.naming", "java.net.http", "java.sql", "java.xml",
    "jdk.attach", "jdk.charsets", "jdk.crypto.ec", "jdk.httpserver", "jdk.jdi", "jdk.jfr",
    "jdk.localedata", "jdk.management", "jdk.net", "jdk.unsupported", "jdk.zipfs",
]

TEXTO_PRUEBA = ("Haiga sido como haiga sido, el echo es que llegamos tarde. Pienso de que es "
                "importante. Habían muchas personas en la fiesta. La niña estava contenta.")
REGLAS_ESPERADAS = {"HAIGA", "DEQUEISMO", "ID_HUBO_HUBIERON"}

CREATE_NO_WINDOW = 0x08000000


# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------
def titulo(texto):
    print(f"\n=== {texto} ===", flush=True)


def tam_carpeta(carpeta: Path) -> float:
    return sum(f.stat().st_size for f in carpeta.rglob("*") if f.is_file()) / 1e6


def descargar(urls: str | list[str], destino: Path) -> Path:
    """Descarga con barra de progreso; reutiliza lo que ya esté en tools\\descargas."""
    if destino.exists() and destino.stat().st_size > 0:
        print(f"  (en caché) {destino.name}")
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(destino.suffix + ".part")
    ultimo_error = None
    for url in [urls] if isinstance(urls, str) else urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "CorrectorTextosLocal-setup"})
            with urllib.request.urlopen(req, timeout=60) as r, open(temporal, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                hecho = 0
                ultimo = 0.0
                while True:
                    bloque = r.read(1 << 20)
                    if not bloque:
                        break
                    f.write(bloque)
                    hecho += len(bloque)
                    if time.time() - ultimo > 0.5:
                        ultimo = time.time()
                        pct = f"{hecho * 100 / total:5.1f}%" if total else ""
                        print(f"\r  {destino.name}: {hecho / 1e6:7.1f} MB {pct}", end="", flush=True)
            print(f"\r  {destino.name}: {hecho / 1e6:7.1f} MB  listo        ")
            temporal.replace(destino)
            return destino
        except OSError as e:
            ultimo_error = e
            print(f"\n  No se pudo descargar de {url}: {e}")
    raise SystemExit(f"No se pudo descargar {destino.name}: {ultimo_error}")


def extraer(zip_path: Path, destino: Path) -> Path:
    """Extrae un .zip con una sola carpeta raíz y devuelve esa carpeta."""
    with zipfile.ZipFile(zip_path) as z:
        raiz = z.namelist()[0].split("/")[0]
        carpeta = destino / raiz
        if not carpeta.exists():
            destino.mkdir(parents=True, exist_ok=True)
            z.extractall(destino)
    return carpeta


def _quitar_solo_lectura(funcion, ruta, _error):
    # jlink deja de solo lectura los avisos legales de engines\java\legal
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


def _rmtree(ruta: Path):
    if sys.version_info >= (3, 12):
        shutil.rmtree(ruta, onexc=_quitar_solo_lectura)
    else:
        shutil.rmtree(ruta, onerror=_quitar_solo_lectura)


def borrar(carpeta: Path):
    """Borra la carpeta; si Windows la tiene abierta (Explorador, terminal) vacía su contenido."""
    for intento in range(5):
        if not carpeta.exists():
            return
        try:
            _rmtree(carpeta)
            return
        except PermissionError:
            try:
                for hijo in carpeta.iterdir():
                    if hijo.is_dir():
                        _rmtree(hijo)
                    else:
                        os.chmod(hijo, stat.S_IWRITE)
                        hijo.unlink()
                return
            except PermissionError:
                if intento == 4:
                    raise SystemExit(f"No se pudo borrar {carpeta}: ciérrala en el Explorador "
                                     "o cierra la app/Java que la esté usando y reintenta.")
                time.sleep(1)


def puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def version_java(home: Path) -> dict:
    datos = {}
    release = home / "release"
    if release.exists():
        for linea in release.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in linea:
                k, v = linea.split("=", 1)
                datos[k.strip()] = v.strip().strip('"')
    return datos


# ----------------------------------------------------------------------------
# JDK de trabajo (para Maven y jlink)
# ----------------------------------------------------------------------------
def obtener_jdk(indicado: str | None) -> Path:
    """Un JDK 25 con jlink y jmods: el indicado o Microsoft Build of OpenJDK (firmado)."""
    if indicado:
        jdk = Path(indicado)
        if not ((jdk / "bin" / "jlink.exe").exists() and (jdk / "jmods" / "java.base.jmod").exists()):
            raise SystemExit(f"{jdk} no es un JDK con jlink y jmods.")
        return jdk
    zip_jdk = descargar(JDK_URL, DESCARGAS / f"microsoft-jdk-{JDK_VERSION}.zip")
    jdk = extraer(zip_jdk, DESCARGAS / f"jdk{JDK_VERSION}")
    if not (jdk / "jmods" / "java.base.jmod").exists():
        raise SystemExit(f"El JDK descargado no trae jmods: {jdk}")
    return jdk


# ----------------------------------------------------------------------------
# LanguageTool (desde Maven Central)
# ----------------------------------------------------------------------------
def _pom_lt() -> str:
    deps = [f"""    <dependency><groupId>org.languagetool</groupId><artifactId>languagetool-server</artifactId>
      <version>{LT_VERSION}</version>
      <!-- language-all arrastra los 30 idiomas (~300 MB): solo se añaden los necesarios -->
      <exclusions><exclusion><groupId>org.languagetool</groupId><artifactId>language-all</artifactId></exclusion></exclusions>
    </dependency>"""]
    for idioma in LT_IDIOMAS:
        deps.append(f"    <dependency><groupId>org.languagetool</groupId><artifactId>language-{idioma}</artifactId>"
                    f"<version>{LT_VERSION}</version></dependency>")
    return ('<project xmlns="http://maven.apache.org/POM/4.0.0">\n  <modelVersion>4.0.0</modelVersion>\n'
            "  <groupId>local.corrector</groupId>\n  <artifactId>lt-ensamblado</artifactId>\n  <version>1</version>\n"
            "  <packaging>pom</packaging>\n  <dependencies>\n" + "\n".join(deps) + "\n  </dependencies>\n</project>\n")


def _maven(jdk: Path, proyecto: Path, *argumentos: str):
    """Ejecuta Maven directamente con Java (mvn.cmd falla si la ruta tiene paréntesis)."""
    mvn = extraer(descargar(MAVEN_URLS, DESCARGAS / f"apache-maven-{MAVEN_VERSION}-bin.zip"), DESCARGAS / "maven")
    arranque = next((mvn / "boot").glob("plexus-classworlds-*.jar"))
    cmd = [str(jdk / "bin" / "java.exe"), "--enable-native-access=ALL-UNNAMED",
           # Usa los certificados de Windows: los antivirus que inspeccionan HTTPS (Avast...)
           # ponen su propio certificado y Java no lo reconocería
           "-Djavax.net.ssl.trustStoreType=Windows-ROOT",
           "-classpath", str(arranque), f"-Dclassworlds.conf={mvn / 'bin' / 'm2.conf'}",
           f"-Dmaven.home={mvn}", f"-Dmaven.multiModuleProjectDirectory={proyecto}",
           "org.codehaus.plexus.classworlds.launcher.Launcher",
           "-B", "-q", "-f", str(proyecto / "pom.xml"), f"-Dmaven.repo.local={DESCARGAS / 'm2'}", *argumentos]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise SystemExit("Maven falló:\n" + (r.stdout + r.stderr)[-3000:])


def _licencia_pom(grupo: str, artefacto: str, version: str, profundidad: int = 0) -> str:
    """Licencia declarada en el .pom (o en el de su proyecto padre)."""
    pom = DESCARGAS / "m2" / Path(*grupo.split(".")) / artefacto / version / f"{artefacto}-{version}.pom"
    if not pom.exists() or profundidad > 6:
        return ""
    try:
        raiz = ET.fromstring(pom.read_bytes())
    except ET.ParseError:
        return ""
    ns = {"m": raiz.tag.split("}")[0].strip("{")} if raiz.tag.startswith("{") else {"m": ""}
    buscar = (lambda ruta: raiz.findall(ruta, ns)) if ns["m"] else (lambda ruta: raiz.findall(ruta.replace("m:", "")))
    nombres = [e.text.strip() for e in buscar("m:licenses/m:license/m:name") if e.text]
    if nombres:
        return " / ".join(dict.fromkeys(nombres))
    padre = buscar("m:parent")
    if padre:
        def campo(nombre):
            e = padre[0].find(f"m:{nombre}", ns) if ns["m"] else padre[0].find(nombre)
            return e.text.strip() if e is not None and e.text else ""
        return _licencia_pom(campo("groupId"), campo("artifactId"), campo("version"), profundidad + 1)
    return ""


# Bibliotecas de LanguageTool que no traen su licencia dentro del .jar y tienen un texto propio (con el
# nombre de sus autores) en tools\\licencias\\languagetool. Las demás usan el texto común de su licencia.
TEXTOS_PROPIOS = {
    "animal-sniffer-annotations": "animal-sniffer.txt", "HdrHistogram": "HdrHistogram.txt",
    "indriya": "indriya.txt", "istack-commons-runtime": "istack-commons.txt",
    "jaxb-core": "CDDL-1.1_GPL-2.0-con-excepcion.txt", "json": "json.txt", "LatencyUtils": "LatencyUtils.txt",
    "logback-classic": "logback.txt", "logback-core": "logback.txt", "openregex": "LGPL-3.0.txt",
    "protobuf-java": "protobuf-java.txt", "reactive-streams": "reactive-streams.txt",
    "redis-authx-core": "redis-authx-core.txt", "segment": "segment.txt", "unit-api": "unit-api.txt",
    "uom-lib-common": "uom-lib-common.txt", "waffle-jna": "waffle-jna.txt",
}
RE_LICENCIA_EN_JAR = re.compile(r"(?:META-INF/)?(?:LICEN[SC]E|COPYING)[^/]*", re.I)


def _texto_de_licencia(jar: Path, artefacto: str, declarada: str) -> str:
    """Dónde está el texto completo de la licencia de una biblioteca («» si no se encuentra)."""
    with zipfile.ZipFile(jar) as z:
        dentro = next((n for n in z.namelist() if RE_LICENCIA_EN_JAR.fullmatch(n) and not n.endswith(".class")), None)
    if dentro:
        return f"dentro del .jar: {dentro}"
    propio = TEXTOS_PROPIOS.get(artefacto) or ("morfologik.txt" if artefacto.startswith("morfologik-") else None)
    if propio:
        return f"licencias\\{propio}"
    if "apache" in declarada.lower():
        return "licencias\\Apache-2.0.txt"
    if "lesser general public" in declarada.lower() or "lgpl-2.1" in declarada.lower():
        return "COPYING.txt"                         # LGPL 2.1, la misma de LanguageTool
    return ""


def licencias_languagetool():
    """La LGPL de LanguageTool, los textos de las bibliotecas que no lo traen dentro y la tabla de todas."""
    destino = ENGINES / "languagetool"
    lista = DESCARGAS / f"lt{LT_VERSION.replace('.', '')}" / "dependencias.txt"
    shutil.copy2(descargar(LT_LICENCIA_URLS, DESCARGAS / "languagetool-COPYING.txt"), destino / "COPYING.txt")
    borrar(destino / "licencias")
    shutil.copytree(LICENCIAS / "languagetool", destino / "licencias")
    filas, faltan = [], []
    for linea in lista.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"\s*([\w.\-]+):([\w.\-]+):jar:(?:[\w.\-]+:)?([\w.\-]+):(?:compile|runtime)", linea)
        if m:
            grupo, artefacto, version = m.groups()
            jar = destino / "libs" / f"{artefacto}-{version}.jar"
            declarada = _licencia_pom(grupo, artefacto, version) or "?"
            texto = _texto_de_licencia(jar, artefacto, declarada)
            if not texto or (texto.startswith("licencias") and not (destino / texto.replace("\\", "/")).is_file()):
                faltan.append(jar.name)
            filas.append(f"{jar.name}\t{grupo}\t{declarada}\t{texto or '?'}")
    (destino / "LICENCIAS-TERCEROS.txt").write_text(
        f"LanguageTool {LT_VERSION} y sus bibliotecas (carpeta libs), sin modificar. LanguageTool: LGPL 2.1 o "
        "posterior (COPYING.txt).\nFuente: https://github.com/languagetool-org/languagetool\n\n"
        "La última columna dice dónde está el texto completo de cada licencia. Notas:\n"
        "- logback se usa bajo la LGPL 2.1 (COPYING.txt); su otra opción es la EPL 1.0 (licencias\\EPL-1.0.txt).\n"
        "- openregex usa la LGPL 3.0, que se apoya en la GPL 3.0 (licencias\\GPL-3.0.txt).\n"
        "- HdrHistogram y LatencyUtils son de dominio público (licencias\\CC0-1.0.txt) o BSD, a elegir.\n"
        "- hunspell-*.jar (Apache 2.0) lleva dentro la biblioteca Hunspell: sus textos están en\n"
        "  ..\\hunspell\\licencias.\n"
        "- Avisos de Netty y gRPC: licencias\\NOTICE-netty.txt y licencias\\NOTICE-grpc.txt.\n\n"
        "Archivo\tGrupo Maven\tLicencia declarada\tTexto completo\n" + "\n".join(sorted(filas, key=str.lower)) + "\n",
        encoding="utf-8")
    print(f"  Licencias: {len(filas)} bibliotecas" + (f"; SIN TEXTO: {', '.join(faltan)}" if faltan else ", todas con su texto"))
    if faltan:
        raise SystemExit("Añade el texto de esas licencias en tools\\licencias\\languagetool (ver TEXTOS_PROPIOS).")


def preparar_languagetool(jdk: Path) -> dict:
    titulo(f"LanguageTool {LT_VERSION} (Maven Central)")
    proyecto = DESCARGAS / f"lt{LT_VERSION.replace('.', '')}"
    libs = proyecto / "libs"
    proyecto.mkdir(parents=True, exist_ok=True)
    pom = proyecto / "pom.xml"
    if not pom.exists() or pom.read_text(encoding="utf-8") != _pom_lt():
        pom.write_text(_pom_lt(), encoding="utf-8")
        borrar(libs)
    if not libs.exists() or not any(libs.glob("languagetool-server-*.jar")):
        print("  Descargando los módulos (la primera vez tarda unos minutos)...")
        _maven(jdk, proyecto, f"{PLUGIN_DEPENDENCIAS}:copy-dependencies",
               f"-DoutputDirectory={libs}", "-DincludeScope=runtime")
    lista = proyecto / "dependencias.txt"
    _maven(jdk, proyecto, f"{PLUGIN_DEPENDENCIAS}:list", f"-DoutputFile={lista}", "-DincludeScope=runtime")

    destino = ENGINES / "languagetool"
    borrar(destino)
    (destino / "libs").mkdir(parents=True)
    for jar in libs.glob("*.jar"):
        shutil.copy2(jar, destino / "libs" / jar.name)

    licencias_languagetool()
    (destino / "LEEME.txt").write_text(
        f"LanguageTool {LT_VERSION} (servidor HTTP local), ensamblado desde Maven Central con el español\n"
        f"y los módulos que su código necesita para arrancar ({', '.join(LT_IDIOMAS)}).\n"
        "Se ejecuta con: java -cp \"libs\\*\" org.languagetool.server.HTTPServer --port <puerto>\n"
        "Solo escucha en 127.0.0.1: no acepta conexiones de otros equipos ni envía datos a internet.\n",
        encoding="utf-8")
    print(f"  {len(list(destino.glob('libs/*.jar')))} módulos, {tam_carpeta(destino):.0f} MB en engines\\languagetool")
    return {
        "nombre": "LanguageTool",
        "version": LT_VERSION,
        "licencia": "LGPL-2.1-or-later",
        "web": "https://languagetool.org",
        "solo_espanol": True,
    }


# ----------------------------------------------------------------------------
# Java mínimo con jlink
# ----------------------------------------------------------------------------
def _restaurar_firmas(jdk: Path, destino: Path) -> int:
    """jlink copia java.exe, jvm.dll, etc. SIN su firma Authenticode (son los mismos
    archivos, unos KB más chicos). Algunos antivirus (Avast, comprobado) suspenden a
    los ejecutables sin firmar que abren un servidor local, y LanguageTool se queda
    congelado. Se reponen los binarios firmados del mismo JDK."""
    copiados = 0
    for archivo in destino.rglob("*"):
        if archivo.suffix.lower() not in (".exe", ".dll") or not archivo.is_file():
            continue
        original = jdk / archivo.relative_to(destino)
        if original.is_file() and original.stat().st_size != archivo.stat().st_size:
            os.chmod(archivo, stat.S_IWRITE)
            shutil.copy2(original, archivo)
            copiados += 1
    return copiados


def _modulos_necesarios(jdk: Path) -> list[str]:
    """Módulos que usan los .jar de LanguageTool (jdeps) + los básicos, si existen en el JDK."""
    libs = ENGINES / "languagetool" / "libs"
    detectados = set()
    if libs.exists():
        # Raíces: los módulos de LanguageTool (los idiomas se cargan por reflexión, así que no
        # basta con el servidor); el resto se recorre desde ellos por el classpath. Pasar todos
        # los .jar como raíz falla: algunos son módulos con dependencias de nombre distinto.
        raices = [str(j) for j in sorted(libs.glob("language*.jar"))]
        r = subprocess.run([str(jdk / "bin" / "jdeps.exe"), "--multi-release", JDK_VERSION, "--ignore-missing-deps",
                            "--print-module-deps", "-q", "--recursive", "--class-path", str(libs / "*"), *raices],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 and r.stdout.strip():
            detectados = {m.strip() for m in r.stdout.strip().splitlines()[-1].split(",") if m.strip()}
        else:
            print("  jdeps no pudo analizar los .jar; se usa la lista básica de módulos")
    disponibles = {j.stem for j in (jdk / "jmods").glob("*.jmod")}
    return sorted((detectados | set(MODULOS_JAVA_BASE)) & disponibles)


def preparar_java(jdk: Path) -> dict:
    titulo(f"Java {JDK_VERSION} para LanguageTool")
    destino = ENGINES / "java"
    borrar(destino)
    modulos = _modulos_necesarios(jdk)
    print(f"  jlink desde {jdk} con {len(modulos)} módulos")
    cmd = [str(jdk / "bin" / "jlink.exe"),
           "--add-modules", ",".join(modulos),
           "--output", str(destino),
           "--strip-debug", "--no-man-pages", "--no-header-files",
           "--include-locales=en,es",
           "--generate-cds-archive",
           "--vm=server",
           # Comprimir no cambia el arranque (las clases del JDK salen del archivo CDS)
           "--compress=zip-6"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise SystemExit("jlink falló:\n" + (r.stderr or r.stdout)[-2000:])
    # CDS para heaps de más de 32 GB y biblioteca de enlace: no se usan
    for sobrante in ("bin/server/classes_nocoops.jsa", "lib/jvm.lib"):
        ruta = destino / sobrante
        if ruta.exists():
            os.chmod(ruta, stat.S_IWRITE)
            ruta.unlink()
    firmados = _restaurar_firmas(jdk, destino)
    print(f"  {firmados} ejecutables/DLL con la firma digital original del JDK")
    origen = version_java(jdk)
    rel = version_java(destino)
    proveedor = rel.get("IMPLEMENTOR") or origen.get("IMPLEMENTOR", "")
    print(f"  {proveedor or '?'} {rel.get('JAVA_VERSION', '?')} (jlink), {tam_carpeta(destino):.0f} MB")
    return {
        "nombre": "OpenJDK Runtime",
        "proveedor": "Microsoft Build of OpenJDK" if proveedor == "Microsoft" else proveedor,
        "version": rel.get("JAVA_VERSION", ""),
        "licencia": "GPL-2.0-only WITH Classpath-exception-2.0",
        "modo": "jlink",
    }


# ----------------------------------------------------------------------------
# Hunspell y diccionarios
# ----------------------------------------------------------------------------
def licencias_hunspell():
    destino = ENGINES / "hunspell"
    borrar(destino / "licencias")
    shutil.copytree(LICENCIAS / "hunspell", destino / "licencias")
    info = json.loads((destino / "version.json").read_text(encoding="utf-8"))
    (destino / "LEEME.txt").write_text(
        f"libhunspell {info['version']} y sus bibliotecas, compiladas por MSYS2 (paquete {info['paquete']} de\n"
        f"{info['origen']}). Se incluyen tal como las publica MSYS2.\n\n"
        "Hunspell: triple licencia MPL 1.1 / GPL 2.0 o posterior / LGPL 2.1 o posterior.\n"
        f"Código fuente: https://github.com/hunspell/hunspell/releases/tag/v{info['version']}\n\n"
        "libstdc++-6.dll y libgcc_s_seh-1.dll: GPL 3 con GCC Runtime Library Exception.\n"
        "Código fuente: https://gcc.gnu.org/\n"
        "libwinpthread-1.dll y el código de arranque de MinGW-w64: MIT / BSD y otras permisivas.\n"
        "Código fuente: https://www.mingw-w64.org/\n\n"
        "Código exacto con el que MSYS2 compiló estas bibliotecas, con su receta y sus parches:\n"
        + "".join(f"  {url}\n" for url in info["fuentes"])
        + "\nTextos completos en la carpeta «licencias».\n",
        encoding="utf-8")


def licencias_diccionarios():
    """Los textos a los que remite LICENSE.md de RLA-ES (carpeta LICENSE)."""
    destino = ENGINES / "diccionarios" / "LICENSE"
    borrar(destino)
    shutil.copytree(LICENCIAS / "diccionarios", destino)


def preparar_hunspell() -> dict:
    titulo("Hunspell")
    disponible = actualizador_hunspell.buscar()
    with tempfile.TemporaryDirectory() as temporal:
        nueva = actualizador_hunspell.instalar(disponible, Path(temporal), lambda texto: print(f"  {texto}"))
        dlls = {p.name for p in nueva.glob("*.dll")}
        if dlls != HUNSPELL_DLLS:                 # otra rama de MSYS2 u otras dependencias
            raise SystemExit(f"Hunspell {disponible.version} trae otras bibliotecas ({', '.join(sorted(dlls))}): revisa sus "
                             "licencias en tools\\licencias\\hunspell y actualiza HUNSPELL_DLLS.")
        if (ENGINES / "diccionarios" / "es_MX.dic").is_file() and not actualizador_hunspell.probar_en_proceso_aparte(nueva):
            raise SystemExit(f"Hunspell {disponible.version} no pasó la prueba: se queda el que había.")
        destino = ENGINES / "hunspell"
        borrar(destino)
        shutil.copytree(nueva, destino)
    licencias_hunspell()
    print(f"  Hunspell {disponible.version}: {len(dlls)} DLL en engines\\hunspell")
    return {
        "nombre": "Hunspell",
        "version": disponible.version,
        "licencia": "MPL-1.1 OR GPL-2.0-or-later OR LGPL-2.1-or-later",
        "web": "https://hunspell.github.io",
    }


def preparar_diccionarios() -> dict:
    titulo("Diccionarios RLA-ES")
    cache = DESCARGAS / "diccionarios"
    destino = ENGINES / "diccionarios"
    borrar(destino)
    destino.mkdir(parents=True)
    archivos = DIC_EXTRAS + [f"{v}.{ext}" for v in DIC_VARIANTES for ext in ("aff", "dic")]
    for nombre in archivos:
        shutil.copy2(descargar(DIC_BASE + nombre, cache / nombre), destino / nombre)
    licencias_diccionarios()
    version = ""
    desc = (destino / "description.xml").read_text(encoding="utf-8", errors="replace")
    if 'version value="' in desc:
        version = desc.split('version value="', 1)[1].split('"', 1)[0]
    print(f"  {len(DIC_VARIANTES)} variantes, versión {version}")
    return {
        "nombre": "Diccionarios RLA-ES",
        "version": version,
        "licencia": "GPL-3.0-or-later OR LGPL-3.0-or-later OR MPL-1.1",
        "web": "https://github.com/sbosio/rla-es",
        "variantes": DIC_VARIANTES,
    }


# ----------------------------------------------------------------------------
# Verificación
# ----------------------------------------------------------------------------
def verificar_languagetool() -> bool:
    titulo("Prueba de LanguageTool")
    temporal = Path(tempfile.mkdtemp(prefix="ltprueba_"))
    java = ENGINES / "java" / "bin" / "java.exe"
    lt = ENGINES / "languagetool"
    puerto = puerto_libre()
    # Java 16+ crea sockets AF_UNIX internos; con una carpeta inexistente usa el canal TCP por
    # 127.0.0.1, que funciona aunque un antivirus bloquee esos sockets (igual que la app)
    cmd = [str(java), "--enable-native-access=ALL-UNNAMED", "-Xms128m", "-Xmx768m",
           f"-Djdk.net.unixdomain.tmpdir={temporal / 'sin-sockets-unix'}", f"-Djava.io.tmpdir={temporal}",
           "-cp", str(lt / "libs" / "*"), "org.languagetool.server.HTTPServer", "--port", str(puerto)]
    ruta_log = temporal / "lt.log"
    log = open(ruta_log, "w", encoding="utf-8", errors="replace")
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, cwd=lt, stdout=log, stderr=subprocess.STDOUT, creationflags=CREATE_NO_WINDOW)

    def peticion(ruta, datos=None, espera=120):
        cuerpo = urllib.parse.urlencode(datos).encode() if datos else None
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}{ruta}", data=cuerpo, timeout=espera) as r:
            return json.loads(r.read().decode("utf-8"))

    try:
        while True:
            try:
                idiomas = peticion("/v2/languages", espera=2)
                break
            except OSError:
                if proc.poll() is not None or time.perf_counter() - t0 > 90:
                    log.close()
                    print("  El servidor no arrancó. Registro:")
                    print(ruta_log.read_text(encoding="utf-8", errors="replace")[-3000:])
                    return False
                time.sleep(0.1)
        t1 = time.perf_counter()
        r = peticion("/v2/check", {"text": TEXTO_PRUEBA, "language": "es"})
        t2 = time.perf_counter()
        reglas = {m["rule"]["id"] for m in r["matches"]}
        ok = REGLAS_ESPERADAS <= reglas and r.get("software", {}).get("version") == LT_VERSION
        print(f"  Idiomas: {', '.join(sorted({i['code'] for i in idiomas}))}")
        print(f"  LanguageTool {r.get('software', {}).get('version')}: arranque {t1 - t0:.1f} s, primera "
              f"revisión {t2 - t1:.1f} s, {len(r['matches'])} errores detectados -> "
              f"{'OK' if ok else 'FALTAN REGLAS: ' + ', '.join(sorted(REGLAS_ESPERADAS - reglas))}")
        return ok
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
        shutil.rmtree(temporal, ignore_errors=True)


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jdk", help=f"carpeta de un JDK {JDK_VERSION} con jmods (si no, se descarga el de Microsoft)")
    ap.add_argument("--solo", choices=["languagetool", "java", "hunspell", "diccionarios", "lexico", "licencias"],
                    help="preparar solo una parte")
    ap.add_argument("--sin-prueba", action="store_true", help="no arrancar LanguageTool al final")
    args = ap.parse_args()

    ENGINES.mkdir(exist_ok=True)
    if args.solo == "licencias":
        titulo("Textos de licencia de los motores")
        licencias_languagetool()
        licencias_hunspell()
        licencias_diccionarios()
        preparar_lexico.escribir_licencia()
        return
    info_path = ENGINES / "motores.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}

    jdk = obtener_jdk(args.jdk) if args.solo in (None, "languagetool", "java", "lexico") else None
    # Primero LanguageTool: jdeps calcula los módulos de Java a partir de sus .jar; el léxico sale
    # del diccionario morfológico que trae LanguageTool
    pasos = {
        "languagetool": lambda: preparar_languagetool(jdk),
        "java": lambda: preparar_java(jdk),
        "hunspell": preparar_hunspell,
        "diccionarios": preparar_diccionarios,
        "lexico": lambda: (titulo("Léxico morfológico (concordancias)"), preparar_lexico.preparar(jdk))[1],
    }
    for clave, paso in pasos.items():
        if args.solo in (None, clave):
            info[clave] = paso()
    info_path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

    if not args.sin_prueba and args.solo in (None, "languagetool", "java"):
        if not verificar_languagetool():
            sys.exit(1)
    titulo(f"Listo: {tam_carpeta(ENGINES):.0f} MB en {ENGINES}")


if __name__ == "__main__":
    main()
