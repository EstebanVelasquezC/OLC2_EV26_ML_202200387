"""Limpieza determinista del dataset integrado.

Requisito A.2 del enunciado. Este modulo corrige lo que se puede corregir sin
mirar la distribucion de los datos, y deja marcado como faltante lo que no.

La frontera importa y es la decision central de la fase:

  - Lo DETERMINISTA vive aqui: normalizar categorias, corregir errores de
    escritura, extraer el numero de "5 turnos", traducir "Si"/"No" a 1/0,
    marcar como faltante un valor imposible, separar el centinela -1. Ninguna
    de estas operaciones ajusta un parametro a partir de los datos, asi que
    aplicarlas sobre el conjunto completo no puede producir fuga: el resultado
    de limpiar una fila no depende de las demas.

  - Lo que SI ajusta parametros -- imputar un nulo con la mediana, escalar,
    codificar -- NO vive aqui. Va dentro del Pipeline de scikit-learn, que se
    ajusta solo con el conjunto de entrenamiento en cada pliegue. Hacerlo aqui
    sobre el dataset completo seria la fuga mas comun y mas dificil de ver.

Valores imposibles: se marcan como faltantes, no se descarta la fila. Un
estado con `vidas = -5` tiene correctas las otras cincuenta columnas, y
tirarlo perderia esa informacion; ademas el imputador hace falta de todos
modos para los nulos legitimos del paquete.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src import esquema

# Errores de escritura observados en la auditoria. Se corrigen antes de
# comparar contra el dominio; si no, caerian como categoria invalida y se
# perderia un dato que si es recuperable.
CORRECCIONES = {
    "estado_fantasma": {"nomral": "normal", "vulnreable": "vulnerable"},
}

# Booleanos escritos como texto.
BOOLEANOS = {"si": "1", "sí": "1", "no": "0", "true": "1", "false": "0"}

# Columnas donde -1 es un hecho del juego y no un dato ausente.
CENTINELAS = {
    "dist_comida": ("sin_comida", "no queda comida en el mapa"),
    "dist_pildora": ("sin_pildora", "no quedan pildoras en el mapa"),
}

_NUMERO_CON_SUFIJO = re.compile(r"^\s*(-?\d+)\s*[^\d\s]*\s*$")


def dominios_del_dataset() -> dict:
    """Mapea cada columna del dataset integrado a su dominio del diccionario.

    Los fantasmas se pivotearon a formato ancho, asi que `blinky_x` hereda el
    dominio de `ghost_x`, y asi con las cuatro identidades.
    """
    dom = {}
    for fuente in (esquema.PACMAN_STATES, esquema.GAMES, esquema.GAME_METADATA):
        for col, d in fuente.dominios.items():
            dom.setdefault(col, d)

    for f in esquema.FANTASMAS:
        p = f.lower()
        dom[f"{p}_x"] = esquema.GHOST_STATES.dominios["ghost_x"]
        dom[f"{p}_y"] = esquema.GHOST_STATES.dominios["ghost_y"]
        dom[f"{p}_dir"] = esquema.GHOST_STATES.dominios["direccion_fantasma"]
        dom[f"{p}_estado"] = esquema.GHOST_STATES.dominios["estado_fantasma"]

    # La clave ya se convirtio a entero en la integracion y los campos
    # prohibidos no estan en el dataset.
    for col in ("partida_id", "turno", *esquema.COLUMNAS_PROHIBIDAS):
        dom.pop(col, None)
    return dom


@dataclass
class CambioColumna:
    columna: str
    nulos_antes: int = 0
    violaciones_antes: int = 0
    corregidos_formato: int = 0      # "5 turnos" -> 5
    corregidos_categoria: int = 0    # " EVASIVO " -> evasivo, nomral -> normal
    corregidos_booleano: int = 0     # "Si" -> 1
    centinelas_separados: int = 0    # -1 -> bandera + nulo
    marcados_faltantes: int = 0      # imposible -> nulo
    nulos_despues: int = 0
    violaciones_despues: int = 0


@dataclass
class ReporteLimpieza:
    columnas: dict = field(default_factory=dict)
    banderas_creadas: list = field(default_factory=list)
    filas: int = 0
    notas: list = field(default_factory=list)

    def tabla(self) -> pd.DataFrame:
        """Reporte antes/despues por variable.

        Incluye toda columna con algo que reportar: corregida, con valores
        marcados como faltantes, o que ya traia nulos. Las columnas con nulos
        pero sin correcciones tambien pertenecen al "antes" que pide la
        rubrica, aunque la limpieza no las haya tocado.
        """
        df = pd.DataFrame([vars(c) for c in self.columnas.values()])
        if df.empty:
            return df
        tocadas = (df[["corregidos_formato", "corregidos_categoria",
                       "corregidos_booleano", "centinelas_separados",
                       "marcados_faltantes"]].sum(axis=1) > 0)
        con_nulos = (df["nulos_antes"] > 0) | (df["nulos_despues"] > 0)
        return df[tocadas | con_nulos].reset_index(drop=True)


def _normalizar_categorica(serie: pd.Series, dominio: esquema.Dominio,
                           correcciones: dict | None) -> tuple:
    """Recorta, corrige erratas y lleva cada valor a su forma canonica.

    La comparacion es insensible a mayusculas contra el dominio declarado, de
    modo que " EVASIVO " y "evasivo" terminan en el mismo valor sin que haya
    que decidir a mano si cada columna va en minusculas o mayusculas: la forma
    correcta es la que declara el diccionario.
    """
    canon = {str(v).casefold(): v for v in dominio.valores}
    original = serie.copy()

    texto = serie.astype("string").str.strip()
    if correcciones:
        texto = texto.replace({k: v for k, v in correcciones.items()})

    plegado = texto.str.casefold()
    limpio = plegado.map(canon)

    # Lo que no corresponde a ninguna categoria del dominio queda faltante.
    presente = texto.notna()
    sin_match = presente & limpio.isna()

    cambiados = int((presente & limpio.notna() & (limpio != original)).sum())
    return limpio, cambiados, int(sin_match.sum())


def _parsear_entero(serie: pd.Series) -> tuple:
    """Extrae el entero de valores como "5 turnos" o "6 bloques"."""
    texto = serie.astype("string").str.strip()
    directo = pd.to_numeric(texto, errors="coerce")

    pendiente = texto.notna() & directo.isna()
    extraido = (texto.where(pendiente)
                .str.extract(_NUMERO_CON_SUFIJO, expand=False))
    recuperado = pd.to_numeric(extraido, errors="coerce")

    valores = directo.fillna(recuperado)
    return valores, int(recuperado.notna().sum())


def limpiar(dataset: pd.DataFrame) -> tuple:
    """Devuelve (dataset limpio, ReporteLimpieza)."""
    df = dataset.copy()
    rep = ReporteLimpieza(filas=len(df))
    dominios = dominios_del_dataset()

    for col, dominio in dominios.items():
        if col not in df.columns:
            continue

        c = CambioColumna(columna=col)
        c.nulos_antes = int(df[col].isna().sum())
        c.violaciones_antes = int(esquema.violaciones(dominio, df[col]).sum())

        if dominio.tipo == "categorico":
            # Booleano escrito como texto: se traduce antes de comparar.
            if set(str(v) for v in dominio.valores) == {"0", "1"}:
                texto = df[col].astype("string").str.strip().str.casefold()
                esbool = texto.isin(BOOLEANOS)
                c.corregidos_booleano = int(esbool.sum())
                df[col] = df[col].astype("string").where(~esbool,
                                                        texto.map(BOOLEANOS))

            limpio, cambiados, perdidos = _normalizar_categorica(
                df[col], dominio, CORRECCIONES.get(_origen(col)))
            df[col] = limpio
            c.corregidos_categoria = cambiados
            c.marcados_faltantes += perdidos

        elif dominio.tipo == "entero":
            valores, recuperados = _parsear_entero(df[col])
            c.corregidos_formato = recuperados

            # Centinela documentado: se separa en bandera + distancia nula.
            if col in CENTINELAS:
                bandera, motivo = CENTINELAS[col]
                es_centinela = valores.isin(dominio.permite_centinela)
                cuantos = int(es_centinela.sum())
                if cuantos:
                    df[bandera] = es_centinela.astype("Int8")
                    valores = valores.where(~es_centinela)
                    c.centinelas_separados = cuantos
                    rep.banderas_creadas.append((bandera, col, motivo, cuantos))
                else:
                    # Una bandera que vale cero en las 138,234 filas no aporta
                    # informacion y solo agrega ruido a la seleccion de
                    # caracteristicas, asi que no se crea.
                    rep.notas.append(
                        f"No se crea la bandera `{bandera}`: el centinela -1 no "
                        f"aparece ni una vez en `{col}`, de modo que la columna "
                        "seria constante y no aportaria nada.")

            fuera = pd.Series(False, index=df.index)
            if dominio.minimo is not None:
                fuera |= valores < dominio.minimo
            if dominio.maximo is not None:
                fuera |= valores > dominio.maximo
            fuera &= valores.notna()

            c.marcados_faltantes += int(fuera.sum())
            df[col] = valores.where(~fuera).astype("Int64")

        else:
            valores = pd.to_numeric(df[col].astype("string").str.strip(),
                                    errors="coerce")
            if dominio.tipo == "conjunto_num":
                fuera = valores.notna() & ~valores.round(10).isin(
                    [round(v, 10) for v in dominio.valores])
            else:
                fuera = pd.Series(False, index=df.index)
                if dominio.minimo is not None:
                    fuera |= valores < dominio.minimo
                if dominio.maximo is not None:
                    fuera |= valores > dominio.maximo
                fuera &= valores.notna()
            c.marcados_faltantes = int(fuera.sum())
            df[col] = valores.where(~fuera)

        c.nulos_despues = int(df[col].isna().sum())
        c.violaciones_despues = int(_violaciones_tras_limpiar(df[col], dominio))
        rep.columnas[col] = c

    rep.notas.append(
        "Los valores imposibles se marcan como faltantes en lugar de descartar "
        "la fila: un estado con un campo corrupto conserva correctas las demas "
        "columnas, y el imputador hace falta igual para los nulos legitimos.")
    rep.notas.append(
        "Ninguna operacion de este modulo ajusta parametros a partir de los "
        "datos, asi que aplicarla sobre el conjunto completo no produce fuga. "
        "La imputacion, el escalado y la codificacion van dentro del Pipeline, "
        "que se ajusta solo con entrenamiento.")
    for bandera, col, motivo, cuantos in rep.banderas_creadas:
        rep.notas.append(
            f"`{col}`: {cuantos:,} centinelas -1 separados en la bandera "
            f"`{bandera}` ({motivo}), con la distancia puesta a nulo. No es un "
            "dato ausente sino un hecho del juego; imputarlo inventaria una "
            "distancia a un recurso que ya no existe.")
    return df, rep


# --------------------------------------------------------------------------
# Reconstruccion por identidad
# --------------------------------------------------------------------------
# El EDA sobre entrenamiento revelo tres identidades exactas entre columnas de
# estado y la historia de eventos construida en la integracion:
#
#     vidas              + ev_muerte_previos = vidas_iniciales (3)
#     pildoras_restantes + ev_poder_previos  = pildoras del mapa (4)
#     comida_restante    + ev_comida_previos = comida inicial del mapa
#
# No son correlaciones altas: son igualdades que se cumplen en el 100% de los
# estados. Permiten recuperar el valor exacto de un faltante en lugar de
# imputarlo con una mediana.
IDENTIDADES = {
    "vidas": ("ev_muerte_previos", "vidas_iniciales"),
    "pildoras_restantes": ("ev_poder_previos", "pildoras_del_mapa"),
    "comida_restante": ("ev_comida_previos", "comida_inicial_del_mapa"),
}


def reconstruir_por_identidad(df: pd.DataFrame, laberintos: dict) -> tuple:
    """Recupera faltantes de columnas ligadas a la historia por una identidad.

    Por que es preferible a imputar: el valor recuperado es el verdadero, no
    una estimacion. Y por que no es fuga: el total de cada identidad sale del
    propio estado (`vidas_iniciales`) o de `maze_layouts.json` (pildoras y
    comida inicial del mapa), nunca de una estadistica del conjunto.
    """
    out = df.copy()
    recuperados = {}

    totales = {
        "vidas_iniciales": pd.to_numeric(out.get("vidas_iniciales"),
                                         errors="coerce"),
        "pildoras_del_mapa": out["mapa_id"].map(
            {mid: len(L.pildoras) for mid, L in laberintos.items()}),
        "comida_inicial_del_mapa": out["mapa_id"].map(
            {mid: L.comida_inicial for mid, L in laberintos.items()}),
    }

    for col, (contador, clave_total) in IDENTIDADES.items():
        if col not in out.columns or contador not in out.columns:
            continue
        total = totales[clave_total]
        previos = pd.to_numeric(out[contador], errors="coerce")
        candidato = total - previos

        faltante = out[col].isna() & candidato.notna()
        n = int(faltante.sum())
        if n:
            out.loc[faltante, col] = candidato[faltante].astype("Int64")
        recuperados[col] = n

    return out, recuperados


def verificar_identidades(df: pd.DataFrame, laberintos: dict) -> pd.DataFrame:
    """Comprueba que las identidades se cumplan donde ambos lados existen."""
    totales = {
        "vidas_iniciales": pd.to_numeric(df.get("vidas_iniciales"), errors="coerce"),
        "pildoras_del_mapa": df["mapa_id"].map(
            {mid: len(L.pildoras) for mid, L in laberintos.items()}),
        "comida_inicial_del_mapa": df["mapa_id"].map(
            {mid: L.comida_inicial for mid, L in laberintos.items()}),
    }
    filas = []
    for col, (contador, clave_total) in IDENTIDADES.items():
        if col not in df.columns or contador not in df.columns:
            continue
        izq = pd.to_numeric(df[col], errors="coerce") + \
            pd.to_numeric(df[contador], errors="coerce")
        der = totales[clave_total]
        comparables = izq.notna() & der.notna()
        filas.append({
            "identidad": f"{col} + {contador}",
            "total": clave_total,
            "estados_comparables": int(comparables.sum()),
            "incumplimientos": int((comparables & (izq != der)).sum()),
        })
    return pd.DataFrame(filas)


def _origen(col: str) -> str:
    """Nombre en el diccionario de una columna pivoteada (blinky_estado -> estado_fantasma)."""
    for f in esquema.FANTASMAS:
        p = f.lower() + "_"
        if col.startswith(p):
            sufijo = col[len(p):]
            return {"x": "ghost_x", "y": "ghost_y", "dir": "direccion_fantasma",
                    "estado": "estado_fantasma"}.get(sufijo, col)
    return col


def _violaciones_tras_limpiar(serie: pd.Series, dominio: esquema.Dominio) -> int:
    """Violaciones restantes, ya sobre valores tipados."""
    presente = serie.notna()
    if not presente.any():
        return 0
    if dominio.tipo == "categorico":
        return int((presente & ~serie.isin(dominio.valores)).sum())
    valores = pd.to_numeric(serie, errors="coerce")
    fuera = pd.Series(False, index=serie.index)
    if dominio.tipo == "conjunto_num":
        fuera = ~valores.round(10).isin([round(v, 10) for v in dominio.valores])
    else:
        if dominio.minimo is not None:
            fuera |= valores < dominio.minimo
        if dominio.maximo is not None:
            fuera |= valores > dominio.maximo
        if dominio.permite_centinela:
            fuera &= ~valores.isin(dominio.permite_centinela)
    return int((presente & fuera.fillna(False)).sum())
