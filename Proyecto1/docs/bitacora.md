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

La vista Exploración, que es donde viven 2 de los 4 puntos del EDA (la rúbrica
los asigna a las gráficas), y después las características con Manhattan y BFS.
