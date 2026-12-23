"""Entrenamiento de una configuracion. Semilla climatica = indice del episodio."""

import argparse

from core.agents import ALGORITMOS
from core.env import Entorno
from core.persistence import escribir_csv, guardar_agente, DIR_REPORTES
from core.protocol import correr_temporada

LIMITE_SEMILLA_ENTRENAMIENTO = 100000


def entrenar(agente, episodios, etiqueta="", progreso=None):
    """Entrena y devuelve una fila por episodio. El decaimiento de epsilon ocurre aqui."""
    if episodios > LIMITE_SEMILLA_ENTRENAMIENTO:
        raise ValueError(
            f"maximo {LIMITE_SEMILLA_ENTRENAMIENTO} episodios: la semilla es el indice "
            "del episodio y chocaria con las semillas de validacion")

    entorno = Entorno(0)
    filas = []
    for ep in range(episodios):
        epsilon_usado = agente.epsilon
        metricas = correr_temporada(entorno, agente, ep, aprender=True)
        agente.decaer_epsilon()
        filas.append({
            "episodio": ep,
            "algoritmo": agente.nombre,
            "configuracion": etiqueta,
            "semilla": ep,
            "dias": metricas["dias"],
            "recompensa": round(metricas["recompensa"], 2),
            "crecimiento": round(metricas["crecimiento"], 2),
            "salud": metricas["salud"],
            "agua": metricas["agua"],
            "sobrevivio": metricas["sobrevivio"],
            "epsilon": round(epsilon_usado, 5),
        })
        if progreso and (ep + 1) % max(1, episodios // 20) == 0:
            progreso(ep + 1, episodios)
    return filas


def main():
    p = argparse.ArgumentParser(description="Entrena un agente tabular de AgroMind.")
    p.add_argument("algoritmo", choices=sorted(ALGORITMOS))
    p.add_argument("--episodios", type=int, default=2000)
    p.add_argument("--alfa", type=float, default=0.1)
    p.add_argument("--gamma", type=float, default=0.95)
    p.add_argument("--epsilon", type=float, default=1.0)
    p.add_argument("--epsilon-min", type=float, default=0.05)
    p.add_argument("--decaimiento", type=float, default=0.995)
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument("--nombre", default=None)
    a = p.parse_args()

    agente = ALGORITMOS[a.algoritmo](
        alfa=a.alfa, gamma=a.gamma, epsilon=a.epsilon,
        epsilon_min=a.epsilon_min, decaimiento=a.decaimiento, semilla=a.semilla)
    nombre = a.nombre or f"{a.algoritmo}_manual"

    filas = entrenar(agente, a.episodios, etiqueta=nombre,
                     progreso=lambda i, n: print(f"  episodio {i}/{n}", flush=True))
    guardar_agente(agente, nombre, extra={"episodios": a.episodios,
                                          "epsilon_final": round(agente.epsilon, 5)})
    escribir_csv(DIR_REPORTES / f"entrenamiento_{nombre}.csv", filas)
    print(f"{nombre}: {a.episodios} episodios, tabla Q en data/{nombre}.npz")


if __name__ == "__main__":
    main()
