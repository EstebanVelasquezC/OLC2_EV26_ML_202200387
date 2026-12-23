"""Los cinco agentes. Interfaz comun: elegir(observacion) -> accion."""

import random

import numpy as np

from core.state import (
    N_ACCIONES, N_ESTADOS, indice, indice_de_observacion,
)

DESPLAZAMIENTO_SEMILLA_ALEATORIO = 300000


class Agente:
    nombre = "Agente"
    entrena = False

    def reiniciar_episodio(self, semilla_clima):
        pass

    def elegir(self, observacion):
        raise NotImplementedError

    def observar(self, estado, accion, recompensa, siguiente, terminado):
        """Solo los agentes que aprenden hacen algo aqui."""
        pass


class Aleatorio(Agente):
    """Accion uniforme entre las cuatro. RNG propio, independiente del clima."""

    nombre = "Aleatorio"

    def __init__(self, semilla=0):
        self.rng = random.Random(semilla)

    def reiniciar_episodio(self, semilla_clima):
        self.rng = random.Random(semilla_clima + DESPLAZAMIENTO_SEMILLA_ALEATORIO)

    def elegir(self, observacion):
        return self.rng.randrange(N_ACCIONES)


class RiegoFijo(Agente):
    """Siempre 5 mm (accion 1)."""

    nombre = "Riego fijo"

    def elegir(self, observacion):
        return 1


class RiegoUmbral(Agente):
    """Si la humedad exacta < 45, 10 mm (accion 2); en otro caso no regar."""

    nombre = "Riego por umbral"

    def elegir(self, observacion):
        _, humedad, _, _ = observacion
        return 2 if humedad < 45 else 0


class AgenteTabular(Agente):
    """Base de Q-Learning y SARSA: tabla Q en cero y politica epsilon-greedy."""

    entrena = True

    def __init__(self, alfa=0.1, gamma=0.95, epsilon=1.0, epsilon_min=0.05,
                 decaimiento=0.995, semilla=0):
        self.alfa = alfa
        self.gamma = gamma
        self.epsilon_inicial = epsilon
        self.epsilon = epsilon
        self.epsilon_min = epsilon_min
        self.decaimiento = decaimiento
        self.semilla = semilla
        self.rng = random.Random(semilla)  # solo exploracion, nunca el clima
        self.Q = np.zeros((N_ESTADOS, N_ACCIONES))
        self.modo_evaluacion = False
        self.siguiente_accion = None

    def configuracion(self):
        return {
            "algoritmo": self.nombre, "clave": self.clave,
            "alfa": self.alfa, "gamma": self.gamma,
            "epsilon_inicial": self.epsilon_inicial, "epsilon_min": self.epsilon_min,
            "decaimiento": self.decaimiento, "semilla_agente": self.semilla,
        }

    def decaer_epsilon(self):
        self.epsilon = max(self.epsilon_min, self.epsilon * self.decaimiento)

    def evaluar_modo(self, activo=True):
        """Evaluacion: epsilon = 0, empates por menor codigo y Q sin modificar."""
        self.modo_evaluacion = activo
        self.siguiente_accion = None

    def mejor_accion(self, idx):
        q = self.Q[idx]
        maximo = q.max()
        candidatos = [a for a in range(N_ACCIONES) if q[a] == maximo]
        if self.modo_evaluacion or len(candidatos) == 1:
            return candidatos[0]
        return self.rng.choice(candidatos)

    def politica(self, idx):
        if not self.modo_evaluacion and self.rng.random() < self.epsilon:
            return self.rng.randrange(N_ACCIONES)
        return self.mejor_accion(idx)

    def actualizar(self, idx, accion, objetivo):
        self.Q[idx, accion] += self.alfa * (objetivo - self.Q[idx, accion])


class QLearning(AgenteTabular):
    """Objetivo: r + gamma * max_a' Q(s', a'). En paso terminal, solo r."""

    nombre = "Q-Learning"
    clave = "qlearning"

    def elegir(self, observacion):
        return self.politica(indice_de_observacion(observacion))

    def observar(self, estado, accion, recompensa, siguiente, terminado):
        idx = indice(estado)
        if terminado:
            objetivo = recompensa
        else:
            objetivo = recompensa + self.gamma * self.Q[indice(siguiente)].max()
        self.actualizar(idx, accion, objetivo)


class Sarsa(AgenteTabular):
    """Objetivo: r + gamma * Q(s', a'), con la a' que realmente se ejecutara."""

    nombre = "SARSA"
    clave = "sarsa"

    def reiniciar_episodio(self, semilla_clima):
        self.siguiente_accion = None

    def elegir(self, observacion):
        if self.siguiente_accion is not None:
            accion = self.siguiente_accion
            self.siguiente_accion = None
            return accion
        return self.politica(indice_de_observacion(observacion))

    def observar(self, estado, accion, recompensa, siguiente, terminado):
        idx = indice(estado)
        if terminado:
            self.siguiente_accion = None
            objetivo = recompensa
        else:
            j = indice(siguiente)
            a_siguiente = self.politica(j)
            self.siguiente_accion = a_siguiente
            objetivo = recompensa + self.gamma * self.Q[j, a_siguiente]
        self.actualizar(idx, accion, objetivo)


ALGORITMOS = {"qlearning": QLearning, "sarsa": Sarsa}


def baselines():
    return [Aleatorio(), RiegoFijo(), RiegoUmbral()]
