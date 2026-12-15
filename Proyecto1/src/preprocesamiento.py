"""Preprocesamiento ajustable: imputacion, escalado y codificacion.

Este modulo marca la frontera que separa la fase 2 de la fase 3.

`src/limpieza.py` y `src/caracteristicas.py` son deterministas: su resultado
para un estado no depende de que otros estados se hayan visto. Por eso pueden
aplicarse al conjunto completo sin riesgo.

Lo de aqui es distinto. Una mediana, una media o la lista de categorias
conocidas son **parametros ajustados a partir de datos**, y C.1 exige que se
ajusten "exclusivamente dentro del entrenamiento". Cumplirlo con disciplina
manual es fragil; aqui se cumple por construccion: todo vive dentro de un
`Pipeline` de scikit-learn que recibe `fit` unicamente con el pliegue de
entrenamiento, y `transform` con lo demas. No hay forma de colar una
estadistica del conjunto equivocado sin reescribir la estructura.

No se aplica ninguna tecnica de remuestreo. El desbalance (32.3% positivos) se
trata con `class_weight`, que es un parametro del modelo y no una modificacion
de los datos, de modo que la prohibicion de sobremuestrear validacion y prueba
no admite siquiera la posibilidad de incumplirse.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Una categorica con mas valores distintos que esto se trata como
# identificador y no se codifica: convertir en 1,526 columnas un codigo de
# sesion no es preprocesamiento valido, es darle al modelo una llave para
# memorizar filas. El enunciado lo dice en B.3: los identificadores no son
# predictores.
MAX_CATEGORIAS = 50

# Fraccion de valores que deben convertirse a numero para considerar numerica
# una columna que llega como texto. Las fuentes se leen como texto a proposito
# (fase 1), asi que el tipo hay que decidirlo aqui.
UMBRAL_NUMERICO = 0.80

NO_PREDICTORAS = ("partida_id", "turno_id", "pierde_vida", "conjunto")


def clasificar_columnas(X: pd.DataFrame) -> dict:
    """Decide que columna es numerica, cual categorica y cual se descarta.

    Se decide con la forma de los datos, no con una lista escrita a mano, para
    que la misma funcion sirva en las cuatro etapas: la etapa 1 recibe texto
    sin limpiar y la etapa 4 recibe columnas ya tipadas.
    """
    numericas, categoricas, descartadas = [], [], {}

    for col in X.columns:
        if col in NO_PREDICTORAS:
            continue
        s = X[col]

        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            numericas.append(col)
            continue

        frac = pd.to_numeric(s, errors="coerce").notna().mean()
        if frac >= UMBRAL_NUMERICO:
            numericas.append(col)
            continue

        n = s.nunique(dropna=True)
        if n > MAX_CATEGORIAS:
            descartadas[col] = f"categorica con {n} valores distintos (identificador)"
        elif n <= 1:
            descartadas[col] = "constante"
        else:
            categoricas.append(col)

    return {"numericas": numericas, "categoricas": categoricas,
            "descartadas": descartadas}


class ANumero:
    """Convierte a numero lo que llega como texto, dejando NaN lo que no parsea.

    Es un paso con `fit` vacio: no aprende nada. Esta aqui y no en la limpieza
    porque la etapa 1 necesita poder entrenar sobre los datos *sin* limpiar, y
    sin esto `"5 turnos"` ni siquiera entra a un modelo. Lo que no parsea queda
    nulo y lo imputa el paso siguiente; esa perdida es justamente lo que la
    etapa 2 viene a evitar.
    """

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return np.column_stack([
            pd.to_numeric(pd.Series(np.asarray(X)[:, j]), errors="coerce")
            for j in range(np.asarray(X).shape[1])
        ]) if np.asarray(X).ndim == 2 else X

    def get_params(self, deep=True):
        return {}

    def set_params(self, **kwargs):
        return self


def preprocesador(numericas: list, categoricas: list,
                  escalar: bool) -> ColumnTransformer:
    """Arma el transformador; nada queda ajustado hasta que se llame `fit`.

    `add_indicator=True` agrega una bandera por columna numerica con faltantes.
    Importa: en `bfs_min_no_vulnerable` el nulo significa "ningun fantasma
    amenazante localizado" y en `bfs_blinky` significa "no se conoce la
    coordenada". Imputar la mediana sin mas borraria esa diferencia; la bandera
    deja que el modelo distinga un valor observado de uno rellenado.

    `handle_unknown="ignore"` es obligatorio aqui: en inferencia puede llegar
    una categoria que el entrenamiento no vio, y la alternativa seria reventar
    en lugar de predecir.
    """
    pasos_num = [("a_numero", ANumero()),
                 ("imputar", SimpleImputer(strategy="median", add_indicator=True))]
    if escalar:
        pasos_num.append(("escalar", StandardScaler()))

    return ColumnTransformer(
        [("num", Pipeline(pasos_num), numericas),
         ("cat", Pipeline([
             ("imputar", SimpleImputer(strategy="most_frequent")),
             ("codificar", OneHotEncoder(handle_unknown="ignore",
                                         sparse_output=False)),
         ]), categoricas)],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def construir(modelo, X: pd.DataFrame, escalar: bool) -> tuple:
    """Devuelve (pipeline sin ajustar, clasificacion de columnas)."""
    tipos = clasificar_columnas(X)
    pipe = Pipeline([
        ("preparar", preprocesador(tipos["numericas"], tipos["categoricas"],
                                   escalar)),
        ("modelo", modelo),
    ])
    return pipe, tipos
