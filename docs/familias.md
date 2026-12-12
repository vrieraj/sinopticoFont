# Hito 4 · Fase 1: familias y estación

Generado por `patrones/familias.py`. 1739 días de AEMET, validación por años. Rasgos: PCA de 25 componentes de los campos brutos (MSLP, Z500, T850). Top-1, top-3, F1 macro y acierto de familia en %; Brier multiclase. Las C se eligen mirando la propia validación (algo optimista).

Familias (`config/familias.yaml`):

- **A · Verano y estancamiento**: 5, 8, 9, 20, 21
- **B · Flujo atlántico**: 1, 2, 6, 7, 22, 23
- **C · Anticiclón sobre la Península**: 3, 4, 18
- **D · Altas al norte y nordeste (bloqueo)**: 11, 14, 15, 16
- **E · Bajas al sur, suroeste o Mediterráneo**: 10, 12, 13, 17, 19

| variante | top1 | top3 | f1_macro | brier | familia_top1 |
| --- | --- | --- | --- | --- | --- |
| Plano · centroides AEMET (ref. hito 3) | 30.1 | 59.9 | 25.1 | 0.836 | 66.1 |
| Plano · logística C=0.1 (ref. hito 3) | 33.3 | 64.9 | 28.1 | 0.807 | 69.9 |
| Plano · logística C=0.1 + seno/coseno | 32.8 | 65.8 | 27.8 | 0.807 | 71.1 |
| Plano · centroides AEMET + prior estacional | 26.9 | 55.7 | 22.2 | 0.878 | 65.2 |
| Plano · logística C=0.1 + prior estacional | 31.1 | 62.1 | 26.1 | 0.844 | 68.4 |
| Jerárquico C=0.1/0.1 | 33.7 | 65.5 | 27.1 | 0.806 | 70.0 |
| Jerárquico C=0.1/0.1 + seno/coseno | 33.6 | 65.2 | 26.9 | 0.81 | 70.2 |
| Jerárquico C=0.1/0.1 + prior estacional | 31.5 | 62.7 | 25.5 | 0.851 | 68.7 |
| Jerárquico C=0.1/1.0 | 33.6 | 63.4 | 27.2 | 0.847 | 70.0 |
| Jerárquico C=0.1/1.0 + seno/coseno | 33.5 | 63.1 | 27.1 | 0.858 | 70.2 |
| Jerárquico C=0.1/1.0 + prior estacional | 31.8 | 62.3 | 25.5 | 0.898 | 67.9 |
| Jerárquico C=1.0/1.0 | 33.4 | 64.3 | 26.9 | 0.858 | 70.0 |
| Jerárquico C=1.0/1.0 + seno/coseno | 33.7 | 63.9 | 27.2 | 0.867 | 70.1 |
| Jerárquico C=1.0/1.0 + prior estacional | 32.1 | 62.9 | 25.8 | 0.906 | 68.6 |
| Jerárquico C=0.1/1.0 + seno/coseno + prior ×0.5 | 32.8 | 62.5 | 26.1 | 0.883 | 70.0 |
| Jerárquico C=0.1/1.0 + seno/coseno + prior ×1.0 | 31.5 | 62.2 | 25.0 | 0.915 | 68.3 |
