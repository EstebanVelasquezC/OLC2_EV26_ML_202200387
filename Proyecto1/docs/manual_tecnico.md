# Manual técnico — GhostPredict

Esteban Velásquez — Carné 202200387
Organización de Lenguajes y Compiladores 2 · Proyecto 1 · Escuela de Vacaciones diciembre 2026

Este documento explica **por qué** se tomó cada decisión técnica, no solo qué se
hizo. Las cifras que aparecen se obtienen ejecutando `python ejecutar.py fase1`
sobre el paquete de desarrollo y se reproducen idénticas en cada corrida.

---

## 1. El problema

Clasificación binaria supervisada. Dado el estado observado de una partida en el
turno `t`, estimar si Pac-Man perderá al menos una vida entre `t+1` y `t+10`.

| Concepto | Definición |
| --- | --- |
| Unidad de predicción | Un estado, identificado por `(partida_id, turno)` |
| Variable objetivo | `pierde_vida`, provista en los datos; no se modifica ni se deriva |
| Ventana | Diez transiciones posteriores al instante observado |
| Alcance | No se programa el videojuego, ni un simulador, ni un agente autónomo |

La etiqueta mira **hacia adelante**. Esa dirección temporal es la que define qué
información puede usarse como entrada y cuál constituye fuga, y es el criterio
que atraviesa todo el diseño.

---

## 2. Estado de avance

| Criterio de la rúbrica | Pts | Estado |
| --- | --- | --- |
| Integración de fuentes | 4 | Completo |
| Limpieza y validación | 6 | Completo: detección, tratamiento justificado y reporte antes/después |
| EDA | 4 | Completo: estadísticas y calidad por fuente, gráficas e interpretación en la vista Exploración |
| Selección de características | 4 | Completo: criterio, evidencia cuantitativa y comparación con y sin selección (E2 contra E3) |
| Ingeniería de características | 5 | Completo: Manhattan y BFS comparados, seis variables nuevas, consistencia verificada |
| Entrenamiento de modelos | 5 | Completo: tres clasificadores, 21 configuraciones registradas con semilla y tiempo |
| Evaluación e hiperparámetros | 6 | Completo: cinco métricas, matriz de confusión, umbral justificado en validación, cuatro etapas y análisis de errores por mapa y estrategia |
| Generalización y fuga | 4 | Completo: particiones agrupadas, transformaciones sin fuga verificadas, exclusión de datos futuros y prueba interna sin reajuste |
| Interfaz gráfica | 4 | Completo: las cinco vistas mínimas operativas, con laberinto interactivo y validación que impide predecir estados inválidos |
| Persistencia y documentación | 3 | Completo: modelo persistido, exportación CSV y PDF, README, este manual y el manual de usuario con capturas |

Las secciones 3 a 8 documentan lo construido y cómo se verificó. La sección 9
recoge la consecuencia metodológica de la variable objetivo, y la 10, lo único
que queda fuera de la rúbrica.

---

## 3. Arquitectura y reproducibilidad

### 3.1 Separación de responsabilidades

```
src/esquema.py        El diccionario de datos traducido a dominios verificables
src/carga.py          Carga masiva con validación estructural y huellas SHA-256
src/auditoria.py      Medición: nulos, duplicados, dominios, integridad, coordenadas
src/integracion.py    Deduplicación, formato ancho, agregación de eventos, unión
src/reportes.py       Reportes en Markdown y CSV
app/                  Interfaz Streamlit
ejecutar.py           Punto de entrada por línea de comandos
```

`src/esquema.py` es la única fuente de verdad sobre qué columnas se esperan y qué
dominio debe cumplir cada una. Se mantiene aparte de la carga y de la auditoría
para que ambas comparen contra la misma definición: si el diccionario cambiara,
se edita un solo archivo y nada queda desincronizado.

### 3.2 La interfaz no reimplementa nada

Las vistas importan los mismos módulos de `src/` que usa `ejecutar.py`. Si la
interfaz tuviera su propia implementación podría mostrar cifras distintas a las
del reporte entregado, y no habría forma de saber cuál es la correcta.
Compartiendo el código, una discrepancia es imposible por construcción.

Es el mismo principio que la rúbrica exige entre entrenamiento e inferencia
(consistencia en inferencia, 1 punto), aplicado desde el inicio.

### 3.3 Reproducibilidad

- `config/config.yaml` concentra semilla, rutas, proporciones de partición y
  pliegues de validación cruzada. Ningún parámetro reproducible vive incrustado
  en el código.
- `requirements.txt` fija las versiones **efectivamente probadas**, no las
  supuestas. Fijar una versión sin probarla es la causa más común de que un
  proyecto no arranque en otra máquina.
- Las diez dependencias son libres y de uso local. No hay llamadas de red, ni
  APIs externas de IA, ni servicios de pago, ni modelos preentrenados.

---

## 4. Integración de fuentes

### 4.1 Carga y validación estructural

El paquete son cinco CSV en UTF-8 y un JSON de laberintos. La carga valida que
las columnas coincidan con el diccionario en nombre y orden, que los cinco mapas
midan 15 × 13 con solo caracteres `#` y `.`, que cada uno declare cuatro píldoras
y las cuatro posiciones iniciales de fantasma.

**Decisión: todo CSV se lee con `dtype=str`.**

Si se deja inferir el tipo, `prob_mov_fantasma = "0.50"` se convierte en `0.5` y
se pierde la representación original, y una columna con `"6 bloques"` mezclada
entre enteros queda como `object` con coerción silenciosa en el resto. Leer como
texto mantiene el estado original observable y separa la medición de la
corrección. El "antes" del reporte antes/después que exige la rúbrica debe ser
medible, y si la carga ya transformó los datos, ese "antes" dejó de existir.

**Decisión: un archivo defectuoso no interrumpe la carga.**

Cada problema se acumula en una lista `ProblemaCarga` y se reporta; la aplicación
sigue con las fuentes que sí cargaron. Solo se descarta una fuente completa si le
falta parte de su clave lógica, porque sin clave no hay trazabilidad ni
integración posible. El enunciado pide validar la estructura y *reportar* los
errores de carga, no abortar ante el primero.

**Resultado: cero problemas estructurales.** Es un hallazgo útil, no un
no-resultado: significa que todos los defectos del paquete están en el contenido,
y justifica que la auditoría se concentre en dominios y cardinalidades.

### 4.2 Conservación de los datos de entrada

`data/raw/` contiene la copia sin modificaciones, en solo lectura, con el
SHA-256 de cada archivo registrado en la bitácora y recalculado en cada corrida.
Si un byte cambiara, el hash no coincidiría.

| Archivo | SHA-256 |
| --- | --- |
| `games.csv` | `db3cfcecccbe2a32e0dc26d498c9dcd04bf60b706dfd52001d46d5b8dd887076` |
| `pacman_states.csv` | `a0f27d10978937c211ec643692a11834d3d31c6c7afd184e7c2684fb2915409d` |
| `ghost_states.csv` | `2783f945a79b1825275235dd23fa884af1eef70b6880e4c59d76b2049649ad79` |
| `game_events.csv` | `7e525fe816c1d5edea184a2ba66b8ef4e4a6c275ac825c63ce47cac665e37d1f` |
| `game_metadata.csv` | `d19db13d2da7190629ca970969b3e9617c3db31372df004a8d137edc2de750a5` |
| `maze_layouts.json` | `ff620729a4926575b2c88f53b629fb36d7c24ebac1bfb828ccd6cec9ca83b5f5` |

### 4.3 Deduplicación: duplicado exacto frente a colisión de clave

La auditoría mide **dos cosas distintas por separado**: filas completamente
repetidas y claves lógicas repetidas con valores diferentes.

Son problemas que exigen decisiones diferentes. El primero se elimina sin perder
información y sin elegir nada. El segundo obliga a decidir qué registro
sobrevive, y esa elección habría que justificarla.

| Fuente | Clave lógica | Filas | Duplicados exactos | Tras deduplicar | Colisiones |
| --- | --- | --- | --- | --- | --- |
| games | `partida_id` | 1,575 | 45 | 1,530 | 0 |
| pacman_states | `partida_id + turno` | 142,381 | 4,147 | 138,234 | 0 |
| ghost_states | `partida_id + turno + fantasma` | 569,524 | 16,588 | 552,936 | 0 |
| game_events | `partida_id + evento_id` | 40,393 | 1,176 | 39,217 | 0 |
| game_metadata | `partida_id` | 1,575 | 45 | 1,530 | 0 |

