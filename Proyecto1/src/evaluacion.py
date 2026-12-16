"""Seleccion final, umbral, metricas y analisis de errores.

C.3 pide cinco metricas sobre la clase positiva, matriz de confusion,
distribucion de clases, comparacion con la base mayoritaria, interpretacion de
falsos positivos y negativos, justificacion del criterio de seleccion y del
umbral **en validacion**, y analisis de errores por mapa o estrategia.

Dos reglas que gobiernan todo el modulo:

1. **El umbral se elige en validacion, nunca en prueba.** Barrer umbrales sobre
   prueba y quedarse con el mejor convierte la prueba en un conjunto de ajuste
   y la metrica reportada deja de estimar generalizacion.

2. **El conjunto de prueba se toca una sola vez, al final, sin reajustar nada.**
   `evaluar_prueba` recibe un modelo ya ajustado y un umbral ya elegido; no
   tiene forma de modificar ninguno de los dos.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, precision_recall_curve

from src.experimentos import metricas

# Rejilla de umbrales. Mas fina que esto no cambia la decision y hace el
# reporte ilegible.
UMBRALES = np.round(np.arange(0.05, 0.96, 0.01), 2)


def barrido_de_umbral(y, p) -> pd.DataFrame:
    """Las cinco metricas en cada umbral candidato.

    El ROC-AUC no depende del umbral —mide el ordenamiento— asi que aparece
    constante en la tabla. Se incluye a proposito: ver esa columna plana al
    lado de un F1 que sube y baja es la forma mas directa de entender que el
    umbral no mejora al modelo, solo mueve donde se corta.
    """
    filas = []
    for u in UMBRALES:
        m = metricas(y, p, umbral=float(u))
        m["umbral"] = float(u)
        filas.append(m)
    return pd.DataFrame(filas)[["umbral", "exactitud", "precision",
                                "sensibilidad", "f1", "roc_auc"]]


def elegir_umbral(y_validacion, p_validacion,
                  sensibilidad_minima: float | None = None) -> dict:
    """Elige el umbral maximizando F1 sobre validacion.

    **Por que F1 y no exactitud.** La clase positiva es el 32% de los datos.
    Un umbral alto sube la exactitud acercandose a la base mayoritaria, que
    acierta el 67.5% sin detectar un solo positivo. Optimizar exactitud empuja
    al modelo justo hacia donde deja de servir. F1 equilibra precision y
    sensibilidad sobre la clase que interesa.

    **Por que no un criterio orientado a sensibilidad.** Se evaluo: en esta
    aplicacion un falso negativo (no avisar de una muerte que ocurre) parece
    peor que un falso positivo (avisar de mas). El argumento es razonable, pero
    el enunciado no fija ninguna funcion de costo y fabricar una seria inventar
    un requisito. Por eso el criterio principal es F1 y el umbral orientado a
    sensibilidad se reporta al lado, con su costo en precision a la vista, para
    que la decision quede argumentada en lugar de supuesta.
    """
    tabla = barrido_de_umbral(y_validacion, p_validacion)
    mejor = tabla.loc[tabla["f1"].idxmax()]

    salida = {
        "umbral": float(mejor["umbral"]),
        "criterio": "F1 maximo sobre validacion",
        "f1": float(mejor["f1"]),
        "precision": float(mejor["precision"]),
        "sensibilidad": float(mejor["sensibilidad"]),
        "exactitud": float(mejor["exactitud"]),
        "roc_auc": float(mejor["roc_auc"]),
        "f1_en_0.5": float(tabla.loc[tabla["umbral"] == 0.5, "f1"].iloc[0]),
        "tabla": tabla,
    }

    if sensibilidad_minima is not None:
        suficientes = tabla[tabla["sensibilidad"] >= sensibilidad_minima]
        if not suficientes.empty:
            alt = suficientes.loc[suficientes["precision"].idxmax()]
            salida["alternativa_sensibilidad"] = {
                "sensibilidad_minima": sensibilidad_minima,
                "umbral": float(alt["umbral"]),
                "precision": float(alt["precision"]),
                "sensibilidad": float(alt["sensibilidad"]),
                "f1": float(alt["f1"]),
            }
    return salida


def matriz_confusion(y, p, umbral: float) -> pd.DataFrame:
    pred = (p >= umbral).astype(int)
    vn, fp, fn, vp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return pd.DataFrame(
        [[vn, fp], [fn, vp]],
        index=["real: no pierde (0)", "real: pierde (1)"],
        columns=["predicho: no pierde (0)", "predicho: pierde (1)"])


def distribucion_de_clases(conjuntos: dict) -> pd.DataFrame:
    """La distribucion por conjunto que pide C.3, junto a los tamanos reales."""
    filas = []
    for nombre, d in conjuntos.items():
        y = d["y"]
        filas.append({
            "conjunto": nombre,
            "partidas": int(pd.Series(d["grupos"]).nunique()),
            "estados": len(y),
            "negativos": int((y == 0).sum()),
            "positivos": int((y == 1).sum()),
            "tasa_positivos": float(y.mean()),
        })
    return pd.DataFrame(filas)


def interpretar_errores(mc: pd.DataFrame) -> dict:
    """Traduce la matriz a lo que significa cada error en este problema."""
    vn, fp = int(mc.iloc[0, 0]), int(mc.iloc[0, 1])
    fn, vp = int(mc.iloc[1, 0]), int(mc.iloc[1, 1])
    return {
        "verdaderos_positivos": vp,
        "falsos_positivos": fp,
        "falsos_negativos": fn,
        "verdaderos_negativos": vn,
        "falso_positivo": (
            "Avisa de un riesgo que no se concreta: el jugador habria "
            "sobrevivido esos diez turnos. Cuesta una alarma de mas."),
        "falso_negativo": (
            "No avisa de una muerte que si ocurre. Es el error caro en esta "
            "aplicacion: el propósito del sistema es anticipar ese desenlace."),
        "razon_fn_sobre_fp": round(fn / fp, 3) if fp else None,
    }


def errores_por(datos: pd.DataFrame, y, p, umbral: float,
                columna: str) -> pd.DataFrame:
    """Analisis de errores agrupado por mapa o por estrategia (C.3)."""
    pred = (p >= umbral).astype(int)
    d = pd.DataFrame({
        columna: datos[columna].to_numpy(),
        "real": np.asarray(y),
        "pred": pred,
    })

    filas = []
    for valor, g in d.groupby(columna, dropna=False):
        vn, fp, fn, vp = confusion_matrix(g["real"], g["pred"],
                                          labels=[0, 1]).ravel()
        total = len(g)
        filas.append({
            columna: valor,
            "estados": total,
            "tasa_real": float(g["real"].mean()),
            "sensibilidad": vp / (vp + fn) if (vp + fn) else np.nan,
            "precision": vp / (vp + fp) if (vp + fp) else np.nan,
            "falsos_negativos": int(fn),
            "falsos_positivos": int(fp),
            "tasa_de_error": float((g["real"] != g["pred"]).mean()),
        })
    return pd.DataFrame(filas).sort_values("tasa_de_error", ascending=False)


def evaluar_prueba(artefacto, X_prueba: pd.DataFrame, y_prueba) -> dict:
    """La prueba interna, sin reajuste: el modelo y el umbral llegan hechos.

    Esta funcion no ajusta nada ni elige nada. Es deliberado: C.1 reserva la
    prueba para el informe final y C.3 exige evaluarla sin reajuste.
    """
    p = artefacto.probabilidad(X_prueba)
    return {
        "probabilidades": p,
        "umbral": artefacto.umbral,
        "metricas": metricas(y_prueba, p, umbral=artefacto.umbral),
        "matriz": matriz_confusion(y_prueba, p, artefacto.umbral),
    }
