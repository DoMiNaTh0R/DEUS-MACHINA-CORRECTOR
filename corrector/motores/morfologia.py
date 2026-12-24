"""
Género, número, persona y lema de las palabras del español (engines\\lexico\\es_morfologia.sqlite,
que arma tools\\preparar_lexico.py a partir del diccionario de LanguageTool).

Lecturas compactas de cada forma (una palabra puede tener varias: «casa» es sustantivo y verbo):
    N + género + número            sustantivo            NFS
    A + género + número | lema     adjetivo              AFS|bonito
    P + género + número | lema     participio            PFS|cansar
    V + etiqueta | lema            verbo conjugado       VMIP3P0|pensar  (tipo, modo, tiempo, persona, número)
    N|lema / G|lema                infinitivo / gerundio
    D + tipo + género + número     determinante          DAFS
    O + categoría                  otras (SP preposición, PP pronombre, RG adverbio, CC conjunción…)
Género: M, F o C (común); número: S, P o N (invariable).

También trae nombres propios (con su frecuencia), palabras inglesas comunes y verbos irregulares
mal conjugados («rompido» → «roto»).
"""
import logging
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

VERSION = 2


@dataclass(frozen=True)
class Verbo:
    lema: str
    clave: str          # «VMIP3P0» sin la letra final
    persona: str        # 1, 2, 3 (0 en el imperativo de tercera)
    numero: str         # S, P

    @property
    def modo_tiempo(self) -> str:
        return self.clave[2:4]


_SIN_TILDE_FINAL = str.maketrans("áéíóú", "aeiou")

# Sustantivos que se ponen detrás de otro y pueden no concordar con él: «palabras clave», «coches bomba»,
# «países miembro», «blusas rosa», «ojos café»
APOSICIONES = frozenset("""
clave bomba modelo piloto pirata fantasma miembro tope límite basura base cumbre estrella puente punta pico relámpago
récord sorpresa trampa esponja espejo satélite líder madre padre insignia patrulla espía escuela policía guía cama cuna
cisterna tanque nodriza escoba dormitorio estado refugio jardín museo taller concierto homenaje manifiesto tipo estándar
oferta promedio meta objetivo diana gancho florero trofeo títere marioneta probeta prodigio soldado rana lobo araña
burbuja huésped anfitrión víctima testigo sede destino origen fuente raíz matriz eje faro símbolo tabú exprés gourmet
premium láser hembra macho cohete escolta escudo flecha globo hongo imán llave mariposa mártir mosca nido oruga paloma
pantalón paraguas pastilla pavo payaso percha plataforma prisión refrán reloj sándwich semilla sirena tapón teatro tigre
tortuga tubo vaca vedette ventana volcán zombi
rosa naranja violeta lila café malva fucsia turquesa beige crema vino hueso marfil salmón coral lavanda púrpura esmeralda
mostaza chocolate oro plata arena perla cereza durazno mandarina caqui carmín escarlata añil índigo celeste limón oliva
granate guinda ladrillo miel tabaco terracota aguamarina ámbar canela champán ceniza cobre humo menta mora nieve petróleo
pistache sepia uva
""".split())
# El diccionario da «española» por una forma de «españolar», «amiga» de «amigar» o «meses» de «mesar». Si el
# infinitivo casi no se usa y la palabra sí, esa lectura solo estorba… salvo en verbos que sí se conjugan aunque
# su infinitivo se vea poco:
_VERBOS_DE_VERDAD = frozenset("""
abanicar accidentar adentrar adobar aficionar agendar agorar aguar angustiar antojar apenar atrofiar ausentar bancar becar
bocinar cachar capar cascar castrar celar checar chinchar chistar chivar chupar consensar desasosegar descalabrar
descontentar desenfrenar desenlazar desesperanzar desgraciar deshelar desplomar dignar diplomar doctorar duchar embarazar
embragar encuestar ensoñar entornar escarchar escocer esmerar esperanzar espumar estampillar estereotipar externar facultar
fajar fatigar flechar follar franquiciar friccionar gafar garantir granizar hartar henchir hipar holgar hozar impacientar
impostar indisciplinar infartar insolentar insumir jeringar jorobar lamer laxar mancar mandatar mangar mofar novelar
orillar osar parapetar pautar pensionar piar pizcar plagar platear preludiar prendar raer rebañar refregar rever rolar
rumorar sedar sincerar sobrar soler sondar terciar tirotear tranzar traumar trozar trucar tupir turnar tutear vacar vallar
violar vosear ampollar amargar ambicionar barbechar biografiar corresponder escudar justar olear postrar querellar resacar
""".split())


