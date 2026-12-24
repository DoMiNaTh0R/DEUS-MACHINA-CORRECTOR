# Pruebas y mediciones

Cómo se comprueba que la app funciona y de dónde salen las cifras del [README](../README.md). Antes hay que
preparar el entorno y los motores, como explica [COMPILAR.md](COMPILAR.md).

## Pruebas automáticas

```bat
.venv\Scripts\python.exe -m unittest discover tests
.venv\Scripts\python.exe main.py --autoprueba
```

La autoprueba arranca los motores sin mostrar ventana, analiza un texto y comprueba que
LanguageTool y las reglas de contexto aportan resultados (informe en `autoprueba.json`).

| Prueba | Qué vigila |
|---|---|
| `tests\test_contexto.py` | frases que deben marcarse y frases correctas que no |
| `tests\test_frases.py` | 459 frases de diario que deben quedar bien corregidas y 1 060 correctas que no se tocan (`tests\frases\`: para añadir un caso basta otra línea) |
| `tests\test_textos_usuario.py` | los textos de `tests\` con sus errores anotados, solo con las reglas propias |
| `tests\test_robustez.py` | entradas raras, textos enormes y varios análisis a la vez |
| `tests\test_rutas.py` | la carpeta de datos y la mudanza de los datos viejos, sin tocar lo de otras apps |
| `tests\test_conexion.py` | la conexión con LanguageTool: respuestas grandes, cortes y errores (contra un servidor de mentira) |
| `tests\test_actualizador_app.py` | la actualización de la app: qué versión elige, descargas incompletas o cambiadas, instaladores alterados o con otra firma, y el paso de cerrar, instalar y volver a abrir (contra un GitHub de mentira, sin instalar nada) |
| `tests\test_actualizador_hunspell.py` | la actualización de Hunspell: en qué rama de MSYS2 lo encuentra, sus dependencias y los paquetes alterados (sin internet) |
| `tests\test_interfaz.py` | la tarjeta de sugerencias, la edición mientras se analiza y las páginas |

## Banco de pruebas

Las cifras publicadas se midieron con la versión 1.3.0, **LanguageTool 6.8** y **Hunspell 1.7.2**. La 1.4.1 lleva las
mismas reglas y el mismo LanguageTool, con Hunspell 1.7.6; no se ha vuelto a medir. El medidor usa siempre los motores de
`engines\`, no las actualizaciones de Hunspell instaladas desde la app.

```bat
:: mitad de desarrollo, ~20 s
.venv\Scripts\python.exe tools\medir_banco.py
:: otra versión de la app: la carpeta con su código
.venv\Scripts\python.exe tools\medir_banco.py --version respaldos\v1.2.0
:: cada motor solo y combinado
.venv\Scripts\python.exe tools\medir_banco.py --motores
:: las tablas del informe
.venv\Scripts\python.exe tools\informe_banco.py
```

`tests\banco\` tiene tres partes sin documentos en común: *desarrollo* y *desarrollo2* (se miran y se
usan para ajustar) y *prueba* (apartada: solo se mide al final, y solo imprime totales). Cada una trae
textos correctos, oraciones con **una** falta metida por programa y su respuesta, y textos con errores
de verdad corregidos por personas. `tools\banco_pruebas.py` lo arma siempre igual a partir de los
textos públicos que baja `tools\descargar_corpus.py`; esos textos no entran en la app.

Después de cambiar reglas: medir *desarrollo*, comparar con `v1.3.0_desarrollo.json` y quedarse con el
cambio solo si no suben los avisos en texto correcto. Con una versión nueva cerrada, medir *prueba* y
ejecutar `tools\informe_banco.py --guardar`, que actualiza las cifras de *Acerca de*
(`assets\medicion.json`).

## Medición con textos llenos de errores

```bat
:: informe en tests\resultados\
.venv\Scripts\python.exe tools\evaluar_textos.py --correctos
:: reutiliza LanguageTool guardado
.venv\Scripts\python.exe tools\evaluar_textos.py --rapido
```

Pasa los textos de `tests\` por los mismos motores y opciones que la app y cruza cada marca con
los errores anotados en su `.csv`. Resultado de la 1.3.0 con LanguageTool 6.8 y Hunspell 1.7.2
(antes, la 1.2.0):

| Texto | Errores anotados | Detectados | 1.ª sugerencia correcta |
|---|---:|---:|---:|
| `2texto_con_errores_40000_palabras` | 9 448 | 90 % (89 %) | 83 % (79 %) |
| `3texto_con_errores_70k` | 11 986 | 92 % (87 %) | 89 % (81 %) |

Con `--correctos` revisa también el texto 3 con las 11 986 correcciones aplicadas: lo que marque
ahí son falsas alarmas.
