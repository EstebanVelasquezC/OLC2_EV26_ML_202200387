"""Los tres clasificadores y sus configuraciones.

C.1 fija cuales son: regresion logistica, arbol de decision y Random Forest.
C.2 fija que parametros hay que explorar en cada uno y exige al menos tres
configuraciones por modelo.

Cada familia declara una configuracion `base`, que es la que se usa al comparar
las cuatro etapas. La razon es metodologica: si al pasar de una etapa a otra se
cambiaran a la vez los datos y los hiperparametros, no se podria atribuir la
diferencia a ninguna de las dos cosas. Las etapas mueven los datos con el
modelo fijo; el ajuste de hiperparametros ocurre en la etapa 4, que es
justamente "ingenieria de caracteristicas mas ajuste".

`escalar` no es un capricho por familia: la regresion logistica es sensible a
la escala de las variables porque la penalizacion L2 castiga por igual
coeficientes de variables medidas en unidades distintas. Los arboles parten por
umbrales y son invariantes a transformaciones monotonas, asi que escalarlos
solo costaria tiempo.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

SEMILLA = 20262026


@dataclass(frozen=True)
class Configuracion:
    etiqueta: str
    parametros: dict = field(default_factory=dict)

    def describir(self) -> str:
        if not self.parametros:
            return "por defecto"
        return ", ".join(f"{k}={v}" for k, v in sorted(self.parametros.items()))


@dataclass(frozen=True)
class Familia:
    nombre: str
    clase: type
    escalar: bool
    fijos: dict
    configuraciones: tuple

    def base(self) -> Configuracion:
        return self.configuraciones[0]

    def instanciar(self, cfg: Configuracion, semilla: int = SEMILLA):
        parametros = dict(self.fijos)
        parametros.update(cfg.parametros)
        if "random_state" in self.clase().get_params():
            parametros["random_state"] = semilla
        return self.clase(**parametros)


# --- Regresion logistica: C y ponderacion de clases ------------------------
# `saga` aguanta bien matrices con muchas columnas binarias tras codificar y no
# exige que la matriz sea densa y pequena como `lbfgs`.
LOGISTICA = Familia(
    nombre="regresion_logistica",
    clase=LogisticRegression,
    escalar=True,
    fijos={"max_iter": 2000, "solver": "saga"},
    configuraciones=(
        Configuracion("LR-base", {"C": 1.0, "class_weight": "balanced"}),
        Configuracion("LR-sin-peso", {"C": 1.0, "class_weight": None}),
        Configuracion("LR-C-0.1", {"C": 0.1, "class_weight": "balanced"}),
        Configuracion("LR-C-0.01", {"C": 0.01, "class_weight": "balanced"}),
    ),
)

# --- Arbol de decision: max_depth, min_samples_leaf, max_leaf_nodes --------
ARBOL = Familia(
    nombre="arbol_decision",
    clase=DecisionTreeClassifier,
    escalar=False,
    fijos={},
    configuraciones=(
        Configuracion("AD-base", {"max_depth": 12, "min_samples_leaf": 20,
                                  "max_leaf_nodes": 128,
                                  "class_weight": "balanced"}),
        Configuracion("AD-poco-profundo", {"max_depth": 6,
                                           "min_samples_leaf": 50,
                                           "max_leaf_nodes": 32,
                                           "class_weight": "balanced"}),
        Configuracion("AD-profundo", {"max_depth": None,
                                      "min_samples_leaf": 5,
                                      "max_leaf_nodes": 512,
                                      "class_weight": "balanced"}),
        Configuracion("AD-hojas-grandes", {"max_depth": 12,
                                           "min_samples_leaf": 100,
                                           "max_leaf_nodes": 64,
                                           "class_weight": None}),
    ),
)

# --- Random Forest: n_estimators, max_depth, max_leaf_nodes ---------------
BOSQUE = Familia(
    nombre="random_forest",
    clase=RandomForestClassifier,
    escalar=False,
    fijos={"n_jobs": 2},
    configuraciones=(
        Configuracion("RF-base", {"n_estimators": 200, "max_depth": 12,
                                  "max_leaf_nodes": 256,
                                  "class_weight": "balanced"}),
        Configuracion("RF-chico", {"n_estimators": 100, "max_depth": 8,
                                   "max_leaf_nodes": 128,
                                   "class_weight": "balanced"}),
        Configuracion("RF-grande", {"n_estimators": 300, "max_depth": None,
                                    "max_leaf_nodes": 1024,
                                    "class_weight": "balanced_subsample"}),
        Configuracion("RF-sin-peso", {"n_estimators": 200, "max_depth": 16,
                                      "max_leaf_nodes": 512,
                                      "class_weight": None}),
    ),
)

FAMILIAS = (LOGISTICA, ARBOL, BOSQUE)


def por_nombre(nombre: str) -> Familia:
    for f in FAMILIAS:
        if f.nombre == nombre:
            return f
    raise KeyError(f"familia desconocida: {nombre}")
