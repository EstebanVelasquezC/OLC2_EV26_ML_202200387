"""Estado compartido de la aplicacion.

Centraliza la carga, auditoria e integracion para que todas las vistas usen el
mismo resultado y no se recalcule en cada interaccion. La corrida completa
toma unos 8 segundos; sin cache, cada clic la repetiria.

Las vistas llaman a las mismas funciones de `src/` que usa `ejecutar.py`. Es
deliberado: la interfaz y el reporte en disco no pueden contradecirse porque
salen del mismo codigo.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from src import esquema
from src.auditoria import auditar
from src.carga import Paquete, cargar_paquete
from src.integracion import ReporteIntegracion, integrar

RAIZ = Path(__file__).resolve().parents[1]
DIR_RAW_POR_DEFECTO = RAIZ / "data" / "raw"


@dataclass
class EstadoDatos:
    paquete: Paquete
    auditoria: dict
    dataset: object | None
    integracion: ReporteIntegracion | None
    origen: str

    @property
    def cargo(self) -> bool:
        return bool(self.paquete.tablas)


@st.cache_resource(show_spinner=False)
def procesar(dir_raw: str, _firma: str = "") -> EstadoDatos:
    """Carga, audita e integra. Cacheado por directorio.

    `_firma` permite invalidar el cache cuando el usuario sube archivos
    nuevos a un directorio temporal distinto.
    """
    paquete = cargar_paquete(dir_raw)
    auditoria = auditar(paquete)

    dataset, reporte = None, None
    if set(paquete.tablas) == set(esquema.FUENTES):
        dataset, reporte = integrar(paquete)

    return EstadoDatos(paquete=paquete, auditoria=auditoria, dataset=dataset,
                       integracion=reporte, origen=dir_raw)


def guardar_subidos(archivos) -> str:
    """Copia los archivos subidos a un directorio temporal y devuelve su ruta.

    Se conserva el contenido tal como llega: la aplicacion nunca reescribe lo
    que el usuario carga, como exige el requisito A del enunciado.
    """
    destino = Path(tempfile.mkdtemp(prefix="ghostpredict_"))
    for archivo in archivos:
        (destino / archivo.name).write_bytes(archivo.getbuffer())
    return str(destino)


def limpiar_temporal(ruta: str) -> None:
    p = Path(ruta)
    if p.exists() and p.name.startswith("ghostpredict_"):
        shutil.rmtree(p, ignore_errors=True)
