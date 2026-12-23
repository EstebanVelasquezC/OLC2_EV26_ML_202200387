"""Experimentacion: tres configuraciones por algoritmo y seleccion por validacion."""

import json
import time

from core.agents import ALGORITMOS
from core.persistence import DIR_DATOS, DIR_REPORTES, escribir_csv, guardar_agente
from core.protocol import SEMILLAS_VALIDACION, evaluar, promedios
from experiments.train import entrenar

CONFIGURACIONES = [
    {"etiqueta": "c1", "alfa": 0.10, "gamma": 0.95, "decaimiento": 0.995, "episodios": 2000},
    {"etiqueta": "c2", "alfa": 0.20, "gamma": 0.95, "decaimiento": 0.995, "episodios": 2000},
    {"etiqueta": "c3", "alfa": 0.10, "gamma": 0.99, "decaimiento": 0.998, "episodios": 4000},
]
SEMILLA_AGENTE = 0


def correr():
    resumen = []
    for clave, clase in sorted(ALGORITMOS.items()):
        for cfg in CONFIGURACIONES:
            nombre = f"{clave}_{cfg['etiqueta']}"
            agente = clase(alfa=cfg["alfa"], gamma=cfg["gamma"],
                           decaimiento=cfg["decaimiento"], semilla=SEMILLA_AGENTE)
            t0 = time.time()
            filas = entrenar(agente, cfg["episodios"], etiqueta=nombre)
            duracion = time.time() - t0

            escribir_csv(DIR_REPORTES / f"entrenamiento_{nombre}.csv", filas)
            guardar_agente(agente, nombre, extra={
                "episodios": cfg["episodios"],
                "epsilon_final": round(agente.epsilon, 5)})

            p = promedios(evaluar(agente, SEMILLAS_VALIDACION))
            resumen.append({
                "nombre": nombre, "algoritmo": agente.nombre,
                "configuracion": cfg["etiqueta"], "alfa": cfg["alfa"],
                "gamma": cfg["gamma"], "decaimiento": cfg["decaimiento"],
                "episodios": cfg["episodios"], "semilla_agente": SEMILLA_AGENTE,
                "recompensa": round(p["recompensa"], 2),
                "crecimiento": round(p["crecimiento"], 2),
                "salud": round(p["salud"], 2),
                "agua": round(p["agua"], 2),
                "supervivencia_pct": round(p["supervivencia_pct"], 2),
                "dias_optimos": round(p["dias_optimos"], 2),
                "estados_visitados": int((agente.Q != 0).any(axis=1).sum()),
                "segundos": round(duracion, 2),
            })
            print(f"  {nombre}: R={p['recompensa']:.1f} "
                  f"surv={p['supervivencia_pct']:.0f}% ({duracion:.1f}s)", flush=True)

    escribir_csv(DIR_REPORTES / "experimentos_validacion.csv", resumen)

    seleccion = {}
    for clave in sorted(ALGORITMOS):
        candidatos = [r for r in resumen if r["nombre"].startswith(clave + "_")]
        mejor = max(candidatos, key=lambda r: r["recompensa"])
        seleccion[clave] = mejor["nombre"]
    (DIR_DATOS / "seleccion.json").write_text(
        json.dumps(seleccion, indent=2, ensure_ascii=False), encoding="utf-8")

    return resumen, seleccion


def main():
    resumen, seleccion = correr()
    cols = ["nombre", "alfa", "gamma", "decaimiento", "episodios", "recompensa",
            "crecimiento", "agua", "supervivencia_pct", "dias_optimos", "estados_visitados"]
    anchos = [max(len(c), 11) for c in cols]
    print()
    print("  ".join(c.rjust(w) for c, w in zip(cols, anchos)))
    for r in resumen:
        print("  ".join(str(r[c]).rjust(w) for c, w in zip(cols, anchos)))
    print()
    for clave, nombre in seleccion.items():
        print(f"seleccionado {clave}: {nombre}")


if __name__ == "__main__":
    main()
