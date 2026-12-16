"""Pruebas de persistencia e inferencia (fase 4).

El entregable de codigo fuente pide "pruebas de validacion e inferencia". Las
de validacion estan repartidas por el resto de la suite; estas son las de
inferencia, y cubren lo que D exige del artefacto:

  test_predice_solo_con_las_variables_de_la_interfaz
      Si el modelo necesitara una columna que el usuario no puede introducir,
      la vista de prediccion seria imposible de construir y se descubriria
      tarde.

  test_el_ciclo_guardar_cargar_predecir_no_cambia_nada
      "La prediccion debera funcionar sin reentrenar": la unica forma de
      demostrarlo es recargar del disco y comparar probabilidades.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src import evaluacion, laberinto, limpieza, particiones, persistencia
from src import caracteristicas as carac

RAIZ = Path(__file__).resolve().parents[1]
DIR_ARTEFACTOS = RAIZ / "artefactos"

pytestmark = pytest.mark.skipif(
    not (DIR_ARTEFACTOS / persistencia.NOMBRE_ARTEFACTO).exists(),
    reason="todavia no se ejecuto `ejecutar.py fase4`")


@pytest.fixture(scope="module")
def artefacto():
    return persistencia.cargar(DIR_ARTEFACTOS)


@pytest.fixture(scope="module")
def estados(integrado):
    labs = laberinto.cargar(str(RAIZ / "data" / "raw"))
    dataset, _ = integrado
    limpio, _ = limpieza.limpiar(dataset)
    limpio, _ = limpieza.reconstruir_por_identidad(limpio, labs)
    asignacion = pd.read_parquet(RAIZ / "data" / "processed" / "particiones.parquet")
    return limpio.merge(asignacion, on="partida_id", how="left")


# --------------------------------------------------------------------------
# Lo que D exige del artefacto
# --------------------------------------------------------------------------
def test_el_artefacto_trae_umbral_orden_y_metadatos(artefacto):
    assert 0.0 < artefacto.umbral < 1.0
    assert isinstance(artefacto.columnas_modelo, list)
    assert len(artefacto.columnas_modelo) == len(set(artefacto.columnas_modelo))
    for clave in ("semilla", "modelo", "configuracion", "parametros",
                  "scikit_learn", "criterio_umbral", "generado"):
        assert clave in artefacto.metadatos, clave


def test_predice_solo_con_las_variables_de_la_interfaz(artefacto, estados):
    """El DataFrame de entrada lleva unicamente columnas base: el artefacto
    construye por dentro las 16 derivadas."""
    entrada = estados[artefacto.columnas_base].head(64)
    construidas = set(carac.ConstructorCaracteristicas.columnas_creadas())
    assert construidas.isdisjoint(entrada.columns), "la entrada ya trae derivadas"

    p = artefacto.probabilidad(entrada)
    assert p.shape == (64,)
    assert ((p >= 0) & (p <= 1)).all()


def test_el_ciclo_guardar_cargar_predecir_no_cambia_nada(artefacto, estados,
                                                         tmp_path):
    entrada = estados[artefacto.columnas_base].head(256)
    antes = artefacto.probabilidad(entrada)

    persistencia.guardar(artefacto, tmp_path)
    recargado = persistencia.cargar(tmp_path)
    despues = recargado.probabilidad(entrada)

    np.testing.assert_allclose(antes, despues)
    assert recargado.umbral == artefacto.umbral
    assert recargado.columnas_modelo == artefacto.columnas_modelo


def test_la_clase_predicha_respeta_el_umbral_guardado(artefacto, estados):
    entrada = estados[artefacto.columnas_base].head(500)
    p = artefacto.probabilidad(entrada)
    np.testing.assert_array_equal(artefacto.predecir(entrada),
                                  (p >= artefacto.umbral).astype(int))


def test_una_sola_fila_predice_igual_que_el_lote(artefacto, estados):
    """Es como va a llamarlo la vista de Prediccion: un estado a la vez."""
    entrada = estados[artefacto.columnas_base].head(20)
    lote = artefacto.probabilidad(entrada)
    for i in range(len(entrada)):
        sola = artefacto.probabilidad(entrada.iloc[[i]])
        assert sola[0] == pytest.approx(lote[i])


def test_falta_una_variable_requerida_y_el_error_la_nombra(artefacto, estados):
    """La interfaz tiene que poder decirle al usuario que campo falta."""
    entrada = estados[artefacto.columnas_base].head(5).drop(columns=["pacman_x"])
    with pytest.raises(ValueError, match="pacman_x"):
        artefacto.probabilidad(entrada)


def test_el_selector_fija_el_orden_de_las_variables(artefacto, estados):
    """Un reordenamiento silencioso cambiaria las predicciones sin fallar."""
    entrada = estados[artefacto.columnas_base].head(200)
    revuelta = entrada[list(reversed(entrada.columns))]
    np.testing.assert_allclose(artefacto.probabilidad(entrada),
                               artefacto.probabilidad(revuelta))


# --------------------------------------------------------------------------
# El umbral se elige en validacion, no en prueba
# --------------------------------------------------------------------------
def test_el_umbral_guardado_es_el_optimo_de_validacion(artefacto, estados):
    val = estados[estados["conjunto"] == "validacion"]
    y = pd.to_numeric(val["pierde_vida"]).astype(int)
    p = artefacto.probabilidad(val[artefacto.columnas_base])
    assert evaluacion.elegir_umbral(y, p)["umbral"] == artefacto.umbral


def test_evaluar_prueba_no_puede_cambiar_el_umbral(artefacto, estados):
    """La funcion recibe el artefacto hecho: no tiene por donde reajustar."""
    pru = estados[estados["conjunto"] == "prueba"].head(3000)
    y = pd.to_numeric(pru["pierde_vida"]).astype(int)
    res = evaluacion.evaluar_prueba(artefacto, pru[artefacto.columnas_base], y)
    assert res["umbral"] == artefacto.umbral
    assert set(res["metricas"]) == {"exactitud", "precision", "sensibilidad",
                                    "f1", "roc_auc"}


def test_el_roc_auc_no_depende_del_umbral(artefacto, estados):
    """Sostiene la lectura del reporte: el umbral mueve el corte, no el orden."""
    val = estados[estados["conjunto"] == "validacion"].head(5000)
    y = pd.to_numeric(val["pierde_vida"]).astype(int)
    p = artefacto.probabilidad(val[artefacto.columnas_base])
    tabla = evaluacion.barrido_de_umbral(y, p)
    assert tabla["roc_auc"].nunique() == 1
    assert tabla["f1"].nunique() > 1


# --------------------------------------------------------------------------
# Matriz de confusion y analisis de errores
# --------------------------------------------------------------------------
def test_la_matriz_de_confusion_suma_el_total(artefacto, estados):
    val = estados[estados["conjunto"] == "validacion"].head(4000)
    y = pd.to_numeric(val["pierde_vida"]).astype(int)
    p = artefacto.probabilidad(val[artefacto.columnas_base])
    mc = evaluacion.matriz_confusion(y, p, artefacto.umbral)
    assert mc.to_numpy().sum() == len(y)
    assert mc.iloc[1].sum() == int(y.sum())


def test_el_analisis_de_errores_cubre_los_cinco_mapas(artefacto, estados):
    val = estados[estados["conjunto"] == "validacion"]
    y = pd.to_numeric(val["pierde_vida"]).astype(int)
    p = artefacto.probabilidad(val[artefacto.columnas_base])
    err = evaluacion.errores_por(val[["mapa_id", "estrategia"]], y, p,
                                 artefacto.umbral, "mapa_id")
    assert len(err) == 5
    assert err["estados"].sum() == len(val)
    assert (err["tasa_de_error"].between(0, 1)).all()


def test_la_distribucion_de_clases_cuadra_con_los_conjuntos(estados):
    partes = {}
    for nombre in particiones.CONJUNTOS:
        parte = estados[estados["conjunto"] == nombre]
        partes[nombre] = {"y": pd.to_numeric(parte["pierde_vida"]).astype(int),
                          "grupos": parte["partida_id"].to_numpy()}
    d = evaluacion.distribucion_de_clases(partes).set_index("conjunto")
    assert d["estados"].sum() == len(estados)
    assert d["partidas"].sum() == estados["partida_id"].nunique()
    for fila in d.itertuples():
        assert fila.negativos + fila.positivos == fila.estados
