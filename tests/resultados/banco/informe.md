# Qué tan bien corrige la app: informe de la versión 1.3.0

24 de diciembre de 2026 · Se mide con `tools\medir_banco.py`; las tablas salen de `tools\informe_banco.py`.

## En corto

Con 6,591 faltas puestas a propósito en oraciones reales y 5,559 textos bien escritos (147,555 palabras) que
no se usaron para ajustar nada:

| Medida | Hunspell solo | LanguageTool solo | Versión 1.2.0 | **Versión 1.3.0** |
|---|---:|---:|---:|---:|
| Faltas que encuentra | 43.3 % | 72.7 % | 78.4 % | 88.0 % |
| La 1.ª sugerencia es la correcta | 32.7 % | 64.3 % | 71.5 % | 86.0 % |
| Alguna sugerencia es la correcta | 37.5 % | 70.1 % | 75.8 % | 87.2 % |
| Oraciones que quedan sin ninguna falta | 17.9 % | 47.6 % | 49.7 % | 75.8 % |
| Avisos de más por mil palabras correctas | 45.47 | 20.77 | 24.72 | 5.69 |
| Textos correctos con algún aviso | 37.7 % | 25.7 % | 28.6 % | 11.8 % |
| Precisión al detectar | 18.3 % | 44.4 % | 41.9 % | 76.5 % |
| F1 al detectar | 25.7 % | 55.1 % | 54.6 % | 81.9 % |
| F0.5 al detectar | 20.7 % | 48.2 % | 46.2 % | 78.6 % |
| Precisión al corregir | 13.8 % | 39.3 % | 38.2 % | 74.8 % |
| F1 al corregir | 19.4 % | 48.8 % | 49.8 % | 80.0 % |
| F0.5 al corregir | 15.6 % | 42.6 % | 42.1 % | 76.8 % |

- De cada 100 faltas encuentra 88 (antes 78) y 86 quedan bien con la primera sugerencia (antes 71).
- En texto bien escrito marca 5.7 cosas por cada mil palabras (antes 24.7). Revisé a mano 100 de esas marcas: 34 eran
  faltas de verdad que ya traía el texto. Si la proporción se mantiene, lo que de veras sobra ronda las 3.8 por mil.
- Lo que casi no ve: una palabra que falta (6 %), una coma de enumeración sin pistas (25 %) y una palabra que existe
  tecleada en lugar de otra (28 %). Eso pide entender el significado, y las reglas no lo entienden.
- En redacciones reales de estudiantes la mejora es mucho menor que en el banco: ver «Textos con faltas de verdad».

## Cómo se midió

| Parte | Para qué | Textos correctos | Palabras | Faltas fabricadas | Textos reales con faltas |
|---|---|---:|---:|---:|---:|
| desarrollo | se mira y sirve para ajustar | 5,495 | 148,295 | 6,604 | 290 |
| desarrollo2 | segunda muestra, para no ajustar de más a la primera | 4,841 | 73,400 | 6,564 | 86 |
| **prueba** | apartada: solo se mide al cerrar una versión | 5,559 | 147,555 | 6,591 | 288 |

- **Ninguna parte comparte documentos con otra.** Son noticias (AnCora y GSD), novelas de dominio público, Wikipedia,
  frases cotidianas (Tatoeba) y frases escritas a mano con palabras de México.
- **Las faltas las mete un programa** en oraciones reales: una por oración, de 52 tipos, hasta 130 de cada uno. La
  respuesta correcta es la oración original (o cualquiera de sus variantes válidas).
- **De la mitad apartada solo se ven totales.** El medidor no imprime ni guarda ejemplos de ella. Se midió tres veces:
  con la primera versión cerrada (87.2 % y 5.68 por mil), tras las reglas de uso diario (88.0 % y 5.69) y con el código
  que se publica (88.0 % y 5.69). Las tablas son de la última.
- *Encuentra*: hay una marca encima de la falta. *Bien a la primera*: aplicar la primera sugerencia deja la oración
  como debe. *Sin ninguna falta*: se aplican todas las primeras sugerencias y la oración queda igual a la correcta.
  *Aviso de más*: marca de error en texto correcto. Los consejos de estilo se cuentan aparte (5.0 por mil).
