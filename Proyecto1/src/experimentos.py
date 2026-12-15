"""Las cuatro etapas experimentales y el registro de resultados.

C.2 exige comparar cuatro etapas "con particiones constantes":

    E1  preprocesamiento basico valido
    E2  limpieza ampliada
    E3  seleccion de caracteristicas
    E4  ingenieria de caracteristicas mas ajuste

Son acumulativas: cada una agrega una capa de trabajo sobre la anterior, de
modo que la diferencia entre dos etapas consecutivas mide el aporte de esa
capa y de ninguna otra. Por eso el modelo se mantiene fijo en su configuracion
base al recorrer E1, E2 y E3, y el ajuste de hiperparametros ocurre solo en E4:
mover los datos y los hiperparametros a la vez haria imposible atribuir una
mejora.

**Particiones constantes.** Las cuatro etapas leen el mismo
`data/processed/particiones.parquet`, congelado en la fase 2. No se vuelve a
repartir en ningun momento. El reparto se decidio por partida completa y
estratificando por la tasa de positivos de cada partida, que depende solo de la
etiqueta; es por tanto independiente de la limpieza, y por eso la misma
asignacion vale para la etapa 1, que trabaja con datos sin limpiar.

**Exclusion de informacion futura.** Ninguna etapa puede introducirla: el
dataset integrado ya excluye los campos finales de partida y
`semilla_simulacion`, y la etiqueta se separa antes de construir la matriz.

**Validacion cruzada agrupada.** El ajuste usa `StratifiedGroupKFold` por
`partida_id` con tres pliegues, de forma que ninguna partida aparece a ambos
lados de un pliegue. El conjunto de prueba no se toca aqui: queda reservado
para el informe final, como pide C.1.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import (accuracy_score, f1_score, precision_score,
                             recall_score, roc_auc_score)

from src import caracteristicas, laberinto, limpieza, modelos, particiones
from src import preprocesamiento as prep
from src import seleccion as sel

RAIZ = Path(__file__).resolve().parents[1]
DIR_DATOS = RAIZ / "data"
PLIEGUES = 3
ETIQUETA = "pierde_vida"

DESCRIPCIONES = {
    "E1": "preprocesamiento basico valido sobre el dataset integrado, sin limpieza",
    "E2": "limpieza ampliada y reconstruccion por identidad",
    "E3": "seleccion de caracteristicas sobre las columnas limpias",
    "E4": "ingenieria de caracteristicas (Manhattan, BFS y derivadas) mas ajuste",
}


@dataclass
class Etapa:
    nombre: str
    descripcion: str
    datos: pd.DataFrame
    columnas: list
    notas: list = field(default_factory=list)


def _resumen_limpieza(rep, rep_identidad: dict) -> str:
    """Una linea con lo que la limpieza ampliada aporta sobre E1."""
    t = rep.tabla()
    def suma(col):
        return int(t[col].sum()) if not t.empty and col in t.columns else 0
    return (f"{suma('corregidos_categoria'):,} categorias normalizadas, "
            f"{suma('corregidos_formato'):,} numeros recuperados de formatos "
            f"mixtos, {suma('corregidos_booleano'):,} booleanos textuales, "
            f"{suma('marcados_faltantes'):,} valores imposibles marcados como "
            f"faltantes y {sum(rep_identidad.values()):,} reconstruidos por "
            f"identidad aritmetica.")


def _objetivo(df: pd.DataFrame) -> pd.Series:
    """La etiqueta llega como texto desde la fase 1 y no se modifica: solo se
    lee. Cualquier valor que no sea 0 o 1 quedaria nulo y se veria aqui."""
    y = pd.to_numeric(df[ETIQUETA], errors="coerce")
    if y.isna().any():
        raise ValueError(f"{int(y.isna().sum())} etiquetas no interpretables")
    return y.astype(int)


def preparar_etapas(semilla: int = modelos.SEMILLA) -> dict:
    """Construye las cuatro etapas sobre el mismo reparto congelado."""
    asignacion = pd.read_parquet(DIR_DATOS / "processed" / "particiones.parquet")
    integrado = pd.read_parquet(DIR_DATOS / "interim" / "estados_integrados.parquet")
    labs = laberinto.cargar(str(DIR_DATOS / "raw"))

    etapas = {}

    # --- E1: lo integrado, sin limpiar -----------------------------------
    etapas["E1"] = Etapa(
        "E1", DESCRIPCIONES["E1"], integrado.copy(),
        [c for c in integrado.columns if c not in prep.NO_PREDICTORAS],
        ["Las columnas llegan como texto; el paso `ANumero` convierte lo que "
         "parsea y deja nulo lo demas. Los formatos mixtos ('5 turnos') y las "
         "categorias mal escritas ('nomral') se pierden o se duplican: eso es "
         "precisamente lo que mide la comparacion con E2."])

    # --- E2: limpieza ampliada -------------------------------------------
    limpio, rep_limpieza = limpieza.limpiar(integrado)
    limpio, rep_identidad = limpieza.reconstruir_por_identidad(limpio, labs)
    etapas["E2"] = Etapa(
        "E2", DESCRIPCIONES["E2"], limpio,
        [c for c in limpio.columns if c not in prep.NO_PREDICTORAS],
        [_resumen_limpieza(rep_limpieza, rep_identidad)])

    # --- E3: seleccion sobre las columnas limpias -------------------------
    # La seleccion se reajusta aqui sobre el entrenamiento de ESTA etapa: usar
    # la de E4, calculada con variables que E3 todavia no tiene, seria mirar
    # hacia adelante.
    train_e2 = particiones.aplicar(limpio, asignacion)["entrenamiento"]
    rep_sel_e3 = sel.seleccionar(train_e2, semilla=semilla)
    etapas["E3"] = Etapa(
        "E3", DESCRIPCIONES["E3"], limpio, list(rep_sel_e3.conservadas),
        [f"{len(rep_sel_e3.conservadas)} variables conservadas de "
         f"{len(train_e2.columns)}; criterio ajustado solo con entrenamiento."])

    # --- E4: ingenieria mas ajuste ---------------------------------------
    con_caract = caracteristicas.ConstructorCaracteristicas(labs).transform(limpio)
    train_e4 = particiones.aplicar(con_caract, asignacion)["entrenamiento"]
    rep_sel_e4 = sel.seleccionar(train_e4, semilla=semilla)
    etapas["E4"] = Etapa(
        "E4", DESCRIPCIONES["E4"], con_caract, list(rep_sel_e4.conservadas),
        [f"{len(caracteristicas.ConstructorCaracteristicas.columnas_creadas())} "
         f"variables construidas; {len(rep_sel_e4.conservadas)} conservadas de "
         f"{len(train_e4.columns)}."])

    for e in etapas.values():
        e.datos = e.datos.merge(asignacion, on="partida_id", how="left")
        if e.datos["conjunto"].isna().any():
            raise ValueError(f"{e.nombre}: hay partidas sin conjunto asignado")

    return etapas


def conjuntos_de(etapa: Etapa) -> dict:
    """Devuelve X, y y grupos por conjunto, con las columnas de la etapa."""
    salida = {}
    for nombre in particiones.CONJUNTOS:
        parte = etapa.datos[etapa.datos["conjunto"] == nombre]
        salida[nombre] = {
            "X": parte[etapa.columnas],
            "y": _objetivo(parte),
            "grupos": parte["partida_id"].to_numpy(),
        }
    return salida


def metricas(y, p, umbral: float = 0.5) -> dict:
    """Las cinco que pide C.3, sobre la clase positiva."""
    pred = (p >= umbral).astype(int)
    return {
        "exactitud": accuracy_score(y, pred),
        "precision": precision_score(y, pred, zero_division=0),
        "sensibilidad": recall_score(y, pred, zero_division=0),
        "f1": f1_score(y, pred, zero_division=0),
        "roc_auc": roc_auc_score(y, p),
    }


def base_mayoritaria(y_entrenamiento, y_evaluacion) -> dict:
    """El clasificador base que exige C.3: predice siempre la clase mayoritaria.

    Su ROC-AUC es 0.5 por definicion —no ordena nada— y su sensibilidad sobre
    la clase positiva es 0. Sirve como piso: un modelo que no lo supere en F1
    no esta aportando nada util.
    """
    clase = int(y_entrenamiento.mode().iloc[0])
    pred = np.full(len(y_evaluacion), clase)
    return {
        "clase_predicha": clase,
        "exactitud": accuracy_score(y_evaluacion, pred),
        "precision": precision_score(y_evaluacion, pred, zero_division=0),
        "sensibilidad": recall_score(y_evaluacion, pred, zero_division=0),
        "f1": f1_score(y_evaluacion, pred, zero_division=0),
        "roc_auc": 0.5,
    }


def evaluar_configuracion(familia: modelos.Familia, cfg: modelos.Configuracion,
                          etapa: Etapa, datos: dict,
                          semilla: int = modelos.SEMILLA,
                          pliegues: int = PLIEGUES) -> dict:
    """Valida cruzado por partida y mide tambien sobre validacion.

    Cada pliegue reconstruye el pipeline con `clone` y lo ajusta solo con su
    parte de entrenamiento: la mediana del imputador, la escala y las
    categorias conocidas salen de ahi y de ningun otro lado.
    """
    tr, va = datos["entrenamiento"], datos["validacion"]
    pipe, tipos = prep.construir(familia.instanciar(cfg, semilla), tr["X"],
                                 familia.escalar)

    X = tr["X"].reset_index(drop=True)
    y = tr["y"].reset_index(drop=True)
    grupos = tr["grupos"]

    # `validacion_cruzada` vive en el modulo de particiones a proposito: es la
    # misma funcion probada en la fase 2, no una reimplementacion aqui.
    cv = particiones.validacion_cruzada(
        pd.DataFrame({"partida_id": grupos, ETIQUETA: y.to_numpy()}),
        pliegues=pliegues)

    por_pliegue, t0 = [], time.perf_counter()
    for idx_tr, idx_va in cv:
        modelo = clone(pipe)
        modelo.fit(X.iloc[idx_tr], y.iloc[idx_tr])
        p = modelo.predict_proba(X.iloc[idx_va])[:, 1]
        por_pliegue.append(metricas(y.iloc[idx_va], p))
    segundos_cv = time.perf_counter() - t0

    t0 = time.perf_counter()
    final = clone(pipe).fit(X, y)
    segundos_ajuste = time.perf_counter() - t0
    p_val = final.predict_proba(va["X"])[:, 1]

    cv_df = pd.DataFrame(por_pliegue)
    fila = {
        "etapa": etapa.nombre,
        "modelo": familia.nombre,
        "configuracion": cfg.etiqueta,
        "parametros": cfg.describir(),
        "semilla": semilla,
        "pliegues": pliegues,
        "variables_entrada": len(etapa.columnas),
        "columnas_tras_preprocesar": final.named_steps["preparar"]
                                     .transform(X.head(2)).shape[1],
        "numericas": len(tipos["numericas"]),
        "categoricas": len(tipos["categoricas"]),
        "segundos_validacion_cruzada": round(segundos_cv, 2),
        "segundos_ajuste_final": round(segundos_ajuste, 2),
    }
    for m in cv_df.columns:
        fila[f"cv_{m}"] = cv_df[m].mean()
        fila[f"cv_{m}_desv"] = cv_df[m].std()
    for m, v in metricas(va["y"], p_val).items():
        fila[f"val_{m}"] = v
    return fila


def correr(semilla: int = modelos.SEMILLA, pliegues: int = PLIEGUES,
           solo: tuple = ("E1", "E2", "E3", "E4"),
           progreso=None) -> tuple:
    """Recorre las etapas y devuelve (registro, notas, base_mayoritaria)."""
    etapas = preparar_etapas(semilla)
    filas, notas, piso = [], {}, {}

    for nombre in solo:
        etapa = etapas[nombre]
        datos = conjuntos_de(etapa)
        notas[nombre] = {"descripcion": etapa.descripcion,
                         "variables": len(etapa.columnas),
                         "notas": etapa.notas}
        if not piso:
            piso = base_mayoritaria(datos["entrenamiento"]["y"],
                                    datos["validacion"]["y"])

        # El ajuste de hiperparametros pertenece a la etapa 4; antes el modelo
        # se mantiene fijo para que la comparacion entre etapas sea limpia.
        for familia in modelos.FAMILIAS:
            cfgs = (familia.configuraciones if nombre == "E4"
                    else (familia.base(),))
            for cfg in cfgs:
                if progreso:
                    progreso(nombre, familia.nombre, cfg.etiqueta)
                filas.append(evaluar_configuracion(familia, cfg, etapa, datos,
                                                   semilla, pliegues))

    return pd.DataFrame(filas), notas, piso
