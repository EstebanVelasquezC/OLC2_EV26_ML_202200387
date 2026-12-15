"""Punto de entrada por linea de comandos de GhostPredict.

Uso:
    python ejecutar.py fase1     carga, auditoria e integracion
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
from src import carga, integracion, limpieza, reportes   # noqa: E402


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

    print("[1/3] Cargando el dataset integrado...")
    dataset = pd.read_parquet(origen)
    print(f"      {len(dataset):,} filas x {len(dataset.columns)} columnas")

    print("[2/3] Limpiando (normalizacion, formatos, dominios, centinelas)...")
    limpio, rep = limpieza.limpiar(dataset)
    t = rep.tabla()
    print(f"      violaciones de dominio: {int(t['violaciones_antes'].sum()):,}"
          f" -> {int(t['violaciones_despues'].sum()):,}")
    print(f"      filas conservadas: {len(limpio):,} de {len(dataset):,}")
    for bandera, col, _motivo, cuantos in rep.banderas_creadas:
        print(f"      bandera {bandera}: {cuantos:,} centinelas separados de {col}")

    destino = RAIZ / rutas["processed"] / "estados_limpios.parquet"
    destino.parent.mkdir(parents=True, exist_ok=True)
    limpio.to_parquet(destino, index=False)
    print(f"      guardado en {destino.relative_to(RAIZ)}")

    print("[3/3] Escribiendo el reporte antes/despues...")
    salidas = reportes.escribir_limpieza(rep, RAIZ / rutas["reportes"])
    for k, v in salidas.items():
        print(f"      {k}: {Path(v).relative_to(RAIZ)}")

    print(f"\nFase 2 (limpieza) completada en {time.perf_counter() - t0:.1f} s")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="GhostPredict - OLC2 Proyecto 1")
    ap.add_argument("etapa", choices=["fase1", "fase2"])
    ap.add_argument("--config", default="config/config.yaml")
    args = ap.parse_args()

    cfg = cargar_config(RAIZ / args.config)
    return {"fase1": fase1, "fase2": fase2}[args.etapa](cfg)


if __name__ == "__main__":
    raise SystemExit(main())
