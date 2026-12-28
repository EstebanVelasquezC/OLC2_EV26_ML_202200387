---
title: "AgroMind — Manual técnico"
subtitle: "Sistema de optimización de riego mediante aprendizaje por refuerzo"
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

# Introducción

AgroMind modela el riego de una parcela virtual de papa como un problema de decisiones
secuenciales y resuelve ese problema con dos agentes de aprendizaje por refuerzo tabular
implementados manualmente: Q-Learning y SARSA. Una temporada comprende hasta 90 días
simulados; cada día el agente observa humedad, salud, clima y fase, elige un riego de 0,
5, 10 o 15 mm, y el entorno actualiza sus variables mediante reglas deterministas.

El sistema entrena ambos agentes, los compara contra tres estrategias de referencia bajo
un protocolo común de semillas, y ofrece una aplicación local que permite entrenar,
cargar tablas Q, simular temporadas día a día y evaluar los cinco agentes.

Los índices de humedad, salud y crecimiento son abstracciones para practicar aprendizaje
por refuerzo y no corresponden a medidas agronómicas reales.

# Arquitectura del sistema

## Organización del código

El proyecto separa la lógica del entorno de todo lo que produce entrada o salida. El
paquete `core` no importa Flask, Matplotlib ni ninguna biblioteca de presentación: es
matemática pura y determinista. Esa separación permite entrenar sin interfaz, probar sin
servidor y reutilizar el mismo núcleo desde la línea de comandos y desde la aplicación.

```
core/         entorno, estado discreto, agentes y protocolo de evaluación
  env.py          ecuaciones del entorno y generación de clima
  state.py        discretización (F, H_nivel, C, S_nivel) e índice de la tabla Q
  agents.py       los cinco agentes
  protocol.py     semillas, ejecución de temporadas y métricas
  persistence.py  tablas Q, configuraciones y escritura de CSV
experiments/  train.py, tune.py, evaluate.py, plots.py
app/          servidor Flask y la interfaz web
tests/        pruebas del entorno, los agentes, la persistencia y la aplicación
data/         tablas Q persistidas (.npz) con su configuración (.json)
reports/      salidas CSV, gráficas y evidencia de pruebas
docs/         este manual y el manual de usuario
```

## Flujo de una interacción

```
   Agente                        Entorno
     |                              |
     |  observación (F, H, C, S)    |
     |<-----------------------------|
     |                              |
     |  discretizar -> índice Q     |
     |  política e-greedy  -> acción|
     |----------------------------->|
     |                              |  1. humedad
     |                              |  2. salud
     |                              |  3. crecimiento
     |                              |  4. consumo de agua
     |                              |  5. recompensa diaria
     |                              |  6. condición terminal y bono
     |  recompensa, s', terminado   |
     |<-----------------------------|
     |                              |
     |  actualizar Q(s,a)           |
```

## Decisiones de diseño

**La tabla Q es un arreglo, no un diccionario.** Los 240 estados se proyectan a un índice
entero mediante una fórmula cerrada, lo que permite almacenar la tabla como un arreglo de
forma `(240, 4)` y persistirla directamente en formato `.npz`. NumPy se usa únicamente
para crear, guardar y cargar ese arreglo; las ecuaciones de actualización son aritmética
escrita a mano.

**El protocolo de evaluación vive en un solo lugar.** El enunciado exige que durante la
evaluación se use $\varepsilon = 0$, se resuelvan empates por el menor código de acción y
no se modifique la tabla Q. Dejar esas tres condiciones a cargo de quien llama a la
función resultó frágil: una evaluación que olvidara activarlas exploraría y produciría
resultados distintos en cada corrida. El administrador de contexto `modo_evaluacion()` en
`protocol.py` impone las tres condiciones y restaura el modo previo al salir, de modo que
toda evaluación —desde los experimentos, desde la trazabilidad y desde la interfaz— pasa
por la misma garantía.

**El decaimiento de $\varepsilon$ ocurre dentro de la función de entrenamiento**, no en
quien la llama, por la misma razón.

**Los generadores pseudoaleatorios están separados.** El clima se genera con una instancia
propia de `random.Random` sembrada con la semilla de la temporada; la exploración usa otra
instancia sembrada con la semilla del agente. Si compartieran estado, las secuencias
climáticas dejarían de ser reproducibles entre agentes y la comparación no sería justa.

# Reglas del entorno implementadas

## Tiempo, clima y acciones

