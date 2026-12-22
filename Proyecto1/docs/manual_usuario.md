# GhostPredict — Manual de usuario

Esteban Velásquez — Carné 202200387
Organización de Lenguajes y Compiladores 2 · Escuela de Vacaciones, diciembre 2026

---

## 1. Qué hace esta aplicación

GhostPredict estima **si Pac-Man perderá al menos una vida en los próximos diez
turnos**, a partir de un estado del juego observado en un turno concreto.

Es importante entender qué significa eso antes de usarla. La aplicación no
simula la partida ni mueve los personajes: recibe una fotografía del tablero en
un instante y devuelve una probabilidad. Esa probabilidad es la frecuencia con
la que estados parecidos terminaron en muerte dentro de los diez turnos
siguientes, en las partidas simuladas con las que se entrenó. **No es una
predicción del futuro y no garantiza el desenlace.**

---

## 2. Requisitos

- Python 3.11 o superior
- Las dependencias de `requirements.txt`
- El paquete de datos del curso (`GhostPredict_Estudiantes`), que **no viene en
  el repositorio** porque el enunciado prohíbe redistribuirlo

---

## 3. Preparación, una sola vez

### 3.1 Instalar

Desde la carpeta `Proyecto1`:

```bash
python -m venv .venv
.venv\Scripts\activate          # en Windows
source .venv/bin/activate       # en Linux o macOS
pip install -r requirements.txt
```

### 3.2 Colocar los datos

Copie los seis archivos del paquete dentro de `data/raw/`:

```
data/raw/games.csv
data/raw/pacman_states.csv
data/raw/ghost_states.csv
data/raw/game_events.csv
data/raw/game_metadata.csv
data/raw/maze_layouts.json
```

La aplicación nunca modifica estos archivos. Calcula su huella SHA-256 al
cargarlos para que usted pueda comprobar que siguen intactos.

### 3.3 Generar los resultados

Cada fase deja sus salidas en disco y la siguiente las reutiliza, así que hay
que correrlas en orden:

```bash
python ejecutar.py fase1     # carga, auditoría e integración        (~20 s)
python ejecutar.py fase2     # limpieza, particiones, EDA, variables (~30 s)
python ejecutar.py fase3     # entrenamiento y las cuatro etapas     (15-20 min)
python ejecutar.py fase4     # umbral, evaluación y modelo final     (~30 s)
```

**La fase 3 es la larga**: son 21 configuraciones y cada una se ajusta cuatro
veces (tres pliegues de validación cruzada más el ajuste final). Déjela correr.

La fase 4 es la que genera `artefactos/modelo_ghostpredict.joblib`, que es lo
que la vista de Predicción necesita para funcionar.

### 3.4 Abrir la aplicación

```bash
streamlit run app/main.py
```

Se abre en `http://localhost:8501`. El menú de la izquierda tiene las cinco
vistas.

---

## 4. Vista Datos

Es por donde se empieza. Carga el paquete, comprueba que esté completo y
resume su calidad.

![Vista Datos](capturas/01-datos.png)

### 4.1 Origen de los datos

Dos opciones. **Carpeta del proyecto** usa los archivos de `data/raw/` y es lo
normal. **Subir archivos** permite cargar los seis desde otro sitio sin
copiarlos al proyecto; se guardan en una carpeta temporal y los originales no
se tocan.

### 4.2 Validación estructural y huellas

Debajo del recuadro verde hay una tabla con una fila por archivo:

| Columna | Qué significa |
| --- | --- |
| archivo | Nombre del archivo cargado |
| filas / columnas | Tamaño tal como llegó |
| sha256 | Huella del contenido |

**Para qué sirve la huella.** Es un resumen de 64 caracteres que cambia si
cambia un solo byte del archivo. Si la anota hoy y mañana vuelve a cargar los
datos y la huella es la misma, los archivos no se modificaron. El enunciado
exige conservar una copia intacta de las entradas y esto es cómo se comprueba.

### 4.3 Calidad por fuente

Una fila por archivo con el estado de sus datos antes de integrarlos.

