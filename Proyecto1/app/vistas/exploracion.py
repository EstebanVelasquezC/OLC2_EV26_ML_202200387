"""Vista Exploracion: analisis exploratorio de datos.

Cubre los cuatro minimos del requisito B.1 del enunciado: dimensiones, tipos,
faltantes y duplicados; distribucion de la objetivo por mapa y estrategia con
descriptivas de las numericas; correlaciones, categorias y comparacion por
clase; e interpretacion de patrones, redundancias y sesgos.

Todo se calcula sobre los datos cargados en el momento, no son imagenes
estaticas. Por defecto se analiza el conjunto de **entrenamiento**: el
enunciado exige que el EDA que guia decisiones del modelo se haga sobre el,
porque mirar validacion o prueba para decidir que variables conservar
contaminaria esa decision con datos que despues sirven para medir.
"""

from __future__ import annotations

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from app import estado as est
from src import eda
from src.reportes import tabla_fuentes

matplotlib.use("Agg")

# Gris medio: legible tanto sobre fondo claro como oscuro, de modo que las
# figuras no haya que rehacerlas al cambiar de tema.
TINTA = "#8a8a8a"
COLOR_0 = "#4C8BD9"
COLOR_1 = "#D9654C"


def _figura(ancho=7.0, alto=3.2):
    fig, ax = plt.subplots(figsize=(ancho, alto))
    fig.patch.set_alpha(0)
    ax.set_facecolor("none")
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("bottom", "left"):
        ax.spines[lado].set_color(TINTA)
    ax.tick_params(colors=TINTA, labelsize=8)
    ax.xaxis.label.set_color(TINTA)
    ax.yaxis.label.set_color(TINTA)
    return fig, ax


def _tabla(df: pd.DataFrame, max_filas: int = 14, estirar: bool | None = None):
    if estirar is None:
        estirar = len(df.columns) > 5
    alto = "content" if 0 < len(df) <= max_filas else None
    kw = {"width": "stretch" if estirar else "content", "hide_index": True}
    if alto:
        kw["height"] = alto
    st.dataframe(df, **kw)


# --------------------------------------------------------------------------
def _elegir_conjunto(conjuntos: dict) -> tuple:
    nombres = ["entrenamiento", "validacion", "prueba"]
    elegido = st.radio(
        "Conjunto a analizar", nombres, horizontal=True,
        help="El EDA que guía decisiones del modelo debe hacerse sobre "
             "entrenamiento.")
    if elegido != "entrenamiento":
        st.warning(
            f"Está viendo **{elegido}**. Esta vista es solo descriptiva: "
            "ninguna decisión sobre variables, transformaciones o modelos "
            "puede tomarse mirando este conjunto, porque después se usa para "
            "medir y la métrica dejaría de ser honesta.")
    return elegido, conjuntos[elegido]


def _dimensiones(train: pd.DataFrame) -> None:
    st.subheader("Dimensiones y calidad")
    r = eda.resumen_general(train)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Estados", f"{r['estados']:,}")
    c2.metric("Partidas", f"{r['partidas']:,}")
    c3.metric("Columnas", f"{r['columnas']} ({r['numericas']} num.)")
    c4.metric("Celdas faltantes", f"{r['pct_celdas_faltantes']}%")

    st.caption(
        f"{r['filas_con_algun_faltante']:,} estados tienen al menos un valor "
        f"faltante y {r['estados_duplicados']} claves están duplicadas.")

    tipos = eda.tipos_y_faltantes(train)
    con_faltantes = tipos[tipos["faltantes"] > 0]

    izq, der = st.columns([3, 2], gap="large")
    with izq:
        st.caption("Tipos y valores faltantes por columna:")
        _tabla(tipos, max_filas=12, estirar=True)
    with der:
        if con_faltantes.empty:
            st.success("Ninguna columna tiene valores faltantes.")
        else:
            st.caption("Columnas con faltantes:")
            st.bar_chart(con_faltantes.set_index("columna")["pct_faltantes"],
                         height=260, horizontal=True)


