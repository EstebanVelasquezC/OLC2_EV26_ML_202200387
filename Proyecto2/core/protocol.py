"""Protocolo comun: semillas, ejecucion de temporadas y metricas obligatorias."""

from contextlib import contextmanager

from core.env import Entorno

SEMILLAS_VALIDACION = list(range(100000, 100100))
SEMILLAS_PRUEBA = list(range(200000, 200100))

METRICAS = ("recompensa", "crecimiento", "salud", "agua",
            "sobrevivio", "dias_optimos", "dias")


@contextmanager
def modo_evaluacion(agente):
    """Impone el protocolo de evaluacion del enunciado en los agentes tabulares:
    epsilon = 0, empates por menor codigo de accion y tabla Q sin modificar.
    Al salir restaura el modo previo para poder seguir entrenando."""
    tabular = hasattr(agente, "evaluar_modo")
    previo = agente.modo_evaluacion if tabular else None
    if tabular:
        agente.evaluar_modo(True)
    try:
        yield agente
    finally:
        if tabular:
            agente.evaluar_modo(previo)


def resumen(e):
    return {
        "recompensa": e.recompensa_acumulada,
        "crecimiento": e.crecimiento,
        "salud": e.salud,
        "agua": e.agua,
        "sobrevivio": 1 if e.sobrevivio else 0,
        "dias_optimos": e.dias_optimos,
        "dias": e.dia,
    }


def correr_temporada(entorno, agente, semilla_clima, aprender=False, traza=None):
    """Una temporada completa. Devuelve el resumen de metricas."""
    from core.state import discretizar

    entorno.reiniciar(semilla_clima)
    agente.reiniciar_episodio(semilla_clima)
    obs = entorno.observacion()

    while True:
        estado = discretizar(obs)
        accion = agente.elegir(obs)
        dia = entorno.dia
        clima = entorno.clima()
        siguiente_obs, recompensa, terminado = entorno.paso(accion)
        siguiente = None if siguiente_obs is None else discretizar(siguiente_obs)

        if aprender:
            agente.observar(estado, accion, recompensa, siguiente, terminado)

        if traza is not None:
            traza.append({
                "dia": dia, "fase": estado[0], "clima": clima,
                "estado": str(estado), "accion": accion,
                "humedad": entorno.humedad, "salud": entorno.salud,
                "crecimiento": round(entorno.crecimiento, 2),
                "agua": entorno.agua, "recompensa": round(recompensa, 2),
                "acumulada": round(entorno.recompensa_acumulada, 2),
                "terminado": int(terminado),
            })

        if terminado:
            break
        obs = siguiente_obs

    return resumen(entorno)


def evaluar(agente, semillas):
    """Evalua sobre un conjunto de semillas sin aprender.

    Impone el protocolo de evaluacion mediante modo_evaluacion().
    """
    with modo_evaluacion(agente):
        entorno = Entorno(semillas[0])
        return [dict(semilla=s, **correr_temporada(entorno, agente, s, aprender=False))
                for s in semillas]


def promedios(filas):
    n = len(filas)
    p = {m: sum(f[m] for f in filas) / n for m in METRICAS}
    p["supervivencia_pct"] = 100.0 * p.pop("sobrevivio")
    return p