| Columna | Qué significa | Qué esperar |
| --- | --- | --- |
| `clave_logica` | Qué combinación de columnas identifica una fila | `partida_id + turno` en los estados, `partida_id` en las partidas |
| `filas` | Cuántas llegaron | Incluye las repetidas |
| `duplicados_exactos` | Filas repetidas **enteras** | Se pueden eliminar sin decidir nada: las dos copias dicen lo mismo |
| `filas_tras_deduplicar` | Lo que queda al quitarlas | Es el número real de observaciones |
| `claves_unicas` | Cuántas claves distintas hay | Debe coincidir con la columna anterior |
| `colisiones_clave` | La **misma clave** con valores **distintos** | **Debe ser 0.** Si no lo fuera, habría que decidir cuál de las dos versiones es la buena, y no hay forma de saberlo |
| `nulos_totales` | Celdas vacías | |
| `violaciones_totales` | Valores fuera del dominio declarado | |

**La distinción que importa.** Un duplicado exacto y una colisión de clave
suenan parecido y no lo son. En el primero, la fila `(partida 7, turno 20)`
aparece dos veces diciendo exactamente lo mismo: sobra una. En el segundo,
aparece dos veces diciendo cosas diferentes: una de las dos miente y no se sabe
cuál. Por eso se cuentan aparte y por eso que las colisiones sean 0 es lo que
permite deduplicar con tranquilidad.

En este paquete hay **22,001 filas repetidas enteras y 0 colisiones**, repartidas entre las cinco fuentes.

### 4.4 Nulos y violaciones de dominio

Esta es la tabla más densa de la vista y la que más conviene entender.

| Columna | Qué significa |
| --- | --- |
| `fuente` | Archivo donde está la columna |
| `columna` | Nombre del campo |
| `nulos` | Cuántas veces está **vacío** |
| `violaciones_dominio` | Cuántas veces tiene un valor **imposible** |
| `valores_invalidos_observados` | Los valores concretos que causaron el problema |
| `dominio_esperado` | Lo que el diccionario de datos permite |

Solo aparecen las columnas con algún hallazgo; las limpias no ocupan espacio.

**Nulo y violación no son lo mismo, y por eso se cuentan por separado.**

Un **nulo** es ausencia: el dato no está. No se sabe nada. La decisión es
rellenarlo con una estimación, descartar la fila, o reconstruirlo si hay forma.

Una **violación de dominio** es presencia de algo imposible: el dato está, pero
no puede ser cierto. Y ahí hay que decidir *qué significa* antes de hacer nada.

Tres ejemplos reales de esta tabla:

- `direccion` tiene **5,694 violaciones** y los valores observados son
  `e ; n ; o ; s`. El dominio es `{N, S, O, E}`. No son datos malos: son los
  mismos valores en minúscula. Se corrigen normalizando, sin perder nada.
- `pacman_x` tiene **1,273 violaciones** con el valor `999`, y el dominio es
  `entero en [0, 14]`. Ese 999 no es una coordenada: es una marca de que la
  medición falló. Se convierte en ausente.
- `agresividad` tiene **40 nulos y 0 violaciones**. Aquí no hay nada corrupto,
  simplemente falta el dato en 40 partidas.

Esa diferencia es la que decide el tratamiento, y es la razón de que la tabla
tenga dos columnas en lugar de una.

### 4.5 Integridad referencial

Trece indicadores que comprueban que las fuentes encajan entre sí. **Todos
deben ser 0** salvo la distribución de fantasmas.

| Indicador | Qué comprueba |
| --- | --- |
| `pacman_states_sin_partida` | Estados que mencionan una partida inexistente |
| `partidas_sin_pacman_states` | Partidas registradas sin ningún estado |
| `estados_sin_los_cuatro_fantasmas` | Estados a los que les falta algún fantasma |
| `distribucion_fantasmas_por_estado` | Debe decir `{4: 138234}`: los 138,234 estados tienen exactamente cuatro |
| `discrepancia_mapa_id` | Partidas donde dos archivos dicen mapas distintos |
| `eventos_despues_del_cierre` | Eventos con turno posterior al final de la partida |

Se comprueba en **ambas direcciones** a propósito. Que ningún estado apunte a
una partida inexistente no garantiza que todas las partidas tengan estados: son
dos preguntas distintas y las dos importan.

### 4.6 Coordenadas contra el mapa

| Indicador | Qué significa |
| --- | --- |
| `*_coordenada_nula` | Posiciones sin dato |
| `*_fuera_de_rango` | Posiciones imposibles, como el `999` |
| `*_sobre_pared` | Posiciones dentro del rango pero en una celda no transitable |

Se validan dos cosas distintas: que el número **quepa** en el mapa y que la
celda sea **pisable**. Una coordenada puede estar perfectamente dentro de
`[0,14] × [0,12]` y aun así caer sobre un muro.

