# Fase 4 — Evaluación, umbral y prueba interna

Modelo final: **E4 · random_forest · RF-grande** (`class_weight=balanced_subsample, max_depth=None, max_leaf_nodes=1024, n_estimators=300`), ajustado con 96,599 estados de 1,070 partidas en 18.72 s.

## Criterio de selección

Se eligió por F1 máximo de validación cruzada agrupada durante el ajuste, y se confirmó sobre el conjunto de validación. La prueba no participó en ninguna de las dos decisiones.

## Distribución de clases y tamaños reales

| conjunto | partidas | estados | negativos | positivos | tasa_positivos |
| --- | --- | --- | --- | --- | --- |
| entrenamiento | 1,070 | 96,599 | 65,453 | 31,146 | 0.3224 |
| validacion | 230 | 20,811 | 14,050 | 6,761 | 0.3249 |
| prueba | 230 | 20,824 | 14,091 | 6,733 | 0.3233 |


## Umbral de decisión, elegido en validación

**Umbral 0.53**, por F1 maximo sobre validacion.

| umbral | F1 | precision | sensibilidad | exactitud | ROC-AUC |
| --- | --- | --- | --- | --- | --- |
| 0.53 | 0.7512 | 0.7023 | 0.8074 | 0.8262 | 0.9078 |


Con el umbral por defecto de 0.50 el F1 habría sido 0.7475; elegirlo aporta +0.0037.

**Por qué F1 y no exactitud.** La clase positiva es el 32% de los datos. Un umbral alto sube la exactitud acercándose a la base mayoritaria, que acierta el 67.5% sin detectar un solo positivo: optimizar exactitud empuja al modelo justo hacia donde deja de servir.

**Alternativa orientada a sensibilidad.** Si se exigiera detectar al menos el 90% de las muertes, el umbral sería 0.37: sensibilidad 0.9039 pero precisión 0.6077 y F1 0.7268. Se reporta y no se adopta porque el enunciado no fija ninguna función de costo, y fabricar una sería inventar un requisito; queda a la vista para que la decisión esté argumentada en lugar de supuesta.

## Prueba interna, sin reajuste

El artefacto se recargó del disco y se evaluó con el umbral ya elegido. No se ajustó ni se eligió nada en este paso.

| conjunto | exactitud | precision | sensibilidad | F1 | ROC-AUC |
| --- | --- | --- | --- | --- | --- |
| prueba | 0.8338 | 0.7126 | 0.8146 | 0.7602 | 0.9114 |
| base mayoritaria | 0.6767 | 0.0 | 0.0 | 0.0 | 0.5 |


## Matriz de confusión sobre prueba

|  | predicho: no pierde (0) | predicho: pierde (1) |
| --- | --- | --- |
| real: no pierde (0) | 11,879 | 2,212 |
| real: pierde (1) | 1,248 | 5,485 |


- **Falsos positivos (2,212).** Avisa de un riesgo que no se concreta: el jugador habria sobrevivido esos diez turnos. Cuesta una alarma de mas.
- **Falsos negativos (1,248).** No avisa de una muerte que si ocurre. Es el error caro en esta aplicacion: el propósito del sistema es anticipar ese desenlace.

Hay 0.564 falsos negativos por cada falso positivo. El umbral elegido por F1 no distingue entre los dos tipos de error; si se decidiera que el falso negativo cuesta más, la alternativa de la sección anterior es el camino para moverlo.

## Análisis de errores por mapa

| mapa_id | estados | tasa_real | sensibilidad | precision | falsos_negativos | falsos_positivos | tasa_de_error |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M03 | 4,934 | 0.2868 | 0.7859 | 0.61 | 303 | 711 | 0.2055 |
| M05 | 5,638 | 0.3068 | 0.7642 | 0.6455 | 408 | 726 | 0.2011 |
| M04 | 3,122 | 0.3959 | 0.8544 | 0.7479 | 180 | 356 | 0.1717 |
| M01 | 2,660 | 0.3722 | 0.804 | 0.7669 | 194 | 242 | 0.1639 |
| M02 | 4,457 | 0.3119 | 0.8439 | 0.8079 | 217 | 279 | 0.1113 |


## Análisis de errores por estrategia

| estrategia | estados | tasa_real | sensibilidad | precision | falsos_negativos | falsos_positivos | tasa_de_error |
| --- | --- | --- | --- | --- | --- | --- | --- |
| recolector | 4,059 | 0.3994 | 0.7896 | 0.6938 | 341 | 565 | 0.2232 |
| hibrido | 5,602 | 0.2642 | 0.7662 | 0.6283 | 346 | 671 | 0.1815 |
| aleatorio | 5,155 | 0.3589 | 0.7924 | 0.7367 | 384 | 524 | 0.1761 |
| evasivo | 5,995 | 0.3019 | 0.8724 | 0.7403 | 231 | 554 | 0.1309 |


Ambos análisis se hacen sobre validación: es donde está permitido mirar para sacar conclusiones. La prueba se reporta una sola vez y no se usa para diagnosticar.

## Limitaciones

- Los datos son sintéticos y provienen de estrategias simuladas por el auxiliar: el modelo describe ese entorno, no a jugadores humanos ni al videojuego comercial.
- La probabilidad estimada no garantiza el desenlace. Es la frecuencia con la que estados parecidos terminaron en muerte dentro de la ventana de diez turnos en los datos observados.
- La etiqueta excluye las ventanas no observables por el límite de 180 turnos, de modo que los estados finales de partidas largas están sub-representados.
- `turno` quedó entre las variables conservadas pese a que su relación con la etiqueta mezcla mecánica real y supervivencia: las partidas que llegan a turnos altos son, por definición, las que no murieron antes.

## Reproducibilidad

| version_artefacto | generado | semilla | python | scikit_learn | pandas | numpy |
| --- | --- | --- | --- | --- | --- | --- |
| 1.0.0 | 2026-12-16T02:33:55+00:00 | 20,262,026 | 3.12.2 | 1.9.1 | 3.0.5 | 2.5.3 |
