"""
Compila Deus Machina Corrector con PyInstaller.

Uso (en la carpeta del proyecto, con el venv activado):
    pip install -r requirements-dev.txt
    python build_pyinstaller.py              carpeta (recomendado, arranca más rápido)
    python build_pyinstaller.py --onefile    un solo .exe (con la carpeta engines al lado). Solo para
                                             probar: Qt (LGPL) debe ir en .dll que se puedan reemplazar
    python build_pyinstaller.py --consola    con consola, para diagnosticar
    python build_pyinstaller.py --sin-firma  no firma el .exe
    python build_pyinstaller.py --sin-prueba no ejecuta la autoprueba

Resultado:
    dist\\DeusMachinaCorrector\\DeusMachinaCorrector.exe   (firmado con tu certificado)
    dist\\DeusMachinaCorrector\\engines\\          (se copia sola desde .\\engines)

Firma digital: el .exe se firma solo al compilar, con la misma herramienta de firma de Inno Setup
(Tools → Configure Sign Tools...) que firma el instalador: la que nombra «SignTool=» en
Instalador\\innoF.iss, o la de la variable de entorno CORRECTOR_FIRMA. Aquí no se guarda ningún
certificado ni contraseña: se lee la configuración de Inno Setup de tu usuario. Sin ella, el .exe
queda sin firmar (y se avisa).

Al terminar ejecuta el .exe con --autoprueba (sin mostrar ventana): comprueba motores,
recursos y complementos de Qt, y muestra el resultado.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from corrector import (APP_ANIO, APP_AUTOR, APP_AUTOR_NOMBRE, APP_CERTIFICADOS, APP_EXE, APP_LICENCIA,  # noqa: E402
                       APP_NOMBRE, APP_VERSION)
from corrector.actualizador_app import firma  # noqa: E402

ONEFILE = "--onefile" in sys.argv
CONSOLA = "--consola" in sys.argv
DIST = RAIZ / "dist"
CARPETA_APP = DIST if ONEFILE else DIST / APP_EXE
EXE = CARPETA_APP / f"{APP_EXE}.exe"

# Módulos que la app no usa (reduce tamaño y tiempo de análisis)
EXCLUIR = ["tkinter", "PIL", "numpy", "PyQt5", "PySide2", "PyQt6", "PySide6.QtTest",
           "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtWebEngineCore",
           "PySide6.QtMultimedia", "PySide6.QtOpenGL", "PySide6.QtPdf"]
# Archivos grandes de Qt que no hacen falta (la interfaz usa el motor de dibujo por software de Qt)
SOBRANTES = ["opengl32sw.dll"]


def version_windows() -> str:
    partes = (APP_VERSION.split(".") + ["0", "0", "0", "0"])[:4]
    return ", ".join(partes)


def escribir_version_info() -> Path:
    ruta = RAIZ / "version_info.txt"
    v = version_windows()
    ruta.write_text(f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(filevers=({v}), prodvers=({v}), mask=0x3f, flags=0x0, OS=0x4, fileType=0x1,
                    subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([
      StringTable('040a04B0', [
        StringStruct('CompanyName', '{APP_AUTOR_NOMBRE} ({APP_AUTOR})'),
        StringStruct('FileDescription', '{APP_NOMBRE}'),
        StringStruct('FileVersion', '{APP_VERSION}'),
        StringStruct('InternalName', '{APP_EXE}'),
        StringStruct('LegalCopyright', '© {APP_ANIO} {APP_AUTOR_NOMBRE} ({APP_AUTOR}). Licencia {APP_LICENCIA}.'),
        StringStruct('OriginalFilename', '{APP_EXE}.exe'),
        StringStruct('ProductName', '{APP_NOMBRE}'),
        StringStruct('ProductVersion', '{APP_VERSION}')])
    ]),
    VarFileInfo([VarStruct('Translation', [1034, 1200])])
  ]
)
""", encoding="utf-8")
    return ruta


