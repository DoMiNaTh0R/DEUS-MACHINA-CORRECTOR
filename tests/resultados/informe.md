# Evaluación del corrector

## texto_con_errores.txt

Sin .csv: 1425 marcas (ver texto_con_errores.corregido.txt).

## 2texto_con_errores_40000_palabras.txt

| Tipo de error | Errores | Detectados | 1.ª sugerencia correcta | Alguna sugerencia correcta |
|---|---:|---:|---:|---:|
| ortografía (letras) | 1656 (+47 sin ubicar) | 1572 (95 %) | 1556 (94 %) | 1562 (94 %) |
| error de tecleo | 1629 (+56 sin ubicar) | 1554 (95 %) | 1489 (91 %) | 1537 (94 %) |
| concordancia género/número | 927 (+16 sin ubicar) | 810 (87 %) | 748 (81 %) | 753 (81 %) |
| tilde incorrecta | 913 (+23 sin ubicar) | 841 (92 %) | 837 (92 %) | 838 (92 %) |
| palabra repetida | 757 (+23 sin ubicar) | 753 (99 %) | 620 (82 %) | 620 (82 %) |
| tilde omitida | 703 (+27 sin ubicar) | 640 (91 %) | 628 (89 %) | 630 (90 %) |
| mayúsculas | 493 (+6 sin ubicar) | 419 (85 %) | 388 (79 %) | 412 (84 %) |
| palabras pegadas | 297 (+29 sin ubicar) | 272 (92 %) | 185 (62 %) | 198 (67 %) |
| coma sobrante | 268 (+48 sin ubicar) | 102 (38 %) | 51 (19 %) | 51 (19 %) |
| coma omitida | 230 (+33 sin ubicar) | 147 (64 %) | 75 (33 %) | 75 (33 %) |
| doble espacio | 235 (+4 sin ubicar) | 232 (99 %) | 228 (97 %) | 228 (97 %) |
| lenguaje de chat | 222 (+4 sin ubicar) | 219 (99 %) | 203 (91 %) | 205 (92 %) |
| homófono/confusión | 207 (+15 sin ubicar) | 194 (94 %) | 193 (93 %) | 193 (93 %) |
| palabra partida | 203 | 197 (97 %) | 142 (70 %) | 142 (70 %) |
| punto final omitido | 135 | 118 (87 %) | 83 (61 %) | 83 (61 %) |
| concordancia verbal | 110 (+5 sin ubicar) | 50 (45 %) | 45 (41 %) | 45 (41 %) |
| minúscula tras punto | 98 (+1 sin ubicar) | 96 (98 %) | 78 (80 %) | 78 (80 %) |
| minúscula inicial | 69 | 26 (38 %) | 15 (22 %) | 15 (22 %) |
| punto sin espacio | 64 (+1 sin ubicar) | 64 (100 %) | 57 (89 %) | 57 (89 %) |
| espacio antes de coma | 62 | 62 (100 %) | 62 (100 %) | 62 (100 %) |
| deber de + infinitivo | 39 (+18 sin ubicar) | 38 (97 %) | 38 (97 %) | 38 (97 %) |
| dequeísmo | 29 (+27 sin ubicar) | 29 (100 %) | 29 (100 %) | 29 (100 %) |
| coma sin espacio | 39 | 39 (100 %) | 36 (92 %) | 36 (92 %) |
| signo de apertura omitido | 0 (+27 sin ubicar) | — | — | — |
| puntuación duplicada | 25 | 25 (100 %) | 25 (100 %) | 25 (100 %) |
| queísmo | 4 (+12 sin ubicar) | 4 (100 %) | 4 (100 %) | 4 (100 %) |
| signo de cierre omitido | 0 (+15 sin ubicar) | — | — | — |
| conjugación incorrecta | 14 | 5 (36 %) | 5 (36 %) | 5 (36 %) |
| locución incorrecta | 4 (+9 sin ubicar) | 4 (100 %) | 2 (50 %) | 2 (50 %) |
| por qué / porque | 10 (+1 sin ubicar) | 8 (80 %) | 8 (80 %) | 8 (80 %) |
| a ver / haber | 6 (+2 sin ubicar) | 4 (67 %) | 3 (50 %) | 3 (50 %) |
| **Total** | **9448** | **8524 (90 %)** | **7833 (83 %)** | **7934 (84 %)** |

Marcas del corrector: 8606; sin error anotado debajo: 306.

## 3texto_con_errores_70k.txt

