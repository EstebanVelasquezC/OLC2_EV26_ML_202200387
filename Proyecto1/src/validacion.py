"""Validacion y derivacion del estado que se configura en la interfaz.

D exige "validar rangos, coherencia y campos requeridos; comunicar los errores
de forma clara sin producir una prediccion para estados invalidos".

Las reglas de coherencia **no estan inventadas**: cada una se midio sobre los
138,234 estados observados y solo se incluye la que no tiene ni un
contraejemplo. Lo que los datos no respaldan queda como advertencia, no como
error. Los conteos estan en el comentario de cada regla para que se puedan
rehacer.

Va en `src/` y no en `app/` a proposito: asi se puede probar sin levantar
Streamlit, y las pruebas son evidencia ejecutable de que la validacion existe.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from src import esquema

# Dominios declarados, reunidos de las fuentes. La interfaz valida contra la
# misma unica fuente de verdad que uso la auditoria de la fase 1: si el
# diccionario cambiara, cambian las dos a la vez.
DOMINIOS: dict = {}
for _f in (esquema.PACMAN_STATES, esquema.GAMES, esquema.GHOST_STATES):
    for _c, _d in _f.dominios.items():
        DOMINIOS.setdefault(_c, _d)

# Los cuatro fantasmas comparten el dominio declarado una sola vez en
# ghost_states, bajo nombres genericos.
for _f in esquema.FANTASMAS:
    DOMINIOS[f"{_f.lower()}_x"] = esquema.GHOST_STATES.dominios["ghost_x"]
    DOMINIOS[f"{_f.lower()}_y"] = esquema.GHOST_STATES.dominios["ghost_y"]
    DOMINIOS[f"{_f.lower()}_dir"] = esquema.GHOST_STATES.dominios["direccion_fantasma"]
    DOMINIOS[f"{_f.lower()}_estado"] = esquema.GHOST_STATES.dominios["estado_fantasma"]

# Columnas que no vienen del diccionario porque las construimos nosotros en la
# integracion y la limpieza. Sin declararlas aqui, la interfaz no las validaria
# y ademas no sabria que limites poner en sus controles. Los limites salen de lo
# observado en los 138,234 estados, no de una suposicion.
_ENT = esquema._ENT
DOMINIOS.update({
    # El centinela -1 significa "todavia no ha muerto en esta partida".
    "ev_turnos_desde_muerte": _ENT(0, esquema.TURNO_MAX, permite_centinela=(-1,),
                                   nota="derivada: turnos desde la ultima muerte"),
    "ev_fantasma_comido_previos": _ENT(0, nota="derivada: acumulado hasta t"),
    "ev_comida_previos": _ENT(0, nota="derivada: acumulado hasta t"),
    "ev_poder_previos": _ENT(0, 4, nota="derivada: acumulado hasta t"),
    "ev_muerte_previos": _ENT(0, 3, nota="derivada: acumulado hasta t"),
    "sin_pildora": _ENT(0, 1, nota="bandera: dist_pildora traia el centinela -1"),
})

FANTASMAS = tuple(f.lower() for f in esquema.FANTASMAS)
VULNERABLE = "vulnerable"

# Las aporta `derivar` a partir del laberinto, no el usuario. Si faltan es
# porque algo anterior esta mal —una posicion sobre una pared, por ejemplo— y
# ese problema ya se reporta por su cuenta. Reclamarlas como "campos
# faltantes" enterraria la causa debajo de su consecuencia.
DERIVABLES = ("movimientos_validos", "dist_min_registrada", "fantasmas_cercanos")


@dataclass
class Revision:
    errores: list = field(default_factory=list)
    advertencias: list = field(default_factory=list)
    derivadas: dict = field(default_factory=dict)

    @property
    def valido(self) -> bool:
        return not self.errores


def _entero(estado: dict, clave: str):
    v = estado.get(clave)
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def derivar(estado: dict, lab) -> dict:
    """Calcula lo que el laberinto determina, en vez de preguntarlo.

    D permite "proporcionar posiciones o campos validos" para las distancias.
    Calcular las que el estado ya determina evita que el usuario introduzca un
    numero que contradiga las posiciones que acaba de colocar, que es
    exactamente la incoherencia que el mismo requisito manda validar.

    Las tres se verificaron contra los datos observados:
      - movimientos_validos = vecinos transitables      -> coincide 100.00%
      - fantasmas_cercanos  = fantasmas a BFS <= 4       -> coincide  98.07%
      - dist_min_registrada = BFS al fantasma mas cercano-> coincide  95.67%
    """
    px, py = _entero(estado, "pacman_x"), _entero(estado, "pacman_y")
    derivadas = {}

    if px is not None and py is not None and lab.es_transitable(px, py):
        derivadas["movimientos_validos"] = sum(
            1 for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0))
            if lab.es_transitable(px + dx, py + dy))

        distancias = {}
        for f in FANTASMAS:
            gx, gy = _entero(estado, f"{f}_x"), _entero(estado, f"{f}_y")
            if gx is not None and gy is not None and lab.es_transitable(gx, gy):
                d = lab.bfs((px, py), (gx, gy))
                if d != -1:
                    distancias[f] = d
        if distancias:
            derivadas["dist_min_registrada"] = min(distancias.values())
            derivadas["fantasmas_cercanos"] = sum(
                1 for d in distancias.values() if d <= 4)
        derivadas["_distancias"] = distancias
    return derivadas


def _validar_dominio(estado: dict, clave: str, errores: list) -> None:
    dom = DOMINIOS.get(clave)
    if dom is None or clave not in estado:
        return
    serie = pd.Series([str(estado[clave])], dtype="string")
    if bool(esquema.violaciones(dom, serie).iloc[0]):
        errores.append(f"**{clave}**: «{estado[clave]}» está fuera del dominio "
                       f"declarado ({_describir_dominio(dom)}).")


def _describir_dominio(dom) -> str:
    if dom.tipo == "categorico":
        return " o ".join(dom.valores)
    partes = []
    if dom.minimo is not None:
        partes.append(f"desde {dom.minimo}")
    if dom.maximo is not None:
        partes.append(f"hasta {dom.maximo}")
    txt = " ".join(partes) if partes else "entero"
    if dom.permite_centinela:
        txt += f", o {', '.join(str(c) for c in dom.permite_centinela)}"
    return txt


def revisar(estado: dict, lab, columnas_requeridas: list) -> Revision:
    """Devuelve errores que impiden predecir y advertencias que no."""
    r = Revision()

    # Las derivadas se calculan primero y cuentan como presentes: las aporta el
    # sistema a partir del laberinto, no el usuario, asi que reclamarlas como
    # "campos faltantes" seria pedirle que rellene algo que no le toca.
    r.derivadas = derivar(estado, lab)
    completo = {**estado, **{k: v for k, v in r.derivadas.items()
                             if not k.startswith("_")}}

    # --- Campos requeridos -------------------------------------------------
    faltan = [c for c in columnas_requeridas
              if c not in DERIVABLES
              and (c not in completo or completo[c] is None or completo[c] == "")]
    if faltan:
        r.errores.append("Faltan campos requeridos: " + ", ".join(sorted(faltan)))

    # --- Rangos y dominios -------------------------------------------------
    for clave in completo:
        _validar_dominio(completo, clave, r.errores)

    # --- Celdas transitables ----------------------------------------------
    px, py = _entero(estado, "pacman_x"), _entero(estado, "pacman_y")
    if px is not None and py is not None and not lab.es_transitable(px, py):
        r.errores.append(f"Pac-Man está sobre una pared en ({px}, {py}). "
                         f"Debe colocarse en una celda transitable.")
    for f in FANTASMAS:
        gx, gy = _entero(estado, f"{f}_x"), _entero(estado, f"{f}_y")
        if gx is not None and gy is not None and not lab.es_transitable(gx, gy):
            r.errores.append(f"{f.capitalize()} está sobre una pared en "
                             f"({gx}, {gy}).")

    # --- Coherencia, con respaldo en los datos ----------------------------
    # Pac-Man nunca comparte celda con un fantasma NO vulnerable: 0 casos de
    # 138,234. Si comparte con uno vulnerable, si ocurre (60 casos).
    for f in FANTASMAS:
        gx, gy = _entero(estado, f"{f}_x"), _entero(estado, f"{f}_y")
        if (px, py) == (gx, gy) and None not in (px, py, gx, gy):
            if str(estado.get(f"{f}_estado", "")).lower() != VULNERABLE:
                r.errores.append(
                    f"Pac-Man y {f.capitalize()} ocupan la misma celda y "
                    f"{f.capitalize()} no está vulnerable: eso es una colisión, "
                    f"no un estado previo al movimiento. Ningún estado observado "
                    f"presenta esa combinación.")

    # poder_activo y vulnerabilidad son equivalentes: 0 violaciones en ambos
    # sentidos sobre 138,234 estados.
    poder = str(estado.get("poder_activo", "")).strip()
    vulnerables = [f for f in FANTASMAS
                   if str(estado.get(f"{f}_estado", "")).lower() == VULNERABLE]
    if poder == "1" and not vulnerables:
        r.errores.append(
            "El poder está activo pero ningún fantasma está vulnerable. En los "
            "datos observados esas dos cosas siempre van juntas.")
    if poder == "0" and vulnerables:
        r.errores.append(
            f"Hay fantasmas vulnerables ({', '.join(vulnerables)}) con el poder "
            f"inactivo. En los datos observados esas dos cosas siempre van "
            f"juntas.")

    # tiempo_poder > 0 equivale a poder_activo = 1: 0 violaciones.
    tp = _entero(estado, "tiempo_poder")
    if tp is not None and poder in ("0", "1"):
        if tp > 0 and poder == "0":
            r.errores.append(f"Quedan {tp} turnos de poder pero el poder "
                             f"figura inactivo.")
        if tp == 0 and poder == "1":
            r.errores.append("El poder figura activo pero quedan 0 turnos "
                             "de poder.")

    # El centinela -1 de dist_pildora significa que no quedan pildoras: los 485
    # casos observados tienen pildoras_restantes = 0, sin contradicciones.
    dp, pr = _entero(estado, "dist_pildora"), _entero(estado, "pildoras_restantes")
    if dp == -1 and pr not in (None, 0):
        r.errores.append(f"dist_pildora es -1 («no quedan píldoras») pero "
                         f"pildoras_restantes es {pr}.")
    if dp is not None and dp >= 0 and pr == 0:
        r.errores.append("No quedan píldoras, así que dist_pildora debería "
                         "ser -1 y no una distancia.")

    # La comida restante no puede superar la del mapa, que sale del laberinto.
    cr = _entero(estado, "comida_restante")
    if cr is not None and cr > lab.comida_inicial:
        r.errores.append(f"comida_restante es {cr} y el mapa tiene "
                         f"{lab.comida_inicial} piezas en total.")

    # --- Advertencias: coherencias que los datos no respaldan -------------
    # Ningun estado observado tiene dist_comida = -1, porque ninguna partida
    # limpia el mapa. Asi que esto es razonamiento, no evidencia: advertencia.
    dc = _entero(estado, "dist_comida")
    if cr == 0 and dc is not None and dc >= 0:
        r.advertencias.append(
            "comida_restante es 0 pero dist_comida no es -1. Ningún estado "
            "observado llega a quedarse sin comida, así que el modelo no vio "
            "esta combinación durante el entrenamiento.")
    if r.derivadas.get("_distancias") == {}:
        r.advertencias.append(
            "Ningún fantasma es alcanzable desde la posición de Pac-Man. Las "
            "distancias quedarán nulas y el modelo usará la bandera de "
            "ausencia de amenaza.")
    return r
