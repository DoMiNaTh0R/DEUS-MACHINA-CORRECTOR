# De dónde salen los textos del banco

Estos archivos solo sirven para medir el corrector: no van en la app ni en el instalador. No están bajo la
AGPL del programa, sino bajo la licencia de cada fuente. Los baja `tools\descargar_corpus.py` y los prepara
`tools\banco_pruebas.py`, que los recorta en oraciones, los limpia y, en `errores_*`, les mete **una** falta
a propósito: no son los textos originales.

| En el banco | Fuente | Licencia |
|---|---|---|
| prensa | [UD Spanish AnCora](https://github.com/UniversalDependencies/UD_Spanish-AnCora) (Universitat de Barcelona) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| web | [UD Spanish GSD](https://github.com/UniversalDependencies/UD_Spanish-GSD) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Wikipedia (también en `reales_*`) | [Wikipedia en español](https://es.wikipedia.org/), sus autores | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| frases cotidianas | [Tatoeba](https://tatoeba.org/), sus colaboradores | [CC BY 2.0 FR](https://creativecommons.org/licenses/by/2.0/fr/) |
| herencia, aprendiz avanzado (`reales_*`) | [COWS-L2H](https://github.com/ucdaviscl/cowsl2h) (University of California, Davis) | [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| novela | [Project Gutenberg](https://www.gutenberg.org/), novelas de dominio público | dominio público |
| `correctas_mexico.tsv`, `pares_minimos.tsv` | escritas para este proyecto | AGPL v3 |

Lo que mezcla fuentes en un mismo archivo se comparte bajo **CC BY-SA 4.0**, la más exigente de todas; cada fila
dice de qué fuente viene. Algunas frases sueltas de `tests\frases\` coinciden con frases de Tatoeba (CC BY 2.0 FR).