- Hunspell y LanguageTool solos se midieron sin las reglas ni los filtros de la app.

## Resultados en la mitad apartada

### Avisos de más por mil palabras, según el texto

| Texto correcto | Palabras | Hunspell solo | LanguageTool solo | Versión 1.2.0 | **Versión 1.3.0** |
|---|---:|---:|---:|---:|---:|
| prensa | 38,311 | 39.68 | 21.46 | 24.72 | 5.82 |
| frases cotidianas | 25,027 | 28.09 | 7.87 | 9.39 | 4.79 |
| Wikipedia | 60,524 | 65.81 | 25.87 | 32.09 | 4.73 |
| novela | 23,042 | 21.27 | 20.48 | 22.26 | 9.03 |
| escritas a mano | 651 | 19.97 | 12.29 | 15.36 | 4.61 |
| total | 147,555 | 45.47 | 20.77 | 24.72 | 5.69 |

### Por categoría

| | Faltas | Detectaba | Detecta | 1.ª bien antes | 1.ª bien ahora |
|---|---:|---:|---:|---:|---:|
| Ortografía | 2080 | 100 % | 98 % | 89 % | 96 % |
| Puntuación | 1275 | 71 % | 81 % | 70 % | 81 % |
| Sintaxis | 780 | 53 % | 77 % | 50 % | 74 % |
| Acentuación | 650 | 87 % | 92 % | 87 % | 91 % |
| Concordancia | 573 | 59 % | 82 % | 47 % | 79 % |
| Contexto | 520 | 66 % | 77 % | 60 % | 72 % |
| Mayúsculas | 390 | 85 % | 90 % | 82 % | 89 % |
| Verbos | 323 | 59 % | 95 % | 33 % | 94 % |

En Ortografía detecta 2 puntos menos que la 1.2.0 a cambio de no marcar nombres propios ni palabras extranjeras: era de
donde venían casi todos los avisos falsos. Aun así, la palabra queda bien a la primera más veces (96 % frente a 89 %).

### Por dificultad

| | Faltas | Detectaba | Detecta | 1.ª bien antes | 1.ª bien ahora |
|---|---:|---:|---:|---:|---:|
| fácil | 2600 | 100 % | 99 % | 95 % | 98 % |
| media | 2143 | 88 % | 92 % | 77 % | 90 % |
| difícil | 1458 | 44 % | 76 % | 40 % | 74 % |
| muy difícil | 390 | 11 % | 34 % | 7 % | 29 % |

### Por tipo de falta