**Cero colisiones de clave en las cinco fuentes.** Todos los duplicados son
copias idénticas, de modo que la deduplicación no exigió ningún criterio
discutible.

Las cifras tras deduplicar coinciden exactamente con las 1,530 partidas y los
138,234 estados que declara el enunciado, y `ghost_states` queda en
552,936 = 138,234 × 4. Ese calce confirma que los duplicados **son** la
alteración inyectada y no datos legítimos.

### 4.4 Los cuatro fantasmas: formato ancho, no unión larga

`ghost_states` trae cuatro filas por estado, una por fantasma. Un `merge` directo
convertiría 138,234 observaciones en 552,936, contando cada estado cuatro veces:
es el producto cartesiano contra el que advierte el enunciado.

Se pivotea a formato ancho, una columna por fantasma y atributo
(`blinky_x`, `blinky_y`, `blinky_dir`, `blinky_estado`, y así con los cuatro).
Si una identidad faltara en algún estado, su columna queda nula y el imputador la
trata; no se inventa una posición.

Una prueba compara 300 filas originales contra el pivote, porque un pivote mal
hecho puede reasignar valores entre fantasmas sin que el conteo de filas lo
delate.

**Identidades de fantasma.** El enunciado pide normalizarlas antes de combinar.
La columna `fantasma` está declarada con dominio categórico
`{Blinky, Pinky, Inky, Clyde}` y la auditoría reporta **0 violaciones**: llegan en
forma canónica. No se aplica transformación porque no hace falta. Queda
registrado porque es un resultado medido, no un paso olvidado, y porque en la
misma fuente `direccion_fantasma` y `estado_fantasma` **sí** están corrompidas.

### 4.5 Eventos: agregación acumulativa hasta `t`

`game_events` tiene de cero a varios eventos por turno. Un `merge` directo
volvería a multiplicar filas. En su lugar se cuenta cuántos eventos de cada tipo
ocurrieron hasta `t` inclusive y se adjunta un solo número por estado.

Variables derivadas: `ev_comida_previos`, `ev_poder_previos`,
`ev_fantasma_comido_previos`, `ev_muerte_previos`, `ev_victoria_previos` y
`ev_turnos_desde_muerte`.

La justificación de por qué esto no es fuga está en la sección 6.

### 4.6 Única conversión de tipo

`partida_id`, `turno` y `evento_id` pasan a entero. La auditoría confirma 0 nulos
y 0 violaciones en las tres, y la clave debe ser comparable y ordenable para unir
y para acumular eventos por turno. Todo lo demás permanece como texto:
convertirlo exigiría decidir antes qué hacer con los valores alterados, y esa
decisión corresponde a la limpieza. La conversión verifica que no se pierda ni un
valor y lanza excepción si ocurriera.

### 4.7 Columnas redundantes y resultado

`mapa_id` aparece en `games` y en `pacman_states`. Coinciden en los 138,234
estados, así que se conserva el de la espina dorsal y se descarta la copia. La
verificación se repite dentro de `integrar()` y **lanza excepción** si alguna vez
dejara de cumplirse: descartar una columna a ciegas sería perder información sin
saberlo.

**Resultado de la integración:** 138,234 filas × 51 columnas, clave
`(partida_id, turno)` única. Entrada igual a salida, cero estados descartados.

Las cuatro uniones se realizan con indicador para distinguir "la clave no tuvo
correspondencia" de "la correspondencia existe pero el valor es nulo", que son
problemas distintos. **Cero uniones sin correspondencia** en las cuatro.

En esta etapa no se descarta ningún estado por calidad: descartar exige un
criterio de limpieza, y ese criterio pertenece a la fase siguiente.

### 4.8 Integridad referencial

Cada relación se audita en ambos sentidos. Trece indicadores, **todos en cero**:

- Huérfanos y padres sin registros entre `games` y las cuatro fuentes
  dependientes: 0 en los ocho casos.
- Estados sin fantasmas y fantasmas sin estado: 0. Los 138,234 estados tienen
  exactamente cuatro.
- Discrepancias de `mapa_id` entre fuentes: 0.
- Eventos posteriores al cierre declarado de la partida: 0.

---

## 5. Limpieza y validación: detección

La detección se documenta en 5.1–5.5; el tratamiento, en 5.6.

### 5.1 Metodología

`src/esquema.py` declara el dominio esperado de cada columna: conjunto de
categorías válidas, rango entero, conjunto numérico cerrado o rango decimal. El
validador devuelve una máscara de violaciones por columna.

Los nulos se excluyen del cálculo de violaciones y se cuentan aparte. Mezclarlos
escondería cuántos valores presentes son inválidos, y cada caso exige una
decisión distinta: el ausente se imputa o se descarta; del imposible hay que
determinar primero si es recuperable.

### 5.2 Hallazgos: 25 columnas afectadas, cuatro patrones

**Patrón 1 — Sufijo de texto en columna numérica.** `tiempo_poder` (`"5 turnos"`,
2,848 casos), `dist_pildora` (`"6 bloques"`, 1,717), `dist_min_registrada`
(2,145), `valor` en eventos (`"10 pts"`, 407). El dato es recuperable: se extrae
el entero.

**Patrón 2 — Categoría con mayúsculas y espacios.** `direccion` (`" e "`, 5,694),
`direccion_fantasma` (`" n"`, 19,944), `estrategia` (`" EVASIVO "`, 63), `actor`
(`" CLYDE "`, 818), `tema_visual` (`" NEON"`, 47). Normalizable con recorte y
minúsculas.

**Patrón 3 — Valor centinela imposible, uno solo por columna.**
`pacman_x = 999` (1,273), `vidas = -5` (1,697), `comida_restante = -15` (1,701),
`movimientos_validos = 8` (1,703), `ghost_y = -3` (5,157),
`prob_mov_fantasma = 1.5` (31), `volumen = 180` (31).

Que cada columna tenga **exactamente un** valor imposible sugiere corrupción
inyectada de forma sistemática, lo que hace fiable detectarla por regla de
dominio.

**Patrón 4 — Booleano textual y errores de escritura.** `poder_activo` con
`"Sí"` y `"No"` junto a `0`/`1` (5,692). `estado_fantasma` con `nomral` y
`vulnreable`, además de `NORMAL` y `VULNERABLE` (19,921).

**Nulos.** `ghost_x` 6,846 · `dist_comida` 4,977 · `pildoras_restantes` 3,547 ·
`fantasmas_cercanos` 2,855 · `pacman_y` 1,706 · `resolucion` 62 ·
`agresividad` 40.

### 5.3 El centinela `-1` no es un error

En `dist_comida` y `dist_pildora`, `-1` significa que no queda comida o no quedan
píldoras. Es un hecho real del juego, no un dato ausente. Imputarlo inventaría
una distancia a una comida que no existe.

El validador lo admite explícitamente como centinela. Dos pruebas lo fijan,
incluida la que verifica que `"-1 bloques"` **sí** es violación: ahí el valor es
correcto pero el formato impide leerlo, y hay que parsearlo antes de poder
tratarlo como centinela.

### 5.4 Coordenadas validadas contra el mapa

Se verifica el rango numérico y, por separado, que la celda sea transitable en el
mapa correspondiente. Una coordenada dentro de 0–14 puede caer sobre una pared, y
el rango no lo detecta.

| Indicador | Pac-Man | Fantasmas |
| --- | --- | --- |
| Coordenada nula | 1,658 | 6,635 |
| Fuera de rango | 1,228 | 4,915 |
| Sobre pared | 0 | 0 |

La corrupción de coordenadas es siempre por valor centinela fuera de rango, nunca
por reubicación a una pared. La validación contra el mapa no aporta detecciones
nuevas en este paquete, pero queda implementada porque el enunciado la exige y
porque la vista de predicción la necesita para rechazar estados inválidos.

### 5.5 `game_metadata` es ruido declarado

