"""Pruebas de la ingenieria de caracteristicas (fase 2).

La primera es la que sostiene el criterio "consistencia en inferencia" de la
rubrica: el transformador no tiene estado ajustado, asi que no puede
comportarse distinto en entrenamiento que al predecir un estado suelto.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src import esquema
from src.caracteristicas import (ConstructorCaracteristicas, UMBRAL_AMENAZA,
                                 comparar_manhattan_bfs)
from src.laberinto import cargar, manhattan
from src.limpieza import limpiar, reconstruir_por_identidad
from src.particiones import aplicar, dividir

RAIZ = Path(__file__).resolve().parents[1]
FANTASMAS = [f.lower() for f in esquema.FANTASMAS]


@pytest.fixture(scope="module")
def laberintos():
    return cargar(str(RAIZ / "data" / "raw"))


@pytest.fixture(scope="module")
def construido(integrado, laberintos):
    dataset, _ = integrado
    limpio, _ = limpiar(dataset)
    limpio, _ = reconstruir_por_identidad(limpio, laberintos)
    cc = ConstructorCaracteristicas(laberintos)
    return cc, cc.transform(limpio)


# --------------------------------------------------------------------------
# Consistencia entrenamiento / inferencia
# --------------------------------------------------------------------------
def test_una_fila_sola_da_el_mismo_resultado_que_el_lote(construido):
    """Es la propiedad que exige B.2: la misma transformacion exacta en
    entrenamiento y en inferencia. Al predecir, la interfaz pasa UNA fila."""
    cc, completo = construido
    muestra = completo.sample(40, random_state=11).index

    nuevas = cc.columnas_creadas()
    for i in muestra:
        fila = completo.loc[[i], [c for c in completo.columns if c not in nuevas]]
        sola = cc.transform(fila)
        for col in nuevas:
            a, b = sola.iloc[0][col], completo.loc[i, col]
            if pd.isna(a) and pd.isna(b):
                continue
            assert a == pytest.approx(b), (i, col, a, b)


def test_el_transformador_no_guarda_estado_al_ajustar(construido, laberintos):
    """`fit` no puede aprender nada: si lo hiciera, el resultado dependeria
    de que datos vio antes."""
    cc, completo = construido
    sin_ajustar = ConstructorCaracteristicas(laberintos)
    ajustado = ConstructorCaracteristicas(laberintos).fit(completo)
    muestra = completo.head(500)
    nuevas = cc.columnas_creadas()
    pd.testing.assert_frame_equal(
        sin_ajustar.transform(muestra)[nuevas],
        ajustado.transform(muestra)[nuevas])


def test_transformar_no_emite_advertencias(construido):
    """Una columna sin ningun fantasma localizado es un caso previsto, no una
    anomalia: debe resolverse en silencio. Si vuelve a advertir, es que el
    minimo se esta calculando sin contemplar ese caso."""
    import warnings
    cc, completo = construido
    nuevas = cc.columnas_creadas()
    entrada = completo[[c for c in completo.columns if c not in nuevas]]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        cc.transform(entrada.head(20000))


# --------------------------------------------------------------------------
# Correccion de las distancias
# --------------------------------------------------------------------------
def test_el_bfs_nunca_es_menor_que_manhattan(construido):
    _, df = construido
    for f in FANTASMAS + ["min"]:
        m, b = df[f"manhattan_{f}"], df[f"bfs_{f}"]
        ambos = m.notna() & b.notna()
        assert (b[ambos] >= m[ambos]).all(), f


def test_la_brecha_mide_cuanto_obliga_a_rodear(construido):
    _, df = construido
    ambos = df["bfs_min"].notna() & df["manhattan_min"].notna()
    esperado = df.loc[ambos, "bfs_min"] - df.loc[ambos, "manhattan_min"]
    assert (df.loc[ambos, "brecha_bfs_manhattan"] == esperado).all()
    assert (df["brecha_bfs_manhattan"].dropna() >= 0).all()


def test_el_minimo_coincide_con_el_menor_de_los_cuatro(construido):
    _, df = construido
    por_fantasma = df[[f"bfs_{f}" for f in FANTASMAS]]
    calculado = por_fantasma.min(axis=1)
    ambos = df["bfs_min"].notna() & calculado.notna()
    assert (df.loc[ambos, "bfs_min"] == calculado[ambos]).all()


def test_las_distancias_coinciden_con_el_laberinto(construido, laberintos):
    """Se recalculan a mano unas cuantas y se comparan."""
    _, df = construido
    muestra = df[df["bfs_blinky"].notna()].sample(60, random_state=4)
    for fila in muestra.itertuples(index=False):
        lab = laberintos[fila.mapa_id]
        a = (int(fila.pacman_x), int(fila.pacman_y))
        b = (int(fila.blinky_x), int(fila.blinky_y))
        assert fila.bfs_blinky == lab.bfs(a, b)
        assert fila.manhattan_blinky == manhattan(a, b)


# --------------------------------------------------------------------------
# Representacion de lo ausente
# --------------------------------------------------------------------------
def test_sin_coordenada_la_distancia_queda_nula(construido):
    _, df = construido
    sin_pacman = df["pacman_x"].isna() | df["pacman_y"].isna()
    if sin_pacman.any():
        assert df.loc[sin_pacman, "bfs_min"].isna().all()


def test_la_bandera_sin_amenaza_marca_exactamente_los_casos_sin_distancia(construido):
    """Bandera mas nulo, nunca un numero grande que mentiria diciendo que la
    amenaza esta lejos cuando no se sabe de ninguna."""
    _, df = construido
    assert set(df["sin_amenaza"].unique()) <= {0, 1}
    assert df.loc[df["sin_amenaza"] == 1, "bfs_min_no_vulnerable"].isna().all()
    assert df.loc[df["sin_amenaza"] == 0, "bfs_min_no_vulnerable"].notna().all()


def test_las_amenazas_cercanas_cuentan_solo_fantasmas_no_vulnerables(construido):
    _, df = construido
    muestra = df.sample(300, random_state=6)
    for fila in muestra.itertuples(index=False):
        esperado = 0
        for f in FANTASMAS:
            estado = getattr(fila, f"{f}_estado")
            d = getattr(fila, f"bfs_{f}")
            if (pd.notna(estado) and str(estado).lower() != "vulnerable"
                    and pd.notna(d) and d <= UMBRAL_AMENAZA):
                esperado += 1
        assert fila.amenazas_cercanas == esperado


def test_vecinos_transitables_esta_entre_uno_y_cuatro(construido):
    _, df = construido
    v = df["vecinos_transitables"].dropna()
    assert v.between(1, 4).all()


def test_la_proporcion_de_comida_esta_entre_cero_y_uno(construido):
    _, df = construido
    p = df["prop_comida_restante"].dropna()
    assert p.between(0, 1).all()


# --------------------------------------------------------------------------
# La comparacion que pide el enunciado
# --------------------------------------------------------------------------
def test_la_comparacion_cubre_los_cuatro_fantasmas_y_el_minimo(construido):
    _, df = construido
    asignacion, _ = dividir(df, 20262026)
    train = aplicar(df, asignacion)["entrenamiento"]
    comp = comparar_manhattan_bfs(train)
    assert set(comp["objetivo"]) == set(FANTASMAS) | {"min"}
    assert comp["gana"].isin(["BFS", "Manhattan"]).all()


def test_el_bfs_separa_mejor_que_manhattan(construido):
    """Resultado medido: respetar las paredes aporta sobre ignorarlas."""
    _, df = construido
    asignacion, _ = dividir(df, 20262026)
    train = aplicar(df, asignacion)["entrenamiento"]
    comp = comparar_manhattan_bfs(train)
    assert (comp["gana"] == "BFS").all(), comp.to_string(index=False)
