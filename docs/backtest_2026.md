# Hito 5 · Backtest con el ECMWF ENS (2026)

Generado por `patrones/backtest.py`. Pasadas de las 00 UTC del 01/01 al 19/04/2026; modelo congelado a 31/12/2025. Probabilidad del ENS = media de los 51 miembros. Evaluación con los días que AEMET etiqueta con un patrón 1-23 (~88 por plazo, error típico ±5 puntos). Top-1, top-3, familia y ECE en %.

## Top-1 por plazo

| plazo | ENS (media de 51) | climatología del mes | control | persistencia (D−1) | pronóstico perfecto (ERA5) |
| --- | --- | --- | --- | --- | --- |
| 0 | 42.0 | 12.5 | 43.2 | 38.6 | 45.5 |
| 1 | 47.1 | 12.6 | 47.1 | 25.3 | 44.8 |
| 2 | 44.2 | 12.8 | 45.3 | 22.1 | 44.2 |
| 3 | 42.4 | 12.9 | 43.5 | 18.8 | 44.7 |
| 4 | 44.0 | 13.1 | 39.3 | 20.2 | 44.0 |
| 5 | 48.2 | 13.3 | 44.6 | 22.9 | 44.6 |
| 6 | 42.2 | 13.3 | 44.6 | 18.1 | 44.6 |
| 7 | 41.0 | 13.3 | 32.5 | 14.5 | 44.6 |
| 8 | 34.1 | 13.4 | 30.5 | 11.0 | 45.1 |
| 9 | 35.8 | 13.6 | 25.9 | 12.3 | 45.7 |
| 10 | 29.6 | 13.6 | 21.0 | 12.3 | 45.7 |
| 11 | 33.3 | 13.6 | 17.3 | 14.8 | 45.7 |
| 12 | 31.2 | 13.8 | 17.5 | 13.8 | 46.2 |
| 13 | 27.8 | 13.9 | 15.2 | 8.9 | 45.6 |
| 14 | 30.4 | 13.9 | 15.2 | 5.1 | 45.6 |

## Todas las métricas