Tema visual, volumen, resolución, control, código de sesión, `ruido_aleatorio` e
idioma. El diccionario establece que no afectan las transiciones del juego.

Se integran de todos modos. La rúbrica pide descartar variables con **evidencia
cuantitativa**, no por intuición: que el enunciado lo afirme no es una medición
propia. Integrándolos se los puede mostrar en el EDA y comparar el modelo con y
sin ellos, que es la evidencia exigida.

### 5.6 Tratamiento

El módulo `src/limpieza.py` corrige lo corregible y marca como faltante lo que
no. La frontera de qué entra aquí es la decisión central de la etapa.

**Aquí vive solo lo determinista.** Normalizar categorías, corregir erratas,
extraer el número de `"5 turnos"`, traducir `"Sí"` a `1`, marcar imposibles como
faltantes, separar el centinela. Ninguna de estas operaciones ajusta un
parámetro a partir de los datos: el resultado de limpiar una fila no depende de
las demás. Esa propiedad es la que permite aplicar la limpieza sobre el conjunto
completo **antes** de particionar sin cometer fuga.

**La imputación, el escalado y la codificación no están aquí.** Van dentro del
`Pipeline` de scikit-learn, que se ajusta solo con el conjunto de entrenamiento
en cada pliegue. Imputar en esta etapa usaría la mediana del conjunto entero
—validación y prueba incluidas— y es la fuga más común y más difícil de ver.

`test_la_limpieza_no_ajusta_parametros_a_los_datos` verifica la propiedad:
limpia una muestra de 3,000 filas por separado y comprueba que da exactamente el
mismo resultado que limpiar el total.

| Operación | Valores |
| --- | --- |
| Categorías normalizadas | 53,678 |
| Números recuperados de formatos mixtos | 6,495 |
| Booleanos textuales traducidos | 5,529 |
| Centinelas separados en bandera | 499 |
| Imposibles marcados como faltantes | 16,932 |
| **Violaciones de dominio** | **82,634 → 0** |
| Filas descartadas | 0 |

**Los imposibles se marcan como faltantes, no se descarta la fila.** Un estado
con `vidas = -5` tiene correctas las otras cincuenta columnas, y el imputador
hace falta igual para los 27,824 nulos legítimos del paquete.

**Las categorías se normalizan contra el dominio declarado**, con comparación
insensible a mayúsculas, y se reemplazan por la forma canónica del diccionario.
La alternativa —decidir columna por columna si va en minúsculas o mayúsculas— se
equivoca: `estrategia` es minúscula pero `direccion` es mayúscula. Las erratas se
corrigen antes de comparar; si no, caerían como categoría inválida y se perdería
un dato recuperable.

**No se confunde un extremo válido con un error.** Solo se marca lo que cae
fuera del dominio declarado. Las columnas sin máximo (`dist_min_registrada`,
`puntuacion`) conservan sus valores altos. Un umbral estadístico propio habría
borrado datos legítimos y además habría introducido un parámetro ajustado a los
datos.

**El centinela, en detalle.** `dist_pildora` trae 499 valores `-1`: 493 como
número y 6 como `"-1 bloques"`, que se habrían perdido si el parseo del sufijo no
corriera antes. De los 499, los 485 con `pildoras_restantes` conocido valen todos
0, y hay cero casos contrarios; en los 14 restantes el centinela **recupera**
información que el nulo escondía. Es la evidencia de que `-1` no es ruido sino un
hecho verificable contra otra columna.

`dist_comida`, en cambio, **no tiene ni un `-1`**, y `comida_restante == 0` no
ocurre en ninguna de las 1,530 partidas: ninguna llega a limpiar el mapa. No se
crea la bandera `sin_comida` porque sería constante en cero y solo agregaría
ruido a la selección de características. El centinela sigue declarado por si el
conjunto privado sí lo trae.

---

## 5B. Análisis exploratorio

Calculado **solo sobre entrenamiento**, como exige el enunciado para el EDA que
guía decisiones del modelo. Mirar validación o prueba para decidir qué variables
conservar contaminaría esa decisión con datos que después se usan para medir.
Se entrega como la vista Exploración, con todo calculado en vivo.

### 5B.1 Tres identidades algebraicas

La matriz de correlaciones mostró tres pares con |r| ≥ 0.999. No eran
correlaciones altas: son igualdades que se cumplen en los 138,234 estados sin
una sola excepción.

| Identidad | Total | Incumplimientos |
| --- | --- | --- |
| `vidas + ev_muerte_previos` | 3 (vidas iniciales) | 0 |
| `pildoras_restantes + ev_poder_previos` | 4 (píldoras del mapa) | 0 |
| `comida_restante + ev_comida_previos` | comida inicial del mapa | 0 |

Tiene dos consecuencias. **Redundancia:** tres de las seis variables de historia
construidas en la integración son el complemento aritmético de una columna de
estado; conservar ambos lados infla la dimensionalidad sin ganancia, y cuál se
descarta se decide en la selección. **Recuperación exacta:** un faltante se
calcula en lugar de estimarse. Se recuperaron 6,771 valores y las tres columnas
quedaron sin un solo nulo.

No es fuga: el total de cada identidad sale del propio estado
(`vidas_iniciales`) o de `maze_layouts.json`, nunca de una estadística del
conjunto. La comida inicial se deriva con `celdas transitables − 4 píldoras − 5
posiciones iniciales`, fórmula que reproduce exactamente los totales observados
en los cinco mapas (83, 81, 81, 82, 82).

### 5B.2 Dificultad por mapa y por estrategia

| Mapa | Partidas | Tasa positiva | | Estrategia | Partidas | Tasa positiva |
| --- | --- | --- | --- | --- | --- | --- |
| M04 | 216 | 0.4075 | | recolector | 271 | 0.3791 |
| M01 | 214 | 0.3239 | | aleatorio | 262 | 0.3684 |
| M02 | 212 | 0.3063 | | evasivo | 277 | 0.3001 |
| M05 | 217 | 0.2980 | | hibrido | 260 | 0.2661 |
| M03 | 211 | 0.2976 | | | | |

Ambos rangos rondan 0.11. La lectura de la estrategia es directa: `recolector`
persigue comida ignorando fantasmas y muere mucho más que `hibrido`, que
equilibra. Es información útil para el modelo y también un sesgo a vigilar: si
la partición dejara los grupos mal repartidos, la métrica se desplazaría sin que
el modelo hubiera cambiado.

### 5B.3 Qué separa las clases

Diferencia de medias estandarizada (d de Cohen), que se usa en lugar de la
diferencia simple porque las variables están en unidades distintas.

| Variable | d de Cohen |
| --- | --- |
| `dist_min_registrada` | −1.177 |
| `fantasmas_cercanos` | +0.901 |
| `inky_y` | −0.895 |
| `tiempo_poder` | −0.543 |

Coherente con el problema: lo que anticipa la muerte es tener un fantasma cerca
y no tener poder activo.

### 5B.4 El ruido declarado, medido

El efecto de las siete columnas de `game_metadata` va de 0.0028 a 0.0166, frente
a 1.177 de la mejor variable. Esa es la evidencia cuantitativa para descartarlas,
en lugar de hacerlo porque el diccionario lo afirma.

`ev_victoria_previos` resultó constante en cero: una victoria termina la partida,
así que ningún estado etiquetado la tiene.

---

## 5C. Ingeniería de características

### 5C.1 El transformador no tiene estado ajustado

`ConstructorCaracteristicas` es un transformador de scikit-learn cuyo `fit` no
aprende nada: todo sale del estado observado y de `maze_layouts.json`. Eso
resuelve de raíz el último punto de B.2 —reutilizar exactamente la misma
transformación en entrenamiento e inferencia—, porque no hay estado que pueda
diferir entre un momento y otro.

Incluso el umbral de `amenazas_cercanas` sale de la mecánica y no de los datos:
la ventana de la etiqueta son diez turnos y un fantasma avanza como mucho una
celda por turno, así que a tres celdas alcanza a Pac-Man con holgura.

`test_una_fila_sola_da_el_mismo_resultado_que_el_lote` transforma 40 estados de
uno en uno —como hará la interfaz al predecir— y comprueba que coincide con el
lote completo.

### 5C.2 Manhattan frente a BFS

