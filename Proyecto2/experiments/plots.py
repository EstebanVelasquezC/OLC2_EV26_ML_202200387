"""Graficas de entrenamiento y de la evaluacion comparativa."""

import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from core.persistence import DIR_REPORTES

SERIE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
TINTA = "#191919"
TINTA_2 = "#666666"
REJILLA = "#e7e7e7"
EJE = "#c2c2c2"
ORDEN = ["Aleatorio", "Riego fijo", "Riego por umbral", "Q-Learning", "SARSA"]

# Desplazamiento de cada etiqueta en la dispersion: los dos agentes RL quedan
# casi en el mismo punto y se superponen sin esto.
ETIQUETA_DISPERSION = {
    "Aleatorio": (0, 13, "center"),
    "Riego fijo": (0, 13, "center"),
    "Riego por umbral": (-12, -4, "right"),
    "Q-Learning": (-12, 2, "right"),
    "SARSA": (12, -3, "left"),
}

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 9,
    "figure.dpi": 150,
    "savefig.dpi": 150,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "text.color": TINTA,
    "axes.labelcolor": TINTA_2,
    "xtick.color": TINTA_2,
    "ytick.color": TINTA_2,
    "axes.edgecolor": EJE,
    "grid.color": REJILLA,
    "grid.linewidth": 0.8,
})


def _leer(nombre):
    with (DIR_REPORTES / nombre).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _limpiar(ax, titulo, x, y):
    ax.set_title(titulo, color=TINTA, fontsize=10, fontweight="bold", loc="left", pad=10)
    ax.set_xlabel(x)
    ax.set_ylabel(y)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)


def _media_movil(valores, ventana=50):
    acumulado, salida = 0.0, []
    for i, v in enumerate(valores):
        acumulado += v
        if i >= ventana:
            acumulado -= valores[i - ventana]
        salida.append(acumulado / min(i + 1, ventana))
    return salida


def curvas_de_aprendizaje():
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for i, (archivo, etiqueta) in enumerate([
            ("entrenamiento_qlearning_c1.csv", "Q-Learning"),
            ("entrenamiento_sarsa_c1.csv", "SARSA")]):
        filas = _leer(archivo)
        y = _media_movil([float(f["recompensa"]) for f in filas])
        ax.plot(range(len(y)), y, color=SERIE[i], linewidth=1.8, label=etiqueta)
    ax.axhline(0, color=EJE, linewidth=0.8)
    ax.grid(axis="y")
    ax.set_axisbelow(True)
    ax.set_xlim(0, 2000)
    leyenda = ax.legend(loc="lower right", frameon=False, fontsize=9)
    for texto in leyenda.get_texts():
        texto.set_color(TINTA)
    _limpiar(ax, "Curva de aprendizaje (media movil de 50 episodios)",
             "Episodio de entrenamiento", "Recompensa total")
    fig.tight_layout()
    fig.savefig(DIR_REPORTES / "grafica_curvas_aprendizaje.png")
    plt.close(fig)