| plazo | referencia | dias | top1 | top3 | familia_top1 | brier | ece |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | ENS (media de 51) | 88 | 42.0 | 80.7 | 79.5 | 0.689 | 13.9 |
| 0 | control | 88 | 43.2 | 80.7 | 79.5 | 0.689 | 17.8 |
| 0 | pronóstico perfecto (ERA5) | 88 | 45.5 | 81.8 | 78.4 | 0.697 | 15.8 |
| 0 | persistencia (D−1) | 88 | 38.6 | 46.6 | 71.6 | 0.889 | 23.1 |
| 0 | climatología del mes | 88 | 12.5 | 14.8 | 46.6 | 0.977 | 8.2 |
| 1 | ENS (media de 51) | 87 | 47.1 | 80.5 | 78.2 | 0.7 | 13.4 |
| 1 | control | 87 | 47.1 | 80.5 | 78.2 | 0.7 | 17.7 |
| 1 | pronóstico perfecto (ERA5) | 87 | 44.8 | 81.6 | 78.2 | 0.701 | 15.4 |
| 1 | persistencia (D−1) | 87 | 25.3 | 33.3 | 60.9 | 1.05 | 36.5 |
| 1 | climatología del mes | 87 | 12.6 | 14.9 | 47.1 | 0.976 | 8.1 |
| 2 | ENS (media de 51) | 86 | 44.2 | 79.1 | 80.2 | 0.702 | 12.0 |
| 2 | control | 86 | 45.3 | 81.4 | 76.7 | 0.711 | 10.4 |
| 2 | pronóstico perfecto (ERA5) | 86 | 44.2 | 81.4 | 77.9 | 0.706 | 15.7 |
| 2 | persistencia (D−1) | 86 | 22.1 | 30.2 | 58.1 | 1.088 | 39.6 |
| 2 | climatología del mes | 86 | 12.8 | 15.1 | 47.7 | 0.976 | 7.9 |
| 3 | ENS (media de 51) | 85 | 42.4 | 77.6 | 81.2 | 0.694 | 8.8 |
| 3 | control | 85 | 43.5 | 80.0 | 78.8 | 0.704 | 10.8 |
| 3 | pronóstico perfecto (ERA5) | 85 | 44.7 | 81.2 | 77.6 | 0.706 | 15.4 |
| 3 | persistencia (D−1) | 85 | 18.8 | 28.2 | 56.5 | 1.127 | 42.9 |
| 3 | climatología del mes | 85 | 12.9 | 15.3 | 48.2 | 0.975 | 7.8 |
| 4 | ENS (media de 51) | 84 | 44.0 | 75.0 | 77.4 | 0.7 | 8.6 |
| 4 | control | 84 | 39.3 | 73.8 | 70.2 | 0.718 | 7.9 |
| 4 | pronóstico perfecto (ERA5) | 84 | 44.0 | 81.0 | 77.4 | 0.707 | 14.7 |
| 4 | persistencia (D−1) | 84 | 20.2 | 29.8 | 56.0 | 1.11 | 41.5 |
| 4 | climatología del mes | 84 | 13.1 | 15.5 | 48.8 | 0.974 | 7.6 |
| 5 | ENS (media de 51) | 83 | 48.2 | 75.9 | 77.1 | 0.693 | 13.0 |
| 5 | control | 83 | 44.6 | 77.1 | 74.7 | 0.677 | 8.2 |
| 5 | pronóstico perfecto (ERA5) | 83 | 44.6 | 81.9 | 77.1 | 0.703 | 14.7 |
| 5 | persistencia (D−1) | 83 | 22.9 | 32.5 | 57.8 | 1.078 | 38.8 |
| 5 | climatología del mes | 83 | 13.3 | 15.7 | 49.4 | 0.973 | 7.4 |
| 6 | ENS (media de 51) | 83 | 42.2 | 69.9 | 74.7 | 0.719 | 13.1 |
| 6 | control | 83 | 44.6 | 74.7 | 72.3 | 0.699 | 8.0 |
| 6 | pronóstico perfecto (ERA5) | 83 | 44.6 | 81.9 | 77.1 | 0.703 | 14.7 |
| 6 | persistencia (D−1) | 83 | 18.1 | 27.7 | 56.6 | 1.136 | 43.7 |
| 6 | climatología del mes | 83 | 13.3 | 15.7 | 49.4 | 0.973 | 7.4 |
| 7 | ENS (media de 51) | 83 | 41.0 | 68.7 | 69.9 | 0.765 | 15.9 |
| 7 | control | 83 | 32.5 | 61.4 | 59.0 | 0.797 | 9.7 |
| 7 | pronóstico perfecto (ERA5) | 83 | 44.6 | 81.9 | 77.1 | 0.703 | 14.7 |
| 7 | persistencia (D−1) | 83 | 14.5 | 24.1 | 48.2 | 1.18 | 47.3 |
| 7 | climatología del mes | 83 | 13.3 | 15.7 | 49.4 | 0.973 | 7.4 |
| 8 | ENS (media de 51) | 82 | 34.1 | 67.1 | 72.0 | 0.797 | 7.9 |
| 8 | control | 82 | 30.5 | 63.4 | 65.9 | 0.832 | 14.7 |
| 8 | pronóstico perfecto (ERA5) | 82 | 45.1 | 81.7 | 76.8 | 0.699 | 15.2 |
| 8 | persistencia (D−1) | 82 | 11.0 | 20.7 | 48.8 | 1.221 | 50.8 |
| 8 | climatología del mes | 82 | 13.4 | 15.9 | 48.8 | 0.973 | 7.3 |
| 9 | ENS (media de 51) | 81 | 35.8 | 67.9 | 70.4 | 0.819 | 11.7 |
| 9 | control | 81 | 25.9 | 50.6 | 60.5 | 0.921 | 13.5 |
| 9 | pronóstico perfecto (ERA5) | 81 | 45.7 | 81.5 | 76.5 | 0.699 | 15.7 |
| 9 | persistencia (D−1) | 81 | 12.3 | 22.2 | 48.1 | 1.205 | 49.4 |
| 9 | climatología del mes | 81 | 13.6 | 16.0 | 48.1 | 0.972 | 7.1 |
| 10 | ENS (media de 51) | 81 | 29.6 | 60.5 | 69.1 | 0.849 | 10.4 |
| 10 | control | 81 | 21.0 | 45.7 | 55.6 | 0.953 | 18.4 |
| 10 | pronóstico perfecto (ERA5) | 81 | 45.7 | 81.5 | 76.5 | 0.699 | 15.7 |
| 10 | persistencia (D−1) | 81 | 12.3 | 22.2 | 49.4 | 1.205 | 49.4 |
| 10 | climatología del mes | 81 | 13.6 | 16.0 | 48.1 | 0.972 | 7.1 |
| 11 | ENS (media de 51) | 81 | 33.3 | 58.0 | 66.7 | 0.859 | 13.1 |
| 11 | control | 81 | 17.3 | 44.4 | 53.1 | 0.981 | 20.8 |
| 11 | pronóstico perfecto (ERA5) | 81 | 45.7 | 81.5 | 76.5 | 0.699 | 15.7 |
| 11 | persistencia (D−1) | 81 | 14.8 | 24.7 | 50.6 | 1.175 | 46.9 |
| 11 | climatología del mes | 81 | 13.6 | 16.0 | 48.1 | 0.972 | 7.1 |
| 12 | ENS (media de 51) | 80 | 31.2 | 58.8 | 63.7 | 0.869 | 12.2 |
| 12 | control | 80 | 17.5 | 40.0 | 55.0 | 1.001 | 22.4 |
| 12 | pronóstico perfecto (ERA5) | 80 | 46.2 | 81.2 | 76.2 | 0.693 | 16.5 |
| 12 | persistencia (D−1) | 80 | 13.8 | 25.0 | 50.0 | 1.188 | 48.0 |
| 12 | climatología del mes | 80 | 13.8 | 16.2 | 47.5 | 0.971 | 6.9 |
| 13 | ENS (media de 51) | 79 | 27.8 | 57.0 | 63.3 | 0.874 | 9.3 |
| 13 | control | 79 | 15.2 | 34.2 | 49.4 | 1.05 | 25.9 |
| 13 | pronóstico perfecto (ERA5) | 79 | 45.6 | 81.0 | 75.9 | 0.699 | 16.1 |
| 13 | persistencia (D−1) | 79 | 8.9 | 21.5 | 48.1 | 1.247 | 52.9 |
| 13 | climatología del mes | 79 | 13.9 | 16.5 | 46.8 | 0.97 | 6.7 |
| 14 | ENS (media de 51) | 79 | 30.4 | 48.1 | 60.8 | 0.891 | 12.6 |
| 14 | control | 79 | 15.2 | 38.0 | 39.2 | 1.051 | 25.1 |
| 14 | pronóstico perfecto (ERA5) | 79 | 45.6 | 81.0 | 75.9 | 0.699 | 16.1 |
| 14 | persistencia (D−1) | 79 | 5.1 | 16.5 | 44.3 | 1.292 | 56.7 |
| 14 | climatología del mes | 79 | 13.9 | 16.5 | 46.8 | 0.97 | 6.7 |