| Objetivo | d Manhattan | d BFS | Gana |
| --- | --- | --- | --- |
| blinky | −0.635 | −0.681 | BFS |
| pinky | −0.456 | −0.466 | BFS |
| inky | −0.961 | −1.022 | BFS |
| clyde | −0.751 | −0.775 | BFS |
| mínimo | −1.076 | −1.171 | BFS |

Respetar las paredes aporta en las cinco comparaciones. La ventaja no es enorme
porque en el 60% de los estados ambas coinciden —la brecha es cero cuando no hay
pared de por medio—, pero donde la hay llega a 20 celdas.

La brecha resultó informativa por sí misma: `brecha_bfs_manhattan` tiene
d = −0.717. Cuanto más obliga a rodear el laberinto, menos probable es morir.

### 5C.3 Las seis variables nuevas

| Variable | d de Cohen | Veredicto |
| --- | --- | --- |
| `bfs_min_no_vulnerable` | −1.285 | La mejor variable del dataset |
| `amenazas_cercanas` | +0.838 | Fuerte |
| `brecha_bfs_manhattan` | −0.717 | Moderada |
| `sin_amenaza` | −0.481 | Moderada |
| `prop_comida_restante` | −0.146 | Débil |
| `vecinos_transitables` | −0.040 | Prácticamente nula |

`bfs_min_no_vulnerable` supera a `dist_min_registrada` (1.177), que es la
variable que el propio simulador expone, porque esta última no distingue
vulnerabilidad y un fantasma vulnerable cerca no es amenaza sino oportunidad.

`vecinos_transitables` es una de las que sugiere el enunciado y resultó inútil,
porque el laberinto es casi todo pasillo: la media es 2.01 y apenas varía. Queda
construida y reportada: un resultado negativo también es evidencia.

### 5C.4 Representación de lo ausente

- Coordenada faltante → distancia nula. No se inventa una posición.
- Ningún fantasma no vulnerable localizado → bandera `sin_amenaza` más distancia
  nula.
- Celda sin camino o fuera del laberinto → nulo.

No se usa un número grande porque poner 999 afirmaría que hay una amenaza muy
lejos, cuando lo cierto es que no se sabe de ninguna. La bandera separa las dos
cosas: "no hay amenaza" es un hecho, "no sé dónde está" es ausencia de
información. Es la misma pareja usada con el centinela `-1`.

---

## 5D. Selección de características

### 5D.1 El ruido declarado como grupo de control

Los umbrales no se eligen a dedo: son el máximo que alcanza cada medida entre
las siete columnas que el diccionario declara irrelevantes. Una variable se
conserva si supera a ese ruido conocido en al menos una de las tres medidas
—información mutua, importancia de Random Forest y tamaño de efecto— y se
descarta solo si falla en las tres.

**Por qué hacen falta las tres.** La primera versión usaba solo información
mutua y descartó `tiempo_poder`, que tiene un efecto de 0.543. La causa:

| Columna de ruido | Valores distintos | Info. mutua | Efecto real |
| --- | --- | --- | --- |
| `codigo_sesion` | 1,068 | 0.0392 | 0.012 |
| `ruido_aleatorio` | 1,070 | 0.0396 | 0.014 |
| `volumen` | 101 | 0.0040 | 0.003 |

Es el sesgo al alza del estimador de información mutua con variables continuas
de alta cardinalidad: a más valores distintos, más MI espuria. Dos columnas sin
señal real alcanzaban 0.039, diez veces más que `volumen`, igual de irrelevante.

Tener el ruido declarado dentro del análisis valió más que descartarlo de
entrada: sirvió de control y destapó un problema del método.

### 5D.2 Resultado

| Decisión | Columnas | Motivo |
| --- | --- | --- |
| Conservadas | 48 | Superan al ruido en al menos una medida |
| Metadato | 1 | `partida_id`, trazabilidad, no predictor |
| Prohibida | 1 | `pierde_vida` es la etiqueta |
| Redundantes | 3 | Identidad aritmética con una conservada |
| Ruido declarado | 7 | Efecto del orden del ruido, medido |
| Constantes | 2 | `vidas_iniciales`, `ev_victoria_previos` |
| Sin señal | 6 | Direcciones y `sin_pildora` |

Las prohibidas se catalogan **antes** de mirar cualquier número. El orden
importa: si se evaluaran primero, un campo final de la partida encabezaría el
ranking y la tentación de conservarlo sería real.

### 5D.3 Verificación de lo suministrable por la interfaz

`SUMINISTRABLES_POR_LA_INTERFAZ` declara qué pedirá la vista de Predicción, y
`verificar_suministrables` comprueba que cada variable conservada o la introduce
el usuario o la deriva el constructor. Si alguna no lo fuera, `seleccionar`
lanza excepción. De las 48, el usuario introduce 32 y el constructor deriva 16.

### 5D.4 Comparación de modelos con y sin selección

Es el último punto de B.3 y necesitaba modelos, así que se resolvió en la fase 3
como las etapas E2 contra E3. El resultado está en 5E.4: la selección **no
mejora el rendimiento** —las diferencias caen dentro de la desviación entre
pliegues— pero reduce las variables de 50 a 32 y el tiempo de ajuste del Random
Forest de 11.1 s a 7.5 s.

---

## 5E. Entrenamiento y experimentación

### 5E.1 La frontera entre lo determinista y lo ajustado

Es la decisión de arquitectura que sostiene el criterio de fuga de esta fase.

`limpieza.py` y `caracteristicas.py` son deterministas: el resultado para un
estado no depende de qué otros estados se hayan visto, así que pueden aplicarse
al conjunto completo. Una mediana, una media o la lista de categorías conocidas
son otra cosa: son parámetros ajustados a partir de datos, y C.1 exige que se
ajusten exclusivamente dentro del entrenamiento.

`src/preprocesamiento.py` encierra todos esos parámetros en un `Pipeline` de
scikit-learn que recibe `fit` solo con el pliegue de entrenamiento. No es una
convención que haya que recordar: es la única forma en que el código puede
ejecutarse. `test_el_imputador_se_ajusta_solo_con_entrenamiento` lo comprueba
contra las medianas reales de ambos conjuntos, y exige que al menos una difiera
para que la prueba discrimine de verdad.

Dos detalles del preprocesamiento que vale la pena justificar:

- `add_indicator=True` agrega una bandera por columna numérica con faltantes.
  En `bfs_min_no_vulnerable` el nulo significa "ningún fantasma amenazante
  localizado" y en `bfs_blinky` significa "no se conoce la coordenada". Imputar
  la mediana sin más borraría esa diferencia.
- `handle_unknown="ignore"` en la codificación es obligatorio: en inferencia
  puede llegar una categoría que el entrenamiento no vio, y la alternativa
  sería reventar en lugar de predecir.

No se aplica ninguna técnica de remuestreo. El desbalance se trata con
`class_weight`, que es un parámetro del modelo y no una modificación de los
datos, de modo que la prohibición de sobremuestrear validación y prueba no
admite siquiera la posibilidad de incumplirse.

### 5E.2 Las cuatro etapas y por qué el modelo se mantiene fijo

C.2 pide dos cosas distintas: comparar cuatro etapas y evaluar al menos tres
configuraciones por modelo. Mezclarlas arruina la primera. Si al pasar de una
etapa a otra cambiaran a la vez los datos y los hiperparámetros, la diferencia
medida no sería atribuible a ninguna de las dos. Por eso E1, E2 y E3 corren con
la configuración base de cada familia, y el recorrido de hiperparámetros ocurre
en E4, que es literalmente "ingeniería de características más ajuste".

Las cuatro etapas leen el mismo `data/processed/particiones.parquet` congelado
en la fase 2; no se vuelve a repartir en ningún momento. El reparto se decidió
por partida completa y estratificando por la tasa de positivos de cada partida,
que depende solo de la etiqueta: es independiente de la limpieza, y por eso la
misma asignación vale para E1, que trabaja con datos sin limpiar.
`test_las_cuatro_etapas_comparten_el_mismo_reparto` lo verifica partida por
partida.

### 5E.3 Resultados (F1 de validación cruzada, tres pliegues agrupados)

