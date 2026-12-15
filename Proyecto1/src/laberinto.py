"""Geometria de los laberintos: celdas transitables, Manhattan y BFS.

Requisito B.2 del enunciado. Convenciones que fija el propio enunciado y que
este modulo respeta:

  - Origen (0,0) en la esquina superior izquierda; `x` es columna, `y` es fila.
  - Los movimientos son ortogonales.
  - No existen tuneles de borde: el laberinto no se envuelve.
  - `#` es pared, `.` es transitable.

Rendimiento: cada mapa tiene 15 x 13 = 195 celdas, de las cuales unas 90 son
transitables. Calcular BFS por fila seria inviable sobre 138,234 estados por
cuatro fantasmas, asi que se precomputa una vez por mapa la matriz de
distancias entre todas las celdas transitables y despues cada consulta es un
acceso a memoria.
"""

from __future__ import annotations

import json
from collections import deque
from functools import lru_cache
from pathlib import Path

import numpy as np

from src import esquema

# Desplazamientos ortogonales. Sin diagonales y sin envolver los bordes.
VECINOS = ((0, -1), (0, 1), (-1, 0), (1, 0))

# Distancia convencional cuando no existe camino entre dos celdas, o cuando
# alguna coordenada falta. Se usa un centinela explicito en lugar de un numero
# grande arbitrario para que el modelo pueda distinguir "lejos" de "imposible".
SIN_CAMINO = -1


class Laberinto:
    """Un mapa, con sus celdas transitables y sus distancias precomputadas."""

    def __init__(self, mapa: dict):
        self.mapa_id = mapa["mapa_id"]
        self.filas = list(mapa["filas"])
        self.ancho = esquema.ANCHO_MAPA
        self.alto = esquema.ALTO_MAPA
        self.inicio_pacman = tuple(mapa["inicio_pacman"])
        self.inicio_fantasmas = {k: tuple(v)
                                 for k, v in mapa["inicio_fantasmas"].items()}
        self.pildoras = [tuple(p) for p in mapa["pildoras"]]

        self.transitables = frozenset(
            (x, y)
            for y, fila in enumerate(self.filas)
            for x, c in enumerate(fila) if c == "."
        )
        self._indice = {celda: i for i, celda in enumerate(sorted(self.transitables))}
        self._distancias = self._precomputar()

    # ----------------------------------------------------------------
    @property
    def comida_inicial(self) -> int:
        """Celdas con comida al inicio de la partida.

        Son las transitables menos las cuatro pildoras y menos las cinco
        posiciones iniciales (Pac-Man y los cuatro fantasmas), que no
        contienen comida. La formula se verifico contra los datos: reproduce
        exactamente el total observado en los cinco mapas (83, 81, 81, 82, 82).

        Importa que salga del JSON y no de los datos: asi la reconstruccion de
        `comida_restante` no depende de ninguna estadistica del conjunto, y por
        lo tanto no puede producir fuga.
        """
        ocupadas = {self.inicio_pacman, *self.inicio_fantasmas.values()}
        return len(self.transitables) - len(self.pildoras) - len(ocupadas)

    def es_transitable(self, x: int, y: int) -> bool:
        return (x, y) in self.transitables

    def dentro(self, x: int, y: int) -> bool:
        return 0 <= x < self.ancho and 0 <= y < self.alto

    def vecinos_transitables(self, x: int, y: int) -> list:
        return [(x + dx, y + dy) for dx, dy in VECINOS
                if (x + dx, y + dy) in self.transitables]

    # ----------------------------------------------------------------
    def _precomputar(self) -> np.ndarray:
        """BFS desde cada celda transitable hacia todas las demas."""
        n = len(self._indice)
        dist = np.full((n, n), SIN_CAMINO, dtype=np.int16)

        for celda, i in self._indice.items():
            dist[i, i] = 0
            cola = deque([celda])
            while cola:
                actual = cola.popleft()
                base = dist[i, self._indice[actual]]
                for vecino in self.vecinos_transitables(*actual):
                    j = self._indice[vecino]
                    if dist[i, j] == SIN_CAMINO:
                        dist[i, j] = base + 1
                        cola.append(vecino)
        return dist

    def bfs(self, a: tuple, b: tuple) -> int:
        """Camino minimo respetando paredes. SIN_CAMINO si no hay ruta."""
        ia, ib = self._indice.get(a), self._indice.get(b)
        if ia is None or ib is None:
            return SIN_CAMINO
        return int(self._distancias[ia, ib])

    def matriz_bfs(self) -> tuple:
        """(indice de celda -> posicion, matriz de distancias)."""
        return self._indice, self._distancias


def manhattan(a: tuple, b: tuple) -> int:
    """Distancia Manhattan: ignora paredes.

    Es el limite inferior del camino real. La comparacion entre esta y el BFS
    es lo que el enunciado pide evaluar: donde el laberinto obliga a rodear,
    las dos se separan mucho, y esa diferencia es informacion en si misma.
    """
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


@lru_cache(maxsize=1)
def cargar(dir_raw: str) -> dict:
    """Carga los cinco laberintos y precomputa sus distancias. Cacheado."""
    ruta = Path(dir_raw) / esquema.ARCHIVO_MAPAS
    bruto = json.loads(ruta.read_text(encoding="utf-8"))
    return {m["mapa_id"]: Laberinto(m) for m in bruto["mapas"]}
