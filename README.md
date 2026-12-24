# Deus Machina Corrector

Corrector de **ortografía, gramática y estilo en español** con estadísticas del texto.
Pegas un texto (aunque sea un libro entero), pulsas **Analizar** y ves cada error
resaltado con un color según su tipo; al pasar el ratón encima aparece una tarjeta con
la explicación y las sugerencias para corregirlo con un clic.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/captura_oscuro.png">
  <img src="docs/captura_claro.png" width="940" alt="La app con un texto revisado: las faltas salen resaltadas con un color según su tipo; en «Se me olvido», una tarjeta explica que lleva tilde y propone «olvidó». A la derecha, la lista de los 10 errores con su corrección.">
</picture>

**Todo es local y funciona sin internet**: no hay servidores externos ni telemetría.
El motor gramatical corre como un proceso que solo acepta conexiones desde la misma PC
(`127.0.0.1`) y arranca con un proxy inexistente, así que no podría salir a internet
aunque lo intentara (comprobado con una auditoría de las conexiones de red). La app solo se
conecta para mirar, una vez por semana, si hay una versión nueva de la propia app (GitHub) o de
Hunspell (GitHub y MSYS2): no envía tus textos, no descarga nada si no lo pides y cada búsqueda se
puede apagar en *Ajustes*.

Creado por **DoMiNaTh0R** (Kevin González) · Versión 1.4.1 · Licencia GNU AGPL v3.