def _por_fuente() -> None:
    """B.1 pide faltantes y duplicados por fuente. Esto mira los archivos tal
    como llegaron, antes de integrar: una vez unidas las fuentes en un estado
    por fila ya no se puede saber de cual venia cada nulo."""
    st.subheader("Calidad por fuente, antes de integrar")
    st.caption(
        "Las cifras de arriba describen el conjunto ya integrado y limpio. "
        "Estas describen los seis archivos como llegaron: es el punto de "
        "partida contra el que se mide todo lo demás.")

    e = est.procesar(str(est.DIR_RAW_POR_DEFECTO))
    completa = tabla_fuentes(e.auditoria)
    compacta = (completa[["fuente", "filas", "duplicados_exactos",
                          "filas_tras_deduplicar", "colisiones_clave",
                          "nulos_totales", "violaciones_totales"]]
                .rename(columns={"duplicados_exactos": "duplicados",
                                 "filas_tras_deduplicar": "tras dedup.",
                                 "colisiones_clave": "colisiones",
                                 "nulos_totales": "nulos",
                                 "violaciones_totales": "violaciones"}))
    _tabla(compacta, estirar=True)

    dup = int(completa["duplicados_exactos"].sum())
    col = int(completa["colisiones_clave"].sum())
    st.caption(
        f"{dup:,} filas repetidas enteras y {col} colisiones de clave. "
        "Que no haya colisiones es lo que permite deduplicar sin decidir cuál "
        "de dos versiones de la misma clave conservar.")


def _objetivo(train: pd.DataFrame) -> None:
    st.subheader("Variable objetivo")
    d = eda.distribucion_objetivo(train)

    c1, c2, c3 = st.columns(3)
    c1.metric("Negativos", f"{d['negativos']:,}")
    c2.metric("Positivos", f"{d['positivos']:,}")
    c3.metric("Tasa positiva", f"{d['tasa_positiva']:.2%}")

    st.info(
        f"Un clasificador que siempre prediga la clase mayoritaria alcanzaría "
        f"{d['base_mayoritaria']:.2%} de Accuracy sin aprender nada. Es la "
        "referencia contra la que hay que leer cualquier métrica.")

    izq, der = st.columns(2, gap="large")
    for col, (nombre, contenedor) in zip(("mapa_id", "estrategia"),
                                         [("mapa", izq), ("estrategia", der)]):
        if col not in train.columns:
            continue
        with contenedor:
            g = eda.objetivo_por(train, col)
            st.caption(f"Tasa de positivos por {nombre}:")
            st.bar_chart(g.set_index(col)["tasa_positiva"], height=240,
                         horizontal=True)
            _tabla(g[[col, "partidas", "estados", "tasa_positiva"]])


