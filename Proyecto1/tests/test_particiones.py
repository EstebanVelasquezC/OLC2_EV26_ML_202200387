"""Pruebas de las particiones (fase 2).

La primera es la que mas vale en la auditoria: si una partida apareciera en
dos conjuntos, las metricas de prueba serian optimistas y el criterio
"particiones agrupadas" de la rubrica se pierde entero.
"""

import numpy as np
import pandas as pd
import pytest
import yaml

from pathlib import Path

from src.limpieza import limpiar
from src.particiones import CONJUNTOS, aplicar, dividir, validacion_cruzada

RAIZ = Path(__file__).resolve().parents[1]
SEMILLA = yaml.safe_load((RAIZ / "config" / "config.yaml").read_text(
    encoding="utf-8"))["semilla"]


@pytest.fixture(scope="module")
def limpio(integrado):
    dataset, _ = integrado
    return limpiar(dataset)[0]


@pytest.fixture(scope="module")
def particion(limpio):
    return dividir(limpio, SEMILLA)


# --------------------------------------------------------------------------
# La propiedad que no se puede romper
# --------------------------------------------------------------------------
def test_ninguna_partida_aparece_en_dos_conjuntos(particion, limpio):
    asignacion, rep = particion
    assert rep.solapamientos == 0
    assert asignacion["partida_id"].is_unique

    partes = aplicar(limpio, asignacion)
    vistos = {}
    for nombre, sub in partes.items():
        for pid in sub["partida_id"].unique():
            assert pid not in vistos, (
                f"partida {pid} esta en {vistos.get(pid)} y en {nombre}")
            vistos[pid] = nombre
    assert len(vistos) == limpio["partida_id"].nunique()


def test_el_reparto_cubre_todos_los_estados(particion, limpio):
    asignacion, _ = particion
    partes = aplicar(limpio, asignacion)
    assert sum(len(v) for v in partes.values()) == len(limpio)
    assert set(partes) == set(CONJUNTOS)


# --------------------------------------------------------------------------
# Proporciones y equilibrio
# --------------------------------------------------------------------------
def test_las_proporciones_se_acercan_a_lo_pedido(particion):
    _, rep = particion
    esperado = {"entrenamiento": 70, "validacion": 15, "prueba": 15}
    for fila in rep.resumen.itertuples(index=False):
        # Tolerancia amplia a proposito: el reparto es por partida completa y
        # las partidas tienen de 32 a 180 estados, asi que la proporcion de
        # filas no puede caer exacta.
        assert abs(fila.pct_estados - esperado[fila.conjunto]) < 2.0, fila


def test_la_tasa_de_positivos_queda_pareja(particion, limpio):
    """Sin estratificar, la diferencia entre conjuntos llega a ~1 punto."""
    _, rep = particion
    global_ = limpio["pierde_vida"].astype(int).mean()
    for fila in rep.resumen.itertuples(index=False):
        assert abs(fila.tasa_positiva - global_) < 0.005, fila
    spread = rep.resumen["tasa_positiva"].max() - rep.resumen["tasa_positiva"].min()
    assert spread < 0.005


# --------------------------------------------------------------------------
# Reproducibilidad
# --------------------------------------------------------------------------
def test_la_misma_semilla_da_el_mismo_reparto(limpio):
    """Las cuatro etapas experimentales deben compararse sobre el mismo
    reparto; si variara entre corridas, las diferencias entre etapas
    incluirian el ruido del reparto."""
    a, _ = dividir(limpio, SEMILLA)
    b, _ = dividir(limpio, SEMILLA)
    pd.testing.assert_frame_equal(a, b)


def test_semillas_distintas_dan_repartos_distintos(limpio):
    a, _ = dividir(limpio, SEMILLA)
    b, _ = dividir(limpio, SEMILLA + 1)
    assert not a.equals(b)


def test_el_reparto_congelado_en_disco_coincide(particion):
    ruta = RAIZ / "data" / "processed" / "particiones.parquet"
    if not ruta.exists():
        pytest.skip("todavia no se ejecuto `ejecutar.py fase2`")
    asignacion, _ = particion
    guardado = pd.read_parquet(ruta)
    pd.testing.assert_frame_equal(
        guardado.sort_values("partida_id").reset_index(drop=True),
        asignacion.sort_values("partida_id").reset_index(drop=True))


# --------------------------------------------------------------------------
# Validacion cruzada agrupada
# --------------------------------------------------------------------------
def test_la_validacion_cruzada_agrupa_por_partida(particion, limpio):
    asignacion, _ = particion
    entrenamiento = aplicar(limpio, asignacion)["entrenamiento"].reset_index(drop=True)

    pliegues = list(validacion_cruzada(entrenamiento, pliegues=3))
    assert len(pliegues) == 3

    for idx_tr, idx_va in pliegues:
        partidas_tr = set(entrenamiento.loc[idx_tr, "partida_id"])
        partidas_va = set(entrenamiento.loc[idx_va, "partida_id"])
        assert not (partidas_tr & partidas_va), "una partida cae en ambos lados"
        # Cada pliegue debe tener ambas clases para que las metricas existan.
        assert entrenamiento.loc[idx_va, "pierde_vida"].astype(int).nunique() == 2


def test_la_validacion_cruzada_exige_tres_pliegues(particion, limpio):
    asignacion, _ = particion
    entrenamiento = aplicar(limpio, asignacion)["entrenamiento"]
    with pytest.raises(ValueError):
        list(validacion_cruzada(entrenamiento, pliegues=2))
