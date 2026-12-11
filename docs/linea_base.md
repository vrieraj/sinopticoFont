# Hito 3 · Líneas base

Generado por `patrones/linea_base.py`. 1152 días etiquetados por AEMET con un patrón 1-23 dentro del cubo ERA5 (2020: 73, 2022: 151, 2023: 303, 2024: 322, 2025: 303). Validación por años: cada año se predice con un modelo entrenado en los demás. Top-1/top-3 y F1 macro en %; Brier multiclase (0 = perfecto, 2 = peor).

- **(a) Oria**: centroide más cercano a los 23 días de Font (NT-27). Solo se ajusta la temperatura T.
- **(b)**: PCA (25 componentes, ajustada con los 21550 días de ERA5) + modelos entrenados con las etiquetas de AEMET. La C de la logística y la k de los vecinos se eligen aquí mirando la propia validación: la mejor cifra de (b) es algo optimista.

| familia | variante | top1 | top3 | f1_macro | brier |
| --- | --- | --- | --- | --- | --- |
| (a) | msl+z500, brutos, Font a las hora NT-27 | 27.1 | 51.6 | 20.0 | 0.862 |
| (a) | msl+z500, brutos, Font a las 12 UTC | 26.6 | 51.7 | 20.1 | 0.861 |
| (a) | msl+z500, anomalias, Font a las hora NT-27 | 26.4 | 47.8 | 18.4 | 0.88 |
| (a) | msl+z500, anomalias, Font a las 12 UTC | 25.8 | 48.4 | 18.2 | 0.88 |
| (a) | msl+z500+t850, brutos, Font a las hora NT-27 | 26.8 | 52.2 | 19.6 | 0.862 |
| (a) | msl+z500+t850, brutos, Font a las 12 UTC | 25.3 | 51.6 | 18.9 | 0.86 |
| (a) | msl+z500+t850, anomalias, Font a las hora NT-27 | 22.6 | 45.1 | 13.1 | 0.887 |
| (a) | msl+z500+t850, anomalias, Font a las 12 UTC | 22.5 | 46.6 | 15.1 | 0.88 |
| (b) | PCA 25 (anomalias, 92% var.) + centroides AEMET | 30.5 | 58.9 | 24.5 | 0.846 |
| (b) | PCA 25 (anomalias) + logística C=0.01 | 22.4 | 49.3 | 18.2 | 0.908 |
| (b) | PCA 25 (anomalias) + logística C=0.1 | 28.0 | 52.3 | 22.7 | 0.865 |
| (b) | PCA 25 (anomalias) + logística C=1.0 | 28.2 | 54.1 | 22.5 | 0.928 |
| (b) | PCA 25 (anomalias) + 5 vecinos | 25.4 | 46.7 | 16.9 | 1.004 |
| (b) | PCA 25 (anomalias) + 15 vecinos | 27.1 | 53.3 | 16.1 | 0.886 |
| (b) | PCA 25 (anomalias) + 30 vecinos | 27.6 | 55.9 | 15.6 | 0.858 |
| (b) | PCA 25 (brutos, 96% var.) + centroides AEMET | 30.7 | 59.5 | 24.7 | 0.84 |
| (b) | PCA 25 (brutos) + logística C=0.01 | 29.1 | 58.4 | 22.9 | 0.891 |
| (b) | PCA 25 (brutos) + logística C=0.1 | 30.8 | 59.6 | 25.0 | 0.825 |
| (b) | PCA 25 (brutos) + logística C=1.0 | 33.1 | 60.3 | 24.9 | 0.881 |
| (b) | PCA 25 (brutos) + 5 vecinos | 27.0 | 51.7 | 18.1 | 0.978 |
| (b) | PCA 25 (brutos) + 15 vecinos | 29.4 | 56.3 | 19.1 | 0.859 |
| (b) | PCA 25 (brutos) + 30 vecinos | 28.8 | 57.4 | 17.7 | 0.833 |

Mejor (a): msl+z500, brutos, Font a las hora NT-27 · mejor (b): PCA 25 (brutos) + logística C=1.0.

## Acierto por patrón (mejor (a) y mejor (b), %)

| patron | nombre | dias | acierto_a | acierto_b |
| --- | --- | --- | --- | --- |
| 1 | Altas presiones en el Atlántico subtropical | 71 | 31 | 11 |
| 2 | Anticiclón subtropical atlántico | 50 | 2 | 4 |
| 3 | Anticiclón atlántico-mediterráneo | 23 | 30 | 13 |
| 4 | Anticiclón peninsular | 57 | 30 | 44 |
| 5 | Anticiclón de las Azores y depresión térmica peninsular | 108 | 48 | 39 |
| 6 | Depresión del golfo de Vizcaya | 46 | 4 | 20 |
| 7 | Depresión británica | 61 | 8 | 23 |
| 8 | Anticiclón atlántico y depresión térmica peninsular | 78 | 53 | 38 |
| 9 | Altas presiones sobre el Atlántico y Europa | 129 | 60 | 69 |
| 10 | Depresión del golfo de Génova | 41 | 17 | 46 |
| 11 | Anticiclón centroeuropeo | 51 | 10 | 71 |
| 12 | Depresión atlántico-ibérica | 109 | 12 | 29 |
| 13 | Depresión del golfo de Cádiz | 28 | 4 | 29 |
| 14 | Depresión balear | 4 | 0 | 0 |
| 15 | Anticiclón ruso | 8 | 12 | 25 |
| 16 | Anticiclón británico-escandinavo | 59 | 29 | 49 |
| 17 | Anticiclón atlántico-europeo | 48 | 19 | 31 |
| 18 | Vaguada ibero-africana | 21 | 57 | 0 |
| 19 | Depresión fría peninsular de invierno | 6 | 0 | 0 |
| 20 | Depresión fría peninsular de verano | 24 | 12 | 4 |
| 21 | Pantano barométrico | 28 | 14 | 0 |
| 22 | Intensa circulación zonal a bajas latitudes | 30 | 3 | 17 |
| 23 | Circulación ondulada a bajas latitudes | 72 | 21 | 17 |

## Confusiones más frecuentes del mejor (b)

| aemet | modelo | días |
| --- | --- | --- |
| 5 | 20 | 20 |
| 9 | 5 | 16 |
| 12 | 6 | 15 |
| 6 | 12 | 15 |
| 5 | 8 | 14 |
| 5 | 9 | 13 |
| 1 | 2 | 13 |
| 23 | 7 | 12 |
