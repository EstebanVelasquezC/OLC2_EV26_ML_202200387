"""Vista Entrenamiento: seleccion de modelo, configuracion, ejecucion y progreso.

C.1 pide **mostrar** un registro de configuracion, semilla, tiempo de
entrenamiento y resultados. "Mostrar" es un verbo de interfaz: tenerlo en un
CSV no alcanza, tiene que poder leerse aqui.

La vista no reentrena los 21 experimentos desde el navegador: eso toma entre 15
y 20 minutos y bloquearia la sesion. Lo que hace es dos cosas distintas:

  - **leer** el registro completo de `experimentos/registro.csv`, que es la
    evidencia ejecutable de lo que ya se corrio;
  - **ejecutar** un entrenamiento puntual, el de la configuracion que el usuario
    elija, con su barra de progreso, para que la ejecucion tambien sea
    demostrable en vivo sin esperar veinte minutos.

El segundo punto importa para la auditoria: el enunciado advierte que no se
evalua funcionalidad que solo se describa sin evidencia ejecutable.
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import streamlit as st

from app import estado as est
from src import modelos
from src import preprocesamiento as prep
from src.experimentos import ETIQUETA, metricas
from src import particiones

RAIZ = Path(__file__).resolve().parents[2]
NOMBRES = {"regresion_logistica": "Regresión logística",
           "arbol_decision": "Árbol de decisión",
           "random_forest": "Random Forest"}


def _tabla(df: pd.DataFrame, estirar: bool = True) -> None:
    st.dataframe(df, width="stretch" if estirar else "content",
                 hide_index=True)


def _registro() -> pd.DataFrame | None:
    ruta = RAIZ / "experimentos" / "registro.csv"
    if not ruta.exists():
        return None
    return pd.read_csv(ruta)


def _mostrar_registro(reg: pd.DataFrame) -> None:
    st.subheader("Registro de experimentos")
    st.caption("Una fila por configuración evaluada, con su semilla, su tiempo "
               "de ajuste y sus cinco métricas. Es lo que exige C.1.")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Configuraciones", len(reg))
    c2.metric("Semilla", int(reg["semilla"].iloc[0]))
    c3.metric("Pliegues", int(reg["pliegues"].iloc[0]))
    c4.metric("Tiempo total de ajuste",
              f"{reg['segundos_validacion_cruzada'].sum() + reg['segundos_ajuste_final'].sum():.0f} s")

    compacta = reg[["etapa", "modelo", "configuracion", "parametros",
                    "variables_entrada", "cv_f1", "cv_f1_desv", "cv_roc_auc",
                    "val_f1", "segundos_ajuste_final"]].copy()
    compacta["modelo"] = compacta["modelo"].map(lambda m: NOMBRES.get(m, m))
    for c in ("cv_f1", "cv_f1_desv", "cv_roc_auc", "val_f1"):
        compacta[c] = compacta[c].round(4)
    compacta = compacta.rename(columns={"variables_entrada": "variables",
                                        "segundos_ajuste_final": "segundos"})
    _tabla(compacta)

    st.subheader("Las cuatro etapas")
    st.caption("F1 de validación cruzada. El modelo se mantiene fijo en su "
               "configuración base al comparar etapas; el ajuste de "
               "hiperparámetros ocurre en E4.")
    mejor = (reg.sort_values("cv_f1", ascending=False)
             .groupby(["etapa", "modelo"], as_index=False).first())
    piv = mejor.pivot(index="modelo", columns="etapa", values="cv_f1").round(4)
    piv.index = [NOMBRES.get(i, i) for i in piv.index]
    _tabla(piv.reset_index().rename(columns={"index": "modelo"}))

    with st.expander("Ver el registro completo, con las cinco métricas"):
        _tabla(reg)
    st.download_button("Descargar registro.csv",
                       reg.to_csv(index=False).encode("utf-8"),
                       "registro.csv", "text/csv", key="dl_registro")


def _entrenar_en_vivo() -> None:
    st.subheader("Entrenar una configuración")
    st.caption(
        "Ajusta una sola configuración sobre el conjunto de entrenamiento y la "
        "mide en validación. El recorrido completo de las cuatro etapas son 21 "
        "configuraciones y entre 15 y 20 minutos: eso se corre con "
        "`python ejecutar.py fase3`, no desde el navegador.")

    c1, c2 = st.columns(2)
    with c1:
        nombre = st.selectbox("Modelo", [f.nombre for f in modelos.FAMILIAS],
                              format_func=lambda n: NOMBRES.get(n, n),
                              key="sel_familia")
    familia = modelos.por_nombre(nombre)
    with c2:
        etiqueta = st.selectbox(
            "Configuración", [c.etiqueta for c in familia.configuraciones],
            key="sel_config")
    cfg = next(c for c in familia.configuraciones if c.etiqueta == etiqueta)

    st.caption(f"Parámetros: `{cfg.describir()}` · semilla "
               f"`{modelos.SEMILLA}` · escalado "
               f"{'sí' if familia.escalar else 'no'}")

    if not st.button("Entrenar", type="primary", key="btn_entrenar"):
        return

    barra = st.progress(0.0, text="Preparando los conjuntos...")
    conjuntos, _ = est.datos_de_modelado(str(est.DIR_RAW_POR_DEFECTO))
    if conjuntos is None:
        st.error("No se pudo preparar el conjunto de modelado. Revise la vista "
                 "Datos.")
        return

    tr, va = conjuntos["entrenamiento"], conjuntos["validacion"]
    columnas = [c for c in tr.columns if c not in prep.NO_PREDICTORAS]
    X, y = tr[columnas], pd.to_numeric(tr[ETIQUETA]).astype(int)

    barra.progress(0.25, text="Ajustando el modelo...")
    pipe, tipos = prep.construir(familia.instanciar(cfg), X, familia.escalar)
    t0 = time.perf_counter()
    pipe.fit(X, y)
    segundos = time.perf_counter() - t0

    barra.progress(0.8, text="Midiendo sobre validación...")
    y_va = pd.to_numeric(va[ETIQUETA]).astype(int)
    p = pipe.predict_proba(va[columnas])[:, 1]
    m = metricas(y_va, p)
    barra.progress(1.0, text="Listo.")

    st.success(f"Ajustado en {segundos:.1f} s con {len(columnas)} variables "
               f"de entrada ({len(tipos['numericas'])} numéricas, "
               f"{len(tipos['categoricas'])} categóricas).")
    _tabla(pd.DataFrame([{
        "modelo": NOMBRES.get(nombre, nombre), "configuración": etiqueta,
        "semilla": modelos.SEMILLA, "segundos": round(segundos, 2),
        **{k: round(v, 4) for k, v in m.items()}}]))
    st.caption("Estas cifras son de validación, no de prueba: el conjunto de "
               "prueba queda reservado para el informe final.")


def render() -> None:
    st.title("Entrenamiento")
    st.caption("Selección de modelo, configuración, ejecución y progreso.")

    reg = _registro()
    if reg is None:
        st.warning(
            "Todavía no hay registro de experimentos. Ejecute "
            "`python ejecutar.py fase3` para generarlo; también puede entrenar "
            "una configuración suelta aquí abajo.")
    else:
        _mostrar_registro(reg)
        st.divider()

    _entrenar_en_vivo()
