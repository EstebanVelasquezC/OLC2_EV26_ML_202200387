"""GhostPredict - aplicacion Streamlit.

Punto de entrada de la interfaz. Las cinco vistas minimas que exige la seccion
D.1 del enunciado se entregan por fases; el menu lateral indica cuales estan
disponibles y en que fase llega cada una de las restantes.

Ejecucion:
    streamlit run app/main.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import streamlit as st  # noqa: E402

from app.vistas import (datos, entrenamiento, evaluacion, exploracion,
                        prediccion)  # noqa: E402

# La pagina ocupa todo el ancho de la pantalla. El ancho no se aprovecha
# estirando una tabla sola (los valores quedan desperdigados y cuesta seguir
# la fila con la vista), sino colocando contenido al lado: la vista arma
# columnas donde dos bloques se leen bien en paralelo.
ESTILO = """
<style>
    .block-container {
        padding-top: 2.5rem;
        padding-bottom: 4rem;
        padding-left: 3rem;
        padding-right: 3rem;
    }
    /* Respiro entre secciones: los separadores quedaban pegados al texto. */
    hr { margin-top: 1.75rem; margin-bottom: 1.75rem; }
    /* Un parrafo que cruza toda la pantalla es dificil de seguir: al saltar
       de linea la vista pierde el renglon. Se acota solo el texto corrido,
       no las tablas ni las graficas. */
    div[data-testid="stCaptionContainer"] p,
    div[data-testid="stAlertContainer"] p { max-width: 95ch; }
</style>
"""

VISTAS = {
    "Datos": ("disponible", datos.render),
    "Exploración": ("disponible", exploracion.render),
    "Entrenamiento": ("disponible", entrenamiento.render),
    "Evaluación": ("disponible", evaluacion.render),
    "Predicción": ("disponible", prediccion.render),
}


def main() -> None:
    st.set_page_config(page_title="GhostPredict", page_icon=None,
                       layout="wide", initial_sidebar_state="expanded")
    st.markdown(ESTILO, unsafe_allow_html=True)

    with st.sidebar:
        st.title("GhostPredict")
        st.caption("Predicción de riesgo en un entorno inspirado en Pac-Man")

        etiquetas = [n if e == "disponible" else f"{n} · {e}"
                     for n, (e, _) in VISTAS.items()]
        elegida = st.radio("Vistas", etiquetas, label_visibility="collapsed")
        nombre = elegida.split(" · ")[0]

        st.divider()
        st.caption("Esteban Velásquez — Carné 202200387")
        st.caption("OLC2 · Proyecto 1 · EdV diciembre 2026")

    etapa, render = VISTAS[nombre]
    if render is None:
        st.title(nombre)
        st.info(f"Esta vista se entrega en la {etapa}.")
        return

    render()


if __name__ == "__main__":
    main()
