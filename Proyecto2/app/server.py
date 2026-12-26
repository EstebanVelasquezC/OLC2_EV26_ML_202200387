"""Aplicacion local de AgroMind: entrenamiento, simulacion y comparacion."""

import csv
import io
import threading

from flask import Flask, jsonify, render_template, request, send_file

from core.agents import ALGORITMOS, Aleatorio, RiegoFijo, RiegoUmbral
from core.env import CLIMAS, CRECIMIENTO_MAXIMO, DIAS_TEMPORADA, Entorno, NOMBRES_ACCION
from core.persistence import (
    DIR_REPORTES, agentes_guardados, cargar_agente, escribir_csv, guardar_agente,
)
from core.protocol import (
    SEMILLAS_PRUEBA, SEMILLAS_VALIDACION, evaluar, modo_evaluacion, promedios,
)
from core.state import discretizar
from experiments.train import entrenar

app = Flask(__name__)

BASELINES = {"aleatorio": Aleatorio, "fijo": RiegoFijo, "umbral": RiegoUmbral}
CONJUNTOS = {"validacion": SEMILLAS_VALIDACION, "prueba": SEMILLAS_PRUEBA}


class Entrenamiento:
    """Un entrenamiento a la vez; corre en un hilo para no bloquear la interfaz."""

    def __init__(self):
        self.lock = threading.Lock()
        self.hilo = None
        self.reiniciar()

    def reiniciar(self):
        self.estado = "inactivo"
        self.nombre = ""
        self.episodio = 0
        self.total = 0
        self.mensaje = ""

    def activo(self):
        return self.estado == "corriendo"

    def instantanea(self):
        with self.lock:
            return {"estado": self.estado, "nombre": self.nombre,
                    "episodio": self.episodio, "total": self.total,
                    "mensaje": self.mensaje}


class Simulacion:
    """Estado de la temporada que se esta observando en la interfaz."""

    def __init__(self):
        self.entorno = None
        self.agente = None
        self.nombre = ""
        self.semilla = None
        self.traza = []


entrenamiento = Entrenamiento()
simulacion = Simulacion()


def construir_agente(clave):
    """'baseline:umbral' o 'tabla:qlearning_c1' -> (agente, nombre visible)."""
    tipo, _, valor = clave.partition(":")
    if tipo == "baseline":
        agente = BASELINES[valor]()
        return agente, agente.nombre
    agente, _ = cargar_agente(valor)
    return agente, f"{agente.nombre} ({valor})"


def catalogo():
    return {
        "baselines": [{"clave": f"baseline:{k}", "nombre": c().nombre}
                      for k, c in BASELINES.items()],
        "tablas": [{"clave": f"tabla:{n}", "nombre": n} for n in agentes_guardados()],
    }


def estado_simulacion():
    s = simulacion
    if s.entorno is None:
        return {"activa": False}
    e = s.entorno
    clima = CLIMAS[e.clima()]
    ultimo = s.traza[-1] if s.traza else None
    if e.terminado:
        condicion = "Temporada completada" if e.sobrevivio else "Cultivo muerto"
    else:
        condicion = "En curso"
    return {
        "activa": True,
        "agente": s.nombre,
        "semilla": s.semilla,
        "dia": e.dia,
        "dias_totales": DIAS_TEMPORADA,
        "fase": ["Temprana", "Media", "Tardia"][discretizar(e.observacion())[0]],
        "estado_discreto": str(discretizar(e.observacion())),
        "clima": clima[0],
        "clima_codigo": e.clima(),
        "lluvia": clima[2],
        "perdida": clima[3],
        "humedad": e.humedad,
        "salud": e.salud,
        "crecimiento": round(e.crecimiento, 2),
        "crecimiento_pct": round(100 * e.crecimiento / CRECIMIENTO_MAXIMO, 1),
        "agua": e.agua,
        "acumulada": round(e.recompensa_acumulada, 2),
        "dias_optimos": e.dias_optimos,
        "accion": None if ultimo is None else ultimo["nombre_accion"],
        "riego_mm": None if ultimo is None else ultimo["riego_mm"],
        "recompensa": None if ultimo is None else ultimo["recompensa"],
        "terminado": e.terminado,
        "sobrevivio": e.sobrevivio,
        "condicion": condicion,
        "traza": s.traza[-12:],
    }


def avanzar_un_dia():
    s = simulacion
    e = s.entorno
    obs = e.observacion()
    estado = discretizar(obs)
    dia, clima = e.dia, e.clima()
    with modo_evaluacion(s.agente):
        accion = s.agente.elegir(obs)
    _, recompensa, _ = e.paso(accion)
    s.traza.append({
        "dia": dia, "estado": str(estado), "clima": CLIMAS[clima][0],
        "accion": accion, "riego_mm": 5 * accion,
        "nombre_accion": NOMBRES_ACCION[accion],
        "humedad": e.humedad, "salud": e.salud,
        "crecimiento": round(e.crecimiento, 2), "agua": e.agua,
        "recompensa": round(recompensa, 2),
        "acumulada": round(e.recompensa_acumulada, 2),
        "terminado": int(e.terminado),
    })


@app.get("/")
def indice():
    return render_template("index.html")


@app.get("/api/agentes")
def api_agentes():
    return jsonify(catalogo())


