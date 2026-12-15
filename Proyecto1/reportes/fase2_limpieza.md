# Reporte antes/despues de limpieza - Fase 2

Generado por `python ejecutar.py fase2`. Compara el estado de cada
variable antes y despues de la limpieza determinista.

## 1. Resumen

- Filas: 138,234 (ninguna descartada)
- Columnas con algo que reportar: 35
- Columnas efectivamente corregidas: 25
- Violaciones de dominio antes: 82,634
- Violaciones de dominio despues: 0
- Valores recuperados de formatos mixtos: 6,495
- Categorias normalizadas: 53,678
- Booleanos textuales traducidos: 5,529
- Centinelas separados en bandera: 499
- Valores imposibles marcados como faltantes: 16,932

## 2. Detalle por variable

`nulos_antes` cuenta los valores que ya venian vacios; `marcados_faltantes` son los imposibles que la limpieza convirtio en nulos. Se cuentan aparte porque tienen origen distinto.

| columna | nulos_antes | violaciones_antes | corregidos_formato | corregidos_categoria | corregidos_booleano | centinelas_separados | marcados_faltantes | nulos_despues | violaciones_despues |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pacman_x | 0 | 1,244 | 0 | 0 | 0 | 0 | 1,244 | 1,244 | 0 |
| pacman_y | 1,658 | 0 | 0 | 0 | 0 | 0 | 0 | 1,658 | 0 |
| direccion | 0 | 5,529 | 0 | 5,529 | 0 | 0 | 0 | 0 | 0 |
| vidas | 0 | 1,658 | 0 | 0 | 0 | 0 | 1,658 | 1,658 | 0 |
| comida_restante | 0 | 1,658 | 0 | 0 | 0 | 0 | 1,658 | 1,658 | 0 |
| pildoras_restantes | 3,455 | 0 | 0 | 0 | 0 | 0 | 0 | 3,455 | 0 |
| tiempo_poder | 0 | 2,764 | 2,764 | 0 | 0 | 0 | 0 | 0 | 0 |
| dist_comida | 4,838 | 0 | 0 | 0 | 0 | 0 | 0 | 4,838 | 0 |
| dist_pildora | 0 | 1,658 | 1,658 | 0 | 0 | 499 | 0 | 499 | 0 |
| movimientos_validos | 0 | 1,658 | 0 | 0 | 0 | 0 | 1,658 | 1,658 | 0 |
| dist_min_registrada | 0 | 2,073 | 2,073 | 0 | 0 | 0 | 0 | 0 | 0 |
| fantasmas_cercanos | 2,764 | 0 | 0 | 0 | 0 | 0 | 0 | 2,764 | 0 |
| poder_activo | 0 | 5,529 | 0 | 0 | 5,529 | 0 | 0 | 0 | 0 |
| estrategia | 0 | 5,546 | 0 | 5,546 | 0 | 0 | 0 | 0 | 0 |
| prob_mov_fantasma | 0 | 2,845 | 0 | 0 | 0 | 0 | 2,845 | 2,845 | 0 |
| agresividad | 3,122 | 0 | 0 | 0 | 0 | 0 | 0 | 3,122 | 0 |
| tema_visual | 0 | 3,899 | 0 | 3,899 | 0 | 0 | 0 | 0 | 0 |
| volumen | 0 | 2,893 | 0 | 0 | 0 | 0 | 2,893 | 2,893 | 0 |
| resolucion | 5,352 | 0 | 0 | 0 | 0 | 0 | 0 | 5,352 | 0 |
| blinky_x | 1,703 | 0 | 0 | 0 | 0 | 0 | 0 | 1,703 | 0 |
| blinky_y | 0 | 1,233 | 0 | 0 | 0 | 0 | 1,233 | 1,233 | 0 |
| blinky_dir | 0 | 4,881 | 0 | 4,881 | 0 | 0 | 0 | 0 | 0 |
| blinky_estado | 0 | 4,918 | 0 | 4,918 | 0 | 0 | 0 | 0 | 0 |
| pinky_x | 1,605 | 0 | 0 | 0 | 0 | 0 | 0 | 1,605 | 0 |
| pinky_y | 0 | 1,249 | 0 | 0 | 0 | 0 | 1,249 | 1,249 | 0 |
| pinky_dir | 0 | 4,861 | 0 | 4,861 | 0 | 0 | 0 | 0 | 0 |
| pinky_estado | 0 | 4,799 | 0 | 4,799 | 0 | 0 | 0 | 0 | 0 |
| inky_x | 1,697 | 0 | 0 | 0 | 0 | 0 | 0 | 1,697 | 0 |
| inky_y | 0 | 1,269 | 0 | 0 | 0 | 0 | 1,269 | 1,269 | 0 |
| inky_dir | 0 | 4,827 | 0 | 4,827 | 0 | 0 | 0 | 0 | 0 |
| inky_estado | 0 | 4,849 | 0 | 4,849 | 0 | 0 | 0 | 0 | 0 |
| clyde_x | 1,630 | 0 | 0 | 0 | 0 | 0 | 0 | 1,630 | 0 |
| clyde_y | 0 | 1,225 | 0 | 0 | 0 | 0 | 1,225 | 1,225 | 0 |
| clyde_dir | 0 | 4,783 | 0 | 4,783 | 0 | 0 | 0 | 0 | 0 |
| clyde_estado | 0 | 4,786 | 0 | 4,786 | 0 | 0 | 0 | 0 | 0 |

## 3. Criterios aplicados

- No se crea la bandera `sin_comida`: el centinela -1 no aparece ni una vez en `dist_comida`, de modo que la columna seria constante y no aportaria nada.
- Los valores imposibles se marcan como faltantes en lugar de descartar la fila: un estado con un campo corrupto conserva correctas las demas columnas, y el imputador hace falta igual para los nulos legitimos.
- Ninguna operacion de este modulo ajusta parametros a partir de los datos, asi que aplicarla sobre el conjunto completo no produce fuga. La imputacion, el escalado y la codificacion van dentro del Pipeline, que se ajusta solo con entrenamiento.
- `dist_pildora`: 499 centinelas -1 separados en la bandera `sin_pildora` (no quedan pildoras en el mapa), con la distancia puesta a nulo. No es un dato ausente sino un hecho del juego; imputarlo inventaria una distancia a un recurso que ya no existe.
- Reconstruccion por identidad: vidas 1,658, pildoras_restantes 3,455, comida_restante 1,658. El total de cada identidad sale del estado o de maze_layouts.json, nunca de una estadistica del conjunto, asi que no hay fuga.

## 4. Que NO hace esta etapa

- No imputa, no escala y no codifica: esas operaciones ajustan parametros a partir de los datos y van dentro del Pipeline, que se ajusta solo con el conjunto de entrenamiento.
- No descarta filas.
- No toca la etiqueta `pierde_vida` ni las claves.
- No marca como error un valor extremo que el diccionario admite: solo se corrige lo que cae fuera del dominio declarado.

