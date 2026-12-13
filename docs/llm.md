# Hito 4 · Prueba de un LLM (Groq) como clasificador

**Prueba parada a los 40 días (12/12/2026)**: el resultado era claro. Si eligiera al azar entre los 3 candidatos del modelo acertaría ~23 %; el LLM se queda por debajo. Sus razones suenan bien pero se agarran a palabras del catálogo (una línea por tipo): «vaguada sobre la Península» → 12 o 23; «baja en Islas Británicas» → 7 (su error más repetido); a veces elige un tipo reconociendo que no es su época. El texto pierde la escala relativa que el gradient boosting aprovecha. Conclusión: un LLM con el mapa en palabras no sirve para decidir; sí puede servir para **explicar** la elección del modelo (juego, web).

Generado por `patrones/llm.py`. Modelo `openai/gpt-oss-120b` (temperatura 0). 40 días etiquetados al azar; el modelo numérico, validado por años (no ha visto el año del día). El LLM recibe el mapa descrito con los elementos detectados y el catálogo de Font (rasgos y época de cada tipo). Error típico de un acierto del 35 % con 40 días: ±7.5 puntos.

| variante | top1 | top3 |
| --- | --- | --- |
| Modelo (elementos + pares + PCA, gradient boosting) | 47.5 | 67.5 |
| LLM solo (23 tipos) | 17.5 | 32.5 |
| LLM reordena el top-3 del modelo | 17.5 | 67.5 |

El LLM «solo» coincide con el top-1 del modelo el 22 % de los días.

## Ejemplo de descripción

```
Fecha: 9 de diciembre (12 UTC). Dominio: 25-60°N, 35°O-15°E.
Centros de alta presión (MSLP): 1034 hPa en Atlántico norte (54°N 31°O, destaca 3 hPa sobre su entorno); 1045 hPa en Islas Británicas (57°N 5°O, destaca 4 hPa sobre su entorno).
Centros de baja presión (MSLP): 1006 hPa en Mediterráneo occidental (42°N 11°E, destaca 5 hPa sobre su entorno); 1015 hPa en golfo de Cádiz (30°N 5°O, destaca 3 hPa sobre su entorno).
La alta más cercana a la Península (1045 hPa) está a 1888 km del centro peninsular, hacia el N.
La baja más cercana a la Península (1015 hPa) está a 1114 km del centro peninsular, hacia el S.
Depresiones aisladas en 500 hPa (DANA, mínimo cerrado de geopotencial): Atlántico norte, Mediterráneo occidental.
En 500 hPa: dorsal en Azores (+119 m respecto a la media de su latitud); vaguada en Europa central (-154 m respecto a la media de su latitud); vaguada en Península Ibérica (-103 m respecto a la media de su latitud); vaguada en Mediterráneo occidental (-194 m respecto a la media de su latitud).
Flujo en superficie sobre la Península: del N, fuerte.
Flujo en 500 hPa sobre la Península: del N, fuerte.
Flujo en 500 hPa sobre el golfo de Cádiz: del NO, fuerte.
Valores medios en la Península: MSLP 1020 hPa, Z500 5552 m, T850 0 °C.
```
