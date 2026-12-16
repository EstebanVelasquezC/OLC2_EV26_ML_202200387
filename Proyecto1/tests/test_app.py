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


# --------------------------------------------------------------------------
# D.1: las cinco vistas minimas, operativas
# --------------------------------------------------------------------------
def test_las_cinco_vistas_estan_operativas(app_cargada):
    """El enunciado advierte que no se evalua funcionalidad que solo se
    describa sin evidencia ejecutable: aqui cada vista se renderiza de verdad."""
    from app.main import VISTAS
    assert len(VISTAS) == 5
    sin_implementar = [n for n, (estado, fn) in VISTAS.items() if fn is None]
    assert not sin_implementar, sin_implementar


@pytest.mark.parametrize("vista", ["Datos", "Exploración", "Entrenamiento",
                                   "Evaluación", "Predicción"])
def test_cada_vista_renderiza_sin_excepciones(vista):
    at = AppTest.from_file(APP, default_timeout=420)
    at.run()
    at.sidebar.radio[0].set_value(vista).run()
    assert at.exception == [], [str(e.value)[:200] for e in at.exception]


def test_la_exportacion_pdf_existe_y_es_un_pdf():
    """4.4 pide exportaciones CSV y PDF de los resultados de evaluacion."""
    ruta = RAIZ / "reportes" / "fase4_evaluacion.pdf"
    if not ruta.exists():
        pytest.skip("todavia no se ejecuto `ejecutar.py fase4`")
    datos = ruta.read_bytes()
    assert datos.startswith(b"%PDF-"), "no es un PDF valido"
    assert len(datos) > 3000, "el PDF parece vacio"


# --------------------------------------------------------------------------
# 4.4: el manual de usuario y sus capturas
# --------------------------------------------------------------------------
def test_el_manual_de_usuario_existe_y_cubre_las_cinco_vistas():
    manual = RAIZ / "docs" / "manual_usuario.md"
    assert manual.exists(), "falta docs/manual_usuario.md"
    texto = manual.read_text(encoding="utf-8")
    for vista in ("Datos", "Exploración", "Entrenamiento", "Evaluación",
                  "Predicción"):
        assert f"Vista {vista}" in texto, vista


def test_todas_las_capturas_del_manual_existen():
    """Una imagen rota en un entregable es de las cosas que no se notan hasta
    que alguien abre el documento."""
    import re
    manual = RAIZ / "docs" / "manual_usuario.md"
    if not manual.exists():
        pytest.skip("todavia no hay manual de usuario")
    referidas = set(re.findall(r"\]\((capturas/[^)]+)\)",
                               manual.read_text(encoding="utf-8")))
    assert referidas, "el manual no referencia ninguna captura"
    faltan = [r for r in referidas if not (RAIZ / "docs" / r).exists()]
    assert not faltan, faltan
