# Particiones - Fase 2

Generado por `python ejecutar.py fase2`. El reparto se congela en disco y no se recalcula.

- Semilla: `20262026`
- Proporciones solicitadas: entrenamiento 70%, validacion 15%, prueba 15%
- Partidas en mas de un conjunto: **0**

## Reparto obtenido

| conjunto | partidas | estados | pct_estados | positivos | tasa_positiva |
| --- | --- | --- | --- | --- | --- |
| entrenamiento | 1,070 | 96,599 | 69.88 | 31,146 | 0.3224 |
| validacion | 230 | 20,811 | 15.05 | 6,761 | 0.3249 |
| prueba | 230 | 20,824 | 15.06 | 6,733 | 0.3233 |

Las proporciones de estados no son exactamente 70/15/15 porque el reparto es por partida completa y las partidas tienen distinta cantidad de estados (de 32 a 180).

## Criterios

- El reparto se hace por partida completa: ninguna partida aparece en mas de un conjunto. Repartir por filas pondria estados casi identicos de la misma partida a ambos lados y la metrica seria optimista.
- Estratificado por el decil de tasa de positivos de cada partida (semilla 20262026). La tasa varia mucho entre partidas, y sin estratificar el reparto deja los conjuntos con tasas distintas segun la semilla.
- La asignacion se guarda en disco y no se recalcula: las cuatro etapas experimentales deben compararse sobre las mismas particiones.
