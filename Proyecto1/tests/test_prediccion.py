"""Pruebas de la validacion del estado y de la vista Prediccion (fase 4, D).

D exige validar rangos, coherencia y campos requeridos, y **no producir
prediccion para estados invalidos**. Estas pruebas cubren las dos mitades:

  - que cada regla de coherencia rechaza lo que debe rechazar;
  - que esas reglas no son inventadas, sino que ningun estado observado las
    viola (`test_ninguna_regla_contradice_los_datos_observados`).

Y una tercera cosa que vale como evidencia de cordura del modelo: sobre estados
construidos a mano, el riesgo sube al acercarse un fantasma y baja si ese
fantasma esta vulnerable.
"""

from pathlib import Path

import pandas as pd
import pytest

from src import laberinto, persistencia, validacion

RAIZ = Path(__file__).resolve().parents[1]
HAY_MODELO = (RAIZ / "artefactos" / persistencia.NOMBRE_ARTEFACTO).exists()


@pytest.fixture(scope="module")
def labs():
    return laberinto.cargar(str(RAIZ / "data" / "raw"))


@pytest.fixture(scope="module")
def lab(labs):
    return labs["M01"]


@pytest.fixture(scope="module")
def requeridas():
    from src import seleccion
    return sorted(seleccion.SUMINISTRABLES_POR_LA_INTERFAZ)


@pytest.fixture(scope="module")
def base(lab):
    from app.vistas.prediccion import _estado_inicial
    return _estado_inicial("M01", lab)


def _revisar(est, lab, requeridas):
    return validacion.revisar(est, lab, requeridas)


# --------------------------------------------------------------------------
# El estado inicial que ofrece la vista debe ser valido
# --------------------------------------------------------------------------
def test_el_estado_inicial_de_cada_mapa_es_valido(labs, requeridas):
    from app.vistas.prediccion import _estado_inicial
    for nombre, lab in labs.items():
        r = _revisar(_estado_inicial(nombre, lab), lab, requeridas)
        assert r.valido, (nombre, r.errores)


# --------------------------------------------------------------------------
# Rangos y dominios
# --------------------------------------------------------------------------
@pytest.mark.parametrize("campo,valor,esperado", [
    ("vidas", 9, "vidas"),
    ("vidas", 0, "vidas"),
    ("direccion", "X", "direccion"),
    ("turno", 500, "turno"),
    ("pildoras_restantes", 7, "pildoras_restantes"),
    ("tiempo_poder", 99, "tiempo_poder"),
    ("estrategia", "suicida", "estrategia"),
    ("agresividad", 0.6, "agresividad"),
    ("prob_mov_fantasma", 0.42, "prob_mov_fantasma"),
])
def test_un_valor_fuera_de_dominio_se_rechaza(base, lab, requeridas, campo,
                                              valor, esperado):
    est = dict(base)
    est[campo] = valor
    r = _revisar(est, lab, requeridas)
    assert not r.valido
    assert any(esperado in e for e in r.errores), r.errores


def test_los_dominios_salen_del_diccionario_no_de_numeros_sueltos():
    """Si el diccionario cambiara, la interfaz cambia con el."""
    from src import esquema
    assert validacion.DOMINIOS["vidas"] is esquema.PACMAN_STATES.dominios["vidas"]
    assert validacion.DOMINIOS["blinky_x"] is esquema.GHOST_STATES.dominios["ghost_x"]


# --------------------------------------------------------------------------
# Celdas transitables
# --------------------------------------------------------------------------
def test_un_personaje_sobre_una_pared_se_rechaza(base, lab, requeridas):
    pared = next((x, y) for y in range(13) for x in range(15)
                 if not lab.es_transitable(x, y))
    for quien, cx, cy in [("Pac-Man", "pacman_x", "pacman_y"),
                          ("Blinky", "blinky_x", "blinky_y")]:
        est = dict(base)
        est[cx], est[cy] = pared
        r = _revisar(est, lab, requeridas)
        assert not r.valido
        assert any("pared" in e for e in r.errores), (quien, r.errores)


def test_los_fantasmas_pueden_compartir_celda(base, lab, requeridas):
    """El enunciado lo permite expresamente y hay 9,010 pares asi en los datos."""
    est = dict(base)
    est["pinky_x"], est["pinky_y"] = est["blinky_x"], est["blinky_y"]
    assert _revisar(est, lab, requeridas).valido


# --------------------------------------------------------------------------
# Coherencia
# --------------------------------------------------------------------------
def test_pacman_sobre_un_fantasma_no_vulnerable_se_rechaza(base, lab, requeridas):
    est = dict(base)
    est["blinky_x"], est["blinky_y"] = est["pacman_x"], est["pacman_y"]
    est["blinky_estado"] = "normal"
    r = _revisar(est, lab, requeridas)
    assert not r.valido
    assert any("colisión" in e for e in r.errores), r.errores


def test_pacman_sobre_un_fantasma_vulnerable_se_acepta(base, lab, requeridas):
    """Ocurre 60 veces en los datos observados: comerselo es legitimo."""
    est = dict(base)
    est["blinky_x"], est["blinky_y"] = est["pacman_x"], est["pacman_y"]
    est["blinky_estado"] = "vulnerable"
    est["tiempo_poder"], est["poder_activo"] = 5, "1"
    assert _revisar(est, lab, requeridas).valido


def test_poder_activo_sin_fantasmas_vulnerables_se_rechaza(base, lab, requeridas):
    est = dict(base)
    est["poder_activo"], est["tiempo_poder"] = "1", 5
    r = _revisar(est, lab, requeridas)
    assert not r.valido
    assert any("vulnerable" in e for e in r.errores), r.errores


