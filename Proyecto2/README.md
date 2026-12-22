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

## Ejecucion de las pruebas

```bash
python3 -m unittest discover -s tests -v
```

Las pruebas verifican el entorno y los agentes contra los ejemplos numericos del
enunciado: la tabla de tres dias consecutivos, el ejemplo de interaccion de la interfaz,
las fronteras de las tablas de bandas, las condiciones terminales y las actualizaciones
de Q-Learning y SARSA.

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