El resultado aquí es interesante: **0 personajes sobre pared**. Toda la
corrupción de coordenadas son centinelas fuera de rango, no posiciones sutiles
mal puestas. Eso dice que el daño fue introducido de forma deliberada y
reconocible.

### 4.7 Distribución de la variable objetivo

La proporción de estados que terminan en pérdida de vida dentro de los diez
turnos siguientes: **32.29% positivos**.

Ese número es la referencia de todo lo demás. Un modelo que dijera siempre "no
pierde" acertaría el 67.71% de las veces sin aprender nada. Téngalo presente al
mirar las métricas de la vista Evaluación.

### 4.8 Resultado de la integración

Cuántos estados quedan tras unir las seis fuentes y si alguna unión se quedó
sin correspondencia. Debe conservar los **138,234 estados** y no multiplicarlos:
unir mal los eventos podría convertir un estado en varias filas, y eso
falsearía todo lo que venga después.

---

## 5. Vista Exploración

El análisis de los datos que sustenta las decisiones del modelo.

![Vista Exploración](capturas/02-exploracion.png)

**Antes de nada: el selector de conjunto.** Arriba puede elegir entrenamiento,
validación o prueba. Por defecto está en **entrenamiento** y conviene dejarlo
ahí. Si lo cambia aparece una advertencia, y no es decorativa: mirar validación
o prueba para tomar decisiones sobre el modelo es lo que invalida la evaluación
posterior. Esos dos conjuntos existen para medir, no para explorar.

### 5.1 Dimensiones y calidad

Cuántos estados y cuántas partidas tiene el conjunto, cuántas columnas, y qué
proporción de valores faltantes queda tras la limpieza.

### 5.2 Calidad por fuente, antes de integrar

Las mismas columnas de la tabla 4.3, pero aquí sirven de punto de partida: son
los archivos como llegaron. Las cifras de arriba describen el conjunto ya
integrado y limpio; estas, de dónde se partió.

Una vez unidas las fuentes en un estado por fila ya no se puede saber de cuál
venía cada nulo, y por eso las dos tablas conviven.

### 5.3 Variable objetivo

Primero las tres cifras globales —negativos, positivos y tasa— y debajo dos
desgloses en paralelo: **por mapa** a la izquierda y **por estrategia** a la
derecha. Cada uno es una gráfica de barras **con su tabla justo debajo**; la
tabla queda fuera de pantalla hasta que se baja un poco.

**Ojo con la cifra global.** Aquí dice **32.24%**, y en la vista Datos decía
32.29%. No es una contradicción: aquella describe los 138,234 estados y esta
solo el conjunto seleccionado arriba, que por defecto es entrenamiento. Al
cambiar el selector la cifra cambia (validación 32.49%, prueba 32.33%). Que las
tres sean parecidas es justamente lo que se busca del reparto.

Los dos desgloses:

- **Por mapa.** **M04 es claramente el más letal**, con 0.4075 frente a 0.2976
  del más benigno. El mapa importa, y mucho.
- **Por estrategia.** `recolector` pierde vida el 0.3791 de las veces y
  `hibrido` el 0.2661. Perseguir comida sale caro.

Ambos rangos rondan los 11 puntos porcentuales, así que las dos variables
aportan información real.

### 5.4 Variables numéricas

**Medidas descriptivas:** media, desviación, mínimo, cuartiles y máximo de cada
variable numérica. Sirven para detectar rangos raros de un vistazo.

**Histogramas por clase.** Cada gráfica superpone la distribución de una
variable para los estados que terminaron en muerte y los que no. Si las dos
curvas se separan, esa variable distingue; si se montan, no aporta.

Se dibuja **densidad y no conteo** porque las clases tienen tamaños muy
distintos: con conteos la clase mayoritaria aplastaría cualquier gráfico y
parecería que no hay diferencia donde sí la hay.

### 5.5 Correlaciones y redundancias

**Matriz de correlaciones.** Mide si dos variables se mueven juntas. Un valor
cercano a 1 o a −1 significa que una se puede predecir casi perfectamente desde
la otra: están diciendo lo mismo dos veces.

**Pares redundantes.** Lista los pares que superan el umbral. En estos datos
aparecen tres pares con correlación **exactamente −1**, porque son identidades
aritméticas: `vidas + ev_muerte_previos = 3`, y equivalentes para píldoras y
comida. No es casualidad ni ruido: es que una columna cuenta lo que la otra
descuenta.

### 5.6 Qué separa las clases

