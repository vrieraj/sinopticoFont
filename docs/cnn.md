# Hito 4 · Fase 2: CNN

Generado por `patrones/cnn.py`. 1739 días de AEMET, validación por años. Referencias: PCA + jerárquico 33,8 % top-1 / 60,3 % top-3 / Brier 0,812 / familia 70,3 % (`docs/familias.md`).

| variante | top1 | top3 | f1_macro | brier | familia_top1 |
| --- | --- | --- | --- | --- | --- |
| CNN congelada + centroides AEMET | 26.5 | 52.0 | 21.8 | 0.876 | 56.6 |
| CNN congelada + logística C=0.1 | 29.7 | 58.7 | 24.9 | 0.851 | 62.2 |
| CNN congelada + jerárquico C=0.1/0.1 + seno/coseno | 31.9 | 60.1 | 24.6 | 0.838 | 65.0 |
| CNN preentrenada + ajuste fino | 35.8 | 63.0 | 30.4 | 0.82 | 68.3 |
| CNN desde cero (sin preentrenar) | 33.4 | 61.5 | 29.7 | 0.844 | 67.1 |
