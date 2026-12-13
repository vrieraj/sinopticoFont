# Hito 4 · Stacking (gradient boosting + CNN)

Generado por `patrones/ensemble.py`. 1739 días de AEMET. Validación doble por años: el jefe de sala (logística sobre el logaritmo de las 46 probabilidades) aprende, para cada año evaluado, con predicciones de los otros años hechas por modelos que no los habían visto; nunca ve el año evaluado. Top-1, top-3, F1 macro, familia y ECE (error de calibración: diferencia media entre la confianza y el acierto) en %.

| variante | top1 | top3 | f1_macro | brier | familia_top1 | ece |
| --- | --- | --- | --- | --- | --- | --- |
| boosting solo | 40.4 | 69.3 | 32.3 | 0.839 | 71.7 | 28.9 |
| cnn solo | 35.8 | 63.0 | 30.4 | 0.82 | 68.3 | 10.6 |
| stacking C=0.01 | 43.2 | 72.4 | 31.9 | 0.719 | 73.7 | 2.4 |
| stacking C=0.01 equilibrado | 41.5 | 71.7 | 35.4 | 0.74 | 72.6 | 3.9 |
| stacking C=0.1 | 40.5 | 71.6 | 31.4 | 0.776 | 71.7 | 16.1 |
| stacking C=0.1 equilibrado | 38.5 | 70.1 | 31.8 | 0.806 | 69.6 | 17.1 |
| stacking C=1.0 | 37.8 | 67.9 | 29.9 | 0.878 | 69.2 | 28.8 |
| stacking C=1.0 equilibrado | 36.1 | 67.2 | 29.8 | 0.922 | 67.6 | 31.3 |

## Fiabilidad de «stacking C=0.01»

Días agrupados por la probabilidad que da al patrón elegido: si está bien calibrado, el acierto se parece a la confianza.

| confianza | dias | confianza_media | acierto |
| --- | --- | --- | --- |
| 10%-20% | 106 | 16.0 | 21.0 |
| 20%-30% | 361 | 25.0 | 25.0 |
| 30%-40% | 402 | 35.0 | 35.0 |
| 40%-50% | 289 | 45.0 | 43.0 |
| 50%-60% | 207 | 55.0 | 57.0 |
| 60%-70% | 154 | 65.0 | 60.0 |
| 70%-80% | 97 | 75.0 | 63.0 |
| 80%-90% | 86 | 85.0 | 77.0 |
| 90%-100% | 37 | 93.0 | 92.0 |
## Comprobaciones (13/12/2026)

- **Regularización del jefe de sala**: C = 0,001 / 0,003 / 0,01 / 0,03 → top-1 40,8 / 42,4 / 43,2 / 42,7 %; Brier
  0,771 / 0,729 / 0,719 / 0,736. C = 0,01 es un máximo de verdad, no el borde de la rejilla. (Se elige mirando la
  propia validación: algo optimista, pero la curva es suave.)
- **¿Cuánto pone la CNN?** El jefe de sala solo con el boosting (es decir, recalibrar el boosting): 42,6 / 71,4 /
  F1 29,6 / Brier 0,726. La mayor parte de la mejora es **calibración**: el boosting, entrenado con clases
  equilibradas, infravalora los patrones frecuentes y se pasa de seguro; el jefe de sala, sin equilibrar, lo
  corrige. La CNN añade +0,6 top-1, +1,0 top-3, **+2,3 F1 macro** (patrones raros) y algo de Brier.
- CNN con canales físicos (`docs/cnn_fisica.md`): peor que la de 3 canales (33,8 % frente a 35,8 %); no se usa.
