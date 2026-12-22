# Bitácora de desarrollo — GhostPredict

Esteban Velásquez — Carné 202200387
Organización de Lenguajes y Compiladores 2 · Proyecto 1 · Escuela de Vacaciones diciembre 2026

Registro de qué se hizo, qué se decidió y por qué. El manual técnico se redacta
a partir de este archivo. Cada decisión queda con su conteo para poder
defenderla con evidencia en la auditoría.

---

## 2026-12-09 · Fase 1 — Carga, auditoría e integración

### Qué se hizo

Esqueleto del proyecto, módulo de carga con validación estructural, auditoría
completa del paquete e integración a un estado por fila. Pipeline ejecutable
con `python ejecutar.py fase1` (6–7 s de corrida). 34 pruebas automatizadas en
verde.

### D1 — Los CSV se leen con `dtype=str`

**Decisión.** Toda fuente se lee como texto, sin inferencia de tipos.

**Por qué.** Si se deja inferir, `prob_mov_fantasma = "0.50"` se convierte en
`0.5` y se pierde la representación original, y una columna con `"6 bloques"`
mezclada entre enteros queda como `object` con coerción silenciosa en el resto.
Leer como texto mantiene el estado original observable y separa limpiamente la
fase 1 (medir) de la fase 2 (corregir). La prueba
`test_todo_se_lee_como_texto` lo fija como invariante.

### D2 — Un archivo defectuoso no interrumpe la carga

**Decisión.** Cada problema se acumula en una lista `ProblemaCarga` y se
reporta; la aplicación continúa con las fuentes que sí cargaron. Solo se
descarta una fuente completa si le falta parte de su clave lógica, porque sin
clave no hay trazabilidad ni integración posible.

**Por qué.** El enunciado pide validar la estructura y *reportar* los errores
de carga, no abortar ante el primero. Cubierto por cinco pruebas con archivos
ausentes, columna faltante, clave faltante, JSON corrupto y mapa con
dimensiones inválidas.

### D3 — Resultado de la validación estructural: sin hallazgos

Las seis entradas cargaron sin un solo problema estructural. Las columnas
coinciden con `DICCIONARIO.md` en nombre y orden, y los cinco mapas cumplen
15 × 13 con solo `#` y `.`, cuatro píldoras y las cuatro posiciones iniciales
de fantasma.

**Consecuencia.** Todos los defectos del paquete están en el **contenido**, no
en la estructura. Es un dato útil: justifica que la auditoría se concentre en
dominios, nulos y cardinalidades.

### D4 — Huella SHA-256 de los archivos originales

`data/raw/` se copió del ZIP, se dejó en solo lectura y se registró el hash de
cada archivo. Antes de entregar se vuelve a calcular para probar que no se
modificó nada.

| archivo | sha256 |
| --- | --- |
| `games.csv` | `db3cfcecccbe2a32e0dc26d498c9dcd04bf60b706dfd52001d46d5b8dd887076` |
| `pacman_states.csv` | `a0f27d10978937c211ec643692a11834d3d31c6c7afd184e7c2684fb2915409d` |
| `ghost_states.csv` | `2783f945a79b1825275235dd23fa884af1eef70b6880e4c59d76b2049649ad79` |
| `game_events.csv` | `7e525fe816c1d5edea184a2ba66b8ef4e4a6c275ac825c63ce47cac665e37d1f` |
| `game_metadata.csv` | `d19db13d2da7190629ca970969b3e9617c3db31372df004a8d137edc2de750a5` |
| `maze_layouts.json` | `ff620729a4926575b2c88f53b629fb36d7c24ebac1bfb828ccd6cec9ca83b5f5` |

### D5 — Distinguir duplicado exacto de colisión de clave

**Decisión.** La auditoría mide dos cosas por separado: filas completamente
repetidas, y claves lógicas repetidas con valores distintos.

**Por qué.** Son problemas diferentes. El primero se elimina sin perder
información y sin decidir nada. El segundo obliga a elegir qué registro
sobrevive, y esa elección hay que justificarla.

**Resultado.** No hay ninguna colisión de clave en ninguna de las cinco
fuentes. Todos los duplicados son copias idénticas:

| fuente | filas | duplicados exactos | tras deduplicar | claves únicas | colisiones |
| --- | --- | --- | --- | --- | --- |
| games | 1,575 | 45 | 1,530 | 1,530 | 0 |
| pacman_states | 142,381 | 4,147 | 138,234 | 138,234 | 0 |
| ghost_states | 569,524 | 16,588 | 552,936 | 552,936 | 0 |
| game_events | 40,393 | 1,176 | 39,217 | 39,217 | 0 |
| game_metadata | 1,575 | 45 | 1,530 | 1,530 | 0 |

Las cifras tras deduplicar cuadran exactamente con las 1,530 partidas y los
138,234 estados que declara el enunciado, y `ghost_states` queda en
552,936 = 138,234 × 4. Eso confirma que los duplicados **son** la alteración y
no datos legítimos, y que la deduplicación por fila completa es suficiente.
Prueba: `test_conteos_tras_deduplicar_coinciden_con_el_enunciado`.

### D6 — Nulos y violaciones de dominio se cuentan aparte

**Decisión.** Un valor ausente y un valor imposible nunca se suman en el mismo
indicador. Los nulos se excluyen del cálculo de violaciones.

**Por qué.** Exigen tratamientos distintos en la fase 2: el nulo se imputa o se
descarta, el valor imposible primero hay que decidir si se corrige (porque el
formato está mal pero el dato es recuperable) o se trata como faltante.

**Resultado.** 25 columnas con hallazgos. Los defectos siguen cuatro patrones:

1. **Sufijo de texto en columna numérica** — `tiempo_poder` (`"5 turnos"`,
   2,848), `dist_pildora` (`"6 bloques"`, 1,717), `dist_min_registrada`
   (`"3 bloques"`, 2,145), `valor` en eventos (`"10 pts"`, 407). El dato es
   recuperable: se extrae el entero.
2. **Categoría con mayúsculas y espacios** — `direccion` (`" e "`, 5,694),
   `direccion_fantasma` (`" n"`, 19,944), `estrategia` (`" EVASIVO "`, 63),
   `actor` (`" CLYDE "`, 818), `tema_visual` (`" NEON"`, 47). Normalizable con
   recorte y minúsculas.
3. **Valor centinela imposible, uno por columna** — `pacman_x = 999` (1,273),
   `vidas = -5` (1,697), `comida_restante = -15` (1,701),
   `movimientos_validos = 8` (1,703), `ghost_y = -3` (5,157),
   `prob_mov_fantasma = 1.5` (31), `volumen = 180` (31). Que cada columna tenga
   **un solo** valor imposible sugiere corrupción inyectada de forma
   sistemática, lo que hace fiable detectarla por regla de dominio.
4. **Booleano textual** — `poder_activo` con `"Sí"` / `"No"` (5,692) junto a
   `0` / `1`.
5. **Errores de escritura** — `estado_fantasma` con `nomral` y `vulnreable`,
   más `NORMAL` / `VULNERABLE` (19,921 en total).

Nulos: `pacman_y` 1,706 · `pildoras_restantes` 3,547 · `dist_comida` 4,977 ·
`fantasmas_cercanos` 2,855 · `ghost_x` 6,846 · `agresividad` 40 ·
`resolucion` 62.

### D7 — El `-1` de `dist_comida` y `dist_pildora` no es un error

**Decisión.** El validador de dominios admite `-1` como centinela en esas dos
columnas, declarado explícitamente en `src/esquema.py`.

**Por qué.** El diccionario dice que `-1` significa "no queda comida" o "no
quedan píldoras". Tratarlo como valor imposible llevaría a imputar un hecho
real del juego, que es precisamente el error contra el que advierte el
enunciado. Dos pruebas lo fijan:
`test_centinela_menos_uno_es_valido_en_dist_comida` y
`test_centinela_con_sufijo_sigue_siendo_violacion` — porque `"-1 bloques"` sí
es violación: el valor es correcto pero el formato impide leerlo.

### D8 — Integridad referencial: limpia en las cuatro direcciones

Se auditó cada relación en ambos sentidos (huérfanos y padres sin hijos). Todo
en cero:

- `pacman_states`, `ghost_states`, `game_events` y `game_metadata` sin partida
  en `games`: **0** en los cuatro casos; y ninguna partida sin registros en
  ninguna de las cuatro.
- Fantasmas por estado: los 138,234 estados tienen **exactamente cuatro**. Cero
  estados sin fantasmas, cero fantasmas sin estado.
- `mapa_id` aparece en `games` y en `pacman_states`: **0 discrepancias**.
- Eventos con `turno_evento` posterior al cierre declarado de la partida: **0**.

### D8b — Identidades de fantasma: verificadas, sin normalización necesaria

El enunciado pide expresamente en A.1 normalizar las identidades de fantasmas
antes de combinar archivos. La columna `fantasma` está declarada en
`src/esquema.py` con dominio categórico `{Blinky, Pinky, Inky, Clyde}` y la
auditoría reporta **0 violaciones**: los cuatro nombres llegan en su forma
canónica, sin variantes de mayúsculas ni espacios.

**Decisión.** No se aplica ninguna transformación, porque no hace falta.

**Por qué queda registrado.** La ausencia de normalización aquí es un
resultado medido, no un paso olvidado. Es llamativo porque otras columnas
categóricas de la misma fuente sí están corrompidas —
`direccion_fantasma` trae `" n"` (19,944 casos) y `estado_fantasma` trae
`nomral` y `vulnreable` (19,921) — así que la identidad podría haberlo
estado y no lo está. Si alguien pregunta por qué no normalicé identidades,
la respuesta es que las validé y estaban limpias.

### D9 — Coordenadas validadas contra el mapa, no solo contra el rango

**Decisión.** Se verifica el rango numérico y, aparte, que la celda sea
transitable en el mapa correspondiente.

**Por qué.** El enunciado pide validar coordenadas contra el mapa. Una
coordenada dentro de 0–14 puede caer sobre una pared, y ese sería un estado
imposible que el rango no detecta.

**Resultado.** Pac-Man: 1,228 estados fuera de rango, 1,658 con coordenada
nula, y **0 sobre pared**. Fantasmas: 4,915 fuera de rango, 6,635 nulos, **0
sobre pared**. Hallazgo útil: la corrupción de coordenadas es siempre por valor
centinela fuera de rango, nunca por reubicación a una pared. Eso significa que
la validación contra el mapa no aporta detecciones nuevas en este paquete, pero
queda implementada porque el enunciado la exige y porque la interfaz de
predicción la necesita para rechazar estados inválidos.

### D10 — `mapa_id` redundante: se descarta el de `games`

**Decisión.** Se conserva el `mapa_id` de `pacman_states` (la espina dorsal) y
se descarta la copia de `games`.

**Por qué.** Es una de las columnas redundantes que advierte el enunciado, y
las dos coinciden en los 138,234 estados. La verificación se repite dentro de
`integrar()` y **lanza excepción** si alguna vez deja de cumplirse: descartar
una columna a ciegas sería perder información sin saberlo.

### D11 — Integración: deduplicar antes de combinar, fantasmas en formato ancho

**Decisión.** Tres pasos en este orden: deduplicar cada fuente, pivotar los
cuatro fantasmas a formato ancho, y agregar los eventos de forma acumulativa.
Nunca dos `merge` seguidos sobre `(partida_id, turno)` con tablas de
granularidad distinta.

**Por qué.** Si se une primero, cada duplicado de `ghost_states` se multiplica
por cada duplicado de `pacman_states`. Y unir los fantasmas en formato largo
multiplicaría por cuatro las observaciones: es el producto cartesiano contra el
que advierte el enunciado.

**Resultado.** 138,234 filas × 51 columnas, clave `(partida_id, turno)` única.
Entrada = salida, cero estados descartados. Las cuatro uniones se hicieron con
`indicator` para distinguir "la clave no tuvo correspondencia" de "la
correspondencia existe pero el valor es nulo": **0 uniones sin
correspondencia** en las cuatro. Pruebas:
`test_la_integracion_no_multiplica_observaciones`,
`test_no_hay_uniones_sin_correspondencia` y
`test_pivote_conserva_las_posiciones_originales`, que compara 300 filas
originales contra el pivote por si un pivote mal hecho reasignara valores entre
fantasmas sin que el conteo de filas lo delate.

### D12 — Historia de eventos acumulada hasta `t`: por qué no es fuga

**Decisión.** Se construyen seis variables desde `game_events`:
`ev_comida_previos`, `ev_poder_previos`, `ev_fantasma_comido_previos`,
`ev_muerte_previos`, `ev_victoria_previos` y `ev_turnos_desde_muerte`.