| | Faltas | Detectaba | Detecta | 1.ª bien antes | 1.ª bien ahora |
|---|---:|---:|---:|---:|---:|
| letra omitida | 130 | 99 % | 98 % | 50 % | 86 % |
| letra repetida | 130 | 100 % | 100 % | 100 % | 100 % |
| letras invertidas | 130 | 99 % | 99 % | 89 % | 98 % |
| tecla vecina | 130 | 100 % | 99 % | 87 % | 96 % |
| b v | 130 | 100 % | 99 % | 99 % | 99 % |
| s c z | 130 | 100 % | 100 % | 100 % | 99 % |
| h muda | 130 | 100 % | 100 % | 100 % | 99 % |
| ll y | 130 | 100 % | 100 % | 99 % | 99 % |
| g j | 130 | 100 % | 99 % | 100 % | 99 % |
| x s cc | 130 | 100 % | 100 % | 100 % | 99 % |
| m n r | 130 | 100 % | 100 % | 96 % | 100 % |
| qu k | 130 | 100 % | 99 % | 86 % | 96 % |
| nombre con errata | 130 | 98 % | 87 % | 79 % | 87 % |
| errata inicial | 130 | 99 % | 92 % | 65 % | 82 % |
| nombre sin tilde | 130 | 100 % | 100 % | 100 % | 100 % |
| pegadas | 130 | 100 % | 98 % | 86 % | 93 % |
| separadas | 130 | 97 % | 98 % | 95 % | 95 % |
| tilde omitida | 130 | 100 % | 100 % | 99 % | 99 % |
| tilde de mas | 130 | 100 % | 100 % | 99 % | 98 % |
| tilde omitida palabra real | 130 | 68 % | 80 % | 68 % | 80 % |
| tilde de mas palabra real | 130 | 69 % | 81 % | 67 % | 78 % |
| homofonos | 130 | 66 % | 86 % | 65 % | 82 % |
| porque por que | 130 | 87 % | 98 % | 72 % | 95 % |
| sino si no | 130 | 92 % | 96 % | 90 % | 96 % |
| tecleo palabra real | 130 | 18 % | 28 % | 12 % | 17 % |
| concordancia determinante | 130 | 95 % | 97 % | 76 % | 92 % |
| concordancia adjetivo | 130 | 68 % | 75 % | 43 % | 72 % |
| concordancia sujeto cerca | 130 | 66 % | 88 % | 62 % | 85 % |
| concordancia sujeto lejos | 130 | 13 % | 69 % | 8 % | 68 % |
| conjugacion | 130 | 91 % | 95 % | 34 % | 95 % |
| modo verbal | 130 | 8 % | 92 % | 0 % | 90 % |
| preposicion | 130 | 5 % | 78 % | 0 % | 71 % |
| falta preposicion | 130 | 71 % | 98 % | 71 % | 98 % |
| queismo | 130 | 73 % | 92 % | 73 % | 92 % |
| dequeismo | 130 | 70 % | 93 % | 61 % | 89 % |
| palabra omitida | 130 | 3 % | 6 % | 0 % | 4 % |
| palabra repetida | 130 | 98 % | 97 % | 93 % | 93 % |
| coma antes de pero | 130 | 82 % | 78 % | 82 % | 78 % |
| coma tras conector | 130 | 88 % | 86 % | 88 % | 86 % |
| coma sujeto verbo | 130 | 26 % | 62 % | 18 % | 61 % |
| coma enumeracion | 130 | 2 % | 25 % | 0 % | 24 % |
| signo apertura | 130 | 99 % | 99 % | 99 % | 99 % |
| signo cierre | 130 | 100 % | 100 % | 100 % | 100 % |
| espacio antes de coma | 130 | 100 % | 100 % | 100 % | 100 % |
| falta espacio | 130 | 100 % | 100 % | 100 % | 100 % |
| espacio doble | 130 | 100 % | 100 % | 100 % | 100 % |
| minuscula inicial | 130 | 100 % | 100 % | 99 % | 99 % |
| nombre en minuscula | 130 | 100 % | 98 % | 93 % | 96 % |
| mayuscula de mas | 130 | 55 % | 73 % | 54 % | 72 % |
| coma vocativo | 105 | 2 % | 58 % | 2 % | 58 % |
| haber impersonal | 63 | 100 % | 100 % | 100 % | 100 % |
| concordancia atributo | 53 | 42 % | 74 % | 40 % | 74 % |

### Textos con faltas de verdad

| Textos reales | Cambios que hizo la persona | Marcaba | Marca | Precisión antes | Precisión ahora |
|---|---:|---:|---:|---:|---:|
| herencia | 2868 | 22 % | 24 % | 45 % | 57 % |
| aprendiz avanzado | 3659 | 12 % | 13 % | 37 % | 45 % |
| wikipedia | 58 | 16 % | 14 % | 5 % | 15 % |

Son redacciones del corpus COWS-L2H (Universidad de California en Davis) corregidas por profesores: «herencia» son
hispanohablantes criados en Estados Unidos y «aprendiz avanzado», estudiantes de español. Los profesores también cambian
palabras, reordenan y reescriben, y casi nada de eso lo puede proponer un corrector: por eso la app hace solo una cuarta
parte de sus cambios. Lo que más mejora aquí es la precisión. En los textos de herencia, 57 de cada 100 cambios que
propone son justo los del profesor (antes 45), y 79 de cada 100 marcas caen en algo que el profesor también tocó (antes
67). La fila de Wikipedia son ediciones que arreglan una sola errata; con 58 casos dice poco.

### Tus textos de prueba

