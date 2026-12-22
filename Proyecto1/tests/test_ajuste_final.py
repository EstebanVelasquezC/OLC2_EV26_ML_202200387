"""Pruebas del ajuste del modelo activo (D.1: selección de modelo y guardado).

D.1 pide que la vista Entrenamiento ofrezca "selección de modelo,
configuración, ejecución y progreso", y D pide "guardar y cargar el modelo" e
"identificar el modelo activo". Es decir: el usuario puede dejar activo un
modelo distinto, y estas pruebas cubren lo que eso exige.

La que más importa es `test_el_umbral_se_reelige_para_cada_modelo`: heredar el
umbral del modelo anterior sería aplicarle a uno el corte calibrado para otro.
"""

import json
from pathlib import Path

import pandas as pd
import pytest

from src import ajuste_final, modelos, persistencia

RAIZ = Path(__file__).resolve().parents[1]
HAY_DATOS = (RAIZ / "data" / "processed" / "seleccion.parquet").exists()

pytestmark = pytest.mark.skipif(
    not HAY_DATOS, reason="todavia no se ejecutaron las fases 1 y 2")


@pytest.fixture(scope="module")
def datos():
    return ajuste_final.preparar()


@pytest.fixture(scope="module")
def arbol(datos):
    f = modelos.ARBOL
    return ajuste_final.ajustar(f, f.base(), datos,
                                ajuste_final.ORIGEN_INTERFAZ)


# --------------------------------------------------------------------------
# El umbral pertenece al modelo
# --------------------------------------------------------------------------
def test_el_umbral_se_reelige_para_cada_modelo(datos, arbol):
    """Dos familias distintas no tienen por qué compartir punto de corte."""
    from src import evaluacion
    artefacto_arbol, eleccion_arbol, p_val = arbol

    y_val = datos.partes["validacion"]["y"]
    optimo = evaluacion.elegir_umbral(y_val, p_val)["umbral"]
    assert artefacto_arbol.umbral == optimo

    # Y el umbral guardado es el de este modelo, no el del artefacto en disco.
    if (RAIZ / "artefactos" / persistencia.NOMBRE_ARTEFACTO).exists():
        activo = persistencia.cargar(RAIZ / "artefactos")
        if ajuste_final.identidad(activo) != ajuste_final.identidad(
                artefacto_arbol):
            assert eleccion_arbol["criterio"] == "F1 maximo sobre validacion"


def test_el_artefacto_trae_la_cadena_completa(arbol):
    artefacto, _, _ = arbol
    pasos = [n for n, _ in artefacto.pipeline.steps]
    assert pasos == ["validar", "caracteristicas", "seleccionar", "preparar",
                     "modelo"]


def test_el_artefacto_registra_de_donde_salio(arbol, datos):
    artefacto, _, _ = arbol
    assert artefacto.metadatos["origen"] == ajuste_final.ORIGEN_INTERFAZ
    assert artefacto.metadatos["modelo"] == modelos.ARBOL.nombre
    assert artefacto.metadatos["configuracion"] == modelos.ARBOL.base().etiqueta
    assert artefacto.columnas_base == datos.columnas_base


def test_el_modelo_entrenado_desde_la_vista_predice(arbol, datos):
    """Si se activa, la vista Predicción lo va a usar tal cual."""
    artefacto, _, _ = arbol
    entrada = datos.partes["prueba"]["X"].head(50)
    p = artefacto.probabilidad(entrada)
    assert p.shape == (50,)
    assert ((p >= 0) & (p <= 1)).all()


def test_guardar_y_recargar_conserva_modelo_y_umbral(arbol, tmp_path):
    artefacto, _, _ = arbol
    persistencia.guardar(artefacto, tmp_path)
    recargado = persistencia.cargar(tmp_path)
    assert recargado.umbral == artefacto.umbral
    assert ajuste_final.identidad(recargado) == ajuste_final.identidad(artefacto)


# --------------------------------------------------------------------------
# Una sola fuente de verdad para el CLI y la interfaz
# --------------------------------------------------------------------------
def test_las_tres_familias_producen_un_artefacto_valido(datos):
    """La vista deja elegir cualquiera de las tres, así que las tres tienen
    que llegar a un artefacto que prediga."""
    for familia in modelos.FAMILIAS:
        if familia.nombre == "random_forest":
            continue          # el más lento; ya se cubre en la fase 4
        artefacto, eleccion, _ = ajuste_final.ajustar(
            familia, familia.base(), datos, ajuste_final.ORIGEN_INTERFAZ)
        assert 0.0 < artefacto.umbral < 1.0, familia.nombre
        assert eleccion["f1"] > 0.5, familia.nombre
        assert artefacto.probabilidad(
            datos.partes["validacion"]["X"].head(5)).shape == (5,)


def test_los_reportes_dejan_constancia_de_a_que_modelo_describen():
    """Es lo que permite a la vista Evaluación avisar cuando no coinciden."""
    ruta = RAIZ / "reportes" / "fase4_modelo.json"
    if not ruta.exists():
        pytest.skip("todavia no se ejecuto `ejecutar.py fase4`")
    d = json.loads(ruta.read_text(encoding="utf-8"))
    assert {"modelo", "configuracion", "umbral"} <= set(d)

    activo = persistencia.cargar(RAIZ / "artefactos")
    # Tras una ejecución limpia de la fase 4 deben coincidir.
    assert d["modelo"] == activo.metadatos["modelo"]
    assert d["configuracion"] == activo.metadatos["configuracion"]
    assert d["umbral"] == activo.umbral
