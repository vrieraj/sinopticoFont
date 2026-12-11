# Hito 4 · Fase 1: familias y estación

Generado por `patrones/familias.py`. 1152 días de AEMET, validación por años. Rasgos: PCA de 25 componentes de los campos brutos (MSLP, Z500, T850). Top-1, top-3, F1 macro y acierto de familia en %; Brier multiclase. Las C se eligen mirando la propia validación (algo optimista).

Familias (`config/familias.yaml`):

- **A · Verano y estancamiento**: 5, 8, 9, 20, 21
- **B · Flujo atlántico**: 1, 2, 6, 7, 22, 23
- **C · Anticiclón sobre la Península**: 3, 4, 18
- **D · Altas al norte y nordeste (bloqueo)**: 11, 14, 15, 16
- **E · Bajas al sur, suroeste o Mediterráneo**: 10, 12, 13, 17, 19

| variante | top1 | top3 | f1_macro | brier | familia_top1 |
| --- | --- | --- | --- | --- | --- |
| Plano · centroides AEMET (ref. hito 3) | 30.7 | 59.5 | 24.7 | 0.84 | 66.1 |
| Plano · logística C=0.1 (ref. hito 3) | 30.8 | 59.6 | 25.0 | 0.825 | 69.2 |
| Plano · logística C=0.1 + seno/coseno | 30.4 | 57.8 | 23.6 | 0.83 | 68.9 |
| Plano · centroides AEMET + prior estacional | 25.6 | 53.1 | 19.9 | 0.904 | 63.7 |
| Plano · logística C=0.1 + prior estacional | 27.0 | 54.4 | 20.4 | 0.879 | 65.2 |
| Jerárquico C=0.1/0.1 | 33.6 | 60.4 | 25.2 | 0.806 | 69.4 |
| Jerárquico C=0.1/0.1 + seno/coseno | 33.8 | 60.3 | 25.4 | 0.812 | 70.3 |
| Jerárquico C=0.1/0.1 + prior estacional | 29.4 | 56.1 | 21.5 | 0.866 | 68.2 |
| Jerárquico C=0.1/1.0 | 34.3 | 56.7 | 25.3 | 0.854 | 69.4 |
| Jerárquico C=0.1/1.0 + seno/coseno | 33.9 | 57.1 | 24.5 | 0.862 | 70.3 |
| Jerárquico C=0.1/1.0 + prior estacional | 31.7 | 55.1 | 23.5 | 0.918 | 67.6 |
| Jerárquico C=1.0/1.0 | 33.8 | 58.2 | 24.9 | 0.878 | 69.3 |
| Jerárquico C=1.0/1.0 + seno/coseno | 34.0 | 59.0 | 24.7 | 0.886 | 70.0 |
| Jerárquico C=1.0/1.0 + prior estacional | 31.4 | 56.3 | 23.3 | 0.935 | 68.4 |
| Jerárquico C=0.1/1.0 + seno/coseno + prior ×0.5 | 32.5 | 55.7 | 23.8 | 0.894 | 69.1 |
| Jerárquico C=0.1/1.0 + seno/coseno + prior ×1.0 | 31.1 | 54.9 | 22.2 | 0.931 | 67.4 |
