# GhostPredict

Predicción de riesgo en un entorno inspirado en Pac-Man. Clasificación binaria
supervisada: dado el estado observado de una partida en el turno `t`, estimar
si Pac-Man perderá al menos una vida entre `t+1` y `t+10`.

Esteban Velásquez — Carné 202200387
Organización de Lenguajes y Compiladores 2 · Proyecto 1 · Escuela de Vacaciones diciembre 2026

## Requisitos

- Python 3.12 o superior
- Sin GPU, sin hardware adicional, sin APIs externas ni servicios de pago
- Probado en Windows 11 y en Linux

## Instalación

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Linux o macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Carga de datos

El paquete de desarrollo no se versiona en el repositorio. Para reproducir:

1. Descomprimir `GhostPredict_Estudiantes.zip` dentro de `data/raw/`, de modo
   que queden ahí los cinco CSV, `maze_layouts.json`, `DICCIONARIO.md` y
   `LEEME.md`.
2. Dejar esos archivos en solo lectura. En Windows: `attrib +R data\raw\*`.
   En Linux o macOS: `chmod 444 data/raw/*`.

`data/raw/` es la copia sin modificaciones que exige el enunciado. El programa
nunca escribe ahí: todo lo derivado va a `data/interim/` y `data/processed/`.

## Ejecución

```bash
python ejecutar.py fase1
```

Carga el paquete, valida su estructura, audita las seis fuentes e integra todo
a un estado por fila. Produce:

| Salida | Contenido |
| --- | --- |
| `data/interim/estados_integrados.parquet` | 138,234 filas × 51 columnas, clave `(partida_id, turno)` |
| `reportes/fase1_auditoria.md` | Reporte completo de auditoría e integración |
| `reportes/fase1_auditoria_fuentes.csv` | Resumen por fuente |
| `reportes/fase1_auditoria_columnas.csv` | Nulos y violaciones de dominio por columna |

La corrida completa toma entre 6 y 8 segundos.

```bash
python ejecutar.py fase2
```

Limpia el dataset integrado, produce el reporte antes/después y reparte en
entrenamiento, validación y prueba por partida completa.

| Salida | Contenido |
| --- | --- |
| `data/processed/estados_limpios.parquet` | 138,234 filas × 52 columnas, sin violaciones de dominio |
| `reportes/fase2_limpieza.md` | Reporte antes/después por variable |
| `reportes/fase2_limpieza_antes_despues.csv` | El mismo detalle en formato tabular |
| `data/processed/particiones.parquet` | Asignación congelada de cada partida a su conjunto |
| `reportes/fase2_particiones.md` | Reparto obtenido y criterios |
| `reportes/fase2_particiones.csv` | El reparto en formato tabular |
| `data/processed/estados_con_caracteristicas.parquet` | 138,234 × 68, con las 16 variables construidas |
| `data/processed/seleccion.parquet` | Las 48 variables conservadas |
| `reportes/fase2_caracteristicas.md` | Manhattan frente a BFS y representación de ausencias |
| `reportes/fase2_seleccion.md` | Decisión y motivo para cada variable |

```bash
python ejecutar.py fase3
```

Entrena los tres clasificadores sobre las cuatro etapas experimentales con
validación cruzada agrupada por partida. **Toma entre 15 y 20 minutos**: son 21
configuraciones, cada una ajustada tres veces para la validación cruzada más una
vez sobre el entrenamiento completo.

| Salida | Contenido |
| --- | --- |
| `experimentos/registro.csv` | Una fila por configuración: parámetros, semilla, tiempo y las cinco métricas |
| `experimentos/notas_etapas.json` | Descripción de cada etapa y la base mayoritaria |
| `reportes/fase3_experimentos.md` | Las cuatro etapas, la base mayoritaria y el detalle de las 21 configuraciones |
| `reportes/fase3_etapas.csv` | Los tres modelos por las cuatro etapas |

```bash
python ejecutar.py fase4
```

