"""Pruebas de la interfaz (vista Datos).

El enunciado advierte que no se evalua funcionalidad que solo se describa sin
evidencia ejecutable. Estas pruebas ejecutan la aplicacion de verdad con el
banco de pruebas de Streamlit y verifican tres cosas:

  - que renderiza sin excepciones y con las cifras correctas;
  - que una carpeta sin el paquete reporta los seis archivos ausentes en lugar
    de interrumpir la aplicacion (requisito A);
  - que una carpeta inexistente se reporta de forma clara.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parents[1]
APP = str(RAIZ / "app" / "main.py")


@pytest.fixture(scope="module")
def app_cargada():
    at = AppTest.from_file(APP, default_timeout=240)
    at.run()
    return at


def test_la_app_arranca_sin_excepciones(app_cargada):
    assert app_cargada.exception == [], [e.value for e in app_cargada.exception]


def test_muestra_las_cinco_vistas_minimas(app_cargada):
    vistas = app_cargada.sidebar.radio[0].options
    assert len(vistas) == 5
    for nombre in ("Datos", "Exploración", "Entrenamiento", "Evaluación", "Predicción"):
        assert any(v.startswith(nombre) for v in vistas), nombre


def test_las_cifras_coinciden_con_el_pipeline(app_cargada):
    metricas = {m.label: m.value for m in app_cargada.metric}
    assert metricas["Estados"] == "138,234"
    assert metricas["Partidas"] == "1,530"
    assert metricas["Tasa positiva"] == "32.29%"
    assert metricas["Base mayoritaria"] == "67.71%"
    assert metricas["Entrada"] == metricas["Salida"]


def test_confirma_que_no_multiplico_observaciones(app_cargada):
    textos = " ".join(s.value for s in app_cargada.success)
    assert "no multiplicó observaciones" in textos


def test_ofrece_exportar_los_reportes(app_cargada):
    assert len(app_cargada.get("download_button")) == 3


def test_carpeta_sin_el_paquete_reporta_los_seis_ausentes(tmp_path):
    """No debe interrumpirse: reporta y sigue."""
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.text_input[0].set_value(str(tmp_path)).run()

    assert at.exception == []
    assert any("6 problema" in e.value for e in at.error)
    problemas = at.dataframe[0].value
    assert len(problemas) == 6
    assert set(problemas["tipo"]) == {"archivo_ausente"}


def test_carpeta_inexistente_se_reporta_sin_reventar():
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.text_input[0].set_value("/ruta/que/no/existe/ghostpredict").run()

    assert at.exception == []
    assert any("No existe la carpeta" in e.value for e in at.error)
