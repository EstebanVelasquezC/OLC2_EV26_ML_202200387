---
title: "AgroMind — Manual de usuario"
subtitle: "Instalación, entrenamiento, carga, simulación y evaluación"
author: "Esteban Velásquez — Carné 202200387"
date: "Organización de Lenguajes y Compiladores 2 · Escuela de Vacaciones, diciembre 2026"
lang: es
geometry: margin=2.5cm
fontsize: 11pt
linestretch: 1.15
toc: true
toc-depth: 2
numbersections: true
colorlinks: true
toc-title: "Índice"
header-includes:
  - \usepackage{float}
  - \floatplacement{figure}{H}
  - \renewcommand{\figurename}{Figura}
  - \renewcommand{\tablename}{Tabla}
---

\newpage

# Qué es AgroMind

AgroMind simula el riego de una parcela de papa durante temporadas de 90 días y permite
entrenar agentes que aprenden a decidir cuánto regar cada día. La aplicación tiene tres
vistas: **Simular**, **Entrenar** y **Comparar**.

Todo funciona de forma local. No se requiere conexión a internet, hardware adicional ni
ningún servicio externo.

# Instalación

## Requisitos

- Python 3.10 o superior
- Las dependencias listadas en `requirements.txt`: NumPy, Matplotlib y Flask

## Pasos

Desde la carpeta del proyecto:

```bash
python3 -m venv .venv
```

Activar el entorno virtual. En Linux o macOS:

```bash
source .venv/bin/activate
```

En Windows:

```
.venv\Scripts\activate
```

En Windows el intérprete suele llamarse `python` y no `python3`; sustituir en todos los
comandos de este manual.

Instalar las dependencias:

```bash
pip install -r requirements.txt
```

## Comprobar que la instalación funciona

```bash
python3 -m unittest discover -s tests
```

Debe terminar con `OK` y 80 pruebas ejecutadas. Si alguna falla, la instalación no está
completa.

# Arrancar la aplicación

```bash
python3 -m app.server
```

La consola muestra la dirección del servidor. Abrir en el navegador:

```
http://127.0.0.1:5000
```

Para detener la aplicación, presionar `Ctrl+C` en la consola.

La aplicación funciona aunque no haya agentes entrenados todavía: en ese caso solo ofrece
las tres estrategias de referencia, y se pueden entrenar agentes desde la vista Entrenar.

\newpage

# Entrenar un agente

En la pestaña **Entrenar** se configura el algoritmo y sus hiperparámetros.

![Vista de entrenamiento con una corrida en progreso](img/entrenar.png)

| Campo | Qué hace | Valor sugerido |
|:---|:---|:---|
| Algoritmo | Q-Learning o SARSA | Q-Learning |
| Episodios | Temporadas de entrenamiento. Máximo 100 000 | 2 000 |
| Alfa | Tasa de aprendizaje | 0.1 |
| Gamma | Factor de descuento | 0.95 |
| Epsilon inicial | Probabilidad de exploración al comenzar | 1.0 |
| Epsilon mínimo | Piso de la exploración | 0.05 |
| Decaimiento | Factor multiplicativo por episodio | 0.995 |
| Semilla del agente | Semilla del generador de exploración | 0 |
| Nombre de la tabla | Con qué nombre se guarda | libre |

Al presionar **Iniciar entrenamiento**, la barra de progreso muestra el avance. El
entrenamiento corre sin animación y la interfaz sigue respondiendo mientras tanto; se puede
cambiar de pestaña sin interrumpirlo.

Al terminar se generan dos cosas:

- `data/<nombre>.npz` y `data/<nombre>.json` — la tabla Q con su configuración y el esquema
  de estados.
- `reports/entrenamiento_<nombre>.csv` — una fila por episodio con algoritmo,
  configuración, semilla, días ejecutados, recompensa, crecimiento, salud, agua y
  supervivencia.

El nuevo agente aparece de inmediato en las listas de las otras dos vistas.

## Ver la tabla Q

Debajo del formulario, la sección **Tabla Q** permite inspeccionar lo que aprendió
cualquier agente guardado. Se elige el agente y se presiona *Ver tabla Q*.

![Tabla Q y lista de reportes en la vista de entrenamiento](img/tabla_q.png)

Cada fila es uno de los 240 estados, con la tupla $(F, H_{\text{nivel}}, C, S_{\text{nivel}})$
y su significado en palabras, los cuatro valores Q —uno por acción— y la acción que la
política elegiría. El valor de esa acción aparece resaltado.

La casilla **Mostrar solo estados visitados** filtra los estados que el entrenamiento nunca
alcanzó. Al desmarcarla aparecen los 240, con los no visitados en gris: conservan sus cuatro
valores en cero y, por la regla de desempate de la evaluación, resuelven a la acción 0. La
línea de resumen indica cuántos estados se visitaron sobre el total.

## Ver y descargar los reportes

La sección **Reportes generados** lista todos los archivos de `reports/` con su tipo,
número de filas y tamaño, y un enlace de descarga para cada uno. La lista se actualiza
sola al terminar un entrenamiento; *Actualizar lista* la refresca en cualquier momento.

> **Nota sobre el límite de episodios.** La semilla climática de cada episodio es su
> índice, y las semillas 100 000 en adelante están reservadas para validación y prueba.
> Por eso la aplicación rechaza más de 100 000 episodios.

\newpage

# Cargar un agente y simular una temporada

En la pestaña **Simular** se elige un agente de la lista. La lista incluye las tres
estrategias de referencia y todas las tablas Q guardadas en `data/`.

