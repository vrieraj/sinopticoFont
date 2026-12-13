# Hito 4 · Rasgos de pares entre elementos («grafo aplanado»)

Generado por `patrones/pares.py`. 1739 días de AEMET, validación por años. A los 120 rasgos de `elementos.py` se añaden 134 de relación: diferencias de MSLP y dorsal entre zonas, Z500 por zona, alta y baja principales y su vector, elementos más cercanos a la Península (distancia y rumbo) y flujo en 500 hPa. Top-1, top-3, F1 macro y familia en %; Brier multiclase.

| variante | top1 | top3 | f1_macro | brier | familia_top1 |
| --- | --- | --- | --- | --- | --- |
| Elementos + logística (referencia) | 35.7 | 66.3 | 30.2 | 0.813 | 68.5 |
| Elementos + PCA + gradient boosting (referencia) | 38.2 | 67.0 | 28.4 | 0.868 | 69.6 |
| Elementos + pares + logística | 37.2 | 68.3 | 31.4 | 0.837 | 69.7 |
| Elementos + pares + gradient boosting | 39.9 | 68.1 | 31.1 | 0.873 | 72.2 |
| Elementos + pares + PCA + gradient boosting | 39.7 | 69.4 | 31.5 | 0.861 | 72.1 |

## Rasgos más usados (elementos + pares, gradient boosting, último año fuera, permutación)

| rasgo | importancia |
| --- | --- |
| dorsal_cadiz | 0.0273 |
| flujo500_peninsula_intensidad | 0.0182 |
| dana_cercana_prom | 0.0136 |
| ddorsal_peninsula__norte_africa | 0.0091 |
| dia_coseno | 0.0068 |
| flujo_seno | 0.0068 |
| dmsl_britanicas__vizcaya | 0.0068 |
| baja_cercana_valor | 0.0068 |
| dmsl_azores__norte_africa | 0.0045 |
| dmsl_vizcaya__escandinavia | 0.0045 |
| flujo500_cadiz_intensidad | 0.0045 |
| ddorsal_peninsula__mediterraneo | 0.0045 |
| dmsl_peninsula__mediterraneo | 0.0045 |
| msl_cadiz | 0.0023 |
| dmsl_azores__peninsula | 0.0023 |
| dmsl_azores__cadiz | 0.0023 |
| dmsl_britanicas__mediterraneo | 0.0023 |
| dmsl_atlantico_norte__norte_africa | 0.0023 |
| ddorsal_azores__atlantico_norte | 0.0023 |
| dmsl_escandinavia__cadiz | 0.0023 |
| baja_norte_africa_dlat | 0.0023 |
| t850_peninsula | 0.0023 |
| ddorsal_peninsula__cadiz | 0.0023 |
| dana_cercana_seno | 0.0023 |
| flujo500_peninsula_coseno | 0.0023 |
