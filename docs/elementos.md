# Hito 4 · Clasificador por elementos sinópticos

Generado por `patrones/elementos.py`. 1739 días de AEMET, validación por años. 120 rasgos por día: centros de alta y baja por zonas (prominencia y posición), dorsal/vaguada, DANAs, flujo geostrófico y valores peninsulares. Top-1, top-3, F1 macro y familia en %; Brier multiclase.

| variante | top1 | top3 | f1_macro | brier | familia_top1 |
| --- | --- | --- | --- | --- | --- |
| PCA + jerárquico (referencia fase 1) | 33.6 | 65.2 | 26.9 | 0.81 | 70.2 |
| Elementos + logística C=0.1 | 35.7 | 66.3 | 30.2 | 0.813 | 68.5 |
| Elementos + jerárquico C=0.1/0.1 | 35.5 | 66.3 | 29.9 | 0.823 | 69.1 |
| Elementos + gradient boosting | 37.6 | 65.5 | 28.1 | 0.891 | 69.2 |
| Elementos + PCA + jerárquico | 36.2 | 65.0 | 30.4 | 0.837 | 69.2 |
| Elementos + PCA + gradient boosting | 38.2 | 67.0 | 28.4 | 0.868 | 69.6 |

## Rasgos más usados por el gradient boosting (último año fuera, permutación)

| rasgo | importancia |
| --- | --- |
| dia_coseno | 0.0455 |
| dorsal_cadiz | 0.0432 |
| dorsal_norte_africa | 0.0409 |
| baja_norte_africa_prom | 0.0227 |
| dorsal_mediterraneo | 0.0205 |
| flujo_intensidad | 0.0182 |
| alta_atlantico_norte_prom | 0.0136 |
| baja_atlantico_norte_dlat | 0.0091 |
| alta_peninsula_valor | 0.0091 |
| msl_cadiz | 0.0091 |
| msl_azores | 0.0068 |
| dorsal_europa_central | 0.0068 |
| alta_europa_central_dlon | 0.0068 |
| alta_peninsula_prom | 0.0068 |
| msl_norte_africa | 0.0045 |
| dana_cadiz | 0.0045 |
| baja_peninsula_prom | 0.0045 |
| baja_norte_africa_dlon | 0.0045 |
| baja_escandinavia_dlat | 0.0023 |
| msl_mediterraneo | 0.0023 |