def comparativo_de_agentes():
    filas = {f["agente"]: f for f in _leer("evaluacion_comparativa.csv")}
    paneles = [("recompensa", "Recompensa total"), ("crecimiento", "Crecimiento final"),
               ("agua", "Agua de riego (mm)"), ("supervivencia_pct", "Supervivencia (%)")]
    fig, ejes = plt.subplots(2, 2, figsize=(9.5, 6.4))
    etiquetas = [a.replace("Riego por umbral", "Umbral").replace("Riego fijo", "Fijo")
                 for a in ORDEN]
    for ax, (campo, titulo) in zip(ejes.ravel(), paneles):
        valores = [float(filas[a][campo]) for a in ORDEN]
        ax.bar(etiquetas, valores, color=SERIE, width=0.62)
        for x, v in enumerate(valores):
            arriba = v >= 0
            ax.annotate(f"{v:.0f}", (x, v), xytext=(0, 4 if arriba else -12),
                        textcoords="offset points", ha="center",
                        fontsize=8, color=TINTA_2)
        bajo, alto = min(0.0, min(valores)), max(valores)
        rango = alto - bajo
        ax.set_ylim(bajo - 0.16 * rango, alto + 0.14 * rango)
        ax.axhline(0, color=EJE, linewidth=0.8)
        ax.grid(axis="y")
        ax.set_axisbelow(True)
        ax.tick_params(axis="x", labelsize=8)
        _limpiar(ax, titulo, "", "")
    fig.suptitle("Prueba final: cinco agentes sobre las mismas 100 temporadas",
                 color=TINTA, fontsize=11, fontweight="bold", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(DIR_REPORTES / "grafica_comparativo_agentes.png")
    plt.close(fig)


def agua_contra_crecimiento():
    filas = {f["agente"]: f for f in _leer("evaluacion_comparativa.csv")}
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for i, agente in enumerate(ORDEN):
        x, y = float(filas[agente]["agua"]), float(filas[agente]["crecimiento"])
        ax.scatter(x, y, s=90, color=SERIE[i], zorder=3,
                   edgecolors="white", linewidths=1.5)
        dx, dy, alineacion = ETIQUETA_DISPERSION[agente]
        ax.annotate(agente, (x, y), xytext=(dx, dy), textcoords="offset points",
                    ha=alineacion, fontsize=9, color=TINTA)
    ax.axhline(180, color=EJE, linewidth=0.8, linestyle="--")
    ax.annotate("maximo teorico G = 180", (ax.get_xlim()[0], 180), xytext=(4, 5),
                textcoords="offset points", fontsize=8, color=TINTA_2)
    ax.grid()
    ax.set_axisbelow(True)
    ax.set_ylim(0, 205)
    ax.set_xlim(235, 395)
    _limpiar(ax, "Compromiso entre agua de riego y crecimiento",
             "Agua de riego promedio (mm)", "Crecimiento final promedio")
    fig.tight_layout()
    fig.savefig(DIR_REPORTES / "grafica_agua_crecimiento.png")
    plt.close(fig)


def distribucion_por_temporada():
    filas = _leer("evaluacion_por_temporada.csv")
    datos = [[float(f["recompensa"]) for f in filas if f["agente"] == a] for a in ORDEN]
    etiquetas = [a.replace("Riego por umbral", "Umbral").replace("Riego fijo", "Fijo")
                 for a in ORDEN]
    fig, ax = plt.subplots(figsize=(8, 4.4))
    caja = ax.boxplot(datos, patch_artist=True, widths=0.5,
                      medianprops={"color": TINTA, "linewidth": 1.6},
                      whiskerprops={"color": EJE}, capprops={"color": EJE},
                      flierprops={"marker": "o", "markersize": 3,
                                  "markerfacecolor": TINTA_2,
                                  "markeredgecolor": "none", "alpha": 0.5})
    ax.set_xticks(range(1, len(etiquetas) + 1))
    ax.set_xticklabels(etiquetas)
    for parche, color in zip(caja["boxes"], SERIE):
        parche.set_facecolor(color)
        parche.set_edgecolor("white")
        parche.set_linewidth(1.5)
    ax.axhline(0, color=EJE, linewidth=0.8)
    ax.grid(axis="y")
    ax.set_axisbelow(True)
    _limpiar(ax, "Dispersion de la recompensa en las 100 temporadas de prueba",
             "", "Recompensa total por temporada")
    fig.tight_layout()
    fig.savefig(DIR_REPORTES / "grafica_dispersion_recompensa.png")
    plt.close(fig)


def main():
    curvas_de_aprendizaje()
    comparativo_de_agentes()
    agua_contra_crecimiento()
    distribucion_por_temporada()
    print("graficas generadas en reports/")


if __name__ == "__main__":
    main()
