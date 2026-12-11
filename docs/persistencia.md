# Hito 4 · Fase 3: persistencia (HMM)

Generado por `patrones/persistencia.py`. 1152 días de AEMET, validación por años. Clasificador: jerárquico de la fase 1 (familia → patrón, C=0.1/0.1, con seno/coseno del día). HMM con la matriz de transiciones de los años de entrenamiento; métricas con las probabilidades de avance-retroceso, salvo `top1_viterbi` (secuencia más verosímil). `cambios`: % de días seguidos en que cambia el patrón predicho (AEMET: 17.7 %). α, ε: ver el módulo. Se eligen mirando la propia validación (algo optimista).

| variante | top1 | top3 | f1_macro | brier | familia_top1 | top1_viterbi | cambios |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Jerárquico C=0.1/0.1, sin HMM (fase 1) | 33.8 | 60.3 | 25.4 | 0.812 | 70.3 | nan | 47.2 |
| + HMM α=0.25 ε=0.0 | 29.9 | 60.2 | 15.0 | 0.892 | 67.2 | 22.1 | 10.0 |
| + HMM α=0.25 ε=0.05 | 30.3 | 61.4 | 15.3 | 0.873 | 68.1 | 22.1 | 11.1 |
| + HMM α=0.25 ε=0.2 | 31.4 | 63.0 | 16.6 | 0.827 | 69.9 | 23.5 | 13.4 |
| + HMM α=0.5 ε=0.0 | 32.2 | 62.1 | 19.0 | 0.961 | 67.6 | 29.1 | 13.6 |
| + HMM α=0.5 ε=0.05 | 32.5 | 62.5 | 19.0 | 0.948 | 68.1 | 29.5 | 14.1 |
| + HMM α=0.5 ε=0.2 | 32.6 | 62.6 | 18.7 | 0.908 | 69.4 | 30.2 | 16.1 |
| + HMM α=1.0 ε=0.0 | 33.7 | 61.1 | 21.7 | 1.035 | 70.7 | 31.7 | 15.7 |
| + HMM α=1.0 ε=0.05 | 33.9 | 61.3 | 21.9 | 1.028 | 71.0 | 31.7 | 15.9 |
| + HMM α=1.0 ε=0.2 | 34.2 | 61.8 | 21.9 | 1.005 | 71.2 | 32.4 | 16.7 |
