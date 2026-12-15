"""Pruebas de la geometria del laberinto (fase 2).

El BFS alimenta las caracteristicas que mas pesan en el modelo, asi que un
error aqui se propaga a todo lo demas sin dar la cara.
"""

import pytest

from src import esquema
from src.laberinto import SIN_CAMINO, Laberinto, cargar, manhattan

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def laberintos():
    return cargar(str(RAIZ / "data" / "raw"))


def test_hay_cinco_mapas_de_15x13(laberintos):
    assert set(laberintos) == set(esquema.MAPAS)
    for L in laberintos.values():
        assert L.ancho == 15 and L.alto == 13
        assert len(L.filas) == 13


def test_todos_los_mapas_son_conexos(laberintos):
    """Si un mapa tuviera celdas aisladas, el BFS daria SIN_CAMINO y habria
    que decidir como representarlo. Ninguno lo tiene."""
    for mid, L in laberintos.items():
        _, D = L.matriz_bfs()
        assert (D != SIN_CAMINO).all(), f"{mid} tiene celdas inalcanzables"


def test_la_comida_inicial_coincide_con_los_datos(laberintos):
    """transitables - pildoras - posiciones iniciales. Verificado contra los
    totales observados en el paquete."""
    esperado = {"M01": 83, "M02": 81, "M03": 81, "M04": 82, "M05": 82}
    for mid, L in laberintos.items():
        assert L.comida_inicial == esperado[mid], mid


def test_el_bfs_nunca_es_menor_que_manhattan(laberintos):
    """Manhattan ignora paredes, asi que es cota inferior del camino real."""
    for L in laberintos.values():
        celdas = sorted(L.transitables)
        for a in celdas[::7]:
            for b in celdas[::11]:
                d = L.bfs(a, b)
                assert d >= manhattan(a, b), (L.mapa_id, a, b, d)


def test_el_bfs_es_simetrico_y_cero_en_la_diagonal(laberintos):
    L = laberintos["M01"]
    celdas = sorted(L.transitables)
    for a in celdas[::5]:
        assert L.bfs(a, a) == 0
        for b in celdas[::9]:
            assert L.bfs(a, b) == L.bfs(b, a)


def test_el_bfs_respeta_las_paredes(laberintos):
    """Dos celdas adyacentes en linea recta pero separadas por pared no
    pueden estar a distancia 1."""
    L = laberintos["M01"]
    encontrado = False
    for (x, y) in L.transitables:
        if L.dentro(x + 2, y) and L.es_transitable(x + 2, y) \
                and not L.es_transitable(x + 1, y):
            encontrado = True
            assert L.bfs((x, y), (x + 2, y)) > 2
    assert encontrado, "no se hallo el caso a probar en M01"


def test_no_hay_tuneles_de_borde(laberintos):
    """El enunciado lo dice expresamente: el laberinto no se envuelve."""
    L = laberintos["M02"]
    izquierda = [(0, y) for y in range(L.alto) if L.es_transitable(0, y)]
    derecha = [(L.ancho - 1, y) for y in range(L.alto)
               if L.es_transitable(L.ancho - 1, y)]
    for a in izquierda:
        for b in derecha:
            if a[1] == b[1]:
                assert L.bfs(a, b) > 1


def test_una_celda_fuera_del_mapa_no_tiene_camino(laberintos):
    L = laberintos["M01"]
    assert L.bfs((99, 99), L.inicio_pacman) == SIN_CAMINO
    assert L.bfs(L.inicio_pacman, (-1, 0)) == SIN_CAMINO


def test_las_posiciones_iniciales_son_transitables(laberintos):
    for mid, L in laberintos.items():
        assert L.es_transitable(*L.inicio_pacman), mid
        for f, pos in L.inicio_fantasmas.items():
            assert L.es_transitable(*pos), (mid, f)
        for p in L.pildoras:
            assert L.es_transitable(*p), mid
