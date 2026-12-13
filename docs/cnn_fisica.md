# Hito 4 · CNN con canales físicos

Canales: msl, z500, t850, gradiente_msl, laplaciano_msl, laplaciano_z500, dorsal, mascara_altas, mascara_bajas. Preentrenamiento contrastivo de 30 épocas. Referencia sin canales físicos (`docs/cnn.md`): preentrenada + ajuste fino 35,8 / 63,0 / F1 30,4.

Generado por `patrones/cnn.py`. 1739 días de AEMET, validación por años. Referencias: PCA + jerárquico 33,8 % top-1 / 60,3 % top-3 / Brier 0,812 / familia 70,3 % (`docs/familias.md`).

| variante | top1 | top3 | f1_macro | brier | familia_top1 |
| --- | --- | --- | --- | --- | --- |
| CNN congelada + jerárquico C=0.1/0.1 + seno/coseno | 31.8 | 60.6 | 24.5 | 0.84 | 65.3 |
| CNN preentrenada + ajuste fino | 33.8 | 61.4 | 28.1 | 0.828 | 67.5 |
