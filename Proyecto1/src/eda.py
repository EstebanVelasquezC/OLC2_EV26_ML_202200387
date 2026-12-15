"""Analisis exploratorio, calculado sobre el conjunto de entrenamiento.

Requisito B.1 del enunciado. Cubre sus cuatro minimos: dimensiones, tipos,
faltantes y duplicados; distribucion de la objetivo por mapa y estrategia con
descriptivas de las numericas; correlaciones, categorias y comparacion por
clase; e insumos para interpretar patrones, redundancias y sesgos.

**Solo entrenamiento.** El enunciado lo exige para el EDA que guia decisiones
del modelo. Mirar validacion o prueba para decidir que variables conservar o
como transformarlas es fuga: la decision quedaria contaminada por datos que
despues se usan para medir. Por eso todas las funciones reciben el conjunto de
entrenamiento y ninguna toca los otros dos.

Nada se calcula aqui dos veces de forma distinta a como lo hace la interfaz:
la vista Exploracion llama a estas mismas funciones.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src import esquema

# Columnas que describen el estado pero no son candidatas a predictor.
NO_PREDICTORAS = ("partida_id", "turno", "pierde_vida")

# Ruido declarado por el diccionario. Se analiza para poder descartarlo con
# evidencia, no para usarlo.
RUIDO_DECLARADO = ("tema_visual", "volumen", "resolucion", "control",
                   "codigo_sesion", "ruido_aleatorio", "idioma")


def columnas_numericas(df: pd.DataFrame) -> list:
    return [c for c in df.columns
            if c not in NO_PREDICTORAS
            and pd.api.types.is_numeric_dtype(df[c])]


def columnas_categoricas(df: pd.DataFrame) -> list:
    return [c for c in df.columns
            if c not in NO_PREDICTORAS
            and not pd.api.types.is_numeric_dtype(df[c])]


# --------------------------------------------------------------------------
# B.1.1 Dimensiones, tipos, faltantes y duplicados
# --------------------------------------------------------------------------
def resumen_general(train: pd.DataFrame) -> dict:
    return {
        "estados": len(train),
        "partidas": int(train["partida_id"].nunique()),
        "columnas": len(train.columns),
        "numericas": len(columnas_numericas(train)),
        "categoricas": len(columnas_categoricas(train)),
        "celdas_faltantes": int(train.isna().sum().sum()),
        "pct_celdas_faltantes": round(
            100 * train.isna().sum().sum() / (len(train) * len(train.columns)), 3),
        "filas_con_algun_faltante": int(train.isna().any(axis=1).sum()),
        "estados_duplicados": int(train.duplicated(
            subset=["partida_id", "turno"]).sum()),
    }


def tipos_y_faltantes(train: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for col in train.columns:
        nulos = int(train[col].isna().sum())
        filas.append({
            "columna": col,
            "tipo": str(train[col].dtype),
            "distintos": int(train[col].nunique(dropna=True)),
            "faltantes": nulos,
            "pct_faltantes": round(100 * nulos / len(train), 2),
        })
    return pd.DataFrame(filas).sort_values(
        "pct_faltantes", ascending=False).reset_index(drop=True)


# --------------------------------------------------------------------------
# B.1.2 Variable objetivo, por mapa y por estrategia
# --------------------------------------------------------------------------
def distribucion_objetivo(train: pd.DataFrame) -> dict:
    y = train["pierde_vida"].astype(int)
    return {
        "negativos": int((y == 0).sum()),
        "positivos": int((y == 1).sum()),
        "tasa_positiva": round(float(y.mean()), 4),
        "base_mayoritaria": round(float(max(y.mean(), 1 - y.mean())), 4),
    }


def objetivo_por(train: pd.DataFrame, columna: str) -> pd.DataFrame:
    """Tasa de positivos desglosada por una categoria.

    Se reporta tambien el numero de partidas, no solo de estados: una
    diferencia de tasa sostenida por pocas partidas es mucho mas fragil.
    """
    y = train["pierde_vida"].astype(int)
    g = (train.assign(_y=y).groupby(columna, dropna=False)
         .agg(estados=("_y", "size"), positivos=("_y", "sum"),
              partidas=("partida_id", "nunique")))
    g["tasa_positiva"] = (g["positivos"] / g["estados"]).round(4)
    return g.reset_index().sort_values("tasa_positiva", ascending=False)


def descriptivas(train: pd.DataFrame) -> pd.DataFrame:
    num = columnas_numericas(train)
    d = train[num].astype("float64").describe().T
    d = d.rename(columns={"25%": "q1", "50%": "mediana", "75%": "q3"})
    d["faltantes"] = train[num].isna().sum().values
    return d.round(3).reset_index(names="columna")


# --------------------------------------------------------------------------
# B.1.3 Correlaciones, categorias y comparacion por clase
# --------------------------------------------------------------------------
def matriz_correlaciones(train: pd.DataFrame) -> pd.DataFrame:
    num = columnas_numericas(train)
    return train[num].astype("float64").corr().round(3)


def pares_redundantes(train: pd.DataFrame, umbral: float = 0.9) -> pd.DataFrame:
    """Pares de variables numericas casi intercambiables.

    El enunciado pide identificar redundancias. Dos variables con correlacion
    muy alta aportan casi la misma informacion, y conservar ambas infla la
    dimensionalidad sin ganancia.
    """
    corr = matriz_correlaciones(train).abs()
    filas = []
    cols = corr.columns
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            r = corr.loc[a, b]
            if pd.notna(r) and r >= umbral:
                filas.append({"variable_a": a, "variable_b": b,
                              "correlacion_abs": round(float(r), 3)})
    return pd.DataFrame(filas).sort_values(
        "correlacion_abs", ascending=False).reset_index(drop=True)


def comparacion_por_clase(train: pd.DataFrame) -> pd.DataFrame:
    """Media de cada numerica por clase, con tamano de efecto.

    Se usa la diferencia de medias estandarizada (d de Cohen) y no la simple
    diferencia, porque las variables estan en unidades distintas: una
    diferencia de 2 en `puntuacion` y una de 2 en `vidas` no son comparables.
    """
    y = train["pierde_vida"].astype(int)
    filas = []
    for col in columnas_numericas(train):
        v = train[col].astype("float64")
        a, b = v[y == 0], v[y == 1]
        if a.notna().sum() < 2 or b.notna().sum() < 2:
            continue
        s = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        d = (b.mean() - a.mean()) / s if s and np.isfinite(s) and s > 0 else np.nan
        filas.append({
            "columna": col,
            "media_clase_0": round(float(a.mean()), 3),
            "media_clase_1": round(float(b.mean()), 3),
            "diferencia": round(float(b.mean() - a.mean()), 3),
            "d_de_cohen": round(float(d), 3) if pd.notna(d) else np.nan,
        })
    out = pd.DataFrame(filas)
    return out.reindex(out["d_de_cohen"].abs().sort_values(
        ascending=False).index).reset_index(drop=True)


def analisis_categorias(train: pd.DataFrame) -> pd.DataFrame:
    """Frecuencia y tasa de positivos de cada categoria."""
    y = train["pierde_vida"].astype(int)
    filas = []
    for col in columnas_categoricas(train):
        for valor, sub in train.assign(_y=y).groupby(col, dropna=False):
            filas.append({
                "columna": col,
                "valor": "(faltante)" if pd.isna(valor) else str(valor),
                "estados": len(sub),
                "pct": round(100 * len(sub) / len(train), 2),
                "tasa_positiva": round(float(sub["_y"].mean()), 4),
            })
    return pd.DataFrame(filas)


# --------------------------------------------------------------------------
# B.1.4 Insumos para la interpretacion
# --------------------------------------------------------------------------
def senales_de_sesgo(train: pd.DataFrame, columnas=("mapa_id", "estrategia")) -> pd.DataFrame:
    """Cuanto varia la tasa de positivos dentro de cada agrupacion.

    Un rango amplio indica que la dificultad depende de esa variable, lo que
    es informacion util para el modelo pero tambien un sesgo a vigilar: si la
    particion dejara los mapas mal repartidos, la metrica se desplazaria.
    """
    filas = []
    for col in columnas:
        if col not in train.columns:
            continue
        g = objetivo_por(train, col)
        filas.append({
            "agrupacion": col,
            "grupos": len(g),
            "tasa_minima": float(g["tasa_positiva"].min()),
            "tasa_maxima": float(g["tasa_positiva"].max()),
            "rango": round(float(g["tasa_positiva"].max()
                                 - g["tasa_positiva"].min()), 4),
        })
    return pd.DataFrame(filas)


def utilidad_del_ruido_declarado(train: pd.DataFrame) -> pd.DataFrame:
    """Tamano de efecto de las columnas que el diccionario declara irrelevantes.

    Se mide para poder descartarlas con evidencia cuantitativa, como pide la
    rubrica, en lugar de hacerlo porque el enunciado lo dice.
    """
    comp = comparacion_por_clase(train).set_index("columna")
    cat = analisis_categorias(train)
    filas = []
    for col in RUIDO_DECLARADO:
        if col in comp.index:
            filas.append({"columna": col, "tipo": "numerica",
                          "efecto": abs(float(comp.loc[col, "d_de_cohen"]))})
        elif col in set(cat["columna"]):
            sub = cat[cat["columna"] == col]
            filas.append({"columna": col, "tipo": "categorica",
                          "efecto": round(float(sub["tasa_positiva"].max()
                                                - sub["tasa_positiva"].min()), 4)})
    return pd.DataFrame(filas)