def _numericas(train: pd.DataFrame) -> None:
    st.subheader("Variables numéricas")

    desc = eda.descriptivas(train)
    with st.expander("Medidas descriptivas de todas las numéricas"):
        _tabla(desc, max_filas=40, estirar=True)

    numericas = eda.columnas_numericas(train)
    comp = eda.comparacion_por_clase(train)
    sugerida = comp.iloc[0]["columna"] if len(comp) else numericas[0]

    col = st.selectbox("Histograma por clase", numericas,
                       index=numericas.index(sugerida))
    y = train["pierde_vida"].astype(int)
    v = train[col].astype("float64")

    izq, der = st.columns([3, 2], gap="large")
    with izq:
        fig, ax = _figura()
        datos = [v[y == 0].dropna(), v[y == 1].dropna()]
        bins = min(30, max(5, int(v.nunique())))
        ax.hist(datos, bins=bins, density=True, label=["no pierde", "pierde"],
                color=[COLOR_0, COLOR_1])
        leg = ax.legend(frameon=False, fontsize=8)
        for t in leg.get_texts():
            t.set_color(TINTA)
        ax.set_xlabel(col)
        ax.set_ylabel("densidad")
        st.pyplot(fig, width="stretch")
        plt.close(fig)
    with der:
        fila = comp[comp["columna"] == col]
        if not fila.empty:
            f = fila.iloc[0]
            st.metric("d de Cohen", f"{f['d_de_cohen']:.3f}")
            st.caption(
                f"Media en la clase 0: **{f['media_clase_0']}**  ·  "
                f"en la clase 1: **{f['media_clase_1']}**.")
            magnitud = abs(f["d_de_cohen"])
            lectura = ("separación fuerte" if magnitud >= 0.8 else
                       "separación moderada" if magnitud >= 0.5 else
                       "separación débil" if magnitud >= 0.2 else
                       "prácticamente no separa las clases")
            st.caption(f"Es una **{lectura}**.")
        st.caption(
            "Se usa la densidad y no el conteo porque las clases tienen "
            "tamaños distintos: con conteos, la clase mayoritaria domina "
            "cualquier gráfico.")


def _comparacion_por_clase(train: pd.DataFrame) -> None:
    st.subheader("Qué separa las clases")
    st.caption(
        "Diferencia de medias estandarizada (d de Cohen). Se estandariza "
        "porque las variables están en unidades distintas: una diferencia de 2 "
        "en puntuación y una de 2 en vidas no son comparables.")

    comp = eda.comparacion_por_clase(train).dropna(subset=["d_de_cohen"])
    top = comp.head(15).set_index("columna")["d_de_cohen"]

    izq, der = st.columns([3, 2], gap="large")
    with izq:
        st.bar_chart(top, height=380, horizontal=True)
    with der:
        _tabla(comp.head(15), max_filas=15, estirar=True)


def _correlaciones(train: pd.DataFrame) -> None:
    st.subheader("Correlaciones y redundancias")

    umbral = st.slider("Umbral de redundancia (|r|)", 0.70, 1.00, 0.90, 0.01)
    pares = eda.pares_redundantes(train, umbral=umbral)

    if pares.empty:
        st.success(f"Ningún par de variables supera |r| = {umbral:.2f}.")
    else:
        st.warning(
            f"{len(pares)} par(es) con |r| ≥ {umbral:.2f}. Dos variables casi "
            "intercambiables aportan la misma información: conservar ambas "
            "infla la dimensionalidad sin ganancia.")
        _tabla(pares, max_filas=12)

    num = eda.columnas_numericas(train)
    elegidas = st.multiselect(
        "Variables en el mapa de calor", num,
        default=num[:12],
        help="Con las 33 numéricas a la vez el mapa es ilegible.")
    if len(elegidas) < 2:
        st.info("Elija al menos dos variables.")
        return

    corr = train[elegidas].astype("float64").corr()
    fig, ax = _figura(ancho=7.0, alto=0.42 * len(elegidas) + 1.2)
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(elegidas)))
    ax.set_xticklabels(elegidas, rotation=90, fontsize=7, color=TINTA)
    ax.set_yticks(range(len(elegidas)))
    ax.set_yticklabels(elegidas, fontsize=7, color=TINTA)
    cb = fig.colorbar(im, ax=ax, fraction=0.035)
    cb.ax.tick_params(colors=TINTA, labelsize=7)
    cb.outline.set_edgecolor(TINTA)
    fig.tight_layout()
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def _categorias(train: pd.DataFrame) -> None:
    st.subheader("Categorías")
    cat = eda.analisis_categorias(train)
    if cat.empty:
        st.info("No hay columnas categóricas.")
        return
    columnas = sorted(cat["columna"].unique())
    elegidas = st.multiselect("Columnas", columnas,
                              default=[c for c in ("estrategia", "direccion",
                                                   "blinky_estado")
                                       if c in columnas] or columnas[:3])
    sub = cat[cat["columna"].isin(elegidas)]
    _tabla(sub, max_filas=20, estirar=True)


