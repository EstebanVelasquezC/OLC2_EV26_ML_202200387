"""Ingenieria de caracteristicas: distancias y senales de riesgo.

Requisito B.2 del enunciado.

**El transformador no tiene estado ajustado.** Todo lo que necesita sale del
estado observado y de `maze_layouts.json`: ninguna media, ninguna mediana,
ningun umbral aprendido de los datos. Esa propiedad resuelve de raiz el ultimo
punto de B.2 -- "reutilizar exactamente la misma transformacion en
entrenamiento e inferencia" -- porque no hay nada que pueda diferir entre un
momento y otro. La vista de Prediccion llama a esta misma clase.

**Representacion de lo ausente.** El enunciado pide tratar correctamente los
estados sin un recurso o sin fantasmas localizados, y documentar la eleccion:

  - Coordenada faltante (de Pac-Man o de un fantasma): la distancia a ese
    fantasma queda nula. No se inventa una posicion.
  - Ningun fantasma no vulnerable localizado: la distancia minima no existe.
    Se usa la misma pareja que con el centinela -1 de la fase anterior, una
    bandera binaria `sin_amenaza` mas la distancia nula, en lugar de un numero
    grande arbitrario. Un numero grande mentiria diciendo "hay una amenaza muy
    lejos" cuando lo cierto es que no se sabe de ninguna.
  - Celda fuera del laberinto o sin camino: `laberinto.SIN_CAMINO`, que el
    transformador convierte en nulo por la misma razon.

La imputacion de esos nulos ocurre despues, dentro del Pipeline, ajustada solo
con entrenamiento.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

from src import esquema
from src.laberinto import SIN_CAMINO, manhattan

# Un fantasma a esta distancia o menos se cuenta como amenaza cercana. El
# umbral no se aprende de los datos: sale de la mecanica del juego, donde la
# ventana de la etiqueta son diez turnos y un fantasma se mueve como mucho una
# celda por turno, de modo que a tres celdas puede alcanzar a Pac-Man con
# holgura dentro de la ventana.
UMBRAL_AMENAZA = 3

VULNERABLE = "vulnerable"


def _tabla_indices(lab) -> np.ndarray:
    """Matriz (ancho x alto) con el indice de cada celda transitable, o -1."""
    idx, _ = lab.matriz_bfs()
    tabla = np.full((lab.ancho, lab.alto), -1, dtype=np.int32)
    for (x, y), i in idx.items():
        tabla[x, y] = i
    return tabla


def _indices(tabla: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Indice de celda para cada par (x, y); -1 si falta o cae fuera."""
    ancho, alto = tabla.shape
    validos = (~np.isnan(xs)) & (~np.isnan(ys))
    xi = np.where(validos, np.nan_to_num(xs, nan=-1), -1).astype(np.int64)
    yi = np.where(validos, np.nan_to_num(ys, nan=-1), -1).astype(np.int64)
    dentro = validos & (xi >= 0) & (xi < ancho) & (yi >= 0) & (yi < alto)
    out = np.full(len(xs), -1, dtype=np.int64)
    out[dentro] = tabla[xi[dentro], yi[dentro]]
    return out