Una fila por variable, ordenadas por **d de Cohen**: la diferencia entre la
media del grupo que murió y la del que no, dividida por la dispersión.

**Por qué dividir.** Una diferencia de 2 en puntuación y una de 2 en vidas no
son comparables: la puntuación llega a miles y las vidas van de 1 a 3. Al
estandarizar, las dos se vuelven comparables en la misma escala.

Cómo leerla, aproximadamente: por debajo de 0.2 el efecto es despreciable,
alrededor de 0.5 es moderado, por encima de 0.8 es grande. El signo dice la
dirección: negativo significa que el valor es **menor** en los estados que
terminaron en muerte.

La variable con más separación del conjunto es `bfs_min_no_vulnerable`, con
−1.285: cuanto más cerca está el fantasma amenazante, más probable es morir.

### 5.7 Categorías

Para cada variable categórica, la tasa de pérdida de vida por valor. Es la
forma de ver si una categoría concreta concentra el riesgo.

### 5.8 Señales de sesgo y ruido declarado

El diccionario avisa de que siete columnas de `game_metadata` son irrelevantes.
Esta sección lo **comprueba en lugar de creerlo**: mide su efecto y muestra que
va de 0.0028 a 0.0166, es decir, prácticamente nulo. Esas siete se descartan con
evidencia, no por lo que diga un documento.

---

## 6. Vista Entrenamiento

![Vista Entrenamiento](capturas/03-entrenamiento.png)

### 6.1 Las cuatro cifras de cabecera

| Cifra | Qué significa |
| --- | --- |
| Configuraciones | Cuántas combinaciones de modelo y parámetros se evaluaron: 21 |
| Semilla | El número que fija la aleatoriedad: 20262026. Con la misma semilla y los mismos datos, los resultados se repiten exactamente |
| Pliegues | En cuántas partes se dividió el entrenamiento para validar: 3 |
| Tiempo total de ajuste | Segundos que costó entrenar todo |

### 6.2 Registro de experimentos

Una fila por configuración evaluada.

| Columna | Qué significa |
| --- | --- |
| `etapa` | En cuál de las cuatro etapas se evaluó |
| `modelo` | Regresión logística, árbol de decisión o Random Forest |
| `configuracion` | Nombre corto de la combinación de parámetros |
| `parametros` | Los valores concretos usados |
| `variables` | Cuántas entradas recibió el modelo |
| `cv_f1` | F1 medio de la validación cruzada. **Es la cifra de comparación** |
| `cv_f1_desv` | Cuánto varió entre pliegues. Si dos modelos difieren menos que esto, la diferencia no es concluyente |
| `cv_roc_auc` | Qué tan bien ordena los estados por riesgo |
| `val_f1` | F1 sobre el conjunto de validación |
| `segundos` | Lo que tardó en ajustarse |

**Para qué sirve `cv_f1_desv`.** Es la columna que evita sacar conclusiones de
más. Si un modelo saca 0.7306 y otro 0.7247, pero la desviación entre pliegues
es de 0.009, esa diferencia de 0.006 está dentro del ruido: no se puede afirmar
que uno sea mejor.

### 6.3 Las cuatro etapas

Cada etapa añade una capa de trabajo sobre la anterior, con los mismos datos
repartidos de la misma forma, para poder atribuir la mejora a esa capa.

| Etapa | Qué añade |
| --- | --- |
| E1 | Preprocesamiento mínimo sobre los datos **sin limpiar** |
| E2 | La limpieza completa |
| E3 | La selección de variables |
| E4 | Las variables construidas (distancias, amenazas) y el ajuste de parámetros |

La tabla muestra el F1 de cada modelo en cada etapa. Léala de izquierda a
derecha: si los números suben, cada etapa aportó algo.

### 6.4 Entrenar y activar un modelo

Esta es la parte que el enunciado describe como «selección de modelo,
configuración, ejecución y progreso».

1. **Elija modelo y configuración.** Debajo se muestran los parámetros exactos
   y la semilla que se van a usar.
2. **Pulse Entrenar.** Ajusta la cadena completa sobre el conjunto de
   entrenamiento, con barra de progreso. Tarda entre unos segundos y un minuto
   según el modelo.
3. **Lea las métricas.** Son de **validación**; el conjunto de prueba queda
   reservado.
4. **Si quiere, pulse Guardar como modelo activo.** A partir de ese momento la
   vista Predicción usa ese modelo.