**Por qué no es fuga.** `LEEME.md` establece que los eventos con
`turno_evento <= t` ya sucedieron cuando se observa el estado `t`. La etiqueta
mira hacia adelante, de `t+1` a `t+10`; estas variables miran hacia atrás, de
`0` a `t`. No comparten ni un turno. Conviene tenerlo escrito porque
`ev_muertes_previos` a primera vista parece derivada de la etiqueta, y no lo
es.

**Cómo se verifica.** `test_los_eventos_solo_miran_al_pasado` recalcula el
conteo acumulado con una implementación independiente (conteo directo por
turno) sobre 150 estados al azar y lo compara. Además
`test_la_historia_acumulada_es_monotona` comprueba que ninguna suma acumulada
decrezca, que sería la señal de que el orden por turno se rompió.

**Error corregido.** La primera versión usaba `cummax()` sobre una serie con
`NaN` en los turnos sin muerte, y `cummax` propaga `NaN` en esas posiciones:
`ev_turnos_desde_muerte` salía en `-1` incluso en partidas con dos muertes ya
registradas. Se corrigió rellenando con `-1` antes del `cummax`.
`test_turnos_desde_muerte_usa_centinela_coherente` fija el invariante: el
centinela `-1` aparece exactamente en los 56,444 estados con cero muertes
previas, y en ningún otro.

### D13 — Única conversión de tipo de la fase, y es deliberada

**Decisión.** `partida_id`, `turno` y `evento_id` pasan a entero en la
integración. Todo lo demás sigue como texto.

**Por qué.** La auditoría confirma 0 nulos y 0 violaciones en esas tres
columnas, y la clave tiene que ser comparable y ordenable para unir y para
acumular eventos por turno. Convertir cualquier otra columna exigiría decidir
antes qué hacer con sus valores alterados, y esa decisión es fase 2. La
conversión verifica que no se pierda ni un valor y lanza excepción si ocurre.

### D14 — Los campos finales no entran al dataset

`turnos_finales`, `puntuacion_final`, `vidas_finales`, `resultado_final` y
`semilla_simulacion` se cargan y se auditan, pero **no** se incorporan al
dataset integrado. El enunciado los prohíbe como entrada; arrastrarlos como
columna muerta solo crearía riesgo de que entren por descuido.
`test_los_campos_finales_no_entran_al_dataset` lo verifica.

### D15 — Variable objetivo: descripción, sin tocarla

138,234 estados en 1,530 partidas. 44,640 positivos y 93,594 negativos, sin
nulos: **tasa positiva 32.29%**.

**Consecuencia para la fase 3.** El desbalance es moderado, no severo. Un
clasificador base de clase mayoritaria alcanzaría **67.71% de Accuracy sin
aprender nada**, que es la referencia contra la que hay que leer toda métrica.
Justifica usar `class_weight='balanced'` y hace innecesario el sobremuestreo,
lo que además evita el riesgo de aplicarlo donde el enunciado lo prohíbe
(validación y prueba). `test_la_etiqueta_se_conserva_intacta` comprueba que la
etiqueta del dataset integrado es idéntica a la del origen en los 138,234
estados.

### D16 — Se fijaron las versiones realmente probadas

`requirements.txt` quedó con las versiones instaladas y probadas
(`pandas==3.0.5`, `scikit-learn==1.9.1`, `streamlit==1.68.0`, entre otras). La
primera versión del archivo fijaba `pandas==2.2.3` por costumbre, sin haberlo
probado, y el entorno real tenía 3.0.5 — donde `dtype=str` produce dtype `str`
y no `object`. Fijar una versión no probada es la causa más común de que el
proyecto no arranque en otra máquina.

### Lo que esta fase deja pendiente para la fase 2

- Normalizar las categorías y parsear los sufijos numéricos del patrón 1 y 2.
- Decidir, con conteo, si los valores centinela imposibles se corrigen o se
  tratan como faltantes.
- Separar el `-1` en bandera binaria más distancia nula.
- Imputar los nulos **dentro** del `Pipeline`, ajustado solo con entrenamiento.
- Particionar 70/15/15 por partida completa y congelar la partición.
- Decidir con evidencia si `turno` se conserva: es observable, pero el
  enunciado excluyó los estados cuya ventana no era observable por el límite de
  180 movimientos, y eso puede dejar una relación artificial entre `turno` y la
  etiqueta cerca del final de la partida.
- `game_metadata` queda integrado precisamente para descartarlo con evidencia
  cuantitativa en la selección de características, no por intuición.

### Estado de las pruebas

```
34 passed in 7.03s
  tests/test_carga.py        13  carga y validación estructural
  tests/test_dominios.py      9  validador de dominios y centinelas
  tests/test_integracion.py  12  deduplicación, pivote, uniones y anti-fuga
```

---

## 2026-12-11 · Cierre de la Fase 1 — Vista Datos

### Qué se hizo

La aplicación Streamlit con la vista Datos, que era el criterio de cierre que
faltaba de la Fase 1. Se ejecuta con `streamlit run app/main.py`. Siete pruebas
nuevas; la suite pasa a 41.

### D18 — La interfaz llama al mismo código que el reporte en disco

**Decisión.** Las vistas importan `src/carga.py`, `src/auditoria.py`,
`src/integracion.py` y `src/reportes.py`, los mismos módulos que usa
`ejecutar.py`. La vista no recalcula nada por su cuenta.

**Por qué.** Si la interfaz tuviera su propia implementación, podría mostrar
cifras distintas a las del reporte entregado y no habría forma de saber cuál
es la correcta. Compartiendo el código, una discrepancia es imposible por
construcción. Es el mismo principio que la rúbrica exige para la ingeniería
de características entre entrenamiento e inferencia, aplicado antes.

### D19 — Carga masiva por carpeta o por subida de archivos

**Decisión.** La vista acepta dos orígenes: una ruta del disco (por defecto
`data/raw/`) o los archivos subidos desde el navegador, que se copian a un
directorio temporal sin modificarlos.

**Por qué.** El requisito A pide permitir la carga masiva del paquete. Una
ruta fija solo funciona en la máquina de desarrollo; la subida permite que el
auxiliar cargue su propio paquete sin tocar el sistema de archivos. La copia
temporal preserva el contenido tal como llega, igual que `data/raw/`.

### D20 — El cache evita recalcular en cada interacción

**Decisión.** `app/estado.py` cachea la carga, auditoría e integración con
`st.cache_resource`, indexado por el directorio de origen.

**Por qué.** La corrida completa toma unos 8 segundos. Streamlit vuelve a
ejecutar el script entero ante cualquier interacción, así que sin cache cada
filtro o cada cambio de vista repetiría el pipeline y la aplicación sería
inusable.

### D21 — Las pruebas ejecutan la interfaz, no la describen

**Decisión.** `tests/test_app.py` usa el banco de pruebas de Streamlit
(`AppTest`) para ejecutar la aplicación de verdad y verificar tres cosas: que
renderiza sin excepciones con las cifras correctas, que una carpeta sin el
paquete reporta los seis archivos ausentes en lugar de interrumpirse, y que
una carpeta inexistente se reporta con un mensaje claro.

**Por qué.** El enunciado advierte que no se evalúa funcionalidad que solo se
describa sin evidencia ejecutable. Una prueba que arranca la aplicación y lee
sus métricas es esa evidencia, y además protege el comportamiento ante
errores de carga, que es un requisito explícito y el primero que se rompe al
refactorizar.

### Estado de las pruebas

```
41 passed in 13.20s
  tests/test_carga.py        13  carga y validación estructural
  tests/test_dominios.py      9  validador de dominios y centinelas
  tests/test_integracion.py  12  deduplicación, pivote, uniones y anti-fuga
  tests/test_app.py           7  la interfaz y su manejo de errores
```

### Fase 1 cerrada

Todos los criterios de cierre cumplidos. Lo que queda del requisito A.2
—tratamiento justificado de los defectos y reporte antes/después— es trabajo
de la Fase 2 por diseño, no un pendiente de esta.

---

## 2026-12-14 · Fase 2 — Limpieza determinista

### Qué se hizo

`src/limpieza.py` y el reporte antes/después. Se ejecuta con
`python ejecutar.py fase2`. 82,634 violaciones de dominio quedan en 0 sin
descartar una sola fila. Catorce pruebas nuevas; la suite pasa a 55.

### D22 — La frontera entre lo determinista y lo que ajusta parámetros

**Decisión.** En `limpieza.py` vive solo lo que no mira la distribución de los
datos: normalizar categorías, corregir erratas, extraer el número de `"5
turnos"`, traducir `"Sí"` a `1`, marcar imposibles como faltantes, separar el
centinela. La imputación, el escalado y la codificación **no** están aquí: van
dentro del `Pipeline` de scikit-learn.

**Por qué.** Ninguna operación de este módulo ajusta un parámetro a partir de
los datos, así que el resultado de limpiar una fila no depende de las demás.
Esa propiedad es la que permite aplicar esta etapa sobre el conjunto completo
**antes** de particionar sin cometer fuga. Imputar aquí, en cambio, usaría la
mediana del conjunto entero —validación y prueba incluidas— y es la fuga más
común y más difícil de detectar a simple vista.

`test_la_limpieza_no_ajusta_parametros_a_los_datos` lo verifica: limpia una
muestra de 3,000 filas por separado y comprueba que da exactamente el mismo
resultado que limpiar el total. Si alguna operación usara una estadística
global, la prueba fallaría.

### D23 — Los valores imposibles se marcan como faltantes, no se descartan

**Decisión.** Un valor fuera del dominio declarado pasa a nulo; la fila se
conserva.

**Por qué.** Un estado con `vidas = -5` tiene correctas las otras cincuenta
columnas, y descartarlo perdería esa información. Además el imputador hace
falta igual para los 27,824 nulos legítimos del paquete, así que tratar los
imposibles como faltantes no agrega maquinaria nueva. Son 16,932 valores
marcados sobre 138,234 filas.

### D24 — Las categorías se normalizan contra el dominio, no con reglas a mano

**Decisión.** La comparación es insensible a mayúsculas contra el dominio
declarado en `esquema.py`, y el valor se reemplaza por la forma canónica del
diccionario.

**Por qué.** La alternativa era decidir columna por columna si va en minúsculas
o mayúsculas, y eso se equivoca: `estrategia` es minúscula (`evasivo`) pero
`direccion` es mayúscula (`N`, `S`, `O`, `E`). Comparando contra el dominio, la
forma correcta la dicta el diccionario y no hay reglas sueltas que mantener.
Son 53,678 categorías normalizadas.

Las erratas (`nomral`, `vulnreable`) se corrigen **antes** de comparar. Si no,
caerían como categoría inválida y se perdería un dato recuperable.

### D25 — No confundir un extremo válido con un error

**Decisión.** Solo se marca lo que cae fuera del dominio **declarado**. Las
columnas sin máximo declarado (`dist_min_registrada`, `puntuacion`,
`comida_restante`) conservan sus valores altos.

**Por qué.** El LEEME advierte expresamente: *"No confunda un valor extremo
válido con un error."* Un umbral estadístico propio (descartar más allá de tres
desviaciones, por ejemplo) habría borrado datos legítimos y además habría
introducido un parámetro ajustado a los datos, rompiendo D22.
`test_no_marca_como_error_un_extremo_valido` fija el invariante.

### D26 — `dist_comida` no tiene ni un centinela: no se crea la bandera

**Hallazgo.** El valor `-1` **no aparece ni una vez** en `dist_comida`, y
`comida_restante == 0` tampoco ocurre en ninguna de las 1,530 partidas. Ninguna
partida llega a limpiar el mapa de comida.

**Decisión.** No se crea la bandera `sin_comida`.

**Por qué.** Sería una columna constante en cero: no aporta información y solo
agrega ruido a la selección de características. El centinela sigue declarado en
el código por si el conjunto privado sí lo trae, y en ese caso la bandera se
crea sola.

### D27 — El centinela de `dist_pildora` es coherente, y recupera información

**Hallazgo.** 499 estados con `-1`: 493 escritos como número y 6 como
`"-1 bloques"`. Esos 6 se habrían perdido si el parseo del sufijo no corriera
antes de leer el centinela.

**Verificación.** De los 499, los 485 que tienen `pildoras_restantes` conocido
valen todos 0, y hay **cero** casos contrarios (`pildoras_restantes == 0` sin
centinela). En los 14 restantes `pildoras_restantes` es nulo, de modo que el
centinela **recupera** información que el nulo escondía.

**Por qué importa.** Es el argumento concreto de por qué tratar `-1` como dato
ausente habría sido un error: no es ruido, es un hecho del juego verificable
contra otra columna. `test_el_centinela_es_coherente_con_las_pildoras_restantes`
lo deja probado.