**[Descargar el instalador](https://github.com/DoMiNaTh0R/DEUS-MACHINA-CORRECTOR/releases/latest)** · [Código fuente](https://github.com/DoMiNaTh0R/DEUS-MACHINA-CORRECTOR) · [Soporte y consultas](https://github.com/DoMiNaTh0R/DEUS-MACHINA-CORRECTOR/issues)

## Comparada con LanguageTool y Hunspell

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/comparacion_oscuro.png">
  <img src="docs/comparacion_claro.png" width="940" alt="Faltas que encuentra: Hunspell solo 43 %, LanguageTool solo 73 %, esta app 88 %. Faltas que corrige con la primera sugerencia: 33 %, 64 % y 86 %. Oraciones que quedan sin ninguna falta: 18 %, 48 % y 76 %. Avisos por cada mil palabras bien escritas: 45.5, 20.8 y 5.7. Debajo, ejemplos de lo que la app agrega.">
</picture>

Es la misma tarjeta que se ve en la app, en *Acerca de*. Las cifras en tabla, con la versión anterior,
están en [Qué agrega la app a cada motor](#qué-agrega-la-app-a-cada-motor).

---

## Qué revisa y con qué

| Motor                                                          | Qué hace                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Licencia                       |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------ |
| **LanguageTool 6.8** (local)                                   | Gramática, concordancia, tildes diacríticas, dequeísmo, puntuación, tipografía, confusiones                                                                                                                                                                                                                                                                                                                                                                                                      | LGPL 2.1+                      |
| **Hunspell 1.7.6**                                             | Ortografía instantánea (incluye superlativos como *cansadísimo*)                                                                                                                                                                                                                                                                                                                                                                                                                                 | MPL 1.1 / GPL 2 / LGPL 2.1     |
| **Diccionarios RLA-ES 2.9**                                    | 23 variantes regionales (México, España, Argentina…)                                                                                                                                                                                                                                                                                                                                                                                                                                             | GPL 3 / LGPL 3 / MPL 1.1       |
| **Léxico morfológico** (spanish-pos-dict 2.5, de LanguageTool) | Género, número y persona de 718 mil formas, para la concordancia y para ordenar las sugerencias por frecuencia de uso                                                                                                                                                                                                                                                                                                                                                                            | LGPL 2.1                       |
| **Microsoft Build of OpenJDK 25** (mínimo, con `jlink`)        | Ejecuta LanguageTool                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | GPL 2 + excepción de classpath |
| **Reglas de contexto** (propias)                               | Errores que el diccionario no ve porque la palabra existe: tildes según el tiempo verbal («ayer lo termine» → *terminé*, «al final llego» → *llegó*), preguntas indirectas («no sé como» → *cómo*, «quien» → *quién*), «sí» afirmativo, «a mí», «tú», «él», «sé», comas ante *aunque/pero* y tras *Por ejemplo/Bueno*, mayúscula inicial, «alas 9:00» → *a las*, «pm» → *p. m.*, «volví abrir» → *volví a abrir*, «hacen dos años» → *hace*, «tubo que» → *tuvo que*, haber impersonal, queísmo… | AGPL v3                        |
| **Verbos y preposiciones** (propias)                           | Lo que pide cada verbo («pienso de que» → *que*, «me acuerdo que» → *de que*, «depende en» → *de*), modo y tiempo («si tendría» → *tuviera*, «quiero que vienes» → *vengas*), palabras que suenan igual («un baso de agua» → *vaso*, «no bale la pena» → *vale*, «haber si» → *a ver*)                                                                                                                                                                                                           | AGPL v3                        |
| **Concordancia** (propia, con el léxico morfológico)           | Determinante y sustantivo («el tarea» → *la*), sujeto y verbo («los alumnos va» → *van*, «mi tío se pusieron» → *puso*) y atributo («la exposición es famoso» → *famosa*); funciona aunque haya otra falta en la frase («el gefe del observatorio deben»)                                                                                                                                                                                                                                        | AGPL v3                        |
| **Comas, palabras que faltan y nombres propios** (propias)     | Enumeraciones («leche pan y huevos» → *leche, pan*), vocativos, coma entre sujeto y verbo, «el 11 junio» → *11 de junio*, «vive en argentina» → *Argentina*, «con juan» → *Juan*                                                                                                                                                                                                                                                                                                                 | AGPL v3                        |
| **Más reglas propias**                                         | Mayúsculas de más («con toda la Familia», «te MARCO», «jArrones»), punto que falta antes de una mayúscula o al final del párrafo, tildes que sobran («dé 5 km», «él juego», «tú casa»), comas de más («El, programa», «opino, que»), abreviaturas de chat («ke», «x», «xq»), palabras pegadas y partidas, asta/hasta, ora/hora, savia/sabía, avía/había                                                                                                                                          | AGPL v3                        |
| **Filtro y orden de sugerencias** (propio)                     | Calla lo que no es una falta (mexicanismos, nombres propios, otros idiomas, las reglas de LanguageTool que más se equivocan), pone primero la sugerencia que encaja en la oración y vuelve a leer el párrafo con lo demás ya corregido                                                                                                                                                                                                                                                           | AGPL v3                        |
| **Revisión de estilo propia**                                  | Pleonasmos («subir arriba»), expresiones desaconsejadas por la RAE/Fundéu («en base a», «a nivel de»), repeticiones cercanas, oraciones largas (apagado de inicio), adverbios en *-mente*                                                                                                                                                                                                                                                                                                        | AGPL v3                        |

### Qué agrega la app a cada motor

Medido con 6 591 faltas puestas a propósito en oraciones reales y 5 559 textos bien escritos
(147 555 palabras de prensa, novelas, Wikipedia y frases de diario) que **no se usaron para ajustar
la app**. Se midió con la versión 1.3.0, LanguageTool 6.8 y Hunspell 1.7.2. La 1.4.1 lleva las mismas reglas
y el mismo LanguageTool, con Hunspell 1.7.6:

|                                            | Hunspell solo | LanguageTool solo | Versión 1.2.0 | **Versión 1.3.0** |
| ------------------------------------------ | ------------: | ----------------: | ------------: | ----------------: |
| Faltas que encuentra                       |          43 % |              73 % |          78 % |          **88 %** |
| La primera sugerencia es la correcta       |          33 % |              64 % |          71 % |          **86 %** |
| Oraciones que quedan sin ninguna falta     |          18 % |              48 % |          50 % |          **76 %** |
| Avisos por cada mil palabras bien escritas |          45.5 |              20.8 |          24.7 |           **5.7** |

Las mismas cifras se ven en la app: *Ajustes → Motores de revisión → Qué agrega esta app a los
motores*, que lleva a la tarjeta de *Acerca de*. El informe completo, con lo que se le escapa y cómo
repetirlo, está en `tests\resultados\banco\informe.md`.

### Por qué no «todo LanguageTool»

LanguageTool 6.8 libre detecta bien muchas cosas, pero en textos reales se le escapan las
tildes que dependen del contexto (en el texto de prueba de 25 errores encontraba 2-3). Su
versión de pago añade reglas *Premium* y de IA que solo funcionan en sus servidores, así
que no sirven para una app local. Sus datos de n-gramas para español solo cubren 5 pares
de palabras (casa/caza, ciento/siento…), por eso tampoco se usan. Las reglas de contexto
propias cubren ese hueco y funcionan también con LanguageTool apagado.

### Colores por tipo de error

Los seis colores se validaron para que se distingan con daltonismo (protanopia y
deuteranopia) y en ambos temas; además cada tipo lleva su nombre y un subrayado distinto.

| Tipo         | Color      | Subrayado |
| ------------ | ---------- | --------- |
| Ortografía   | rojo       | ondulado  |
| Puntuación   | violeta    | ondulado  |
| Gramática    | amarillo   | ondulado  |
| Repeticiones | rosa       | punteado  |
| Estilo       | azul       | punteado  |
| Tipografía   | verde agua | línea     |

Los chips de arriba del editor muestran el conteo de cada tipo y sirven de filtro.

---

## Instalar

Descarga `DeusMachinaCorrector_Setup_v….exe` de la
[última versión](https://github.com/DoMiNaTh0R/DEUS-MACHINA-CORRECTOR/releases/latest) y ábrelo.
Solo hace falta Windows 10 u 11 de 64 bits: el instalador ya trae todos los motores (LanguageTool,
Java, Hunspell, los diccionarios y el léxico) y no descarga nada más.

La firma digital usa un certificado propio del autor, no uno comprado a una entidad reconocida: por
eso Windows puede mostrar «Editor desconocido» al instalar.

## Uso

- **Pegar y analizar** (Ctrl+Mayús+V): reemplaza el texto por el portapapeles y lo analiza.
- **Analizar** (Ctrl+Enter o F5). La ortografía y las reglas de contexto aparecen al
  instante; la gramática de LanguageTool, en 1-3 s para textos normales. En textos muy largos
  las marcas van saliendo poco a poco: 70 mil palabras tardan unos 10 s, y
  unos 25 s si están llenas de faltas.
- **Pasar el ratón** sobre una marca: tarjeta con el tipo, la explicación y las sugerencias.
  **Clic en la palabra o en la tarjeta**: la tarjeta queda fija (borde de color) y ya no se
  cierra al mover el ratón; se cierra con la ✕, Esc, al elegir una acción o al hacer clic en
  otra parte del texto. Sigue a su palabra si desplazas el texto.
- **Corregir uno por uno** (F8 / Mayús+F8): recorre los errores en orden; al aplicar una
  sugerencia o ignorar, salta solo al siguiente.
- **Clic derecho** sobre una marca: sugerencias, ignorar y opciones de edición.
- **Ignorar**: oculta ese error durante la sesión. **Añadir a ignoradas**: guarda la palabra
  en tu perfil de destino.
- **Perfiles de palabras ignoradas** (página *Palabras ignoradas* o el botón *Ignoradas* junto
  a los filtros): listas separadas —escuela, trabajo, una novela…— que activas o desactivas
  según el texto. Se ignoran las palabras de todos los perfiles activos.
- Tras analizar, los párrafos que edites **se revisan solos** (se puede desactivar).
- **Ajustes → Correcciones por contexto**: activa o apaga cada grupo de reglas y elige si
  quieres que sugiera **comillas tipográficas** («» o “”), siempre en pares del mismo estilo.
- **Ajustes → Memoria para LanguageTool** muestra cuánta usa en vivo. Si se queda justa, la
  app avisa; si se queda sin memoria, ofrece subirla con un clic y vuelve a revisar.
- **Acerca de → Qué agrega esta app a LanguageTool y Hunspell**: cuánto encuentra y cuánto se
  equivoca la app comparada con cada motor por separado, con ejemplos.
- Pestaña **Estadísticas**: caracteres, palabras, oraciones, párrafos, tiempo de lectura,
  legibilidad (Fernández Huerta e INFLESZ), densidad léxica y palabras más repetidas.

## Dónde se guardan tus datos

`%LOCALAPPDATA%\DEUS MACHINA\CorrectorTextosLocal\` (ábrelo desde *Ajustes → Tus datos*):

- `ignoradas\*.txt` — un archivo por perfil, una palabra por línea (se pueden editar a mano).
  La lista única de la versión 1.0 (`ignoradas.txt`) pasa sola al perfil «General».
- `config.json` — ajustes.
- `logs\app.log`, `logs\languagetool.log`, `logs\lt_gc.log` y `logs\instalacion.log` — registros para diagnosticar
  (el de LanguageTool anota cuántos caracteres revisa, nunca el texto; el `lt_gc.log` es el
  de la memoria de Java, y `instalacion.log`, el de la última actualización de la app).
- `motores\hunspell\<versión>\` — versiones de Hunspell que actualices desde la app.
- `actualizacion\` — el instalador de una versión nueva, mientras se instala; después se borra solo.

Antes iban en `%LOCALAPPDATA%\CorrectorTextosLocal\`: la app los pasa sola a la carpeta nueva la
primera vez que se abre, sin pisar nada. (`CorrectorTextosLocal` es el nombre anterior de la app: la
carpeta lo conserva para que nadie pierda sus ajustes.) `DEUS MACHINA` la comparten otras apps del autor; de ahí
solo se toca la carpeta de esta.

Para usar otra carpeta, define la variable de entorno `CORRECTOR_DATOS`.

## Actualizar la app

En *Ajustes → Actualizaciones de la app* se ve qué versión tienes y el botón **Buscar actualización**
(también busca sola al abrir la app, una vez por semana; se puede apagar). Mira en las
[versiones publicadas](https://github.com/DoMiNaTh0R/DEUS-MACHINA-CORRECTOR/releases) de este
repositorio (`v1.0.1`, `v3.0`…) y ofrece la más alta. No se descarga nada hasta que lo pides.

Eliges cómo instalarla:

- **Modo silencioso**: sin preguntas, en la misma carpeta y con las mismas opciones. Al terminar, la
  app se abre sola.
- **Modo normal**: con el asistente, paso a paso.

En los dos casos la app se cierra para instalar (copia antes el texto del editor si lo necesitas) y
Windows pide permiso de administrador. Antes de abrir el instalador se comprueba que:

1. viene de este repositorio, y su tamaño y su SHA-256 son los que publica GitHub;
2. está firmado con el certificado del autor y nadie lo alteró después de firmarlo;
3. por dentro es la versión anunciada.

Si algo no cuadra, lo borra y no instala nada. Solo se instala sola la copia que se puso con el
instalador; si usas la app desde el código fuente, el botón te lleva a la página de la versión.

## Actualizar Hunspell

En *Ajustes → Ortografía (Hunspell)* se ve qué versión se usa y el botón **Buscar actualización**
(también busca sola al abrir la app, una vez por semana; se puede apagar). Hunspell solo publica
código fuente: la app consulta la última versión publicada (GitHub) y la compilada para Windows
por MSYS2 (`repo.msys2.org`, en la primera de sus ramas que la tenga: `ucrt64`, `clang64` o `mingw64`). **Actualizar** descarga ese paquete y las bibliotecas de las que
depende, comprueba su SHA-256 con el índice de MSYS2, lee qué DLL importa cada una y las deja en
`%LOCALAPPDATA%\DEUS MACHINA\CorrectorTextosLocal\motores\hunspell\<versión>\`. Antes de usarla la prueba en
un proceso aparte (`--probar-hunspell`); al reiniciar, la app usa la versión más nueva que pasó la
prueba y, si algo falla, la que trae en `engines\hunspell`.

Se instala en la carpeta de datos a propósito: funciona igual desde el `.py` que desde el `.exe`
instalado en *Archivos de programa* (que no se puede escribir sin permisos de administrador), y la
versión que trae la app queda intacta como respaldo. Nunca se envía ningún texto.

## Solución de problemas

- **La gramática se queda "cargando" o deja de responder.** Algunos antivirus (comprobado con
  **Avast**) *suspenden* programas que abren un servidor local, como hace LanguageTool. La app lo
  detecta (~30 s) y reinicia el motor sola; si sigue pasando, añade la carpeta `engines` de la app a
  las exclusiones del antivirus.
- **Hasta la 1.2.0, un texto con muchas faltas podía quedarse parado unos 20 s.** LanguageTool
  cerraba la conexión nada más contestar y, si la respuesta pasaba de 64 KB, Windows (o el
  antivirus) a veces perdía el final. Desde la 1.3.0 las conexiones se quedan abiertas y se
  reutilizan.
- **"Gramática no instalada"**: falta la carpeta `engines\` junto a la app; vuelve a instalarla.
- **Modo exigente**: añade reglas estrictas de LanguageTool que pueden marcar cosas que no son
  errores. Su regla de comillas está desactivada (mezclaba pares «…”); las comillas las
  sugieren las reglas propias si las activas.
- Sin Java/LanguageTool la app sigue funcionando con ortografía, estilo y reglas de contexto.

## Para desarrolladores

- [Compilar desde el código fuente](docs/COMPILAR.md): requisitos, motores, compilación, firma y
  estructura del proyecto.
- [Pruebas y mediciones](docs/PRUEBAS.md): las pruebas automáticas, el banco de pruebas y cómo se
  miden las cifras de arriba.

## Licencias

La app es software libre bajo la **GNU Affero General Public License v3 (AGPL-3.0) o posterior**
(`LICENSE`): puedes usarla para lo que quieras (también con fines comerciales), estudiarla,
modificarla y compartirla. Si distribuyes una versión modificada, o la ofreces a otros a través de una
red (por ejemplo, como servicio web), debes entregar su código fuente bajo la misma licencia.

La interfaz usa Qt y PySide6 bajo LGPL v3, sin modificar y en bibliotecas aparte que se pueden
reemplazar (textos en `assets\licencias\`). Los motores se incluyen como programas y datos
independientes con sus propias licencias (los textos completos van en `engines\`), sin modificar salvo dos: Java va reducido
con `jlink`, y el léxico de `engines\lexico` es un extracto modificado de `spanish-pos-dict` y
`english-pos-dict` (Jaume Ortolà, Softcatalà y LanguageTool), que sigue bajo LGPL 2.1 y se genera con
`tools\preparar_lexico.py`. Fuentes Inter y Hanken Grotesk: SIL OFL 1.1. Íconos Material Symbols:
Apache 2.0.

**Código fuente de los componentes incluidos:**
[LanguageTool 6.8](https://github.com/languagetool-org/languagetool/tree/v6.8) ·
[OpenJDK 25 de Microsoft](https://github.com/microsoft/openjdk-jdk25u) ·
[Hunspell 1.7.6](https://github.com/hunspell/hunspell/releases/tag/v1.7.6) ·
[RLA-ES 2.9](https://github.com/sbosio/rla-es/releases/tag/v2.9) ·
[spanish-pos-dict](https://github.com/jaumeortola/spanish-dict-tools) ·
[english-pos-dict](https://github.com/languagetool-org/english-pos-dict) ·
[PySide6 6.12.1](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/) ·
[Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/).

**Textos para medir** (`tests\banco\`, no van en la app): son de otras personas y tienen su propia
licencia; está en `tests\banco\LICENCIAS.md`.

**Excepción: el logo, el icono y el avatar** no están bajo la AGPL. Se pueden redistribuir sin
modificar como parte de copias de este programa y mostrar en capturas, reseñas y videos; las
versiones modificadas deben usar imágenes propias. El logo y el icono se crearon con herramientas de
inteligencia artificial. El avatar parte de «Hand Drawn Vector Skull», de
Nathan Brown (Room122), que lo publicó como arte gratuito; los cambios son de DoMiNaTh0R. Detalles en `assets\LICENCIA_LOGO_Y_AVATAR.txt`.

**Al instalar** aceptas los términos de [`EULA.txt`](EULA.txt), que resumen todo esto en español e inglés.
