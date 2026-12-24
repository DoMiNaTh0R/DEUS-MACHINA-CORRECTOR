# Compilar Deus Machina Corrector desde el código fuente

Para abrir la app desde su código o generar tu propio `.exe`. Si solo quieres usarla, no necesitas nada
de esto: descarga el [instalador](https://github.com/DoMiNaTh0R/DEUS-MACHINA-CORRECTOR/releases/latest),
que ya trae los motores.

## Lo que necesitas

- Windows 10 u 11 de 64 bits.
- Python 3.11 o superior (probado con **3.14**).
- Internet la primera vez: los motores se descargan (unos 400 MB) porque son demasiado grandes para el
  repositorio.

## Preparar el entorno y los motores

```bat
crear_venv.bat
```

Crea `.venv`, instala PySide6 (Qt) y prepara los motores. O a mano:

```bat
py -3.14 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe tools\preparar_motores.py
```

`tools\preparar_motores.py` descarga una sola vez (se guarda en `tools\descargas`) y deja
en `engines\` (~230 MB):

- `languagetool\` — LanguageTool 6.8 desde **Maven Central** (la 6.8 no se publica como
  .zip): español y lo mínimo que su código necesita de inglés, catalán y portugués para
  arrancar. Incluye `LICENCIAS-TERCEROS.txt` con la licencia de cada biblioteca y dónde está su
  texto completo (los que no vienen dentro de los .jar salen de `tools\licencias`). El script
  usa Maven (también se descarga solo).
- `java\` — Java 25 mínimo creado con `jlink` desde **Microsoft Build of OpenJDK** (69 MB),
  con la **firma digital original** de los ejecutables (ver [Problemas al compilar](#problemas-al-compilar)).
  Los módulos necesarios se calculan con `jdeps` sobre los .jar de LanguageTool.
- `hunspell\` — la última versión de `libhunspell` que MSYS2 tenga compilada para Windows y sus 3 DLL de
  MinGW, con su SHA-256 comprobado. `version.json` y `LEEME.txt` dicen cuál es y dónde está su código exacto.
  Para ponerla al día antes de compilar: `tools\preparar_motores.py --solo hunspell`.
- `diccionarios\` — las 23 variantes RLA-ES.
- `lexico\` — `es_morfologia.sqlite` (41 MB): el diccionario morfológico de LanguageTool
  (`spanish-pos-dict`) volcado con el JDK completo de `tools\descargas` (`tools\preparar_lexico.py`).
- `motores.json` — versiones y licencias (las muestra la pestaña *Acerca de*).

Al final arranca LanguageTool y comprueba que detecta errores de prueba (arranca en ~1 s).

Para volver a poner solo los textos de licencia de los motores: `tools\preparar_motores.py --solo licencias`.

## Abrir la app desde el código

```bat
.venv\Scripts\python.exe main.py
```

Con doble clic en `main.py`, la app se vuelve a lanzar sola con `pythonw.exe` y la consola se cierra;
desde una terminal la consola se queda, con los mensajes del registro. Para conservarla siempre:
`main.py --consola`.

## Compilar

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
:: dist\DeusMachinaCorrector\
.venv\Scripts\python.exe build_pyinstaller.py
```

Acepta `--onefile` (un solo .exe), `--consola` (para diagnosticar), `--sin-firma` y
`--sin-prueba`. La carpeta `engines\` se copia sola **junto al .exe** (no dentro: son ~225 MB
que un *onefile* tendría que extraer en cada arranque).

Al terminar se ejecuta el `.exe` con `--autoprueba`, sin mostrar ventana: comprueba los motores, los
recursos y los complementos de Qt.

## Firma digital

El `.exe` se firma solo si tienes Inno Setup con una herramienta de firma (*Tools → Configure Sign
Tools…*) y pones su nombre en la variable de entorno `CORRECTOR_FIRMA`. Sin ella queda sin firmar y se
avisa. En el proyecto no se guarda ningún certificado ni contraseña. Se firma antes de la autoprueba
para que el antivirus no congele el `.exe`.

## Si distribuyes tu propia versión

- La app busca sus actualizaciones en el repositorio de `APP_REPO` y solo acepta instaladores firmados con
  uno de los certificados de `APP_CERTIFICADOS` (los dos en `corrector\__init__.py`): pon los tuyos.
- Se publica como *Release* de GitHub con una etiqueta tipo `v1.0.1` o `v3.0` y, adjunto, un instalador
  de Inno Setup llamado `DeusMachinaCorrector_Setup_v<versión>.exe`. Los borradores y las versiones
  marcadas como *pre-release* no se ofrecen.
- El script del instalador del autor no está en el repositorio: empaqueta la carpeta
  `dist\DeusMachinaCorrector\` completa, el `README.md` y el `EULA.txt`.
- El logo, el icono y el avatar no están bajo la AGPL: usa imágenes propias
  (`assets\LICENCIA_LOGO_Y_AVATAR.txt`).

## Problemas al compilar

- **La gramática se queda "cargando".** Avast *suspende* ejecutables sin firma digital que abren un
  servidor local, y Java se congela. `jlink` quita la firma de `java.exe`, `jvm.dll`, etc.;
  `preparar_motores.py` la restaura copiando los binarios firmados por Microsoft del mismo JDK. Si aun así
  pasa, añade la carpeta `engines` a las exclusiones del antivirus.
- **Avast inspecciona HTTPS** y Java no reconoce su certificado: por eso Maven se ejecuta con los
  certificados de Windows (`-Djavax.net.ssl.trustStoreType=Windows-ROOT`).
- **"Gramática no instalada"**: falta `engines\`; ejecuta `tools\preparar_motores.py`.

## Estructura

```
main.py                    punto de entrada (con doble clic se abre sin consola)
EULA.txt                   términos que muestra el instalador
corrector/
  app.py                   arranque, registro, autoprueba
  rutas.py                 rutas válidas en .py, PyInstaller y Nuitka
  actualizador_app.py      busca, comprueba e instala versiones nuevas de la app (GitHub, SHA-256, firma)
  actualizador_hunspell.py lo mismo con Hunspell (MSYS2)
  config.py                ajustes y perfiles de palabras ignoradas (escritura atómica)
  modelos.py               categorías (colores validados) y hallazgos
  texto.py                 posiciones UTF-16, oraciones, sílabas, palabras vacías
  estadisticas.py          conteos, tiempos y legibilidad
  motores/
    analizador.py          orquestación en hilos: lo rápido primero y luego LanguageTool, por trozos
    hunspell.py            Hunspell por ctypes (con superlativos)
    languagetool.py        servidor local de LanguageTool (Job Object, memoria, sin red)
    morfologia.py          léxico: género, número, persona y frecuencia de cada forma
    filtro.py              qué palabra desconocida es de verdad una falta y con qué sugerencia
    filtro_lt.py           ajustes a las reglas de LanguageTool que más se equivocan
    palabras_extra.py      mexicanismos, marcas y palabras que faltan en los diccionarios
    sugerencias.py         sugerencias por confusión de letras
    contexto.py            reglas de contexto: reúne todas las de abajo
    reglas_extra.py        pegadas, partidas, chat, tildes y comas que sobran…
    tildes.py              tildes según el papel de la palabra en la oración
    suenan_igual.py        tubo/tuvo, baso/vaso, haber/a ver, hecho/echo…
    regimen.py             lo que pide cada verbo: preposición, «que» o «de que», modo y tiempo
    concordancia.py        determinante, sujeto y verbo, atributo
    sintagma.py            concordancia dentro del grupo nominal
    comas.py, listas.py    comas de vocativo, sujeto y enumeraciones
    omitidas.py            palabras que faltan
    cotidianas.py          faltas muy corrientes al escribir a diario
    nombres_propios.py     países, ciudades y personas en minúscula
    estilo.py              revisión de estilo propia
  ui/                      ventana, editor, tarjeta flotante, paneles y páginas (Qt, con PySide6)
    actualizacion.py       sección «Actualizaciones de la app» de Ajustes
    comparacion.py         tarjeta «Qué agrega esta app» (cifras de assets\medicion.json)
tests/                     pruebas, frases, banco de pruebas y resultados
assets/                    logo, avatar, íconos Material Symbols, fuentes Inter y Hanken Grotesk, licencias
docs/                      esta guía, la de pruebas y las imágenes del README
tools/preparar_motores.py  descarga y prepara engines\
tools/licencias/           textos de licencia de los motores que no los traen dentro
tools/preparar_lexico.py   arma el léxico morfológico
tools/descargar_corpus.py  baja los textos públicos para medir
tools/banco_pruebas.py     arma el banco de pruebas
tools/medir_banco.py       mide una versión con el banco
tools/informe_banco.py     tablas del informe y cifras de «Acerca de»
tools/imagen_comparacion.py  imágenes de docs\ con las cifras de «Acerca de»
tools/captura_app.py         capturas de la app de docs\, con un texto de ejemplo
tools/evaluar_textos.py    mide con textos y sus errores anotados en .csv
build_pyinstaller.py       compila con PyInstaller, firma el .exe y ejecuta la autoprueba
```
