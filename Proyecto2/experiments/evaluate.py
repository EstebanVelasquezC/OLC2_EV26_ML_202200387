"""Prueba final: los cinco agentes sobre las mismas 100 temporadas, sin aprender ni ajustar."""

import json

from core.agents import baselines
from core.env import CLIMAS, Entorno, NOMBRES_ACCION
from core.persistence import DIR_DATOS, DIR_REPORTES, cargar_agente, escribir_csv
from core.protocol import (
    SEMILLAS_PRUEBA, correr_temporada, evaluar, modo_evaluacion, promedios,
)

SEMILLA_TRAZA = SEMILLAS_PRUEBA[0]


def agentes_de_prueba():
    """Los tres baselines mas las dos politicas seleccionadas en validacion."""
    seleccion = json.loads((DIR_DATOS / "seleccion.json").read_text(encoding="utf-8"))
    lista = [(a.nombre, a, "") for a in baselines()]
    for clave in sorted(seleccion):
        nombre_cfg = seleccion[clave]
        agente, _ = cargar_agente(nombre_cfg)
        lista.append((agente.nombre, agente, nombre_cfg))
    return lista


def prueba_final(agentes):
    por_temporada, resumen = [], []
    for nombre, agente, cfg in agentes:
        filas = evaluar(agente, SEMILLAS_PRUEBA)
        for f in filas:
            por_temporada.append({
                "agente": nombre, "configuracion": cfg, "semilla": f["semilla"],
                "dias": f["dias"], "recompensa": round(f["recompensa"], 2),
                "crecimiento": round(f["crecimiento"], 2), "salud": f["salud"],
                "agua": f["agua"], "sobrevivio": f["sobrevivio"],
                "dias_optimos": f["dias_optimos"],
            })
        p = promedios(filas)
        resumen.append({
            "agente": nombre, "configuracion": cfg, "temporadas": len(filas),
            "recompensa": round(p["recompensa"], 2),
            "crecimiento": round(p["crecimiento"], 2),
            "salud": round(p["salud"], 2),
            "agua": round(p["agua"], 2),
            "supervivencia_pct": round(p["supervivencia_pct"], 2),
            "dias_optimos": round(p["dias_optimos"], 2),
            "dias": round(p["dias"], 2),
        })
    return resumen, por_temporada


def trazabilidad(agentes, semilla=SEMILLA_TRAZA):
    """Traza diaria de una misma temporada para los cinco agentes."""
    filas = []
    entorno = Entorno(semilla)
    for nombre, agente, cfg in agentes:
        traza = []
        with modo_evaluacion(agente):
            correr_temporada(entorno, agente, semilla, aprender=False, traza=traza)
        for t in traza:
            filas.append({
                "agente": nombre, "configuracion": cfg, "semilla": semilla,
                "dia": t["dia"], "fase": t["fase"], "estado": t["estado"],
                "clima": CLIMAS[t["clima"]][0], "accion": t["accion"],
                "riego_mm": 5 * t["accion"], "nombre_accion": NOMBRES_ACCION[t["accion"]],
                "humedad": t["humedad"], "salud": t["salud"],
                "crecimiento": t["crecimiento"], "agua": t["agua"],
                "recompensa": t["recompensa"], "acumulada": t["acumulada"],
                "terminado": t["terminado"],
            })
    return filas


def main():
    agentes = agentes_de_prueba()
    resumen, por_temporada = prueba_final(agentes)
    escribir_csv(DIR_REPORTES / "evaluacion_comparativa.csv", resumen)
    escribir_csv(DIR_REPORTES / "evaluacion_por_temporada.csv", por_temporada)
    escribir_csv(DIR_REPORTES / "trazabilidad_diaria.csv", trazabilidad(agentes))

    cols = ["agente", "configuracion", "recompensa", "crecimiento", "salud",
            "agua", "supervivencia_pct", "dias_optimos"]
    anchos = [18, 14] + [12] * 6
    print("PRUEBA FINAL - semillas 200000 a 200099, sin aprendizaje")
    print("  ".join(c.rjust(w) for c, w in zip(cols, anchos)))
    for r in resumen:
        print("  ".join(str(r[c]).rjust(w) for c, w in zip(cols, anchos)))


if __name__ == "__main__":
    main()