![Temporada completa con el agente Q-Learning sobre la semilla 200000](img/simular.png)

## Controles

| Botón | Qué hace |
|:---|:---|
| Iniciar temporada | Comienza una temporada nueva con el agente y la semilla elegidos |
| Siguiente día | Avanza un solo día |
| Temporada completa | Ejecuta hasta el día 90 o hasta que el cultivo muera |
| Reiniciar | Vuelve al día 1 con la misma semilla, repitiendo el mismo clima |
| Exportar traza CSV | Descarga el detalle día por día de lo ocurrido |

## Qué se muestra

La parcela refleja el clima del día y el estado del cultivo. **El tamaño de la planta
corresponde al crecimiento acumulado**, no al día transcurrido: una temporada que va mal
muestra una planta pequeña aunque esté avanzada. El color del suelo indica la humedad y la
planta se marchita si la salud baja.

El panel derecho muestra humedad, salud y crecimiento como barras, y debajo la fase, el
clima, el estado discreto que consulta el agente, la última acción, la recompensa del día,
la recompensa acumulada, el agua de riego y cuántos días ha estado la humedad en rango
óptimo.

La condición terminal aparece junto al contador de días: **En curso**, **Temporada
completada** o **Cultivo muerto**.

La tabla inferior muestra la temporada **completa, del día 1 al día 90**, dentro de un
área con barra de desplazamiento. El encabezado queda fijo al desplazarse, y al avanzar un
día la tabla se desplaza sola para dejar a la vista el día actual. La fila del día final se
marca en otro color. El contador junto al título indica cuántos días se llevan.

## Repetir exactamente la misma temporada

La semilla climática determina por completo la secuencia de 90 climas. Dos temporadas con
la misma semilla reciben el mismo clima, de modo que se pueden comparar agentes en
condiciones idénticas cambiando solo el agente y dejando la semilla fija.

> **Importante.** Cargar una tabla Q en esta vista es *cargar para evaluar*: el agente
> actúa con $\varepsilon = 0$, resuelve empates por el menor código de acción y no modifica
> su tabla. Simular nunca reentrena ni altera lo aprendido.

\newpage

# Evaluar y comparar agentes

En la pestaña **Comparar** se evalúan varios agentes sobre el mismo conjunto de temporadas.

![Comparación de los cinco agentes sobre la prueba final](img/comparar.png)

1. Elegir el conjunto:
   - **Prueba final**: semillas 200 000 a 200 099.
   - **Validación**: semillas 100 000 a 100 099.
   - **Rango personalizado**: cualquier semilla inicial y hasta 500 temporadas. Sirve
     para evaluar las políticas sobre temporadas que no se usaron ni en entrenamiento
     ni en la prueba final.
2. Marcar los agentes a comparar. Por omisión vienen marcadas las tres estrategias de
   referencia y las dos configuraciones seleccionadas.
3. Presionar **Evaluar**. La evaluación de cinco agentes sobre 100 temporadas tarda unos
   pocos segundos.
4. **Exportar CSV** descarga la tabla resultante.

## Las métricas

| Columna | Significado |
|:---|:---|
| Recompensa | Recompensa total promedio por temporada, incluido el bono terminal |
| Crecimiento | Crecimiento final promedio, sobre un máximo teórico de 180 |
| Salud | Salud final promedio |
| Agua | Agua de riego promedio en mm. No incluye la lluvia |
| Supervivencia | Porcentaje de temporadas que llegaron al día 90 con salud mayor que cero |
| Días óptimos | Días promedio con la humedad resultante entre 45 y 75 |

Todos los agentes reciben exactamente las mismas secuencias climáticas, de modo que las
diferencias se deben a la política y no a la suerte. Bajo la selección de conjunto se
indica cuántas temporadas se evaluaron y qué rango de semillas se usó.

# Uso desde la línea de comandos

La aplicación no es la única vía. Todo el flujo está disponible como scripts, que se
ejecutan como módulos desde la raíz del proyecto.

```bash
# Entrenar una configuración concreta
python3 -m experiments.train qlearning --episodios 2000 --alfa 0.1 --gamma 0.95

# Experimentación completa: tres configuraciones por algoritmo
# y selección por validación
python3 -m experiments.tune

# Prueba final de los cinco agentes y reportes CSV
python3 -m experiments.evaluate

# Generar las gráficas
python3 -m experiments.plots
```

`experiments.train` acepta además `--epsilon`, `--epsilon-min`, `--decaimiento`,
`--semilla` y `--nombre`.

# Dónde queda cada archivo

| Carpeta | Contenido |
|:---|:---|
| `data/` | Tablas Q (`.npz`) con su configuración y esquema de estados (`.json`) |
| `reports/` | CSV de entrenamiento, validación, prueba final y trazabilidad, más las gráficas |
| `docs/` | Este manual y el manual técnico |

# Problemas frecuentes

**`ModuleNotFoundError: No module named 'core'`** — los scripts deben ejecutarse como
módulos desde la raíz del proyecto, con `python3 -m experiments.tune` y no
`python3 experiments/tune.py`.

**`Address already in use` al arrancar la aplicación** — ya hay una instancia corriendo en
el puerto 5000. Cerrarla con `Ctrl+C` en su consola.

**La lista de agentes solo muestra las tres estrategias de referencia** — no hay tablas Q
en `data/`. Entrenar una desde la pestaña Entrenar o ejecutar `python3 -m experiments.tune`.

**La aplicación rechaza el número de episodios** — el máximo es 100 000, por el protocolo
de semillas descrito arriba.
