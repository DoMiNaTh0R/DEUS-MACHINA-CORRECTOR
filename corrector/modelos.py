"""Categorías de error y el resultado común que devuelven todos los motores."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Categoria:
    clave: str
    nombre: str
    descripcion: str
    color_claro: str      # subrayado/resaltado en tema claro
    color_oscuro: str     # subrayado/resaltado en tema oscuro
    subrayado: str        # onda | linea | puntos

    def color(self, oscuro: bool) -> str:
        return self.color_oscuro if oscuro else self.color_claro


# Colores y orden validados para daltonismo (protanopia/deuteranopia) y visión normal
# en ambos temas: ninguna pareja vecina baja de ΔE 13 (OKLab ×100). El orden importa:
# rojo y amarillo juntos se confunden en el tema oscuro.
CATEGORIAS = {
    c.clave: c for c in (
        Categoria("ortografia", "Ortografía", "Palabras mal escritas, tildes y mayúsculas",
                  "#e34948", "#e66767", "onda"),
        Categoria("puntuacion", "Puntuación", "Comas, puntos y signos de puntuación",
                  "#4a3aa7", "#9085e9", "onda"),
        Categoria("gramatica", "Gramática", "Concordancia, verbos, preposiciones y confusiones",
                  "#eda100", "#c98500", "onda"),
        Categoria("repeticion", "Repeticiones", "Palabras duplicadas o repetidas muy cerca",
                  "#e87ba4", "#d55181", "puntos"),
        Categoria("estilo", "Estilo", "Redundancias, muletillas, frases largas y claridad",
                  "#2a78d6", "#3987e5", "puntos"),
        Categoria("tipografia", "Tipografía", "Espacios, comillas, abreviaturas y símbolos",
                  "#1baf7a", "#199e70", "linea"),
    )
}
ORDEN_CATEGORIAS = list(CATEGORIAS)

# Si dos motores marcan lo mismo, se queda el de mayor prioridad. Las reglas de contexto
# van primero: son específicas y sus sugerencias están comprobadas con el diccionario
# (LanguageTool, p. ej., propone «enoja» para «Me enoje muchísimo» y ellas «enojé»).
PRIORIDAD_MOTOR = {"contexto": 4, "languagetool": 3, "estilo": 2, "hunspell": 1}


@dataclass
class Hallazgo:
    """Un error dentro de un párrafo. Las posiciones van en unidades UTF-16 (como Qt y Java)."""
    inicio: int
    largo: int
    categoria: str
    mensaje: str
    texto: str
    motor: str                      # hunspell | languagetool | estilo | contexto
    regla: str = ""
    descripcion: str = ""           # nombre legible de la regla
    sugerencias: list[str] = field(default_factory=list)
    amplio: bool = False            # abarca una oración entera (se resalta más suave)

    @property
    def fin(self) -> int:
        return self.inicio + self.largo
