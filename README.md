# sinopticoFont

**El pronóstico del ECMWF traducido a patrones sinópticos de Font** (23 tipos para la Península Ibérica y
Baleares): cada mañana, un modelo de aprendizaje automático clasifica los 50 miembros del ensemble del ECMWF para
los próximos 15 días y da la probabilidad de cada patrón. Web: **https://vrieraj.github.io/sinopticoFont/** · datos
abiertos en la [API](#api) para quien quiera usarlos: boletines de riesgo de incendio, divulgación, investigación…

> La clasificación no es de AEMET: el modelo aprendió de los días que AEMET etiqueta en sus informes. El plan de
> trabajo y las decisiones están en [`CLAUDE.md`](CLAUDE.md); los experimentos, en [`docs/`](docs/).

## Los patrones sinópticos de Font

José María **Font Tullot** (*Climatología de España y Portugal*, 1983 y 2000) clasificó las situaciones
atmosféricas que afectan a la Península y Baleares en **23 tipos**, según dónde están los anticiclones, las
borrascas y la corriente del oeste en altura. Cada tipo trae un tiempo característico (lluvias en el oeste, poniente,
calor seco, temporales de levante…), así que nombrar el patrón resume en una palabra el tiempo de varios días.

AEMET recuperó la clasificación en la **Nota Técnica 27**, «Recuperación de la clasificación sinóptica de Font»
(C. Santos, A. Subías y A. Roa, 2019; [PDF](https://www.aemet.es/documentos/es/conocermas/recursos_en_linea/publicaciones_y_estudios/publicaciones/NT_27_AEMET/NT_27_AEMET.pdf),
[doi:10.31978/639-19-013-7](https://doi.org/10.31978/639-19-013-7)), con un día de ejemplo de cada tipo
redibujado con el reanálisis ERA40 (resumen en aemetblog:
[parte I](https://aemetblog.es/2022/03/29/recuperacion-de-la-clasificacion-sinoptica-de-font-reconstruccion-con-el-reanalisis-era40-parte-i/)
y [parte II](https://aemetblog.es/2022/03/31/recuperacion-de-la-clasificacion-sinoptica-de-font-reconstruccion-con-el-reanalisis-era40-parte-ii/)).
Desde entonces, los **informes operativos semanales** de AEMET en aemetblog.es nombran el patrón de Font de cada
día: son nuestras etiquetas.

**Peio Oria** (AEMET Navarra) y colaboradores clasificaron cada día de 2001-2015 con ERA5 y lo cruzaron con la
estadística de incendios forestales (EGIF): los tipos **4, 5, 9 y 21** reúnen casi el **75 % de los incendios de más
de 100 ha**; el **9** («Altas presiones sobre el Atlántico y Europa») es el de más peso, y en la cornisa cantábrica
destaca el **4** (anticiclón peninsular, viento sur resecado). Además, los días al año del tipo 9 se han duplicado
desde 1950. Ver «[Patrones sinópticos en la Península Ibérica y Baleares](https://aemetblog.es/2022/05/29/patrones-sinopticos-en-la-peninsula-iberica-y-baleares/)»
(aemetblog, 2022) y la ponencia en las Jornadas de la AME
([resumen](https://jornadas.ame-web.org/resumenes/086.pdf), [presentación](https://jornadas.ame-web.org/resumenes/Presentacion-086.pdf)).
Por eso este pronóstico interesa a la prevención de incendios.

| Nº | Código | Nombre | Nº | Código | Nombre |
|---|---|---|---|---|---|
| 1 | IZ | Altas presiones en el Atlántico subtropical | 13 | ID | Depresión del golfo de Cádiz |
| 2 | IZ | Anticiclón subtropical atlántico | 14 | ID | Depresión balear |
| 3 | IZ | Anticiclón atlántico-mediterráneo | 15 | IDi | Anticiclón ruso |
| 4 | IZi | Anticiclón peninsular | 16 | IDi | Anticiclón británico-escandinavo |
| 5 | IZe | Anticiclón de las Azores y depresión térmica peninsular | 17 | IDi | Anticiclón atlántico-europeo |
| 6 | IMi | Depresión del golfo de Vizcaya | 18 | ID | Vaguada ibero-africana |
| 7 | IM | Depresión británica | 19 | IIi | Depresión fría peninsular de invierno |
| 8 | IMe | Anticiclón atlántico y depresión térmica peninsular | 20 | IIe | Depresión fría peninsular de verano |
| 9 | IMe | Altas presiones sobre el Atlántico y Europa | 21 | II | Pantano barométrico |
| 10 | IM | Depresión del golfo de Génova | 22 | IIIi | Intensa circulación zonal a bajas latitudes |
| 11 | IMi | Anticiclón centroeuropeo | 23 | IIIi | Circulación ondulada a bajas latitudes |
| 12 | ID | Depresión atlántico-ibérica | | | |

Código de Font: latitud de la corriente del oeste (I medias, II altas, III bajas) + forma (Z zonal, M meridiana,
D depresión fría separada) + estación (i invernal, e estival). Catálogo completo, con alias, meses típicos y fecha de
ejemplo de la NT-27: [`config/patrones.yaml`](config/patrones.yaml).

## Cómo funciona el modelo

**1. Qué ve.** Cada día es una «foto» de 3 capas sobre el Atlántico norte y Europa occidental (35° O-15° E,
25-60° N, a 1°): presión a nivel del mar, altura del geopotencial de 500 hPa y temperatura a 850 hPa, a las 12 UTC.
Para aprender se usa el reanálisis **ERA5** (Copernicus, 1940-hoy); para pronosticar, el **ECMWF ENS**.

**2. Con qué aprende.** 1.744 días que AEMET etiqueta con un patrón (2020-2026), sacados de sus informes semanales
y de los resúmenes técnicos de aemetblog ([`datos/etiquetas.csv`](datos/etiquetas.csv), con enlace a cada informe).

**3. Cómo decide.** Tres «expertos» y un «jefe de sala»:
- **Detector de elementos** + *gradient boosting*: busca en el mapa lo que miraría un predictor (anticiclones y
  borrascas con su posición e intensidad, dorsales y vaguadas, DANAs, el flujo sobre la Península), las relaciones
  entre ellos («la alta está al noroeste de la baja») y cómo han cambiado respecto a ayer y anteayer: ~400 rasgos
  con sentido meteorológico.
- **Red neuronal convolucional (CNN)** pequeña que mira el mapa entero como una imagen. Antes de ver etiquetas se
  entrenó con ~31.000 días de ERA5 a reconocer «el mismo día con pequeños cambios» (aprendizaje contrastivo), y así
  aprendió por sí sola qué formas importan.
- **Reglas físicas**: 50 indicadores con sentido para un predictor (calma en superficie y en altura, flujo por zonas,
  duración de la situación), muchos sacados de estudios de incendios forestales de Galicia y Aragón.
- **Jefe de sala** (*stacking*): una regresión logística que aprendió cuánto fiarse de cada experto y en qué
  patrones, y devuelve **probabilidades bastante calibradas**: cuando dice 40 %, acierta más o menos el 40 % de las veces (se pasa
  de confiado unos 3 puntos de media).

**4. Del día al pronóstico.** Cada mañana se clasifican los **50 miembros del ensemble del ECMWF** (50 versiones
ligeramente distintas del futuro) en cada día de D+0 a D+14; la probabilidad de cada patrón es la media. Así se
juntan la duda del clasificador y la de la atmósfera.

**5. Lo que se muestra.**
- **Patrón mostrado**, con histéresis (como un termostato: no se cambia de patrón por una décima; hace falta que el
  nuevo saque 20 puntos al de ayer, 10 en la tendencia).
- **Indefinido** con las **situaciones probables** cuando ninguno pasa del 25 % o varios están a menos de 10 puntos.
  Hasta D+7 son tres: la más probable y otras dos, dando algo de ventaja a los patrones con pocas etiquetas.
- **Transiciones**: cambios de patrón, con cuántas pasadas anteriores ya los veían (si el cambio aparece varios días
  seguidos, es fiable; si aparece y desaparece, es ruido).

**6. Cuánto acierta.** Validación dejando fuera años enteros: **44 % el patrón exacto, 74 % entre los tres más
probables, 72 % la familia** (azar: 4 %). Con los pronósticos reales del ECMWF de enero-abril de 2026
([`docs/backtest_2026.md`](docs/backtest_2026.md)):

| Plazo | Patrón exacto | Entre los 3 primeros |
|---|---|---|
| D+0 a D+5 | 45-49 % | 79-84 % |
| D+6 a D+7 | 39-40 % | 68-72 % |
| D+8 a D+14 | 29-35 % | 48-64 % |

Hasta D+5 el pronóstico acierta casi tanto como si se conociera el tiempo de antemano: casi todo el error es del
clasificador, no de la atmósfera; de D+8 en adelante es una **tendencia**. Los errores son casi siempre entre
patrones vecinos (5↔20, 9↔5, 1↔2, 22↔23), donde la elección del propio predictor es en parte subjetiva: por eso
importan más la probabilidad y el top-3 que el patrón exacto.

Lo que se probó y no funcionó (centroides de Font, HMM, LLM, canales físicos para la CNN, filtro por estación…) está
documentado en [`docs/`](docs/) y en [`CLAUDE.md`](CLAUDE.md).

## API

Una GitHub Action ([`pronostico.yml`](.github/workflows/pronostico.yml)) calcula el pronóstico cada día con la
pasada de las 00 UTC (a las 08:40 UTC; reintento a las 11:30) y la web publica ficheros JSON estáticos, sin
registro ni clave, en `https://vrieraj.github.io/sinopticoFont/api/`:

| Fichero | Contenido |
|---|---|
| `ultimo.json` | El pronóstico más reciente |
| `indice.json` | Fechas disponibles |
| `AAAA/AAAA-MM-DD.json` | El pronóstico de cada pasada (archivo) |
| `patrones.json` | Catálogo de los 23 patrones y sus familias |
| `etiquetas/indice.json`, `etiquetas/AAAA.json` | Días etiquetados (patrón de AEMET, régimen, enlace al informe) |
| `modelo.json` | Evaluación del modelo (acierto por patrón, confusiones, acierto por plazo) |

```python
import httpx
base = "https://vrieraj.github.io/sinopticoFont/api"
p = httpx.get(f"{base}/ultimo.json").json()
for d in p["dias"][:8]:
    print(d["fecha"], d["mostrado"], d["prob_mostrado"], d["estado"])
```

Los mismos ficheros están en el repositorio (`datos/pronosticos/`, `datos/etiquetas.csv`).

**Formato** (puede cambiar hasta la versión 1.0):

| Campo | Significado |
|---|---|
| `pasada` | Pasada del ECMWF usada («2026-12-13 00 UTC») |
| `miembros` | Miembros del ensemble clasificados (50) |
| `modelo` | Fecha de entrenamiento y etiquetas usadas |
| `patrones` | Orden de las probabilidades (1-23) |
| `dias[]` | Uno por día, de D+0 a D+14: |
| · `fecha`, `plazo` | Día pronosticado y días de antelación |
| · `tramo` | `pronóstico` (D+0-7) o `tendencia` (D+8-14) |
| · `mostrado`, `prob_mostrado` | Patrón mostrado (con histéresis) y su probabilidad |
| · `mas_probable` | Patrón con más probabilidad (sin histéresis) |
| · `estado`, `probables` | `definido` / `indefinido` y las situaciones probables (hasta 3) |
| · `duda` | Los dos primeros muy igualados o el más probable no es el mostrado |
| · `acuerdo_miembros` | Fracción de miembros cuyo patrón más probable es el mostrado |
| · `top3`, `probabilidades` | Los 3 más probables y las 23 probabilidades |
| · `acierto_backtest` | Acierto histórico a ese plazo (top-1 y top-3) |
| `transiciones[]` | `fecha`, `de`, `a`, `prob_a` y `pasadas_que_coinciden` / `pasadas_comparadas` |

Sin garantía de servicio: si un día falla el ECMWF o GitHub, ese día no hay pronóstico.

## Colabora: juego de etiquetado

[`juego.html`](web/juego.html): se muestra el mapa de un día y dos patrones de Font, y se elige **a cuál se parece
más** (o «otro», o «no lo sé»), sin necesidad de conocer la clasificación ni de registrarse. Las parejas son los dos
patrones más probables según el modelo, así que cada respuesta resuelve justo sus dudas.

- **Qué días**: los de 2026 que AEMET aún no ha etiquetado (para compararlos cuando los publique) y días de
  **control** de 2020-2025 con respuesta conocida, que miden la fiabilidad de cada jugador y le dicen si acertó.
- **Dificultad tipo Elo**: empieza con días claros y pasa a días igualados según se acierta.
- **Sin cuentas**: un identificador anónimo en el navegador y un alias opcional. Las respuestas van a un pequeño
  servicio ([`servicios/juego/`](servicios/juego/), Cloudflare Worker + D1, gratuito); sin él, el juego funciona en
  «modo práctica».
- Las preguntas y sus mapas se generan con `patrones/juego.py` (los mapas, en la rama `juego`).

Inspirado en Cyclone Center (NOAA/Zooniverse) y Galaxy Zoo.

## Web

`web/` (HTML + JS sin dependencias) + la API → `_site/` con `patrones/web.py`; la publica en GitHub Pages el
workflow [`web.yml`](.github/workflows/web.yml) (Settings → Pages → Source: GitHub Actions). Páginas: pronóstico (mapa del
ECMWF junto al patrón asignado y su ejemplo), patrones, modelo (cómo funciona y dónde falla), API y colabora. Los
mapas del pronóstico van en la rama `mapas` (se sobrescribe cada día). Vista previa:

```bash
python -I -c "import sys; sys.path.insert(0, '.'); from patrones.web import main; main()"
python -m http.server -d _site 8000      # http://localhost:8000
```

## Uso local

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-pronostico.txt      # pronóstico (o requirements-entrenar.txt para entrenar)
.venv/bin/python -I -c "import sys; sys.path.insert(0, '.'); from patrones.pronostico import main; main()"
```

Entrenar desde cero exige descargar ERA5 del CDS de Copernicus (clave en `.env`) y unas horas de CPU; los pasos
están en los docstrings de `patrones/` y en [`CLAUDE.md`](CLAUDE.md). El modelo entrenado está en
[`modelos/final/`](modelos/final/).

## Quién está detrás

Un proyecto personal y abierto, nacido de la prevención de incendios forestales: saber con días de antelación qué
situación sinóptica viene ayuda a anticipar las de más riesgo. **No tiene relación con AEMET ni con el ECMWF**, que
solo son las fuentes de las etiquetas y de los pronósticos. Dudas, errores o propuestas: abre una
[incidencia](https://github.com/vrieraj/sinopticoFont/issues).

## Licencia y atribución

- **Código**: [EUPL-1.2](LICENSE).
- **Datos propios** (etiquetas, pronósticos): **CC BY 4.0**. Citar «sinopticoFont» y las fuentes de abajo.
- **ECMWF**: pronósticos de ECMWF open data, © ECMWF, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **ERA5**: contiene información modificada del Copernicus Climate Change Service (C3S); ni la Comisión Europea ni
  el ECMWF responden del uso que se haga de ella.
- **AEMET**: información elaborada utilizando, entre otras, la obtenida de la Agencia Estatal de Meteorología:
  Nota Técnica 27 e informes operativos semanales y resúmenes técnicos de aemetblog.es (cada etiqueta enlaza a su
  informe). **AEMET no participa en este proyecto ni lo respalda.**
- **Clasificación**: Font Tullot (1983, 2000). Estudio de patrones e incendios: Oria et al. (AEMET, 2022).

Detalle de fuentes y condiciones de uso: [`docs/fuentes.md`](docs/fuentes.md).