def test_fantasma_vulnerable_sin_poder_se_rechaza(base, lab, requeridas):
    est = dict(base)
    est["blinky_estado"] = "vulnerable"
    r = _revisar(est, lab, requeridas)
    assert not r.valido


def test_el_centinela_de_pildora_debe_cuadrar(base, lab, requeridas):
    est = dict(base)
    est["dist_pildora"], est["pildoras_restantes"] = -1, 3
    r = _revisar(est, lab, requeridas)
    assert not r.valido
    assert any("dist_pildora" in e for e in r.errores), r.errores


def test_mas_comida_que_la_del_mapa_se_rechaza(base, lab, requeridas):
    est = dict(base)
    est["comida_restante"] = lab.comida_inicial + 1
    r = _revisar(est, lab, requeridas)
    assert not r.valido
    assert any("comida_restante" in e for e in r.errores), r.errores


def test_ninguna_regla_contradice_los_datos_observados(labs, requeridas):
    """La prueba que impide inventar reglas.

    Si una regla de coherencia rechazara estados que el simulador si produce,
    la interfaz seria mas estricta que la realidad y bloquearia predicciones
    legitimas. Se recorre una muestra de estados reales por mapa.
    """
    df = pd.read_parquet(RAIZ / "data" / "processed" /
                         "estados_con_caracteristicas.parquet")
    rechazados = []
    for nombre, lab in labs.items():
        muestra = df[df["mapa_id"] == nombre].sample(60, random_state=7)
        for fila in muestra.to_dict("records"):
            est = {c: fila[c] for c in requeridas if c in fila}
            if any(pd.isna(v) for v in est.values()):
                continue          # un estado con faltantes no es asunto de esto
            r = validacion.revisar(est, lab, requeridas)
            if not r.valido:
                rechazados.append((nombre, r.errores[0][:110]))
    assert not rechazados, rechazados[:5]


# --------------------------------------------------------------------------
# Derivadas
# --------------------------------------------------------------------------
def test_las_derivadas_coinciden_con_los_valores_observados(labs, requeridas):
    df = pd.read_parquet(RAIZ / "data" / "processed" /
                         "estados_con_caracteristicas.parquet")
    for nombre, lab in labs.items():
        # Hace falta la posicion de Pac-Man: sin ella no hay nada que derivar,
        # y ese caso lo cubre la representacion de ausencias de la fase 2.
        utiles = df[(df["mapa_id"] == nombre)
                    & df["movimientos_validos"].notna()
                    & df["pacman_x"].notna() & df["pacman_y"].notna()]
        for fila in utiles.sample(25, random_state=3).to_dict("records"):
            d = validacion.derivar(fila, lab)
            assert d["movimientos_validos"] == int(fila["movimientos_validos"]), fila["turno"]


# --------------------------------------------------------------------------
# Cordura del modelo sobre estados construidos a mano
# --------------------------------------------------------------------------
@pytest.mark.skipif(not HAY_MODELO,
                    reason="todavia no se ejecuto `ejecutar.py fase4`")
def test_el_riesgo_sube_al_acercarse_un_fantasma_y_baja_si_es_vulnerable(
        base, lab, requeridas):
    art = persistencia.cargar(RAIZ / "artefactos")

    def probabilidad(est):
        r = validacion.revisar(est, lab, requeridas)
        assert r.valido, r.errores
        completo = {**est, **{k: v for k, v in r.derivadas.items()
                              if not k.startswith("_")}}
        fila = pd.DataFrame([{c: completo[c] for c in art.columnas_base}])
        return float(art.probabilidad(fila)[0])

    cerca = next(c for c in sorted(lab.transitables)
                 if lab.bfs((base["pacman_x"], base["pacman_y"]), c) == 1)

    lejos = probabilidad(base)

    amenaza = dict(base, turno=40, vidas=2)
    amenaza["blinky_x"], amenaza["blinky_y"] = cerca
    con_amenaza = probabilidad(amenaza)

    inofensivo = dict(amenaza, blinky_estado="vulnerable", tiempo_poder=8,
                      poder_activo="1")
    vulnerable = probabilidad(inofensivo)

    assert con_amenaza > lejos, (lejos, con_amenaza)
    assert vulnerable < con_amenaza, (con_amenaza, vulnerable)


@pytest.mark.skipif(not HAY_MODELO,
                    reason="todavia no se ejecuto `ejecutar.py fase4`")
def test_la_vista_prediccion_renderiza_y_predice():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(RAIZ / "app" / "main.py"), default_timeout=420)
    at.run()
    at.sidebar.radio[0].set_value("Predicción").run()
    assert at.exception == [], [str(e.value)[:200] for e in at.exception]
    assert at.error == [], [e.value[:120] for e in at.error]

    # El laberinto es 15x13 celdas, una por boton.
    assert len(at.button) >= 15 * 13

    etiquetas = {m.label for m in at.metric}
    assert {"movimientos_validos", "dist_min_registrada",
            "fantasmas_cercanos"} <= etiquetas

    boton = next(b for b in at.button if b.label == "Predecir")
    at = boton.click().run()
    assert at.exception == []
    resultado = {m.label: m.value for m in at.metric}
    assert "Clase predicha" in resultado
    assert "Probabilidad de perder vida" in resultado
    assert resultado["Umbral utilizado"] == "0.53"
    assert any("no garantiza el desenlace" in i.value for i in at.info)