**El umbral se recalcula para el modelo que entrena.** No hereda el del
anterior, y eso importa: 0.53 es el punto de corte óptimo del Random Forest, y
la regresión logística tiene el suyo, 0.50. Aplicarle a un modelo el corte
calibrado para otro daría peores resultados sin motivo.

Es exactamente el mismo procedimiento que ejecuta `python ejecutar.py fase4`:
las dos rutas llaman a la misma función, así que el modelo guardado es idéntico
se genere desde donde se genere.

### 6.5 Qué pasa con los reportes al activar otro modelo

Los reportes de la vista Evaluación —métricas sobre prueba, matriz de
confusión, análisis de errores— se generaron para **un modelo concreto**. Si
activa otro desde aquí, esos reportes siguen describiendo al anterior.

La aplicación no se lo oculta: **la vista Evaluación muestra un aviso rojo**
mientras el modelo activo y el modelo de los reportes no coincidan, diciendo
cuál es cada uno.

Para que vuelvan a corresponderse tiene dos caminos:

- **Regenerar los reportes** con el modelo nuevo: `python ejecutar.py fase4`
  evalúa sobre prueba, reescribe las métricas, la matriz, los análisis de
  errores y el PDF.
- **Volver a activar el modelo anterior** desde esta misma vista.

**Por qué no se regeneran solos.** Regenerar implica evaluar sobre el conjunto
de prueba, y ese conjunto debe tocarse lo menos posible: existe para medir una
vez, no para consultarlo cada vez que alguien prueba una configuración.
Dejarlo como un paso explícito mantiene esa disciplina a la vista.

## 7. Vista Evaluación

![Vista Evaluación](capturas/04-evaluacion.png)

La cabecera identifica el modelo activo: familia, configuración, parámetros,
etapa, umbral y con cuántos estados se ajustó.

### 7.1 Las cinco métricas, y qué mide cada una

| Métrica | Qué responde | Cuidado |
| --- | --- | --- |
| **Exactitud** | De todas las predicciones, ¿qué porción acertó? | Engañosa con clases desbalanceadas |
| **Precisión** | De las veces que avisó de peligro, ¿cuántas acertó? | Baja = muchas alarmas en falso |
| **Sensibilidad** | De las muertes que ocurrieron, ¿cuántas anticipó? | Baja = se le escapan muertes |
| **F1** | Equilibrio entre las dos anteriores | La cifra de comparación principal |
| **ROC-AUC** | ¿Ordena bien los estados por riesgo? | 0.5 es azar, 1.0 es perfecto |

**Precisión y sensibilidad tiran en direcciones opuestas.** Avisar de todo da
sensibilidad perfecta y precisión pésima; avisar solo de lo segurísimo da lo
contrario. F1 resume ese equilibrio en un número.

### 7.2 La comparación con el clasificador base

La segunda fila de la tabla es un clasificador que **predice siempre «no
pierde»**, sin mirar nada.

| | Exactitud | F1 | ROC-AUC |
| --- | --- | --- | --- |
| Modelo | 0.8338 | 0.7602 | 0.9114 |
| Base mayoritaria | 0.6767 | 0.0000 | 0.5000 |

Mírelo con calma: la base saca **67.67% de exactitud sin aprender nada**,
simplemente porque dos de cada tres estados no terminan en muerte. Su F1 es 0 y
su ROC-AUC 0.5, que es lo que vale tirar una moneda.

Por eso la exactitud sola no dice nada en este problema, y por eso la
comparación se hace por F1 y ROC-AUC.

### 7.3 Matriz de confusión

Cruza lo que pasó de verdad contra lo que el modelo predijo.

| | Predicho: no pierde | Predicho: pierde |
| --- | --- | --- |
| **Real: no pierde** | 11,879 aciertos | 2,212 **falsos positivos** |
| **Real: pierde** | 1,248 **falsos negativos** | 5,485 aciertos |

**Un falso positivo** avisa de un riesgo que no se concretó: el jugador habría
sobrevivido. Cuesta una alarma de más.

**Un falso negativo** no avisa de una muerte que sí ocurrió. Es el error caro:
anticipar eso es el propósito del sistema.

Hay 0.564 falsos negativos por cada falso positivo, o sea que el modelo tiende
a **avisar de más**. En esta aplicación es la dirección menos mala.

### 7.4 Distribución de clases

Cuántas partidas, cuántos estados y qué tasa de positivos tiene cada conjunto.

Lo que hay que mirar: que **ninguna partida aparezca en dos conjuntos** y que
las tres tasas sean parecidas (0.3224, 0.3249, 0.3233). Si difirieran mucho, las
métricas de un conjunto no serían comparables con las de otro.

