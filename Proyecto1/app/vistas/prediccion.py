"""Vista Prediccion: laberinto interactivo, estado editable, resultado y mensajes.

Cumple el apartado D del enunciado:

  - se elige uno de los cinco mapas suministrados;
  - Pac-Man y los cuatro fantasmas se colocan haciendo clic sobre una
    representacion grafica del laberinto, solo en celdas transitables;
  - los fantasmas pueden compartir celda entre si (el enunciado lo permite
    expresamente, y hay 9,010 pares asi en los datos observados);
  - el resto de variables observables se introduce o se selecciona, con los
    rangos tomados del diccionario;
  - se validan rangos, coherencia y campos requeridos, y **no se produce
    prediccion para estados invalidos**;
  - se muestra clase predicha, probabilidad de la clase positiva, umbral
    utilizado y el modelo activo, con la aclaracion de que la probabilidad no
    garantiza el desenlace.

No hay animacion de partidas ni movimiento autonomo: el enunciado aclara que no
se requieren.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src import laberinto as lab_mod
from src import persistencia, validacion
from src import esquema

# Cada personaje con su letra y su color. El color va en la etiqueta del boton
# como markdown, que es lo unico que permite distinguirlos celda a celda: el CSS
# no puede alcanzar un boton concreto de la rejilla.
PIEZAS = {
    "pacman": ("Pac-Man", "P", "orange"),
    "blinky": ("Blinky", "B", "red"),
    "pinky": ("Pinky", "N", "violet"),
    "inky": ("Inky", "I", "blue"),
    "clyde": ("Clyde", "C", "green"),
}

# La rejilla va dentro de un contenedor con clave propia para poder darle estilo
# sin tocar el resto de la aplicacion. Sin esto los 195 botones se ven todos
# iguales y el laberinto no se lee: las paredes no se distinguen del pasillo.
ESTILO_LABERINTO = """
<style>
/* El selector apunta al boton por su data-testid y no por `.stButton`: al usar
   `help=` en el boton, Streamlit lo envuelve en un `.stTooltipHoverTarget` y la
   jerarquia `.stButton > button` deja de existir. Se comprobo inspeccionando el
   DOM renderizado, no suponiendolo. */
.st-key-laberinto div[data-testid="stHorizontalBlock"] {
    gap: 2px; flex-wrap: nowrap;
}
.st-key-laberinto div[data-testid="stColumn"] {
    padding: 0; min-width: 0; flex: 1 1 0;
}
.st-key-laberinto button[data-testid^="stBaseButton"] {
    padding: 0; height: 2.1rem; min-height: 2.1rem; width: 100%;
    font-family: ui-monospace, monospace; font-size: 1rem; line-height: 1;
    border-radius: 3px; border: 1px solid rgba(128,128,128,.18);
    background: rgba(128,128,128,.07);
}
.st-key-laberinto button[data-testid^="stBaseButton"] p { font-size: 1rem; }

