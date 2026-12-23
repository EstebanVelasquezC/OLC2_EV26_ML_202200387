"""Persistencia de tablas Q, configuraciones y salidas CSV."""

import csv
import json
import pathlib

import numpy as np

from core.agents import ALGORITMOS
from core.env import CLIMAS
from core.state import N_ACCIONES, N_ESTADOS

RAIZ = pathlib.Path(__file__).resolve().parent.parent
DIR_DATOS = RAIZ / "data"
DIR_REPORTES = RAIZ / "reports"

ESQUEMA_ESTADO = {
    "tupla": "(F, H_nivel, C, S_nivel)",
    "indice": "((F * 5 + H_nivel) * 4 + C) * 4 + S_nivel",
    "n_estados": N_ESTADOS,
    "n_acciones": N_ACCIONES,
    "fase": {"0": "dias 1-30", "1": "dias 31-60", "2": "dias 61-90"},
    "h_nivel": {"0": "0-29", "1": "30-44", "2": "45-75", "3": "76-85", "4": "86-100"},
    "clima": {str(i): c[0] for i, c in enumerate(CLIMAS)},
    "s_nivel": {"0": "1-24", "1": "25-49", "2": "50-69", "3": "70-100"},
}


def guardar_agente(agente, nombre, extra=None):
    """Guarda la tabla Q en .npz y su configuracion con el esquema de estados en .json."""
    DIR_DATOS.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(DIR_DATOS / f"{nombre}.npz", Q=agente.Q)
    cfg = agente.configuracion()
    if extra:
        cfg.update(extra)
    cfg["esquema_estado"] = ESQUEMA_ESTADO
    (DIR_DATOS / f"{nombre}.json").write_text(
        json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    return nombre


def cargar_agente(nombre):
    """Reconstruye un agente entrenado listo para evaluar (epsilon = 0, Q congelada)."""
    cfg = json.loads((DIR_DATOS / f"{nombre}.json").read_text(encoding="utf-8"))
    agente = ALGORITMOS[cfg["clave"]](
        alfa=cfg["alfa"], gamma=cfg["gamma"],
        epsilon=cfg["epsilon_inicial"], epsilon_min=cfg["epsilon_min"],
        decaimiento=cfg["decaimiento"], semilla=cfg["semilla_agente"],
    )
    Q = np.load(DIR_DATOS / f"{nombre}.npz")["Q"]
    if Q.shape != (N_ESTADOS, N_ACCIONES):
        raise ValueError(f"tabla Q con forma {Q.shape}, se esperaba {(N_ESTADOS, N_ACCIONES)}")
    agente.Q = Q
    agente.evaluar_modo(True)
    return agente, cfg


def agentes_guardados():
    DIR_DATOS.mkdir(parents=True, exist_ok=True)
    return sorted(p.stem for p in DIR_DATOS.glob("*.npz"))


def escribir_csv(ruta, filas, campos=None):
    ruta = pathlib.Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if not filas:
        return ruta
    campos = campos or list(filas[0].keys())
    with ruta.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    return ruta