def _quitar_solo_lectura(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


def borrar(ruta: Path):
    if ruta.is_dir():
        if sys.version_info >= (3, 12):
            shutil.rmtree(ruta, onexc=_quitar_solo_lectura)
        else:
            shutil.rmtree(ruta, onerror=_quitar_solo_lectura)
    elif ruta.exists():
        os.chmod(ruta, stat.S_IWRITE)
        ruta.unlink()


def abierta() -> bool:
    """Con la app abierta desde dist\\, Windows no deja escribir en su .exe."""
    try:
        with open(EXE, "r+b"):
            return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def compilar():
    motores = RAIZ / "engines"
    if not any((motores / "languagetool" / "libs").glob("languagetool-server-*.jar")):
        sys.exit("Falta la carpeta engines. Ejecuta antes:  python tools\\preparar_motores.py")
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("PyInstaller no está instalado:  pip install -r requirements-dev.txt")

    if abierta():            # antes de borrar nada: si no, la app abierta se quedaría sin motores
        sys.exit(f"{APP_NOMBRE} está abierta desde {EXE.parent}: ciérrala y vuelve a compilar.")
    borrar(CARPETA_APP if not ONEFILE else EXE)
    version = escribir_version_info()
    separador = os.pathsep
    cmd = [sys.executable, "-m", "PyInstaller", str(RAIZ / "main.py"),
           "--name", APP_EXE, "--noconfirm", "--clean",
           "--distpath", str(DIST), "--workpath", str(RAIZ / "build"), "--specpath", str(RAIZ / "build"),
           "--icon", str(RAIZ / "assets" / "app.ico"),
           "--version-file", str(version),
           "--add-data", f"{RAIZ / 'assets'}{separador}assets",
           "--add-data", f"{RAIZ / 'LICENSE'}{separador}.",
           "--onefile" if ONEFILE else "--onedir",
           "--console" if CONSOLA else "--windowed"]
    for modulo in EXCLUIR:
        cmd += ["--exclude-module", modulo]
    # tarfile carga zstd solo al abrir un .tar.zst (los paquetes de Hunspell de MSYS2): PyInstaller
    # no lo ve solo
    cmd += ["--hidden-import", "compression.zstd", "--hidden-import", "_zstd"]
    print(">", " ".join(cmd[3:6]), "...")
    if subprocess.run(cmd, cwd=RAIZ).returncode != 0:
        sys.exit("PyInstaller falló.")

    if not ONEFILE:
        for nombre in SOBRANTES:
            for archivo in CARPETA_APP.rglob(nombre):
                archivo.unlink()
                print(f"  quitado {archivo.relative_to(CARPETA_APP)}")

    destino = CARPETA_APP / "engines"
    print(f"Copiando motores a {destino} ...")
    borrar(destino)
    shutil.copytree(motores, destino)
    shutil.copy2(RAIZ / "LICENSE", CARPETA_APP / "LICENSE")
    shutil.copy2(RAIZ / "assets" / "LICENCIA_LOGO_Y_AVATAR.txt", CARPETA_APP / "LICENCIA_LOGO_Y_AVATAR.txt")
    tam = sum(f.stat().st_size for f in CARPETA_APP.rglob("*") if f.is_file()) / 1e6
    print(f"Listo: {EXE}  ({tam:.0f} MB en total)")


# ─── Firma digital ──────────────────────────────────────────────────────────

INNO = RAIZ / "Instalador" / "innoF.iss"
CLAVE_INNO = r"Software\Jordan Russell\Inno Setup\SignTools"


def herramienta_de_firma() -> tuple[str, str, str] | None:
    """
    (nombre, comando, parámetros) de la herramienta de firma de Inno Setup con la que también se
    firma el instalador: la de «SignTool=» en Instalador\\innoF.iss o la de la variable
    CORRECTOR_FIRMA. None si no hay ninguna configurada en esta PC.
    """
    nombre, parametros = os.environ.get("CORRECTOR_FIRMA", ""), ""
    if not nombre and INNO.is_file():
        m = re.search(r"(?im)^[ \t]*SignTool[ \t]*=[ \t]*(\S+)[ \t]*(.*?)[ \t]*$",
                      INNO.read_text(encoding="utf-8-sig", errors="replace"))
        if m:
            nombre, parametros = m.group(1), m.group(2)
    if not nombre or os.name != "nt":
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE_INNO) as clave:
            for i in range(winreg.QueryInfoKey(clave)[1]):
                definicion = str(winreg.EnumValue(clave, i)[1])     # «nombre=comando»
                n, _, comando = definicion.partition("=")
                if n.strip().lower() == nombre.lower() and comando.strip():
                    return n.strip(), comando.strip(), parametros
    except OSError:
        pass
    print(f"Aviso: no encontré la herramienta de firma «{nombre}» en Inno Setup "
          "(Tools → Configure Sign Tools...).")
    return None