Un paso representa un día. La temporada comienza el día 1 y termina después de ejecutar el
día 90, o antes si la salud llega a cero. El estado inicial es $H = 50$, $S = 80$, $G = 0$,
$W = 0$. La fase es 0 para los días 1 a 30, 1 para 31 a 60 y 2 para 61 a 90.

Al iniciar cada episodio se generan los 90 climas de una sola vez y se consumen en orden.
El agente conoce únicamente el clima del día actual.

| Código | Clima | Probabilidad | Lluvia $P$ (mm) | Pérdida $E$ |
|:------:|:------|:------------:|:---------------:|:-----------:|
| 0 | Soleado | 45 % | 0 | 8 |
| 1 | Nublado | 30 % | 0 | 5 |
| 2 | Lluvia ligera | 15 % | 5 | 3 |
| 3 | Lluvia fuerte | 10 % | 10 | 2 |

Las acciones son $I(a) = 5a$ con $a \in \{0,1,2,3\}$, es decir 0, 5, 10 y 15 mm.

## Humedad

$$H_{t+1} = \mathrm{clip}\big(H_t + k(I_t + P_t) - E_t,\ 0,\ 100\big), \qquad k = 1 \text{ punto/mm}$$

## Salud

Una vez calculada y recortada la humedad resultante, se aplica exactamente una regla:

| Humedad resultante $H'$ | $\Delta S$ | Condición |
|:---|:---:|:---|
| 45–75 | $+3$ | Óptima |
| 30–44 o 76–85 | $+1$ | Aceptable |
| 20–29 o 86–95 | $-3$ | Inadecuada |
| 0–19 o 96–100 | $-6$ | Crítica |

$$S_{t+1} = \mathrm{clip}(S_t + \Delta S,\ 0,\ 100)$$

Las bandas de $\Delta S$ coinciden exactamente con las de la componente de humedad de la
recompensa, por lo que la implementación usa una sola función de clasificación
`banda_humedad(h)` que devuelve un índice de 0 a 3, y dos tuplas de valores.

## Crecimiento y consumo

Se evalúa la primera condición que se cumpla, en orden de prioridad, con la humedad y la
salud ya actualizadas:

| Prioridad | Condición | $\Delta G$ |
|:---:|:---|:---:|
| 1 | $S' = 0$ | 0 |
| 2 | $45 \le H' \le 75$ y $S' \ge 70$ | 2.0 |
| 3 | $30 \le H' \le 85$ y $S' \ge 40$ | 1.0 |
| 4 | Cualquier otro caso con $S' > 0$ | 0.2 |

$$G_{t+1} = G_t + \Delta G, \qquad W_{t+1} = W_t + I_t$$

El máximo teórico es $G = 180$. El agua acumula únicamente el riego aplicado, nunca la
lluvia.

## Recompensa

$$R_{\text{diaria}} = R_H + R_S - I/5$$

| $H'$ | $R_H$ | | Cambio de salud | $R_S$ |
|:---|:---:|---|:---|:---:|
| 45–75 | $+5$ | | $S' > S$ | $+2$ |
| 30–44 o 76–85 | $+2$ | | $S' = S$ | $0$ |
| 20–29 o 86–95 | $-3$ | | $S' < S$ | $-2$ |
| 0–19 o 96–100 | $-8$ | | | |

El cambio de salud se determina **después** de recortar $S$ entre 0 y 100: si la salud ya
era 100 y permanece en 100, $R_S = 0$ aunque la tabla de salud indique $+3$.

El bono terminal se suma una sola vez, en el último paso:

| Condición al terminar el paso | Bono $B$ |
|:---|:---|
| $S' = 0$, incluso en el día 90 | $-30$ |
| Día 90 completado y $S' > 0$ | $20 + 0.5\,G_{\text{final}}$ |
| Episodio no finalizado | $0$ |

$$R_{\text{paso}} = R_{\text{diaria}} + B$$

## Orden de transición

El orden es obligatorio y está implementado literalmente en `Entorno.paso()`:

1. Reiniciar las variables, generar los 90 climas y observar el día 1.
2. Construir el estado actual y seleccionar una acción válida.
3. Actualizar humedad, salud, crecimiento y consumo, en ese orden. Calcular la recompensa
   diaria y verificar el final.
4. Si termina, sumar $B$ y actualizar $Q$ sin valor futuro. No se construye un estado para
   el día 91 ni se actúa después de la muerte.