### 7.5 El umbral de decisión

![Umbral de decisión](capturas/05-evaluacion-umbral.png)

El modelo no devuelve una clase, devuelve una probabilidad. El **umbral** es el
corte que la convierte en clase.

Las tres curvas muestran qué pasa al moverlo: **suba el umbral** y el modelo se
vuelve más exigente, con lo que gana precisión y pierde sensibilidad; **bájelo**
y pasa lo contrario.

La línea de ROC-AUC es plana a propósito: no depende del umbral. El umbral no
mejora al modelo, solo decide dónde cortar.

El valor elegido es **0.53**, el que maximiza F1 sobre validación. Pero la curva
es plana en esa zona: 0.53 no es apreciablemente mejor que 0.50. Lo útil de la
gráfica es poder elegir otro punto si en su caso un falso negativo costara más
que un falso positivo.

### 7.6 Análisis de errores

![Análisis de errores](capturas/09-evaluacion-errores.png)

Dos tablas, por mapa y por estrategia.

| Columna | Qué significa |
| --- | --- |
| `estados` | Cuántos se evaluaron de ese grupo |
| `tasa_real` | Qué proporción terminó realmente en muerte |
| `sensibilidad` | Qué proporción de esas muertes anticipó |
| `precision` | De sus avisos en ese grupo, cuántos acertó |
| `tasa_de_error` | Proporción total de equivocaciones |

**Lo interesante está en comparar las dos primeras columnas numéricas.** M04 es
el mapa más letal (tasa real 0.3959) pero **no** es el más difícil de predecir.
El más difícil es M03, que es justamente el de menos muertes. Letalidad y
predictibilidad no son lo mismo.

Por estrategia, `recolector` es la más difícil y `evasivo` la más fácil: una
estrategia que persigue comida se mete en peligro por razones que no se leen en
la geometría del estado.

### 7.7 Exportación

Cada tabla tiene su botón de descarga en CSV, y el reporte completo está en PDF
al final de la vista.

---

## 8. Vista Predicción

Es el corazón de la aplicación. Se arma un estado del laberinto y se pide el
riesgo estimado.

![Laberinto interactivo](capturas/06-prediccion-laberinto.png)

### 8.1 Qué le está preguntando al modelo

Antes de los botones conviene tener clara la pregunta. Usted describe **un
instante** de una partida: dónde está cada personaje, cuánto queda de cada
recurso y cómo está configurada la partida. El modelo responde con qué
frecuencia estados parecidos a ese terminaron en al menos una pérdida de vida
**dentro de los diez turnos siguientes**.

No le pregunta qué debería hacer Pac-Man, ni qué pasará exactamente. Pregunta
cuán peligrosa es la situación.

### 8.2 Colocar los personajes

1. **Elija el mapa** (M01 a M05). Al cambiarlo el estado se reinicia con las
   posiciones iniciales de ese mapa, porque un estado de M01 no tiene sentido
   sobre el laberinto de M03.
2. **Elija qué colocar** con los botones de opción.
3. **Haga clic en una celda** para poner ahí el personaje elegido.

| Símbolo | Significado |
| --- | --- |
| Bloque azul | Pared. No se puede seleccionar |
| `·` | Pasillo con comida |
| `●` naranja | Píldora de poder |
| **P** naranja | Pac-Man |
| **B** roja | Blinky |
| **N** violeta | Pinky |
| **I** azul | Inky |
| **C** verde | Clyde |

Pase el cursor por una celda para ver sus coordenadas. Si dos personajes
comparten celda, el botón muestra las dos letras.

### 8.3 Qué significa cada campo, y por qué el modelo lo necesita

**Pac-Man**

| Campo | Qué es | Por qué importa |
| --- | --- | --- |
| Dirección | Hacia dónde se movió por última vez (N, S, O, E) | Condiciona hacia dónde puede seguir |
| Vidas | Las que le quedan, de 1 a 3 | Una partida con una sola vida suele ir peor: refleja que ya se ha muerto antes |

**Poder**

| Campo | Qué es | Por qué importa |
| --- | --- | --- |
| Turnos de poder restantes | Cuánto dura todavía el efecto de la píldora, de 0 a 13 | Mientras dura, los fantasmas no son una amenaza sino una oportunidad |

*Poder activo* no se pregunta: se deriva de ese número. En los datos observados
las dos cosas siempre van juntas, así que pedirlas por separado solo permitiría
construir un estado contradictorio.

