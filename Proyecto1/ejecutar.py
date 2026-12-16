"""Punto de entrada por linea de comandos de GhostPredict.

Uso:
    python ejecutar.py fase1     carga, auditoria e integracion
    python ejecutar.py fase2     limpieza, particiones, EDA y caracteristicas
    python ejecutar.py fase3     entrenamiento y las cuatro etapas
    python ejecutar.py fase4     umbral, evaluacion, persistencia y prueba
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

import pandas as pd                      # noqa: E402

from src import auditoria as aud          # noqa: E402
from src import carga, laberinto, limpieza, particiones, reportes  # noqa: E402
from src import caracteristicas, seleccion  # noqa: E402
from src import integracion  # noqa: E402
from src import experimentos, modelos  # noqa: E402
from src import evaluacion, persistencia  # noqa: E402


def cargar_config(ruta: Path) -> dict:
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


def fase1(cfg: dict) -> int:
    t0 = time.perf_counter()
    rutas = cfg["rutas"]

    print("[1/4] Cargando el paquete de desarrollo...")
    paquete = carga.cargar_paquete(RAIZ / rutas["raw"])
    for p in paquete.problemas:
        print(f"      aviso: {p}")
    if not paquete.tablas:
        print("ERROR: ninguna fuente cargo. Revise data/raw/.")
        return 1
    for nombre, df in paquete.tablas.items():
        print(f"      {nombre}: {len(df):,} filas x {len(df.columns)} columnas")

    print("[2/4] Auditando fuentes, integridad y coordenadas...")
    reporte_aud = aud.auditar(paquete)

    print("[3/4] Integrando a un estado por fila...")
    dataset, reporte_int = integracion.integrar(paquete)
    print(f"      dataset integrado: {len(dataset):,} filas x {len(dataset.columns)} columnas")

    destino = RAIZ / rutas["interim"] / "estados_integrados.parquet"
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        dataset.to_parquet(destino, index=False)
    except Exception:
        destino = destino.with_suffix(".csv")
        dataset.to_csv(destino, index=False, encoding="utf-8")
    print(f"      guardado en {destino.relative_to(RAIZ)}")

    print("[4/4] Escribiendo reportes...")
    salidas = reportes.escribir(reporte_aud, reporte_int, RAIZ / rutas["reportes"])
    for k, v in salidas.items():
        print(f"      {k}: {Path(v).relative_to(RAIZ)}")

    print(f"\nFase 1 completada en {time.perf_counter() - t0:.1f} s")
    return 0


def fase2(cfg: dict) -> int:
    t0 = time.perf_counter()
    rutas = cfg["rutas"]

    origen = RAIZ / rutas["interim"] / "estados_integrados.parquet"
    if not origen.exists():
        print("No existe el dataset integrado. Ejecute antes: python ejecutar.py fase1")
        return 1

    print("[1/7] Cargando el dataset integrado...")
    dataset = pd.read_parquet(origen)
    print(f"      {len(dataset):,} filas x {len(dataset.columns)} columnas")

    print("[2/7] Limpiando (normalizacion, formatos, dominios, centinelas)...")
    limpio, rep = limpieza.limpiar(dataset)
    t = rep.tabla()
    print(f"      violaciones de dominio: {int(t['violaciones_antes'].sum()):,}"
          f" -> {int(t['violaciones_despues'].sum()):,}")
    print(f"      filas conservadas: {len(limpio):,} de {len(dataset):,}")
    for bandera, col, _motivo, cuantos in rep.banderas_creadas:
        print(f"      bandera {bandera}: {cuantos:,} centinelas separados de {col}")

    print("[3/7] Reconstruyendo faltantes por identidad...")
    laberintos = laberinto.cargar(str(RAIZ / rutas["raw"]))
    incumplidas = limpieza.verificar_identidades(limpio, laberintos)
    malas = int(incumplidas["incumplimientos"].sum())
    if malas:
        print(f"      ERROR: {malas} estados incumplen una identidad declarada")
        print(incumplidas.to_string(index=False))
        return 1
    limpio, recuperados = limpieza.reconstruir_por_identidad(limpio, laberintos)
    for col, n in recuperados.items():
        if n:
            print(f"      {col}: {n:,} valores recuperados exactos")
    rep.notas.append(
        "Reconstruccion por identidad: "
        + ", ".join(f"{c} {n:,}" for c, n in recuperados.items() if n)
        + ". El total de cada identidad sale del estado o de maze_layouts.json, "
          "nunca de una estadistica del conjunto, asi que no hay fuga.")

    destino = RAIZ / rutas["processed"] / "estados_limpios.parquet"
    destino.parent.mkdir(parents=True, exist_ok=True)
    limpio.to_parquet(destino, index=False)
    print(f"      guardado en {destino.relative_to(RAIZ)}")

    print("[4/7] Escribiendo el reporte antes/despues...")
    salidas = reportes.escribir_limpieza(rep, RAIZ / rutas["reportes"])
    for k, v in salidas.items():
        print(f"      {k}: {Path(v).relative_to(RAIZ)}")

    print("[5/7] Particionando por partida completa...")
    asignacion, rep_part = particiones.dividir(
        limpio, cfg["semilla"], cfg["particiones"])
    if rep_part.solapamientos:
        print(f"      ERROR: {rep_part.solapamientos} partidas en dos conjuntos")
        return 1
    for fila in rep_part.resumen.itertuples(index=False):
        print(f"      {fila.conjunto:14s} {fila.partidas:5d} partidas"
              f"  {fila.estados:7,d} estados ({fila.pct_estados:5.2f}%)"
              f"  tasa {fila.tasa_positiva:.4f}")

    ruta_part = RAIZ / rutas["processed"] / "particiones.parquet"
    asignacion.to_parquet(ruta_part, index=False)
    print(f"      congelado en {ruta_part.relative_to(RAIZ)}")
    salidas = reportes.escribir_particion(rep_part, asignacion,
                                          RAIZ / rutas["reportes"])
    for k, v in salidas.items():
        print(f"      {k}: {Path(v).relative_to(RAIZ)}")

    print("[6/7] Construyendo caracteristicas (Manhattan y BFS)...")
    constructor = caracteristicas.ConstructorCaracteristicas(laberintos)
    con_caract = constructor.transform(limpio)
    nuevas = constructor.columnas_creadas()
    print(f"      {len(nuevas)} variables nuevas; dataset {con_caract.shape[1]} columnas")

    conjuntos = particiones.aplicar(con_caract, asignacion)
    train = conjuntos["entrenamiento"]
    comparacion = caracteristicas.comparar_manhattan_bfs(train)
    gana_bfs = int((comparacion["gana"] == "BFS").sum())
    print(f"      Manhattan vs BFS: gana BFS en {gana_bfs} de {len(comparacion)} comparaciones")

    ruta_car = RAIZ / rutas["processed"] / "estados_con_caracteristicas.parquet"
    con_caract.to_parquet(ruta_car, index=False)
    print(f"      guardado en {ruta_car.relative_to(RAIZ)}")

    print("[7/7] Seleccionando caracteristicas sobre entrenamiento...")
    rep_sel = seleccion.seleccionar(train, semilla=cfg["semilla"])
    print(f"      conservadas {len(rep_sel.conservadas)}; descartadas "
          f"{sum(len(v) for v in rep_sel.descartadas.values())}")
    for cat, cols in rep_sel.descartadas.items():
        if cols:
            print(f"        por {cat}: {len(cols)}")
    ruta_sel = RAIZ / rutas["processed"] / "seleccion.parquet"
    pd.DataFrame({"columna": rep_sel.conservadas}).to_parquet(ruta_sel, index=False)
    print(f"      congelado en {ruta_sel.relative_to(RAIZ)}")

    salidas = reportes.escribir_caracteristicas(
        train, constructor, comparacion, rep_sel, RAIZ / rutas["reportes"])
    for k, v in salidas.items():
        print(f"      {k}: {Path(v).relative_to(RAIZ)}")

    print(f"\nFase 2 completada en {time.perf_counter() - t0:.1f} s")
    return 0


def fase3(cfg: dict) -> int:
    """Entrena los tres clasificadores sobre las cuatro etapas.

    C.1 pide mostrar configuracion, semilla, tiempo de entrenamiento y
    resultados: todo eso queda en experimentos/registro.csv, una fila por
    configuracion evaluada.
    """
    t0 = time.perf_counter()
    rutas = cfg["rutas"]
    semilla = int(cfg["semilla"])
    pliegues = int(cfg["validacion_cruzada"]["pliegues"])

    print(f"[1/3] Preparando las cuatro etapas (semilla {semilla})...")
    print(f"      validacion cruzada agrupada por "
          f"{cfg['validacion_cruzada']['agrupar_por']}, {pliegues} pliegues")

    hechas = {"n": 0}
    total = (3 * 3) + sum(len(f.configuraciones) for f in modelos.FAMILIAS)

    def progreso(etapa, familia, configuracion):
        hechas["n"] += 1
        print(f"      [{hechas['n']:2d}/{total}] {etapa} · {familia} · "
              f"{configuracion}", flush=True)

    print("[2/3] Entrenando y validando...")
    registro, notas, piso = experimentos.correr(
        semilla=semilla, pliegues=pliegues, progreso=progreso)

    print("[3/3] Escribiendo el registro y el reporte...")
    salidas = reportes.escribir_experimentos(
        registro, notas, piso, RAIZ / rutas["reportes"],
        RAIZ / rutas["experimentos"])
    for k, v in salidas.items():
        print(f"      {k}: {Path(v).relative_to(RAIZ)}")

    mejor = registro.sort_values("cv_f1", ascending=False).iloc[0]
    print(f"\n      mejor por F1 de validacion cruzada: {mejor['etapa']} · "
          f"{mejor['modelo']} · {mejor['configuracion']} "
          f"(F1 {mejor['cv_f1']:.4f}, ROC-AUC {mejor['cv_roc_auc']:.4f})")
    print(f"      base mayoritaria: F1 {piso['f1']:.4f}, "
          f"exactitud {piso['exactitud']:.4f}")

    print(f"\nFase 3 completada en {time.perf_counter() - t0:.1f} s")
    return 0


def fase4(cfg: dict) -> int:
    """Modelo final, umbral sobre validacion, persistencia y prueba interna."""
    t0 = time.perf_counter()
    rutas = cfg["rutas"]
    semilla = int(cfg["semilla"])

    print("[1/7] Eligiendo el modelo final del registro de experimentos...")
    ruta_registro = RAIZ / rutas["experimentos"] / "registro.csv"
    if not ruta_registro.exists():
        print(f"ERROR: falta {ruta_registro.relative_to(RAIZ)}. "
              f"Ejecute primero `python ejecutar.py fase3`.")
        return 1
    registro = pd.read_csv(ruta_registro)
    mejor = registro.sort_values("cv_f1", ascending=False).iloc[0]
    familia = modelos.por_nombre(mejor["modelo"])
    cfg_modelo = next(c for c in familia.configuraciones
                      if c.etiqueta == mejor["configuracion"])
    print(f"      {mejor['etapa']} · {familia.nombre} · {cfg_modelo.etiqueta}")
    print(f"      criterio: F1 maximo de validacion cruzada "
          f"({mejor['cv_f1']:.4f}); confirmado en validacion "
          f"({mejor['val_f1']:.4f})")

    print("[2/7] Preparando los datos y el reparto congelado...")
    asignacion = pd.read_parquet(RAIZ / rutas["processed"] / "particiones.parquet")
    integrado = pd.read_parquet(RAIZ / rutas["interim"] / "estados_integrados.parquet")
    labs = laberinto.cargar(str(RAIZ / rutas["raw"]))
    limpio, _ = limpieza.limpiar(integrado)
    limpio, _ = limpieza.reconstruir_por_identidad(limpio, labs)

    columnas_modelo = pd.read_parquet(
        RAIZ / rutas["processed"] / "seleccion.parquet")["columna"].tolist()
    columnas_base = sorted(seleccion.SUMINISTRABLES_POR_LA_INTERFAZ)

    marcado = limpio.merge(asignacion, on="partida_id", how="left")
    partes = {}
    for nombre in particiones.CONJUNTOS:
        parte = marcado[marcado["conjunto"] == nombre]
        partes[nombre] = {
            "X": parte[columnas_base],
            "y": pd.to_numeric(parte[experimentos.ETIQUETA]).astype(int),
            "grupos": parte["partida_id"].to_numpy(),
            "contexto": parte[["mapa_id", "estrategia"]],
        }
        print(f"      {nombre:14s} {parte['partida_id'].nunique():4d} partidas  "
              f"{len(parte):7,d} estados  tasa {partes[nombre]['y'].mean():.4f}")

    print("[3/7] Ajustando la cadena completa sobre entrenamiento...")
    pipe = persistencia.construir_pipeline_completo(
        familia, cfg_modelo, columnas_modelo, labs,
        partes["entrenamiento"]["X"].head(200), semilla)
    # La cadena se lee del pipeline y no de un texto escrito a mano: asi no
    # puede quedar describiendo una version anterior de si misma.
    print("      estado base -> " + " -> ".join(n for n, _ in pipe.steps))
    t_ajuste = time.perf_counter()
    pipe.fit(partes["entrenamiento"]["X"], partes["entrenamiento"]["y"])
    t_ajuste = time.perf_counter() - t_ajuste
    print(f"      ajustado en {t_ajuste:.1f} s con "
          f"{len(columnas_base)} variables de entrada")

    print("[4/7] Eligiendo el umbral sobre validacion...")
    p_val = pipe.predict_proba(partes["validacion"]["X"])[:, 1]
    eleccion = evaluacion.elegir_umbral(partes["validacion"]["y"], p_val,
                                        sensibilidad_minima=0.90)
    print(f"      umbral {eleccion['umbral']:.2f} por {eleccion['criterio']}")
    print(f"      F1 {eleccion['f1']:.4f} (en 0.50 habria sido "
          f"{eleccion['f1_en_0.5']:.4f}), precision "
          f"{eleccion['precision']:.4f}, sensibilidad "
          f"{eleccion['sensibilidad']:.4f}")

    print("[5/7] Guardando el artefacto...")
    artefacto = persistencia.Artefacto(
        pipeline=pipe,
        columnas_modelo=columnas_modelo,
        columnas_base=columnas_base,
        umbral=eleccion["umbral"],
        metadatos={
            **persistencia.metadatos_de_entorno(semilla),
            "etapa": mejor["etapa"],
            "modelo": familia.nombre,
            "configuracion": cfg_modelo.etiqueta,
            "parametros": cfg_modelo.describir(),
            "criterio_umbral": eleccion["criterio"],
            "segundos_ajuste": round(t_ajuste, 2),
            "entrenado_con_partidas": int(
                pd.Series(partes["entrenamiento"]["grupos"]).nunique()),
            "entrenado_con_estados": len(partes["entrenamiento"]["y"]),
            "validacion_f1": round(eleccion["f1"], 4),
            "validacion_roc_auc": round(eleccion["roc_auc"], 4),
        })
    ruta = persistencia.guardar(artefacto, RAIZ / rutas["artefactos"])
    print(f"      {ruta.relative_to(RAIZ)} "
          f"({ruta.stat().st_size / 1_048_576:.1f} MB)")

    print("[6/7] Prueba interna: se recarga del disco y se evalua sin reajuste...")
    recargado = persistencia.cargar(RAIZ / rutas["artefactos"])
    res_prueba = evaluacion.evaluar_prueba(recargado, partes["prueba"]["X"],
                                           partes["prueba"]["y"])
    m = res_prueba["metricas"]
    print(f"      exactitud {m['exactitud']:.4f}  precision {m['precision']:.4f}"
          f"  sensibilidad {m['sensibilidad']:.4f}  F1 {m['f1']:.4f}"
          f"  ROC-AUC {m['roc_auc']:.4f}")

    print("[7/7] Escribiendo reportes y exportaciones...")
    piso = experimentos.base_mayoritaria(partes["entrenamiento"]["y"],
                                        partes["prueba"]["y"])
    salidas = reportes.escribir_evaluacion(
        artefacto=recargado, eleccion=eleccion, partes=partes,
        p_validacion=p_val, resultado_prueba=res_prueba, piso=piso,
        dir_reportes=RAIZ / rutas["reportes"])
    for k, v in salidas.items():
        print(f"      {k}: {Path(v).relative_to(RAIZ)}")

    print(f"\nFase 4 completada en {time.perf_counter() - t0:.1f} s")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="GhostPredict - OLC2 Proyecto 1")
    ap.add_argument("etapa", choices=["fase1", "fase2", "fase3", "fase4"])
    ap.add_argument("--config", default="config/config.yaml")
    args = ap.parse_args()

    cfg = cargar_config(RAIZ / args.config)
    return {"fase1": fase1, "fase2": fase2, "fase3": fase3,
            "fase4": fase4}[args.etapa](cfg)


if __name__ == "__main__":
    raise SystemExit(main())