| Modelo | E1 | E2 | E3 | E4 |
| --- | --- | --- | --- | --- |
| Árbol de decisión | 0.7063 | 0.7094 | 0.7130 | 0.7165 |
| Regresión logística | 0.7181 | 0.7293 | 0.7293 | 0.7334 |
| Random Forest | 0.7195 | 0.7247 | 0.7306 | **0.7447** |

Base mayoritaria: exactitud 0.6751, F1 0.0000, ROC-AUC 0.5.

Mejor configuración: E4 · Random Forest · RF-grande, F1 0.7447 y ROC-AUC 0.9033
en validación cruzada. La mejora es monótona en los tres modelos.

### 5E.4 Qué aporta la selección de características (B.3)

| Modelo | E2 sin selección | E3 con selección | Diferencia |
| --- | --- | --- | --- |
| Árbol de decisión | 0.7094 | 0.7130 | +0.0036 |
| Regresión logística | 0.7293 | 0.7293 | −0.0000 |
| Random Forest | 0.7247 | 0.7306 | +0.0059 |

Las diferencias caen dentro de la desviación entre pliegues (±0.007 a ±0.015),
así que **no se puede afirmar que la selección mejore el rendimiento**. Lo que
sí hace, y es medible: las variables bajan de 50 a 32, las columnas tras
codificar de 100 a 59, y el ajuste del Random Forest de 11.1 s a 7.5 s. Mismo
rendimiento con poco más de la mitad de las variables. Ese es el argumento para
conservarla, y no una mejora de métrica que los datos no respaldan.

### 5E.5 La ponderación de clases mueve el umbral, no mejora la discriminación

| Configuración | F1 | ROC-AUC |
| --- | --- | --- |
| LR-base (`balanced`) | 0.7333 | 0.8941 |
| LR-sin-peso (`None`) | 0.7136 | 0.8940 |
| RF-base (`balanced`) | 0.7327 | 0.8956 |
| RF-sin-peso (`None`) | 0.7197 | 0.8989 |

El ROC-AUC es casi idéntico con y sin ponderación —en el Random Forest es mejor
sin ella— mientras el F1 cae casi dos puntos. El ROC-AUC mide qué tan bien el
modelo ordena los estados por riesgo, y eso no cambia; el F1 se mide en un corte
fijo de 0.5, y lo que `class_weight` hace es desplazar las probabilidades para
que ese corte caiga en mejor lugar.

La consecuencia es directa para la elección del umbral sobre validación que
pide C.3: si la ponderación solo mueve el corte, elegir el corte
explícitamente debería lograr lo mismo o más, con la decisión a la vista en
lugar de escondida en un hiperparámetro.

### 5E.6 Evidencia de que la limpieza sirvió

Las columnas tras codificar bajan de 138 en E1 a 100 en E2 con el mismo
conjunto de variables de entrada. Son 38 columnas que existían solo porque
`"nomral"` y `"normal"` eran categorías distintas y `"Sí"`/`"No"` convivían con
`0`/`1`. No es una métrica de rendimiento: es la constatación medible de que la
limpieza corrigió lo que decía corregir.

---

## 5F. Verificación de que `dist_min_registrada` es observable

Es la variable provista con más señal (d = 1.177) y el diccionario la describe
como "distancia BFS **registrada** al fantasma más cercano". Esa palabra admite
dos lecturas: la distancia en el instante t, o el mínimo acumulado a lo largo de
la partida. La segunda sería información futura y descalificaría el modelo.

Se resolvió con dos comprobaciones independientes:

1. Coincide exactamente con `bfs_min`, calculado desde cero a partir del
   laberinto, en el 95.67% de los 135,348 estados comparables.
2. No es monótona no creciente en ninguna de las 1,530 partidas, y un mínimo
   acumulado tendría que serlo por definición.

Es la distancia instantánea en t. No hay fuga. Como subproducto, que un BFS
independiente la reproduzca en el 95.67% de los casos valida la implementación
del BFS por un segundo camino.

El 4.33% de discrepancias tiene explicación y consecuencia práctica: el 47.6% de
ellas ocurre en estados con alguna coordenada de fantasma ausente, contra un
6.3% entre las que coinciden. La cobertura además es asimétrica — hay 2,886
estados donde la variable provista existe y el cálculo propio no, y ninguno al
revés. Las dos distancias no son redundantes: una cubre lo que la otra pierde
por corrupción de coordenadas, y por eso se conservan ambas.

---

## 5G. Modelo final, umbral y evaluación

### 5G.1 Qué contiene el artefacto

Entre el estado que el usuario configura y la probabilidad que sale hay cinco
pasos, y los cinco se serializan juntos:

    estado base → validación → características → selección y orden →
    preprocesamiento → modelo

Si alguno quedara fuera habría que reconstruirlo a mano en la interfaz, que es
exactamente la forma de que entrenamiento e inferencia se separen sin que nadie
lo note. Los laberintos van dentro del artefacto para que sea autocontenido, y
el umbral viaja con él porque es parte de la decisión: un artefacto sin su
umbral obliga a quien lo cargue a inventarse uno.

`ValidadorEntrada` va primero y comprueba los campos requeridos antes de que se
calcule nada. No es un adorno: una prueba demostró que sin él una columna
ausente reventaba dentro del constructor de características con un
`AttributeError` sobre un float, y D exige comunicar los errores de forma clara.

`SelectorColumnas` fija el orden de las variables. Sin él el orden dependería de
cómo viniera armado el DataFrame de entrada, y un reordenamiento silencioso
cambiaría las predicciones sin fallar.

### 5G.2 El umbral de decisión

Elegido sobre validación maximizando F1: **0.53** (F1 0.7512, contra 0.7475 en
0.50).

La mejora es de +0.0037 y no se presenta como un logro: la curva es plana, y
todo el rango de 0.49 a 0.58 queda dentro de 0.004 del óptimo.

| Umbral | Precisión | Sensibilidad | F1 | ROC-AUC |
| --- | --- | --- | --- | --- |
| 0.45 | 0.6512 | 0.8635 | 0.7425 | 0.9078 |
| 0.50 | 0.6802 | 0.8296 | 0.7475 | 0.9078 |
| **0.53** | 0.7023 | 0.8074 | **0.7512** | 0.9078 |
| 0.58 | 0.7360 | 0.7636 | 0.7496 | 0.9078 |

La columna de ROC-AUC es exactamente constante en los 91 umbrales evaluados: es
la demostración directa de que el umbral mueve dónde se corta, no la capacidad
del modelo para ordenar los estados por riesgo. Y confirma, corrigiendo la
magnitud, lo observado en 5E.5: `balanced_subsample` ya había dejado el corte
prácticamente en el óptimo, así que elegirlo explícitamente no tenía nada que
ganar.

Lo que el barrido sí aporta es la curva de intercambio —precisión de 0.65 a 0.75
contra sensibilidad de 0.86 a 0.74—, que es lo que permitiría mover el punto de
operación si se decidiera que el falso negativo cuesta más. Por eso se reporta
la tabla completa y no solo el máximo.

Se eligió F1 y no exactitud porque la clase positiva es el 32%: un umbral alto
sube la exactitud acercándose a la base mayoritaria, que acierta el 67.5% sin
detectar un solo positivo. No se adoptó un criterio orientado a sensibilidad
porque el enunciado no fija ninguna función de costo y fabricar una sería
inventar un requisito; el umbral que alcanzaría 90% de sensibilidad se reporta
con su costo en precisión a la vista.

### 5G.3 Prueba interna sin reajuste

| | Exactitud | Precisión | Sensibilidad | F1 | ROC-AUC |
| --- | --- | --- | --- | --- | --- |
| **Prueba** | 0.8338 | 0.7126 | 0.8146 | **0.7602** | **0.9114** |
| Base mayoritaria | 0.6767 | 0.0000 | 0.0000 | 0.0000 | 0.5000 |

| | Predicho: no pierde | Predicho: pierde |
| --- | --- | --- |
| **Real: no pierde** | 11,879 | 2,212 |
| **Real: pierde** | 1,248 | 5,485 |

El F1 de prueba supera al de validación (0.7602 contra 0.7512), lo que indica
que el umbral no se sobreajustó a validación. Hay 0.56 falsos negativos por cada
falso positivo: el modelo se equivoca avisando de más.

