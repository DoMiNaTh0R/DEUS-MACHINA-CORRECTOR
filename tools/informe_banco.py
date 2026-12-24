"""
Pasa los resultados del banco de pruebas a las cifras que enseña la app y a las tablas del informe.

    .venv\\Scripts\\python.exe tools\\informe_banco.py                      imprime las tablas
    .venv\\Scripts\\python.exe tools\\informe_banco.py --guardar            además escribe assets\\medicion.json

Usa las mediciones de la mitad apartada (la que no sirvió para ajustar nada), que deja medir_banco.py en
tests\\resultados\\banco\\:

    --nueva      la versión actual      medir_banco.py --mitad prueba --motores --nombre v1.3.0
    --motores    LanguageTool y Hunspell solos, y la versión anterior
                                        medir_banco.py --mitad prueba --motores --version respaldos\\v1.2.0
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RESULTADOS = RAIZ / "tests" / "resultados" / "banco"
sys.path.insert(0, str(RAIZ))

QUIENES = {"hunspell": "Hunspell", "languagetool": "LanguageTool"}


def leer(nombre: str) -> dict:
    return json.loads((RESULTADOS / nombre).read_text(encoding="utf-8"))


def cifras(r: dict) -> dict:
    """Las medidas que se comparan, en porcentaje o por mil palabras."""
    e, c = r["errores"], r["correctos"]["total"]
    return {
        "detecta": 100 * e["detectados"] / e["n"],
        "primera_bien": 100 * e["primera"] / e["n"],
        "alguna_bien": 100 * e["alguna"] / e["n"],
        "impecable": 100 * e["limpios"] / e["n"],
        "avisos_de_mas": 1000 * c["errores"] / c["palabras"],
        "textos_tocados": 100 * c["tocados"] / c["textos"],
        "primera_de_halladas": 100 * e["primera"] / e["detectados"],
        "de_mas": e["de_mas"],
        **{f"{que}_{k}": 100 * r[que][k] for que in ("deteccion", "correccion") for k in ("precision", "recall", "f1", "f05")},
    }


def version_app() -> str:
    return re.search(r'APP_VERSION\s*=\s*"([^"]+)"', (RAIZ / "corrector" / "__init__.py").read_text(encoding="utf-8")).group(1)


def version_motores() -> dict:
    """Los motores de engines\\, que son los que usa medir_banco.py: se anotan junto a las cifras."""
    info = json.loads((RAIZ / "engines" / "motores.json").read_text(encoding="utf-8"))
    return {k: info[k]["version"] for k in ("languagetool", "hunspell")}


def medicion(nueva: dict, motores: dict) -> dict:
    app = nueva["app"]
    todas = {"app": cifras(app), **{k: cifras(motores[v]) for k, v in QUIENES.items()}}
    datos = {
        "fecha": datetime.date.today().isoformat(), "version": version_app(), **version_motores(),
        "faltas": app["errores"]["n"], "textos_correctos": app["correctos"]["total"]["textos"],
        "palabras_correctas": app["correctos"]["total"]["palabras"],
    }
    for medida in ("detecta", "primera_bien", "impecable", "avisos_de_mas", "primera_de_halladas"):
        datos[medida] = {k: round(todas[k][medida], 2) for k in ("hunspell", "languagetool", "app")}
    return datos


FILAS = (
    ("Faltas que encuentra", "detecta", " %"),
    ("La 1.ª sugerencia es la correcta", "primera_bien", " %"),
    ("Alguna sugerencia es la correcta", "alguna_bien", " %"),
    ("Oraciones que quedan sin ninguna falta", "impecable", " %"),
    ("Avisos de más por mil palabras correctas", "avisos_de_mas", ""),
    ("Textos correctos con algún aviso", "textos_tocados", " %"),
    ("Precisión al detectar", "deteccion_precision", " %"),
    ("F1 al detectar", "deteccion_f1", " %"),
    ("F0.5 al detectar", "deteccion_f05", " %"),
    ("Precisión al corregir", "correccion_precision", " %"),
    ("F1 al corregir", "correccion_f1", " %"),
    ("F0.5 al corregir", "correccion_f05", " %"),
)


def _num(v: float, sufijo: str, decimales: int = 1) -> str:
    return f"{v:.{decimales}f}{sufijo}"


def tabla_general(columnas: dict[str, dict]) -> str:
    filas = ["| Medida | " + " | ".join(columnas) + " |", "|---|" + "---:|" * len(columnas)]
    todas = {k: cifras(r) for k, r in columnas.items()}
    for titulo, clave, sufijo in FILAS:
        decimales = 2 if clave == "avisos_de_mas" else 1
        filas.append(f"| {titulo} | " + " | ".join(_num(todas[k][clave], sufijo, decimales) for k in columnas) + " |")
    return "\n".join(filas)


def tabla_grupos(vieja: dict, nueva: dict, que: str, minimo: int = 0) -> str:
    """Por categoría, dificultad o tipo de falta: detectadas y bien a la primera, antes y ahora."""
    filas = ["| | Faltas | Detectaba | Detecta | 1.ª bien antes | 1.ª bien ahora |", "|---|---:|---:|---:|---:|---:|"]
    orden = sorted(nueva[que], key=lambda k: -nueva[que][k]["n"]) if que != "dificultades" else list(nueva[que])
    for k in orden:
        a, b = vieja[que].get(k), nueva[que][k]
        if not a or b["n"] < minimo:
            continue
        filas.append(f"| {k.replace('_', ' ')} | {b['n']} | {100 * a['detectados'] / a['n']:.0f} % | "
                     f"{100 * b['detectados'] / b['n']:.0f} % | {100 * a['primera'] / a['n']:.0f} % | "
                     f"{100 * b['primera'] / b['n']:.0f} % |")
    return "\n".join(filas)


def tabla_fuentes(columnas: dict[str, dict]) -> str:
    filas = ["| Texto correcto | Palabras | " + " | ".join(columnas) + " |", "|---|---:|" + "---:|" * len(columnas)]
    ultima = list(columnas.values())[-1]
    for fuente, d in ultima["correctos"].items():
        filas.append(f"| {fuente} | {d['palabras']:,} | " + " | ".join(
            f"{1000 * r['correctos'][fuente]['errores'] / r['correctos'][fuente]['palabras']:.2f}" for r in columnas.values()) + " |")
    return "\n".join(filas)


def tabla_reales(vieja: dict, nueva: dict) -> str:
    """Textos de verdad con su corrección hecha por personas."""
    filas = ["| Textos reales | Cambios que hizo la persona | Marcaba | Marca | Precisión antes | Precisión ahora |",
             "|---|---:|---:|---:|---:|---:|"]
    for k, b in nueva["reales"].items():
        a = vieja["reales"][k]
        filas.append(f"| {k} | {b['pedidos']} | {100 * a['recall']:.0f} % | {100 * b['recall']:.0f} % | "
                     f"{100 * a['precision']:.0f} % | {100 * b['precision']:.0f} % |")
    return "\n".join(filas)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--nueva", default=f"v{version_app()}_prueba_motores.json")
    p.add_argument("--motores", default="v1.2.0_prueba_motores.json")
    p.add_argument("--guardar", action="store_true", help="escribe assets\\medicion.json")
    a = p.parse_args()
    nueva, motores = leer(a.nueva), leer(a.motores)
    columnas = {"Hunspell solo": motores["Hunspell"], "LanguageTool solo": motores["LanguageTool"],
                "Versión 1.2.0": motores["app"], "Ahora": nueva["app"]}
    print("## Cada motor, la versión anterior y la actual\n\n" + tabla_general(columnas))
    print("\n## Avisos de más por mil palabras, según el texto\n\n" + tabla_fuentes(columnas))
    for que, titulo in (("categorias", "Por categoría"), ("dificultades", "Por dificultad"), ("tipos", "Por tipo de falta")):
        print(f"\n## {titulo}\n\n" + tabla_grupos(motores["app"], nueva["app"], que))
    print("\n## Textos reales\n\n" + tabla_reales(motores["app"], nueva["app"]))
    if len(nueva) > 1:
        piezas = {k: nueva[k] for k in nueva}
        print("\n## Las piezas de la versión actual, solas y juntas\n\n" + tabla_general(piezas))
    if a.guardar:
        destino = RAIZ / "assets" / "medicion.json"
        destino.write_text(json.dumps(medicion(nueva, motores), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"\nEscrito: {destino}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