class ConstructorCaracteristicas(BaseEstimator, TransformerMixin):
    """Agrega distancias y senales de riesgo al dataset de estados.

    Parameters
    ----------
    laberintos : dict
        `mapa_id -> Laberinto`, tal como lo devuelve `laberinto.cargar`.
    umbral_amenaza : int
        Distancia BFS a la que un fantasma no vulnerable cuenta como amenaza.
    """

    def __init__(self, laberintos: dict, umbral_amenaza: int = UMBRAL_AMENAZA):
        self.laberintos = laberintos
        self.umbral_amenaza = umbral_amenaza

    # No hay nada que aprender: el transformador es una funcion pura del
    # estado y del mapa. `fit` existe solo para encajar en el Pipeline.
    def fit(self, X, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X.copy()
        n = len(df)
        fantasmas = [f.lower() for f in esquema.FANTASMAS]

        manh = {f: np.full(n, np.nan) for f in fantasmas}
        bfs = {f: np.full(n, np.nan) for f in fantasmas}
        vecinos = np.full(n, np.nan)
        comida_ini = np.full(n, np.nan)

        px = pd.to_numeric(df.get("pacman_x"), errors="coerce").to_numpy(float)
        py = pd.to_numeric(df.get("pacman_y"), errors="coerce").to_numpy(float)

        for mapa_id, posiciones in df.groupby("mapa_id", dropna=True).groups.items():
            lab = self.laberintos.get(mapa_id)
            if lab is None:
                continue
            fila = df.index.get_indexer(posiciones)
            tabla = _tabla_indices(lab)
            _, D = lab.matriz_bfs()

            ip = _indices(tabla, px[fila], py[fila])
            comida_ini[fila] = lab.comida_inicial

            # Vecinos transitables de la celda de Pac-Man: cuantas salidas
            # tiene. Es una de las caracteristicas que sugiere el enunciado.
            cuenta = np.full(len(fila), np.nan)
            for k, (x, y) in enumerate(zip(px[fila], py[fila])):
                if not np.isnan(x) and not np.isnan(y) and lab.dentro(int(x), int(y)) \
                        and lab.es_transitable(int(x), int(y)):
                    cuenta[k] = len(lab.vecinos_transitables(int(x), int(y)))
            vecinos[fila] = cuenta

            for f in fantasmas:
                gx = pd.to_numeric(df[f"{f}_x"], errors="coerce").to_numpy(float)[fila]
                gy = pd.to_numeric(df[f"{f}_y"], errors="coerce").to_numpy(float)[fila]
                ig = _indices(tabla, gx, gy)

                ambos = (ip >= 0) & (ig >= 0)
                d = np.full(len(fila), np.nan)
                if ambos.any():
                    bruto = D[ip[ambos], ig[ambos]].astype(float)
                    bruto[bruto == SIN_CAMINO] = np.nan
                    d[ambos] = bruto
                bfs[f][fila] = d

                coord = (~np.isnan(px[fila])) & (~np.isnan(py[fila])) \
                    & (~np.isnan(gx)) & (~np.isnan(gy))
                m = np.full(len(fila), np.nan)
                m[coord] = (np.abs(px[fila][coord] - gx[coord])
                            + np.abs(py[fila][coord] - gy[coord]))
                manh[f][fila] = m

        # --- Distancias por fantasma (requisito explicito de B.2) ----------
        for f in fantasmas:
            df[f"manhattan_{f}"] = manh[f]
            df[f"bfs_{f}"] = bfs[f]

        m_todas = np.vstack([manh[f] for f in fantasmas])
        b_todas = np.vstack([bfs[f] for f in fantasmas])

        df["manhattan_min"] = _minimo_ignorando_nulos(m_todas)
        df["bfs_min"] = _minimo_ignorando_nulos(b_todas)

        # Cuanto obliga a rodear el laberinto. Manhattan es cota inferior del
        # camino real; donde las dos se separan, la pared protege.
        df["brecha_bfs_manhattan"] = df["bfs_min"] - df["manhattan_min"]

        # --- Caracteristicas adicionales -----------------------------------
        vulnerable = np.vstack([
            (df[f"{f}_estado"].astype("string").str.lower() == VULNERABLE)
            .fillna(False).to_numpy()
            for f in fantasmas])

        b_amenaza = np.where(vulnerable, np.nan, b_todas)
        bfs_amenaza = _minimo_ignorando_nulos(b_amenaza)

        sin_amenaza = np.isnan(bfs_amenaza)
        df["sin_amenaza"] = sin_amenaza.astype("int8")
        df["bfs_min_no_vulnerable"] = bfs_amenaza

        df["amenazas_cercanas"] = np.nansum(
            (b_amenaza <= self.umbral_amenaza) & ~np.isnan(b_amenaza), axis=0)

        df["vecinos_transitables"] = vecinos

        comida = pd.to_numeric(df.get("comida_restante"), errors="coerce").to_numpy(float)
        with np.errstate(all="ignore"):
            df["prop_comida_restante"] = np.where(
                comida_ini > 0, comida / comida_ini, np.nan)

        return df

    def get_feature_names_out(self, input_features=None):
        return np.asarray(self.columnas_creadas(), dtype=object)

    @staticmethod
    def columnas_creadas() -> list:
        fs = [f.lower() for f in esquema.FANTASMAS]
        return ([f"manhattan_{f}" for f in fs] + [f"bfs_{f}" for f in fs]
                + ["manhattan_min", "bfs_min", "brecha_bfs_manhattan",
                   "sin_amenaza", "bfs_min_no_vulnerable", "amenazas_cercanas",
                   "vecinos_transitables", "prop_comida_restante"])


def _minimo_ignorando_nulos(a: np.ndarray) -> np.ndarray:
    """Minimo por columna ignorando nulos, en silencio.

    Una columna enteramente nula —ningun fantasma localizado— debe dar nulo,
    y eso es exactamente lo que devuelve `np.nanmin`, pero emitiendo un
    RuntimeWarning en cada llamada. Sustituir los nulos por infinito, tomar el
    minimo corriente y reponer el nulo al final da el mismo resultado sin
    ensuciar la salida. Las distancias son finitas, asi que un infinito en el
    resultado solo puede venir de esta sustitucion.
    """
    lleno = np.where(np.isnan(a), np.inf, a)
    minimo = lleno.min(axis=0)
    return np.where(np.isinf(minimo), np.nan, minimo)


def comparar_manhattan_bfs(train: pd.DataFrame) -> pd.DataFrame:
    """Compara ambas representaciones de distancia, como exige B.2.

    Se usa la diferencia de medias estandarizada entre clases: cual de las dos
    separa mejor a quien pierde una vida de quien no.
    """
    from src import eda

    d = eda.comparacion_por_clase(train).set_index("columna")["d_de_cohen"]
    filas = []
    for f in [x.lower() for x in esquema.FANTASMAS] + ["min"]:
        m, b = f"manhattan_{f}", f"bfs_{f}"
        if m not in d.index or b not in d.index:
            continue
        dm, db = float(d[m]), float(d[b])
        filas.append({
            "objetivo": f,
            "d_manhattan": round(dm, 3),
            "d_bfs": round(db, 3),
            "gana": "BFS" if abs(db) > abs(dm) else "Manhattan",
            "ventaja_bfs": round(abs(db) - abs(dm), 3),
        })
    return pd.DataFrame(filas)
