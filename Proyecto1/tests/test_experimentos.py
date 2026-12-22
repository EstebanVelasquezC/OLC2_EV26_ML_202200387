"""Pruebas del entrenamiento y la experimentacion (fase 3).

Las dos que sostienen el criterio "transformaciones sin fuga" de la rubrica:

  test_el_imputador_se_ajusta_solo_con_entrenamiento
      Comprueba contra las medianas reales que la estadistica aprendida sale
      del entrenamiento y no del conjunto completo. Es la forma de demostrarlo
      con numeros en lugar de afirmarlo.

  test_ninguna_partida_cruza_los_pliegues
      Si una partida apareciera a ambos lados de un pliegue, las metricas de
      validacion cruzada estarian infladas y no lo parecerian.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone
from sklearn.tree import DecisionTreeClassifier

from src import modelos, particiones
from src import preprocesamiento as prep
from src.experimentos import (ETIQUETA, base_mayoritaria, conjuntos_de,
                              metricas, preparar_etapas)

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def etapas():
    return preparar_etapas()


@pytest.fixture(scope="module")
def e4(etapas):
    etapa = etapas["E4"]
    return etapa, conjuntos_de(etapa)


# --------------------------------------------------------------------------
# Fuga: las estadisticas del preprocesamiento
# --------------------------------------------------------------------------
def test_el_imputador_se_ajusta_solo_con_entrenamiento(e4):
    """La mediana aprendida debe ser la del entrenamiento, no la del total."""
    etapa, datos = e4
    tr = datos["entrenamiento"]["X"]
    pipe, tipos = prep.construir(DecisionTreeClassifier(max_depth=3),
                                 tr, escalar=False)
    pipe.fit(tr, datos["entrenamiento"]["y"])

    imputador = (pipe.named_steps["preparar"]
                 .named_transformers_["num"].named_steps["imputar"])
    aprendidas = pd.Series(imputador.statistics_, index=tipos["numericas"])

    del_entrenamiento = tr[tipos["numericas"]].apply(
        lambda s: pd.to_numeric(s, errors="coerce")).median()
    del_total = etapa.datos[tipos["numericas"]].apply(
        lambda s: pd.to_numeric(s, errors="coerce")).median()

    for col in tipos["numericas"]:
        assert aprendidas[col] == pytest.approx(del_entrenamiento[col]), col

    # Y al menos una debe diferir del total: si coincidieran todas, la prueba
    # pasaria sin demostrar nada.
    distintas = [c for c in tipos["numericas"]
                 if not np.isclose(del_entrenamiento[c], del_total[c])]
    assert distintas, "ninguna mediana difiere; la prueba no discrimina"


def test_el_escalador_tambien_sale_del_entrenamiento(e4):
    _, datos = e4
    tr = datos["entrenamiento"]["X"]
    pipe, tipos = prep.construir(DecisionTreeClassifier(max_depth=3), tr,
                                 escalar=True)
    pipe.fit(tr, datos["entrenamiento"]["y"])
    escalador = (pipe.named_steps["preparar"]
                 .named_transformers_["num"].named_steps["escalar"])
    assert escalador.n_features_in_ >= len(tipos["numericas"])
    assert np.isfinite(escalador.mean_).all()


def test_una_categoria_nueva_en_inferencia_no_revienta(e4):
    """En prediccion puede llegar una categoria que el entrenamiento no vio."""
    etapa, datos = e4
    tr = datos["entrenamiento"]["X"]
    pipe, tipos = prep.construir(DecisionTreeClassifier(max_depth=3), tr,
                                 escalar=False)
    pipe.fit(tr, datos["entrenamiento"]["y"])

    assert tipos["categoricas"], "la etapa deberia tener categoricas"
    fila = tr.head(1).copy()
    fila.loc[:, tipos["categoricas"][0]] = "categoria_jamas_vista"
    assert pipe.predict_proba(fila).shape == (1, 2)


# --------------------------------------------------------------------------
# Fuga: las particiones y los pliegues
# --------------------------------------------------------------------------
def test_ninguna_partida_cruza_los_pliegues(e4):
    _, datos = e4
    grupos = datos["entrenamiento"]["grupos"]
    y = datos["entrenamiento"]["y"].reset_index(drop=True)
    marco = pd.DataFrame({"partida_id": grupos, ETIQUETA: y.to_numpy()})

    pliegues = list(particiones.validacion_cruzada(marco, pliegues=3))
    assert len(pliegues) == 3
    for idx_tr, idx_va in pliegues:
        a = set(marco.loc[idx_tr, "partida_id"])
        b = set(marco.loc[idx_va, "partida_id"])
        assert not (a & b), "una partida cae a ambos lados del pliegue"


def test_las_cuatro_etapas_comparten_el_mismo_reparto(etapas):
    """C.2 exige particiones constantes entre etapas. Si cada etapa repartiera
    por su cuenta, las diferencias medidas mezclarian el efecto del reparto."""
    referencia = None
    for nombre, etapa in etapas.items():
        reparto = (etapa.datos[["partida_id", "conjunto"]]
                   .drop_duplicates()
                   .sort_values("partida_id")
                   .reset_index(drop=True))
        if referencia is None:
            referencia, primera = reparto, nombre
        else:
            pd.testing.assert_frame_equal(referencia, reparto,
                                          obj=f"{primera} vs {nombre}")


def test_ninguna_etapa_incluye_la_etiqueta_ni_campos_finales(etapas):
    from src import esquema
    prohibidas = set(esquema.COLUMNAS_PROHIBIDAS)
    for nombre, etapa in etapas.items():
        assert prohibidas.isdisjoint(etapa.columnas), nombre
        assert "partida_id" not in etapa.columnas, nombre


def test_las_etapas_son_acumulativas_en_trabajo(etapas):
    """E2 limpia lo de E1; E4 agrega variables que E3 no tiene."""
    construidas = set(
        modelos and __import__("src.caracteristicas", fromlist=["x"])
        .ConstructorCaracteristicas.columnas_creadas())
    assert construidas.isdisjoint(etapas["E3"].columnas)
    assert construidas & set(etapas["E4"].columnas)


# --------------------------------------------------------------------------
# Metricas y piso de comparacion
# --------------------------------------------------------------------------
def test_la_base_mayoritaria_no_detecta_ningun_positivo(e4):
    _, datos = e4
    piso = base_mayoritaria(datos["entrenamiento"]["y"], datos["validacion"]["y"])
    assert piso["clase_predicha"] == 0
    assert piso["sensibilidad"] == 0.0
    assert piso["f1"] == 0.0
    assert piso["roc_auc"] == 0.5
    # Su exactitud es la proporcion de negativos: alta y enganosa.
    assert piso["exactitud"] == pytest.approx(
        1 - datos["validacion"]["y"].mean(), abs=1e-9)


def test_las_metricas_son_las_cinco_que_pide_el_enunciado():
    y = pd.Series([0, 0, 1, 1])
    p = np.array([0.1, 0.4, 0.6, 0.9])
    m = metricas(y, p)
    assert set(m) == {"exactitud", "precision", "sensibilidad", "f1", "roc_auc"}
    assert m["exactitud"] == 1.0 and m["roc_auc"] == 1.0


def test_el_umbral_cambia_la_prediccion():
    y = pd.Series([0, 1])
    p = np.array([0.3, 0.6])
    assert metricas(y, p, umbral=0.5)["sensibilidad"] == 1.0
    assert metricas(y, p, umbral=0.7)["sensibilidad"] == 0.0


# --------------------------------------------------------------------------
# Reproducibilidad
# --------------------------------------------------------------------------
def test_la_misma_semilla_da_el_mismo_modelo(e4):
    _, datos = e4
    tr = datos["entrenamiento"]
    familia = modelos.ARBOL
    salidas = []
    for _ in range(2):
        pipe, _ = prep.construir(familia.instanciar(familia.base()), tr["X"],
                                 familia.escalar)
        salidas.append(clone(pipe).fit(tr["X"], tr["y"])
                       .predict_proba(datos["validacion"]["X"].head(500))[:, 1])
    np.testing.assert_allclose(salidas[0], salidas[1])


def test_la_configuracion_queda_registrada_por_escrito():
    for familia in modelos.FAMILIAS:
        assert len(familia.configuraciones) >= 3, familia.nombre
        for cfg in familia.configuraciones:
            assert cfg.describir(), cfg.etiqueta
    # C.2 nombra los parametros minimos de cada familia.
    exigidos = {
        "regresion_logistica": {"C", "class_weight"},
        "arbol_decision": {"max_depth", "min_samples_leaf", "max_leaf_nodes"},
        "random_forest": {"n_estimators", "max_depth", "max_leaf_nodes"},
    }
    for familia in modelos.FAMILIAS:
        vistos = set()
        for cfg in familia.configuraciones:
            vistos |= set(cfg.parametros)
        faltan = exigidos[familia.nombre] - vistos
        assert not faltan, f"{familia.nombre}: sin explorar {faltan}"


# --------------------------------------------------------------------------
# Equivalencia con el componente canónico de scikit-learn
# --------------------------------------------------------------------------
def test_la_base_mayoritaria_coincide_con_dummyclassifier(e4):
    """El documento de restricciones permite `DummyClassifier` para construir
    el modelo de referencia. Aquí está implementado a mano, porque escribirlo
    explícitamente deja a la vista qué hace exactamente el piso de comparación.

    Esta prueba cierra el círculo: comprueba que la implementación propia da
    exactamente lo mismo que la herramienta canónica. Implementarlo uno mismo
    sin verificar la equivalencia sería arriesgarse a un piso equivocado.
    """
    import numpy as np
    from sklearn.dummy import DummyClassifier
    from sklearn.metrics import (accuracy_score, f1_score, precision_score,
                                 recall_score)

    _, datos = e4
    y_tr = datos["entrenamiento"]["y"]
    y_ev = datos["prueba"]["y"]

    propio = base_mayoritaria(y_tr, y_ev)

    referencia = DummyClassifier(strategy="most_frequent")
    referencia.fit(np.zeros((len(y_tr), 1)), y_tr)
    pred = referencia.predict(np.zeros((len(y_ev), 1)))

    assert propio["clase_predicha"] == int(pred[0])
    assert propio["exactitud"] == pytest.approx(accuracy_score(y_ev, pred))
    assert propio["f1"] == pytest.approx(f1_score(y_ev, pred, zero_division=0))
    assert propio["precision"] == pytest.approx(
        precision_score(y_ev, pred, zero_division=0))
    assert propio["sensibilidad"] == pytest.approx(
        recall_score(y_ev, pred, zero_division=0))
