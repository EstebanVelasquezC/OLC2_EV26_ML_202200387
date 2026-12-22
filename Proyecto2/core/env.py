"""Entorno de simulacion de la parcela de papa. Solo reglas del enunciado, sin E/S."""

import random

DIAS_TEMPORADA = 90
H_INICIAL = 50
S_INICIAL = 80
K_HUMEDAD = 1  # punto de humedad por mm de agua

# codigo -> (nombre, peso %, lluvia P en mm, perdida E en puntos)
CLIMAS = (
    ("Soleado", 45, 0, 8),
    ("Nublado", 30, 0, 5),
    ("Lluvia ligera", 15, 5, 3),
    ("Lluvia fuerte", 10, 10, 2),
)
CODIGOS_CLIMA = [0, 1, 2, 3]
PESOS_CLIMA = [c[1] for c in CLIMAS]

ACCIONES = (0, 1, 2, 3)
NOMBRES_ACCION = ("No regar", "Riego bajo", "Riego medio", "Riego alto")

# Indexados por banda_humedad(): 0 optima, 1 aceptable, 2 inadecuada, 3 critica
DELTA_SALUD = (3, 1, -3, -6)
RECOMPENSA_HUMEDAD = (5, 2, -3, -8)

BONO_MUERTE = -30.0
BONO_SUPERVIVENCIA_BASE = 20.0
BONO_SUPERVIVENCIA_FACTOR = 0.5
CRECIMIENTO_MAXIMO = 180.0


def riego_mm(accion):
    return 5 * accion


def clip(x, minimo=0, maximo=100):
    if x < minimo:
        return minimo
    if x > maximo:
        return maximo
    return x


def generar_climas(semilla, k=DIAS_TEMPORADA):
    """Secuencia de k climas para una temporada. Reproducible por semilla."""
    return random.Random(semilla).choices(CODIGOS_CLIMA, weights=PESOS_CLIMA, k=k)


def fase(dia):
    if dia <= 30:
        return 0
    if dia <= 60:
        return 1
    return 2


def banda_humedad(h):
    """0: 45-75 | 1: 30-44 o 76-85 | 2: 20-29 o 86-95 | 3: 0-19 o 96-100"""
    if 45 <= h <= 75:
        return 0
    if 30 <= h <= 44 or 76 <= h <= 85:
        return 1
    if 20 <= h <= 29 or 86 <= h <= 95:
        return 2
    return 3


def delta_crecimiento(h, s):
    """Primera condicion que se cumpla, en el orden de prioridad del enunciado."""
    if s == 0:
        return 0.0
    if 45 <= h <= 75 and s >= 70:
        return 2.0
    if 30 <= h <= 85 and s >= 40:
        return 1.0
    return 0.2


class Entorno:
    """Una temporada de 90 dias. Un paso = un dia."""

    def __init__(self, semilla_clima=0):
        self.reiniciar(semilla_clima)

    def reiniciar(self, semilla_clima=None):
        if semilla_clima is not None:
            self.semilla_clima = semilla_clima
        self.climas = generar_climas(self.semilla_clima)
        self.dia = 1
        self.humedad = H_INICIAL
        self.salud = S_INICIAL
        self.crecimiento = 0.0
        self.agua = 0
        self.recompensa_acumulada = 0.0
        self.dias_optimos = 0
        self.terminado = False
        self.sobrevivio = False
        self.ultima_accion = None
        self.ultima_recompensa = 0.0
        return self.observacion()

    def clima(self):
        return self.climas[self.dia - 1]

    def observacion(self):
        """(fase, humedad exacta, clima, salud exacta). La discretizacion es del agente."""
        return (fase(self.dia), self.humedad, self.clima(), self.salud)

    def paso(self, accion):
        if self.terminado:
            raise RuntimeError("el episodio ya termino")

        _, _, lluvia, perdida = CLIMAS[self.clima()]
        riego = riego_mm(accion)
        salud_previa = self.salud

        self.humedad = clip(self.humedad + K_HUMEDAD * (riego + lluvia) - perdida)
        banda = banda_humedad(self.humedad)
        self.salud = clip(self.salud + DELTA_SALUD[banda])
        self.crecimiento += delta_crecimiento(self.humedad, self.salud)
        self.agua += riego

        if 45 <= self.humedad <= 75:
            self.dias_optimos += 1

        if self.salud > salud_previa:
            r_salud = 2
        elif self.salud == salud_previa:
            r_salud = 0
        else:
            r_salud = -2
        recompensa = RECOMPENSA_HUMEDAD[banda] + r_salud - riego // 5

        if self.salud == 0:
            recompensa += BONO_MUERTE
            self.terminado = True
        elif self.dia == DIAS_TEMPORADA:
            recompensa += BONO_SUPERVIVENCIA_BASE + BONO_SUPERVIVENCIA_FACTOR * self.crecimiento
            self.terminado = True
            self.sobrevivio = True

        self.recompensa_acumulada += recompensa
        self.ultima_accion = accion
        self.ultima_recompensa = recompensa

        if self.terminado:
            siguiente = None
        else:
            self.dia += 1
            siguiente = self.observacion()

        return siguiente, recompensa, self.terminado
