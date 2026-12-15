# Ingenieria de caracteristicas - Fase 2

16 variables construidas, evaluadas sobre entrenamiento.

## Manhattan frente a BFS

El enunciado pide implementar ambas y compararlas. Manhattan ignora paredes y es cota inferior del camino real; el BFS las respeta.

| objetivo | d_manhattan | d_bfs | gana | ventaja_bfs |
| --- | --- | --- | --- | --- |
| blinky | -0.635 | -0.681 | BFS | 0.046 |
| pinky | -0.456 | -0.466 | BFS | 0.01 |
| inky | -0.961 | -1.022 | BFS | 0.061 |
| clyde | -0.751 | -0.775 | BFS | 0.024 |
| min | -1.076 | -1.171 | BFS | 0.095 |

## Representacion de lo ausente

- Coordenada faltante: la distancia a ese fantasma queda nula. No se inventa una posicion.
- Ningun fantasma no vulnerable localizado: bandera `sin_amenaza` mas distancia nula, en lugar de un numero grande arbitrario. Un numero grande afirmaria que hay una amenaza muy lejos cuando lo cierto es que no se sabe de ninguna.
- Celda sin camino o fuera del laberinto: nulo, por la misma razon.

La imputacion de esos nulos ocurre despues, dentro del Pipeline, ajustada solo con entrenamiento.

