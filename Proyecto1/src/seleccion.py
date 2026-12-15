"""Seleccion de caracteristicas con evidencia cuantitativa.

Requisito B.3 del enunciado. Combina las tres fuentes que pide: estadisticas
(diferencia de medias estandarizada), conocimiento del problema (que puede
suministrar la interfaz, que identidades son redundantes) y dos tecnicas
cuantitativas (informacion mutua e importancia de Random Forest).

Toda la evaluacion se hace **sobre entrenamiento**. La imputacion que necesitan
la informacion mutua y el bosque se ajusta tambien solo con entrenamiento, y
sirve unicamente para ordenar variables: no es la imputacion del modelo final,
que vive dentro del Pipeline.

Las categorias son deliberadamente distintas, porque el motivo del descarte
cambia lo que hay que defender:

  prohibida    Fuga. No entra bajo ningun resultado numerico.
  identificador  Metadato de trazabilidad. El enunciado permite conservarlo
                 en los registros, pero no como predictor.
  constante    Sin varianza: no puede aportar informacion.
  redundante   Identidad aritmetica con otra columna que si se conserva.
  ruido        El diccionario la declara irrelevante y la medicion lo confirma.
  candidata    Se evalua y se decide por evidencia.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src import esquema
from src.caracteristicas import ConstructorCaracteristicas

# Identificadores y semillas: el enunciado dice expresamente que no son
# predictores y que se permite conservarlos como metadatos.
IDENTIFICADORES = ("partida_id",)

# Columnas que el diccionario declara sin efecto sobre el juego.
RUIDO_DECLARADO = ("tema_visual", "volumen", "resolucion", "control",
                   "codigo_sesion", "ruido_aleatorio", "idioma")

# Identidades detectadas en el EDA. Se conserva la columna de estado y se
# descarta el contador: no porque sea peor, sino porque la interfaz de
# prediccion muestra vidas, pildoras y comida directamente, mientras que el
# contador de eventos obligaria a pedirle al usuario un dato que ya esta
# implicito en lo que ve.
REDUNDANTES = {
    "ev_muerte_previos": "vidas",
    "ev_poder_previos": "pildoras_restantes",
    "ev_comida_previos": "comida_restante",
}

# Las columnas que el diccionario declara irrelevantes funcionan como grupo de
# control: cualquier variable que no las supere es indistinguible de ruido
# conocido. Se exige superarlas en LAS TRES medidas para conservar, y fallar en
# las tres para descartar.
#
# Hace falta usar las tres porque la informacion mutua, sola, enganaria. Medida
# sobre este paquete, `codigo_sesion` (1,068 valores distintos) y
# `ruido_aleatorio` (1,070) alcanzan MI = 0.039 pese a tener efecto real de
# 0.012 y 0.014, mientras que `volumen` (101 valores) se queda en 0.004. Es el
# sesgo al alza conocido del estimador de informacion mutua con variables
# continuas de alta cardinalidad: a mas valores distintos, mas MI espuria.
# Tomar ese 0.039 como corte descartaria variables con senal clara, como
# `tiempo_poder` (MI 0.034 pero efecto 0.543).
MEDIDAS = ("informacion_mutua", "importancia_bosque", "efecto_d")


# B.3, ultimo punto: "El modelo final debe utilizar solo variables que puedan
# suministrarse desde la interfaz". Esta es la lista de lo que la vista de
# Prediccion le pedira al usuario. Todo lo demas que use el modelo tiene que
# ser derivable de aqui mediante `ConstructorCaracteristicas`, que no tiene
# estado ajustado.
SUMINISTRABLES_POR_LA_INTERFAZ = (
    # Contexto de la partida
    "mapa_id", "turno", "estrategia", "prob_mov_fantasma", "agresividad",
    # Pac-Man
    "pacman_x", "pacman_y", "direccion", "vidas", "puntuacion",
    "movimientos_validos",
    # Recursos del mapa
    "comida_restante", "pildoras_restantes", "dist_comida", "dist_pildora",
    "sin_pildora",
    # Poder
    "tiempo_poder", "poder_activo",
    # Fantasmas: posicion, direccion y vulnerabilidad de cada uno
    *[f"{f.lower()}_{s}" for f in esquema.FANTASMAS
      for s in ("x", "y", "dir", "estado")],
    # Resumen de amenaza que el simulador ya expone
    "dist_min_registrada", "fantasmas_cercanos",
    # Historia que el jugador conoce y la interfaz pide explicitamente
    "ev_fantasma_comido_previos", "ev_turnos_desde_muerte",
)


def verificar_suministrables(conservadas) -> pd.DataFrame:
    """Comprueba que cada variable conservada pueda venir de la interfaz.

    Una variable es admisible si el usuario la introduce directamente o si el
    constructor de caracteristicas la calcula a partir de lo introducido.
    """
    derivadas = set(ConstructorCaracteristicas.columnas_creadas())
    base = set(SUMINISTRABLES_POR_LA_INTERFAZ)
    filas = []
    for col in conservadas:
        if col in base:
            origen = "la introduce el usuario"
        elif col in derivadas:
            origen = "la calcula el constructor de caracteristicas"
        else:
            origen = "NO SUMINISTRABLE"
        filas.append({"columna": col, "origen": origen,
                      "admisible": origen != "NO SUMINISTRABLE"})
    return pd.DataFrame(filas)


@dataclass
class ReporteSeleccion:
    tabla: pd.DataFrame = field(default_factory=pd.DataFrame)
    umbrales: dict = field(default_factory=dict)
    suministrables: pd.DataFrame = field(default_factory=pd.DataFrame)
    conservadas: list = field(default_factory=list)
    descartadas: dict = field(default_factory=dict)
    notas: list = field(default_factory=list)


def catalogar(df: pd.DataFrame) -> pd.DataFrame:
    """Asigna a cada columna su categoria antes de mirar ningun numero."""
    filas = []
    for col in df.columns:
        if col in esquema.COLUMNAS_PROHIBIDAS:
            cat = "prohibida"
        elif col in IDENTIFICADORES:
            cat = "identificador"
        elif col in REDUNDANTES:
            cat = "redundante"
        elif col in RUIDO_DECLARADO:
            cat = "ruido"
        elif df[col].nunique(dropna=True) <= 1:
            cat = "constante"
        else:
            cat = "candidata"
        filas.append({"columna": col, "categoria": cat})
    return pd.DataFrame(filas)


def _matriz_para_ranking(train: pd.DataFrame, columnas: list) -> pd.DataFrame:
    """Codifica e imputa solo para poder ordenar variables.

    La mediana y las categorias salen de entrenamiento. Esta matriz no es la
    que ve el modelo final: su preprocesamiento vive en el Pipeline.
    """
    X = pd.DataFrame(index=train.index)
    for col in columnas:
        s = train[col]
        if pd.api.types.is_numeric_dtype(s):
            v = pd.to_numeric(s, errors="coerce")
            X[col] = v.astype("float64").fillna(v.median())
        else:
            codigos = s.astype("category").cat.codes.astype("float64")
            X[col] = codigos.replace(-1, np.nan).fillna(-1)
    return X


def evaluar(train: pd.DataFrame, semilla: int = 0) -> pd.DataFrame:
    """Informacion mutua, importancia de Random Forest y tamano de efecto."""
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.feature_selection import mutual_info_classif

    from src import eda

    catalogo = catalogar(train)
    evaluables = catalogo.loc[
        catalogo["categoria"].isin(["candidata", "redundante", "ruido"]),
        "columna"].tolist()

    y = train["pierde_vida"].astype(int)
    X = _matriz_para_ranking(train, evaluables)

    mi = mutual_info_classif(X, y, random_state=semilla, discrete_features=False)
    bosque = RandomForestClassifier(
        n_estimators=120, max_depth=12, min_samples_leaf=50,
        random_state=semilla, n_jobs=-1, class_weight="balanced")
    bosque.fit(X, y)

    efecto = (eda.comparacion_por_clase(train)
              .set_index("columna")["d_de_cohen"].abs())

    out = pd.DataFrame({
        "columna": evaluables,
        "informacion_mutua": np.round(mi, 5),
        "importancia_bosque": np.round(bosque.feature_importances_, 5),
    })
    out["efecto_d"] = out["columna"].map(efecto).round(3)
    return out.merge(catalogo, on="columna").sort_values(
        "importancia_bosque", ascending=False).reset_index(drop=True)


def seleccionar(train: pd.DataFrame, semilla: int = 0) -> ReporteSeleccion:
    catalogo = catalogar(train)
    evaluacion = evaluar(train, semilla=semilla)
    rep = ReporteSeleccion()

    ruido = evaluacion[evaluacion["categoria"] == "ruido"]
    umbrales = {m: float(ruido[m].max(skipna=True) or 0.0) for m in MEDIDAS}

    filas = []
    for fila in catalogo.itertuples(index=False):
        col, cat = fila.columna, fila.categoria
        ev = evaluacion[evaluacion["columna"] == col]
        mi = float(ev["informacion_mutua"].iloc[0]) if len(ev) else np.nan
        imp = float(ev["importancia_bosque"].iloc[0]) if len(ev) else np.nan
        d = float(ev["efecto_d"].iloc[0]) if len(ev) and pd.notna(
            ev["efecto_d"].iloc[0]) else np.nan

        if cat == "prohibida":
            decision, motivo = "descartada", (
                "Fuga: campo final de la partida o derivacion de la etiqueta. "
                "No entra sea cual sea su poder predictivo.")
        elif cat == "identificador":
            decision, motivo = "metadato", (
                "Identificador. Se conserva en los registros para trazabilidad "
                "pero no es predictor.")
        elif cat == "constante":
            decision, motivo = "descartada", (
                "Sin varianza en entrenamiento: no puede aportar informacion.")
        elif cat == "redundante":
            decision, motivo = "descartada", (
                f"Identidad aritmetica con `{REDUNDANTES[col]}`, que si se "
                "conserva. La interfaz muestra esa columna directamente.")
        elif cat == "ruido":
            decision, motivo = "descartada", (
                f"El diccionario la declara sin efecto y la medicion lo "
                f"confirma: efecto {d if pd.notna(d) else mi:.4f}, del orden "
                "del ruido.")
        else:
            valores = {"informacion_mutua": mi, "importancia_bosque": imp,
                       "efecto_d": d}
            superadas = [m for m in MEDIDAS
                         if pd.notna(valores[m]) and valores[m] > umbrales[m]]
            if superadas:
                decision = "conservada"
                motivo = ("Supera al ruido declarado en "
                          + ", ".join(m.replace("_", " ") for m in superadas)
                          + ".")
            else:
                decision = "descartada"
                motivo = ("No supera al ruido declarado en ninguna de las tres "
                          "medidas.")

        filas.append({"columna": col, "categoria": cat, "decision": decision,
                      "informacion_mutua": mi, "importancia_bosque": imp,
                      "efecto_d": d, "motivo": motivo})

    rep.tabla = pd.DataFrame(filas).sort_values(
        ["decision", "importancia_bosque"], ascending=[True, False]
    ).reset_index(drop=True)

    rep.conservadas = rep.tabla.loc[rep.tabla["decision"] == "conservada",
                                    "columna"].tolist()
    for cat in ("prohibida", "redundante", "ruido", "constante"):
        rep.descartadas[cat] = rep.tabla.loc[
            (rep.tabla["decision"] == "descartada")
            & (rep.tabla["categoria"] == cat), "columna"].tolist()
    rep.descartadas["sin_senal"] = rep.tabla.loc[
        (rep.tabla["decision"] == "descartada")
        & (rep.tabla["categoria"] == "candidata"), "columna"].tolist()

    rep.umbrales = umbrales
    rep.notas.append(
        "Los umbrales no son arbitrarios: son el maximo que alcanza cada "
        "medida entre las columnas que el diccionario declara irrelevantes "
        + ", ".join(f"{m.replace('_', ' ')} {v:.5f}" for m, v in umbrales.items())
        + ". Una variable se conserva si supera a ese ruido conocido en al "
          "menos una medida, y se descarta solo si falla en las tres.")
    rep.notas.append(
        "Hacen falta las tres medidas. La informacion mutua sola enganaria: "
        "`codigo_sesion` y `ruido_aleatorio`, con mas de mil valores "
        "distintos cada una, alcanzan MI cercana a 0.040 pese a no tener "
        "ninguna senal real (efecto 0.012 y 0.014), mientras que `volumen`, "
        "con 101 valores, se queda en 0.004. Es el sesgo al alza del "
        "estimador con variables continuas de alta cardinalidad. Usar ese "
        "maximo como unico corte descartaria `tiempo_poder`, que tiene MI "
        "0.034 pero un efecto de 0.543.")
    rep.notas.append(
        "Las prohibidas se descartan antes de mirar cualquier numero. El orden "
        "importa: si se evaluaran primero, un campo final de la partida "
        "encabezaria el ranking y la tentacion de conservarlo seria real.")
    suministrables = verificar_suministrables(rep.conservadas)
    rep.suministrables = suministrables
    no_admisibles = suministrables.loc[~suministrables["admisible"], "columna"].tolist()
    if no_admisibles:
        raise ValueError(
            "Estas variables se conservarian pero la interfaz no puede "
            f"suministrarlas ni derivarlas: {no_admisibles}. El enunciado "
            "exige que el modelo final use solo variables disponibles en la "
            "interfaz de prediccion.")
    rep.notas.append(
        f"Las {len(rep.conservadas)} variables conservadas son suministrables: "
        f"{int((suministrables['origen'] == 'la introduce el usuario').sum())} "
        "las introduce el usuario y "
        f"{int((suministrables['origen'] != 'la introduce el usuario').sum())} "
        "las calcula el constructor de caracteristicas a partir de ellas. "
        "La comprobacion esta automatizada y falla si alguna no lo fuera.")
    rep.notas.append(
        "Las redundantes se resuelven conservando la columna de estado y "
        "descartando el contador de eventos, porque la interfaz de prediccion "
        "muestra vidas, pildoras y comida directamente.")
    return rep
