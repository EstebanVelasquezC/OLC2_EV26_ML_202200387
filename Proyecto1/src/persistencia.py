"""Guardado y carga del modelo con toda su cadena de transformaciones.

D exige: "Guardar y cargar el modelo con todas sus transformaciones, orden de
variables, umbral y metadatos. La prediccion debera funcionar sin reentrenar."

La decision central es **que** se guarda. No basta con el clasificador: entre
el estado que el usuario configura en la interfaz y la probabilidad que sale
hay cuatro pasos, y si alguno quedara fuera del artefacto habria que
reconstruirlo a mano en la interfaz, que es justo la forma de que entrenamiento
e inferencia se separen sin que nadie lo note.

    estado base -> validacion -> caracteristicas -> seleccion y orden ->
    preprocesamiento -> modelo

Los cuatro viven dentro de un unico `Pipeline`, asi que `predict_proba` sobre un
DataFrame con las columnas base devuelve la probabilidad sin que la interfaz
tenga que saber nada del medio.

Los laberintos se guardan dentro del artefacto en lugar de releerse de
`data/raw/`. Cuestan poco (cinco matrices de ~90x90) y a cambio el artefacto es
autocontenido: se puede cargar y predecir sin el paquete de datos al lado.

El umbral viaja con el modelo porque es parte de la decision, no un detalle de
presentacion: un artefacto sin su umbral obliga a quien lo cargue a inventarse
uno, y 0.5 no es el que se eligio.
"""

from __future__ import annotations

import platform
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline

from src import caracteristicas, modelos
from src import preprocesamiento as prep

VERSION_ARTEFACTO = "1.0.0"
NOMBRE_ARTEFACTO = "modelo_ghostpredict.joblib"


class ValidadorEntrada(BaseEstimator, TransformerMixin):
    """Comprueba que esten las columnas base antes de tocar nada.

    Va primero en la cadena por una razon concreta y medida: sin el, una
    columna ausente reventaba dentro del constructor de caracteristicas con un
    `AttributeError` sobre un float, que no le dice nada a nadie. D exige
    "comunicar los errores de forma clara sin producir una prediccion para
    estados invalidos", y un rastro de pila no es un mensaje claro.

    Validar aqui tambien respeta el orden natural: primero se comprueba que el
    estado este completo, y solo despues se calculan distancias sobre el.
    """

    def __init__(self, columnas: list):
        self.columnas = list(columnas)

    def fit(self, X, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(X, pd.DataFrame):
            raise TypeError("se espera un DataFrame con las columnas del estado")
        faltan = [c for c in self.columnas if c not in X.columns]
        if faltan:
            # El mensaje lo lee una persona en la interfaz, asi que concuerda.
            cuantos = (f"falta 1 campo requerido" if len(faltan) == 1
                       else f"faltan {len(faltan)} campos requeridos")
            raise ValueError(f"{cuantos} del estado: {', '.join(sorted(faltan))}")
        if len(X) == 0:
            raise ValueError("no hay ningun estado que predecir")
        return X


class SelectorColumnas(BaseEstimator, TransformerMixin):
    """Deja exactamente las columnas elegidas, en un orden fijo.

    Es el paso que materializa el "orden de variables" que pide D. Sin el, el
    orden dependeria de como viniera armado el DataFrame de entrada, y un
    reordenamiento silencioso cambiaria las predicciones sin fallar.

    Una columna faltante se reporta por su nombre: es la clase de error que la
    interfaz tiene que poder explicarle al usuario.
    """

    def __init__(self, columnas: list):
        self.columnas = list(columnas)

    def fit(self, X, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        faltan = [c for c in self.columnas if c not in X.columns]
        if faltan:
            cuantas = (f"falta 1 variable requerida" if len(faltan) == 1
                       else f"faltan {len(faltan)} variables requeridas")
            raise ValueError(f"{cuantas} por el modelo: "
                             f"{', '.join(sorted(faltan))}")
        return X.loc[:, self.columnas]

    def get_feature_names_out(self, input_features=None):
        return np.asarray(self.columnas, dtype=object)


@dataclass
class Artefacto:
    """Lo que se guarda en disco, con todo lo necesario para repetir la inferencia."""
    pipeline: Pipeline
    columnas_modelo: list
    columnas_base: list
    umbral: float
    metadatos: dict = field(default_factory=dict)

    def probabilidad(self, X: pd.DataFrame) -> np.ndarray:
        return self.pipeline.predict_proba(X)[:, 1]

    def predecir(self, X: pd.DataFrame) -> np.ndarray:
        return (self.probabilidad(X) >= self.umbral).astype(int)


def construir_pipeline_completo(familia: modelos.Familia,
                                cfg: modelos.Configuracion,
                                columnas_modelo: list,
                                laberintos: dict,
                                muestra: pd.DataFrame,
                                semilla: int = modelos.SEMILLA) -> Pipeline:
    """Arma la cadena entera, sin ajustar.

    `muestra` solo sirve para decidir que columna es numerica y cual
    categorica; no se aprende de ella ningun parametro. Tiene que pasar por el
    constructor y el selector primero, porque la clasificacion debe hacerse
    sobre las columnas que el preprocesador vera de verdad.
    """
    constructor = caracteristicas.ConstructorCaracteristicas(laberintos)
    selector = SelectorColumnas(columnas_modelo)
    vista = selector.transform(constructor.transform(muestra))
    tipos = prep.clasificar_columnas(vista)

    return Pipeline([
        ("validar", ValidadorEntrada(list(muestra.columns))),
        ("caracteristicas", constructor),
        ("seleccionar", selector),
        ("preparar", prep.preprocesador(tipos["numericas"],
                                       tipos["categoricas"], familia.escalar)),
        ("modelo", familia.instanciar(cfg, semilla)),
    ])


def guardar(artefacto: Artefacto, dir_artefactos: str | Path) -> Path:
    d = Path(dir_artefactos)
    d.mkdir(parents=True, exist_ok=True)
    ruta = d / NOMBRE_ARTEFACTO
    joblib.dump(artefacto, ruta, compress=3)
    return ruta


def cargar(dir_artefactos: str | Path) -> Artefacto:
    ruta = Path(dir_artefactos) / NOMBRE_ARTEFACTO
    if not ruta.exists():
        raise FileNotFoundError(
            f"No hay modelo entrenado en {ruta}. Ejecute `python ejecutar.py "
            f"fase4` para generarlo.")
    return joblib.load(ruta)


def metadatos_de_entorno(semilla: int) -> dict:
    """Lo que hace falta para repetir las metricas desde lo entregado (4.4)."""
    return {
        "version_artefacto": VERSION_ARTEFACTO,
        "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "semilla": semilla,
        "python": platform.python_version(),
        "scikit_learn": sklearn.__version__,
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }
