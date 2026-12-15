# Fase 3 — Entrenamiento y experimentación

Tres clasificadores sobre cuatro etapas acumulativas, con el mismo reparto por partida completa congelado en la fase 2 y validación cruzada agrupada de tres pliegues. El conjunto de prueba no se toca aquí: queda reservado para el informe final, como pide C.1.

## Las cuatro etapas

**E1 — preprocesamiento basico valido sobre el dataset integrado, sin limpieza** · 49 variables de entrada

> Las columnas llegan como texto; el paso `ANumero` convierte lo que parsea y deja nulo lo demas. Los formatos mixtos ('5 turnos') y las categorias mal escritas ('nomral') se pierden o se duplican: eso es precisamente lo que mide la comparacion con E2.

**E2 — limpieza ampliada y reconstruccion por identidad** · 50 variables de entrada

> 53,678 categorias normalizadas, 6,495 numeros recuperados de formatos mixtos, 5,529 booleanos textuales, 16,932 valores imposibles marcados como faltantes y 6,771 reconstruidos por identidad aritmetica.

**E3 — seleccion de caracteristicas sobre las columnas limpias** · 32 variables de entrada

> 32 variables conservadas de 52; criterio ajustado solo con entrenamiento.

**E4 — ingenieria de caracteristicas (Manhattan, BFS y derivadas) mas ajuste** · 48 variables de entrada

> 16 variables construidas; 48 conservadas de 68.

## Clasificador base: clase mayoritaria

Predice siempre la clase 0 (no pierde vida).

| exactitud | precision | sensibilidad | F1 | ROC-AUC |
| --- | --- | --- | --- | --- |
| 0.6751 | 0.0 | 0.0 | 0.0 | 0.5 |


Su exactitud es alta y engañosa: acierta en todos los negativos y no detecta ni un solo positivo. Por eso el criterio de comparación es F1 y ROC-AUC sobre la clase positiva, no la exactitud.

## Resultados por etapa (F1 de validación cruzada)

| modelo | E1 | E2 | E3 | E4 |
| --- | --- | --- | --- | --- |
| Árbol de decisión | 0.7063 | 0.7094 | 0.713 | 0.7165 |
| Random Forest | 0.7195 | 0.7247 | 0.7306 | 0.7447 |
| Regresión logística | 0.7181 | 0.7293 | 0.7293 | 0.7334 |


## Detalle de todas las configuraciones

| etapa | modelo | configuracion | parametros | variables | columnas | cv_f1 | cv_f1_desv | cv_roc_auc | val_f1 | val_roc_auc | segundos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | Regresión logística | LR-base | C=1.0, class_weight=balanced | 49 | 138 | 0.7181 | 0.008 | 0.8832 | 0.7275 | 0.8887 | 14.59 |
| E1 | Árbol de decisión | AD-base | class_weight=balanced, max_depth=12, max_leaf_nodes=128, min_samples_leaf=20 | 49 | 138 | 0.7063 | 0.0083 | 0.8721 | 0.7193 | 0.8778 | 6.56 |
| E1 | Random Forest | RF-base | class_weight=balanced, max_depth=12, max_leaf_nodes=256, n_estimators=200 | 49 | 138 | 0.7195 | 0.0072 | 0.886 | 0.7219 | 0.8913 | 13.41 |
| E2 | Regresión logística | LR-base | C=1.0, class_weight=balanced | 50 | 100 | 0.7293 | 0.0107 | 0.8905 | 0.7347 | 0.8941 | 3.9 |
| E2 | Árbol de decisión | AD-base | class_weight=balanced, max_depth=12, max_leaf_nodes=128, min_samples_leaf=20 | 50 | 100 | 0.7094 | 0.0151 | 0.8753 | 0.7164 | 0.8824 | 2.99 |
| E2 | Random Forest | RF-base | class_weight=balanced, max_depth=12, max_leaf_nodes=256, n_estimators=200 | 50 | 100 | 0.7247 | 0.0067 | 0.8914 | 0.7284 | 0.8963 | 11.09 |
| E3 | Regresión logística | LR-base | C=1.0, class_weight=balanced | 32 | 59 | 0.7293 | 0.01 | 0.8913 | 0.7346 | 0.8937 | 2.48 |
| E3 | Árbol de decisión | AD-base | class_weight=balanced, max_depth=12, max_leaf_nodes=128, min_samples_leaf=20 | 32 | 59 | 0.713 | 0.0135 | 0.8772 | 0.7156 | 0.8831 | 2.02 |
| E3 | Random Forest | RF-base | class_weight=balanced, max_depth=12, max_leaf_nodes=256, n_estimators=200 | 32 | 59 | 0.7306 | 0.0077 | 0.8962 | 0.7305 | 0.8995 | 7.48 |
| E4 | Regresión logística | LR-base | C=1.0, class_weight=balanced | 48 | 88 | 0.7333 | 0.0101 | 0.8941 | 0.7404 | 0.8977 | 80.85 |
| E4 | Regresión logística | LR-sin-peso | C=1.0, class_weight=None | 48 | 88 | 0.7136 | 0.0083 | 0.894 | 0.7159 | 0.8978 | 79.5 |
| E4 | Regresión logística | LR-C-0.1 | C=0.1, class_weight=balanced | 48 | 88 | 0.7333 | 0.0102 | 0.8941 | 0.7405 | 0.8976 | 27.67 |
| E4 | Regresión logística | LR-C-0.01 | C=0.01, class_weight=balanced | 48 | 88 | 0.7334 | 0.011 | 0.894 | 0.7401 | 0.8974 | 10.41 |
| E4 | Árbol de decisión | AD-base | class_weight=balanced, max_depth=12, max_leaf_nodes=128, min_samples_leaf=20 | 48 | 88 | 0.7165 | 0.0137 | 0.8782 | 0.7192 | 0.8816 | 4.11 |
| E4 | Árbol de decisión | AD-poco-profundo | class_weight=balanced, max_depth=6, max_leaf_nodes=32, min_samples_leaf=50 | 48 | 88 | 0.6966 | 0.0125 | 0.8639 | 0.6945 | 0.8631 | 4.38 |
| E4 | Árbol de decisión | AD-profundo | class_weight=balanced, max_depth=None, max_leaf_nodes=512, min_samples_leaf=5 | 48 | 88 | 0.7125 | 0.0138 | 0.8629 | 0.7165 | 0.877 | 4.61 |
| E4 | Árbol de decisión | AD-hojas-grandes | class_weight=None, max_depth=12, max_leaf_nodes=64, min_samples_leaf=100 | 48 | 88 | 0.6823 | 0.0047 | 0.8721 | 0.6917 | 0.873 | 4.56 |
| E4 | Random Forest | RF-base | class_weight=balanced, max_depth=12, max_leaf_nodes=256, n_estimators=200 | 48 | 88 | 0.7327 | 0.0103 | 0.8956 | 0.7379 | 0.9 | 12.11 |
| E4 | Random Forest | RF-chico | class_weight=balanced, max_depth=8, max_leaf_nodes=128, n_estimators=100 | 48 | 88 | 0.7166 | 0.0079 | 0.8855 | 0.724 | 0.8902 | 7.58 |
| E4 | Random Forest | RF-grande | class_weight=balanced_subsample, max_depth=None, max_leaf_nodes=1024, n_estimators=300 | 48 | 88 | 0.7447 | 0.0104 | 0.9033 | 0.7475 | 0.9078 | 16.72 |
| E4 | Random Forest | RF-sin-peso | class_weight=None, max_depth=16, max_leaf_nodes=512, n_estimators=200 | 48 | 88 | 0.7197 | 0.007 | 0.8989 | 0.7263 | 0.9036 | 11.3 |


Semilla: 20262026. Pliegues: 3. Tiempo total de ajuste registrado: 632 s en validación cruzada y 328 s en los ajustes finales.

El registro completo, con las cinco métricas por configuración y la desviación entre pliegues, está en `experimentos/registro.csv`.