**Fantasmas** — una columna por cada uno

| Campo | Qué es | Por qué importa |
| --- | --- | --- |
| Posición | Dónde está, puesta con clic en el tablero | Es de donde salen las distancias |
| Dirección | Su último movimiento | Afecta a por dónde puede venir |
| Vulnerable | Si Pac-Man puede comérselo | **Cambia el signo de la amenaza.** Un fantasma vulnerable a una celda no es peligro |

**Recursos y partida**

| Campo | Qué es | Rango |
| --- | --- | --- |
| Turno observado | Cuántas transiciones lleva la partida | 0 a 179 |
| Puntuación | Acumulada hasta ahora | Entero |
| Comida restante | Puntos de comida en el mapa | 0 hasta el total del mapa (83 en M01) |
| Distancia a la comida | Pasos reales hasta la más cercana | −1 si no queda ninguna |
| Píldoras restantes | Píldoras de poder disponibles | 0 a 4 |
| Distancia a la píldora | Pasos reales hasta la más cercana | −1 si no quedan |
| Estrategia | Política de movimiento de Pac-Man | `aleatorio`, `recolector`, `evasivo`, `hibrido` |
| Prob. de movimiento del fantasma | Cuán a menudo se mueve cada fantasma | 0.5, 0.7, 0.9 |
| Agresividad | Cuánto persiguen los fantasmas en vez de moverse al azar | 0.55, 0.75, 0.95 |
| Fantasmas comidos antes de t | Acumulado de la partida | Entero |
| Turnos desde la última muerte | Cuántos pasaron desde la última | −1 si todavía no ha muerto |

**Sobre el −1.** No es un error ni un valor faltante: significa «no aplica». En
`dist_comida` y `dist_pildora` quiere decir que no queda ese recurso; en
`ev_turnos_desde_muerte`, que todavía no ha habido ninguna muerte. El modelo lo
trata como la información que es.

### 8.4 Lo que se calcula solo

![Calculadas del laberinto](capturas/07-prediccion-resultado.png)

Cuatro valores no se preguntan porque el estado ya los determina:

| Valor | De dónde sale |
| --- | --- |
| `movimientos_validos` | Celdas transitables junto a Pac-Man, de 1 a 4 |
| `dist_min_registrada` | Pasos reales hasta el fantasma más cercano |
| `fantasmas_cercanos` | Cuántos están a cuatro pasos o menos |
| `poder_activo` | Si quedan turnos de poder |

Pedirlos permitiría escribir un número que contradijera las posiciones recién
colocadas, y esa incoherencia es justo lo que hay que evitar. Fíjese en que
cambian solos al mover un personaje.

### 8.5 Pedir la predicción y leer el resultado

Pulse **Predecir**. Obtendrá cuatro cosas:

| Qué muestra | Cómo leerlo |
| --- | --- |
| **Clase predicha** | «Pierde vida (1)» o «No pierde (0)» |
| **Probabilidad** | Riesgo estimado para ese estado |
| **Umbral utilizado** | El corte: por encima se declara clase 1 |
| **Modelo activo** | Qué modelo respondió y con qué configuración |

La clase sale de comparar la probabilidad con el umbral, que es 0.53. Una
probabilidad de 31% da «No pierde»; una de 70%, «Pierde vida».

**La probabilidad no es un pronóstico.** Un 70% no significa que Pac-Man vaya a
morir: significa que, en los datos observados, siete de cada diez situaciones
parecidas terminaron en muerte dentro de los diez turnos siguientes. Las otras
tres sobrevivieron.

### 8.6 Cuatro ejemplos que puede reproducir

Todos en **M01**, partiendo del estado inicial que ofrece la vista. Las cifras
son las que devuelve la aplicación.

**A · Inicio de partida.** Nada que tocar: Pac-Man en (1,1), los fantasmas en
sus esquinas, tres vidas, turno 0.

> Fantasma más cercano a **14 pasos**, ninguno cerca → **1.6%**, No pierde.

**B · Una amenaza a dos pasos.** Ponga Blinky en **(1,3)**, el turno en 45 y las
vidas en 2.

> Fantasma más cercano a **2 pasos**, uno cerca → **69.5%**, Pierde vida.

Un solo cambio de posición lleva el riesgo de 1.6% a casi 70%. Eso es lo que el
modelo aprendió: la proximidad manda.

**C · Dos amenazas y una sola vida.** Desde B, mueva Blinky a **(1,2)**, ponga
Pinky en **(1,3)** y baje las vidas a 1.

