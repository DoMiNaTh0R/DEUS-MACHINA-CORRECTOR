"""Estadísticas del texto: conteos, tiempos y legibilidad en español."""
from collections import Counter
from dataclasses import dataclass, field

from .texto import PALABRAS_VACIAS, RE_TOKEN, contar_silabas, dividir_oraciones

PALABRAS_POR_MINUTO_LECTURA = 200
PALABRAS_POR_MINUTO_HABLA = 150


@dataclass
class Estadisticas:
    caracteres: int = 0
    caracteres_sin_espacios: int = 0
    palabras: int = 0
    palabras_unicas: int = 0
    oraciones: int = 0
    parrafos: int = 0
    lineas: int = 0
    silabas: int = 0
    promedio_palabras_oracion: float = 0.0
    promedio_letras_palabra: float = 0.0
    oracion_mas_larga: int = 0
    lectura_seg: int = 0
    habla_seg: int = 0
    fernandez_huerta: float | None = None
    inflesz: float | None = None
    densidad_lexica: float = 0.0
    mas_usadas: list[tuple[str, int]] = field(default_factory=list)


def calcular(texto: str) -> Estadisticas:
    e = Estadisticas()
    if not texto:
        return e
    lineas = texto.split("\n")
    e.lineas = len(lineas)
    e.caracteres = len(texto) - (len(lineas) - 1)
    e.caracteres_sin_espacios = sum(1 for ch in texto if not ch.isspace())

    tokens = RE_TOKEN.findall(texto)
    e.palabras = len(tokens)
    if not tokens:
        return e
    minusculas = [t.lower() for t in tokens]
    e.palabras_unicas = len(set(minusculas))

    letras_total = 0
    silabas = 0
    contenido = Counter()
    for t in minusculas:
        if t.isdigit():
            continue
        letras_total += len(t)
        silabas += contar_silabas(t)
        if len(t) > 2 and t not in PALABRAS_VACIAS and not any(c.isdigit() for c in t):
            contenido[t] += 1
    e.silabas = silabas
    e.promedio_letras_palabra = letras_total / len(tokens)
    e.densidad_lexica = sum(contenido.values()) / len(tokens)
    e.mas_usadas = [(p, n) for p, n in contenido.most_common(10) if n > 1]

    oraciones = 0
    mas_larga = 0
    for linea in lineas:
        if not linea.strip():
            continue
        e.parrafos += 1
        for a, b in dividir_oraciones(linea):
            n = len(RE_TOKEN.findall(linea, a, b))
            if n:
                oraciones += 1
                mas_larga = max(mas_larga, n)
    e.oraciones = max(oraciones, 1)
    e.oracion_mas_larga = mas_larga
    e.promedio_palabras_oracion = e.palabras / e.oraciones

    e.lectura_seg = round(e.palabras * 60 / PALABRAS_POR_MINUTO_LECTURA)
    e.habla_seg = round(e.palabras * 60 / PALABRAS_POR_MINUTO_HABLA)

    if e.palabras >= 10:
        silabas_por_palabra = silabas / e.palabras
        e.fernandez_huerta = _limitar(206.84 - 60 * silabas_por_palabra - 102 * (e.oraciones / e.palabras))
        e.inflesz = _limitar(206.835 - 62.3 * silabas_por_palabra - e.palabras / e.oraciones)
    return e


def _limitar(valor: float) -> float:
    return max(0.0, min(100.0, valor))


def etiqueta_fernandez_huerta(valor: float) -> str:
    for limite, nombre in ((90, "Muy fácil"), (80, "Fácil"), (70, "Bastante fácil"), (60, "Normal"),
                           (50, "Bastante difícil"), (30, "Difícil")):
        if valor >= limite:
            return nombre
    return "Muy difícil"


def etiqueta_inflesz(valor: float) -> str:
    for limite, nombre in ((80, "Muy fácil"), (65, "Bastante fácil"), (55, "Normal"), (40, "Algo difícil")):
        if valor >= limite:
            return nombre
    return "Muy difícil"


def formato_duracion(segundos: int) -> str:
    if segundos < 60:
        return f"{max(segundos, 1)} s" if segundos else "0 s"
    minutos, seg = divmod(segundos, 60)
    if minutos < 60:
        return f"{minutos} min {seg:02d} s" if minutos < 10 and seg else f"{minutos} min"
    horas, minutos = divmod(minutos, 60)
    return f"{horas} h {minutos:02d} min"