class Morfologia:
    def __init__(self, dir_motores: Path | None):
        self.ruta = dir_motores / "lexico" / "es_morfologia.sqlite" if dir_motores else None
        self._conexion: sqlite3.Connection | None = None
        self._cerrojo = threading.Lock()
        self._cache: dict[str, tuple[tuple[str, ...], int]] = {}
        self._cache_flexion: dict[tuple[str, str], str | None] = {}
        self._cache_otras: dict[tuple[str, str], tuple | None] = {}
        self._usadas: dict[str, int] | None = None
        self.disponible = False
        if self.ruta and self.ruta.exists():
            try:
                fila = self._consultar("SELECT valor FROM info WHERE clave = 'version'")
                self.disponible = bool(fila) and int(fila[0][0]) == VERSION
                if not self.disponible:
                    log.warning("El léxico %s es de otra versión: vuelve a ejecutar tools\\preparar_lexico.py",
                                self.ruta)
            except sqlite3.Error as e:
                log.warning("No se pudo abrir el léxico %s: %s", self.ruta, e)

    def _consultar(self, sql: str, datos: tuple = ()) -> list[tuple]:
        """Una sola conexión para todos los hilos, de uno en uno (casi todo sale de la memoria)."""
        with self._cerrojo:
            if self._conexion is None:
                # Solo lectura e inmutable: funciona en «Archivos de programa» sin crear archivos al lado
                self._conexion = sqlite3.connect(f"{self.ruta.as_uri()}?mode=ro&immutable=1", uri=True,
                                                 check_same_thread=False)
            return self._conexion.execute(sql, datos).fetchall()

    # ------------------------------------------------------------------
    def _buscar(self, palabra: str) -> tuple[tuple[str, ...], int]:
        r = self._cache.get(palabra)
        if r is not None:
            return r
        p = palabra.lower()
        r = self._cache.get(p)
        if r is None:
            fila = None
            if self.disponible:
                try:
                    fila = next(iter(self._consultar("SELECT lecturas, frecuencia FROM formas WHERE forma = ?", (p,))), None)
                except sqlite3.Error:
                    fila = None
            r = (tuple(fila[0].split(";")), fila[1]) if fila else ((), 0)
            if len(r[0]) > 1 and any(l[0] == "V" for l in r[0]):
                r = (self._sin_verbos_fantasma(*r), r[1])
            if len(self._cache) > 200_000:
                self._cache.clear()
            self._cache[p] = r
        self._cache[palabra] = r
        return r

    def _sin_verbos_fantasma(self, lecturas: tuple[str, ...], frecuencia: int) -> tuple[str, ...]:
        """Quita a «española», «amiga» o «meses» la lectura de un verbo que casi nadie usa; y a «era», «salga»
        o «aburra» la de «erar», «salgar» y «aburrar», que tienen al lado la del verbo de siempre."""
        lemas = {l.split("|", 1)[1] for l in lecturas if l[0] == "V" and "|" in l}
        if not lemas:
            return lecturas
        uso = {lema: self._buscar(lema)[1] for lema in lemas}
        maximo = max(uso.values())
        otra = frecuencia >= 8 and any(l[0] != "V" for l in lecturas)

        def fantasma(l) -> bool:
            if l[0] != "V" or "|" not in l:
                return False
            lema = l.split("|", 1)[1]
            f = uso[lema]
            return lema not in _VERBOS_DE_VERDAD and (otra and f <= 5 and frecuencia >= f + 6 or
                                                      f <= 3 and maximo >= f + 4)

        return tuple(l for l in lecturas if not fantasma(l)) or lecturas

    def lecturas(self, palabra: str) -> tuple[str, ...]:
        return self._buscar(palabra)[0]

    def conocida(self, palabra: str) -> bool:
        return bool(self._buscar(palabra)[0])

    def frecuencia(self, palabra: str) -> int:
        """De 0 (rara o desconocida) a ~23 (muy frecuente)."""
        return self._buscar(palabra)[1]

    def _otra(self, tabla: str, columna: str, palabra: str) -> tuple | None:
        """La fila de una palabra en las tablas pequeñas (nombres, extranjeras, irregulares)."""
        k = (tabla, palabra)
        if k in self._cache_otras:
            return self._cache_otras[k]
        fila = None
        if self.disponible:
            try:
                fila = next(iter(self._consultar(f"SELECT * FROM {tabla} WHERE {columna} = ?", (palabra,))), None)
            except sqlite3.Error:
                fila = None
        if len(self._cache_otras) > 100_000:
            self._cache_otras.clear()
        self._cache_otras[k] = fila
        return fila

    def es_nombre(self, palabra: str) -> bool:
        """¿Es un nombre propio conocido, tal cual («Kahlo», «Mandela», «Netflix»)?"""
        return self._otra("nombres", "nombre", palabra) is not None

    def nombre_hispano(self, palabra: str) -> int:
        """Frecuencia (1 a ~16) si es un nombre del diccionario español; 0 si no lo es."""
        fila = self._otra("nombres", "nombre", palabra)
        return fila[1] if fila and fila[2] else 0

    def extranjera(self, palabra: str) -> int:
        """Frecuencia en inglés (4 a 26) de una palabra que no existe en español; 0 si no lo es."""
        fila = self._otra("extranjeras", "palabra", palabra.lower())
        return fila[1] if fila and not fila[2] else 0

    def existe_en_ingles(self, palabra: str) -> bool:
        """¿Existe en inglés, aunque también sea española («animal», «me», «red»)?"""
        return self._otra("extranjeras", "palabra", palabra.lower()) is not None

    def frecuentes(self, minimo: int) -> dict[str, int]:
        """{palabra: frecuencia} de las más usadas (minimo de 0 a ~23)."""
        if not self.disponible:
            return {}
        try:
            return dict(self._consultar("SELECT forma, frecuencia FROM formas WHERE frecuencia >= ?", (minimo,)))
        except sqlite3.Error:
            return {}

    def usadas(self) -> dict[str, int]:
        """Las palabras corrientes (se consultan una sola vez)."""
        if self._usadas is None:
            self._usadas = self.frecuentes(10)
        return self._usadas

    def plural(self, palabra: str) -> str | None:
        """El plural de un sustantivo si es una palabra conocida: «razón» → «razones»."""
        p = palabra.lower()
        final = p[-1:]
        if final in "aeoáéó":
            formas = [p + "s"]
        elif final == "z":
            formas = [p[:-1] + "ces"]
        elif final in "íú":
            formas = [p + "es", p + "s"]
        else:
            formas = [p.translate(_SIN_TILDE_FINAL) + "es", p + "es"] if final in "ns" else [p + "es"]
        return next((f for f in formas if any(n == "P" for _, n in self.sustantivo(f))), None)

    def irregular(self, palabra: str) -> str | None:
        """La forma buena de un verbo irregular mal conjugado: «escribido» → «escrito»."""
        fila = self._otra("irregulares", "mal", palabra.lower())
        return fila[1] if fila else None

    def sustantivo(self, palabra: str) -> set[tuple[str, str]]:
        """{(género, número)} de sus lecturas como sustantivo."""
        return {(l[1], l[2]) for l in self.lecturas(palabra) if l[0] == "N" and len(l) == 3}

    def adjetivo(self, palabra: str) -> set[tuple[str, str, str]]:
        """{(género, número, lema)} como adjetivo o participio («cansada» → F, S, cansar)."""
        salida = set()
        for l in self.lecturas(palabra):
            if l[0] in "AP" and "|" in l:
                rasgos, lema = l.split("|", 1)
                salida.add((rasgos[1], rasgos[2], lema if l[0] == "A" else "P:" + lema))
        if salida and palabra.lower() in APOSICIONES:
            salida.add(("C", "N", palabra.lower()))
        return salida

    def verbos(self, palabra: str) -> list[Verbo]:
        salida = []
        for l in self.lecturas(palabra):
            if l[0] == "V" and "|" in l:
                clave, lema = l[1:].split("|", 1)
                salida.append(Verbo(lema, "V" + clave, clave[3], clave[4]))
        return salida

    def categorias(self, palabra: str) -> set[str]:
        """Letras de las categorías posibles: N, A, P, V, D, O (y las de O: «OSP», «ORG»…)."""
        salida = set()
        for l in self.lecturas(palabra):
            if l[0] == "O":
                salida.add(l)
            elif l[0] in "NG" and l[1:2] == "|":
                salida.add("I" if l[0] == "N" else "G")       # infinitivo / gerundio
            else:
                salida.add(l[0])
        return salida

    def flexionar(self, lema: str, clave: str) -> str | None:
        """La forma de un lema con otra flexión: («pensar», «VMIP3S0») → «piensa»;
        («bonito», «AFS») → «bonita»; («P:cansar», «PFS») → «cansada»."""
        k = (lema, clave)
        if k in self._cache_flexion:
            return self._cache_flexion[k]
        forma = None
        if self.disponible:
            lema_real = lema[2:] if lema.startswith("P:") else lema
            try:
                filas = self._consultar(
                    "SELECT f.forma FROM flexion f LEFT JOIN formas x ON x.forma = f.forma "
                    "WHERE f.lema = ? AND f.clave = ? ORDER BY COALESCE(x.frecuencia, 0) DESC LIMIT 1",
                    (lema_real, clave))
                forma = filas[0][0] if filas else None
            except sqlite3.Error:
                forma = None
        self._cache_flexion[k] = forma
        return forma