| Texto | Errores | 1.1.1 | 1.2.0 | 1.3.0 |
|---|---:|---:|---:|---:|
| `2texto_con_errores_40000_palabras` · detectados | 9,448 | 80 % | 89 % | **90 %** |
| `2texto_con_errores_40000_palabras` · bien a la primera | 9,448 | 65 % | 79 % | **83 %** |
| `3texto_con_errores_70k` · detectados | 11,986 | 75 % | 87 % | **92 %** |
| `3texto_con_errores_70k` · bien a la primera | 11,986 | 66 % | 81 % | **89 %** |

Estos textos sí se usaron para ajustar la 1.2.0, así que valen como control, no como nota.

## Cada motor por separado y combinado

| | Encuentra | Bien a la primera | Sin ninguna falta | Avisos de más por mil | Precisión al detectar | F1 al detectar | F0.5 al detectar | F0.5 al corregir |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hunspell filtrado | 40.7 % | 37.3 % | 35.6 % | 2.44 | 79.4 % | 53.8 % | 66.7 % | 61.2 % |
| LanguageTool sin filtrar | 72.7 % | 63.6 % | 47.4 % | 20.40 | 44.8 % | 55.4 % | 48.5 % | 42.5 % |
| Reglas propias | 35.4 % | 34.7 % | 32.6 % | 1.95 | 77.4 % | 48.6 % | 62.6 % | 61.3 % |
| Hunspell + reglas propias | 72.1 % | 69.9 % | 63.2 % | 4.37 | 77.6 % | 74.8 % | 76.5 % | 74.2 % |
| LanguageTool + Hunspell, filtrados | 70.1 % | 66.7 % | 61.3 % | 4.22 | 78.8 % | 74.2 % | 76.9 % | 73.1 % |
| LanguageTool sin filtrar + reglas propias | 88.5 % | 81.5 % | 58.4 % | 21.72 | 47.7 % | 62.0 % | 52.6 % | 48.4 % |
| La app sin LanguageTool | 81.6 % | 77.8 % | 70.1 % | 4.67 | 78.7 % | 80.1 % | 79.3 % | 75.6 % |
| La app, dando prioridad a LanguageTool | 87.0 % | 83.4 % | 73.8 % | 5.65 | 76.7 % | 81.5 % | 78.6 % | 75.2 % |
| La app, con todo lo de Hunspell | 88.1 % | 86.1 % | 75.4 % | 6.21 | 75.3 % | 81.2 % | 77.5 % | 75.7 % |
| **La app** | 88.0 % | 86.0 % | 75.8 % | 5.69 | 76.5 % | 81.9 % | 78.6 % | 76.8 % |

- **Las reglas propias son lo que más aporta**: sin ellas (LanguageTool + Hunspell) la detección baja de 88 a 70 %.
- **LanguageTool se queda**: sin él baja a 82 % y hay 6 oraciones menos de cada 100 sin faltas.
- **Hunspell se queda, filtrado**: tal cual marca 45 cosas de más por mil palabras; con el filtro, 2.4.
- **Si dos motores marcan lo mismo, ganan las reglas propias**: con LanguageTool primero quedan perfectas 74 oraciones de
  cada 100 en lugar de 76.
- Volver a mostrar todo lo que ve Hunspell sube la detección 0.1 puntos y los avisos falsos un 9 %: no compensa.

## Qué cambió y cuánto aportó

Medido en la mitad de desarrollo (la que se usa para ajustar, por eso da más que la apartada):

| Paso | Avisos de más por mil | Encuentra | Bien a la primera | Oración perfecta |
|---|---:|---:|---:|---:|
| 1.2.0 | 26.58 | 79.1 % | 71.7 % | 48.4 % |
| Filtro de Hunspell y orden de las sugerencias (`filtro.py`) | 9.55 | 78.1 % | 73.7 % | 62.1 % |
| Filtro de LanguageTool y palabras que faltaban (`filtro_lt.py`, `palabras_extra.py`) | 5.10 | 77.9 % | 73.6 % | 67.1 % |
| Lo que pide cada verbo (`regimen.py`) | 4.94 | 82.1 % | 78.4 % | 71.6 % |
| Palabras que suenan igual (`suenan_igual.py`) | 4.92 | 83.1 % | 79.3 % | 72.5 % |
| Concordancia dentro del grupo y con el sujeto (`sintagma.py`, `concordancia.py`) | 4.98 | 85.5 % | 82.5 % | 75.0 % |
| Comas, mayúsculas y tildes por su papel en la oración (`comas.py`, `tildes.py`) | 5.06 | 89.5 % | 86.8 % | 78.7 % |
| Segunda lectura con lo demás corregido y uso diario (`cotidianas.py`) | 5.13 | 91.3 % | 89.1 % | 80.7 % |
| Enumeraciones y palabras que faltan (`listas.py`, `omitidas.py`) | 4.84 | 92.2 % | 90.6 % | 82.5 % |
| Nombres propios en minúscula (`nombres_propios.py`) y arreglos finales = **1.3.0** | 4.81 | 92.2 % | 90.6 % | 82.4 % |