Ajusta el modelo elegido sobre entrenamiento, elige el umbral en validación,
guarda el artefacto y lo evalúa sobre prueba sin reajuste. Toma unos 25
segundos.

| Salida | Contenido |
| --- | --- |
| `artefactos/modelo_ghostpredict.joblib` | Cadena completa: validación, características, selección y orden, preprocesamiento, modelo, umbral y metadatos |
| `reportes/fase4_evaluacion.md` | Criterio de selección, umbral, prueba interna, matriz de confusión, errores y limitaciones |
| `reportes/fase4_umbral_validacion.csv` | Las cinco métricas en los 91 umbrales evaluados |
| `reportes/fase4_matriz_confusion.csv` | Matriz de confusión sobre prueba |
| `reportes/fase4_metricas.csv` | Métricas del modelo final y de la base mayoritaria |
| `reportes/fase4_errores_por_mapa.csv` | Análisis de errores por mapa |
| `reportes/fase4_errores_por_estrategia.csv` | Análisis de errores por estrategia |
| `reportes/fase4_distribucion_clases.csv` | Distribución de clases y tamaños reales por conjunto |
| `reportes/fase4_evaluacion.pdf` | El mismo reporte en PDF |

## Interfaz

```bash
streamlit run app/main.py
```

Abre la aplicación en `http://localhost:8501`. La vista **Datos** permite cargar
el paquete desde una carpeta o subiendo los archivos, y muestra la validación
estructural, la calidad por fuente, la integridad referencial, la distribución
de la variable objetivo y el resultado de la integración. Todas las cifras se
calculan sobre los datos cargados en el momento.

La vista **Exploración** presenta el análisis exploratorio: dimensiones y
calidad, distribución de la variable objetivo por mapa y estrategia,
histogramas por clase, comparación de variables entre clases, matriz de
correlaciones con detección de redundancias, análisis de categorías e
interpretación de patrones y sesgos. Por defecto analiza el conjunto de
entrenamiento, como exige el enunciado.

La vista **Entrenamiento** muestra el registro de las 21 configuraciones con
su semilla y sus tiempos, la tabla de los tres modelos por las cuatro etapas, y
permite entrenar una configuración concreta en vivo con barra de progreso.

La vista **Evaluación** presenta las cinco métricas frente al clasificador base,
la matriz de confusión con la interpretación de cada tipo de error, la
distribución de clases, el barrido de umbral con su gráfica, la comparación de
etapas y el análisis de errores por mapa y estrategia. Cada tabla se descarga en
CSV y el reporte completo en PDF.

La vista **Predicción** permite elegir uno de los cinco mapas y colocar a
Pac-Man y a los cuatro fantasmas haciendo clic sobre el laberinto de 15×13. Las
paredes están deshabilitadas. El resto de variables observables se introduce con
controles cuyos límites salen del diccionario de datos. Si el estado no es
coherente se explica por qué y **no se produce ninguna predicción**. Cuando es
válido, muestra la clase predicha, la probabilidad de la clase positiva, el
umbral utilizado y el modelo activo, con la aclaración de que la probabilidad no
garantiza el desenlace.

Tres variables no se piden porque el estado ya las determina:
`movimientos_validos`, `dist_min_registrada` y `fantasmas_cercanos` se calculan
del laberinto, y `poder_activo` se deriva de los turnos de poder restantes.

## Pruebas

```bash
python -m pytest tests/ -q
```