5. Si continúa, avanzar al día siguiente, observar su clima, construir $s'$ y actualizar el
   agente según su algoritmo.

# Representación discreta del estado

El entorno conserva los valores exactos de humedad y salud. El agente los transforma en
códigos discretos para consultar su tabla Q, mediante la tupla ordenada
$(F, H_{\text{nivel}}, C, S_{\text{nivel}})$.

| Componente | Códigos |
|:---|:---|
| Fase $F$ | 0: días 1–30 · 1: días 31–60 · 2: días 61–90 |
| Humedad $H_{\text{nivel}}$ | 0: 0–29 · 1: 30–44 · 2: 45–75 · 3: 76–85 · 4: 86–100 |
| Clima $C$ | 0: Soleado · 1: Nublado · 2: Lluvia ligera · 3: Lluvia fuerte |
| Salud $S_{\text{nivel}}$ | 0: 1–24 · 1: 25–49 · 2: 50–69 · 3: 70–100 |

$$3 \times 5 \times 4 \times 4 = 240 \text{ estados}, \qquad 240 \times 4 = 960 \text{ valores } Q$$

La proyección al índice del arreglo es

$$\text{idx} = \big((F \cdot 5 + H_{\text{nivel}}) \cdot 4 + C\big) \cdot 4 + S_{\text{nivel}}$$

que recorre biyectivamente el rango $[0, 239]$; una prueba lo verifica construyendo las 240
combinaciones y comprobando que el conjunto de índices resultante es exactamente
$\{0, \dots, 239\}$.

Conviene notar que la discretización es **más gruesa que las bandas de recompensa en el
extremo bajo**: $H_{\text{nivel}} = 0$ cubre de 0 a 29, mientras que las reglas de salud y
de $R_H$ distinguen 0–19 ($-6$ y $-8$) de 20–29 ($-3$ y $-3$). El agente no puede
diferenciar esos dos casos. La salud 0 es terminal y por tanto nunca se discretiza: el
estado siguiente de un paso terminal es `None`.

# Algoritmos de aprendizaje

## Estrategias de referencia

Las tres no entrenan tablas Q y sirven únicamente como referencias comparables.

| Agente | Regla de decisión |
|:---|:---|
| Aleatorio | Elegir uniformemente entre las cuatro acciones |
| Riego fijo | Aplicar siempre 5 mm (acción 1) |
| Riego por umbral | Si la humedad **exacta** $< 45$, aplicar 10 mm (acción 2); si no, no regar |

El agente aleatorio usa un generador independiente; durante la evaluación se inicializa
con la semilla climática más 300 000, como exige el protocolo.

## Q-Learning