En la segunda muestra de desarrollo, que no se usó hasta tener casi todas las reglas: 91.1 %, 89.8 % y 81.4 %, con 6.77
avisos por mil (tiene más novela). Los pares mínimos («tubo que irse» / «el tubo se rompió») pasan de 33 a 45 bien
corregidos de 53, y de 78 a 79 intactos de 80.

### Qué se probó y no se quedó

- Dar más peso a las tildes al ordenar sugerencias: 19 casos peor. Se quitó.
- Apagar la regla de concordancia de LanguageTool que más se equivoca: se perdían 7 aciertos, así que se amplió la propia.
- Ocultar la regla «ha/a» de LanguageTool: se perdían faltas. Ahora se convierte en la marca de ortografía que tocaba.
- Primera versión de «mayúscula de más»: 27 avisos falsos. Se redujo a los casos claros.
- Primeras reglas de palabras que faltan: 14 avisos falsos. Se apretaron hasta dejar los que no fallan.
- Mandar seis trozos a la vez a LanguageTool en lugar de cuatro: solo un 3 % más rápido y pide más memoria.
- «En realidad», «sin duda» y «mientras tanto» sin coma eran errores; ahora son consejos, porque la coma es optativa.

## Velocidad, memoria y entradas raras

En un Intel i5‑10400F, con LanguageTool recién arrancado y cada versión con su propio léxico:

| Texto | Medida | 1.2.0 | 1.3.0 |
|---|---|---:|---:|
| 70,013 palabras, 11,986 faltas | primera marca | 1.4 s | **0.4 s** |
| | primera marca de gramática | 6.6 s | **2.4 s** |
| | todo | de 39 a 58 s, según los cortes | **24.4 s** |
| | todo, la segunda vez | 33.1 s | **15.1 s** |
| El mismo, ya corregido | todo | **8.8 s** | 9.7 s |
| | todo, la segunda vez | **6.7 s** | 7.9 s |
| 11,146 palabras con muchas faltas | todo | **2.5 s**, o 21 s si había un corte | 3.9 s, sin cortes |
| | todo, la segunda vez | **1.0 s** | 2.1 s |
| 322 palabras | todo | 0.7 s | 0.7 s |

- **Dónde se nota:** en textos largos llenos de faltas. Con pocas faltas las dos versiones tardan casi lo mismo.
- **De dónde sale la mejora:** la 1.2.0 abría una conexión nueva con LanguageTool para cada trozo. Cuando la respuesta
  pasaba de 64 KB (un trozo con muchas faltas), a veces el final no llegaba y la app se quedaba 19 segundos esperando.
  Con conexiones que se quedan abiertas no hubo ni un corte en 886 peticiones; antes se
  cortaban entre 1 y 5 de cada 100.
- La parte propia es más lenta que antes porque hace mucho más (con el texto lleno de faltas, 24 s frente a 5), pero
  corre a la vez que LanguageTool y las marcas van saliendo desde el principio.
- Memoria del corrector sin contar Java: de 60–65 MB a 95–104 MB con ese texto.
- Unas 45 entradas raras (vacío, emojis, una palabra de 20 mil letras, 50 mil espacios, texto en otros idiomas,
  40 mil signos seguidos…): ninguna rompe la app. La más lenta, los 40 mil signos, tarda 38 s.
- El tiempo crece en proporción al texto; antes, una palabra gigantesca lo disparaba. `tests\test_robustez.py` lo vigila.

## Lo que no puede hacer

