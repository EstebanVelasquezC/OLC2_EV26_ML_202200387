"""Vista Evaluacion: metricas, matriz de confusion, comparativas y exportacion.

D.1 la define asi, y C.3 fija el contenido: las cinco metricas sobre la clase
positiva, matriz de confusion, distribucion de clases, comparacion con la base
mayoritaria, interpretacion de falsos positivos y negativos, justificacion del
umbral en validacion, la tabla de los tres modelos por las cuatro etapas,
analisis de errores por mapa o estrategia, y exportacion CSV/PDF.

La vista **lee** lo que `ejecutar.py fase4` ya calculo. No recalcula metricas de
prueba desde el navegador a proposito: la prueba se evalua una sola vez, y una
vista que la recalculara en cada recarga invitaria a mirarla repetidamente, que
es justo lo que la reserva del conjunto de prueba pretende evitar.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src import evaluacion as ev
from src import persistencia

RAIZ = Path(__file__).resolve().parents[2]
DIR_REPORTES = RAIZ / "reportes"
NOMBRES = {"regresion_logistica": "Regresión logística",
           "arbol_decision": "Árbol de decisión",
           "random_forest": "Random Forest"}


def _leer(nombre: str) -> pd.DataFrame | None:
    ruta = DIR_REPORTES / nombre
    if not ruta.exists():
        return None
    return pd.read_csv(ruta)


def _tabla(df: pd.DataFrame, indice: bool = False) -> None:
    st.dataframe(df, width="stretch", hide_index=not indice)


def _descargar(df: pd.DataFrame, nombre: str, etiqueta: str, clave: str) -> None:
    st.download_button(etiqueta, df.to_csv(index=False).encode("utf-8"),
                       nombre, "text/csv", key=clave)


def _modelo_activo() -> None:
    try:
        art = persistencia.cargar(RAIZ / "artefactos")
    except FileNotFoundError:
        st.warning("No hay modelo persistido. Ejecute `python ejecutar.py fase4`.")
        return
    md = art.metadatos
    st.caption(
        f"Modelo activo: **{NOMBRES.get(md['modelo'], md['modelo'])}** · "
        f"configuración {md['configuracion']} (`{md['parametros']}`) · etapa "
        f"{md['etapa']} · umbral **{art.umbral:.2f}** elegido por "
        f"{md['criterio_umbral']} · ajustado con "
        f"{md['entrenado_con_estados']:,} estados de "
        f"{md['entrenado_con_partidas']:,} partidas.")


def _metricas_y_base() -> None:
    m = _leer("fase4_metricas.csv")
    if m is None:
        st.warning("Faltan las métricas. Ejecute `python ejecutar.py fase4`.")
        return
    st.subheader("Métricas sobre prueba, frente al clasificador base")
    st.caption("La base mayoritaria predice siempre la clase mayoritaria: su "
               "exactitud es alta y engañosa porque no detecta ni un positivo. "
               "Por eso la comparación es por F1 y ROC-AUC.")
    _tabla(m.round(4))
    _descargar(m, "fase4_metricas.csv", "Descargar métricas (CSV)", "dl_metricas")


def _matriz() -> None:
    ruta = DIR_REPORTES / "fase4_matriz_confusion.csv"
    if not ruta.exists():
        return
    mc = pd.read_csv(ruta, index_col=0)
    st.subheader("Matriz de confusión")
    _tabla(mc.reset_index().rename(columns={"index": ""}))

    interp = ev.interpretar_errores(mc)
    c1, c2 = st.columns(2)
    c1.metric("Falsos positivos", f"{interp['falsos_positivos']:,}")
    c2.metric("Falsos negativos", f"{interp['falsos_negativos']:,}")
    st.markdown(f"- **Falso positivo.** {interp['falso_positivo']}")
    st.markdown(f"- **Falso negativo.** {interp['falso_negativo']}")
    if interp["razon_fn_sobre_fp"] is not None:
        st.caption(
            f"Hay {interp['razon_fn_sobre_fp']} falsos negativos por cada falso "
            f"positivo: el modelo se equivoca avisando de más, que en esta "
            f"aplicación es la dirección menos mala.")
    _descargar(mc.reset_index(), "fase4_matriz_confusion.csv",
               "Descargar matriz (CSV)", "dl_matriz")


def _distribucion() -> None:
    d = _leer("fase4_distribucion_clases.csv")
    if d is None:
        return
    st.subheader("Distribución de clases y tamaños reales")
    _tabla(d.round(4))


def _umbral() -> None:
    t = _leer("fase4_umbral_validacion.csv")
    if t is None:
        return
    st.subheader("Umbral de decisión, elegido en validación")
    elegido = t.loc[t["f1"].idxmax()]
    c1, c2, c3 = st.columns(3)
    c1.metric("Umbral elegido", f"{elegido['umbral']:.2f}")
    c2.metric("F1 en ese umbral", f"{elegido['f1']:.4f}")
    c3.metric("F1 en 0.50",
              f"{t.loc[t['umbral'] == 0.50, 'f1'].iloc[0]:.4f}")

    st.caption(
        "El ROC-AUC es idéntico en los 91 umbrales evaluados: el umbral mueve "
        "dónde se corta, no la capacidad del modelo para ordenar los estados "
        "por riesgo. Y la curva de F1 es plana, así que el umbral elegido no "
        "es apreciablemente mejor que 0.50; lo útil de la tabla es la curva de "
        "intercambio entre precisión y sensibilidad.")

    grafico = t.set_index("umbral")[["precision", "sensibilidad", "f1"]]
    st.line_chart(grafico, height=260)
    with st.expander("Ver la tabla completa de umbrales"):
        _tabla(t.round(4))
    _descargar(t, "fase4_umbral_validacion.csv", "Descargar barrido (CSV)",
               "dl_umbral")


def _etapas() -> None:
    e = _leer("fase3_etapas.csv")
    if e is None:
        return
    st.subheader("Los tres modelos por las cuatro etapas")
    st.caption("F1 de validación cruzada agrupada. E1 preprocesamiento básico, "
               "E2 limpieza ampliada, E3 selección, E4 ingeniería más ajuste.")
    _tabla(e.round(4))
    _descargar(e, "fase3_etapas.csv", "Descargar etapas (CSV)", "dl_etapas")


def _errores() -> None:
    st.subheader("Análisis de errores")
    st.caption("Sobre validación, que es donde está permitido mirar para sacar "
               "conclusiones. La prueba se reporta una sola vez.")
    c1, c2 = st.columns(2)
    for col, arch, titulo, clave in (
            (c1, "fase4_errores_por_mapa.csv", "Por mapa", "dl_err_mapa"),
            (c2, "fase4_errores_por_estrategia.csv", "Por estrategia",
             "dl_err_est")):
        t = _leer(arch)
        if t is None:
            continue
        with col:
            st.markdown(f"**{titulo}**")
            st.dataframe(t.round(4), width="stretch", hide_index=True)
            _descargar(t, arch, f"Descargar {titulo.lower()} (CSV)", clave)

    mapa = _leer("fase4_errores_por_mapa.csv")
    if mapa is not None and len(mapa) == 5:
        peor = mapa.iloc[0]
        letal = mapa.loc[mapa["tasa_real"].idxmax()]
        if peor["mapa_id"] != letal["mapa_id"]:
            st.info(
                f"**{letal['mapa_id']}** es el mapa más letal (tasa real "
                f"{letal['tasa_real']:.4f}) pero **{peor['mapa_id']}** es el "
                f"más difícil de predecir (tasa de error "
                f"{peor['tasa_de_error']:.4f}). Letalidad y predictibilidad no "
                f"son lo mismo.")


def _exportar_pdf() -> None:
    st.subheader("Exportación")
    st.caption("Los CSV se descargan en cada sección. El PDF reúne el reporte "
               "de evaluación completo.")
    ruta = DIR_REPORTES / "fase4_evaluacion.pdf"
    if ruta.exists():
        st.download_button("Descargar reporte de evaluación (PDF)",
                           ruta.read_bytes(), "fase4_evaluacion.pdf",
                           "application/pdf", key="dl_pdf")
    else:
        st.caption("Todavía no se generó el PDF. Se crea con "
                   "`python ejecutar.py fase4`.")
    md = DIR_REPORTES / "fase4_evaluacion.md"
    if md.exists():
        with st.expander("Ver el reporte de evaluación en Markdown"):
            st.markdown(md.read_text(encoding="utf-8"))


def render() -> None:
    st.title("Evaluación")
    st.caption("Métricas, matriz de confusión, comparativas y exportación.")
    _modelo_activo()
    st.divider()
    _metricas_y_base()
    st.divider()
    _matriz()
    st.divider()
    _distribucion()
    st.divider()
    _umbral()
    st.divider()
    _etapas()
    st.divider()
    _errores()
    st.divider()
    _exportar_pdf()