**Interpretación de los errores.** Un falso positivo avisa de un riesgo que no
se concreta y cuesta una alarma de más. Un falso negativo no avisa de una muerte
que sí ocurre, y es el error caro: anticipar ese desenlace es el propósito del
sistema.

### 5G.4 Análisis de errores por mapa y estrategia

| Mapa | Tasa real | Sensibilidad | Precisión | Tasa de error |
| --- | --- | --- | --- | --- |
| M03 | 0.2868 | 0.7859 | 0.6100 | 0.2055 |
| M05 | 0.3068 | 0.7642 | 0.6455 | 0.2011 |
| M04 | 0.3959 | 0.8544 | 0.7479 | 0.1717 |
| M01 | 0.3722 | 0.8040 | 0.7669 | 0.1639 |
| M02 | 0.3119 | 0.8439 | 0.8079 | 0.1113 |

M04 es el mapa más letal pero no el más difícil de predecir: el más difícil es
M03, que es el de menor tasa de muertes. Letalidad y predictibilidad no son lo
mismo.

| Estrategia | Tasa real | Sensibilidad | Precisión | Tasa de error |
| --- | --- | --- | --- | --- |
| recolector | 0.3994 | 0.7896 | 0.6938 | 0.2232 |
| hibrido | 0.2642 | 0.7662 | 0.6283 | 0.1815 |
| aleatorio | 0.3589 | 0.7924 | 0.7367 | 0.1761 |
| evasivo | 0.3019 | 0.8724 | 0.7403 | 0.1309 |

`recolector` es la más difícil: persigue comida y se mete en peligro por razones
que no se leen en la geometría del estado. `evasivo` es la más fácil porque se
comporta de forma consistente con las distancias que el modelo observa.

Ambos análisis se hacen sobre validación, que es donde está permitido mirar para
sacar conclusiones. La prueba se reporta una sola vez y no se usa para
diagnosticar.

---

## 5H. La interfaz: las cinco vistas

### 5H.1 Qué hace cada una

| Vista | Contenido |
| --- | --- |
| Datos | Carga del paquete, validación estructural, SHA-256, calidad por fuente, integridad referencial y resumen de integración |
| Exploración | Estadísticas, calidad por fuente antes de integrar, distribución del objetivo, descriptivas, correlaciones, categorías e interpretación |
| Entrenamiento | Registro de las 21 configuraciones con semilla y tiempos, tabla de las cuatro etapas, y entrenamiento en vivo de una configuración |
| Evaluación | Métricas frente a la base mayoritaria, matriz de confusión interpretada, distribución de clases, barrido de umbral, etapas, errores por mapa y estrategia, y exportación |
| Predicción | Laberinto interactivo de 15×13, estado editable, validación y resultado |

La vista Entrenamiento **lee** el registro de los 21 experimentos y además
permite **seleccionar un modelo, ajustarlo y dejarlo activo**, que es lo que
D.1 describe como «selección de modelo, configuración, ejecución y progreso» y
lo que D pide al exigir «guardar y cargar el modelo» e «identificar el modelo
activo».

Tres decisiones sostienen esa funcionalidad:

- **Una sola función construye el artefacto.** `src/ajuste_final.ajustar` la
  llaman tanto la vista como `ejecutar.py fase4`. Si cada una armara la cadena
  por su cuenta acabarían difiriendo en algún detalle y el artefacto dependería
  de por dónde se generó.
- **El umbral se reelige para cada modelo.** Es el punto más fácil de pasar por
  alto: 0.53 es el óptimo del Random Forest, y heredarlo a una regresión
  logística —cuyo óptimo es 0.50— sería aplicarle el corte de otro.
- **El desajuste con los reportes se hace visible, no se impide.** Al activar
  otro modelo, los reportes de evaluación siguen describiendo al anterior.
  `escribir_evaluacion` deja constancia de a qué modelo describen en
  `reportes/fase4_modelo.json`, y la vista Evaluación compara esa identidad con
  la del artefacto activo y muestra un aviso rojo mientras no coincidan.

Esa última decisión merece explicación. Lo correcto no es bloquear el cambio
—el enunciado lo pide— sino impedir que pase inadvertido: lo que haría daño no
es activar otro modelo, sino leer unas métricas creyendo que describen al que
está prediciendo. Los reportes no se regeneran solos porque hacerlo implica
evaluar sobre el conjunto de prueba, que debe tocarse lo menos posible.

La vista Evaluación lee lo que `ejecutar.py fase4` calculó y no recalcula las
métricas de prueba en cada recarga. Es deliberado: la prueba se evalúa una sola
vez, y una vista que la recalculara invitaría a mirarla repetidamente.

### 5H.2 Las reglas de coherencia se midieron antes de escribirlas

D pide validar coherencia pero no dice cuál. El riesgo era ser más estricto que
el propio simulador y rechazar estados que él sí produce. Cada regla candidata
se midió sobre los 138,234 estados:

| Regla | Contraejemplos | Decisión |
| --- | --- | --- |
| Pac-Man no comparte celda con fantasma no vulnerable | 0 de 60 coincidencias | Error |
| Pac-Man sí puede compartir con uno vulnerable | 60 casos reales | Permitido |
| `poder_activo=1` ⟺ algún fantasma vulnerable | 0 en ambos sentidos | Error |
| `tiempo_poder>0` ⟺ `poder_activo=1` | 0 en ambos sentidos | Error |
| `dist_pildora=-1` ⟹ `pildoras_restantes=0` | 0 en 485 casos | Error |
| `comida_restante` ≤ comida del mapa | sale del laberinto | Error |
| Fantasmas comparten celda entre sí | 9,010 pares | Permitido |
| `comida_restante=0` ⟹ `dist_comida=-1` | ningún estado llega a 0 | Advertencia |

La última es razonamiento y no evidencia: ninguna partida limpia el mapa, así
que los datos no pueden respaldarla. Queda como advertencia, no como error.
`test_ninguna_regla_contradice_los_datos_observados` recorre 300 estados reales
y exige que la validación los acepte todos.

### 5H.3 Qué se pregunta y qué se deriva

`movimientos_validos`, `dist_min_registrada` y `fantasmas_cercanos` no se piden:
el estado ya las determina, y pedirlas permitiría introducir un número que
contradiga las posiciones colocadas. D lo autoriza expresamente al permitir
"proporcionar posiciones o campos válidos para calcularlas". Las tres se
verificaron contra lo observado: coinciden en 100.00%, 98.07% y 95.67%
respectivamente. `poder_activo` se deriva de `tiempo_poder` por la misma razón.

Los controles se eligen por el **tipo** de dominio declarado en el diccionario:
un `conjunto_num` produce una lista desplegable con sus valores admitidos, un
`categorico` otra, y un `entero` un campo numérico con los límites del dominio.
Así la interfaz no puede ofrecer un valor fuera de dominio.

### 5H.4 El laberinto

Rejilla de 15×13 botones. Las paredes van deshabilitadas, de modo que una celda
no transitable no se puede seleccionar: la primera validación es la propia
interfaz. Aun así `validacion.revisar` vuelve a comprobarlo, porque el estado
también puede llegar por coordenadas.

Dos detalles de implementación que costaron encontrarse y que solo se vieron
mirando la página renderizada:

- Sin `flex-wrap: nowrap`, la columna 15 no cabe en el ancho disponible y
  Streamlit la envuelve a una fila propia estirada, rompiendo la rejilla.
- El CSS de las paredes debe apuntar a `button[data-testid^="stBaseButton"]` y
  no a `.stButton > button`: al usar `help=` en el botón, Streamlit lo envuelve
  en un `.stTooltipHoverTarget` y esa jerarquía deja de existir.

Los personajes se distinguen por color usando markdown en la etiqueta del botón,
que es lo único que permite pintar una celda concreta.

### 5H.5 Cordura del modelo sobre estados construidos a mano

| Estado | Probabilidad |
| --- | --- |
| Inicial, fantasmas lejos (BFS 14) | 1.6% |
| Un fantasma a una celda | 63.8% |
| El mismo fantasma, pero vulnerable | 34.4% |
| Los cuatro encima, una vida | 94.0% |

