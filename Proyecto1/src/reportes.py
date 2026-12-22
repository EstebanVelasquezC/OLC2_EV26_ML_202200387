"""Generacion de reportes de auditoria e integracion en Markdown y CSV.

El reporte se genera por codigo a partir de los datos, no se escribe a mano:
asi el "antes" del reporte antes/despues que exige la rubrica es reproducible
y vuelve a salir igual si se repite la corrida.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src import esquema


def tabla_fuentes(auditoria: dict) -> pd.DataFrame:
    filas = []
    for nombre, a in auditoria["fuentes"].items():
        filas.append({
            "fuente": nombre,
            "clave_logica": " + ".join(esquema.FUENTES[nombre].clave),
            "filas": a.filas,
            "duplicados_exactos": a.duplicados_exactos,
            "filas_tras_deduplicar": a.filas_tras_deduplicar,
            "claves_unicas": a.claves_unicas,
            "colisiones_clave": a.colisiones_clave,
            "columnas_con_nulos": len(a.nulos),
            "nulos_totales": sum(a.nulos.values()),
            "columnas_con_violaciones": len(a.violaciones),
            "violaciones_totales": sum(a.violaciones.values()),
        })
    return pd.DataFrame(filas)


def tabla_columnas(auditoria: dict) -> pd.DataFrame:
    filas = []
    for nombre, a in auditoria["fuentes"].items():
        dominios = esquema.FUENTES[nombre].dominios
        for col in dominios:
            nulos = a.nulos.get(col, 0)
            viol = a.violaciones.get(col, 0)
            if not nulos and not viol:
                continue
            filas.append({
                "fuente": nombre,
                "columna": col,
                "nulos": nulos,
                "violaciones_dominio": viol,
                "valores_invalidos_observados": "; ".join(
                    str(v) for v in a.ejemplos.get(col, [])),
                "dominio_esperado": _describir(dominios[col]),
                "nota": dominios[col].nota,
            })
    return pd.DataFrame(filas)


def _describir(d: esquema.Dominio) -> str:
    if d.tipo == "categorico":
        return "{" + ", ".join(map(str, d.valores)) + "}"
    if d.tipo == "conjunto_num":
        return "{" + ", ".join(f"{v:g}" for v in d.valores) + "}"
    if d.tipo == "libre":
        return "texto libre"
    rango = {"entero": "entero", "decimal": "decimal"}[d.tipo]
    if d.minimo is not None and d.maximo is not None:
        rango += f" en [{d.minimo:g}, {d.maximo:g}]"
    elif d.minimo is not None:
        rango += f" >= {d.minimo:g}"
    elif d.maximo is not None:
        rango += f" <= {d.maximo:g}"
    if d.permite_centinela:
        rango += f" (centinela permitido: {', '.join(map(str, d.permite_centinela))})"
    return rango


def _md_tabla(df: pd.DataFrame) -> str:
    if df.empty:
        return "_sin hallazgos_\n"
    enc = "| " + " | ".join(df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    cuerpo = ["| " + " | ".join(
        f"{v:,}" if isinstance(v, (int,)) and not isinstance(v, bool) else str(v)
        for v in fila) + " |" for fila in df.itertuples(index=False)]
    return "\n".join([enc, sep, *cuerpo]) + "\n"


def _md_pares(d: dict) -> str:
    if not d:
        return "_sin hallazgos_\n"
    lineas = ["| indicador | valor |", "| --- | --- |"]
    for k, v in d.items():
        v = f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else str(v)
        lineas.append(f"| {k} | {v} |")
    return "\n".join(lineas) + "\n"


def reporte_markdown(auditoria: dict, integracion) -> str:
    et = auditoria["etiqueta"]
    p = ["# Reporte de auditoria e integracion - Fase 1",
         "",
         "Generado por `python ejecutar.py fase1`. Mide el estado de los datos tal",
         "como llegaron; ninguna correccion se aplica en esta fase.",
         "",
         "## 1. Carga y validacion estructural",
         ""]

    if auditoria["problemas_carga"]:
        p.append("Problemas detectados durante la carga:\n")
        p += [f"- {x}" for x in auditoria["problemas_carga"]]
    else:
        p.append("Las seis entradas cargaron sin problemas estructurales: todas las "
                 "columnas del diccionario estan presentes, en el orden declarado, y "
                 "los cinco mapas cumplen 15 x 13 con caracteres validos, cuatro "
                 "pildoras y las cuatro posiciones iniciales de fantasma.")
    p += ["", "### Huella SHA-256 de los archivos de entrada", "",
          "Prueba verificable de que la copia de `data/raw/` no se modifico.", ""]
    p.append(_md_tabla(pd.DataFrame(
        [{"archivo": k, "sha256": v} for k, v in auditoria["hashes_raw"].items()])))

    p += ["## 2. Auditoria por fuente", "", _md_tabla(tabla_fuentes(auditoria))]
    p += ["## 3. Nulos y violaciones de dominio, por columna", "",
          "Solo se listan las columnas con hallazgos. Los nulos se cuentan aparte de",
          "las violaciones: un valor ausente y un valor imposible exigen decisiones",
          "distintas en la fase 2.", "",
          _md_tabla(tabla_columnas(auditoria))]

    p += ["## 4. Integridad referencial y cardinalidades", "",
          _md_pares(auditoria["integridad"])]
    p += ["## 5. Coordenadas contra el mapa", "",
          "Se valida el rango numerico y, por separado, que la celda sea transitable.", "",
          _md_pares(auditoria["coordenadas"])]

    p += ["## 6. Variable objetivo", "",
          f"- Estados etiquetados: {et['estados']:,} en {et['partidas']:,} partidas",
          f"- Positivos (`pierde_vida = 1`): {et['positivos']:,}",
          f"- Negativos: {et['negativos']:,}",
          f"- Nulos en la etiqueta: {et['nulos']:,}",
          f"- Tasa positiva: {et['tasa_positiva']:.2%}",
          "",
          "El desbalance es moderado. Un clasificador base de clase mayoritaria",
          f"alcanzaria {1 - et['tasa_positiva']:.2%} de Accuracy sin aprender nada,",
          "que es la referencia contra la que hay que leer cualquier metrica.", ""]

    p += ["## 7. Integracion", "",
          _md_tabla(pd.DataFrame([
              {"fuente": n, **i} for n, i in integracion.deduplicacion.items()])),
          f"- Estados de entrada: {integracion.estados_entrada:,}",
          f"- Estados de salida: {integracion.estados_salida:,}",
          f"- Estados descartados: {integracion.estados_descartados:,}",
          f"- Columnas del dataset integrado: {integracion.columnas}",
          "", "### Uniones sin correspondencia", "",
          _md_pares(integracion.uniones_sin_correspondencia),
          "### Nulos heredados tras la integracion", "",
          "La clave tuvo correspondencia pero el valor de origen venia vacio.", "",
          _md_pares(integracion.nulos_heredados),
          "### Notas de integracion", ""]
    p += [f"- {n}" for n in integracion.notas]
    return "\n".join(p) + "\n"


def reporte_limpieza_markdown(rep) -> str:
    """Reporte antes/despues de la limpieza (rubrica: 1 punto directo)."""
    t = rep.tabla()
    tocadas = t[(t[["corregidos_formato", "corregidos_categoria",
                    "corregidos_booleano", "centinelas_separados",
                    "marcados_faltantes"]].sum(axis=1) > 0)]

    p = ["# Reporte antes/despues de limpieza - Fase 2",
         "",
         "Generado por `python ejecutar.py fase2`. Compara el estado de cada",
         "variable antes y despues de la limpieza determinista.",
         "",
         "## 1. Resumen",
         "",
         f"- Filas: {rep.filas:,} (ninguna descartada)",
         f"- Columnas con algo que reportar: {len(t)}",
         f"- Columnas efectivamente corregidas: {len(tocadas)}",
         f"- Violaciones de dominio antes: {int(t['violaciones_antes'].sum()):,}",
         f"- Violaciones de dominio despues: {int(t['violaciones_despues'].sum()):,}",
         f"- Valores recuperados de formatos mixtos: {int(t['corregidos_formato'].sum()):,}",
         f"- Categorias normalizadas: {int(t['corregidos_categoria'].sum()):,}",
         f"- Booleanos textuales traducidos: {int(t['corregidos_booleano'].sum()):,}",
         f"- Centinelas separados en bandera: {int(t['centinelas_separados'].sum()):,}",
         f"- Valores imposibles marcados como faltantes: {int(t['marcados_faltantes'].sum()):,}",
         "",
         "## 2. Detalle por variable",
         "",
         "`nulos_antes` cuenta los valores que ya venian vacios; "
         "`marcados_faltantes` son los imposibles que la limpieza convirtio en "
         "nulos. Se cuentan aparte porque tienen origen distinto.",
         "",
         _md_tabla(t),
         "## 3. Criterios aplicados",
         ""]
    p += [f"- {n}" for n in rep.notas]
    p += ["",
          "## 4. Que NO hace esta etapa",
          "",
          "- No imputa, no escala y no codifica: esas operaciones ajustan "
          "parametros a partir de los datos y van dentro del Pipeline, que se "
          "ajusta solo con el conjunto de entrenamiento.",
          "- No descarta filas.",
          "- No toca la etiqueta `pierde_vida` ni las claves.",
          "- No marca como error un valor extremo que el diccionario admite: "
          "solo se corrige lo que cae fuera del dominio declarado.",
          ""]
    return "\n".join(p) + "\n"


def reporte_particion_markdown(rep) -> str:
    p = ["# Particiones - Fase 2",
         "",
         "Generado por `python ejecutar.py fase2`. El reparto se congela en "
         "disco y no se recalcula.",
         "",
         f"- Semilla: `{rep.semilla}`",
         f"- Proporciones solicitadas: "
         + ", ".join(f"{k} {v:.0%}" for k, v in rep.proporciones.items()),
         f"- Partidas en mas de un conjunto: **{rep.solapamientos}**",
         "",
         "## Reparto obtenido",
         "",
         _md_tabla(rep.resumen),
         "Las proporciones de estados no son exactamente 70/15/15 porque el "
         "reparto es por partida completa y las partidas tienen distinta "
         "cantidad de estados (de 32 a 180).",
         "",
         "## Criterios",
         ""]
    p += [f"- {n}" for n in rep.notas]
    return "\n".join(p) + "\n"


def escribir_particion(rep, asignacion, dir_reportes: str | Path) -> dict:
    d = Path(dir_reportes)
    d.mkdir(parents=True, exist_ok=True)
    salidas = {}
    (d / "fase2_particiones.md").write_text(reporte_particion_markdown(rep),
                                            encoding="utf-8")
    salidas["markdown"] = d / "fase2_particiones.md"
    rep.resumen.to_csv(d / "fase2_particiones.csv", index=False, encoding="utf-8")
    salidas["csv"] = d / "fase2_particiones.csv"
    return salidas


def reporte_caracteristicas_markdown(train, constructor, comparacion) -> str:
    nuevas = constructor.columnas_creadas()
    p = ["# Ingenieria de caracteristicas - Fase 2",
         "",
         f"{len(nuevas)} variables construidas, evaluadas sobre entrenamiento.",
         "",
         "## Manhattan frente a BFS",
         "",
         "El enunciado pide implementar ambas y compararlas. Manhattan ignora "
         "paredes y es cota inferior del camino real; el BFS las respeta.",
         "",
         _md_tabla(comparacion),
         "## Representacion de lo ausente",
         "",
         "- Coordenada faltante: la distancia a ese fantasma queda nula. No se "
         "inventa una posicion.",
         "- Ningun fantasma no vulnerable localizado: bandera `sin_amenaza` "
         "mas distancia nula, en lugar de un numero grande arbitrario. Un "
         "numero grande afirmaria que hay una amenaza muy lejos cuando lo "
         "cierto es que no se sabe de ninguna.",
         "- Celda sin camino o fuera del laberinto: nulo, por la misma razon.",
         "",
         "La imputacion de esos nulos ocurre despues, dentro del Pipeline, "
         "ajustada solo con entrenamiento.",
         ""]
    return "\n".join(p) + "\n"


def reporte_seleccion_markdown(rep) -> str:
    t = rep.tabla
    conservadas = t[t["decision"] == "conservada"]
    p = ["# Seleccion de caracteristicas - Fase 2",
         "",
         f"- Conservadas: **{len(rep.conservadas)}**",
         f"- Descartadas: **{int((t['decision'] == 'descartada').sum())}**",
         f"- Metadatos (no predictores): "
         f"**{int((t['decision'] == 'metadato').sum())}**",
         "",
         "## Umbrales",
         "",
         "Las columnas que el diccionario declara irrelevantes funcionan como "
         "grupo de control. Sus maximos:",
         ""]
    p += [f"- {m.replace('_', ' ')}: `{v:.5f}`" for m, v in rep.umbrales.items()]
    p += ["", "## Criterios", ""]
    p += [f"- {n}" for n in rep.notas]
    p += ["", "## Variables conservadas", "",
          _md_tabla(conservadas[["columna", "importancia_bosque",
                                 "informacion_mutua", "efecto_d"]].head(25)),
          "## Variables descartadas y su motivo", "",
          _md_tabla(t[t["decision"] == "descartada"][
              ["columna", "categoria", "efecto_d", "motivo"]]),
          "## Suministrables desde la interfaz", "",
          "El enunciado exige que el modelo final use solo variables que la "
          "interfaz pueda suministrar. La comprobacion esta automatizada.", "",
          _md_tabla(rep.suministrables["origen"].value_counts()
                    .rename_axis("origen").reset_index(name="variables")),
          ]
    return "\n".join(p) + "\n"


def escribir_caracteristicas(train, constructor, comparacion, rep_sel,
                             dir_reportes: str | Path) -> dict:
    d = Path(dir_reportes)
    d.mkdir(parents=True, exist_ok=True)
    salidas = {}
    (d / "fase2_caracteristicas.md").write_text(
        reporte_caracteristicas_markdown(train, constructor, comparacion),
        encoding="utf-8")
    salidas["caracteristicas_md"] = d / "fase2_caracteristicas.md"
    comparacion.to_csv(d / "fase2_manhattan_vs_bfs.csv", index=False,
                       encoding="utf-8")
    salidas["comparacion_csv"] = d / "fase2_manhattan_vs_bfs.csv"
    (d / "fase2_seleccion.md").write_text(reporte_seleccion_markdown(rep_sel),
                                          encoding="utf-8")
    salidas["seleccion_md"] = d / "fase2_seleccion.md"
    rep_sel.tabla.to_csv(d / "fase2_seleccion.csv", index=False, encoding="utf-8")
    salidas["seleccion_csv"] = d / "fase2_seleccion.csv"
    return salidas


def escribir_limpieza(rep, dir_reportes: str | Path) -> dict:
    d = Path(dir_reportes)
    d.mkdir(parents=True, exist_ok=True)
    salidas = {}
    (d / "fase2_limpieza.md").write_text(reporte_limpieza_markdown(rep),
                                         encoding="utf-8")
    salidas["markdown"] = d / "fase2_limpieza.md"
    rep.tabla().to_csv(d / "fase2_limpieza_antes_despues.csv",
                       index=False, encoding="utf-8")
    salidas["csv"] = d / "fase2_limpieza_antes_despues.csv"
    return salidas


def escribir(auditoria: dict, integracion, dir_reportes: str | Path) -> dict:
    d = Path(dir_reportes)
    d.mkdir(parents=True, exist_ok=True)

    salidas = {}
    (d / "fase1_auditoria.md").write_text(
        reporte_markdown(auditoria, integracion), encoding="utf-8")
    salidas["markdown"] = d / "fase1_auditoria.md"

    tabla_fuentes(auditoria).to_csv(d / "fase1_auditoria_fuentes.csv",
                                    index=False, encoding="utf-8")
    salidas["csv_fuentes"] = d / "fase1_auditoria_fuentes.csv"

    tabla_columnas(auditoria).to_csv(d / "fase1_auditoria_columnas.csv",
                                     index=False, encoding="utf-8")
    salidas["csv_columnas"] = d / "fase1_auditoria_columnas.csv"

    return salidas


# --------------------------------------------------------------------------
# Fase 3: entrenamiento y experimentacion
# --------------------------------------------------------------------------
_NOMBRES_MODELO = {"regresion_logistica": "Regresión logística",
                   "arbol_decision": "Árbol de decisión",
                   "random_forest": "Random Forest"}


def tabla_etapas(registro: pd.DataFrame) -> pd.DataFrame:
    """La tabla que pide C.3: los tres modelos por las cuatro etapas.

    En E4 hay varias configuraciones por modelo; se toma la mejor por F1 de
    validacion cruzada, que es la que representa a la etapa, y el detalle
    completo queda en la tabla de configuraciones.
    """
    mejor = (registro.sort_values("cv_f1", ascending=False)
             .groupby(["etapa", "modelo"], as_index=False).first())
    tabla = mejor.pivot(index="modelo", columns="etapa", values="cv_f1")
    tabla.index = [_NOMBRES_MODELO.get(i, i) for i in tabla.index]
    return tabla.reset_index().rename(columns={"index": "modelo"})


def reporte_experimentos_markdown(registro: pd.DataFrame, notas: dict,
                                  piso: dict) -> str:
    L = []
    A = L.append
    A("# Fase 3 — Entrenamiento y experimentación")
    A("")
    A("Tres clasificadores sobre cuatro etapas acumulativas, con el mismo "
      "reparto por partida completa congelado en la fase 2 y validación "
      "cruzada agrupada de tres pliegues. El conjunto de prueba no se toca "
      "aquí: queda reservado para el informe final, como pide C.1.")
    A("")

    A("## Las cuatro etapas")
    A("")
    for nombre in sorted(notas):
        n = notas[nombre]
        A(f"**{nombre} — {n['descripcion']}** · {n['variables']} variables de "
          f"entrada")
        for nota in n["notas"]:
            A("")
            A(f"> {nota}")
        A("")

    A("## Clasificador base: clase mayoritaria")
    A("")
    A(f"Predice siempre la clase {piso['clase_predicha']} (no pierde vida).")
    A("")
    A(_md_tabla(pd.DataFrame([{
        "exactitud": round(piso["exactitud"], 4),
        "precision": round(piso["precision"], 4),
        "sensibilidad": round(piso["sensibilidad"], 4),
        "F1": round(piso["f1"], 4),
        "ROC-AUC": round(piso["roc_auc"], 4)}])))
    A("")
    A("Su exactitud es alta y engañosa: acierta en todos los negativos y no "
      "detecta ni un solo positivo. Por eso el criterio de comparación es F1 "
      "y ROC-AUC sobre la clase positiva, no la exactitud.")
    A("")

    A("## Resultados por etapa (F1 de validación cruzada)")
    A("")
    t = tabla_etapas(registro).copy()
    for c in t.columns[1:]:
        t[c] = t[c].round(4)
    A(_md_tabla(t))
    A("")

    A("## Detalle de todas las configuraciones")
    A("")
    det = registro[["etapa", "modelo", "configuracion", "parametros",
                    "variables_entrada", "columnas_tras_preprocesar",
                    "cv_f1", "cv_f1_desv", "cv_roc_auc", "val_f1",
                    "val_roc_auc", "segundos_ajuste_final"]].copy()
    det["modelo"] = det["modelo"].map(lambda m: _NOMBRES_MODELO.get(m, m))
    for c in ("cv_f1", "cv_f1_desv", "cv_roc_auc", "val_f1", "val_roc_auc"):
        det[c] = det[c].round(4)
    det = det.rename(columns={"variables_entrada": "variables",
                              "columnas_tras_preprocesar": "columnas",
                              "segundos_ajuste_final": "segundos"})
    A(_md_tabla(det))
    A("")
    A(f"Semilla: {int(registro['semilla'].iloc[0])}. "
      f"Pliegues: {int(registro['pliegues'].iloc[0])}. "
      f"Tiempo total de ajuste registrado: "
      f"{registro['segundos_validacion_cruzada'].sum():.0f} s en validación "
      f"cruzada y {registro['segundos_ajuste_final'].sum():.0f} s en los "
      f"ajustes finales.")
    A("")
    A("El registro completo, con las cinco métricas por configuración y la "
      "desviación entre pliegues, está en `experimentos/registro.csv`.")
    return "\n".join(L)


def escribir_experimentos(registro: pd.DataFrame, notas: dict, piso: dict,
                          dir_reportes: str | Path,
                          dir_experimentos: str | Path) -> dict:
    d = Path(dir_reportes)
    d.mkdir(parents=True, exist_ok=True)
    e = Path(dir_experimentos)
    e.mkdir(parents=True, exist_ok=True)

    salidas = {}
    (d / "fase3_experimentos.md").write_text(
        reporte_experimentos_markdown(registro, notas, piso), encoding="utf-8")
    salidas["markdown"] = d / "fase3_experimentos.md"

    registro.to_csv(e / "registro.csv", index=False, encoding="utf-8")
    salidas["registro_csv"] = e / "registro.csv"

    tabla_etapas(registro).to_csv(d / "fase3_etapas.csv", index=False,
                                  encoding="utf-8")
    salidas["etapas_csv"] = d / "fase3_etapas.csv"
    return salidas


# --------------------------------------------------------------------------
# Fase 4: evaluacion final, umbral y prueba interna
# --------------------------------------------------------------------------
def reporte_evaluacion_markdown(artefacto, eleccion: dict, partes: dict,
                                p_validacion, resultado_prueba: dict,
                                piso: dict) -> str:
    from src import evaluacion

    L, A = [], None
    A = L.append
    md = artefacto.metadatos

    A("# Fase 4 — Evaluación, umbral y prueba interna")
    A("")
    A(f"Modelo final: **{md['etapa']} · {md['modelo']} · "
      f"{md['configuracion']}** (`{md['parametros']}`), ajustado con "
      f"{md['entrenado_con_estados']:,} estados de "
      f"{md['entrenado_con_partidas']:,} partidas en "
      f"{md['segundos_ajuste']} s.")
    A("")
    A("## Criterio de selección")
    A("")
    A("Se eligió por F1 máximo de validación cruzada agrupada durante el "
      "ajuste, y se confirmó sobre el conjunto de validación. La prueba no "
      "participó en ninguna de las dos decisiones.")
    A("")

    A("## Distribución de clases y tamaños reales")
    A("")
    dist = evaluacion.distribucion_de_clases(partes).copy()
    dist["tasa_positivos"] = dist["tasa_positivos"].round(4)
    A(_md_tabla(dist))
    A("")

    A("## Umbral de decisión, elegido en validación")
    A("")
    A(f"**Umbral {eleccion['umbral']:.2f}**, por {eleccion['criterio']}.")
    A("")
    A(_md_tabla(pd.DataFrame([{
        "umbral": eleccion["umbral"],
        "F1": round(eleccion["f1"], 4),
        "precision": round(eleccion["precision"], 4),
        "sensibilidad": round(eleccion["sensibilidad"], 4),
        "exactitud": round(eleccion["exactitud"], 4),
        "ROC-AUC": round(eleccion["roc_auc"], 4)}])))
    A("")
    A(f"Con el umbral por defecto de 0.50 el F1 habría sido "
      f"{eleccion['f1_en_0.5']:.4f}; elegirlo aporta "
      f"{eleccion['f1'] - eleccion['f1_en_0.5']:+.4f}.")
    A("")
    A("**Por qué F1 y no exactitud.** La clase positiva es el 32% de los "
      "datos. Un umbral alto sube la exactitud acercándose a la base "
      "mayoritaria, que acierta el 67.5% sin detectar un solo positivo: "
      "optimizar exactitud empuja al modelo justo hacia donde deja de servir.")
    A("")
    if "alternativa_sensibilidad" in eleccion:
        alt = eleccion["alternativa_sensibilidad"]
        A(f"**Alternativa orientada a sensibilidad.** Si se exigiera detectar "
          f"al menos el {alt['sensibilidad_minima']:.0%} de las muertes, el "
          f"umbral sería {alt['umbral']:.2f}: sensibilidad "
          f"{alt['sensibilidad']:.4f} pero precisión {alt['precision']:.4f} "
          f"y F1 {alt['f1']:.4f}. Se reporta y no se adopta porque el "
          f"enunciado no fija ninguna función de costo, y fabricar una sería "
          f"inventar un requisito; queda a la vista para que la decisión esté "
          f"argumentada en lugar de supuesta.")
        A("")

    A("## Prueba interna, sin reajuste")
    A("")
    A("El artefacto se recargó del disco y se evaluó con el umbral ya "
      "elegido. No se ajustó ni se eligió nada en este paso.")
    A("")
    m = resultado_prueba["metricas"]
    A(_md_tabla(pd.DataFrame([
        {"conjunto": "prueba", "exactitud": round(m["exactitud"], 4),
         "precision": round(m["precision"], 4),
         "sensibilidad": round(m["sensibilidad"], 4),
         "F1": round(m["f1"], 4), "ROC-AUC": round(m["roc_auc"], 4)},
        {"conjunto": "base mayoritaria", "exactitud": round(piso["exactitud"], 4),
         "precision": round(piso["precision"], 4),
         "sensibilidad": round(piso["sensibilidad"], 4),
         "F1": round(piso["f1"], 4), "ROC-AUC": round(piso["roc_auc"], 4)}])))
    A("")

    A("## Matriz de confusión sobre prueba")
    A("")
    mc = resultado_prueba["matriz"]
    A(_md_tabla(mc.reset_index().rename(columns={"index": ""})))
    A("")
    interp = evaluacion.interpretar_errores(mc)
    A(f"- **Falsos positivos ({interp['falsos_positivos']:,}).** "
      f"{interp['falso_positivo']}")
    A(f"- **Falsos negativos ({interp['falsos_negativos']:,}).** "
      f"{interp['falso_negativo']}")
    if interp["razon_fn_sobre_fp"] is not None:
        A("")
        A(f"Hay {interp['razon_fn_sobre_fp']} falsos negativos por cada falso "
          f"positivo. El umbral elegido por F1 no distingue entre los dos "
          f"tipos de error; si se decidiera que el falso negativo cuesta más, "
          f"la alternativa de la sección anterior es el camino para moverlo.")
    A("")

    A("## Análisis de errores por mapa")
    A("")
    err_mapa = evaluacion.errores_por(
        partes["validacion"]["contexto"], partes["validacion"]["y"],
        p_validacion, artefacto.umbral, "mapa_id")
    A(_md_tabla(err_mapa.round(4)))
    A("")
    A("## Análisis de errores por estrategia")
    A("")
    err_est = evaluacion.errores_por(
        partes["validacion"]["contexto"], partes["validacion"]["y"],
        p_validacion, artefacto.umbral, "estrategia")
    A(_md_tabla(err_est.round(4)))
    A("")
    A("Ambos análisis se hacen sobre validación: es donde está permitido mirar "
      "para sacar conclusiones. La prueba se reporta una sola vez y no se usa "
      "para diagnosticar.")
    A("")

    A("## Limitaciones")
    A("")
    A("- Los datos son sintéticos y provienen de estrategias simuladas por el "
      "auxiliar: el modelo describe ese entorno, no a jugadores humanos ni al "
      "videojuego comercial.")
    A("- La probabilidad estimada no garantiza el desenlace. Es la frecuencia "
      "con la que estados parecidos terminaron en muerte dentro de la ventana "
      "de diez turnos en los datos observados.")
    A("- La etiqueta excluye las ventanas no observables por el límite de 180 "
      "turnos, de modo que los estados finales de partidas largas están "
      "sub-representados.")
    A("- `turno` quedó entre las variables conservadas pese a que su relación "
      "con la etiqueta mezcla mecánica real y supervivencia: las partidas que "
      "llegan a turnos altos son, por definición, las que no murieron antes.")
    A("")
    A("## Reproducibilidad")
    A("")
    A(_md_tabla(pd.DataFrame([{k: v for k, v in md.items() if k in (
        "version_artefacto", "generado", "semilla", "python",
        "scikit_learn", "pandas", "numpy")}])))
    return "\n".join(L)


def escribir_evaluacion(artefacto, eleccion: dict, partes: dict,
                        p_validacion, resultado_prueba: dict, piso: dict,
                        dir_reportes: str | Path) -> dict:
    from src import evaluacion

    d = Path(dir_reportes)
    d.mkdir(parents=True, exist_ok=True)
    salidas = {}

    (d / "fase4_evaluacion.md").write_text(
        reporte_evaluacion_markdown(artefacto, eleccion, partes, p_validacion,
                                    resultado_prueba, piso),
        encoding="utf-8")
    salidas["markdown"] = d / "fase4_evaluacion.md"

    eleccion["tabla"].to_csv(d / "fase4_umbral_validacion.csv", index=False,
                             encoding="utf-8")
    salidas["umbral_csv"] = d / "fase4_umbral_validacion.csv"

    resultado_prueba["matriz"].to_csv(d / "fase4_matriz_confusion.csv",
                                      encoding="utf-8")
    salidas["matriz_csv"] = d / "fase4_matriz_confusion.csv"

    m = resultado_prueba["metricas"]
    pd.DataFrame([
        {"conjunto": "prueba", **{k: round(v, 6) for k, v in m.items()}},
        {"conjunto": "base_mayoritaria",
         **{k: round(v, 6) for k, v in piso.items() if k != "clase_predicha"}},
    ]).to_csv(d / "fase4_metricas.csv", index=False, encoding="utf-8")
    salidas["metricas_csv"] = d / "fase4_metricas.csv"

    for col, nombre in (("mapa_id", "mapa"), ("estrategia", "estrategia")):
        evaluacion.errores_por(partes["validacion"]["contexto"],
                               partes["validacion"]["y"], p_validacion,
                               artefacto.umbral, col).to_csv(
            d / f"fase4_errores_por_{nombre}.csv", index=False,
            encoding="utf-8")
        salidas[f"errores_{nombre}_csv"] = d / f"fase4_errores_por_{nombre}.csv"

    evaluacion.distribucion_de_clases(partes).to_csv(
        d / "fase4_distribucion_clases.csv", index=False, encoding="utf-8")
    salidas["distribucion_csv"] = d / "fase4_distribucion_clases.csv"

    # Los reportes describen a UN modelo concreto. Si despues se activa otro
    # desde la interfaz, hay que poder detectarlo: por eso queda escrita su
    # identidad junto a las cifras.
    import json
    (d / "fase4_modelo.json").write_text(json.dumps({
        "modelo": artefacto.metadatos.get("modelo"),
        "configuracion": artefacto.metadatos.get("configuracion"),
        "umbral": artefacto.umbral,
        "generado": artefacto.metadatos.get("generado"),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    salidas["modelo_json"] = d / "fase4_modelo.json"

    # El PDF se arma con los mismos objetos que los CSV, no releyendolos, para
    # que las dos exportaciones no puedan divergir.
    from src import pdf
    salidas["pdf"] = pdf.escribir_pdf(
        artefacto, eleccion, partes, p_validacion, resultado_prueba, piso,
        d / "fase4_evaluacion.pdf")
    return salidas
