# Hito 4 · Fase 2: CNN

Generado por `patrones/cnn.py`. 1152 días de AEMET, validación por años. Referencias: PCA + jerárquico 33,8 % top-1 / 60,3 % top-3 / Brier 0,812 / familia 70,3 % (`docs/familias.md`).

| variante | top1 | top3 | f1_macro | brier | familia_top1 |
| --- | --- | --- | --- | --- | --- |
| CNN congelada + centroides AEMET | 27.0 | 54.6 | 21.9 | 0.877 | 56.6 |
| CNN congelada + logística C=0.1 | 29.9 | 58.7 | 23.0 | 0.855 | 59.4 |
| CNN congelada + jerárquico C=0.1/0.1 + seno/coseno | 32.3 | 59.2 | 23.4 | 0.835 | 63.0 |
| CNN preentrenada + ajuste fino | 33.1 | 59.3 | 25.7 | 0.841 | 66.4 |
| CNN desde cero (sin preentrenar) | 33.9 | 58.4 | 27.0 | 0.841 | 68.1 |