El riesgo sube al acercarse una amenaza y baja si está vulnerable, de forma
consistente con la mecánica del juego.

---

## 5I. Cumplimiento del documento de restricciones tecnológicas

Cada punto del documento, con dónde se cumple.

### 5I.1 Tecnologías utilizadas

| Biblioteca | Versión | Para qué | Situación |
| --- | --- | --- | --- |
| pandas | 3.0.5 | Lectura, limpieza, integración y transformación | Permitida (§2) |
| numpy | 2.5.3 | Operaciones numéricas | Permitida (§2) |
| scikit-learn | 1.9.1 | Preprocesamiento, particiones, entrenamiento y evaluación | Permitida (§2) |
| matplotlib | 3.11.2 | Gráficas del análisis exploratorio | Permitida (§2) |
| joblib | 1.6.0 | Persistencia del modelo | Permitida (§2) |
| streamlit | 1.68.0 | Interfaz gráfica | Permitida (§5) |
| reportlab | 5.0.1 | Exportación del reporte a PDF | Auxiliar (§2): no sustituye ninguna etapa obligatoria |
| pyarrow | 26.0.1 | Formato Parquet de los archivos intermedios | Auxiliar (§2) |
| PyYAML | 6.0.3 | Lectura de `config/config.yaml` | Auxiliar (§2) |
| pytest | 9.1.1 | Pruebas automatizadas | Auxiliar (§2) |

No hay ninguna otra dependencia. Las cuatro auxiliares son de entrada y salida
o de pruebas: ninguna interviene en la limpieza, el análisis, la ingeniería de
características, el entrenamiento ni la evaluación.

### 5I.2 Componentes de scikit-learn

Los que el proyecto usa, todos nombrados en §2.1 salvo donde se indica:

| Componente | Dónde |
| --- | --- |
| `SimpleImputer` | `preprocesamiento.py`, con `add_indicator=True` |
| `StandardScaler` | `preprocesamiento.py`, solo para la regresión logística |
| `OneHotEncoder` | `preprocesamiento.py`, con `handle_unknown="ignore"` |
| `Pipeline`, `ColumnTransformer` | `preprocesamiento.py` y `persistencia.py` |
| `StratifiedGroupKFold` | `particiones.py`, agrupando por `partida_id` |
| `LogisticRegression`, `DecisionTreeClassifier`, `RandomForestClassifier` | `modelos.py` |
| `confusion_matrix`, `roc_auc_score` | `evaluacion.py` y `experimentos.py` |
| `BaseEstimator`, `TransformerMixin`, `clone` | Transformadores propios |
| `mutual_info_classif` | `seleccion.py`, una de las tres medidas del criterio |

**Dos componentes permitidos que no se usan, y por qué.**

`GridSearchCV` está permitido, pero el recorrido de configuraciones está escrito
como un bucle propio en `experimentos.py`. La razón es concreta: C.1 exige
registrar el **tiempo de entrenamiento** de cada configuración, y el bucle
propio permite medir por separado el tiempo de validación cruzada y el del
ajuste final, además de registrar las cinco métricas con su desviación entre
pliegues en el mismo CSV. Con `GridSearchCV` esa información saldría en otro
formato y habría que reconstruirla.

`DummyClassifier` también está permitido, y el modelo de referencia está
implementado a mano en `experimentos.base_mayoritaria` porque escribirlo
explícitamente deja a la vista qué hace el piso de comparación. Para que esa
decisión no sea un riesgo,
`test_la_base_mayoritaria_coincide_con_dummyclassifier` comprueba que las cinco
métricas de la implementación propia coinciden exactamente con las de
`DummyClassifier(strategy="most_frequent")`.

### 5I.3 Prácticas prohibidas

| Restricción | Situación |
| --- | --- |
| Herramientas de AutoML (§3.1) | Ninguna. Verificado por búsqueda en todo el proyecto |
| Plataformas No-Code y Low-Code (§3.2) | Ninguna |
| Automatización de limpieza, EDA e ingeniería (§3.3) | Todas las reglas están escritas explícitamente en `limpieza.py`, `eda.py`, `caracteristicas.py` y `seleccion.py`. No hay ningún reporte generado automáticamente |
| Modelos preentrenados o servicios externos (§3.4) | Los tres clasificadores se ajustan con los datos del proyecto. Ningún import de red en `src/`, `app/` ni `ejecutar.py`; la aplicación funciona sin conexión |
| Sustitución del aprendizaje supervisado (§3.5) | La predicción sale siempre de `predict_proba` del modelo ajustado |

Sobre §3.5 conviene precisar tres cosas, porque el proyecto sí tiene reglas y
umbrales, y el documento aclara cuándo son válidos:

- **El umbral de 0.53** se aplica a la salida del modelo, no la sustituye. El
  documento lo permite expresamente: «umbrales aplicados a la salida de un
  modelo sí son válidos».
- **Las reglas de validación** de la vista Predicción comprueban que el estado
  sea coherente antes de predecir; no deciden el resultado. El documento también
  las permite.
- **Las características construidas** (Manhattan, BFS, amenazas) se calculan a
  partir del estado actual, nunca simulando turnos futuros. El documento lo
  permite igualmente.

No se simula ninguna partida, no se consulta la etiqueta en inferencia, no se
busca por identificador —`partida_id` se cataloga como metadato y queda fuera de
las entradas del modelo— y todas las métricas y probabilidades que muestra la
aplicación provienen de cálculos sobre el modelo entrenado.

### 5I.4 Integridad de los datos y del entrenamiento (§4)

| Exigencia | Dónde se cumple |
| --- | --- |
| Procesar los archivos originales y documentar las decisiones | Fase 1 completa; `docs/bitacora.md` |
| No usar la variable objetivo ni información futura | `COLUMNAS_PROHIBIDAS` y verificación de que `dist_min_registrada` es instantánea (5F) |
| Que una misma partida no se reparta entre conjuntos | Reparto por partida completa; `test_ninguna_partida_cruza_los_pliegues` |
| Ajustar imputación y escalado solo con entrenamiento, y dentro de cada partición | `Pipeline` con `fit` por pliegue; `test_el_imputador_se_ajusta_solo_con_entrenamiento` lo comprueba contra las medianas reales |
| Reservar la prueba para la evaluación final | El umbral se elige en validación; `evaluar_prueba` recibe el modelo y el umbral ya hechos |
| No incorporar los datos privados de la calificación | El artefacto no se reentrena al predecir |

### 5I.5 Interfaz (§5) y reproducibilidad (§6)

Streamlit está expresamente permitido. La interfaz no sustituye ninguna etapa:
convierte lo que el usuario introduce en las características que el modelo
necesita usando **las mismas transformaciones ajustadas durante el
entrenamiento**, porque van serializadas dentro del mismo artefacto.

La predicción no reentrena nada: carga el artefacto y llama a `predict_proba`.

---

## 6. Prevención de fuga de información

### 6.1 Campos excluidos del dataset

`turnos_finales`, `puntuacion_final`, `vidas_finales`, `resultado_final` y
`semilla_simulacion` se cargan y se auditan, pero **no** se incorporan al dataset
integrado. Son campos de cierre de partida, prohibidos como entrada.
Arrastrarlos como columna muerta solo crearía riesgo de que entren por descuido.
Una prueba verifica su ausencia.

### 6.2 Por qué la historia de eventos no es fuga

`ev_muerte_previos` cuenta muertes y la etiqueta es si pierde una vida. A primera
vista parece la misma información; no lo es, porque **miran en direcciones
temporales opuestas**:

| | Rango temporal |
| --- | --- |
| Etiqueta `pierde_vida` | `t+1` a `t+10` |
| `ev_muerte_previos` | `0` a `t` |

No comparten ni un turno. `LEEME.md` establece que los eventos con
`turno_evento <= t` ya sucedieron cuando se observa el estado `t`, de modo que
son información observable y legítima.

**Verificación.** `test_los_eventos_solo_miran_al_pasado` recalcula el conteo
acumulado con una implementación independiente sobre 150 estados al azar y lo
compara contra el módulo de integración. Además
`test_la_historia_acumulada_es_monotona` comprueba que ninguna suma acumulada
decrezca, que sería la señal de que el orden por turno se rompió.

