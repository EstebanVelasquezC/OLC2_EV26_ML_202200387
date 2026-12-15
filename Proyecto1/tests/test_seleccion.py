"""Pruebas de la seleccion de caracteristicas (fase 2).

Las dos que mas pesan en la auditoria:

  test_ninguna_columna_prohibida_sobrevive
      Si un campo final de la partida llegara al modelo, el criterio de fuga
      de la rubrica se pierde entero, por buena que fuera la metrica.

  test_todas_las_conservadas_son_suministrables
      B.3 exige que el modelo final use solo variables que la interfaz pueda
      dar. Es facil olvidarlo y descubrirlo cuando ya no se puede rehacer.
"""

from pathlib import Path

import pandas as pd
import pytest

from src import esquema
from src.caracteristicas import ConstructorCaracteristicas
from src.laberinto import cargar
from src.limpieza import limpiar, reconstruir_por_identidad
from src.particiones import aplicar, dividir
from src.seleccion import (IDENTIFICADORES, REDUNDANTES, RUIDO_DECLARADO,
                           catalogar, seleccionar, verificar_suministrables)

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def train(integrado):
    labs = cargar(str(RAIZ / "data" / "raw"))
    dataset, _ = integrado
    limpio, _ = limpiar(dataset)
    limpio, _ = reconstruir_por_identidad(limpio, labs)
    df = ConstructorCaracteristicas(labs).transform(limpio)
    asignacion, _ = dividir(df, 20262026)
    return aplicar(df, asignacion)["entrenamiento"]


@pytest.fixture(scope="module")
def reporte(train):
    return seleccionar(train, semilla=20262026)


# --------------------------------------------------------------------------
# Fuga
# --------------------------------------------------------------------------
def test_ninguna_columna_prohibida_sobrevive(reporte):
    prohibidas = set(esquema.COLUMNAS_PROHIBIDAS)
    assert prohibidas.isdisjoint(reporte.conservadas)


def test_las_prohibidas_se_descartan_antes_de_medir(train):
    """Se catalogan sin mirar ningun numero: el orden evita la tentacion."""
    cat = catalogar(train).set_index("columna")["categoria"]
    for col in esquema.COLUMNAS_PROHIBIDAS:
        if col in cat.index:
            assert cat[col] == "prohibida", col


def test_los_identificadores_quedan_como_metadato(reporte):
    t = reporte.tabla.set_index("columna")["decision"]
    for col in IDENTIFICADORES:
        if col in t.index:
            assert t[col] == "metadato", col
    assert set(IDENTIFICADORES).isdisjoint(reporte.conservadas)


# --------------------------------------------------------------------------
# Interfaz
# --------------------------------------------------------------------------
def test_todas_las_conservadas_son_suministrables(reporte):
    v = reporte.suministrables
    assert len(v) == len(reporte.conservadas)
    assert v["admisible"].all(), v[~v["admisible"]].to_string(index=False)


def test_la_verificacion_detecta_una_variable_no_suministrable():
    v = verificar_suministrables(["bfs_min", "una_columna_inventada"])
    assert not v["admisible"].all()
    assert (v.loc[v["columna"] == "una_columna_inventada", "origen"]
            == "NO SUMINISTRABLE").all()


# --------------------------------------------------------------------------
# Evidencia cuantitativa
# --------------------------------------------------------------------------
def test_el_ruido_declarado_se_descarta_entero(reporte):
    assert set(RUIDO_DECLARADO).isdisjoint(reporte.conservadas)
    assert set(reporte.descartadas["ruido"]) == set(RUIDO_DECLARADO)


def test_las_redundantes_se_descartan_y_su_pareja_se_conserva(reporte):
    for contador, estado in REDUNDANTES.items():
        assert contador not in reporte.conservadas, contador
        assert estado in reporte.conservadas, estado


def test_las_constantes_se_descartan(reporte, train):
    for col in reporte.descartadas["constante"]:
        assert train[col].nunique(dropna=True) <= 1, col


def test_una_variable_se_conserva_si_supera_al_ruido_en_alguna_medida(reporte):
    """La regla es explicita: basta superar al ruido conocido en una de las
    tres medidas; se descarta solo si falla en las tres."""
    t = reporte.tabla
    cons = t[(t["decision"] == "conservada") & (t["categoria"] == "candidata")]
    for fila in cons.itertuples(index=False):
        supera = [
            pd.notna(fila.informacion_mutua)
            and fila.informacion_mutua > reporte.umbrales["informacion_mutua"],
            pd.notna(fila.importancia_bosque)
            and fila.importancia_bosque > reporte.umbrales["importancia_bosque"],
            pd.notna(fila.efecto_d)
            and fila.efecto_d > reporte.umbrales["efecto_d"],
        ]
        assert any(supera), fila.columna


def test_las_mejores_caracteristicas_construidas_sobreviven(reporte):
    """Si el constructor aportara nada, la seleccion las barreria."""
    for col in ("bfs_min_no_vulnerable", "bfs_min", "amenazas_cercanas"):
        assert col in reporte.conservadas, col


def test_cada_columna_tiene_decision_y_motivo(reporte, train):
    t = reporte.tabla
    assert len(t) == len(train.columns)
    assert t["decision"].isin(["conservada", "descartada", "metadato"]).all()
    assert t["motivo"].str.len().gt(20).all()
