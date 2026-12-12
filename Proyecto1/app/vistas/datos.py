"""Vista Datos: carga, calidad, integracion y resumen de limpieza.

Cubre el requisito A del enunciado y la primera fila de D.1. Todo lo que
muestra se calcula sobre los datos cargados en el momento; no hay cifras
escritas a mano ni capturas.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from app import estado as est
from src import esquema
from src.reportes import tabla_columnas, tabla_fuentes


def _tabla(df: pd.DataFrame, max_filas: int = 14, estirar: bool | None = None) -> None:
    """Dibuja una tabla con el alto y el ancho ajustados a su contenido.

    Dos ajustes, los dos para que la vista no obligue a buscar el dato:

    - Alto: por defecto st.dataframe recorta a unas diez filas y agrega su
      propio scroll. Un scroll dentro del scroll de la pagina obliga al lector
      a averiguar sobre cual esta parado, asi que las tablas cortas se dibujan
      completas y solo las largas conservan el recorte.
    - Ancho: una tabla de pocas columnas estirada a toda la pantalla deja los
      valores desperdigados y cuesta seguir la fila con la vista. Por eso solo
      se estiran las tablas con muchas columnas; las angostas se ajustan a su
      contenido.
    """
    if estirar is None:
        estirar = len(df.columns) > 5
    ancho = "stretch" if estirar else "content"
    alto = "content" if 0 < len(df) <= max_filas else None
    if alto:
        st.dataframe(df, width=ancho, hide_index=True, height=alto)
    else:
        st.dataframe(df, width=ancho, hide_index=True)


def _selector_de_origen() -> str | None:
    """Carga masiva: desde una carpeta del disco o subiendo los archivos."""
    st.subheader("Carga del paquete de desarrollo")

    modo = st.radio(
        "Origen de los datos",
        ["Carpeta del proyecto", "Subir archivos"],
        horizontal=True,
        help="El paquete son cinco CSV en UTF-8 mas maze_layouts.json.",
    )

    if modo == "Carpeta del proyecto":
        ruta = st.text_input("Carpeta", value=str(est.DIR_RAW_POR_DEFECTO))
        if not Path(ruta).exists():
            st.error(f"No existe la carpeta: {ruta}")
            return None
        return ruta

    archivos = st.file_uploader(
        "Seleccione los seis archivos del paquete",
        type=["csv", "json", "md"],
        accept_multiple_files=True,
    )
    if not archivos:
        st.info("Esperando archivos. Se admiten los cinco CSV y el JSON de mapas.")
        return None

    nombres = {a.name for a in archivos}
    esperados = {f.archivo for f in esquema.FUENTES.values()} | {esquema.ARCHIVO_MAPAS}
    faltan = esperados - nombres
    if faltan:
        st.warning(f"Faltan archivos del paquete: {', '.join(sorted(faltan))}. "
                   "La carga continua y reporta lo que no encuentre.")
    return est.guardar_subidos(archivos)


def _validacion_estructural(e: est.EstadoDatos) -> None:
    st.subheader("Validación estructural")

    problemas = e.paquete.problemas
    if problemas:
        st.error(f"{len(problemas)} problema(s) de carga detectado(s)")
        _tabla(pd.DataFrame([{"fuente": p.fuente, "tipo": p.tipo,
                              "detalle": p.detalle} for p in problemas]))
    else:
        st.success(
            "Las seis entradas cargaron sin problemas estructurales: todas las "
            "columnas del diccionario están presentes y en el orden declarado, y "
            "los cinco mapas cumplen 15 × 13 con caracteres válidos, cuatro "
            "píldoras y las cuatro posiciones iniciales de fantasma.")

    with st.expander("Huella SHA-256 de los archivos de entrada"):
        st.caption(
            "Prueba verificable de que la copia de los datos no se modificó. "
            "Se recalcula en cada carga.")
        _tabla(pd.DataFrame([{"archivo": k, "sha256": v}
                             for k, v in e.auditoria["hashes_raw"].items()]))


def _calidad_por_fuente(e: est.EstadoDatos) -> None:
    st.subheader("Calidad por fuente")
    st.caption(
        "Un duplicado exacto es una fila repetida entera. Una colisión de clave "
        "es la misma clave con valores distintos. Se miden aparte porque exigen "
        "decisiones diferentes.")

    completa = tabla_fuentes(e.auditoria)
    # Vista compacta: las columnas que responden la pregunta de un vistazo.
    # La tabla completa queda disponible abajo y en el CSV exportable.
    # Encabezados cortos a proposito: con la tipografia a 18 px es el ancho
    # del nombre de la columna, no el del dato, lo que decide si la tabla
    # entra o se recorta. El significado va en el texto de arriba y los
    # nombres completos quedan en el desplegable y en el CSV.
    compacta = (completa[["fuente", "filas", "duplicados_exactos",
                          "filas_tras_deduplicar", "colisiones_clave",
                          "nulos_totales", "violaciones_totales"]]
                .rename(columns={"duplicados_exactos": "duplicados",
                                 "filas_tras_deduplicar": "tras dedup.",
                                 "colisiones_clave": "colisiones",
                                 "nulos_totales": "nulos",
                                 "violaciones_totales": "violaciones"}))

    _tabla(compacta, estirar=True)
    with st.expander("Ver todas las columnas de la auditoría"):
        _tabla(completa, estirar=True)

    st.subheader("Nulos y violaciones de dominio")
    st.caption(
        "Solo las columnas con hallazgos. Un valor ausente y uno imposible se "
        "cuentan aparte: el primero se imputa o se descarta; del segundo hay que "
        "decidir antes si es recuperable.")

    cols = tabla_columnas(e.auditoria)
    if cols.empty:
        st.success("Ninguna columna presenta nulos ni violaciones de dominio.")
        return

    fuentes = sorted(cols["fuente"].unique())
    elegidas = st.multiselect("Filtrar por fuente", fuentes, default=fuentes)
    filtrada = (cols[cols["fuente"].isin(elegidas)]
                .rename(columns={"violaciones_dominio": "violaciones",
                                 "valores_invalidos_observados": "valores inválidos",
                                 "dominio_esperado": "dominio esperado"}))
    _tabla(filtrada, max_filas=26, estirar=True)


def _integridad(e: est.EstadoDatos) -> None:
    st.subheader("Integridad referencial")
    st.caption("Cada relación se audita en ambos sentidos: referencias sin padre "
               "y padres sin registros.")

    integridad = e.auditoria["integridad"]
    simples = {k: v for k, v in integridad.items() if isinstance(v, int)}
    problemas = {k: v for k, v in simples.items() if v > 0}

    izq, der = st.columns(2, gap="large")

    with izq:
        c1, c2 = st.columns(2)
        c1.metric("Auditados", len(simples))
        c2.metric("Con hallazgos", len(problemas),
                  delta=None if problemas else "todo en cero")
        _tabla(pd.DataFrame([{"indicador": k, "valor": v}
                             for k, v in simples.items()]), max_filas=16)

    with der:
        st.caption("**Coordenadas contra el mapa.** Se valida el rango "
                   "numérico y, aparte, que la celda sea transitable en su mapa.")
        _tabla(pd.DataFrame([{"indicador": k, "valor": v}
                             for k, v in e.auditoria["coordenadas"].items()]))

    distribucion = integridad.get("distribucion_fantasmas_por_estado")
    if distribucion:
        # Una sola fila no merece una tabla; si alguna vez deja de ser una
        # sola, la tabla vuelve y el hallazgo salta a la vista.
        if len(distribucion) == 1:
            cuantos, estados = next(iter(distribucion.items()))
            st.caption(f"Fantasmas por estado: los {estados:,} estados tienen "
                       f"exactamente {cuantos}, como declara el diccionario.")
        else:
            st.caption("Fantasmas por estado (el diccionario declara cuatro):")
            _tabla(pd.DataFrame([{"fantasmas por estado": k, "estados": v}
                                 for k, v in sorted(distribucion.items())]))


def _etiqueta(e: est.EstadoDatos) -> None:
    et = e.auditoria["etiqueta"]
    if not et:
        return

    st.subheader("Variable objetivo")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Estados", f"{et['estados']:,}")
    c2.metric("Partidas", f"{et['partidas']:,}")
    c3.metric("Tasa positiva", f"{et['tasa_positiva']:.2%}")
    c4.metric("Base mayoritaria", f"{1 - et['tasa_positiva']:.2%}")

    izq, der = st.columns([3, 2], gap="large")
    with izq:
        st.bar_chart(
            pd.DataFrame({"estados": [et["negativos"], et["positivos"]]},
                         index=["No pierde vida", "Pierde vida"]),
            height=190, horizontal=True)
    with der:
        st.info(
            f"Un clasificador que siempre prediga la clase mayoritaria "
            f"alcanzaría {1 - et['tasa_positiva']:.2%} de Accuracy sin aprender "
            "nada. Esa es la referencia contra la que hay que leer cualquier "
            "métrica.")


def _integracion(e: est.EstadoDatos) -> None:
    st.subheader("Integración")

    if e.integracion is None:
        st.warning("La integración no se ejecutó porque falta alguna fuente.")
        return

    rep, ds = e.integracion, e.dataset
    c1, c2, c3 = st.columns(3)
    c1.metric("Entrada", f"{rep.estados_entrada:,}")
    c2.metric("Salida", f"{rep.estados_salida:,}")
    c3.metric("Columnas", rep.columnas)

    clave_unica = not ds.duplicated(subset=["partida_id", "turno"]).any()
    if clave_unica:
        st.success("Clave (partida_id, turno) única: la integración no multiplicó "
                   "observaciones.")
    else:
        st.error("La clave (partida_id, turno) se repite: hay multiplicación de "
                 "observaciones.")

    st.caption("Deduplicación por fuente, previa a cualquier unión:")
    _tabla(pd.DataFrame([{"fuente": n, **i}
                         for n, i in rep.deduplicacion.items()])
           .rename(columns={"filas_entrada": "entrada",
                            "duplicados_exactos": "duplicados",
                            "filas_salida": "salida",
                            "colisiones_clave_restantes": "colisiones"}))

    izq, der = st.columns(2, gap="large")
    with izq:
        st.caption("**Uniones sin correspondencia.** La clave no encontró "
                   "pareja en la fuente unida.")
        _tabla(pd.DataFrame([{"unión": k, "casos": v}
                             for k, v in rep.uniones_sin_correspondencia.items()]))
    with der:
        st.caption("**Nulos heredados.** La clave sí correspondió, pero el "
                   "valor de origen venía vacío. Es trabajo de la fase 2.")
        _tabla(pd.DataFrame([{"columna": k, "nulos": v}
                             for k, v in rep.nulos_heredados.items()]),
               max_filas=12)

    with st.expander("Notas de integración"):
        for nota in rep.notas:
            st.markdown(f"- {nota}")

    with st.expander("Muestra del dataset integrado"):
        st.caption("Los valores siguen sin limpiar: la fase 1 mide, no corrige.")
        st.dataframe(ds.head(50), width="stretch")


def _descargas(e: est.EstadoDatos) -> None:
    st.subheader("Exportar")
    st.caption("El reporte se genera por código a partir de los datos cargados.")

    from src.reportes import reporte_markdown

    c1, c2, c3 = st.columns(3)
    if e.integracion is not None:
        c1.download_button(
            "Reporte (MD)",
            reporte_markdown(e.auditoria, e.integracion).encode("utf-8"),
            file_name="fase1_auditoria.md", mime="text/markdown",
            width="stretch")
    c2.download_button(
        "Por fuente (CSV)",
        tabla_fuentes(e.auditoria).to_csv(index=False).encode("utf-8"),
        file_name="fase1_auditoria_fuentes.csv", mime="text/csv",
        width="stretch")
    c3.download_button(
        "Por columna (CSV)",
        tabla_columnas(e.auditoria).to_csv(index=False).encode("utf-8"),
        file_name="fase1_auditoria_columnas.csv", mime="text/csv",
        width="stretch")


def render() -> None:
    st.title("Datos")
    st.caption("Carga, calidad, integración y resumen de limpieza.")

    origen = _selector_de_origen()
    if origen is None:
        st.stop()

    with st.spinner("Cargando, auditando e integrando…"):
        e = est.procesar(origen)

    if not e.cargo:
        _validacion_estructural(e)
        st.error("Ninguna fuente cargó. Revise la carpeta o los archivos subidos.")
        st.stop()

    st.divider()
    _validacion_estructural(e)
    st.divider()
    _calidad_por_fuente(e)
    st.divider()
    _integridad(e)
    st.divider()
    _etiqueta(e)
    st.divider()
    _integracion(e)
    st.divider()
    _descargas(e)