| Tipo de error | Errores | Detectados | 1.ª sugerencia correcta | Alguna sugerencia correcta |
|---|---:|---:|---:|---:|
| gramática: concordancia de género | 814 | 746 (92 %) | 741 (91 %) | 741 (91 %) |
| ortografía: confusión c/s/z | 800 | 795 (99 %) | 790 (99 %) | 795 (99 %) |
| error tipográfico: letras invertidas | 782 | 771 (99 %) | 753 (96 %) | 767 (98 %) |
| gramática: concordancia de número | 771 | 675 (88 %) | 675 (88 %) | 675 (88 %) |
| error tipográfico: letra duplicada | 770 | 767 (100 %) | 763 (99 %) | 765 (99 %) |
| error tipográfico: letra omitida | 682 | 628 (92 %) | 553 (81 %) | 606 (89 %) |
| error tipográfico: tecla contigua | 557 | 545 (98 %) | 529 (95 %) | 542 (97 %) |
| ortografía: confusión b/v | 487 | 485 (100 %) | 482 (99 %) | 483 (99 %) |
| ortografía: h añadida | 471 | 471 (100 %) | 468 (99 %) | 471 (100 %) |
| ortografía: confusión r/rr | 463 | 459 (99 %) | 450 (97 %) | 451 (97 %) |
| ortografía: c escrita como k | 444 | 441 (99 %) | 440 (99 %) | 440 (99 %) |
| mayúsculas/minúsculas: mayúscula indebida | 430 | 285 (66 %) | 268 (62 %) | 283 (66 %) |
| mayúsculas/minúsculas: mayúscula omitida al inicio de oración | 354 | 331 (94 %) | 331 (94 %) | 331 (94 %) |
| puntuación: punto final omitido | 352 | 218 (62 %) | 215 (61 %) | 215 (61 %) |
| acentuación: tilde de más | 296 | 289 (98 %) | 287 (97 %) | 288 (97 %) |
| acentuación: tilde omitida en palabra aguda | 284 | 264 (93 %) | 263 (93 %) | 263 (93 %) |
| ortografía: confusión s/x | 283 | 283 (100 %) | 283 (100 %) | 283 (100 %) |
| informal (estilo SMS): abreviatura estilo SMS | 266 | 250 (94 %) | 236 (89 %) | 236 (89 %) |
| puntuación: coma omitida | 220 | 59 (27 %) | 55 (25 %) | 55 (25 %) |
| segmentación de palabras: palabras pegadas | 216 | 210 (97 %) | 210 (97 %) | 210 (97 %) |
| redacción: palabra repetida | 177 | 175 (99 %) | 152 (86 %) | 152 (86 %) |
| acentuación: tilde diacrítica indebida | 151 | 143 (95 %) | 143 (95 %) | 143 (95 %) |
| ortografía: n en lugar de m antes de b/p | 136 | 136 (100 %) | 136 (100 %) | 136 (100 %) |
| acentuación: tilde omitida en palabra llana | 135 | 134 (99 %) | 134 (99 %) | 134 (99 %) |
| acentuación: tilde diacrítica omitida | 122 | 109 (89 %) | 109 (89 %) | 109 (89 %) |
| ortografía: qu escrito como k | 114 | 114 (100 %) | 114 (100 %) | 114 (100 %) |
| acentuación: tilde omitida en palabra esdrújula | 110 | 110 (100 %) | 110 (100 %) | 110 (100 %) |
| ortografía: confusión ll/y | 98 | 96 (98 %) | 96 (98 %) | 96 (98 %) |
| puntuación: coma innecesaria (antes de "que") | 89 | 89 (100 %) | 89 (100 %) | 89 (100 %) |
| mayúsculas/minúsculas: palabra en mayúsculas sostenidas | 84 | 82 (98 %) | 82 (98 %) | 82 (98 %) |
| puntuación: signo de apertura omitido (¿) | 82 | 70 (85 %) | 65 (79 %) | 65 (79 %) |
| gramática: dequeísmo ("de que" innecesario) | 75 | 72 (96 %) | 72 (96 %) | 72 (96 %) |
| ortografía: ñ sustituida | 73 | 73 (100 %) | 73 (100 %) | 73 (100 %) |
| puntuación: signo de apertura omitido (¡) | 62 | 55 (89 %) | 51 (82 %) | 51 (82 %) |
| ortografía: h omitida | 60 | 58 (97 %) | 56 (93 %) | 58 (97 %) |
| segmentación de palabras: palabra separada indebidamente | 60 | 52 (87 %) | 52 (87 %) | 52 (87 %) |
| redacción: palabra omitida ("la") | 53 | 4 (8 %) | 0 (0 %) | 0 (0 %) |
| puntuación: signo de cierre omitido (?) | 48 | 26 (54 %) | 0 (0 %) | 0 (0 %) |
| ortografía: confusión g/j | 47 | 47 (100 %) | 47 (100 %) | 47 (100 %) |
| mayúsculas/minúsculas: nombre propio en minúscula | 46 | 43 (93 %) | 43 (93 %) | 43 (93 %) |
| puntuación: falta espacio después de la coma | 42 | 42 (100 %) | 42 (100 %) | 42 (100 %) |
| redacción: palabra omitida ("de") | 38 | 12 (32 %) | 8 (21 %) | 8 (21 %) |
| puntuación: signo de cierre omitido (!) | 33 | 24 (73 %) | 0 (0 %) | 0 (0 %) |
| puntuación: espacio antes de la coma | 31 | 31 (100 %) | 31 (100 %) | 31 (100 %) |
| redacción: palabra omitida ("el") | 31 | 2 (6 %) | 0 (0 %) | 0 (0 %) |
| acentuación: tilde mal ubicada | 30 | 29 (97 %) | 24 (80 %) | 27 (90 %) |
| redacción: palabra omitida ("a") | 24 | 13 (54 %) | 12 (50 %) | 12 (50 %) |
| léxico (homófonos y parónimos): confusión por qué / porque | 23 | 20 (87 %) | 20 (87 %) | 20 (87 %) |
| ortografía: ct escrita como t | 23 | 23 (100 %) | 21 (91 %) | 23 (100 %) |
| ortografía: gue/gui escrito sin u | 18 | 18 (100 %) | 18 (100 %) | 18 (100 %) |
| redacción: palabra omitida ("un") | 15 | 2 (13 %) | 0 (0 %) | 0 (0 %) |
| ortografía: confusión x/s | 13 | 13 (100 %) | 13 (100 %) | 13 (100 %) |
| redacción: palabra omitida ("que") | 13 | 3 (23 %) | 2 (15 %) | 2 (15 %) |
| redacción: palabra omitida ("una") | 12 | 2 (17 %) | 0 (0 %) | 0 (0 %) |
| léxico (homófonos y parónimos): confusión hasta / asta | 10 | 10 (100 %) | 10 (100 %) | 10 (100 %) |
| léxico (homófonos y parónimos): confusión hora / ora | 10 | 10 (100 %) | 10 (100 %) | 10 (100 %) |
| léxico (homófonos y parónimos): confusión a ver / haber | 8 | 8 (100 %) | 6 (75 %) | 6 (75 %) |
| gramática: conjugación verbal incorrecta | 6 | 6 (100 %) | 6 (100 %) | 6 (100 %) |
| gramática: "haber" impersonal conjugado en plural | 6 | 6 (100 %) | 6 (100 %) | 6 (100 %) |
| léxico (homófonos y parónimos): confusión hay / ay | 5 | 5 (100 %) | 2 (40 %) | 2 (40 %) |
| ortografía: m en lugar de n antes de v | 4 | 4 (100 %) | 4 (100 %) | 4 (100 %) |
| léxico (homófonos y parónimos): confusión grabar / gravar | 3 | 3 (100 %) | 3 (100 %) | 3 (100 %) |
| léxico (homófonos y parónimos): confusión hay / ahí | 3 | 3 (100 %) | 3 (100 %) | 3 (100 %) |
| ortografía: confusión ción/sión | 3 | 3 (100 %) | 3 (100 %) | 3 (100 %) |
| ortografía: cc escrita como c | 3 | 3 (100 %) | 3 (100 %) | 3 (100 %) |
| léxico (homófonos y parónimos): confusión tuvo / tubo | 2 | 2 (100 %) | 2 (100 %) | 2 (100 %) |
| léxico (homófonos y parónimos): confusión vez / ves | 2 | 2 (100 %) | 2 (100 %) | 2 (100 %) |
| léxico (homófonos y parónimos): confusión hacia / asia | 2 | 2 (100 %) | 1 (50 %) | 1 (50 %) |
| gramática: locución incorrecta | 1 | 1 (100 %) | 1 (100 %) | 1 (100 %) |
| gramática: artículo incorrecto ante sustantivo con a tónica | 1 | 1 (100 %) | 1 (100 %) | 1 (100 %) |
| gramática: redundancia / comparativo doble | 1 | 1 (100 %) | 1 (100 %) | 1 (100 %) |
| léxico (homófonos y parónimos): confusión hola / ola | 1 | 1 (100 %) | 1 (100 %) | 1 (100 %) |
| léxico (homófonos y parónimos): confusión tubo / tuvo | 1 | 0 (0 %) | 0 (0 %) | 0 (0 %) |
| léxico (homófonos y parónimos): confusión taza / tasa | 1 | 1 (100 %) | 1 (100 %) | 1 (100 %) |
| gramática: queísmo (falta "de" ante "que") | 1 | 1 (100 %) | 1 (100 %) | 1 (100 %) |
| léxico (homófonos y parónimos): confusión vaca / baca | 1 | 1 (100 %) | 1 (100 %) | 1 (100 %) |
| léxico (homófonos y parónimos): confusión valla / vaya | 1 | 0 (0 %) | 0 (0 %) | 0 (0 %) |
| **Total** | **11986** | **10968 (92 %)** | **10675 (89 %)** | **10790 (90 %)** |

Marcas del corrector: 11799; sin error anotado debajo: 824.

### Falsas alarmas en 3texto_con_errores_70k.txt ya corregido

1129 marcas en 70146 palabras (16.1 por mil).

| Regla | Marcas |
|---|---:|
| estilo/ESTILO_REPETICION_CERCANA | 1094 |
| contexto/CTX_COMA_CONJUNCION | 18 |
| contexto/CTX_CONCORDANCIA_ADJETIVO | 10 |
| languagetool/COMMA_SINO2 | 5 |
| contexto/CTX_PRECIO_CARO | 2 |

