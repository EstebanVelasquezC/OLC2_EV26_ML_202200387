"""Division en entrenamiento, validacion y prueba por partida completa.

Requisito C del enunciado y criterio "particiones agrupadas" de la rubrica.

Tres propiedades que el modulo garantiza y que las pruebas verifican:

  1. Ninguna partida aparece en mas de un conjunto. Los estados de una misma
     partida son consecutivos y se parecen muchisimo entre si; si unos cayeran
     en entrenamiento y otros en prueba, el modelo estaria evaluandose sobre
     situaciones que practicamente ya vio, y la metrica seria optimista.
  2. La division se congela en disco. Las cuatro etapas experimentales deben
     compararse sobre las mismas particiones; si cada corrida reparticionara,
     las diferencias entre etapas incluirian el ruido del reparto.
  3. La proporcion de positivos queda pareja entre los tres conjuntos.

Sobre el punto 3: la tasa de positivos varia mucho de una partida a otra
(media 0.376, desviacion 0.146), asi que un reparto puramente aleatorio puede
dejar la prueba casi un punto porcentual por debajo del entrenamiento, y el
valor exacto depende de la semilla. Se estratifica por el decil de tasa de
positivos de cada partida, lo que mantiene los tres conjuntos comparables sin
mirar un solo estado individual: la estratificacion usa una propiedad agregada
de la partida, que es la unidad que se reparte.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

CONJUNTOS = ("entrenamiento", "validacion", "prueba")


@dataclass
class ReporteParticion:
    semilla: int
    proporciones: dict
    resumen: pd.DataFrame = field(default_factory=pd.DataFrame)
    solapamientos: int = 0
    notas: list = field(default_factory=list)


def _deciles_de_tasa(tasas: pd.Series, n_bins: int = 10) -> pd.Series:
    """Agrupa las partidas por su tasa de positivos.

    Se usa `rank(method="first")` antes de cortar porque muchas partidas
    comparten exactamente la misma tasa y `qcut` fallaria con bordes
    duplicados.
    """
    return pd.qcut(tasas.rank(method="first"), q=n_bins, labels=False)


def dividir(dataset: pd.DataFrame, semilla: int,
            proporciones: dict | None = None) -> tuple:
    """Devuelve (asignacion por partida, ReporteParticion).

    La asignacion es un DataFrame con `partida_id` y `conjunto`; se guarda en
    disco y es la unica fuente de verdad del reparto a partir de aqui.
    """
    # El bloque `particiones` del config tambien trae `agrupar_por`, que no
    # es una proporcion: se toman solo las tres claves de conjunto.
    por_defecto = {"entrenamiento": 0.70, "validacion": 0.15, "prueba": 0.15}
    proporciones = {c: float((proporciones or {}).get(c, por_defecto[c]))
                    for c in CONJUNTOS}
    suma = sum(proporciones.values())
    if abs(suma - 1.0) > 1e-6:
        raise ValueError(f"Las proporciones suman {suma}, deben sumar 1")
    etiqueta = dataset["pierde_vida"].astype(int)

    por_partida = (dataset.assign(_y=etiqueta)
                   .groupby("partida_id")["_y"]
                   .agg(filas="size", positivos="sum"))
    por_partida["tasa"] = por_partida["positivos"] / por_partida["filas"]
    por_partida["estrato"] = _deciles_de_tasa(por_partida["tasa"])

    rng = np.random.default_rng(semilla)
    asignado = {}

    for _, grupo in por_partida.groupby("estrato"):
        ids = grupo.index.to_numpy().copy()
        rng.shuffle(ids)
        n = len(ids)
        corte_tr = int(round(n * proporciones["entrenamiento"]))
        corte_va = corte_tr + int(round(n * proporciones["validacion"]))
        for nombre, trozo in zip(CONJUNTOS,
                                 (ids[:corte_tr], ids[corte_tr:corte_va],
                                  ids[corte_va:])):
            for pid in trozo:
                asignado[pid] = nombre

    asignacion = (pd.Series(asignado, name="conjunto")
                  .rename_axis("partida_id").reset_index())

    rep = ReporteParticion(semilla=semilla, proporciones=proporciones)
    rep.resumen = _resumir(dataset, asignacion, etiqueta)
    rep.solapamientos = int(asignacion["partida_id"].duplicated().sum())
    rep.notas.append(
        "El reparto se hace por partida completa: ninguna partida aparece en "
        "mas de un conjunto. Repartir por filas pondria estados casi identicos "
        "de la misma partida a ambos lados y la metrica seria optimista.")
    rep.notas.append(
        f"Estratificado por el decil de tasa de positivos de cada partida "
        f"(semilla {semilla}). La tasa varia mucho entre partidas, y sin "
        "estratificar el reparto deja los conjuntos con tasas distintas segun "
        "la semilla.")
    rep.notas.append(
        "La asignacion se guarda en disco y no se recalcula: las cuatro etapas "
        "experimentales deben compararse sobre las mismas particiones.")
    return asignacion, rep


def _resumir(dataset: pd.DataFrame, asignacion: pd.DataFrame,
             etiqueta: pd.Series) -> pd.DataFrame:
    d = dataset[["partida_id"]].assign(_y=etiqueta).merge(
        asignacion, on="partida_id", how="left")
    filas = []
    for nombre in CONJUNTOS:
        sub = d[d["conjunto"] == nombre]
        filas.append({
            "conjunto": nombre,
            "partidas": int(sub["partida_id"].nunique()),
            "estados": len(sub),
            "pct_estados": round(100 * len(sub) / len(d), 2),
            "positivos": int(sub["_y"].sum()),
            "tasa_positiva": round(float(sub["_y"].mean()), 4),
        })
    return pd.DataFrame(filas)


def aplicar(dataset: pd.DataFrame, asignacion: pd.DataFrame) -> dict:
    """Devuelve {conjunto: subconjunto del dataset}."""
    d = dataset.merge(asignacion, on="partida_id", how="left", validate="many_to_one")
    faltantes = int(d["conjunto"].isna().sum())
    if faltantes:
        raise ValueError(f"{faltantes} estados sin conjunto asignado")
    return {n: d[d["conjunto"] == n].drop(columns="conjunto") for n in CONJUNTOS}


def validacion_cruzada(entrenamiento: pd.DataFrame, pliegues: int = 3,
                       semilla: int | None = None):
    """Pliegues de validacion cruzada agrupados por partida.

    El enunciado exige validacion cruzada agrupada por partida con al menos
    tres particiones. `StratifiedGroupKFold` mantiene juntas las filas de una
    misma partida y ademas equilibra la proporcion de positivos entre
    pliegues, que es la combinacion que pide el problema: agrupar evita la
    fuga, estratificar evita que un pliegue salga con una tasa muy distinta.

    Devuelve el iterador de (indices_entrenamiento, indices_validacion).
    """
    from sklearn.model_selection import StratifiedGroupKFold

    if pliegues < 3:
        raise ValueError("El enunciado exige al menos tres pliegues")

    y = entrenamiento["pierde_vida"].astype(int)
    grupos = entrenamiento["partida_id"]
    # shuffle=False mantiene el reparto determinista sin depender de la
    # semilla; el orden de las filas ya viene fijado por el dataset en disco.
    cv = StratifiedGroupKFold(n_splits=pliegues, shuffle=False)
    return cv.split(entrenamiento, y, groups=grupos)