@app.post("/api/entrenar")
def api_entrenar():
    if entrenamiento.activo():
        return jsonify({"error": "ya hay un entrenamiento en curso"}), 409
    d = request.get_json(force=True)
    clave = d.get("algoritmo")
    if clave not in ALGORITMOS:
        return jsonify({"error": "algoritmo desconocido"}), 400
    try:
        episodios = int(d.get("episodios", 2000))
        parametros = {
            "alfa": float(d.get("alfa", 0.1)),
            "gamma": float(d.get("gamma", 0.95)),
            "epsilon": float(d.get("epsilon", 1.0)),
            "epsilon_min": float(d.get("epsilon_min", 0.05)),
            "decaimiento": float(d.get("decaimiento", 0.995)),
            "semilla": int(d.get("semilla", 0)),
        }
    except (TypeError, ValueError):
        return jsonify({"error": "hiperparametros invalidos"}), 400

    nombre = (d.get("nombre") or f"{clave}_interfaz").strip()
    agente = ALGORITMOS[clave](**parametros)

    def progreso(hechos, total):
        with entrenamiento.lock:
            entrenamiento.episodio = hechos

    def correr():
        try:
            filas = entrenar(agente, episodios, etiqueta=nombre, progreso=progreso)
            guardar_agente(agente, nombre, extra={
                "episodios": episodios, "epsilon_final": round(agente.epsilon, 5)})
            escribir_csv(DIR_REPORTES / f"entrenamiento_{nombre}.csv", filas)
            with entrenamiento.lock:
                entrenamiento.estado = "terminado"
                entrenamiento.episodio = episodios
                entrenamiento.mensaje = (
                    f"Tabla Q guardada como {nombre} y reporte en "
                    f"reports/entrenamiento_{nombre}.csv")
        except Exception as exc:
            with entrenamiento.lock:
                entrenamiento.estado = "error"
                entrenamiento.mensaje = str(exc)

    with entrenamiento.lock:
        entrenamiento.estado = "corriendo"
        entrenamiento.nombre = nombre
        entrenamiento.episodio = 0
        entrenamiento.total = episodios
        entrenamiento.mensaje = ""
    entrenamiento.hilo = threading.Thread(target=correr, daemon=True)
    entrenamiento.hilo.start()
    return jsonify(entrenamiento.instantanea())


@app.get("/api/entrenamiento")
def api_progreso():
    return jsonify(entrenamiento.instantanea())


@app.post("/api/simulacion/iniciar")
def api_iniciar():
    d = request.get_json(force=True)
    try:
        agente, nombre = construir_agente(d["agente"])
    except (KeyError, FileNotFoundError):
        return jsonify({"error": "agente no disponible"}), 400
    semilla = int(d.get("semilla", SEMILLAS_PRUEBA[0]))
    simulacion.entorno = Entorno(semilla)
    simulacion.agente = agente
    simulacion.nombre = nombre
    simulacion.semilla = semilla
    simulacion.traza = []
    agente.reiniciar_episodio(semilla)
    return jsonify(estado_simulacion())


@app.post("/api/simulacion/paso")
def api_paso():
    if simulacion.entorno is None:
        return jsonify({"error": "no hay temporada iniciada"}), 400
    if not simulacion.entorno.terminado:
        avanzar_un_dia()
    return jsonify(estado_simulacion())


@app.post("/api/simulacion/temporada")
def api_temporada():
    if simulacion.entorno is None:
        return jsonify({"error": "no hay temporada iniciada"}), 400
    while not simulacion.entorno.terminado:
        avanzar_un_dia()
    return jsonify(estado_simulacion())


@app.post("/api/comparar")
def api_comparar():
    d = request.get_json(force=True)
    semillas = CONJUNTOS.get(d.get("conjunto"), SEMILLAS_PRUEBA)
    claves = d.get("agentes") or []
    filas = []
    for clave in claves:
        try:
            agente, nombre = construir_agente(clave)
        except (KeyError, FileNotFoundError):
            continue
        p = promedios(evaluar(agente, semillas))
        filas.append({
            "agente": nombre,
            "recompensa": round(p["recompensa"], 2),
            "crecimiento": round(p["crecimiento"], 2),
            "salud": round(p["salud"], 2),
            "agua": round(p["agua"], 2),
            "supervivencia_pct": round(p["supervivencia_pct"], 2),
            "dias_optimos": round(p["dias_optimos"], 2),
        })
    return jsonify({"conjunto": d.get("conjunto", "prueba"),
                    "temporadas": len(semillas), "filas": filas})


def _csv(filas, nombre):
    if not filas:
        return jsonify({"error": "no hay datos para exportar"}), 400
    buffer = io.StringIO()
    escritor = csv.DictWriter(buffer, fieldnames=list(filas[0].keys()))
    escritor.writeheader()
    escritor.writerows(filas)
    datos = io.BytesIO(buffer.getvalue().encode("utf-8"))
    return send_file(datos, mimetype="text/csv",
                     as_attachment=True, download_name=nombre)


@app.get("/api/exportar/traza")
def api_exportar_traza():
    return _csv(simulacion.traza, f"traza_semilla_{simulacion.semilla}.csv")


@app.post("/api/exportar/comparacion")
def api_exportar_comparacion():
    filas = request.get_json(force=True).get("filas") or []
    return _csv(filas, "comparacion.csv")


def main():
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