def comando_de_firma(comando: str, parametros: str, archivo: Path) -> str:
    """El comando de Inno Setup con sus marcas resueltas: $q = comillas, $f = archivo, $p = parámetros, $$ = $."""
    return (comando.replace("$$", "\0").replace("$q", '"').replace("$f", f'"{archivo}"')
            .replace("$p", parametros).replace("\0", "$"))


def firma_valida(archivo: Path) -> str:
    """Estado de la firma Authenticode según Windows («Valid», «NotSigned», …)."""
    # Sin PSModulePath: si se compila desde PowerShell 7, Windows PowerShell 5 heredaría sus
    # módulos y no podría cargar Get-AuthenticodeSignature
    entorno = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    ruta = str(archivo).replace("'", "''")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                        f"(Get-AuthenticodeSignature -LiteralPath '{ruta}').Status"],
                       capture_output=True, text=True, timeout=60, env=entorno)
    return r.stdout.strip() or f"desconocido ({r.stderr.strip()[:200]})"


def firmar(archivo: Path):
    """Firma el .exe con la misma herramienta que firma el instalador (si la hay)."""
    if "--sin-firma" in sys.argv:
        print("Firma: omitida (--sin-firma).")
        return
    herramienta = herramienta_de_firma()
    if herramienta is None:
        print("Firma: no hay herramienta de firma de Inno Setup en esta PC; el .exe queda SIN firmar.")
        return
    nombre, comando, parametros = herramienta
    print(f"\nFirmando {archivo.name} con «{nombre}»...")
    # El sellado de tiempo necesita internet: si el servidor no responde, se reintenta
    for intento in range(1, 4):
        try:
            r = subprocess.run(comando_de_firma(comando, parametros, archivo), timeout=300)
        except (OSError, subprocess.TimeoutExpired) as e:
            sys.exit(f"La firma falló: {e}. Para compilar sin firmar: python build_pyinstaller.py --sin-firma")
        if r.returncode == 0:
            break
        print(f"  la firma falló (código {r.returncode}), intento {intento} de 3")
        time.sleep(5 * intento)
    else:
        sys.exit("La firma falló. Para compilar sin firmar: python build_pyinstaller.py --sin-firma")
    estado = firma_valida(archivo)
    if estado != "Valid":
        sys.exit(f"El .exe quedó con la firma en estado «{estado}».")
    print("Firmado y verificado (Get-AuthenticodeSignature: Valid).")
    if firma(archivo)[1] not in APP_CERTIFICADOS:
        print("AVISO: ese certificado no está en APP_CERTIFICADOS (corrector\\__init__.py): la app no aceptará "
              f"actualizaciones firmadas con él. Su SHA-256 es {firma(archivo)[1]}")


def autoprueba():
    print("\nAutoprueba del ejecutable (sin ventana)...")
    datos = Path(tempfile.mkdtemp(prefix="corrector_autoprueba_"))
    entorno = dict(os.environ, CORRECTOR_DATOS=str(datos))
    try:
        codigo = subprocess.run([str(EXE), "--autoprueba"], env=entorno, timeout=300).returncode
        informe = datos / "autoprueba.json"
        if informe.exists():
            datos_informe = json.loads(informe.read_text(encoding="utf-8"))
            print(json.dumps({k: datos_informe[k] for k in ("resultado", "languagetool", "hunspell",
                                                             "errores_por_categoria", "formatos_imagen")},
                             ensure_ascii=False, indent=2))
        print("Autoprueba:", "OK" if codigo == 0 else f"FALLÓ (código {codigo})")
    except subprocess.TimeoutExpired:
        print("Autoprueba: el ejecutable no terminó a tiempo.")
    finally:
        shutil.rmtree(datos, ignore_errors=True)


if __name__ == "__main__":
    compilar()
    firmar(EXE)          # antes de la autoprueba: Avast congela .exe sin firma que abren un servidor local
    if "--sin-prueba" not in sys.argv:
        autoprueba()