def _interpretacion(train: pd.DataFrame) -> None:
    st.subheader("Interpretación")

    sesgo = eda.senales_de_sesgo(train)
    comp = eda.comparacion_por_clase(train).dropna(subset=["d_de_cohen"])
    pares = eda.pares_redundantes(train, umbral=0.99)
    ruido = eda.utilidad_del_ruido_declarado(train)

    st.markdown("**Patrones.**")
    if len(comp):
        top = comp.head(3)
        lineas = [f"`{r.columna}` (d = {r.d_de_cohen:+.2f})"
                  for r in top.itertuples(index=False)]
        st.markdown(
            "Las variables que más separan las clases son "
            + ", ".join(lineas) + ". Es coherente con el problema: lo que "
            "anticipa la muerte es tener un fantasma no vulnerable cerca y no "
            "tener poder activo.")

    st.markdown("**Redundancias.**")
    if pares.empty:
        st.markdown("No se detectaron pares con |r| ≥ 0.99.")
    else:
        st.markdown(
            f"{len(pares)} pares son prácticamente la misma variable. No son "
            "correlaciones altas por casualidad: son identidades aritméticas "
            "entre una columna de estado y su contador de eventos "
            "(por ejemplo `vidas + ev_muerte_previos = 3`). Conservar ambos "
            "lados no aporta nada; cuál se descarta se decide en la selección "
            "de características.")
        _tabla(pares)

    st.markdown("**Sesgos a vigilar.**")
    _tabla(sesgo)
    if len(sesgo):
        peor = sesgo.loc[sesgo["rango"].idxmax()]
        st.markdown(
            f"La dificultad depende de `{peor['agrupacion']}`: la tasa de "
            f"positivos va de {peor['tasa_minima']:.2%} a "
            f"{peor['tasa_maxima']:.2%}, un rango de {peor['rango']:.2%}. "
            "Es información útil para el modelo, pero también algo a vigilar: "
            "si la partición dejara los grupos mal repartidos, la métrica se "
            "desplazaría sin que el modelo hubiera cambiado.")

    if len(ruido):
        st.markdown("**El ruido declarado, medido.**")
        peor_ruido = float(ruido["efecto"].max())
        mejor_senal = float(comp["d_de_cohen"].abs().max()) if len(comp) else 1.0
        st.markdown(
            f"El diccionario declara que las columnas de `game_metadata` no "
            f"afectan el juego. Medido sobre entrenamiento, su efecto máximo "
            f"es {peor_ruido:.4f}, frente a {mejor_senal:.2f} de la mejor "
            "variable. Esa es la evidencia cuantitativa para descartarlas, en "
            "lugar de hacerlo porque el enunciado lo dice.")
        _tabla(ruido)


def render() -> None:
    st.title("Exploración")
    st.caption("Estadísticas, distribuciones, correlaciones y comparaciones, "
               "calculadas sobre los datos cargados.")

    conjuntos, _ = est.datos_de_modelado(str(est.DIR_RAW_POR_DEFECTO))
    if conjuntos is None:
        st.error("No se pudo preparar el conjunto de modelado. Revise la vista "
                 "Datos.")
        st.stop()

    nombre, datos = _elegir_conjunto(conjuntos)
    st.caption(f"Analizando **{nombre}**: {len(datos):,} estados de "
               f"{datos['partida_id'].nunique():,} partidas.")

    st.divider()
    _dimensiones(datos)
    st.divider()
    _por_fuente()
    st.divider()
    _objetivo(datos)
    st.divider()
    _numericas(datos)
    st.divider()
    _comparacion_por_clase(datos)
    st.divider()
    _correlaciones(datos)
    st.divider()
    _categorias(datos)
    st.divider()
    _interpretacion(datos)
