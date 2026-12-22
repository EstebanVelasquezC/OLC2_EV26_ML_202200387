"""Ajuste del modelo que queda activo, compartido por el CLI y la interfaz.

D pide dos cosas que obligan a que esto exista en un solo lugar:

  - la vista Entrenamiento ofrece "seleccion de modelo, configuracion,
    ejecucion y progreso", de modo que el usuario puede elegir y dejar activo
    un modelo distinto;
  - `ejecutar.py fase4` hace lo mismo con el que gana por el criterio
    documentado.

Si cada uno armara la cadena por su cuenta acabarian difiriendo en algun
detalle —el orden de las variables, el umbral, los metadatos— y el artefacto
dependeria de por donde se generó. Aqui hay una sola funcion y los dos la
llaman.

El umbral se reelige **para cada modelo**. Es el punto que mas facil seria
pasar por alto: 0.53 es el optimo del Random Forest, y heredarlo a una
regresion logistica seria aplicarle el corte de otro.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src import evaluacion, laberinto, limpieza, modelos, particiones
from src import persistencia, seleccion
from src.experimentos import ETIQUETA

RAIZ = Path(__file__).resolve().parents[1]
ORIGEN_CLI = "ejecutar.py fase4"
ORIGEN_INTERFAZ = "vista Entrenamiento"


@dataclass
class Conjuntos:
    partes: dict
    laberintos: dict
    columnas_modelo: list
    columnas_base: list


def preparar(rutas: dict | None = None) -> Conjuntos:
    """Datos limpios, repartidos con la asignación congelada."""
    rutas = rutas or {"raw": "data/raw", "interim": "data/interim",
                      "processed": "data/processed"}
    asignacion = pd.read_parquet(RAIZ / rutas["processed"] / "particiones.parquet")
    integrado = pd.read_parquet(RAIZ / rutas["interim"] / "estados_integrados.parquet")
    labs = laberinto.cargar(str(RAIZ / rutas["raw"]))

    limpio, _ = limpieza.limpiar(integrado)
    limpio, _ = limpieza.reconstruir_por_identidad(limpio, labs)

    columnas_modelo = pd.read_parquet(
        RAIZ / rutas["processed"] / "seleccion.parquet")["columna"].tolist()
    columnas_base = sorted(seleccion.SUMINISTRABLES_POR_LA_INTERFAZ)

    marcado = limpio.merge(asignacion, on="partida_id", how="left")
    partes = {}
    for nombre in particiones.CONJUNTOS:
        parte = marcado[marcado["conjunto"] == nombre]
        partes[nombre] = {
            "X": parte[columnas_base],
            "y": pd.to_numeric(parte[ETIQUETA]).astype(int),
            "grupos": parte["partida_id"].to_numpy(),
            "contexto": parte[["mapa_id", "estrategia"]],
        }
    return Conjuntos(partes, labs, columnas_modelo, columnas_base)


def ajustar(familia: modelos.Familia, cfg: modelos.Configuracion,
            datos: Conjuntos, origen: str,
            semilla: int = modelos.SEMILLA,
            progreso=None) -> tuple:
    """Ajusta la cadena completa, elige el umbral en validación y arma el
    artefacto. Devuelve (artefacto, elección del umbral, probabilidades de
    validación).

    No guarda nada en disco: guardar es una decisión de quien llama.
    """
    def aviso(fraccion, texto):
        if progreso:
            progreso(fraccion, texto)

    aviso(0.1, "Construyendo la cadena...")
    pipe = persistencia.construir_pipeline_completo(
        familia, cfg, datos.columnas_modelo, datos.laberintos,
        datos.partes["entrenamiento"]["X"].head(200), semilla)

    aviso(0.25, "Ajustando sobre entrenamiento...")
    t0 = time.perf_counter()
    pipe.fit(datos.partes["entrenamiento"]["X"],
             datos.partes["entrenamiento"]["y"])
    segundos = time.perf_counter() - t0

    aviso(0.75, "Eligiendo el umbral sobre validación...")
    p_val = pipe.predict_proba(datos.partes["validacion"]["X"])[:, 1]
    eleccion = evaluacion.elegir_umbral(
        datos.partes["validacion"]["y"], p_val, sensibilidad_minima=0.90)

    aviso(0.95, "Armando el artefacto...")
    artefacto = persistencia.Artefacto(
        pipeline=pipe,
        columnas_modelo=list(datos.columnas_modelo),
        columnas_base=list(datos.columnas_base),
        umbral=eleccion["umbral"],
        metadatos={
            **persistencia.metadatos_de_entorno(semilla),
            "origen": origen,
            "etapa": "E4",
            "modelo": familia.nombre,
            "configuracion": cfg.etiqueta,
            "parametros": cfg.describir(),
            "criterio_umbral": eleccion["criterio"],
            "segundos_ajuste": round(segundos, 2),
            "entrenado_con_partidas": int(
                pd.Series(datos.partes["entrenamiento"]["grupos"]).nunique()),
            "entrenado_con_estados": len(datos.partes["entrenamiento"]["y"]),
            "validacion_f1": round(eleccion["f1"], 4),
            "validacion_roc_auc": round(eleccion["roc_auc"], 4),
        })
    aviso(1.0, "Listo.")
    return artefacto, eleccion, p_val


def identidad(artefacto) -> str:
    """Cómo se nombra un modelo para comparar dos artefactos entre sí."""
    md = artefacto.metadatos
    return f"{md.get('modelo')} · {md.get('configuracion')}"