### Resultado

| Operación | Valores |
| --- | --- |
| Categorías normalizadas | 53,678 |
| Números recuperados de formatos mixtos | 6,495 |
| Booleanos textuales traducidos | 5,529 |
| Centinelas separados en bandera | 499 |
| Imposibles marcados como faltantes | 16,932 |
| **Violaciones de dominio** | **82,634 → 0** |
| Filas descartadas | 0 |
| Nulos que ya venían en el paquete | 27,824 |

### Estado de las pruebas

```
55 passed
  tests/test_carga.py        13
  tests/test_dominios.py      9
  tests/test_integracion.py  12
  tests/test_app.py           7
  tests/test_limpieza.py     14  limpieza, ausencia de fuga y centinelas
```

### Siguiente

Particiones 70/15/15 por partida completa.

---

## 2026-12-14 · Fase 2 — Particiones por partida completa

### Qué se hizo

`src/particiones.py`, el reparto congelado en disco y la validación cruzada
agrupada. Nueve pruebas nuevas; la suite pasa a 64.

### D28 — El reparto es por partida completa, nunca por filas

**Decisión.** La unidad que se reparte es la partida, no el estado.

**Por qué.** Los estados de una misma partida son consecutivos y se parecen
muchísimo entre sí: el turno 41 y el 42 difieren en una posición. Si unos
cayeran en entrenamiento y otros en prueba, el modelo se estaría evaluando
sobre situaciones que prácticamente ya vio, y la métrica saldría optimista sin
que nada lo delate. El enunciado lo exige y la rúbrica le asigna un punto
propio.

`test_ninguna_partida_aparece_en_dos_conjuntos` recorre las 1,530 partidas y
verifica que cada una esté en un solo conjunto.

### D29 — Estratificar por el decil de tasa de positivos de cada partida

**Problema medido.** La tasa de positivos varía mucho de una partida a otra:
media 0.376 con desviación 0.146. Con un reparto puramente aleatorio por
partida, la prueba quedaba en 0.3154 frente a 0.3243 en entrenamiento —casi un
punto porcentual— y el valor exacto cambiaba con la semilla. Lo comprobé con
tres semillas antes de decidir.

**Decisión.** Se estratifica por el decil de tasa de positivos de la partida.

**Por qué no es fuga.** La estratificación usa una propiedad **agregada de la
partida**, que es exactamente la unidad que se reparte; no mira ningún estado
individual ni mueve estados entre conjuntos. Es el mismo principio que usa
`StratifiedKFold` cuando estratifica por clase.

**Resultado.** La diferencia máxima entre conjuntos baja de 0.009 a **0.0025**.

| Conjunto | Partidas | Estados | % | Tasa positiva |
| --- | --- | --- | --- | --- |
| entrenamiento | 1,070 | 96,599 | 69.88 | 0.3224 |
| validación | 230 | 20,811 | 15.05 | 0.3249 |
| prueba | 230 | 20,824 | 15.06 | 0.3233 |

Las proporciones de estados no caen exactas en 70/15/15 porque el reparto es
por partida y las partidas tienen entre 32 y 180 estados. La desviación es
menor a 0.15 puntos.

### D30 — El reparto se congela en disco

**Decisión.** La asignación se guarda en `data/processed/particiones.parquet` y
a partir de ahí es la única fuente de verdad.

**Por qué.** Las cuatro etapas experimentales deben compararse sobre las mismas
particiones. Si cada corrida reparticionara, las diferencias entre etapas
incluirían el ruido del reparto y no se sabría cuánto del cambio viene de la
mejora y cuánto de que tocaron otras partidas.
`test_la_misma_semilla_da_el_mismo_reparto` y
`test_el_reparto_congelado_en_disco_coincide` lo fijan.

### D31 — `StratifiedGroupKFold` para la validación cruzada

**Decisión.** Tres pliegues, agrupados por `partida_id` y estratificados por la
etiqueta.

**Por qué esa combinación.** Agrupar evita la fuga dentro del entrenamiento, y
estratificar evita que un pliegue salga con una tasa de positivos muy distinta
y su métrica sea incomparable con la de los otros. Se usa `shuffle=False`
porque el orden de las filas ya está fijado por el dataset en disco, de modo
que el resultado es determinista sin depender de otra semilla.

`test_la_validacion_cruzada_agrupa_por_partida` verifica, pliegue por pliegue,
que ninguna partida caiga en ambos lados y que los dos valores de la etiqueta
estén presentes.

### Error corregido

El bloque `particiones` del `config.yaml` también trae `agrupar_por:
partida_id`, que no es una proporción. El reporte intentaba formatearlo como
porcentaje y reventaba. Ahora `dividir()` toma solo las tres claves de conjunto
y además valida que sumen 1.

### Estado de las pruebas

```
64 passed
  tests/test_carga.py         13
  tests/test_dominios.py       9
  tests/test_integracion.py   12
  tests/test_app.py            7
  tests/test_limpieza.py      14
  tests/test_particiones.py    9  reparto por partida, equilibrio y CV agrupada
```

---

## 2026-12-15 · Fase 2 — EDA sobre entrenamiento, laberinto e identidades

### Qué se hizo

`src/eda.py` (cálculo del análisis exploratorio), `src/laberinto.py` (celdas
transitables, Manhattan y BFS precomputado) y la reconstrucción por identidad
en `limpieza.py`. Catorce pruebas nuevas; la suite pasa a 78.

### D32 — El EDA se calcula solo sobre entrenamiento

**Decisión.** Todas las funciones de `eda.py` reciben el conjunto de
entrenamiento y ninguna toca validación ni prueba.

**Por qué.** El enunciado lo exige para el EDA que guía decisiones del modelo.
Mirar validación para decidir qué variables conservar contaminaría esa decisión
con datos que después se usan para medir, y la métrica final dejaría de ser una
estimación honesta del desempeño en datos nuevos.

### D33 — Hallazgo: tres identidades algebraicas exactas

La matriz de correlaciones mostró tres pares con |r| ≥ 0.999. No eran
correlaciones altas: eran **igualdades**.

| Identidad | Total | Incumplimientos |
| --- | --- | --- |
| `vidas + ev_muerte_previos` | 3 (vidas iniciales) | 0 |
| `pildoras_restantes + ev_poder_previos` | 4 (píldoras del mapa) | 0 |
| `comida_restante + ev_comida_previos` | comida inicial del mapa | 0 |

Se cumplen en los 138,234 estados, sin una sola excepción.

**Consecuencia 1 — redundancia.** Tres de las seis variables de historia que
construí en la Fase 1 no aportan información nueva: son el complemento
aritmético de una columna de estado. Conservar ambas infla la dimensionalidad
sin ganancia. La decisión de cuál lado conservar se toma en la selección de
características, con la comparación con y sin ellas.

**Consecuencia 2 — recuperación exacta.** Un faltante en `vidas` se puede
**calcular**, no estimar. Se recuperaron 6,771 valores:

| Columna | Faltantes | Recuperados |
| --- | --- | --- |
| `vidas` | 1,658 | 1,658 |
| `pildoras_restantes` | 3,455 | 3,455 |
| `comida_restante` | 1,658 | 1,658 |

Las tres columnas quedan sin un solo nulo.

**Por qué no es fuga.** El total de cada identidad no sale de una estadística
del conjunto: `vidas_iniciales` está en el propio estado, y las píldoras y la
comida inicial salen de `maze_layouts.json`. No se mira ni un dato de
validación ni de prueba.

`test_el_valor_recuperado_es_el_verdadero` oculta a propósito 2,000 valores
conocidos y comprueba que la reconstrucción devuelve exactamente los
originales. Esa es la diferencia entre recuperar y estimar.

### D34 — La comida inicial sale del mapa, no de los datos

**Fórmula.** `comida_inicial = celdas transitables − 4 píldoras − 5 posiciones
iniciales` (Pac-Man y los cuatro fantasmas, que no tienen comida debajo).

Reproduce exactamente los totales observados en los cinco mapas: 83, 81, 81,
82, 82.

**Por qué importa que salga del JSON.** Si la hubiera derivado de los datos
—tomando el máximo de la suma observada—, la reconstrucción dependería del
conjunto y habría que justificar que no hay fuga. Saliendo del archivo de
mapas, la discusión no existe.

### D35 — `ev_victoria_previos` es constante en cero

Ningún estado etiquetado tiene una victoria previa, y es lógico: una victoria
termina la partida. La columna no aporta nada. No la elimino aquí sino en la
selección de características, para que el descarte quede respaldado por la
evidencia que exige la rúbrica en lugar de por una corazonada.

### D36 — El BFS se precomputa por mapa

Cada mapa tiene 195 celdas, unas 90 transitables. Calcular BFS por fila sobre
138,234 estados por cuatro fantasmas sería inviable; se precomputa una vez por
mapa la matriz completa de distancias entre celdas transitables y cada consulta
pasa a ser un acceso a memoria.

Los cinco mapas resultaron **conexos**: no hay celdas inalcanzables, así que el
centinela `SIN_CAMINO` solo aparece cuando una coordenada falta o cae fuera del
laberinto. Eso simplifica la representación y queda verificado por prueba.

También se verifica por prueba que el BFS nunca sea menor que Manhattan (que es
su cota inferior), que sea simétrico, que respete las paredes y que **no existan
túneles de borde**, como fija el enunciado.

### Hallazgos del EDA para la interpretación

**Dificultad por mapa.** M04 es claramente más letal: tasa 0.4075 contra
0.2976–0.3239 del resto. Rango de 0.11.

| Mapa | Estados | Partidas | Tasa positiva |
| --- | --- | --- | --- |
| M04 | 15,468 | 216 | 0.4075 |
| M01 | 19,371 | 214 | 0.3239 |
| M02 | 20,496 | 212 | 0.3063 |
| M05 | 20,933 | 217 | 0.2980 |
| M03 | 20,331 | 211 | 0.2976 |

**Dificultad por estrategia.** También un rango de 0.11, y con lectura clara:
`recolector` (0.3791) persigue comida ignorando fantasmas, mientras que
`hibrido` (0.2661) equilibra y muere mucho menos.

**Variables que más separan las clases** (d de Cohen):
`dist_min_registrada` −1.177, `fantasmas_cercanos` +0.901, `inky_y` −0.895,
`tiempo_poder` −0.543. Coherente con el problema: lo que mata es tener un
fantasma cerca y no tener poder activo.

**El ruido declarado es ruido, y ahora hay número.** El efecto de las siete
columnas de `game_metadata` va de 0.0028 a 0.0166, es decir prácticamente cero
frente al 1.177 de la mejor variable. Esa es la evidencia cuantitativa que pide
la rúbrica para descartarlas.

### Estado de las pruebas

```
78 passed
  tests/test_carga.py         13
  tests/test_dominios.py       9
  tests/test_integracion.py   12
  tests/test_app.py            7
  tests/test_limpieza.py      14
  tests/test_particiones.py    9
  tests/test_laberinto.py      9  geometria, BFS, paredes y bordes
  tests/test_identidades.py    5  identidades exactas y recuperacion
```

### Siguiente

La vista Exploración y después las características con Manhattan y BFS.

---

## 2026-12-15 · Fase 2 — Características y selección

### Qué se hizo

`src/caracteristicas.py` (Manhattan y BFS a cada fantasma más seis variables
derivadas), `src/seleccion.py` y la vista Exploración. Veintisiete pruebas
nuevas; la suite pasa a 116. Con esto la Fase 2 queda cerrada.

### D37 — El constructor de características no tiene estado ajustado

**Decisión.** `ConstructorCaracteristicas` es un transformador de scikit-learn
cuyo `fit` no aprende nada: todo sale del estado observado y de
`maze_layouts.json`.

**Por qué.** B.2 exige reutilizar exactamente la misma transformación en
entrenamiento e inferencia. Si el constructor ajustara algo —una media, un
umbral—, habría que persistir ese estado y garantizar que se aplica igual al
predecir. Sin estado ajustado, el problema no existe: la transformación es una
función pura del estado y del mapa.

Incluso el umbral de `amenazas_cercanas` sale de la mecánica, no de los datos:
la ventana de la etiqueta son diez turnos y un fantasma avanza como mucho una
celda por turno, así que a tres celdas alcanza a Pac-Man con holgura.

`test_una_fila_sola_da_el_mismo_resultado_que_el_lote` toma 40 estados, los
transforma de uno en uno —como hará la interfaz— y comprueba que coincide con
el lote completo.

### D38 — Manhattan frente a BFS: gana BFS en las cinco comparaciones

