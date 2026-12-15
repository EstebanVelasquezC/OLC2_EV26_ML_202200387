"""Pruebas de la reconstruccion por identidad (fase 2).

El EDA encontro tres igualdades exactas entre columnas de estado y la historia
de eventos. Estas pruebas verifican que se cumplen y que la reconstruccion
recupera el valor verdadero en lugar de estimarlo.
"""

from pathlib import Path

import pandas as pd
import pytest

from src.laberinto import cargar
from src.limpieza import (IDENTIDADES, limpiar, reconstruir_por_identidad,
                          verificar_identidades)

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def laberintos():
    return cargar(str(RAIZ / "data" / "raw"))


@pytest.fixture(scope="module")
def limpio(integrado):
    dataset, _ = integrado
    return limpiar(dataset)[0]


def test_las_identidades_se_cumplen_sin_excepciones(limpio, laberintos):
    v = verificar_identidades(limpio, laberintos)
    assert len(v) == len(IDENTIDADES)
    assert v["incumplimientos"].sum() == 0, v.to_string(index=False)
    assert (v["estados_comparables"] > 100_000).all()


def test_la_reconstruccion_elimina_los_faltantes(limpio, laberintos):
    rec, recuperados = reconstruir_por_identidad(limpio, laberintos)
    for col in IDENTIDADES:
        assert int(limpio[col].isna().sum()) == recuperados[col]
        assert int(rec[col].isna().sum()) == 0, col


def test_la_reconstruccion_no_altera_los_valores_conocidos(limpio, laberintos):
    """Solo rellena huecos; lo que ya estaba no se toca."""
    rec, _ = reconstruir_por_identidad(limpio, laberintos)
    for col in IDENTIDADES:
        conocidos = limpio[col].notna()
        assert rec.loc[conocidos, col].equals(limpio.loc[conocidos, col]), col


def test_el_valor_recuperado_es_el_verdadero(limpio, laberintos):
    """Se ocultan valores conocidos a proposito y se comprueba que la
    reconstruccion devuelve exactamente los originales. Es la diferencia
    entre recuperar y estimar."""
    base, _ = reconstruir_por_identidad(limpio, laberintos)

    con_hueco = base.copy()
    muestra = base.sample(2000, random_state=3).index
    for col in IDENTIDADES:
        con_hueco.loc[muestra, col] = pd.NA

    rehecho, _ = reconstruir_por_identidad(con_hueco, laberintos)
    for col in IDENTIDADES:
        assert rehecho.loc[muestra, col].equals(base.loc[muestra, col]), col


def test_las_identidades_siguen_valiendo_tras_reconstruir(limpio, laberintos):
    rec, _ = reconstruir_por_identidad(limpio, laberintos)
    v = verificar_identidades(rec, laberintos)
    assert v["incumplimientos"].sum() == 0
    assert (v["estados_comparables"] == len(rec)).all()
