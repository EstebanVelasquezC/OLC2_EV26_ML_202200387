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

from src import ajuste_final, modelos, persistencia

RAIZ = Path(__file__).resolve().parents[2]
NOMBRES = {"regresion_logistica": "Regresión logística",
           "arbol_decision": "Árbol de decisión",
           "random_forest": "Random Forest"}


def _tabla(df: pd.DataFrame, estirar: bool = True) -> None:
    st.dataframe(df, width="stretch" if estirar else "content",
                 hide_index=True)


def _modelo_activo() -> None:
    """Nombra el modelo que predice ahora mismo y de donde salio."""
    try:
        art = persistencia.cargar(RAIZ / "artefactos")
    except FileNotFoundError:
        st.info("No hay ningún modelo activo todavía. Se genera con "
                "`python ejecutar.py fase4`.")
        return
    md = art.metadatos
    st.info(
        f"**Modelo activo: {NOMBRES.get(md['modelo'], md['modelo'])} · "
        f"{md['configuracion']}** · umbral {art.umbral:.2f} · origen: "
        f"{md.get('origen', 'ejecutar.py fase4')}.")


def _registro() -> pd.DataFrame | None:
    ruta = RAIZ / "experimentos" / "registro.csv"
    if not ruta.exists():
        return None
    return pd.read_csv(ruta)


def _mostrar_registro(reg: pd.DataFrame) -> None:
    st.subheader("Registro de experimentos")
    st.caption("Una fila por configuración evaluada, con su semilla, su "
               "tiempo de ajuste y sus métricas.")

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
    st.caption("F1 de validación cruzada. E1 preprocesamiento básico · "
               "E2 limpieza · E3 selección · E4 ingeniería y ajuste.")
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


CLAVE_ULTIMO = "entrenamiento_ultimo"


def _entrenar_en_vivo() -> None:
    """Seleccion de modelo, configuracion, ejecucion, progreso y guardado.

    Es lo que D.1 pide de esta vista. El modelo se ajusta con la **misma**
    funcion que usa `ejecutar.py fase4`, de modo que el artefacto es el mismo
    se genere por donde se genere.

    El umbral se reelige para el modelo entrenado. Heredar el 0.53 del Random
    Forest a una regresion logistica seria aplicarle el corte de otro modelo.
    """
    st.subheader("Entrenar y activar un modelo")
    st.caption("Ajusta la cadena completa sobre entrenamiento, elige su umbral "
               "en validación y permite dejarlo activo para la vista "
               "Predicción.")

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

    if st.button("Entrenar", type="primary", key="btn_entrenar"):
        barra = st.progress(0.0, text="Preparando los conjuntos...")

        def avance(fraccion, texto):
            barra.progress(fraccion, text=texto)

        datos = ajuste_final.preparar()
        artefacto, eleccion, _ = ajuste_final.ajustar(
            familia, cfg, datos, ajuste_final.ORIGEN_INTERFAZ,
            modelos.SEMILLA, avance)
        st.session_state[CLAVE_ULTIMO] = {
            "artefacto": artefacto, "eleccion": eleccion,
            "etiqueta": f"{NOMBRES.get(nombre, nombre)} · {etiqueta}"}

    ultimo = st.session_state.get(CLAVE_ULTIMO)
    if not ultimo:
        return

    art, el = ultimo["artefacto"], ultimo["eleccion"]
    md = art.metadatos
    st.success(f"**{ultimo['etiqueta']}** ajustado en "
               f"{md['segundos_ajuste']} s con {len(art.columnas_base)} "
               f"variables de entrada.")

    _tabla(pd.DataFrame([{
        "modelo": ultimo["etiqueta"], "semilla": md["semilla"],
        "segundos": md["segundos_ajuste"], "umbral": el["umbral"],
        "F1": round(el["f1"], 4), "precision": round(el["precision"], 4),
        "sensibilidad": round(el["sensibilidad"], 4),
        "exactitud": round(el["exactitud"], 4),
        "ROC-AUC": round(el["roc_auc"], 4)}]))
    st.caption(f"Cifras de validación; el conjunto de prueba queda reservado. "
               f"El umbral {el['umbral']:.2f} se eligió para **este** modelo, "
               f"no se heredó del anterior.")

    activo = _identidad_activa()
    nuevo = ajuste_final.identidad(art)
    if activo == nuevo:
        st.caption("Este modelo ya es el activo.")
        return

    st.warning(
        "Activarlo reemplaza el modelo que usa la vista Predicción. Los "
        "reportes de evaluación seguirán describiendo al anterior hasta que "
        "vuelva a ejecutar `python ejecutar.py fase4`, y la vista Evaluación lo "
        "avisará mientras no coincidan.")
    if st.button("Guardar como modelo activo", key="btn_activar"):
        ruta = persistencia.guardar(art, RAIZ / "artefactos")
        st.success(f"Modelo activo actualizado: **{ultimo['etiqueta']}**, "
                   f"umbral {art.umbral:.2f}. Guardado en "
                   f"`{ruta.relative_to(RAIZ)}`.")
        st.cache_resource.clear()


def _identidad_activa() -> str | None:
    try:
        return ajuste_final.identidad(persistencia.cargar(RAIZ / "artefactos"))
    except FileNotFoundError:
        return None


def render() -> None:
    st.title("Entrenamiento")
    st.caption("Registro de experimentos y entrenamiento de una configuración.")

    _modelo_activo()
    st.divider()

    reg = _registro()
    if reg is None:
        st.warning("Todavía no hay registro de experimentos. Ejecute "
                   "`python ejecutar.py fase3` para generarlo.")
    else:
        _mostrar_registro(reg)
        st.divider()

    _entrenar_en_vivo()