/* Las paredes son los botones deshabilitados: bloque macizo y sin texto. */
.st-key-laberinto button[data-testid^="stBaseButton"]:disabled,
.st-key-laberinto button[data-testid^="stBaseButton"]:disabled * {
    background: rgba(118,134,196,.55) !important;
    border-color: rgba(118,134,196,.55) !important;
    color: rgba(0,0,0,0) !important;
}
.st-key-laberinto button[data-testid^="stBaseButton"]:hover:enabled {
    border-color: rgba(220,220,220,.75);
    background: rgba(128,128,128,.18);
}
</style>
"""

# Posiciones y valores con los que arranca la vista: los del mapa elegido, que
# es el unico estado inicial garantizado como valido.
CLAVE_ESTADO = "prediccion_estado"


def _dominio(col: str):
    return validacion.DOMINIOS.get(col)


def _estado_inicial(mapa: str, lab) -> dict:
    est = {
        "mapa_id": mapa,
        "turno": 0,
        "pacman_x": lab.inicio_pacman[0],
        "pacman_y": lab.inicio_pacman[1],
        "direccion": "E",
        "vidas": 3,
        "puntuacion": 0,
        "comida_restante": lab.comida_inicial,
        "pildoras_restantes": len(lab.pildoras),
        "tiempo_poder": 0,
        "poder_activo": "0",
        "dist_comida": 1,
        "dist_pildora": 5,
        "sin_pildora": 0,
        "estrategia": "hibrido",
        "prob_mov_fantasma": 0.7,   # valor declarado
        "agresividad": 0.75,        # valor declarado
        "ev_fantasma_comido_previos": 0,
        "ev_turnos_desde_muerte": -1,
    }
    for f in validacion.FANTASMAS:
        ini = lab.inicio_fantasmas[f.capitalize()]
        est[f"{f}_x"], est[f"{f}_y"] = int(ini[0]), int(ini[1])
        est[f"{f}_dir"] = "N"
        est[f"{f}_estado"] = "normal"
    return est


def _asegurar_estado(mapa: str, lab) -> dict:
    guardado = st.session_state.get(CLAVE_ESTADO)
    if guardado is None or guardado.get("mapa_id") != mapa:
        st.session_state[CLAVE_ESTADO] = _estado_inicial(mapa, lab)
    return st.session_state[CLAVE_ESTADO]


def _dibujar_laberinto(est: dict, lab, pieza: str) -> None:
    """El laberinto como rejilla de botones: hacer clic coloca la pieza elegida.

    Las paredes van deshabilitadas, asi que una celda no transitable no se puede
    seleccionar: la primera validacion es la propia interfaz. Aun asi
    `validacion.revisar` vuelve a comprobarlo, porque el estado tambien puede
    llegar por las coordenadas numericas.
    """
    st.markdown(ESTILO_LABERINTO, unsafe_allow_html=True)

    ocupadas = {}
    for clave, (nombre, letra, color) in PIEZAS.items():
        px = est.get("pacman_x") if clave == "pacman" else est.get(f"{clave}_x")
        py = est.get("pacman_y") if clave == "pacman" else est.get(f"{clave}_y")
        ocupadas.setdefault((px, py), []).append((letra, color, nombre))

    with st.container(key="laberinto"):
        for y in range(esquema.ALTO_MAPA):
            cols = st.columns(esquema.ANCHO_MAPA, gap="small")
            for x in range(esquema.ANCHO_MAPA):
                transitable = lab.es_transitable(x, y)
                aqui = ocupadas.get((x, y), [])
                if aqui:
                    # Si dos personajes comparten celda se muestran los dos.
                    etiqueta = "".join(f":{c}[**{l}**]" for l, c, _ in aqui)
                    ayuda = ", ".join(n for _, _, n in aqui) + f" — ({x}, {y})"
                elif not transitable:
                    etiqueta, ayuda = "#", f"pared ({x}, {y})"
                elif (x, y) in lab.pildoras:
                    etiqueta, ayuda = ":orange[●]", f"píldora de poder — ({x}, {y})"
                else:
                    etiqueta, ayuda = ":gray[·]", f"({x}, {y})"
                cols[x].button(
                    etiqueta, key=f"celda_{x}_{y}", disabled=not transitable,
                    width="stretch", help=ayuda,
                    on_click=_colocar, args=(pieza, x, y))


def _colocar(pieza: str, x: int, y: int) -> None:
    est = st.session_state[CLAVE_ESTADO]
    if pieza == "pacman":
        est["pacman_x"], est["pacman_y"] = x, y
    else:
        est[f"{pieza}_x"], est[f"{pieza}_y"] = x, y


def _campo(est: dict, col: str, etiqueta: str, ayuda: str = "") -> None:
    """Control cuyos limites salen del dominio declarado, no de numeros sueltos.

    Un dominio `conjunto_num` admite solo unos pocos valores concretos
    (`agresividad` son 0.55, 0.75 y 0.95). Ofrecer ahi un campo numerico libre
    dejaria construir un estado fuera de dominio: la validacion lo atraparia,
    pero es mejor no ofrecer el valor invalido.
    """
    d = _dominio(col)

    if d is not None and d.tipo == "conjunto_num":
        valores = list(d.valores)
        actual = float(est[col])
        est[col] = st.selectbox(
            etiqueta, valores,
            index=valores.index(actual) if actual in valores else 0,
            key=f"sel_{col}", help=ayuda or None)
        return

    if d is not None and d.tipo == "categorico":
        valores = list(d.valores)
        actual = str(est[col])
        est[col] = st.selectbox(
            etiqueta, valores,
            index=valores.index(actual) if actual in valores else 0,
            key=f"sel_{col}", help=ayuda or None)
        return

    minimo = d.minimo if d and d.minimo is not None else 0
    if d and d.permite_centinela:
        minimo = min([minimo] + list(d.permite_centinela))
    est[col] = st.number_input(
        etiqueta, min_value=int(minimo),
        max_value=int(d.maximo) if d and d.maximo is not None else None,
        value=int(est[col]), step=1, key=f"num_{col}", help=ayuda or None)


def _controles_pacman(est: dict) -> None:
    px, py = est["pacman_x"], est["pacman_y"]
    st.markdown(f"**Pac-Man** :orange[**P**] `{px},{py}`")
    c1, c2 = st.columns(2)
    with c1:
        est["direccion"] = st.selectbox(
            "Dirección", esquema.DIRECCIONES,
            index=esquema.DIRECCIONES.index(est["direccion"]), key="dir_pacman")
    with c2:
        _campo(est, "vidas", "Vidas")

    st.markdown("**Poder**")
    _campo(est, "tiempo_poder", "Turnos de poder restantes")
    est["poder_activo"] = "1" if est["tiempo_poder"] > 0 else "0"
    st.caption("Poder activo: **"
               f"{'sí' if est['poder_activo'] == '1' else 'no'}**  ·  se deriva "
               "de los turnos restantes.")


def _controles_fantasmas(est: dict) -> None:
    """Una columna por fantasma, a lo ancho.

    Apilados en la columna lateral los cuatro controles no caben: el nombre se
    parte en dos lineas y el desplegable de direccion deja de mostrar su valor.
    """
    st.markdown("### Fantasmas")
    st.caption("Pueden compartir celda entre sí. Marque *vulnerable* si "
               "Pac-Man acaba de tomar una píldora.")
    cols = st.columns(4)
    for col, f in zip(cols, validacion.FANTASMAS):
        with col:
            letra, color = PIEZAS[f][1], PIEZAS[f][2]
            st.markdown(f":{color}[**{letra}**] **{PIEZAS[f][0]}** "
                        f"`{est[f'{f}_x']},{est[f'{f}_y']}`")
            est[f"{f}_dir"] = st.selectbox(
                "Dirección", esquema.DIRECCIONES,
                index=esquema.DIRECCIONES.index(est[f"{f}_dir"]), key=f"dir_{f}")
            vulnerable = st.checkbox(
                "Vulnerable", value=est[f"{f}_estado"] == "vulnerable",
                key=f"vuln_{f}")
            est[f"{f}_estado"] = "vulnerable" if vulnerable else "normal"


def _recursos_y_partida(est: dict, lab) -> None:
    c1, c2, c3 = st.columns(3)
    with c1:
        _campo(est, "turno", "Turno observado")
        _campo(est, "puntuacion", "Puntuación")
    with c2:
        _campo(est, "comida_restante", "Comida restante",
                f"el mapa tiene {lab.comida_inicial}")
        _campo(est, "dist_comida", "Distancia a la comida", "-1 si no queda")
    with c3:
        _campo(est, "pildoras_restantes", "Píldoras restantes")
        _campo(est, "dist_pildora", "Distancia a la píldora", "-1 si no quedan")
    est["sin_pildora"] = 1 if int(est["dist_pildora"]) == -1 else 0

    c1, c2, c3 = st.columns(3)
    with c1:
        _campo(est, "estrategia", "Estrategia")
    with c2:
        _campo(est, "prob_mov_fantasma", "Prob. de movimiento del fantasma")
    with c3:
        _campo(est, "agresividad", "Agresividad")

    c1, c2 = st.columns(2)
    with c1:
        _campo(est, "ev_fantasma_comido_previos", "Fantasmas comidos antes de t")
    with c2:
        _campo(est, "ev_turnos_desde_muerte", "Turnos desde la última muerte",
                "-1 si todavía no ha muerto")


def _mostrar_resultado(art, est: dict, revision) -> None:
    fila = pd.DataFrame([{c: est[c] for c in art.columnas_base}])
    p = float(art.probabilidad(fila)[0])
    clase = int(p >= art.umbral)

    st.subheader("Resultado")
    c1, c2, c3 = st.columns(3)
    c1.metric("Clase predicha", "Pierde vida (1)" if clase else "No pierde (0)")
    c2.metric("Probabilidad de perder vida", f"{p:.1%}")
    c3.metric("Umbral utilizado", f"{art.umbral:.2f}")

    st.progress(min(max(p, 0.0), 1.0))
    md = art.metadatos
    st.caption(
        f"Modelo activo: **{md['modelo']}** · configuración "
        f"{md['configuracion']} ({md['parametros']}) · etapa {md['etapa']} · "
        f"umbral elegido por {md['criterio_umbral']} · artefacto "
        f"{md['version_artefacto']} generado el {md['generado'][:10]} con "
        f"`ejecutar.py fase4`.")
    st.info(
        "La probabilidad **no garantiza el desenlace**: es la frecuencia con "
        "la que estados parecidos terminaron en una pérdida de vida dentro de "
        "los diez turnos siguientes, en partidas simuladas.")

    if revision.advertencias:
        for a in revision.advertencias:
            st.warning(a)


def render() -> None:
    st.title("Predicción")
    st.caption("Arme un estado del laberinto y obtenga el riesgo estimado.")

    try:
        art = persistencia.cargar(persistencia.Path(
            __file__).resolve().parents[2] / "artefactos")
    except FileNotFoundError as e:
        st.error(str(e))
        st.stop()

    labs = lab_mod.cargar(str(persistencia.Path(__file__).resolve().parents[2]
                              / "data" / "raw"))

    mapa = st.selectbox("Mapa", esquema.MAPAS, key="sel_mapa")
    lab = labs[mapa]
    est = _asegurar_estado(mapa, lab)
    est["mapa_id"] = mapa

    izq, der = st.columns([5, 3], gap="large")

    with izq:
        pieza = st.radio(
            "Al hacer clic en el laberinto, colocar:",
            list(PIEZAS), format_func=lambda k: PIEZAS[k][0],
            horizontal=True, key="pieza_a_colocar")
        st.caption("Las paredes no se pueden seleccionar. Los fantasmas sí "
                   "pueden compartir celda entre sí.")
        _dibujar_laberinto(est, lab, pieza)
        st.caption(
            "Pared · :orange[●] píldora · :gray[·] pasillo · "
            ":orange[**P**] Pac-Man · :red[**B**] Blinky · :violet[**N**] Pinky "
            "· :blue[**I**] Inky · :green[**C**] Clyde")

    with der:
        _controles_pacman(est)

    st.divider()
    _controles_fantasmas(est)

    st.divider()
    st.markdown("### Recursos y partida")
    _recursos_y_partida(est, lab)

    st.divider()
    revision = validacion.revisar(est, lab, list(art.columnas_base))

    derivadas = {k: v for k, v in revision.derivadas.items()
                 if not k.startswith("_")}
    for k, v in derivadas.items():
        est[k] = v
    if derivadas:
        st.markdown("### Calculadas del laberinto")
        st.caption("No se piden: las determinan las posiciones colocadas.")
        cols = st.columns(len(derivadas))
        for col, (k, v) in zip(cols, derivadas.items()):
            col.metric(k, v)

    if revision.errores:
        st.error("**No se puede predecir: el estado no es válido.**")
        for e in revision.errores:
            st.markdown(f"- {e}")
        st.caption("No se calcula ninguna predicción para un estado inválido.")
        return

    for a in revision.advertencias:
        st.warning(a)

    if st.button("Predecir", type="primary", key="btn_predecir"):
        _mostrar_resultado(art, est, revision)