El enunciado pide implementar ambas y compararlas. Medido sobre entrenamiento
con diferencia de medias estandarizada:

| Objetivo | d Manhattan | d BFS | Gana |
| --- | --- | --- | --- |
| blinky | −0.635 | −0.681 | BFS |
| pinky | −0.456 | −0.466 | BFS |
| inky | −0.961 | −1.022 | BFS |
| clyde | −0.751 | −0.775 | BFS |
| mínimo | −1.076 | −1.171 | BFS |

**Lectura.** Respetar las paredes aporta siempre, y la ventaja no es enorme
porque en el 60% de los estados ambas coinciden: la brecha es cero cuando no
hay pared de por medio. Donde sí la hay, la diferencia llega a 20 celdas.

Esa brecha resultó informativa por sí misma: `brecha_bfs_manhattan` tiene
d = −0.717. Cuanto más obliga a rodear el laberinto, menos probable es morir.

### D39 — Las características nuevas y cuál funcionó

Se construyeron seis además de las ocho distancias. Resultado medido:

| Variable | d de Cohen | Veredicto |
| --- | --- | --- |
| `bfs_min_no_vulnerable` | −1.285 | **La mejor variable del dataset** |
| `amenazas_cercanas` | +0.838 | Fuerte |
| `brecha_bfs_manhattan` | −0.717 | Moderada |
| `sin_amenaza` | −0.481 | Moderada |
| `prop_comida_restante` | −0.146 | Débil |
| `vecinos_transitables` | −0.040 | Prácticamente nula |

`bfs_min_no_vulnerable` supera a `dist_min_registrada` (1.177), que es la
variable que el propio simulador expone. La razón es la que anticipé al
planificar: `dist_min_registrada` no distingue vulnerabilidad, y un fantasma
vulnerable cerca no es una amenaza sino una oportunidad.

**Lo que no funcionó.** `vecinos_transitables` es una de las que sugiere el
enunciado y resultó inútil (d = 0.040), porque el laberinto es casi todo
pasillo: la media de vecinos es 2.01 y apenas varía. Lo dejo construido y
reportado en lugar de borrarlo, porque el resultado negativo también es
evidencia.

### D40 — Representación de lo ausente: bandera más nulo, nunca un número grande

B.2 pide tratar correctamente los estados sin recurso o sin fantasmas y
documentar la representación elegida.

- Coordenada faltante → distancia nula. No se inventa una posición.
- Ningún fantasma no vulnerable localizado → bandera `sin_amenaza` más
  distancia nula.
- Celda sin camino o fuera del laberinto → nulo.

**Por qué no un número grande.** Poner 999 afirmaría que hay una amenaza muy
lejos, cuando lo cierto es que no se sabe de ninguna. El modelo aprendería esa
mentira. La bandera separa las dos cosas: "no hay amenaza" es un hecho,
"no sé dónde está" es ausencia de información.

Es la misma pareja que usé con el centinela `-1` de `dist_pildora`, por
coherencia.

### D41 — El ruido declarado como grupo de control, y un sesgo que destapó

**Decisión.** Los umbrales de selección no se eligen a dedo: son el máximo que
alcanza cada medida entre las siete columnas que el diccionario declara
irrelevantes. Una variable se conserva si supera a ese ruido conocido en al
menos una de las tres medidas, y se descarta solo si falla en las tres.

**El hallazgo.** La primera versión usaba solo información mutua y descartó
`tiempo_poder`, que tiene un efecto de 0.543. Al revisar por qué, apareció esto:

| Columna de ruido | Valores distintos | Info. mutua | Efecto real |
| --- | --- | --- | --- |
| `codigo_sesion` | 1,068 | 0.0392 | 0.012 |
| `ruido_aleatorio` | 1,070 | 0.0396 | 0.014 |
| `volumen` | 101 | 0.0040 | 0.003 |
| `resolucion` | 3 | 0.0058 | — |

Es el **sesgo al alza del estimador de información mutua con variables
continuas de alta cardinalidad**: a más valores distintos, más MI espuria. Dos
columnas sin ninguna señal real alcanzaban 0.039, diez veces más que `volumen`,
que es igual de irrelevante.

Usar ese máximo como corte único habría descartado variables con señal clara.
Por eso se exigen las tres medidas. Y por eso tener el ruido declarado dentro
del análisis vale más que descartarlo de entrada: sirvió de control y destapó
un problema del método.

### D42 — Verificación automatizada de lo suministrable por la interfaz

B.3 exige que el modelo final use solo variables que la interfaz pueda
suministrar. `SUMINISTRABLES_POR_LA_INTERFAZ` declara qué pedirá la vista de
Predicción, y `verificar_suministrables` comprueba que cada variable conservada
o la introduce el usuario o la calcula el constructor a partir de lo
introducido. Si alguna no lo fuera, `seleccionar` **lanza excepción**.

De las 48 conservadas, 32 las introduce el usuario y 16 las deriva el
constructor.

Es fácil descubrir este requisito cuando ya no se puede rehacer, así que
conviene que falle temprano y solo.

### Resultado de la selección

| Decisión | Columnas | Motivo |
| --- | --- | --- |
| Conservadas | 48 | Superan al ruido declarado en al menos una medida |
| Metadato | 1 | `partida_id`, trazabilidad, no predictor |
| Prohibida | 1 | `pierde_vida` es la etiqueta, no una entrada |
| Redundantes | 3 | Identidad aritmética con una columna conservada |
| Ruido declarado | 7 | Efecto del orden del ruido, medido |
| Constantes | 2 | `vidas_iniciales`, `ev_victoria_previos` |
| Sin señal | 6 | Direcciones y `sin_pildora` |

Las seis sin señal son `direccion` y las cuatro `*_dir` —una dirección
instantánea dice poco frente a las posiciones y distancias— y `sin_pildora`,
que marca solo 499 estados de 138,234. Tratar el `-1` como hecho y no imputarlo
sigue siendo correcto; lo que la medición dice es que la bandera resultante no
predice.

### Estado de las pruebas

```
116 passed
  tests/test_carga.py           13
  tests/test_dominios.py         9
  tests/test_integracion.py     12
  tests/test_app.py              7
  tests/test_limpieza.py        14
  tests/test_particiones.py      9
  tests/test_laberinto.py        9
  tests/test_identidades.py      5
  tests/test_eda.py             14
  tests/test_caracteristicas.py 13  distancias, ausencias y consistencia
  tests/test_seleccion.py       11  fuga, interfaz y evidencia cuantitativa
```

### Fase 2 cerrada

Limpieza, particiones, EDA, ingeniería y selección completas. Queda pendiente
de B.3 la comparación de modelos con y sin selección, que necesita modelos: se
resuelve en la Fase 3 como las etapas experimentales E2 contra E3.

---

## 2026-12-15 · Revisión de cumplimiento antes del commit

Repaso del enunciado punto por punto sobre lo construido. Aparecieron tres
cosas que corregir; ninguna cambia una cifra, pero las tres habrían sido
preguntas incómodas en la auditoría.

### D43 — Una función que decía evitar un aviso y no hacía nada

**El problema.** `_vacio_a_nan` tenía como docstring "evita el aviso de nanmin
cuando una columna es toda NaN" y por cuerpo `return a`. No evitaba nada. Por
eso la corrida en Windows mostraba tres `RuntimeWarning: All-NaN slice
encountered`.

La causa de fondo: el aviso de `np.nanmin` se emite por el módulo `warnings`,
no por el estado de punto flotante, así que envolverlo en `np.errstate` —que es
lo que había— no lo silencia. Dos mecanismos distintos.

**Corrección.** `_minimo_ignorando_nulos` calcula el mínimo sustituyendo nulos
por infinito, tomando el mínimo corriente y reponiendo el nulo al final. Mismo
resultado, sin aviso, y la intención queda explícita: *una columna sin ningún
fantasma localizado no tiene mínimo*.

`test_transformar_no_emite_advertencias` convierte cualquier advertencia en
error sobre 20,000 estados. Si alguien vuelve a calcular el mínimo sin
contemplar ese caso, la prueba falla.

**Por qué importa más que el ruido en pantalla.** Silenciar un aviso con un
mecanismo que no corresponde deja la impresión de que el caso está tratado
cuando no lo está. Aquí el resultado era correcto por casualidad —`np.nanmin`
devuelve NaN, que es lo que se quería—, pero la próxima vez podría no serlo.

### D44 — La identidad del fantasma se normalizaba tarde

A.1 pide "normalizar las identidades de fantasmas [...] antes de combinar
archivos". Lo que había normalizaba el **nombre de la columna resultante**
(`f.lower()`), no la identidad.

**Por qué no es lo mismo.** Si llegaran `"Pinky"` y `"PINKY"`, el pivot
generaría dos columnas y al pasar ambas a minúsculas colisionarían entre sí.
En el paquete recibido los cuatro nombres vienen consistentes —se verificó: 
exactamente cuatro valores distintos— así que no había daño, pero la propiedad
que el enunciado pide no estaba implementada.

**Corrección.** `normalizar_identidad` compara sin distinguir mayúsculas ni
espacios contra `esquema.FANTASMAS` y devuelve el nombre canónico. Una
identidad que no corresponda a ningún fantasma declarado se informa en
`ReporteIntegracion.identidades_de_fantasma` y se excluye del pivot, en lugar
de inventar una columna `fantasmita_x` en silencio.

**Verificación.** Dos pruebas con datos construidos a propósito: tres
escrituras de Blinky deben caer en una sola columna, y un nombre inventado debe
reportarse sin pivotarse. Tras el cambio, la Fase 1 produce las mismas 138,234
filas × 51 columnas: era una corrección defensiva, no un arreglo de cifras.

### D45 — La calidad por fuente también vive en Exploración

B.1 enumera como mínimo de la vista de exploración "dimensiones, tipos,
frecuencia de valores faltantes y duplicados **por fuente**". Eso estaba en la
vista Datos, que es donde corresponde por flujo de trabajo, pero no en
Exploración.

Se agregó a Exploración un bloque compacto con la auditoría de los seis
archivos, rotulado como el estado previo a la integración, junto al análisis del
conjunto ya integrado. No es duplicación gratuita: son dos preguntas distintas
—de dónde venía cada nulo, y cómo quedó el conjunto con el que se entrena— y
una vez unidas las fuentes en un estado por fila la primera ya no se puede
responder.

### Repaso del resto

| Requisito del enunciado | Estado |
| --- | --- |
| Copia sin modificaciones de las entradas | `data/raw/` nunca se escribe; SHA-256 por archivo |
| Carga masiva de CSV UTF-8 y JSON | Carpeta o subida de archivos desde la vista Datos |
| Validar claves, cardinalidades y referencias | 13 indicadores de integridad, todos limpios |
| Eventos sin producto cartesiano | Agregación acumulada; 138,234 estados antes y después |
| `partida_id` y `turno` para trazabilidad | Conservados; `partida_id` como metadato, no predictor |
| Los `-1` no son errores automáticos | Tratados como centinela; 14 casos recuperan información |
| Parámetros estadísticos solo con entrenamiento | La limpieza es determinista; lo ajustado llega en la fase 3 |
| Información observable en t únicamente | Campos finales y `semilla_simulacion` nunca se incorporan |
| Modelo final solo con variables de la interfaz | Verificado automáticamente; falla temprano si no se cumple |

### Estado de las pruebas

```
119 passed, 0 warnings
```

Dos más que antes de la revisión: las de normalización de identidades. Y una
más por la de advertencias, que es la que impide que D43 vuelva a pasar.

---

## 2026-12-15 · Fase 3 — Entrenamiento y experimentación

Tres clasificadores sobre cuatro etapas acumulativas: 21 configuraciones
evaluadas con validación cruzada agrupada de tres pliegues, registradas una por
fila en `experimentos/registro.csv` con configuración, semilla, tiempo y las
cinco métricas. Doce pruebas nuevas; la suite pasa a 131.

### D46 — El modelo se mantiene fijo al comparar etapas; el ajuste va solo en E4

**Decisión.** E1, E2 y E3 corren con la configuración base de cada familia. El
recorrido de hiperparámetros ocurre únicamente en E4.

**Por qué.** C.2 pide comparar cuatro etapas y además evaluar al menos tres
configuraciones por modelo. Son dos exigencias distintas y mezclarlas arruina
la primera: si al pasar de E2 a E3 cambiaran a la vez los datos y los
hiperparámetros, la diferencia medida no sería atribuible a ninguna de las dos
cosas. Las etapas mueven los datos con el modelo quieto; E4 es literalmente
"ingeniería de características más ajuste", así que es donde corresponde mover
los hiperparámetros.