> Fantasma más cercano a **1 paso**, dos cerca → **74.9%**, Pierde vida.

**D · El mismo estado, pero con poder.** Desde C, ponga los turnos de poder en 9
y marque *Vulnerable* en Blinky y en Pinky.

> Mismas posiciones, misma distancia de 1 paso → **31.3%**, No pierde.

Este es el ejemplo más instructivo. **Las posiciones no cambiaron**: los dos
fantasmas siguen encima. Lo único distinto es que ahora son comestibles, y el
riesgo cae de 74.9% a 31.3%. El modelo no mide cercanía, mide amenaza.

### 8.7 Cinco estados que la aplicación rechaza

![Estado inválido](capturas/08-prediccion-invalido.png)

Cuando el estado no es válido, la aplicación lo explica y **no calcula ninguna
predicción**: desaparece incluso el botón *Predecir*. Estos cinco son
reproducibles.

**E · Pac-Man sobre una pared.** No se puede hacer con clic, porque las paredes
están deshabilitadas.

> «Pac-Man está sobre una pared en (0, 0). Debe colocarse en una celda
> transitable.»

**F · Poder activo sin fantasmas vulnerables.** Ponga 6 turnos de poder y no
marque ninguna casilla.

> «El poder está activo pero ningún fantasma está vulnerable. En los datos
> observados esas dos cosas siempre van juntas.»

**G · Cero vidas.** El campo no lo permite: su mínimo es 1.

> «**vidas**: «0» está fuera del dominio declarado (desde 1 hasta 3).»

Tiene sentido: con cero vidas la partida terminó, y no hay siguientes diez
turnos sobre los que predecir.

**H · Centinela contradictorio.** Ponga la distancia a la píldora en −1 dejando
4 píldoras restantes.

> «dist_pildora es -1 («no quedan píldoras») pero pildoras_restantes es 4.»

**I · Más comida que la del mapa.** Ponga 200 de comida restante en M01.

> «comida_restante es 200 y el mapa tiene 83 piezas en total.»

**Por qué se rechazan en vez de predecir igual.** Un estado imposible no se
parece a nada que el modelo haya visto, así que cualquier número que devolviera
sería inventado. Es más útil decir qué está mal.

### 8.8 Advertencias, que no son errores

A veces aparece un aviso **amarillo** en lugar de uno rojo. Esos no impiden
predecir: señalan combinaciones que el modelo no vio durante el entrenamiento,
así que la estimación es menos confiable, pero el estado no es imposible.

Un ejemplo: poner la comida restante en 0. Ninguna partida simulada llegó a
limpiar el mapa, de modo que el modelo nunca vio ese caso. Puede predecir, pero
conviene saberlo.

---

## 9. Exportaciones

Desde la vista Evaluación puede descargar en CSV las métricas, la matriz de
confusión, el barrido de umbral, la comparación de etapas y los dos análisis de
errores; y el reporte de evaluación completo en PDF. Desde la vista
Entrenamiento, el registro completo de experimentos.

Todos esos archivos también quedan escritos en `reportes/` y `experimentos/` al
ejecutar las fases.

---

## 10. Problemas frecuentes

**"No hay modelo entrenado en artefactos/…"** en la vista Predicción o
Evaluación. Falta ejecutar `python ejecutar.py fase4`. Y si esa falla pidiendo
el registro de experimentos, falta antes la fase 3.

**"Todavía no hay registro de experimentos"** en Entrenamiento. Ejecute la fase
3. Mientras tanto puede entrenar una configuración suelta desde la propia vista.

**La vista Datos no encuentra los archivos.** Compruebe que los seis están en
`data/raw/` con sus nombres exactos, o use la opción "Subir archivos".

**La aplicación va lenta al cambiar de vista la primera vez.** La carga y la
integración se calculan una vez y quedan en memoria; los cambios siguientes son
inmediatos.

---

## 11. Qué no hace esta aplicación

Vale la pena dejarlo escrito para evitar malentendidos:

- **No simula partidas** ni mueve personajes. No hay animación ni movimiento
  autónomo; el enunciado aclara que no se requieren.
- **No predice el futuro.** Devuelve una frecuencia observada en datos
  simulados.
- **No describe a jugadores humanos** ni al videojuego comercial. Los datos
  provienen de estrategias simuladas por el curso.
- **No reentrena desde el navegador** el recorrido completo de experimentos: eso
  se hace con `python ejecutar.py fase3`.
