# Hito 4 · Fase 2: CNN

Generado por `patrones/cnn.py`. 1739 días de AEMET, validación por años. Referencias: PCA + jerárquico 33,8 % top-1 / 60,3 % top-3 / Brier 0,812 / familia 70,3 % (`docs/familias.md`).

| variante | top1 | top3 | f1_macro | brier | familia_top1 |
| --- | --- | --- | --- | --- | --- |
| CNN congelada + centroides AEMET | 26.5 | 52.0 | 21.8 | 0.876 | 56.6 |
| CNN congelada + logística C=0.1 | 29.7 | 58.7 | 24.9 | 0.851 | 62.2 |
| CNN congelada + jerárquico C=0.1/0.1 + seno/coseno | 31.9 | 60.1 | 24.6 | 0.838 | 65.0 |
| CNN preentrenada + ajuste fino | 35.8 | 63.0 | 30.4 | 0.82 | 68.3 |
| CNN desde cero (sin preentrenar) | 33.4 | 61.5 | 29.7 | 0.844 | 67.1 |

## Intentos de mejora (22/12/2026)

Añadido a mano. La CNN sola mejora, pero el conjunto de tres expertos (boosting + CNN + reglas) no: **se mantiene la CNN actual**.

| CNN | sola top1 | sola top3 | sola brier |
| --- | --- | --- | --- |
| Actual (preentrenamiento contrastivo) | 35.8 | 63.0 | 0.820 |
| Misma receta, otra semilla | 34.0 | 62.4 | 0.832 |
| Preentrenada prediciendo los rasgos físicos (1940-2019) | 37.0 | 65.8 | 0.793 |
| Lo mismo, con 3 canales más de anomalías | 36.6 | 67.0 | 0.802 |
| Media de tres semillas | 37.7 | 67.5 | 0.784 |
| Media de la actual y la de rasgos físicos | 38.5 | 67.3 | 0.775 |

Dentro del conjunto, con validación doble por años:

| CNN del conjunto | top1 | top3 | f1_macro | brier |
| --- | --- | --- | --- | --- |
| Actual | 44.1 | 74.8 | 33.2 | 0.710 |
| Rasgos físicos | 44.0 | 74.1 | 32.9 | 0.719 |
| Media de las dos | 43.6 | 74.3 | 32.6 | 0.713 |
| Las dos como expertos separados | 43.6 | 74.2 | 34.0 | 0.717 |

Diferencias dentro del ruido (IC95 de la media frente a la actual: top-1 −1,8 a +0,7).