### D47 — La frontera entre lo determinista y lo ajustado

Esta es la decisión de arquitectura que sostiene el criterio de fuga.

`limpieza.py` y `caracteristicas.py` son deterministas: el resultado para un
estado no depende de qué otros estados se hayan visto, así que pueden aplicarse
al conjunto completo sin riesgo. Una mediana, una media o la lista de
categorías conocidas son otra cosa: son **parámetros ajustados a partir de
datos**, y C.1 exige que se ajusten "exclusivamente dentro del entrenamiento".

Cumplir eso con disciplina manual es frágil. Aquí se cumple por construcción:
todo parámetro ajustado vive dentro de un `Pipeline` de scikit-learn que recibe
`fit` solo con el pliegue de entrenamiento y `transform` con lo demás. No hay
forma de colar una estadística del conjunto equivocado sin reescribir la
estructura.

**Verificación con números, no con afirmaciones.**
`test_el_imputador_se_ajusta_solo_con_entrenamiento` compara las medianas que
el imputador aprendió contra las medianas reales del entrenamiento y contra las
del conjunto completo, y exige además que al menos una difiera: si coincidieran
todas, la prueba pasaría sin demostrar nada.

### D48 — Ninguna técnica de remuestreo

El desbalance (32.3% positivos) se trata con `class_weight`, que es un
parámetro del modelo, no una modificación de los datos.

**Por qué así.** C.1 prohíbe sobremuestrear validación y prueba. Cumplirlo con
SMOTE o similar exigiría acordarse de aplicarlo solo de un lado en cada pliegue.
Al no remuestrear en absoluto, la prohibición no admite siquiera la posibilidad
de incumplirse.

### D49 — Resultados: las cuatro etapas, F1 de validación cruzada

| Modelo | E1 | E2 | E3 | E4 |
| --- | --- | --- | --- | --- |
| Árbol de decisión | 0.7063 | 0.7094 | 0.7130 | 0.7165 |
| Regresión logística | 0.7181 | 0.7293 | 0.7293 | 0.7334 |
| Random Forest | 0.7195 | 0.7247 | 0.7306 | **0.7447** |

ROC-AUC, mismo orden: el Random Forest va de 0.8860 a 0.9033.

**Base mayoritaria:** exactitud 0.6751, F1 0.0000, ROC-AUC 0.5. Predice siempre
"no pierde vida": acierta en todos los negativos y no detecta ni un positivo.
Su exactitud alta y engañosa es la razón de comparar por F1 y ROC-AUC sobre la
clase positiva y no por exactitud.

**Mejor configuración:** E4 · Random Forest · RF-grande (300 árboles,
`max_depth=None`, `max_leaf_nodes=1024`, `class_weight="balanced_subsample"`),
F1 0.7447 y ROC-AUC 0.9033 en validación cruzada; 0.7475 y 0.9078 sobre
validación.

**La mejora es monótona en los tres modelos.** Cada capa de trabajo aporta algo
y ninguna empeora. Eso no estaba garantizado.

### D50 — Lo que la selección de características aporta, y lo que no

Es la comparación con y sin selección que exige B.3: E2 contra E3.

| Modelo | E2 sin selección | E3 con selección | Diferencia |
| --- | --- | --- | --- |
| Árbol de decisión | 0.7094 | 0.7130 | +0.0036 |
| Regresión logística | 0.7293 | 0.7293 | −0.0000 |
| Random Forest | 0.7247 | 0.7306 | +0.0059 |

**Lectura honesta: la selección no compra exactitud.** Las diferencias están
dentro de la desviación entre pliegues (±0.007 a ±0.015), así que no se puede
afirmar que mejore el rendimiento.

Lo que sí compra es otra cosa, y es medible: las variables de entrada bajan de
50 a 32, las columnas tras codificar de 100 a 59, y el ajuste del Random Forest
de 11.1 s a 7.5 s. **Mismo rendimiento con poco más de la mitad de las
variables.** Un modelo más chico es más fácil de defender, más rápido de
reentrenar y exige menos campos en la interfaz de predicción, que es un
requisito real de la fase 4.

Ese es el argumento para conservar la selección, y no un aumento de métrica que
los datos no respaldan.

### D51 — La ponderación de clases mueve el umbral, no mejora la discriminación

El hallazgo más útil de la experimentación, y no lo buscaba.

| Configuración | F1 | ROC-AUC |
| --- | --- | --- |
| LR-base (`class_weight="balanced"`) | 0.7333 | 0.8941 |
| LR-sin-peso (`class_weight=None`) | 0.7136 | **0.8940** |
| RF-base (`balanced`) | 0.7327 | 0.8956 |
| RF-sin-peso (`None`) | 0.7197 | **0.8989** |

El ROC-AUC es prácticamente idéntico con y sin ponderación —en el Random Forest
es incluso **mejor sin ella**—, mientras que el F1 cae casi dos puntos.

**Interpretación.** El ROC-AUC mide qué tan bien el modelo *ordena* los estados
por riesgo, y eso no cambia con la ponderación. El F1 se mide en un punto de
corte fijo, 0.5. Lo que hace `class_weight` es desplazar las probabilidades
para que ese corte caiga en mejor lugar; no enseña al modelo a distinguir mejor.

**Consecuencia para la fase 4.** Si lo que la ponderación hace es mover el
umbral, entonces elegir el umbral explícitamente sobre validación —que es lo que
C.3 pide— debería lograr lo mismo o más, y además deja la decisión a la vista en
vez de escondida en un hiperparámetro. Es exactamente el trabajo que sigue.

### D52 — Evidencia cuantitativa de que la limpieza sirvió

Un número que no esperaba y que vale como prueba directa: las columnas tras
codificar bajan de **138 en E1 a 100 en E2**, con el mismo conjunto de
variables de entrada.

Son 38 columnas espurias que existían solo porque `"nomral"` y `"normal"` eran
categorías distintas, y `"Sí"`/`"No"` convivían con `0`/`1`. La limpieza las
colapsa. No es una métrica de rendimiento: es la constatación medible de que el
trabajo de la fase 2 corrigió lo que decía corregir.

### Lo que no funcionó, dicho completo

- `AD-poco-profundo` (profundidad 6, 32 hojas): F1 0.6966, el peor árbol. Le
  falta capacidad.
- `AD-profundo` (sin límite de profundidad, 512 hojas): F1 0.7125 pero el peor
  ROC-AUC de los árboles, 0.8629. Más capacidad y peor ordenamiento: sobreajuste
  de libro.
- `AD-hojas-grandes` (sin ponderación): F1 0.6823, el más bajo de las 21
  configuraciones.
- `LR-base` tarda 80.9 s en ajustar y `LR-C-0.01` solo 10.4 s con F1
  equivalente. Menos regularización hace converger a `saga` mucho más despacio
  sin ganar nada.

### Estado de las pruebas

```
131 passed
  ... (las 119 anteriores)
  tests/test_experimentos.py  12  fuga, particiones constantes, base y reproducibilidad
```

---

## 2026-12-15 · Auditoría de cumplimiento tras la fase 3

Repaso completo contra el enunciado con verificaciones ejecutadas, no de
memoria. Dos hallazgos que valen la pena y un entregable que faltaba reportar
como pendiente.

### D53 — `dist_min_registrada` no es información futura

**Por qué lo revisé.** Es la variable provista con más señal (d = 1.177) y el
diccionario la describe como "distancia BFS **registrada** al fantasma más
cercano". Esa palabra admite dos lecturas: la distancia en el instante t, o el
mínimo acumulado a lo largo de la partida. La segunda sería información futura
y descalificaría el modelo entero.

**Cómo lo resolví: dos comprobaciones independientes.**

1. Coincide exactamente con nuestro `bfs_min`, calculado desde cero con el
   laberinto, en el **95.67%** de los 135,348 estados comparables.
2. No es monótona no creciente en **ninguna** de las 1,530 partidas. Un mínimo
   acumulado tendría que serlo por definición.

**Conclusión:** es la distancia instantánea en t, observable. No hay fuga.

Que nuestro BFS independiente la reproduzca en el 95.67% de los casos es además
una validación cruzada de la implementación del BFS: dos cálculos hechos por
caminos distintos coinciden.

### D54 — Las dos distancias son complementarias, no redundantes

Al revisar el 4.33% de discrepancias apareció esto:

| | Discrepan | Coinciden |
| --- | --- | --- |
| Con alguna coordenada de fantasma ausente | 47.6% | 6.3% |

Casi la mitad de las discrepancias se explican porque a nuestro cálculo le
falta una coordenada corrompida en el origen. Y la cobertura es asimétrica:

- Estados donde `dist_min_registrada` existe y nuestro `bfs_min` no: **2,886**
- Al revés: **0**

Es decir, la variable provista rellena huecos que nuestro cálculo tiene, y
nunca al contrario. La selección había conservado ambas por su señal medida;
ahora hay además una razón estructural para conservarlas: una cubre lo que la
otra pierde por corrupción de coordenadas.

### D55 — Un falso positivo en mi propia verificación

El script de auditoría daba "modelo persistido: OK" porque comprobaba que la
carpeta `artefactos/` no estuviera vacía, y contiene un `.gitkeep`. No hay
ningún modelo persistido todavía.

Lo anoto porque es el mismo error de forma que D43: una comprobación que afirma
más de lo que mide. Una verificación que puede pasar sin que la propiedad se
cumpla no es una verificación.

### Resultado de la auditoría

Verificado por ejecución:

| Requisito | Evidencia |
| --- | --- |
| Copia intacta de las entradas | Los 6 SHA-256 recalculados coinciden con el manual |
| Sin APIs externas ni servicios de pago | Ningún import de red en `src/`, `app/` ni `ejecutar.py` |
| Sin modelos preentrenados ni reglas codificadas | Los tres clasificadores son de scikit-learn ajustados con los datos del proyecto |
| 1,530 partidas y 138,234 estados | Coinciden con lo declarado |
| Sin multiplicar observaciones | Una fila por `(partida_id, turno)`, sin duplicados |
| Trazabilidad | `partida_id` y `turno` conservados en las tres etapas en disco |
| Campos finales excluidos | Ausentes en integrado, limpio y con características |
| Etiqueta no modificada | Distribución idéntica al crudo: 93,594 / 44,640 |
| Ninguna partida en dos conjuntos | 1,530 identificadores únicos en la asignación |
| Tamaños reales | 96,599 / 20,811 / 20,824 (69.88 / 15.05 / 15.06%) |
| Variables suministrables por la interfaz | Las 48 conservadas pasan la verificación |
| Cinco mapas de 15×13 | Confirmado |

### Pendiente, con su punto de la rúbrica

| Falta | Criterio |
| --- | --- |
| Matriz de confusión y distribución de clases en la aplicación | Evaluación (2) |
| Umbral de decisión justificado sobre validación | Evaluación (2) |
| Análisis de errores por mapa o estrategia, y limitaciones | Evaluación (2) |
| Prueba interna sin reajuste | Generalización y fuga (1) |
| Vista Entrenamiento: C.1 pide **mostrar** configuración, semilla, tiempo y resultados, y hoy eso vive solo en CSV y Markdown | Interfaz (1) |
| Vista Evaluación | Interfaz (1) |
| Vista Predicción con el laberinto interactivo | Interfaz (2) |
| Modelo persistido con transformaciones, orden de variables, umbral y metadatos | Persistencia (1) |
| Manual de usuario con capturas | Documentación (1) |
| Exportación CSV y PDF de evaluación | Exportación (1) |
| Release v1.0.0 | Entrega |

Lo administrativo ya está: repositorio privado con el nombre pedido, carpeta
`Proyecto1` y el auxiliar agregado como colaborador.

---

## 2026-12-15 · Fase 4 — Umbral, evaluación y persistencia

Modelo final persistido con toda su cadena, umbral elegido en validación,
prueba interna sin reajuste y análisis de errores. Trece pruebas nuevas de
inferencia; la suite pasa a 144.

### D56 — Qué se guarda en el artefacto, y por qué todo

Entre el estado que el usuario configura y la probabilidad que sale hay cinco
pasos:

    estado base -> validación -> características -> selección y orden ->
    preprocesamiento -> modelo

Los cinco viven dentro de un único `Pipeline` que se serializa entero. Si
alguno quedara fuera habría que reconstruirlo a mano en la interfaz, que es
exactamente la forma de que entrenamiento e inferencia se separen sin que nadie
lo note. Así, `artefacto.probabilidad(df)` sobre un DataFrame con las 38
columnas base devuelve la probabilidad sin que la interfaz sepa nada del medio.

Tres decisiones dentro de eso:

- **Los laberintos van dentro del artefacto** en lugar de releerse de
  `data/raw/`. Cuestan poco (cinco matrices de ~90×90) y a cambio el artefacto
  es autocontenido: se carga y predice sin el paquete de datos al lado.
- **El umbral viaja con el modelo.** Es parte de la decisión, no un detalle de
  presentación. Un artefacto sin su umbral obliga a quien lo cargue a
  inventarse uno, y 0.5 no es el que se eligió.
- **`SelectorColumnas` fija el orden de las variables**, que es lo que pide D.
  Sin él, el orden dependería de cómo viniera armado el DataFrame, y un
  reordenamiento silencioso cambiaría las predicciones sin fallar.
  `test_el_selector_fija_el_orden_de_las_variables` invierte las columnas y
  exige probabilidades idénticas.

### D57 — El validador va primero, y lo encontró una prueba

Escribí `test_falta_una_variable_requerida_y_el_error_la_nombra` esperando ver
el mensaje claro de `SelectorColumnas`. Falló: al quitar `pacman_x`, lo que
salía era

```
AttributeError: 'numpy.float64' object has no attribute 'to_numpy'
```

desde dentro del constructor de características. El constructor corría antes
que el selector, así que reventaba calculando distancias sobre un estado
incompleto en lugar de informar qué faltaba.

D exige "comunicar los errores de forma clara sin producir una predicción para
estados inválidos", y un rastro de pila no es un mensaje claro. Agregué
`ValidadorEntrada` como primer paso de la cadena. Ahora:

```
falta 1 campo requerido del estado: pacman_x
faltan 2 campos requeridos del estado: blinky_y, turno
no hay ningun estado que predecir
```

El orden también quedó más razonable: primero se comprueba que el estado esté
completo, y solo después se calculan distancias sobre él.

### D58 — El umbral: 0.53, y por qué eso importa menos de lo que parece

Elegido sobre validación maximizando F1: **0.53**, con F1 0.7512 contra 0.7475
en 0.50. Son +0.0037.

**No voy a vender eso como una mejora.** La curva es plana: todo el rango de
0.49 a 0.58 queda dentro de 0.004 del óptimo. El 0.53 no es meaningfulmente
mejor que el 0.50.

| Umbral | Precisión | Sensibilidad | F1 | ROC-AUC |
| --- | --- | --- | --- | --- |
| 0.45 | 0.6512 | 0.8635 | 0.7425 | 0.9078 |
| 0.50 | 0.6802 | 0.8296 | 0.7475 | 0.9078 |
| **0.53** | 0.7023 | 0.8074 | **0.7512** | 0.9078 |
| 0.58 | 0.7360 | 0.7636 | 0.7496 | 0.9078 |

Lo interesante es doble. Primero, **la columna de ROC-AUC es exactamente
constante**: 0.9078 en los 91 umbrales. Es la confirmación directa de lo que
anoté en D51 sobre la ponderación de clases — el umbral mueve dónde se corta,
no la capacidad del modelo para ordenar los estados por riesgo.

Segundo, **cierra la predicción que hice en D51** y la corrige en magnitud. Ahí
escribí que, si la ponderación solo mueve el corte, elegir el umbral
explícitamente "debería lograr lo mismo o más". Resultó lo mismo y casi nada
más: `balanced_subsample` ya había dejado el corte prácticamente en el óptimo,
así que no quedaba nada que ganar. La dirección era correcta; el tamaño del
efecto que insinué, no.

Lo que el barrido sí aporta de verdad es la **curva de intercambio**: precisión
de 0.65 a 0.75 contra sensibilidad de 0.86 a 0.74. Eso es lo que permitiría
mover el punto de operación si alguien decidiera que el falso negativo cuesta
más, y es la razón de reportar la tabla completa en lugar de solo el máximo.

**Por qué F1 y no exactitud.** La clase positiva es el 32%. Un umbral alto sube
la exactitud acercándose a la base mayoritaria, que acierta el 67.5% sin
detectar un solo positivo: optimizar exactitud empuja al modelo justo hacia
donde deja de servir.

**Por qué no un criterio orientado a sensibilidad.** En esta aplicación un
falso negativo —no avisar de una muerte que ocurre— parece peor que un falso
positivo. El argumento es razonable, pero el enunciado no fija ninguna función
de costo y fabricar una sería inventar un requisito. El reporte incluye el
umbral que alcanzaría 90% de sensibilidad con su costo en precisión a la vista,
para que la decisión quede argumentada en lugar de supuesta.

### D59 — Prueba interna, sin reajuste

El artefacto se recarga del disco y se evalúa con el umbral ya elegido.
`evaluar_prueba` recibe el modelo hecho: no tiene por dónde reajustar nada.

| | Exactitud | Precisión | Sensibilidad | F1 | ROC-AUC |
| --- | --- | --- | --- | --- | --- |
| **Prueba** | 0.8338 | 0.7126 | 0.8146 | **0.7602** | **0.9114** |
| Base mayoritaria | 0.6767 | 0.0000 | 0.0000 | 0.0000 | 0.5000 |

Matriz de confusión sobre prueba:

| | Predicho: no pierde | Predicho: pierde |
| --- | --- | --- |
| **Real: no pierde** | 11,879 | 2,212 |
| **Real: pierde** | 1,248 | 5,485 |

**El F1 de prueba (0.7602) es mayor que el de validación (0.7512).** Vale la
pena decirlo en lugar de dejarlo pasar: no hay señal de que el umbral se haya
sobreajustado a validación, y la diferencia cae dentro de la variación que cabe
esperar entre dos muestras de 230 partidas.

Hay **0.56 falsos negativos por cada falso positivo**: el modelo se equivoca
avisando de más, que en esta aplicación es la dirección menos mala.

### D60 — Análisis de errores: lo letal y lo predecible no coinciden

Sobre validación, que es donde está permitido mirar para sacar conclusiones.

| Mapa | Tasa real | Sensibilidad | Precisión | Tasa de error |
| --- | --- | --- | --- | --- |
| M03 | 0.2868 | 0.7859 | 0.6100 | **0.2055** |
| M05 | 0.3068 | 0.7642 | 0.6455 | 0.2011 |
| M04 | 0.3959 | 0.8544 | 0.7479 | 0.1717 |
| M01 | 0.3722 | 0.8040 | 0.7669 | 0.1639 |
| M02 | 0.3119 | 0.8439 | 0.8079 | **0.1113** |

**El hallazgo:** M04 es el mapa más letal (tasa 0.3959, como se vio en el EDA)
pero **no** el más difícil de predecir. El más difícil es M03, que es
justamente el de menor tasa de muertes. Letalidad y predictibilidad no son lo
mismo: en M04 el peligro es frecuente y aparentemente legible desde la
posición; en M03 es más raro y el modelo lo anticipa peor, con una precisión de
apenas 0.61.

| Estrategia | Tasa real | Sensibilidad | Precisión | Tasa de error |
| --- | --- | --- | --- | --- |
| recolector | 0.3994 | 0.7896 | 0.6938 | **0.2232** |
| hibrido | 0.2642 | 0.7662 | 0.6283 | 0.1815 |
| aleatorio | 0.3589 | 0.7924 | 0.7367 | 0.1761 |
| evasivo | 0.3019 | 0.8724 | 0.7403 | **0.1309** |

`recolector` es la más difícil y `evasivo` la más fácil, y tiene sentido
mecánico: una estrategia que persigue comida se mete en peligro por razones que
no se leen en la geometría del estado, mientras que una evasiva se comporta de
forma consistente con las distancias que el modelo sí observa. Curiosamente
`aleatorio` no es la peor, pese a ser la menos deliberada.

### Limitaciones que quedan documentadas en el reporte

- Los datos son sintéticos y provienen de estrategias simuladas: el modelo
  describe ese entorno, no a jugadores humanos ni al videojuego comercial.
- La probabilidad no garantiza el desenlace; es la frecuencia con la que
  estados parecidos terminaron en muerte dentro de la ventana de diez turnos.
- La etiqueta excluye las ventanas no observables por el límite de 180 turnos,
  así que los estados finales de partidas largas están sub-representados.
- `turno` quedó entre las conservadas pese a que su relación con la etiqueta
  mezcla mecánica real y supervivencia.

### Estado de las pruebas

```
144 passed
  tests/test_persistencia.py  13  inferencia, orden de variables, umbral y errores
```

---

## 2026-12-15 · Fase 4 — Las tres vistas restantes y la exportación

Entrenamiento, Evaluación y Predicción operativas; las cinco vistas mínimas de
D.1 existen y se renderizan. Exportación a PDF. Treinta pruebas nuevas; la suite
pasa a 174.

### D61 — Las reglas de coherencia se midieron, no se inventaron

D pide validar coherencia, pero no dice cuál. Era fácil escribir reglas de
sentido común y acabar siendo más estricto que el propio simulador, rechazando
estados que él sí produce. Así que medí cada candidata sobre los 138,234 estados
antes de escribirla:

| Regla candidata | Contraejemplos observados | Decisión |
| --- | --- | --- |
| Pac-Man no comparte celda con fantasma **no** vulnerable | 0 de 60 coincidencias | **Error** |
| Pac-Man sí puede compartir con uno vulnerable | 60 casos reales | Permitido |
| `poder_activo=1` ⟺ algún fantasma vulnerable | 0 en ambos sentidos | **Error** |
| `tiempo_poder>0` ⟺ `poder_activo=1` | 0 en ambos sentidos | **Error** |
| `dist_pildora=-1` ⟹ `pildoras_restantes=0` | 0 contradicciones en 485 casos | **Error** |
| `comida_restante` ≤ comida del mapa | — (sale del laberinto) | **Error** |
| Fantasmas comparten celda entre sí | 9,010 pares | Permitido |
| `comida_restante=0` ⟹ `dist_comida=-1` | ningún estado llega a 0 | **Advertencia** |

La última es la que más me importa: es razonamiento, no evidencia. Ninguna
partida limpia el mapa, así que los datos no pueden respaldarla. Queda como
advertencia y no como error, porque bloquear una predicción por una regla que
nadie verificó sería inventar un requisito.

`test_ninguna_regla_contradice_los_datos_observados` recorre 300 estados reales
y exige que la validación los acepte todos. Es la prueba que impide que una
regla futura sea más estricta que la realidad.

### D62 — El laberinto no se leía, y solo se vio mirándolo

La rejilla de 195 botones pasaba todas las aserciones: 195 botones, sin
excepciones, las derivadas correctas. Tomé una captura y el laberinto era
**ilegible**: todas las celdas idénticas, paredes indistinguibles del pasillo,
los personajes invisibles.

Dos causas, las dos encontradas inspeccionando el DOM renderizado en lugar de
suponerlo:

1. **La columna 15 no cabía** y Streamlit la envolvía a una fila propia
   estirada, rompiendo la rejilla. Se arregló con `flex-wrap: nowrap` y dándole
   más ancho a la columna del laberinto (5/8 en vez de 3/5).
2. **El CSS de las paredes no alcanzaba al botón.** Yo apuntaba a
   `.stButton > button`, pero al usar `help=` Streamlit envuelve el botón en un
   `.stTooltipHoverTarget` y esa jerarquía deja de existir. El selector correcto
   es `button[data-testid^="stBaseButton"]`. Lo supe volcando el `outerHTML` de
   una celda, no adivinando.

Los personajes se distinguen por color usando markdown en la etiqueta del botón
(`:orange[**P**]`), que es lo único que permite pintar una celda concreta: el
CSS no puede alcanzar un botón individual de la rejilla.

**La lección, otra vez la misma:** las aserciones comprobaban que los elementos
existieran, no que se vieran. Para una interfaz eso no alcanza.

### D63 — Qué se pregunta y qué se deriva

Tres variables no se piden: `movimientos_validos`, `dist_min_registrada` y
`fantasmas_cercanos`. El estado ya las determina, y pedirlas permitiría
introducir un número que contradiga las posiciones recién colocadas, que es
exactamente la incoherencia que D manda validar.

D lo autoriza: "si el modelo utiliza distancias a recursos, proporcionar
posiciones o campos válidos para calcularlas". Las tres se verificaron contra
los datos observados antes de derivarlas:

| Derivada | Coincide con lo observado |
| --- | --- |
| `movimientos_validos` = vecinos transitables | 100.00% |
| `fantasmas_cercanos` = fantasmas a BFS ≤ 4 | 98.07% |
| `dist_min_registrada` = BFS al más cercano | 95.67% |

`poder_activo` tampoco se pide: se deriva de `tiempo_poder`, porque en los datos
las dos cosas siempre van juntas.

### D64 — Dos campos permitían construir estados inválidos

`agresividad` y `prob_mov_fantasma` son dominios `conjunto_num`: admiten tres
valores concretos cada uno (0.55/0.75/0.95 y 0.5/0.7/0.9). Los había puesto como
campos numéricos con paso 0.05, que dejaban escribir 0.60. La validación lo
atrapaba, pero es mejor no ofrecer el valor inválido: ahora son listas
desplegables. El control se elige por el **tipo** de dominio declarado, así que
cualquier `conjunto_num` futuro sale bien solo.

También faltaba declarar el dominio de las columnas que construimos nosotros
—`ev_turnos_desde_muerte`, `sin_pildora` y las acumuladas de eventos—, que por
no estar en el diccionario no se validaban en absoluto. Ahora están, con sus
límites tomados de lo observado.

### D65 — La vista Entrenamiento: leer y ejecutar

C.1 pide **mostrar** configuración, semilla, tiempo y resultados. La vista hace
dos cosas distintas a propósito:

- **lee** `experimentos/registro.csv`, las 21 configuraciones con su semilla y
  sus tiempos, que es la evidencia de lo ya corrido;
- **ejecuta** un entrenamiento puntual de la configuración que el usuario elija,
  con barra de progreso.

Lo segundo importa porque el enunciado advierte que no se evalúa funcionalidad
que solo se describa sin evidencia ejecutable. Reentrenar las 21 desde el
navegador serían 15–20 minutos y bloquearía la sesión; una sola configuración
tarda segundos y demuestra lo mismo.

### D66 — La vista Evaluación lee, no recalcula

Muestra lo que `ejecutar.py fase4` ya calculó, y no recalcula las métricas de
prueba en cada recarga. Es deliberado: la prueba se evalúa una sola vez, y una
vista que la recalculara invitaría a mirarla repetidamente, que es justo lo que
reservarla pretende evitar.

Incluye las cinco métricas frente a la base mayoritaria, la matriz de confusión
con la interpretación de cada tipo de error, la distribución de clases, el
barrido de umbral con su gráfica, la tabla de los tres modelos por las cuatro
etapas, el análisis de errores por mapa y estrategia, y descarga de cada tabla
en CSV más el reporte en PDF.

### D67 — Exportación a PDF

`src/pdf.py` con reportlab, que el enunciado nombra entre las bibliotecas
permitidas. El PDF se arma con los **mismos objetos** que los CSV, no
releyéndolos: así las dos exportaciones no pueden divergir.

Dos defectos que se vieron al abrirlo: la semilla salía como «20,262,026» porque
el formateador aplicaba separador de miles a todo entero grande, y dos
encabezados se encimaban. Corregidos con una lista de columnas que son
identificadores y no cantidades, y abreviando los encabezados largos.

### Cordura del modelo sobre estados construidos a mano

| Estado | Probabilidad |
| --- | --- |
| Inicial, fantasmas lejos (BFS 14) | 1.6% |
| Un fantasma a una celda | 63.8% |
| El mismo fantasma, pero vulnerable | 34.4% |
| Los cuatro encima, una vida | 94.0% |

El riesgo sube al acercarse una amenaza y baja si esa amenaza está vulnerable.
Es consistente con la mecánica del juego y está fijado en
`test_el_riesgo_sube_al_acercarse_un_fantasma_y_baja_si_es_vulnerable`.

### Estado de las pruebas

```
174 passed
  tests/test_prediccion.py  23  dominios, coherencia medida, derivadas y cordura
  tests/test_app.py        +7  las cinco vistas renderizan; el PDF existe
```

---

## 2026-12-15 · Fase 5 — Manual de usuario

`docs/manual_usuario.md` con nueve capturas de las cinco vistas. Dos pruebas
nuevas; la suite pasa a 176. Con esto se cierran los 45 puntos de la rúbrica.

### D68 — Las capturas se tomaron de la aplicación corriendo

No son maquetas ni recortes de pantalla hechos a mano: se levantó la aplicación
y se capturó con Playwright, el mismo método que destapó que el laberinto era
ilegible. Si una vista se rompe, la captura siguiente lo mostraría.

La más importante de las nueve es la del **estado inválido**. Se construyó
colocando a Blinky encima de Pac-Man sin marcarlo vulnerable, y muestra lo que
D exige: el mensaje explicando el problema y **ninguna predicción**. Es la
evidencia de que la validación bloquea de verdad, no solo de que el código
existe.

### D69 — Una prueba para las imágenes del manual

`test_todas_las_capturas_del_manual_existen` extrae las rutas referidas en el
Markdown y comprueba que cada archivo esté. Una imagen rota en un entregable es
de las cosas que no se notan hasta que alguien abre el documento, y para
entonces ya está entregado.

### Qué cubre el manual

Instalación, colocación de los datos, el orden de las cuatro fases con sus
tiempos, y una sección por vista. La de Predicción lleva el recorrido completo:
cómo colocar los personajes, cómo leer el tablero, qué se pregunta y qué se
deriva, cómo pedir la predicción y cómo interpretarla.

Hay una tabla de los mensajes de error más habituales con qué hacer ante cada
uno, y una sección final de lo que la aplicación **no** hace: no simula
partidas, no predice el futuro, no describe a jugadores humanos y no reentrena
el recorrido completo desde el navegador. Se escribió a propósito, porque la
confusión más probable de quien abre la aplicación por primera vez es creer que
la probabilidad es un pronóstico.

### Estado final del proyecto

| Criterio de la rúbrica | Puntos | Estado |
| --- | --- | --- |
| Integración de fuentes | 4 | Completo |
| Limpieza y validación | 6 | Completo |
| Análisis exploratorio | 4 | Completo |
| Ingeniería de características | 5 | Completo |
| Selección de características | 4 | Completo |
| Entrenamiento de modelos | 5 | Completo |
| Evaluación e hiperparámetros | 6 | Completo |
| Generalización y fuga | 4 | Completo |
| Interfaz gráfica | 4 | Completo |
| Persistencia y documentación | 3 | Completo |

Queda fuera de la rúbrica una sola cosa: publicar el Release `v1.0.0`.

### Estado de las pruebas

```
176 passed
```

---

## 2026-12-15 · Revisión final y depuración de la interfaz

### D70 — La interfaz tenía texto escrito para la auditoría, no para el usuario

Al revisar los textos que ve el usuario aparecieron veinte captions de más de
110 caracteres, y varios no eran ayuda: eran justificación metodológica.
Ejemplos de lo que había:

> «Una fila por configuración evaluada, con su semilla, su tiempo de ajuste y
> sus cinco métricas. **Es lo que exige C.1.**»

> «No se preguntan: el estado ya las determina, y pedirlas permitiría
> introducir un número que contradiga las posiciones colocadas.»

> «El ROC-AUC es idéntico en los 91 umbrales evaluados: el umbral mueve dónde
> se corta, no la capacidad del modelo para ordenar los estados por riesgo. Y
> la curva de F1 es plana, así que…» (322 caracteres)

Citar el apartado del enunciado dentro de la aplicación es hablarle al
calificador, no a quien la usa. Y el razonamiento sobre el ROC-AUC pertenece al
manual técnico, donde ya está.

Quedaron reescritos en versión corta y orientada a la acción. Por ejemplo, el
del umbral pasó a: «Suba el umbral y gana precisión a costa de sensibilidad;
bájelo y pasa lo contrario. El ROC-AUC no cambia con el umbral.»

De veinte textos largos quedan **dos**, y los dos son necesarios: el aviso de
que la probabilidad no garantiza el desenlace, que D exige explícitamente, y la
leyenda del tablero.

### D71 — Los fantasmas no cabían en la columna lateral

Los cuatro controles por fantasma —nombre, coordenadas, dirección y
vulnerabilidad— estaban apilados en la columna derecha, que es estrecha porque
el laberinto necesita quince celdas de ancho. El resultado, visible solo en la
captura: los nombres partidos en dos líneas, los desplegables de dirección sin
mostrar su valor y la casilla recortada como «vulnera…».

Probé estrechar y ensanchar las proporciones internas y empeoró: el problema no
era el reparto, era que no hay espacio para cuatro controles en esa columna.

La solución fue sacarlos a una **fila propia a lo ancho, con una columna por
fantasma**. Cada uno muestra su letra de color, su nombre, sus coordenadas, su
dirección y su casilla de vulnerable, todo legible. La columna lateral se quedó
solo con Pac-Man y el poder, y ahora respira.

Es la tercera vez en el proyecto que un problema de interfaz solo aparece al
mirar la captura. Las aserciones comprobaban que los widgets existieran; que se
vieran, no.

### D72 — Verificación de los siete entregables

Comprobado por ejecución contra el disco, no de memoria:

| Entregable | Verificación |
| --- | --- |
| Código fuente | 18 módulos en `src/`, 7 en `app/`, `ejecutar.py`; 10 dependencias con versión exacta; `config/config.yaml` y `.streamlit/config.toml`; 14 archivos de pruebas (12 de validación, 2 de inferencia) |
| README.md | Cubre requisitos, instalación, comandos, carga de datos, entrenamiento, persistencia y predicción |
| Modelo y preprocesamiento | 20.1 MB; cadena `validar → caracteristicas → seleccionar → preparar → modelo`; 48 variables en orden fijo, umbral 0.53 y 17 metadatos |
| Manual técnico | 1,102 líneas; cubre los diez temas que pide el entregable |
| Manual de usuario | 9 capturas, todas presentes; flujo de uso, interpretación del riesgo y solución de errores |
| Reportes | 6 CSV de evaluación, 1 PDF, y `registro.csv` con 21 filas × 27 columnas |
| Release v1.0.0 | Pendiente: lo publica el estudiante |

También se verificó que no haya rastro de herramientas externas en el código ni
en los documentos. Los únicos «Generado por» del proyecto apuntan a
`python ejecutar.py faseN`, que es correcto.

### Estado de las pruebas

```
176 passed
```

---

## 2026-12-15 · Manual de usuario explicativo

El manual pasó de 319 a 755 líneas y de 9 a 129 filas de tabla. El cambio de
fondo no es la extensión: antes decía **qué hay** en cada vista y ahora explica
**qué significa** cada tabla y cada campo.

### D73 — Cada tabla de la aplicación tiene ahora su lectura

Se documentó columna por columna, con las cifras reales del proyecto. Lo que
más falta hacía era la tabla de nulos y violaciones de dominio, porque la
distinción que la sostiene no es evidente:

> Un **nulo** es ausencia: el dato no está, no se sabe nada.
> Una **violación de dominio** es presencia de algo imposible: el dato está
> pero no puede ser cierto, y hay que decidir qué significa antes de tocarlo.

Y se ilustró con tres casos reales de la propia tabla: `direccion` con 5,694
violaciones que resultan ser minúsculas, `pacman_x` con 1,273 valores `999` que
son una marca de medición fallida, y `agresividad` con 40 nulos y ninguna
corrupción.

Lo mismo con duplicado exacto frente a colisión de clave, con la validación de
coordenadas en dos pasos (que quepa y que sea pisable), y con las cinco métricas
de evaluación, donde se explica que precisión y sensibilidad tiran en
direcciones opuestas.

### D74 — Los ejemplos de predicción son medidos, no inventados

Cuatro estados reproducibles sobre M01, con las probabilidades que devuelve la
aplicación:

| Ejemplo | Cambio | Probabilidad |
| --- | --- | --- |
| A | Estado inicial, fantasmas a 14 pasos | 1.6% |
| B | Blinky en (1,3), a 2 pasos | 69.5% |
| C | Blinky a 1 paso, Pinky a 2, una vida | 74.9% |
| D | El mismo C, pero ambos vulnerables | 31.3% |

El par C–D es el que más enseña: **las posiciones no cambian**, los dos
fantasmas siguen encima, y el riesgo cae de 74.9% a 31.3% solo porque pasan a
ser comestibles. El modelo no mide cercanía, mide amenaza.

Y cinco estados que la aplicación rechaza, también reproducibles, con el
mensaje exacto que muestra cada uno.

Que los números estén medidos importa: un manual con cifras inventadas se cae
en cuanto alguien abre la aplicación y prueba el ejemplo.

### D75 — Los ejemplos destaparon un mensaje de error que ocultaba su causa

Al construir el ejemplo de Pac-Man sobre una pared, el primer mensaje era:

> «Faltan campos requeridos: dist_min_registrada, fantasmas_cercanos,
> movimientos_validos»

El usuario no había dejado de rellenar nada. Esos tres valores los calcula el
sistema a partir de la posición, y al ser la posición inválida no se podían
calcular. Se estaba reportando **la consecuencia en lugar de la causa**, y la
causa real quedaba enterrada más abajo en la lista.

