# AgroMind

Sistema de optimizacion de riego mediante aprendizaje por refuerzo tabular.
Proyecto 2 — Organizacion de Lenguajes y Compiladores 2, Escuela de Vacaciones diciembre 2026.
Universidad de San Carlos de Guatemala, Facultad de Ingenieria.

Esteban Velasquez — Carne 202200387

## Descripcion

Simulador de una parcela virtual de papa sobre temporadas de 90 dias. Un paso equivale
a un dia: el agente observa humedad, salud, clima y fase, elige un riego de 0, 5, 10 o
15 mm, y el entorno actualiza humedad, salud, crecimiento y consumo de agua segun reglas
deterministas. Se implementan Q-Learning y SARSA tabulares de forma manual y se comparan
contra tres estrategias de referencia bajo un protocolo comun de semillas.

## Requisitos

- Python 3.10 o superior
- Dependencias en `requirements.txt`

## Instalacion

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

En Windows el intérprete suele llamarse `python` y no `python3`; sustituir en todos
los comandos de este documento.

## Ejecucion de las pruebas

```bash
python3 -m unittest discover -s tests -v
```

Las pruebas verifican el entorno y los agentes contra los ejemplos numericos del
enunciado: la tabla de tres dias consecutivos, el ejemplo de interaccion de la interfaz,
las fronteras de las tablas de bandas, las condiciones terminales y las actualizaciones
de Q-Learning y SARSA.

## Uso

Todos los scripts se ejecutan como modulos desde la raiz del proyecto.

```bash
# Entrenar una configuracion concreta
python3 -m experiments.train qlearning --episodios 2000 --alfa 0.1 --gamma 0.95

# Experimentacion completa: tres configuraciones por algoritmo y seleccion por validacion
python3 -m experiments.tune

# Prueba final de los cinco agentes y reportes CSV
python3 -m experiments.evaluate

# Graficas
python3 -m experiments.plots

# Aplicacion con interfaz grafica
python3 -m app.server
```

La aplicacion queda en http://127.0.0.1:5000 y ofrece tres vistas:

- **Simular**: elegir un agente, iniciar o reiniciar una temporada, avanzar un dia o
  ejecutar la temporada completa. Muestra clima, fase, humedad, salud, crecimiento,
  agua, accion, recompensa y condicion terminal. El tamano del cultivo refleja el
  crecimiento acumulado. Exporta la traza diaria en CSV.
- **Entrenar**: configurar algoritmo e hiperparametros, iniciar el entrenamiento sin
  animacion y consultar su progreso. La tabla Q resultante se guarda en `data/`.
- **Comparar**: cargar tablas Q entrenadas y evaluar los cinco agentes sobre el
  conjunto de validacion o el de prueba final, sin volver a entrenar. Exporta en CSV.

## Reportes generados

| Archivo | Contenido |
|---|---|
| `reports/entrenamiento_*.csv` | Una fila por episodio: algoritmo, configuracion, semilla, dias, recompensa, crecimiento, salud, agua y supervivencia |
| `reports/experimentos_validacion.csv` | Las seis configuraciones evaluadas en validacion |
| `reports/evaluacion_comparativa.csv` | Metricas promedio de los cinco agentes en la prueba final |
| `reports/evaluacion_por_temporada.csv` | Resultado de cada una de las 100 temporadas de prueba |
| `reports/trazabilidad_diaria.csv` | Dia, estado, clima, accion, valores actualizados, recompensa y termino del episodio |
| `reports/grafica_*.png` | Curvas de aprendizaje, comparativo de agentes, compromiso agua/crecimiento y dispersion |

## Estructura

```
core/        entorno, estado discreto, agentes y protocolo de evaluacion
experiments/ scripts de entrenamiento, experimentacion y evaluacion final
app/         aplicacion con interfaz grafica
tests/       pruebas del entorno y de los agentes
data/        tablas Q persistidas y configuraciones
reports/     salidas CSV, graficas y evidencia de pruebas
docs/        manual tecnico y manual de usuario
```

## Modelo implementado

| Elemento | Valor |
|---|---|
| Duracion de la temporada | 90 dias |
| Estado inicial | H = 50, S = 80, G = 0, W = 0 |
| Acciones | 0, 5, 10, 15 mm (I = 5a) |
| Conversion | 1 punto de humedad por mm |
| Estado discreto | (F, H_nivel, C, S_nivel) -> 240 estados, 960 valores Q |
| Semillas de validacion | 100000 a 100099 |
| Semillas de prueba final | 200000 a 200099 |

Humedad: `H' = clip(H + k(I + P) - E, 0, 100)`

Recompensa diaria: `R = R_H + R_S - I/5`, con bono terminal de -30 por muerte
o `20 + 0.5 * G` por completar el dia 90 con salud mayor que cero.