$$Q(s,a) \leftarrow Q(s,a) + \alpha\big[r + \gamma \max_{a'} Q(s',a') - Q(s,a)\big]$$

El objetivo usa el máximo valor Q del estado siguiente, independientemente de la acción que
la política vaya a ejecutar. Es un método fuera de política.

## SARSA

$$Q(s,a) \leftarrow Q(s,a) + \alpha\big[r + \gamma Q(s',a') - Q(s,a)\big]$$

La acción $a'$ se selecciona con la misma política $\varepsilon$-greedy y **debe ejecutarse
realmente** en la interacción siguiente. La implementación guarda esa acción en el agente y
`elegir()` la devuelve en lugar de consultar la política de nuevo; al terminar el episodio
la descarta. Es un método dentro de política.

## Política $\varepsilon$-greedy

Con probabilidad $\varepsilon$ se explora mediante una acción uniforme y con probabilidad
$1 - \varepsilon$ se explota un máximo de Q. Durante el entrenamiento los empates se
resuelven aleatoriamente. Durante la evaluación se usa $\varepsilon = 0$, los empates se
resuelven por el **menor código de acción** y la tabla no se modifica.

El decaimiento es multiplicativo por episodio, con piso:

$$\varepsilon_{\text{nuevo}} = \max(\varepsilon_{\min},\ \varepsilon \cdot d)$$

## Tratamiento de pasos terminales

Para ambos algoritmos, en un paso terminal el objetivo es únicamente $r$, donde $r$ ya
incluye el bono $B$. No se construye el estado siguiente ni se consulta valor futuro.

# Hiperparámetros y experimentación

## Protocolo de semillas

| Etapa | Semillas climáticas |
|:---|:---|
| Entrenamiento | Semilla igual al índice del episodio, desde 0 |
| Validación | 100 000 a 100 099 (100 episodios) |
| Prueba final | 200 000 a 200 099 (100 episodios) |
| Baseline aleatorio en evaluación | Semilla climática $+\ 300\,000$ |

La generación usa `random.Random(semilla).choices([0,1,2,3], weights=[45,30,15,10], k=90)`.
Como la semilla de entrenamiento es el índice del episodio, las secuencias climáticas son
idénticas entre configuraciones, lo que hace las comparaciones más limpias. La función de
entrenamiento rechaza más de 100 000 episodios, porque a partir de ahí las semillas
chocarían con el conjunto de validación.

## Configuraciones probadas

Tres configuraciones por algoritmo, incluida la inicial recomendada por el enunciado. En
todas, $\varepsilon_0 = 1.0$ y $\varepsilon_{\min} = 0.05$; la semilla del agente es 0.

| Configuración | $\alpha$ | $\gamma$ | Decaimiento | Episodios |
|:---|:---:|:---:|:---:|:---:|
| `c1` (inicial) | 0.10 | 0.95 | 0.995 | 2 000 |
| `c2` | 0.20 | 0.95 | 0.995 | 2 000 |
| `c3` | 0.10 | 0.99 | 0.998 | 4 000 |

Resultados sobre el conjunto de validación:

| Configuración | Recompensa | Crecimiento | Agua | Superv. | Días ópt. | Estados |
|:-----------------|-----------:|------------:|------:|--------:|----------:|--------:|
| `qlearning_c1` | **474.85** | 172.62 | 368.65 | 100 % | 82.83 | 175 |
| `qlearning_c2` | 464.84 | 169.16 | 369.90 | 100 % | 79.26 | 172 |
| `qlearning_c3` | 392.15 | 150.38 | 380.55 | 100 % | 62.78 | 188 |
| `sarsa_c1` | **459.29** | 167.48 | 370.30 | 100 % | 77.56 | 181 |
| `sarsa_c2` | 453.40 | 167.57 | 369.25 | 99 % | 79.29 | 185 |
| `sarsa_c3` | 451.15 | 165.28 | 361.45 | 100 % | 75.46 | 194 |

## Selección

Se seleccionaron `qlearning_c1` y `sarsa_c1`, en ambos casos la configuración inicial, por
mayor recompensa promedio en validación. La selección se justifica además en las otras
métricas: `c1` domina a sus alternativas en crecimiento y en días en rango óptimo sin
gastar más agua, y mantiene 100 % de supervivencia.

El caso de `qlearning_c3` merece comentario. Pese a entrenar el doble de episodios y
visitar más estados (188 frente a 175), su recompensa cae a 392.15 y sus días óptimos a
62.78. Con $\gamma = 0.99$ sobre un horizonte de 90 pasos y un bono terminal de hasta 110,
los valores Q crecen de forma considerablemente mayor, y con $\alpha = 0.1$ la convergencia
relativa se vuelve más lenta: el agente explora más pero aprende peor. En SARSA el mismo
cambio apenas cuesta 8 puntos (451.15 frente a 459.29), lo que es coherente con que SARSA
evalúa la política que realmente ejecuta y resulta menos sensible al horizonte efectivo.

# Pruebas

## Estrategia

El entorno se construyó antes que los agentes y no se avanzó hasta que su batería de
pruebas estuvo completa en verde. El enunciado proporciona los casos de prueba —la tabla de
tres días consecutivos, el ejemplo de interacción de la interfaz y las actualizaciones
numéricas de Q-Learning y SARSA—, de modo que la corrección del entorno es verificable y no
una cuestión de confianza.

## Cobertura

| Archivo | Pruebas | Verifica |
|:---|:---:|:---|
| `test_env.py` | 29 | Ecuaciones, tablas de bandas, condiciones terminales, reproducibilidad |
| `test_agents.py` | 23 | Baselines, actualizaciones de Q, política, protocolo de evaluación |
| `test_persistence.py` | 7 | Guardado y carga de tablas Q, esquema de estados, límite de semillas |
| `test_app.py` | 21 | Rutas, simulación, entrenamiento y comparación |
| **Total** | **80** | |

La evidencia completa de ejecución está en `reports/pruebas.txt`.

## Verificación contra el enunciado

Los valores de los ejemplos del enunciado se reproducen exactamente:

| Caso | Esperado | Obtenido |
|:---|:---|:---|
| Tres días: humedad | 42 / 47 / 49 | 42 / 47 / 49 |
| Tres días: salud | 81 / 84 / 87 | 81 / 84 / 87 |
| Tres días: crecimiento | 1 / 3 / 5 | 1 / 3 / 5 |
| Tres días: recompensa acumulada | 4 / 9 / 16 | 4 / 9 / 16 |
| Ejemplo de interfaz | $H$=59, $S$=89, $G$=6, $W$=30, $R$=+5 | idéntico |
| Muerte del cultivo | $-10 - 30 = -40$ | $-40$ |
| Día 90 con $G = 150$ | $5 + 95 = 100$ | $100$ |
| Q-Learning, una actualización | 2.87 | 2.87 |
| SARSA con $a' = 2$ | 2.68 | 2.68 |
| Paso terminal | $-2.2$ | $-2.2$ |

Adicionalmente se verificaron de forma exhaustiva, sobre todo su dominio, las tablas de
$\Delta S$ y $R_H$ en los 101 valores de humedad, $\Delta G$ en los 10 201 pares $(H, S)$,
las fases en los 90 días y la biyectividad del índice de estado sobre las 240
combinaciones.

## Reproducibilidad

El conjunto completo de experimentos se ejecutó dos veces desde cero y se compararon las
huellas MD5 de los 20 archivos generados: 19 resultaron idénticos bit a bit. El único que
difiere es `experimentos_validacion.csv`, porque incluye una columna con el tiempo de
reloj; todas sus métricas son iguales. Cargar una tabla Q desde disco y reevaluarla
reproduce el mismo promedio hasta el último decimal.

\newpage

# Comparación de resultados

## Prueba final

Las dos políticas seleccionadas y los tres baselines se evaluaron sobre las mismas 100
temporadas de prueba (semillas 200 000 a 200 099), sin aprender ni ajustar.

| Agente | Recompensa | Crecim. | Salud | Agua (mm) | Superv. | Días ópt. |
|:---------------------|-----------:|--------:|------:|----------:|--------:|----------:|
| Aleatorio | $-185.47$ | 22.83 | 0.00 | 249.45 | 0 % | 7.60 |
| Riego fijo | $-18.47$ | 72.65 | 19.28 | 319.95 | 28 % | 27.16 |
| Riego por umbral | 378.30 | 143.32 | 100.00 | 361.90 | 100 % | 53.32 |
| **Q-Learning** c1 | **472.29** | **171.93** | 99.88 | 370.10 | 100 % | **82.15** |
| **SARSA** c1 | 456.81 | 166.94 | 99.88 | 371.95 | 100 % | 77.06 |

La diferencia entre validación y prueba final es de 2.55 puntos para Q-Learning (474.85
frente a 472.29) y 2.48 para SARSA (459.29 frente a 456.81), sobre valores cercanos a 470.
Las políticas generalizan a secuencias climáticas que nunca vieron durante el
entrenamiento ni durante la selección.

## Gráficas

![Curvas de aprendizaje de ambos algoritmos en la configuración seleccionada](../reports/grafica_curvas_aprendizaje.png)

![Comparación de los cinco agentes en la prueba final](../reports/grafica_comparativo_agentes.png)

![Compromiso entre agua de riego y crecimiento](../reports/grafica_agua_crecimiento.png)

![Dispersión de la recompensa por temporada](../reports/grafica_dispersion_recompensa.png)

\newpage

# Interpretación

## El consumo de agua tiene un piso físico

La pérdida de humedad esperada por día es

$$0.45(8) + 0.30(5) + 0.15(3) + 0.10(2) = 5.75 \text{ puntos}$$

y el aporte esperado de lluvia es

$$0.15(5) + 0.10(10) = 1.75 \text{ mm}$$

de modo que sostener la humedad requiere alrededor de 4 mm diarios de riego, es decir unos
**360 mm por temporada**. El baseline de umbral gasta 361.90 mm y los agentes de
aprendizaje entre 370 y 372 mm. Ninguna política puede ahorrar agua de forma significativa
sin dejar que la humedad caiga fuera de la banda favorable, porque la física del entorno lo
impide. El ahorro de agua no es, por tanto, el margen donde se decide el problema.

## El margen está en la anticipación

El baseline de umbral reacciona **después** de que la humedad cae por debajo de 45, de modo
que pierde días en la banda de $R_H = +2$ antes de corregir. Los agentes entrenados
aprenden a regar antes de que eso ocurra, y la diferencia es grande: **82.15 días en rango
óptimo frente a 53.32**, con un crecimiento de 171.93 sobre un máximo teórico de 180.

Ese es el origen de prácticamente toda la ventaja: con un gasto de agua comparable, los
agentes mantienen la humedad en la banda que da $R_H = +5$ y $\Delta G = 2.0$ durante
treinta días más por temporada.

## SARSA aprende antes, Q-Learning termina más arriba

En la curva de aprendizaje, SARSA se mantiene por encima de Q-Learning aproximadamente
entre los episodios 150 y 600, y después Q-Learning lo alcanza y lo supera. Es el
comportamiento esperado de un método dentro de política frente a uno fuera de política:
mientras $\varepsilon$ es alto, SARSA evalúa la política que realmente ejecuta —incluidas
las acciones exploratorias— y evita los riesgos que Q-Learning asume al optimizar siempre
la acción greedy. Cuando $\varepsilon$ desciende a su piso de 0.05, la ventaja se invierte
y Q-Learning cierra 15.48 puntos por encima.

## Los agentes no solo son mejores en promedio: son consistentes

La dispersión por temporada muestra algo que los promedios ocultan. La recompensa de
`Riego fijo` va desde $-190$ hasta $+455$ según le favorezca o no la secuencia climática:
su resultado depende más del clima que de su política. Q-Learning se concentra alrededor de
472 con un único valor atípico cerca de 410. Para una aplicación de control, esa reducción
de varianza es tan valiosa como la mejora del promedio.

## Limitaciones observadas

**La política aprendida no es óptima.** En la trazabilidad de la semilla 200 000, el día 3
presenta lluvia fuerte con $H = 44$; el agente aplicó 15 mm y obtuvo $R = +4$, cuando no
regar habría dado $R = +7$ dejando igualmente la humedad en banda óptima. Gastó 15 mm sin
beneficio inmediato. El comportamiento es coherente con que Q-Learning optimiza retorno
descontado y no recompensa inmediata, pero es una imperfección real.

**Quedan estados sin visitar.** Q-Learning visitó 175 de los 240 estados durante el
entrenamiento. Los 65 restantes conservan sus cuatro valores Q en cero y, por la regla de
desempate de la evaluación, resuelven a la acción 0. Son en su mayoría combinaciones poco
alcanzables una vez que la política mantiene la salud alta, pero la política no está
definida por aprendizaje en ellos.

**La discretización pierde información en el extremo bajo.** Como se señaló, el agente no
distingue una humedad de 10 de una de 25, aunque el entorno las penalice de forma distinta.

# Conclusiones

1. Ambos agentes superan con claridad a las tres estrategias de referencia en la prueba
   final: Q-Learning alcanza 472.29 y SARSA 456.81, frente a 378.30 del mejor baseline.
   Los dos logran 100 % de supervivencia.

2. La ventaja no proviene de ahorrar agua —el consumo está acotado por la física del
   entorno en torno a 360 mm— sino de anticipar la pérdida de humedad y sostener la banda
   óptima durante unos treinta días más por temporada.

3. La configuración inicial recomendada por el enunciado resultó ser la mejor de las tres
   probadas en ambos algoritmos. Aumentar $\gamma$ a 0.99 y duplicar los episodios degradó
   notablemente a Q-Learning, lo que muestra que más exploración y más entrenamiento no
   equivalen a mejor política.

4. La diferencia entre Q-Learning y SARSA se manifiesta sobre todo durante el
   entrenamiento: SARSA converge antes bajo exploración alta, Q-Learning termina con una
   política mejor una vez que la exploración cesa.

5. La reducción de varianza entre temporadas es un resultado tan relevante como la mejora
   del promedio, y solo se aprecia observando la distribución por temporada.

6. El sistema es reproducible de extremo a extremo: 19 de 20 archivos generados son
   idénticos bit a bit entre dos corridas independientes, y las 80 pruebas verifican tanto
   las ecuaciones del entorno como el protocolo de evaluación.

# Referencias

- Sutton, R. S. y Barto, A. G. (2018). *Reinforcement Learning: An Introduction*, 2.ª ed.,
  capítulos 3 y 6.
- Documentación de Python, módulo `random`: <https://docs.python.org/3/library/random.html>
- Documentación de NumPy: <https://numpy.org/doc/>
- Documentación de Matplotlib: <https://matplotlib.org/stable/>