Corregido excluyendo las derivadas de la comprobación de campos requeridos.
Ahora el único mensaje es el que importa:

> «Pac-Man está sobre una pared en (0, 0). Debe colocarse en una celda
> transitable.»

Es el tipo de defecto que no aparece en las pruebas —el estado se rechazaba
correctamente— sino al escribir la documentación y leer lo que el usuario vería.

### Verificación

Un script comprueba que cada cifra del manual coincida con los archivos
generados: las cinco métricas, los cuatro cuadrantes de la matriz, las tasas por
conjunto, el mapa más letal y el más difícil, el umbral, el número de
configuraciones y la semilla. Todas cuadran.

---

## 2026-12-15 · El entrenamiento de la vista no reemplaza al modelo activo

### D76 — Una ambigüedad que encontró una pregunta, no una prueba

Surgió al revisar la aplicación: si se entrena una regresión logística con el
botón de la vista Entrenamiento y después se va a Predicción, el **Modelo
activo** sigue diciendo *Random Forest · RF-grande*. ¿Es un error?

**No lo es, pero la interfaz no lo decía, y esa falta de aviso sí era un
defecto.**

**Comportamiento real, verificado.** El botón ajusta la configuración elegida en
memoria, la mide sobre validación, muestra las cifras y la descarta. No escribe
ningún artefacto. La vista Predicción carga siempre
`artefactos/modelo_ghostpredict.joblib`, que produce `ejecutar.py fase4`.

**Por qué debe ser así.** El modelo que predice es el que eligió el criterio
documentado sobre las 21 configuraciones, y es el mismo que respaldan las
métricas del reporte, la matriz de confusión y el umbral de 0.53. Si un clic lo
reemplazara, bastaría probar una configuración cualquiera para dejar
prediciendo un modelo peor, y el reporte pasaría a describir a un modelo que ya
no responde. La evaluación publicada y el modelo activo dejarían de
corresponderse, que es exactamente lo que C.3 pretende evitar al exigir evaluar
el modelo final sin reajuste.

Dicho de otro modo: elegir el modelo final es una decisión metodológica con
evidencia detrás, no un clic.

**Corrección.** La vista Entrenamiento ahora abre con un aviso que nombra el
modelo activo y dice explícitamente que entrenar no lo reemplaza, y tras cada
entrenamiento repite que ese modelo no se guarda. La vista Predicción indica que
su artefacto viene de `ejecutar.py fase4`. El manual de usuario gana una sección
que explica la razón y cuál es el camino correcto si de verdad se quiere cambiar
el modelo que predice: volver a correr las fases 3 y 4, que regeneran el
artefacto **y** todos los reportes que lo describen.

Vale la pena anotar cómo apareció: no la encontró ninguna prueba, porque el
comportamiento era el correcto. La encontró alguien preguntando qué esperaba
ver. Las pruebas comprueban lo que el programa hace; no comprueban que el
usuario pueda entenderlo.

---

## 2026-12-17 · Revisión contra el documento de restricciones tecnológicas

El curso publicó un documento de restricciones aparte del enunciado. Repaso
punto por punto, con verificaciones ejecutadas.

### D77 — Resultado: cumple, con dos cosas que corregir o justificar

**Dependencias.** Las diez del `requirements.txt`: seis están nombradas
expresamente como permitidas (pandas, numpy, scikit-learn, matplotlib, joblib,
streamlit) y cuatro son auxiliares de entrada/salida o pruebas (reportlab,
pyarrow, PyYAML, pytest). El §2 permite auxiliares que no sustituyan etapas
obligatorias, y ninguna de esas cuatro interviene en limpieza, análisis,
ingeniería, entrenamiento ni evaluación.

**Herramientas prohibidas.** Búsqueda de las 23 nombradas en §3.1 a §3.4 sobre
todo el proyecto: cero coincidencias reales. Los únicos aciertos fueron el color
`orange` de la interfaz y `pd.errors` de pandas.

**§3.3 es donde el proyecto está más fuerte.** Prohíbe automatizar la limpieza,
el EDA y la ingeniería de características. Todo eso está escrito a mano con sus
reglas explícitas, y cada decisión tiene su justificación en este documento. No
hay un solo reporte generado automáticamente.

**§3.5 merece precisión**, porque el proyecto sí tiene reglas y umbrales:

- El umbral 0.53 se aplica **a la salida** del modelo. El documento lo permite:
  «umbrales aplicados a la salida de un modelo sí son válidos».
- Las reglas de validación comprueban coherencia **antes** de predecir; no
  deciden el resultado. También permitidas expresamente.
- Las características se calculan del estado actual, sin simular turnos
  futuros. Igualmente permitidas.

La predicción sale siempre de `predict_proba` del modelo ajustado.

### D78 — Un import muerto

`src/evaluacion.py` importaba `precision_recall_curve` y no lo usaba: quedó de
una versión anterior del barrido de umbral, antes de escribirlo como rejilla
explícita. Eliminado.

No es una infracción de nada, pero un import sin usar en un proyecto que se
defiende línea por línea es una pregunta gratuita que conviene no dejar servida.

### D79 — Dos componentes permitidos que el proyecto no usa, y por qué

El §2.1 nombra `GridSearchCV` y `DummyClassifier` como permitidos. El proyecto
no usa ninguno de los dos, y vale la pena tener la razón lista.

**`GridSearchCV`.** El recorrido de las 21 configuraciones es un bucle propio en
`experimentos.py`. La razón es concreta: C.1 exige registrar el **tiempo de
entrenamiento** de cada configuración, y el bucle permite medir por separado el
tiempo de validación cruzada y el del ajuste final, y guardar las cinco métricas
con su desviación entre pliegues en el mismo CSV. Con `GridSearchCV` esa
información saldría en otro formato y habría que reconstruirla.

**`DummyClassifier`.** El modelo de referencia está escrito a mano en
`base_mayoritaria`, porque hacerlo explícito deja a la vista qué hace el piso de
comparación en lugar de esconderlo tras una llamada.

Pero implementar uno mismo algo que ya existe tiene un riesgo evidente:
equivocarse y no enterarse. Así que añadí
`test_la_base_mayoritaria_coincide_con_dummyclassifier`, que comprueba que las
cinco métricas de la implementación propia coinciden **exactamente** con las de
`DummyClassifier(strategy="most_frequent")`. Coinciden al sexto decimal.

Esa es la forma honesta de defender una implementación propia: escribirla para
que se entienda y verificar contra la canónica que es correcta.

### Dónde quedó documentado

El manual técnico gana la sección **5I**, con el cumplimiento punto por punto:
tecnologías, componentes de scikit-learn usados y no usados, prácticas
prohibidas, integridad de datos, interfaz y reproducibilidad.

### Estado de las pruebas

```
177 passed
```

---

## 2026-12-17 · Dos cifras del manual que no coincidían con la aplicación

Surgió preparando la narración del video: al comparar el manual con lo que
muestra la pantalla aparecieron dos discrepancias. Ninguna afecta al modelo,
pero las dos se habrían notado en cámara.

### D80 — El total de duplicados estaba mal: 21,956 en vez de 22,001

El manual de usuario decía «21,956 filas repetidas enteras». La vista Datos
muestra **22,001**, que es la suma de las cinco fuentes: 45 + 4,147 + 16,588 +
1,176 + 45.

La diferencia son exactamente 45, los duplicados de `game_metadata`, así que
la cifra venía de una suma de cuatro fuentes en lugar de cinco. Corregida.

Aparecía **una sola vez** en todo el proyecto: ni la bitácora ni el manual
técnico citan ese total, así que el arreglo quedó contenido en esa línea. Lo
verifiqué con una búsqueda antes de tocar nada, en lugar de corregir y suponer.

### D81 — Una misma cifra con dos ámbitos distintos

El manual decía que la tasa de positivos es 32.29%. Es cierta para los 138,234
estados, y así aparece en la vista Datos. Pero la vista Exploración analiza el
**conjunto seleccionado**, que por defecto es entrenamiento, y ahí la cifra es
**32.24%**.

Las dos son correctas; lo que faltaba era decir de qué conjunto habla cada una.
Sin esa aclaración, alguien que compare las dos vistas concluye que una de las
dos está mal.

Añadido al manual, junto con las tasas de los otros dos conjuntos (validación
32.49%, prueba 32.33%) y la observación de que **el parecido entre las tres es
justamente lo que se busca del reparto**.

### Y una confusión de interfaz que no es un error

La tabla de tasa por mapa parecía no existir. Sí existe: está **debajo de su
gráfica de barras**, y queda fuera de pantalla hasta que se baja. El manual
ahora lo dice explícitamente.

No lo cambié en la interfaz porque la disposición —gráfica arriba, tabla
debajo, mapa y estrategia en paralelo— es la correcta para comparar los dos
desgloses de un vistazo. El problema era de documentación, no de diseño.

### La lección

Las tres cosas salieron de lo mismo: leer el documento al lado de la pantalla
en vez de por separado. Las pruebas comprueban que las cifras del código sean
correctas; no comprueban que lo que está escrito en prosa coincida con lo que
el usuario ve.

---

## 2026-12-18 · Corrección: el usuario sí debe poder cambiar el modelo activo

### D82 — Me equivoqué en D76, y el enunciado lo dice en tres sitios

En D76 decidí que entrenar desde la vista fuera una demostración que se
descarta, y lo justifiqué diciendo que elegir el modelo final es una decisión
metodológica y no un clic. La preocupación era real; la conclusión, equivocada.

Releyendo el enunciado:

- **D.1, vista Entrenamiento: «Selección de modelo, configuración, ejecución y
  progreso».** Si la selección no afecta a nada, no es una selección.
- **D: «Identificar el modelo activo».** La palabra *activo* solo tiene sentido
  si puede cambiar. Con un único modelo inmutable se diría «el modelo».
- **D: «Guardar y cargar el modelo…».** *Guardar* es una acción que la
  aplicación debe ofrecer, no algo que solo haga un script.

Había resuelto una tensión real bloqueando el requisito en lugar de hacer
visible la consecuencia.

### D83 — La corrección: permitir el cambio y exponer el desajuste

**La vista ahora entrena y activa.** Selección de modelo y configuración,
ejecución con barra de progreso, métricas de validación, y un botón para
guardar el modelo como activo.

**Una sola función construye el artefacto.** `src/ajuste_final.ajustar` la
llaman la vista y `ejecutar.py fase4`. Antes la lógica vivía dentro de
`fase4`; si la hubiera copiado a la vista, las dos habrían acabado difiriendo
en algún detalle —el orden de las variables, los metadatos— y el artefacto
dependería de por dónde se generó. Tras refactorizar, la fase 4 produce
exactamente las mismas cifras: umbral 0.53, F1 de prueba 0.7602, ROC-AUC
0.9114.

**El umbral se reelige para cada modelo.** Es lo que más fácil habría sido
pasar por alto. Medido: el Random Forest tiene su óptimo en 0.53 y la regresión
logística en **0.50**. Heredar el umbral sería aplicarle a un modelo el corte
calibrado para otro.

**El desajuste con los reportes se hace visible.** `escribir_evaluacion` deja
constancia en `reportes/fase4_modelo.json` de a qué modelo describen las
cifras, y la vista Evaluación compara esa identidad con la del artefacto
activo. Si no coinciden, muestra un aviso rojo nombrando los dos y diciendo qué
hacer.

Probado de punta a punta: activando la regresión logística desde la vista, la
Evaluación avisa de que «los reportes se generaron para Random Forest ·
RF-grande con umbral 0.53, y el modelo que predice ahora es Regresión logística
· LR-base con umbral 0.50».

**Por qué los reportes no se regeneran solos.** Regenerarlos implica evaluar
sobre el conjunto de prueba, que debe tocarse lo menos posible: existe para
medir una vez, no para consultarlo cada vez que alguien prueba una
configuración. Dejarlo como un paso explícito mantiene esa disciplina a la
vista en lugar de erosionarla en silencio.

### Lo que aprendí de este error

La preocupación que me llevó a D76 era legítima: si un clic puede reemplazar el
modelo, las métricas publicadas pueden dejar de describir al que responde. Lo
que estaba mal era el remedio. **Cuando una preocupación válida choca con un
requisito, lo que hay que cambiar es el remedio, no el requisito.** La solución
correcta no era impedir el cambio: era hacer que el cambio no pudiera pasar
inadvertido.

Y lo encontró una pregunta, no una prueba. Las pruebas comprobaban que el
comportamiento implementado fuera correcto; no que fuera el comportamiento
pedido.

### Estado de las pruebas

```
184 passed
  tests/test_ajuste_final.py  7  seleccion de modelo, umbral por modelo,
                                 guardado y correspondencia con los reportes
```
