"""Estado discreto (F, H_nivel, C, S_nivel) e indice plano de la tabla Q."""

N_FASES = 3
N_HUMEDAD = 5
N_CLIMA = 4
N_SALUD = 4
N_ESTADOS = N_FASES * N_HUMEDAD * N_CLIMA * N_SALUD  # 240
N_ACCIONES = 4

NOMBRES_FASE = ("Temprana", "Media", "Tardia")
NOMBRES_H_NIVEL = ("Muy baja", "Baja", "Adecuada", "Alta", "Muy alta")
NOMBRES_S_NIVEL = ("Critica", "Baja", "Media", "Alta")


def nivel_humedad(h):
    """0: 0-29 | 1: 30-44 | 2: 45-75 | 3: 76-85 | 4: 86-100"""
    if h <= 29:
        return 0
    if h <= 44:
        return 1
    if h <= 75:
        return 2
    if h <= 85:
        return 3
    return 4


def nivel_salud(s):
    """0: 1-24 | 1: 25-49 | 2: 50-69 | 3: 70-100. Salud 0 es terminal, no es estado."""
    if s <= 24:
        return 0
    if s <= 49:
        return 1
    if s <= 69:
        return 2
    return 3


def discretizar(observacion):
    f, h, c, s = observacion
    return (f, nivel_humedad(h), c, nivel_salud(s))


def indice(estado):
    """(F, H_nivel, C, S_nivel) -> 0..239"""
    f, hn, c, sn = estado
    return ((f * N_HUMEDAD + hn) * N_CLIMA + c) * N_SALUD + sn


def indice_de_observacion(observacion):
    return indice(discretizar(observacion))


def desde_indice(idx):
    """Inversa de indice(): 0..239 -> (F, H_nivel, C, S_nivel)."""
    sn = idx % N_SALUD
    resto = idx // N_SALUD
    c = resto % N_CLIMA
    resto //= N_CLIMA
    return (resto // N_HUMEDAD, resto % N_HUMEDAD, c, sn)
