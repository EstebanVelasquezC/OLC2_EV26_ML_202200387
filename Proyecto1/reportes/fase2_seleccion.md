# Seleccion de caracteristicas - Fase 2

- Conservadas: **48**
- Descartadas: **19**
- Metadatos (no predictores): **1**

## Umbrales

Las columnas que el diccionario declara irrelevantes funcionan como grupo de control. Sus maximos:

- informacion mutua: `0.03964`
- importancia bosque: `0.00409`
- efecto d: `0.01400`

## Criterios

- Los umbrales no son arbitrarios: son el maximo que alcanza cada medida entre las columnas que el diccionario declara irrelevantes informacion mutua 0.03964, importancia bosque 0.00409, efecto d 0.01400. Una variable se conserva si supera a ese ruido conocido en al menos una medida, y se descarta solo si falla en las tres.
- Hacen falta las tres medidas. La informacion mutua sola enganaria: `codigo_sesion` y `ruido_aleatorio`, con mas de mil valores distintos cada una, alcanzan MI cercana a 0.040 pese a no tener ninguna senal real (efecto 0.012 y 0.014), mientras que `volumen`, con 101 valores, se queda en 0.004. Es el sesgo al alza del estimador con variables continuas de alta cardinalidad. Usar ese maximo como unico corte descartaria `tiempo_poder`, que tiene MI 0.034 pero un efecto de 0.543.
- Las prohibidas se descartan antes de mirar cualquier numero. El orden importa: si se evaluaran primero, un campo final de la partida encabezaria el ranking y la tentacion de conservarlo seria real.
- Las 48 variables conservadas son suministrables: 32 las introduce el usuario y 16 las calcula el constructor de caracteristicas a partir de ellas. La comprobacion esta automatizada y falla si alguna no lo fuera.
- Las redundantes se resuelven conservando la columna de estado y descartando el contador de eventos, porque la interfaz de prediccion muestra vidas, pildoras y comida directamente.

## Variables conservadas

| columna | importancia_bosque | informacion_mutua | efecto_d |
| --- | --- | --- | --- |
| bfs_min_no_vulnerable | 0.10882 | 0.15133 | 1.285 |
| bfs_min | 0.10648 | 0.12921 | 1.171 |
| dist_min_registrada | 0.10247 | 0.13284 | 1.177 |
| bfs_inky | 0.07571 | 0.11439 | 1.022 |
| fantasmas_cercanos | 0.05383 | 0.09315 | 0.901 |
| amenazas_cercanas | 0.04512 | 0.09221 | 0.838 |
| manhattan_inky | 0.03114 | 0.10001 | 0.961 |
| estrategia | 0.02851 | 0.00685 | nan |
| prob_mov_fantasma | 0.02774 | 0.0146 | 0.306 |
| inky_y | 0.02754 | 0.08283 | 0.895 |
| tiempo_poder | 0.02615 | 0.03366 | 0.543 |
| blinky_estado | 0.02478 | 0.03121 | nan |
| manhattan_min | 0.02373 | 0.10743 | 1.076 |
| dist_pildora | 0.0187 | 0.00706 | 0.124 |
| bfs_clyde | 0.01778 | 0.06064 | 0.775 |
| poder_activo | 0.01638 | 0.03177 | nan |
| dist_comida | 0.01398 | 0.00841 | 0.217 |
| sin_amenaza | 0.0138 | 0.02629 | 0.481 |
| inky_estado | 0.01309 | 0.03075 | nan |
| clyde_estado | 0.01307 | 0.02874 | nan |
| bfs_blinky | 0.01185 | 0.05909 | 0.681 |
| pinky_estado | 0.01129 | 0.03073 | nan |
| turno | 0.01111 | 0.02408 | nan |
| clyde_x | 0.01111 | 0.03791 | 0.509 |
| agresividad | 0.00966 | 0.00896 | 0.206 |

## Variables descartadas y su motivo

| columna | categoria | efecto_d | motivo |
| --- | --- | --- | --- |
| ev_comida_previos | redundante | 0.146 | Identidad aritmetica con `comida_restante`, que si se conserva. La interfaz muestra esa columna directamente. |
| ev_poder_previos | redundante | 0.054 | Identidad aritmetica con `pildoras_restantes`, que si se conserva. La interfaz muestra esa columna directamente. |
| codigo_sesion | ruido | 0.012 | El diccionario la declara sin efecto y la medicion lo confirma: efecto 0.0120, del orden del ruido. |
| ruido_aleatorio | ruido | 0.014 | El diccionario la declara sin efecto y la medicion lo confirma: efecto 0.0140, del orden del ruido. |
| volumen | ruido | 0.003 | El diccionario la declara sin efecto y la medicion lo confirma: efecto 0.0030, del orden del ruido. |
| ev_muerte_previos | redundante | 0.187 | Identidad aritmetica con `vidas`, que si se conserva. La interfaz muestra esa columna directamente. |
| direccion | candidata | nan | No supera al ruido declarado en ninguna de las tres medidas. |
| resolucion | ruido | nan | El diccionario la declara sin efecto y la medicion lo confirma: efecto 0.0058, del orden del ruido. |
| tema_visual | ruido | nan | El diccionario la declara sin efecto y la medicion lo confirma: efecto 0.0043, del orden del ruido. |
| idioma | ruido | nan | El diccionario la declara sin efecto y la medicion lo confirma: efecto 0.0056, del orden del ruido. |
| pinky_dir | candidata | nan | No supera al ruido declarado en ninguna de las tres medidas. |
| control | ruido | nan | El diccionario la declara sin efecto y la medicion lo confirma: efecto 0.0080, del orden del ruido. |
| clyde_dir | candidata | nan | No supera al ruido declarado en ninguna de las tres medidas. |
| inky_dir | candidata | nan | No supera al ruido declarado en ninguna de las tres medidas. |
| blinky_dir | candidata | nan | No supera al ruido declarado en ninguna de las tres medidas. |
| sin_pildora | candidata | 0.007 | No supera al ruido declarado en ninguna de las tres medidas. |
| pierde_vida | prohibida | nan | Fuga: campo final de la partida o derivacion de la etiqueta. No entra sea cual sea su poder predictivo. |
| vidas_iniciales | constante | nan | Sin varianza en entrenamiento: no puede aportar informacion. |
| ev_victoria_previos | constante | nan | Sin varianza en entrenamiento: no puede aportar informacion. |

## Suministrables desde la interfaz

El enunciado exige que el modelo final use solo variables que la interfaz pueda suministrar. La comprobacion esta automatizada.

| origen | variables |
| --- | --- |
| la introduce el usuario | 32 |
| la calcula el constructor de caracteristicas | 16 |

