"""
Deus Machina Corrector — punto de entrada.

    python main.py          (o doble clic)

Si se abre con python.exe desde el Explorador (doble clic), Windows crea una consola solo
para la app: se vuelve a lanzar con pythonw.exe y esa consola se cierra sola. Si se abre
desde una terminal (cmd, PowerShell, VS Code), la consola es de la terminal y se queda, con
los mensajes del registro. Para conservarla siempre: python main.py --consola

Los motores (LanguageTool, Java, Hunspell y diccionarios) van en la carpeta
engines\\ junto a este archivo o junto al .exe; se preparan con:

    python tools\\preparar_motores.py
"""
import os
import sys


def _consola_propia() -> bool:
    """True si la consola de este proceso la creó Windows solo para la app (no hay una terminal
    detrás): todos los procesos conectados a ella son el propio Python o el lanzador py.exe."""
    if os.name != "nt" or getattr(sys, "frozen", False) or "--consola" in sys.argv:
        return False
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    if not k32.GetConsoleWindow():
        return False
    pids = (wintypes.DWORD * 64)()
    n = k32.GetConsoleProcessList(pids, 64)
    if not 0 < n <= 64:
        return False
    buf = ctypes.create_unicode_buffer(1024)
    for pid in pids[:n]:
        h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        largo = wintypes.DWORD(len(buf))
        ok = k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(largo))
        k32.CloseHandle(h)
        nombre = buf.value.rsplit("\\", 1)[-1].lower() if ok else ""
        if not (nombre.startswith("python") or nombre in ("py.exe", "pyw.exe")):
            return False                                  # hay una terminal (cmd, pwsh, bash...)
    return True


def _relanzar_sin_consola() -> bool:
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.isfile(pythonw):
        return False
    import subprocess
    try:
        subprocess.Popen([pythonw, os.path.abspath(__file__), *sys.argv[1:]], cwd=os.getcwd(),
                         close_fds=True, creationflags=0x00000008 | 0x00000200)  # DETACHED | NEW_GROUP
    except OSError:
        return False
    return True


if __name__ == "__main__" and "--probar-hunspell" in sys.argv:
    # La app prueba, en un proceso aparte y sin ventana, una versión nueva de Hunspell
    from pathlib import Path

    from corrector.actualizador_hunspell import probar_carpeta
    sys.exit(probar_carpeta(Path(sys.argv[sys.argv.index("--probar-hunspell") + 1])))

if __name__ == "__main__" and _consola_propia() and _relanzar_sin_consola():
    sys.exit(0)

# Compilado sin consola (PyInstaller --windowed) o con pythonw no existen stdout ni stderr
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from corrector.app import ejecutar  # noqa: E402

if __name__ == "__main__":
    sys.exit(ejecutar())