## Tres expertos (22/12/2026)

Añadido a mano; lo de arriba es el modelo anterior (boosting + CNN). Mismas 109 pasadas, modelo entrenado hasta 2025, etiquetas hasta el 26/04/2026 (1.294 casos).

| plazo | top1 | top3 |
| --- | --- | --- |
| D+0 | 48.9 | 83.0 |
| D+1 | 47.1 | 83.9 |
| D+2 | 48.3 | 83.9 |
| D+3 | 46.0 | 83.9 |
| D+4 | 46.5 | 79.1 |
| D+5 | 45.3 | 79.1 |
| D+6 | 40.2 | 72.4 |
| D+7 | 38.6 | 68.2 |
| D+8 | 31.0 | 64.4 |
| D+9 | 33.7 | 61.6 |
| D+10 | 31.4 | 55.8 |
| D+11 | 34.9 | 55.8 |
| D+12 | 34.1 | 52.9 |
| D+13 | 28.6 | 57.1 |
| D+14 | 29.8 | 47.6 |

Mismos casos, anterior → tres expertos: D+0-3 44,4 / 79,7 → 47,6 / 83,7 (IC95 de la mejora del top-3: 0,9 a 7,6); D+4-7 44,4 / 72,0 → 42,7 / 74,6; D+8-14 32,3 / 58,5 → 32,1 / 56,5.