- **No entiende el significado.** «Me gusta el quedo de cabra» o una palabra que falta sin dejar hueco gramatical pasan
  sin aviso. Haría falta un modelo de lenguaje; los hay libres que corren sin internet, pero pesan
  entre medio y varios gigabytes.
- **Un nombre propio mal escrito** se marca menos que antes (87 % frente a 98 %), a cambio de no marcar los buenos.
- **Las comas optativas** no se piden: donde la norma deja elegir, calla o da un consejo.
- Está ajustado al español de México; en otras variantes funciona, pero no se midió.

## Del plan que propuso la otra IA

| Propuesta | ¿Se hizo? | Por qué |
|---|---|---|
| Banco con respuestas conocidas y pruebas negativas | Sí | Sin texto correcto no se ven las falsas alarmas, y ahí estaba el mayor problema |
| Separar los datos de ajuste de los de evaluación | Sí | Tres partes sin documentos en común |
| Precisión, detección, F1 y F0.5, por categoría y por motor | Sí | Están en este informe |
| Medir cada motor solo y combinado antes de quitar nada | Sí | No se quitó ninguno: los tres aportan |
| Pares mínimos, entradas raras, velocidad y memoria | Sí | |
| Guardar el original y registrar los cambios | Sí | `respaldos\v1.2.0\` y la tabla de pasos |
| No convertir estilo en error | Sí | Lo opinable sale como consejo, aparte |
| Miles de oraciones escritas por una IA | No | Repiten sus propias manías y no se parecen a lo que la gente escribe; se usó texto real |
| Usar la GPU | No | Ningún motor de la app la usa |
| Perseguir con reglas los errores de significado | No | Se miden para saber el límite, pero arreglarlos con reglas da más falsas alarmas que aciertos |
| Diez documentos de entrega | No | Este informe, el banco y la herramienta dicen lo mismo |

## Línea del tiempo

| Versión | Fecha | Qué trajo | Cómo iba |
|---|---|---|---|
| 1.0 | 24 de septiembre de 2026 | LanguageTool 6.6, Hunspell y revisión de estilo | ≈ 73 % de faltas encontradas y 22 avisos de más por mil (reconstruido hoy con LanguageTool 6.8 y Hunspell). De los 25 errores de tu primer texto, LanguageTool veía 2 o 3 |
| 1.1.0 | 6 de octubre | LanguageTool 6.8, Java 25, primeras reglas de contexto, perfiles de palabras ignoradas | Las reglas propias empiezan a ver lo que depende del contexto |
| 1.1.1 | 9 de octubre | Arreglo de la tarjeta que se cerraba sola | Los 43 errores de tus dos primeros textos, todos; los dos textos grandes, 80 % y 75 % |
| 1.2.0 | 13 de noviembre | Léxico y concordancia, sin ventanas molestas al abrir, firma automática, instalador, actualizador de Hunspell | 78 % de faltas, 24.7 avisos por mil; tus textos grandes, 89 % y 87 % |
| **1.3.0** | 24 de diciembre | Filtro de avisos falsos, doce módulos nuevos de reglas y filtros, segunda lectura, conexión con LanguageTool sin cortes, banco de pruebas y la tarjeta «Qué agrega esta app» | **88 % de faltas, 5.7 avisos por mil; tus textos grandes, 90 % y 92 %; sin pausas de 20 segundos en textos llenos de faltas** |

De la 1.1 no queda copia que se pueda medir con el banco nuevo; por eso solo aparecen las cifras de tus textos.

## Cómo repetirlo y cómo volver atrás

```bat
:: desarrollo
.venv\Scripts\python.exe tools\medir_banco.py
.venv\Scripts\python.exe tools\medir_banco.py --mitad desarrollo2
:: solo al cerrar una versión
.venv\Scripts\python.exe tools\medir_banco.py --mitad prueba --motores --nombre v1.3.0
.venv\Scripts\python.exe tools\medir_banco.py --version respaldos\v1.2.0
:: estas tablas
.venv\Scripts\python.exe tools\informe_banco.py
```

La semilla es fija: con los mismos textos sale el mismo banco. `respaldos\v1.2.0\` es la versión anterior completa; para
volver a ella basta copiar encima su carpeta `corrector\`, y la carpeta `lexico` de su `engines\`.
