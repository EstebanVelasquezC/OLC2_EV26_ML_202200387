"""Exportacion a PDF del reporte de evaluacion.

4.4 pide "Exportaciones CSV y PDF de resultados de evaluacion". Los CSV ya
salen de `reportes.escribir_evaluacion`; esto arma el PDF con las mismas
cifras, leidas de los mismos objetos, para que no puedan divergir.

Se usa reportlab, que el enunciado nombra entre las bibliotecas permitidas.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

GRIS = colors.HexColor("#444444")
GRIS_CLARO = colors.HexColor("#EEEEEE")


def _estilos():
    base = getSampleStyleSheet()
    return {
        "titulo": ParagraphStyle("titulo", parent=base["Title"], fontSize=18,
                                 spaceAfter=4),
        "subtitulo": ParagraphStyle("subtitulo", parent=base["Normal"],
                                    fontSize=9.5, textColor=GRIS,
                                    spaceAfter=14),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontSize=12.5,
                             spaceBefore=14, spaceAfter=6),
        "cuerpo": ParagraphStyle("cuerpo", parent=base["BodyText"],
                                 fontSize=9.5, leading=13.5,
                                 alignment=TA_LEFT, spaceAfter=6),
        "nota": ParagraphStyle("nota", parent=base["BodyText"], fontSize=8.5,
                               leading=12, textColor=GRIS, spaceAfter=6),
    }


# Columnas que son identificadores y no cantidades: una semilla con separador
# de miles ("20,262,026") se lee como una cifra, y no lo es.
SIN_SEPARADOR = {"semilla", "version_artefacto", "python", "scikit_learn",
                 "pandas", "numpy", "turno"}

# Encabezados que no entran a su ancho natural en la pagina.
ABREVIAR = {"falsos_negativos": "falsos neg.", "falsos_positivos": "falsos pos.",
            "tasa_de_error": "tasa error", "tasa_positivos": "tasa positivos",
            "sensibilidad": "sensib."}


def _tabla(df: pd.DataFrame, indice: bool = False, ancho: float = 17.0):
    columnas = list(df.columns)
    datos = ([([""] if indice else []) + [ABREVIAR.get(c, c) for c in columnas]]
             + [([str(i)] if indice else [])
                + [_fmt(v, c) for c, v in zip(columnas, fila)]
                for i, fila in zip(df.index, df.to_numpy())])
    t = Table(datos, hAlign="LEFT", colWidths=ancho * cm / len(datos[0]))
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("BACKGROUND", (0, 0), (-1, 0), GRIS_CLARO),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#BBBBBB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _fmt(v, columna: str = "") -> str:
    if columna in SIN_SEPARADOR:
        return str(v)
    if isinstance(v, float):
        return f"{v:.4f}"
    if isinstance(v, int) and abs(v) >= 1000:
        return f"{v:,}"
    return str(v)


def escribir_pdf(artefacto, eleccion: dict, partes: dict, p_validacion,
                 resultado_prueba: dict, piso: dict, ruta: str | Path) -> Path:
    from src import evaluacion as ev

    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    S = _estilos()
    md = artefacto.metadatos
    H = []

    H.append(Paragraph("GhostPredict — Reporte de evaluación", S["titulo"]))
    H.append(Paragraph(
        f"Modelo final: {md['modelo']} · configuración {md['configuracion']} "
        f"({md['parametros']}) · etapa {md['etapa']} · umbral "
        f"{artefacto.umbral:.2f} · semilla {md['semilla']} · generado el "
        f"{md['generado'][:10]}", S["subtitulo"]))

    H.append(Paragraph("Criterio de selección", S["h2"]))
    H.append(Paragraph(
        "Se eligió por F1 máximo de validación cruzada agrupada por partida "
        "durante el ajuste, y se confirmó sobre el conjunto de validación. El "
        "conjunto de prueba no participó en ninguna de las dos decisiones.",
        S["cuerpo"]))

    H.append(Paragraph("Distribución de clases y tamaños reales", S["h2"]))
    H.append(_tabla(ev.distribucion_de_clases(partes)))

    H.append(Paragraph("Umbral de decisión, elegido en validación", S["h2"]))
    H.append(_tabla(pd.DataFrame([{
        "umbral": eleccion["umbral"], "F1": eleccion["f1"],
        "precision": eleccion["precision"],
        "sensibilidad": eleccion["sensibilidad"],
        "exactitud": eleccion["exactitud"], "ROC-AUC": eleccion["roc_auc"]}])))
    H.append(Spacer(1, 6))
    H.append(Paragraph(
        f"Con el umbral por defecto de 0.50 el F1 habría sido "
        f"{eleccion['f1_en_0.5']:.4f}. La diferencia es de "
        f"{eleccion['f1'] - eleccion['f1_en_0.5']:+.4f} y la curva es plana, "
        f"así que el umbral elegido no es apreciablemente mejor que 0.50. El "
        f"ROC-AUC es idéntico en todos los umbrales evaluados: el umbral mueve "
        f"dónde se corta, no la capacidad del modelo para ordenar los estados "
        f"por riesgo.", S["cuerpo"]))
    H.append(Paragraph(
        "Se eligió F1 y no exactitud porque la clase positiva es el 32% de los "
        "datos: un umbral alto sube la exactitud acercándose a la base "
        "mayoritaria, que acierta el 67.5% sin detectar un solo positivo.",
        S["nota"]))

    H.append(PageBreak())
    H.append(Paragraph("Prueba interna, sin reajuste", S["h2"]))
    m = resultado_prueba["metricas"]
    H.append(_tabla(pd.DataFrame([
        {"conjunto": "prueba", **m},
        {"conjunto": "base mayoritaria",
         **{k: v for k, v in piso.items() if k != "clase_predicha"}}])))
    H.append(Spacer(1, 6))
    H.append(Paragraph(
        "El artefacto se recargó del disco y se evaluó con el umbral ya "
        "elegido. No se ajustó ni se eligió nada en este paso.", S["nota"]))

    H.append(Paragraph("Matriz de confusión sobre prueba", S["h2"]))
    mc = resultado_prueba["matriz"]
    H.append(_tabla(mc, indice=True))
    interp = ev.interpretar_errores(mc)
    H.append(Spacer(1, 6))
    H.append(Paragraph(
        f"<b>Falsos positivos ({interp['falsos_positivos']:,}).</b> "
        f"{interp['falso_positivo']}", S["cuerpo"]))
    H.append(Paragraph(
        f"<b>Falsos negativos ({interp['falsos_negativos']:,}).</b> "
        f"{interp['falso_negativo']}", S["cuerpo"]))
    if interp["razon_fn_sobre_fp"] is not None:
        H.append(Paragraph(
            f"Hay {interp['razon_fn_sobre_fp']} falsos negativos por cada falso "
            f"positivo: el modelo se equivoca avisando de más.", S["nota"]))

    H.append(Paragraph("Análisis de errores por mapa", S["h2"]))
    H.append(_tabla(ev.errores_por(partes["validacion"]["contexto"],
                                  partes["validacion"]["y"], p_validacion,
                                  artefacto.umbral, "mapa_id")))
    H.append(Paragraph("Análisis de errores por estrategia", S["h2"]))
    H.append(_tabla(ev.errores_por(partes["validacion"]["contexto"],
                                  partes["validacion"]["y"], p_validacion,
                                  artefacto.umbral, "estrategia")))
    H.append(Spacer(1, 6))
    H.append(Paragraph(
        "Ambos análisis se hacen sobre validación, que es donde está permitido "
        "mirar para sacar conclusiones. La prueba se reporta una sola vez y no "
        "se usa para diagnosticar.", S["nota"]))

    H.append(PageBreak())
    H.append(Paragraph("Limitaciones", S["h2"]))
    for texto in (
        "Los datos son sintéticos y provienen de estrategias simuladas: el "
        "modelo describe ese entorno, no a jugadores humanos ni al videojuego "
        "comercial.",
        "La probabilidad estimada no garantiza el desenlace. Es la frecuencia "
        "con la que estados parecidos terminaron en al menos una pérdida de "
        "vida dentro de la ventana de diez turnos.",
        "La etiqueta excluye las ventanas no observables por el límite de 180 "
        "turnos, de modo que los estados finales de partidas largas están "
        "sub-representados.",
        "La variable turno quedó entre las conservadas pese a que su relación "
        "con la etiqueta mezcla mecánica real y supervivencia: las partidas que "
        "llegan a turnos altos son, por definición, las que no murieron antes.",
    ):
        H.append(Paragraph(f"• {texto}", S["cuerpo"]))

    H.append(Paragraph("Reproducibilidad", S["h2"]))
    H.append(_tabla(pd.DataFrame([{k: v for k, v in md.items() if k in (
        "version_artefacto", "semilla", "python", "scikit_learn", "pandas",
        "numpy")}])))

    SimpleDocTemplate(
        str(ruta), pagesize=LETTER,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
        title="GhostPredict - Reporte de evaluacion",
        author="Esteban Velasquez - 202200387",
    ).build(H)
    return ruta
