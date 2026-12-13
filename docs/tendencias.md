# Hito 4 · Tendencias de los elementos

Generado por `patrones/tendencias.py`. 1739 días de AEMET, validación por años. A los rasgos de elementos y pares se añaden 150 de tendencia (hoy menos ayer y menos anteayer). Referencia sin tendencias con gradient boosting: `docs/pares.md` (mismo código y semilla). Top-1, top-3, F1 macro y familia en %; Brier multiclase.

| variante | top1 | top3 | f1_macro | brier | familia_top1 |
| --- | --- | --- | --- | --- | --- |
| Elementos + pares + logística (referencia) | 37.2 | 68.2 | 31.4 | 0.837 | 69.9 |
| Elementos + pares + tendencias + logística | 38.1 | 67.7 | 31.9 | 0.847 | 70.4 |
| Elementos + pares + tendencias + gradient boosting | 40.4 | 69.3 | 32.3 | 0.839 | 71.7 |

## Rasgos más usados (con tendencias, gradient boosting, último año fuera, permutación)

| rasgo | importancia |
| --- | --- |
| dorsal_cadiz | 0.0545 |
| dmsl_britanicas__vizcaya | 0.0341 |
| dia_coseno | 0.0318 |
| msl_cadiz | 0.0205 |
| flujo500_peninsula_intensidad | 0.0205 |
| dmsl_azores__atlantico_norte | 0.0205 |
| dmsl_azores__escandinavia | 0.0159 |
| alta_principal_valor | 0.0159 |
| baja_cercana_valor | 0.0159 |
| dorsal_norte_africa | 0.0159 |
| ddorsal_atlantico_norte__cadiz | 0.0136 |
| msl_norte_africa | 0.0136 |
| dmsl_europa_central__norte_africa | 0.0136 |
| d2_z500_escandinavia | 0.0136 |
| dmsl_europa_central__cadiz | 0.0136 |
| dmsl_atlantico_norte__cadiz | 0.0136 |
| dmsl_azores__britanicas | 0.0136 |
| flujo500_cadiz_intensidad | 0.0136 |
| dana_cercana_coseno | 0.0136 |
| ddorsal_azores__peninsula | 0.0136 |
| dmsl_azores__mediterraneo | 0.0136 |
| dmsl_britanicas__cadiz | 0.0114 |
| dmsl_azores__europa_central | 0.0114 |
| flujo_seno | 0.0114 |
| ddorsal_peninsula__mediterraneo | 0.0114 |