### 6.3 Particiones por partida completa

La unidad que se reparte es la partida, no el estado. Los estados de una misma
partida son consecutivos y casi idénticos entre sí; repartir por filas pondría
situaciones prácticamente iguales a ambos lados y la métrica de prueba saldría
optimista sin que nada lo delate.

| Conjunto | Partidas | Estados | % | Tasa positiva |
| --- | --- | --- | --- | --- |
| entrenamiento | 1,070 | 96,599 | 69.88 | 0.3224 |
| validación | 230 | 20,811 | 15.05 | 0.3249 |
| prueba | 230 | 20,824 | 15.06 | 0.3233 |

Las proporciones no caen exactas en 70/15/15 porque las partidas tienen entre 32
y 180 estados. La desviación es menor a 0.15 puntos.

**Estratificación.** La tasa de positivos varía mucho entre partidas (media
0.376, desviación 0.146). Un reparto puramente aleatorio dejaba la prueba casi un
punto porcentual por debajo del entrenamiento, y el valor cambiaba con la
semilla. Se estratifica por el decil de tasa de positivos de cada partida, lo que
baja la diferencia máxima entre conjuntos de 0.009 a 0.0025.

Esto no es fuga: la estratificación usa una propiedad **agregada de la partida**,
que es la unidad que se reparte, y no mira ningún estado individual ni mueve
estados entre conjuntos.

**El reparto se congela** en `data/processed/particiones.parquet`. Las cuatro
etapas experimentales deben compararse sobre las mismas particiones; si cada
corrida reparticionara, las diferencias entre etapas incluirían el ruido del
reparto.

**Validación cruzada:** `StratifiedGroupKFold` con tres pliegues, agrupado por
`partida_id`. Agrupar evita la fuga dentro del entrenamiento; estratificar evita
que un pliegue salga con una tasa muy distinta y su métrica sea incomparable.

### 6.4 Ajuste sin fuga y evaluación sin reajuste

Ambos quedaron resueltos en las fases 3 y 4. El ajuste de transformaciones vive
dentro de un `Pipeline` que solo recibe `fit` con el pliegue de entrenamiento
(5E.1), verificado contra las medianas reales de los dos conjuntos. La
evaluación de prueba recibe el modelo y el umbral ya hechos y no tiene por dónde
reajustar nada (5G.3).

---

## 7. Interfaz

Las cinco vistas mínimas de D.1 están operativas (`streamlit run app/main.py`).
El detalle de cada una, con sus decisiones de diseño, está en 5H; aquí solo el
resumen y lo que es común a todas.

| Vista | Qué resuelve del enunciado |
| --- | --- |
| Datos | Carga masiva, validación estructural y calidad por fuente (A) |
| Exploración | El análisis exploratorio completo (B.1) |
| Entrenamiento | Mostrar configuración, semilla, tiempo y resultados (C.1) |
| Evaluación | Métricas, matriz, umbral, etapas, errores y exportación (C.3) |
| Predicción | Laberinto interactivo, validación y resultado (D) |

Se admiten dos orígenes de datos porque una ruta fija solo funciona en la
máquina de desarrollo; la subida permite cargar otro paquete sin tocar el
sistema de archivos. Los archivos subidos se copian a un directorio temporal sin
modificarlos.

La carga y la integración se calculan una vez y quedan en caché compartida entre
vistas (`app/estado.py`), de modo que cambiar de vista no recalcula el
pipeline entero.

---

## 8. Verificación automatizada

184 pruebas. El enunciado advierte que no se evalúa funcionalidad que solo se
describa sin evidencia ejecutable, de modo que las afirmaciones de este manual
están respaldadas por pruebas que se ejecutan con `pytest tests/ -q`.

| Archivo | Pruebas | Cubre |
| --- | --- | --- |
| `test_carga.py` | 13 | Validación estructural; archivos ausentes, columna faltante, clave faltante, JSON corrupto y mapa inválido |
| `test_dominios.py` | 9 | Validador de dominios, centinelas, formatos mixtos y booleanos textuales |
| `test_integracion.py` | 14 | Deduplicación, pivote, uniones, campos prohibidos y ausencia de información futura |
| `test_app.py` | 7 | La interfaz arranca con las cifras correctas y reporta errores de carga sin interrumpirse |
| `test_limpieza.py` | 14 | Limpieza determinista, ausencia de parámetros ajustados, centinelas y extremos válidos |
| `test_particiones.py` | 9 | Reparto por partida completa, equilibrio de clases y validación cruzada agrupada |
| `test_laberinto.py` | 9 | Geometría, BFS contra Manhattan, paredes y ausencia de túneles de borde |
| `test_identidades.py` | 5 | Identidades exactas y recuperación del valor verdadero |
| `test_eda.py` | 14 | Estadísticas del EDA y renderizado de la vista Exploración |
| `test_caracteristicas.py` | 14 | Distancias, representación de ausencias y consistencia entrenamiento/inferencia |
| `test_seleccion.py` | 11 | Fuga, suministrabilidad desde la interfaz y evidencia cuantitativa |
| `test_experimentos.py` | 12 | Ajuste sin fuga, particiones constantes, base mayoritaria y reproducibilidad |
| `test_persistencia.py` | 13 | Inferencia sin reentrenar, orden de variables, umbral persistido y análisis de errores |
| `test_ajuste_final.py` | 7 | Selección de modelo, umbral por modelo y correspondencia con los reportes |
| `test_prediccion.py` | 23 | Dominios, coherencia medida contra los datos, derivadas y cordura del modelo |

Las tres pruebas que respaldan los puntos más disputables de la rúbrica son
`test_la_integracion_no_multiplica_observaciones`,
`test_los_eventos_solo_miran_al_pasado` y
`test_los_campos_finales_no_entran_al_dataset`.

---

## 9. Variable objetivo y su consecuencia metodológica

138,234 estados en 1,530 partidas. 44,640 positivos y 93,594 negativos, sin
nulos: **tasa positiva 32.29%**.

Un clasificador base de clase mayoritaria alcanzaría **67.71% de Accuracy sin
aprender nada**. Esa es la referencia contra la que debe leerse cualquier
métrica, y la razón por la que el Accuracy por sí solo no sirve en este problema:
hay que mirar Recall y ROC-AUC de la clase positiva.

El desbalance es moderado, no severo. Eso justifica usar ponderación de clases y
hace innecesario el sobremuestreo, lo que además evita el riesgo de aplicarlo
donde el enunciado lo prohíbe.

---

## 10. Lo que queda fuera de la rúbrica

Los diez criterios están cubiertos. Queda publicar el Release `v1.0.0` con el
código y acceso a los artefactos, que es requisito de entrega y no un criterio
puntuado.

**Una decisión que quedó abierta y se cerró con evidencia.** En su momento
dudé si conservar `turno` como entrada: es observable, pero el enunciado excluyó
los estados cuya ventana no era observable por el límite de 180 movimientos, y
eso podía dejar una relación artificial con la etiqueta. La medición resolvió
la duda a medias y así quedó documentado: la tasa de positivos sube de 0.19 en
los primeros veinte turnos a 0.40 entre el 40 y el 59, y baja a 0.296 pasado el
140. La forma se explica por mecánica real más supervivencia —las partidas que
llegan lejos son las que no murieron antes—, y la correlación con la etiqueta es
de 0.082. Se conservó, porque es observable y la interfaz puede suministrarlo,
con la advertencia anotada entre las limitaciones del reporte de evaluación.

---

## Apéndice: cómo reproducir

```bash
python -m venv .venv
.venv/Scripts/activate        # Windows:  .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python ejecutar.py fase1      # carga, auditoría e integración          (~20 s)
python ejecutar.py fase2      # limpieza, particiones, EDA y variables  (~30 s)
python ejecutar.py fase3      # entrenamiento y las cuatro etapas    (15-20 min)
python ejecutar.py fase4      # umbral, evaluación y modelo final       (~30 s)
python -m pytest tests/ -q    # 184 pruebas
streamlit run app/main.py     # interfaz
```

El paquete de desarrollo debe colocarse en `data/raw/`. No se versiona: el
enunciado prohíbe entregar datos privados del auxiliar.
