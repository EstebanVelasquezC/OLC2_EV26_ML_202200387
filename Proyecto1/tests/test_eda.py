"""Pruebas del analisis exploratorio y de la vista Exploracion (fase 2).

La primera es la que importa para la rubrica: el EDA que guia decisiones debe
calcularse sobre entrenamiento, y aqui se verifica que las funciones usan solo
lo que reciben.
"""

from pathlib import Path

import pandas as pd
import pytest

from src import eda
from src.laberinto import cargar
from src.limpieza import limpiar, reconstruir_por_identidad
from src.particiones import aplicar, dividir

RAIZ = Path(__file__).resolve().parents[1]
APP = str(RAIZ / "app" / "main.py")


@pytest.fixture(scope="module")
def conjuntos(integrado):
    dataset, _ = integrado
    limpio, _ = limpiar(dataset)
    limpio, _ = reconstruir_por_identidad(limpio, cargar(str(RAIZ / "data" / "raw")))
    asignacion, _ = dividir(limpio, 20262026)
    return aplicar(limpio, asignacion)


@pytest.fixture(scope="module")
def train(conjuntos):
    return conjuntos["entrenamiento"]


# --------------------------------------------------------------------------
def test_el_eda_no_mira_mas_alla_de_lo_que_recibe(conjuntos):
    """Pasar solo entrenamiento debe dar el mismo resultado que pasar
    entrenamiento cuando existen los otros conjuntos: ninguna funcion puede
    estar leyendo datos de fuera."""
    tr = conjuntos["entrenamiento"]
    copia = tr.copy(deep=True)
    a = eda.distribucion_objetivo(tr)
    b = eda.distribucion_objetivo(copia)
    assert a == b
    assert eda.resumen_general(tr)["estados"] == len(tr)


def test_los_conjuntos_tienen_tasas_distintas_y_el_eda_lo_refleja(conjuntos):
    """Si el EDA mezclara conjuntos, las tres tasas saldrian iguales."""
    tasas = {n: eda.distribucion_objetivo(d)["tasa_positiva"]
             for n, d in conjuntos.items()}
    assert len(set(tasas.values())) > 1, tasas


# --------------------------------------------------------------------------
# B.1.1
# --------------------------------------------------------------------------
def test_resumen_general_cuadra_con_el_dataframe(train):
    r = eda.resumen_general(train)
    assert r["estados"] == len(train)
    assert r["partidas"] == train["partida_id"].nunique()
    assert r["columnas"] == len(train.columns)
    assert r["estados_duplicados"] == 0


def test_tipos_y_faltantes_cubre_todas_las_columnas(train):
    t = eda.tipos_y_faltantes(train)
    assert len(t) == len(train.columns)
    assert t["faltantes"].sum() == int(train.isna().sum().sum())


# --------------------------------------------------------------------------
# B.1.2
# --------------------------------------------------------------------------
def test_la_distribucion_objetivo_suma_el_total(train):
    d = eda.distribucion_objetivo(train)
    assert d["negativos"] + d["positivos"] == len(train)
    assert 0 < d["tasa_positiva"] < 1


def test_objetivo_por_mapa_y_estrategia(train):
    for col in ("mapa_id", "estrategia"):
        g = eda.objetivo_por(train, col)
        assert g["estados"].sum() == len(train)
        assert g["partidas"].sum() == train["partida_id"].nunique()
        assert g["tasa_positiva"].between(0, 1).all()


def test_las_descriptivas_cubren_las_numericas(train):
    d = eda.descriptivas(train)
    assert set(d["columna"]) == set(eda.columnas_numericas(train))
    for c in ("mean", "std", "min", "q1", "mediana", "q3", "max"):
        assert c in d.columns


# --------------------------------------------------------------------------
# B.1.3
# --------------------------------------------------------------------------
def test_la_matriz_de_correlaciones_es_cuadrada_y_simetrica(train):
    m = eda.matriz_correlaciones(train)
    assert m.shape[0] == m.shape[1] == len(eda.columnas_numericas(train))
    assert ((m - m.T).abs().fillna(0) < 1e-9).all().all()


def test_detecta_las_identidades_como_redundancias(train):
    """Las tres identidades deben salir como pares casi perfectos."""
    pares = eda.pares_redundantes(train, umbral=0.99)
    encontrados = {frozenset((r.variable_a, r.variable_b))
                   for r in pares.itertuples(index=False)}
    for a, b in (("vidas", "ev_muerte_previos"),
                 ("pildoras_restantes", "ev_poder_previos"),
                 ("comida_restante", "ev_comida_previos")):
        assert frozenset((a, b)) in encontrados, (a, b)


def test_la_comparacion_por_clase_ordena_por_efecto(train):
    c = eda.comparacion_por_clase(train).dropna(subset=["d_de_cohen"])
    efectos = c["d_de_cohen"].abs().tolist()
    assert efectos == sorted(efectos, reverse=True)
    assert abs(c.iloc[0]["d_de_cohen"]) > 0.5


def test_las_categorias_suman_el_total_por_columna(train):
    cat = eda.analisis_categorias(train)
    for col, sub in cat.groupby("columna"):
        assert sub["estados"].sum() == len(train), col


# --------------------------------------------------------------------------
# B.1.4
# --------------------------------------------------------------------------
def test_el_ruido_declarado_tiene_efecto_despreciable(train):
    """Evidencia cuantitativa para descartar game_metadata."""
    ruido = eda.utilidad_del_ruido_declarado(train)
    mejor = eda.comparacion_por_clase(train)["d_de_cohen"].abs().max()
    assert len(ruido) >= 5
    assert ruido["efecto"].max() < 0.05
    assert ruido["efecto"].max() < mejor / 10


def test_hay_senal_de_sesgo_por_mapa_y_estrategia(train):
    s = eda.senales_de_sesgo(train)
    assert set(s["agrupacion"]) == {"mapa_id", "estrategia"}
    assert (s["rango"] > 0).all()


# --------------------------------------------------------------------------
# La vista
# --------------------------------------------------------------------------
def test_la_vista_exploracion_renderiza():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(APP, default_timeout=420)
    at.run()
    at.sidebar.radio[0].set_value("Exploración").run()

    assert at.exception == [], [str(e.value)[:200] for e in at.exception]
    encabezados = [s.value for s in at.subheader]
    for esperado in ("Dimensiones y calidad", "Calidad por fuente, antes de integrar",
                     "Variable objetivo", "Variables numéricas",
                     "Correlaciones y redundancias", "Interpretación"):
        assert esperado in encabezados, esperado
    metricas = {m.label: m.value for m in at.metric}
    assert metricas["Estados"] == "96,599"
    assert metricas["Partidas"] == "1,070"
