@echo off
setlocal
cd /d "%~dp0"
echo === Deus Machina Corrector: entorno virtual ===

where py >nul 2>nul
if %errorlevel%==0 (
    py -3.14 -m venv .venv 2>nul || py -3.13 -m venv .venv 2>nul || py -3 -m venv .venv
) else (
    python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
    echo No se pudo crear el entorno virtual. Instala Python 3.11 o superior.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Error instalando las dependencias.
    pause
    exit /b 1
)

if not exist "engines\languagetool\libs" (
    echo.
    echo === Preparando los motores (se descargan una sola vez, unos 400 MB) ===
    ".venv\Scripts\python.exe" tools\preparar_motores.py
)

echo.
echo Listo. Para abrir la app:  .venv\Scripts\python.exe main.py
echo Para compilar instala antes:  .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
pause