| Archivo | Cubre |
| --- | --- |
| `tests/test_carga.py` | Validación estructural y manejo de archivos defectuosos |
| `tests/test_dominios.py` | Validador de dominios, centinelas y formatos mixtos |
| `tests/test_integracion.py` | Deduplicación, pivote de fantasmas, uniones y ausencia de información futura |
| `tests/test_app.py` | La interfaz arranca, muestra las cifras correctas y reporta errores de carga sin interrumpirse |
| `tests/test_limpieza.py` | Limpieza determinista, ausencia de parámetros ajustados a los datos, centinelas y extremos válidos |
| `tests/test_particiones.py` | Reparto por partida completa, equilibrio de clases y validación cruzada agrupada |
| `tests/test_laberinto.py` | Geometría, BFS contra Manhattan, paredes y ausencia de túneles de borde |
| `tests/test_identidades.py` | Identidades exactas y recuperación de faltantes |
| `tests/test_eda.py` | Estadísticas del EDA y renderizado de la vista Exploración |
| `tests/test_caracteristicas.py` | Distancias, ausencias y consistencia entrenamiento/inferencia |
| `tests/test_seleccion.py` | Fuga, suministrabilidad desde la interfaz y evidencia cuantitativa |
| `tests/test_experimentos.py` | Ajuste sin fuga, particiones constantes, base mayoritaria y reproducibilidad |
| `tests/test_persistencia.py` | Inferencia sin reentrenar, orden de variables, umbral persistido y análisis de errores |
| `tests/test_prediccion.py` | Dominios, coherencia medida contra los datos, derivadas y cordura del modelo |

## Estructura

```
src/esquema.py        DICCIONARIO.md traducido a dominios verificables
src/carga.py          carga masiva con validación estructural y hashes SHA-256
src/auditoria.py      auditoría por fuente, integridad referencial, coordenadas
src/integracion.py    deduplicación, formato ancho de fantasmas, eventos acumulados
src/limpieza.py       normalización, formatos mixtos, dominios y centinelas
src/particiones.py    reparto por partida completa y validación cruzada agrupada
src/laberinto.py      celdas transitables, Manhattan y BFS precomputado
src/eda.py            estadísticas del análisis exploratorio
src/caracteristicas.py  Manhattan, BFS y señales de riesgo
src/seleccion.py      selección con evidencia cuantitativa
src/preprocesamiento.py  imputación, escalado y codificación ajustables
src/modelos.py        los tres clasificadores y sus configuraciones
src/experimentos.py   las cuatro etapas y el registro de resultados
src/ajuste_final.py   ajuste del modelo activo, compartido por el CLI y la app
src/evaluacion.py     umbral, matriz de confusión y análisis de errores
src/persistencia.py   el artefacto con toda su cadena de transformaciones
src/validacion.py     validación y derivación del estado de la interfaz
src/pdf.py            exportación del reporte de evaluación
src/reportes.py       reportes en Markdown y CSV
app/main.py           interfaz Streamlit y navegación entre vistas
app/estado.py         carga cacheada compartida por las vistas
app/vistas/datos.py   vista Datos
app/vistas/exploracion.py  vista Exploración
app/vistas/entrenamiento.py  vista Entrenamiento
app/vistas/evaluacion.py  vista Evaluación
app/vistas/prediccion.py  vista Predicción, con el laberinto interactivo
ejecutar.py           punto de entrada por línea de comandos
config/config.yaml    semilla, rutas, proporciones de partición, pliegues de CV
docs/bitacora.md      decisiones de desarrollo con su justificación y conteos
docs/manual_tecnico.md  el porqué de cada decisión, por criterio de rúbrica
docs/manual_usuario.md  guía de uso de la aplicación, con capturas
docs/capturas/        las capturas que usa el manual de usuario
```

## Estado del proyecto

| Fase | Estado |
| --- | --- |
| 1 · Carga, auditoría, integración y vista Datos | completa |
| 2 · Limpieza, EDA, características y particiones | completa |
| 3 · Entrenamiento y las cuatro etapas experimentales | completa |
| 4 · Umbral, evaluación, persistencia e interfaz | completa |
| 5 · Manual de usuario | completa |

Los 45 puntos de la rúbrica están cubiertos. El detalle criterio por criterio,
con la evidencia de cada uno, está en `docs/manual_tecnico.md`; el registro
cronológico de decisiones, en `docs/bitacora.md`.

## Notas

Los datos son sintéticos, producidos por un simulador educativo. Los modelos
que se obtengan representan ese simulador y sus estrategias de movimiento, no
el videojuego comercial ni jugadores humanos.
