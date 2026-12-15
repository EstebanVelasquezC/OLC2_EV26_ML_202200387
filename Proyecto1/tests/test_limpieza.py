"""Pruebas de la limpieza determinista (fase 2).

Las dos que hay que poder mostrar en la auditoria:

  test_la_limpieza_no_ajusta_parametros_a_los_datos
      Limpiar una fila no puede depender de las demas. Si dependiera, aplicar
      la limpieza sobre el conjunto completo seria fuga. Esta prueba lo
      verifica limpiando un subconjunto por separado y comparando.

  test_el_centinela_es_coherente_con_las_pildoras_restantes
      Justifica por que -1 se trata como hecho del juego y no como dato
      ausente: coincide con pildoras_restantes = 0 sin una sola contradiccion.
"""

from pathlib import Path

import pandas as pd
import pytest

from src import esquema
from src.limpieza import CENTINELAS, dominios_del_dataset, limpiar

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def limpio(integrado):
    dataset, _ = integrado
    return limpiar(dataset)


# --------------------------------------------------------------------------
# Resultado global
# --------------------------------------------------------------------------
def test_no_quedan_violaciones_de_dominio(limpio):
    df, _ = limpio
    for col, dominio in dominios_del_dataset().items():
        if col not in df.columns:
            continue
        presente = df[col].notna()
        if not presente.any():
            continue
        if dominio.tipo == "categorico":
            malos = int((presente & ~df[col].isin(dominio.valores)).sum())
        else:
            v = pd.to_numeric(df[col], errors="coerce")
            fuera = pd.Series(False, index=df.index)
            if dominio.minimo is not None:
                fuera |= v < dominio.minimo
            if dominio.maximo is not None:
                fuera |= v > dominio.maximo
            malos = int((presente & fuera.fillna(False)).sum())
        assert malos == 0, f"{col}: quedan {malos} valores fuera de dominio"


def test_no_se_descarta_ninguna_fila(limpio, integrado):
    df, rep = limpio
    dataset, _ = integrado
    assert len(df) == len(dataset) == rep.filas


def test_la_etiqueta_y_las_claves_quedan_intactas(limpio, integrado):
    df, _ = limpio
    dataset, _ = integrado
    for col in ("partida_id", "turno", "pierde_vida"):
        assert df[col].equals(dataset[col]), col


def test_los_campos_prohibidos_siguen_fuera(limpio):
    df, _ = limpio
    prohibidas = set(esquema.COLUMNAS_PROHIBIDAS) - {"pierde_vida"}
    assert prohibidas.isdisjoint(df.columns)


# --------------------------------------------------------------------------
# Ausencia de fuga
# --------------------------------------------------------------------------
def test_la_limpieza_no_ajusta_parametros_a_los_datos(integrado):
    """Limpiar un subconjunto da el mismo resultado que limpiar el total.

    Es la propiedad que permite aplicar esta etapa antes de particionar sin
    cometer fuga. Si alguna operacion usara, por ejemplo, la mediana de la
    columna, esta prueba fallaria.
    """
    dataset, _ = integrado
    completo, _ = limpiar(dataset)

    muestra = dataset.sample(3000, random_state=5)
    por_partes, _ = limpiar(muestra)

    esperado = completo.loc[muestra.index, por_partes.columns]
    pd.testing.assert_frame_equal(por_partes, esperado, check_like=True)


# --------------------------------------------------------------------------
# Correcciones concretas
# --------------------------------------------------------------------------
def test_normaliza_categorias_a_la_forma_del_diccionario(limpio):
    df, _ = limpio
    assert set(df["estrategia"].dropna().unique()) <= \
        set(esquema.GAMES.dominios["estrategia"].valores)
    assert set(df["direccion"].dropna().unique()) <= set(esquema.DIRECCIONES)
    assert set(df["blinky_estado"].dropna().unique()) <= {"normal", "vulnerable"}


def test_corrige_los_errores_de_escritura(limpio):
    """nomral y vulnreable son recuperables: no deben caer como invalidos."""
    df, _ = limpio
    for f in esquema.FANTASMAS:
        col = f"{f.lower()}_estado"
        assert not df[col].isin(["nomral", "vulnreable"]).any()


def test_recupera_los_numeros_con_sufijo(limpio, integrado):
    """"5 turnos" vale 5; perderlo seria descartar un dato recuperable."""
    dataset, _ = integrado
    df, rep = limpio

    con_sufijo = dataset["tiempo_poder"].astype("string").str.contains(
        r"[a-zA-Z]", na=False)
    assert con_sufijo.sum() > 0
    assert df.loc[con_sufijo, "tiempo_poder"].notna().all()
    assert rep.columnas["tiempo_poder"].corregidos_formato == int(con_sufijo.sum())


def test_traduce_los_booleanos_textuales(limpio):
    df, _ = limpio
    assert set(df["poder_activo"].dropna().unique()) <= {"0", "1"}


def test_los_valores_imposibles_quedan_como_faltantes(limpio, integrado):
    """Marcar como faltante, no descartar la fila: el resto de la fila sirve."""
    dataset, _ = integrado
    df, _ = limpio
    imposibles = pd.to_numeric(dataset["vidas"], errors="coerce") == -5
    assert imposibles.sum() > 0
    assert df.loc[imposibles, "vidas"].isna().all()
    # La fila sigue ahi y su etiqueta no se toco.
    assert df.loc[imposibles, "pierde_vida"].notna().all()


def test_no_marca_como_error_un_extremo_valido(limpio, integrado):
    """El LEEME advierte contra confundir un extremo valido con un error.

    `dist_min_registrada` no declara maximo, asi que un valor alto es legitimo
    y debe sobrevivir.
    """
    dataset, _ = integrado
    df, _ = limpio
    valores = pd.to_numeric(df["dist_min_registrada"], errors="coerce")
    assert valores.max() > 20
    originales = pd.to_numeric(dataset["dist_min_registrada"], errors="coerce")
    altos = originales > 20
    assert df.loc[altos, "dist_min_registrada"].notna().all()


# --------------------------------------------------------------------------
# Centinela
# --------------------------------------------------------------------------
def test_el_centinela_es_coherente_con_las_pildoras_restantes(limpio):
    """-1 significa "no quedan pildoras", y los datos lo confirman."""
    df, _ = limpio
    marcados = df[df["sin_pildora"] == 1]
    assert len(marcados) > 0

    conocidos = marcados[marcados["pildoras_restantes"].notna()]
    assert (conocidos["pildoras_restantes"] == 0).all()

    contradicciones = df[(df["pildoras_restantes"] == 0) & (df["sin_pildora"] == 0)]
    assert len(contradicciones) == 0


def test_el_centinela_sale_de_la_columna_de_distancia(limpio):
    df, _ = limpio
    marcados = df["sin_pildora"] == 1
    assert df.loc[marcados, "dist_pildora"].isna().all()
    assert (pd.to_numeric(df["dist_pildora"], errors="coerce") >= 0).all()


def test_no_se_crea_una_bandera_constante(limpio):
    """dist_comida no tiene ni un -1: la bandera seria constante e inutil."""
    df, rep = limpio
    assert "sin_comida" not in df.columns
    assert any("sin_comida" in n for n in rep.notas)
    assert "dist_comida" in CENTINELAS      # sigue declarado por si cambia
