# sinopticoFont · Patrones sinópticos de Font con machine learning

Proyecto paralelo a La Oficina de Quemas (EPRIF Pontevedra, `~/Documentos/EPRIF/LaOficina`). Un modelo que, a partir
de las salidas del **ECMWF a medio plazo**, asigna a cada día el **patrón sinóptico de Font** (23 tipos para la
Península y Baleares) con su **grado de confianza**, para anticipar **transiciones** entre patrones. A partir de ahí:
una base de datos pública de etiquetas y pronósticos, una **GitHub Page** con el pronóstico sinóptico y voto del
público, y un análisis **incendios ↔ patrones** en HTML tipo presentación.

Idioma de trabajo, código (nombres) y documentación: **castellano**. Plan cerrado el 02/12/2026. **Hito 0 hecho el 02/12/2026** (repo privado: https://github.com/vrieraj/sinopticoFont). **Hito 1 hecho el 02/12/2026**: `datos/etiquetas.csv`
(1.447 días 2020-2026; `python -m patrones.etiquetas [--refrescar] [--muestra SEMILLA]`), aceptado tras una revisión
independiente de una muestra (agente Sonnet: < 2,5 % de días mal; corregido). **Hito 2: mapas de control aceptados el 09/12/2026** (revisión independiente, agente Sonnet: 23/23 fechas y
horas correctas, 18 concordancias buenas y 5 aceptables, solo diferencias de intensidad ERA40/ERA5); **cerrado el
12/12/2026**: descarga completa, cubo 1940-01-01 → 2026-12-04 (31.750 días, sin huecos). Cubo 1967-2025 hecho el 11/12/2026 (`patrones.campos.main()`,
~9 min, pico de 2 GB: sin dask, se lee de cada fichero solo lo necesario; nada de aritmética sobre variables
perezosas). Los mapas son solo de consulta: lo que importa es entrenar con patrones parecidos.
**Hito 3 en curso (11/12/2026)**: `patrones/linea_base.py` → `docs/linea_base.md` (~50 min, casi todo la logística).
Con 1.151 días de AEMET (2020-2025), validación por años: Oria (centroides de Font) top-1 27 % / top-3 52 %; mejor (b),
PCA 25 de brutos + logística o centroides de AEMET, top-1 31-33 % / top-3 60 %. **AEMET no etiqueta con el método de
Oria** (hipótesis descartada): nuestra réplica de Oria da sus mismas frecuencias de 2001-2015 (5, 18, 9, 8, 1, 21), pero
coincide con AEMET solo el 27 % de los días; AEMET cambia de patrón de un día a otro el 18 % de las veces, Oria el 43 %.
Alineación comprobada (máximo con desfase 0). Promediar varios días de campos no mejora. Confusiones típicas: 5↔20,
5↔8, 9↔5, 12↔6, 1↔2 (patrones vecinos). El objetivo de 60-70 % de top-1 no parece realista con estas etiquetas.
**Plan de ataque (aceptado el 11/12/2026: «dividir el trabajo del predictor»)**, cada fase validada por años frente a la
línea base y solo se queda lo que mejora: **1)** familias de patrones (5-6, definidas con confusiones + clustering
jerárquico y **validadas por el usuario**) → clasificación en dos niveles (familia, luego patrón con un especialista
por familia), y estación como día juliano en seno/coseno (rasgo de entrada o prior estacional); **2)** CNN que vea
estructuras (anticiclón, baja, dorsal): preentrenamiento contrastivo con los ~21.500 días de ERA5 + ajuste con AEMET
y la jerarquía, prototipos, mapas de atención para comprobar qué mira; **3)** persistencia: HMM/Viterbi con la matriz
de transiciones de AEMET sobre las probabilidades diarias; **4)** calibración (T, fiabilidad). Métrica añadida:
acierto de familia. HDBSCAN se descartó para clasificar (no fija el número de grupos y agrupa por estación/intensidad,
no por la configuración de Font); el clustering sirve para descubrir familias.
Resultados (11/12/2026): **fase 1** (`patrones/familias.py`, `config/familias.yaml`, `docs/familias.md`): jerárquico
top-1 33,6-33,8 % (plano 30,8 %), Brier 0,806; familia ~70 %; la estación no aporta con campos brutos (ya la llevan) y
el prior estacional empeora. **Fase 3** (`patrones/persistencia.py`, `docs/persistencia.md`): el HMM deja la secuencia
tan estable como la de AEMET (cambios 47 % → 16 %, AEMET 18 %) pero no mejora el acierto (top-1 34,2 %, top-3 61,8 %)
y empeora Brier y F1 macro: los errores no son saltos sueltos sino rachas enteras mal vistas → el problema está en
cómo se «lee» el mapa (justifica la CNN, fase 2). El HMM queda para dar secuencias limpias en el pronóstico.
**Fase 2** (12/12/2026, `patrones/cnn.py`, `docs/cnn.md`, torch CPU en `requirements-entrenar.txt`): CNN de 150 k
parámetros, preentrenada de forma contrastiva 30 épocas (~1 h en CPU). No mejora a la PCA: congelada + jerárquico
32,3 % top-1 / familia 63 %; con ajuste fino 33,1 %; desde cero 33,9 % (F1 macro 27,0 %, la mejor). El
preentrenamiento no aporta (la pérdida baja enseguida a 0,11: la tarea era demasiado fácil). Todos los modelos se
estancan en ~34 % top-1 / ~60 % top-3 / ~70 % familia → sospecha de techo por la coherencia de las etiquetas.

**Reorientación (12/12/2026, decisión del usuario)**:
1. **Más etiquetas.** Búsqueda en aemetblog: ~85 «El tiempo de la semana… Resumen técnico» (06/2020-07/2022, cubren
   2021, que no tenía nada) nombran tipos de Font por días con el mismo estilo que los informes operativos
   (`datos/cache/aemetblog_font/semanales_extra.json`): adaptar el extractor (~450-550 días más). Además, el estudio
   «2021-2023: Análisis de la sequía en Cataluña» (aemetblog, 10/08/2024) dice que el **ATAP de AEMET** tiene una
   clasificación diaria de Font **manual, subjetiva pero experta** de series de días pasados: pedírsela a AEMET
   (contacto del usuario). Los estudios históricos (riada de Polán 1926, etc.) no aportan etiquetas útiles.
   **Hecho el 12/12/2026**: barrido independiente (agente Sonnet: 11 búsquedas, 656 entradas, ninguna otra serie con
   Font por días) y lectura de 229 entradas → 567 días; verificados por un segundo agente contra el texto (0 tipos
   equivocados, 7 sin base, 1 omitido, 33 dudosos por rellenar la semana o elegir en «mezclas»). Opción prudente:
   solo los 527 correctos + el omitido → `config/etiquetas_resumenes.csv` (528 días, con cita literal), que
   `etiquetas.py` añade a los días sin informe operativo. `datos/etiquetas.csv`: 1.447 → 1.975 días (2020-2026).
   Resúmenes no publicados: 28/06-07/11/2021 (pausa real), parte de 2020-09, 2021-01 y 07-10/2022.
   Con las 1.739 etiquetas útiles (en el cubo, patrón 1-23), validación por años: PCA + jerárquico 33,6 % top-1 /
   65,2 % top-3 / F1 26,9 / Brier 0,810; CNN preentrenada + ajuste fino 35,8 / 63,0 / 30,4 / 0,820 (ahora el
   preentrenamiento sí aporta: desde cero 33,4 %).
2b. **Clasificador por elementos hecho** (`patrones/elementos.py`, `docs/elementos.md`): 120 rasgos por día (centros de
   alta/baja por zonas con prominencia y posición —comprobados en los días de Font—, dorsal/vaguada, DANAs, flujo
   geostrófico, valores peninsulares). Elementos + logística 35,7 / 66,3 / F1 30,2 / Brier 0,813; elementos + PCA +
   gradient boosting 38,2 / 67,0 / 28,4 / 0,868 (el mejor top-1, pero probabilidades demasiado seguras: calibrar).
   Rasgos más usados: dorsal/vaguada en Cádiz y norte de África, estación, baja en el norte de África, flujo.
   Ojo con la memoria: elementos y CNN a la vez no caben (OOM con 16 GB).
2c. **Pares, LLM y tendencias (12/12/2026)**. Orden del flujo acordado con el usuario: detección de elementos →
   pares (relaciones del mismo día) + tendencias (evolución) → clasificación.
   - **Pares** (`patrones/pares.py`, `docs/pares.md`, «grafo aplanado», 134 rasgos: diferencias de MSLP y dorsal
     entre zonas, vector alta→baja principales, distancia y rumbo de la alta/baja/DANA más cercanas a la Península,
     flujo en 500 hPa): mejora en todo. Elementos + pares + GB 39,9 / 68,1 / F1 31,1 / Brier 0,873 / familia 72,2;
     con PCA 39,7 / 69,4 / 31,5 / 0,861. Respalda un grafo de verdad cuando haya más etiquetas.
   - **LLM** (`patrones/llm.py`, `docs/llm.md`, Groq `openai/gpt-oss-120b`, mapa descrito en texto + catálogo):
     parado a los 40 días, 17,5 % top-1 (el modelo, 47,5 % en esos días); reordenando el top-3 del modelo, peor que
     el azar. Se agarra a palabras del catálogo. Descartado para decidir; quizá para explicar (juego). Plan gratuito
     de Groq: ~8.000 tokens/min. Jev (TypeSafe) descartado: no se entrena con nuestros datos.
   - **Tendencias** (`patrones/tendencias.py`, `docs/tendencias.md`, 150 rasgos: hoy − ayer y hoy − anteayer):
     mejora pequeña, dentro del ruido salvo el Brier. Elementos + pares + tendencias + GB 40,4 / 69,3 / F1 32,3 /
     Brier 0,839 / familia 71,7. Las etiquetas describen la situación del día; la evolución quizá pese más al
     pronosticar transiciones. Seguir centros (velocidad, profundización) no parece prioritario.
   - **CNN con canales físicos** (idea del usuario, «OpenCV»: gradiente de MSLP, laplacianos ∝ vorticidad,
     dorsal/vaguada, máscaras de centros; `cnn.main(fisicos=True)`, `docs/cnn_fisica.md`): peor, 33,8 % frente a
     35,8 % (la CNN ya aprende esos filtros). Descartada; preentrenamiento en `modelos/cnn_fisica_9canales.pt`.
   - **Stacking** (decisión del usuario: stacking, no medias; `patrones/ensemble.py`, `docs/ensemble.md`): logística
     sobre el logaritmo de las 46 probabilidades del boosting (elementos + pares + tendencias) y la CNN de 3 canales,
     con validación doble por años (49 ajustes por modelo base, en caché en `datos/cache/ensemble/`, ~3 h).
     **C = 0,01, sin equilibrar: 43,2 % top-1 / 72,4 % top-3 / F1 31,9 / Brier 0,719 / familia 73,7 / ECE 2,4 %**
     (bien calibrado: cuando dice 30-60 %, acierta eso). Casi toda la mejora es calibrar el boosting (solo él
     apilado: 42,6 / 71,4 / 29,6 / 0,726); la CNN suma sobre todo en patrones raros (+2,3 F1).
   - **Simulación operativa 2026** (`patrones/simulacion.py`, `docs/simulacion_2026.md`; idea del usuario): modelo
     entrenado hasta 31/12/2025, semana a semana (ERA5 como pronóstico perfecto → stacking + HMM → etiquetas →
     evaluación → reentreno), 88 días (01/01-19/04/2026, ±5 puntos). Sin HMM: congelado 45,5 % top-1 / 81,8 % top-3
     / familia 78,4; reentrenando cada semana 40,9 / 76,1 (no aporta: unos días más sobre ~1.650 no mueven el
     modelo; además AEMET publica con meses de retraso). El modelo generaliza a un año nuevo (≈ validación).
     **El HMM empeora**: deja la secuencia tan estable como AEMET (cambios 50 % → 18 %, AEMET 29 %) pero baja el
     top-1 4-7 puntos y estropea la calibración (ECE 11-16 % → 30-40 %): fija rachas enteras en el patrón vecino.
     Los errores son episodios con una confusión sistemática: 22↔23 (tres semanas de enero-febrero), 12→17,
     2/3→1, 19→13.
   - **Histéresis y marca de transición** (`patrones/histeresis.py`, `docs/histeresis.md`; sustituye al HMM para la
     secuencia mostrada, sin tocar las probabilidades): se cambia de patrón si el nuevo saca > 30 puntos al de ayer o
     si el de ayer cae < 10 % (sin ese suelo se queda «enganchado» días con 0-5 %). Elegido en 2020-2025: top-1 igual
     (43,1 %), cambios 46 % → 27 % (AEMET 17 %). En 2026: 45,5 → 50,0 % (probablemente suerte, ±5) y cambios
     51 % → 33 % (AEMET 29 %). Marca «transición» (dos primeros a < 10 puntos o el más probable aún no mostrado):
     marca ~45 % de los días y separa fiables de dudosos (acierto 54 % frente a 28 % en 2020-2025; 58 % frente a
     40 % en 2026), pero apenas detecta las «transiciones» e «indefinidos» de AEMET de 2026 (marca el 52 % de
     ellos, marcando el 47 % de todos los días): sirve como aviso de duda, no como detector.
   - **Hito 4 cerrado el 14/12/2026: modelo final** (`patrones/modelo_final.py` → `modelos/final/`: `boosting.joblib`,
     `cnn.pt`, `jefe.joblib`, `meta.json` con columnas, normalización de la CNN, histéresis y versiones), entrenado
     con las 1.739 etiquetas (~5 min). `ModeloFinal.cargar().probabilidades(brutos)` clasifica cualquier `xr.Dataset`
     diario con msl/z500/t850 a 1° en el dominio del cubo (ERA5 o un miembro del ENS; para las tendencias, dar los 2
     días anteriores); `.mostrar(p)` da patrón con histéresis y aviso de duda. Comprobado: desde los campos da lo
     mismo que desde la caché. Reentrenar cuando llegue un lote de informes (no cada semana). La Action necesitará
     torch (CPU) o exportar la CNN a ONNX.
   - **Hito 5 en curso (14/12/2026): backtest con el ECMWF ENS real** (`patrones/ecmwf.py`, `patrones/backtest.py`,
     `docs/backtest_2026.md`). Descarga propia (no `ecmwf-opendata`: lento): del `.index` (JSON por líneas) se
     piden por rangos HTTP solo msl, gh 500 y t 850 de los 51 miembros (153 campos, ~77 MB por paso), pasos 12, 36…
     348 h (12 UTC de D+0…D+14), recorte y media 5 × 5 a 1° como ERA5 → `datos/ecmwf/ens/AAAA/AAAA-MM-DD.nc`
     (~8 MB por pasada, fuera de git). Archivo en AWS (`ecmwf-forecasts`, desde el 18/01/2023); S3 responde 503
     «SlowDown» a ráfagas → pausa adaptativa común (`_Ritmo`) + reintentos con jitter; 109 pasadas en ~3 h.
     Comprobado: D+0 frente a ERA5, RMSE msl 0,5 hPa, z500 3,6 m, t850 0,9 °C. Modelo congelado a 31/12/2025
     (`modelo_final.main(hasta_2025=True)` → `datos/cache/modelo_hasta_2025/`); D−2 y D−1 para las tendencias, de
     ERA5. Resultado (88 días por plazo, ±5 puntos): **el ENS vale lo que el pronóstico perfecto hasta D+6-7**
     (top-1 41-48 % frente a 45 %; top-3 75-80 % hasta D+5), luego cae: D+8-9 ~35 %, D+10-14 ~30 % (top-3 ~60 %),
     siempre por encima de la persistencia (19 % a D+3, 5-12 % desde D+8) y de la climatología del mes (13 %). La
     media de 51 supera al control desde D+7 (D+10-14: ~30 % frente a 15-21 %). Brier del ENS 0,69-0,70 hasta D+5,
     0,85-0,89 a D+10-14; ECE 8-16 % (como el perfecto: algo sobreconfiado en 2026).
     **Pronóstico diario** (`patrones/pronostico.py` → `datos/pronosticos/AAAA/AAAA-MM-DD.json`, ~12 KB; ~90 s en el
     portátil): probabilidades por día, patrón mostrado con histéresis (encadenada con el JSON de ayer), más probable,
     duda, acuerdo entre miembros, tramo (pronóstico D+0-7 / tendencia D+8-14), acierto del backtest por plazo y
     **transiciones** con cuántas pasadas anteriores (ayer, anteayer) ya las veían. **El open data quitó el control
     del ENS el 13/05/2026** (quedan 50 miembros): para los días previos de las tendencias se usa el **HRES a D+0**
     (`ecmwf.hres_d0`; frente a ERA5, RMSE msl 0,35 hPa, z500 2,1 m, t850 0,7 °C). De una pasada a la siguiente el
     patrón más probable de un mismo día cambia el 10-20 % de las veces hasta D+4 y el 30-45 % desde D+7.
     **Petición del usuario (14/12/2026)**: histéresis más suave en la tendencia (margen 0,1 en D+8-14: top-1 33,9 %
     frente a 32,3 %; cambios 12-13 %) y regla de **indefinido** con «situaciones probables» (el primero < 25 % o
     otros a < 10 puntos, hasta 3; D+0-7: 44 % de los días, AEMET en la lista el 66 %; D+8-14: casi todos). El
     **filtro por estación** (meses raros de Font) se descartó con datos: AEMET pone el 9 % de los días patrones en sus
     meses raros y quitarlos baja el top-1 de 43,1 a 41,6 % (el modelo ya ve la estación en los campos); por eso
     tampoco hace falta un LLM para eso. Todo en GitHub Actions (torch CPU en el runner; sin ONNX).
   - **Hitos 5 y 6 cerrados el 15/12/2026** (pronóstico diario en la Action, corriendo solo; web dada por buena;
     repo público y Pages activado ese día).
   - **Cambios del 15-16/12/2026** (después del cierre):
     - **Votos del pronóstico** (`web/pronostico.js`, `POST/GET /votos` del Worker, tabla `votos` en D1): botón
       «¿No opinas lo mismo que el modelo?» → «Marca el patrón que te parece más acertado» (top-3 sin porcentajes,
       desplegable con el resto, «Ninguno encaja», mapa de ejemplo debajo); reparto visible solo después de votar.
       Votos en cualquier día; cuenta el último de cada jugador por día; mismo UUID anónimo que el juego
       (`comun.js`: `jugadorAnonimo`), así el votante trae su fiabilidad. Plazo 0 = etiqueta; plazos > 0 = opinión
       que se contrasta cuando AEMET publique. **Los votos solo serán etiqueta con consenso** (Dawid-Skene, hito 7).
       El juego no deja borrar respuestas (sin «Empezar de cero») y la vista local no envía nada.
     - **Patrones: «Tiempo asociado»** (`tiempo` y `pagina_nt27` en `config/patrones.yaml`; redacción propia
       adaptada de la NT-27, con enlace a su página). Revisado por un agente independiente: tipos 4, 5, 9 y 21 con
       la nota de incendios y enlace a Oria (2022); tipo 12 «no se da en verano», tipo 13 «rara vez más de 3 días»
       (aceptados por el usuario; la anécdota del verano de 1971 del tipo 2, descartada).
     - **Fuentes de incendios con patrones** (`docs/fuentes_incendios.md`, agente): TFG de Vigo (Barbado
       Monterrubio, 2024, Font × incendios de Galicia; pedir el TFG completo) y CNN de AEMET para Font (Castro Arias
       et al., con las etiquetas subjetivas del ATAP); de la unidad de Valencia o Botella y Soriano, nada con patrones.
     - **Siguiente línea (16/12/2026, usuario): influencia meteorológica de cada patrón en Galicia y en sus
       incendios** (es el hito 8 empezando por Galicia). Fuente base: «Análise de 300 lumes en Galicia (2004-2024)»,
       Equipo de Toén (bomberos forestales; `docs/referencias/AnaliseLumes2004_2024.pdf`, **fuera de git**: es de
       terceros; resumen en `docs/fuentes_incendios.md`). Incendios > 250 ha con Font asignado por ellos:
       **5/8** nordés, 86 % en agosto (04-14/08/2006); **9** masa africana, peligrosa al salir de ella; **21** pantano
       barométrico (octubre de 2011); **11** viento sur, 88 % en septiembre-octubre (15/10/2017, 13/09/2020,
       06/09/2021, 12/10/2023). Tendencia: bajan los de 5/8, suben 9 e inestabilidad/transición (90 % en el último
       decenio), convectivos 14 → 46 %. **El PDF no trae la lista de incendios con fecha**: pedirla a los autores (o
       sacar los > 250 ha de X-Lumes/EGIF/EFFIS). Ideas: clasificar 1940-hoy con el modelo final sobre el cubo ERA5
       (patrón por día para toda la serie), cruzar con los incendios de Galicia y con la meteo de superficie por
       patrón (T, HR, viento, dirección; ERA5 o estaciones de MeteoGalicia) y mirar las **transiciones** (días de
       salida del 9, entrada del 11), no solo el patrón del día. Ojo: nuestro modelo no acierta bien el 21 (ver
       «patrones que casi nunca acierta»).
     - **Mapa del pronóstico = media de los miembros que dan el patrón mostrado** (`pronostico.mapa_dia`, campo
       `mapa: {patron, miembros}` de cada día del JSON; `mapas_pronostico.dibujar(ens, seleccion)`); si ninguno lo
       da, los del patrón que dan más miembros. Antes era la media de los 50, que a varios días vista se suaviza y
       parece otro patrón: `patrones/backtest_media.py` (parado a las 44 de 109 pasadas por decisión del usuario; S3
       daba 503 durante horas): mismo top-1 hasta D+7 (mismo patrón el 74-90 % de los días), pero a D+11-14 el mapa
       medio acierta el 27 % frente al 48 % del voto de los miembros (mismo patrón solo el 31 %).
     - **Histéresis con apoyo de los miembros** (`histeresis(..., apoyo, apoyo_min)`, `APOYO_MIN = 0,1` en
       `pronostico.py`): también se cambia si el patrón de ayer lo dan menos del 10 % de los miembros. Caso: 22/12,
       se mostraba el 7 (15 %, 0 de 50 miembros) frente al 1 (40 %, 42 de 50).
     - Incidencias: `deploy-pages` a veces no encuentra el artefacto recién subido («No artifacts named
       github-pages»): se arregla relanzando (`gh run rerun`); si se repite, poner reintento. data.ecmwf.int dio
       **401** a la Action tras bajar la misma pasada dos veces en el día: en ese caso, rehacer desde la copia local
       (`main(fecha, rehacer=True)` usa el `.nc` guardado), hacer commit del JSON, subir `datos/ecmwf/mapas` a la
       rama `mapas` (`git init` en una copia, `push -f`) y lanzar `Web` a mano (subir `datos/pronosticos` no la
       lanza). GitHub retrasa los cron horas (o no los lanza): desde el 16/12/2026 dispara la Action **cron-job.org** (trabajo «sinopticoFont-pronostico», 07:52 y 08:52 UTC; el ENS sale a las ~07:40 UTC), con un token fino de GitHub (solo este repo, Actions: escritura); los cron del workflow quedan de respaldo. Si a media mañana no está, `gh workflow run "Pronóstico diario"`.
   - **Primer contraste con AEMET (22/12/2026)**: informe del 20-26/04/2026 (publicado el 16/12) → `etiquetas.csv`,
     1.982 días. Modelo 2 de 5 días con patrón (12 sí; 21, los tres mal); jugadores 8 de 10 respuestas.
     - **Raros**: 2, 14, 15, 18, 19, 20 y 21 = en validación entran en el top-3 menos del 50 % de sus días
       (`juego.raros()`, sale de `evaluacion.json`). El modelo ve la señal de casi todos (AUC 0,8-0,9; 21, 0,68) pero la
       tapa la frecuencia. **Corrección**: p / frecuencia^0,75, a todos los patrones y todos los días; top-3 de los
       raros 24 → 46 %, global igual, pero cuando dice «raro» de primero solo acierta el 12 % → solo para **proponer
       candidatos** (juego), no para el patrón mostrado. El 0,75 se eligió sobre los mismos datos: validar por años.
     - **Juego**: «otro» propone los demás patrones de uno en uno (`orden` en `items.json`; primero, el raro mejor
       colocado); si se descartan los 23, aviso y «no lo sé». Los días que AEMET publica pasan a evaluables; tabla
       `soluciones` en D1 (las respuestas no se modifican). Días nuevos en ventana de 14 por jugador, por fecha, para
       juntar respuestas. Sección «Novedades» en `juego.html` (a mano con cada informe).
     - **Tras cada informe**: `python -m patrones.etiquetas --refrescar` → `patrones.juego.actualizar()` →
       `soluciones.sql` en D1 (README del servicio) → Novedades → commit.
     - **Alcance (usuario)**: de momento solo los días etiquetados y los sin etiquetar de 2026, hasta tener más
       validaciones; no buscar candidatos en 1940-2019.
     - Ojo: la caché del ensemble de 2026 (`datos/cache/ensemble/*/*2026*`) no cuadra con las etiquetas nuevas:
       rehacerla antes de volver a evaluar o reentrenar el modelo final.
   - **Tres expertos (22/12/2026, publicado con el visto bueno del usuario)**: boosting + CNN +
     **reglas físicas** (`patrones/reglas.py`, 50 rasgos: calmas en superficie y altura, 3 días, informe de Toén, flujo
     a 500 hPa como Aragón) → jefe. Tándem elegido por el usuario tras el cruce con random forest y PCA.
     - Validación por años: 44,1 / 74,8 / F1 33,2 / Brier 0,710 (publicado 43,1 / 72,5 / 31,9 / 0,719). ENS 2026 (109
       pasadas): D+0-3 47,6 / 83,7 (publicado 44,4 / 79,7); D+4-7 42,7 / 74,6 (44,4 / 72,0); D+8-14 32,1 / 56,5
       (32,3 / 58,5). El random forest empata o pierde (sobre todo en raros); la PCA rinde peor con el ENS.
     - Auditoría de un agente externo: corregidos los centros falsos del borde (`elementos.py`), los empates
       (`pares.py`) y la histéresis (se ajustaba con huecos): margen 0,30 → **0,20**, suelo 0,10; tendencia 0,10.
       Más etiquetas siguen ayudando (747 → 1.495 días: top-1 39 → 43 %).
     - **Raros**: hasta D+7, un día indefinido da siempre 3 situaciones; 2.ª y 3.ª por p / frecuencia^0,5 (≥ 5 %):
       AEMET en la lista 55 → 68 %. No toca probabilidades ni el patrón mostrado.
     - Descartado: ajuste final con perfil físico (mejoraba con ERA5, empeoraba con el ENS desde D+4), detector del 21.
     - El 21: AEMET usa «pantano barométrico» también para describir la superficie; lo distingue la calma en altura.
     - Pasadas del ENS de 2026 completas en `datos/ecmwf/ens_2026/` (copia de Google:
       `https://storage.googleapis.com/ecmwf-open-data`, sin los 503 de AWS). Caché anterior en
       `datos/cache/antes_20261222/`. La caché del ensemble cubre etiquetas hasta 19/04/2026 (`HASTA_CACHE`).
     - Ojo: `patrones/cnn.py` fija 8 hilos al importarse: `torch.set_num_threads` va después de importarlo; no lanzar
       varios entrenamientos a la vez (16 GB sin swap).
     - Nota para el boletín: `~/Documentos/EPRIF/Nota_reglas_sinopticas_boletin.md`.
     - **CNN sin cambios**: preentrenarla con rasgos físicos, añadir anomalías o promediar varias mejora la CNN sola
       (35,8 → 38,5 %) pero no el conjunto (`docs/cnn.md`).
     - Calibración: confianza media 47 % frente a 44 % de acierto (ECE 4,5 %; antes, 2,4 %). Raros en el top-3: 21,
       8 → 31 %; 15, 17 → 42 %; 19, 10 → 30 %; el 2 no mejora. En 2026, D+6-7 ya cae (39-40 %) frente a D+0-5.
     - **Votos del pronóstico**: comparar cada voto con la pasada en que se hizo (`pasada`, `plazo`), no con la última
       (los del 20-29/12 se hicieron una semana antes, con otro mapa).
     - **Pendiente**: rehacer `docs/ensemble.md` (aún con dos expertos); lista de días en que los modelos coinciden contra
       AEMET, para que el usuario la revise; congelar el modelo y juzgarlo con los próximos informes.
   - **Hito 6 en curso (14/12/2026): web** (`web/` → `patrones/web.py` → `_site/`, fuera de git; vista previa
     `python -m http.server -d _site`). Páginas: pronóstico (detalle del día con el mapa de ejemplo del patrón,
     tira de 15 días en pronóstico/tendencia, indefinidos, mapa de calor de probabilidades, transiciones), catálogo
     de los 23 patrones (mapas ERA5 de los días de Font, filtro por familia), API (documentación + estado en vivo) y
     juego (maqueta, «en preparación»). API estática en `_site/api/`: pronósticos, `patrones.json` y
     `etiquetas/AAAA.json` (acordado con el usuario). HTML + JS sin dependencias; modo oscuro; color de familia
     solo como apoyo (5 colores no pasan la prueba de daltonismo por pares: va siempre con número y nombre).
     Workflow `web.yml` (Pages) listo pero inactivo mientras el repo sea privado. Para el juego hay que hacer
     mapas **sin título** (los de `docs/control_era5/patrones/` dicen el patrón). Ojo: `pkill -f` con un patrón
     que aparece en el propio comando lo mata (usar `[x]` en el patrón y en un comando aparte).
     **Revisión del usuario (14/12/2026)**: web como proyecto: Pronóstico · Patrones · **Modelo** (de dónde sale la
     clasificación —no es de AEMET—, cómo decide, cuánto acierta por plazo, dónde falla: confusiones y acierto por
     patrón desde `datos/modelo/evaluacion.json`, de `patrones/evaluacion_web.py`) · API · **Colabora** (antes
     «Juego»: qué necesita el modelo, el juego y otras formas). Detalle del día: **mapa del pronóstico grande**
     (media de los miembros del ENS, mismo estilo y dominio que los mapas de los patrones; `mapas_pronostico.py`,
     ~2 MB/día) + patrón asignado con su top-3; al pulsar uno se ve su mapa de ejemplo para comparar. ECMWF Charts
     (CC BY 4.0) solo enlazado: no hay forma estable de incrustarlo. Los mapas no van a `main` (crecería ~700 MB al
     año): la Action los sube a la rama **`mapas`** (un solo commit, `push -f`) y `web.yml` los coge de ahí. Patrones
     que el modelo casi nunca acierta: 2, 14, 15, 18, 19, 20, 21 (pocos días o muy confundidos).
     **Juego hecho (15/12/2026)** (`web/juego.html` + `juego.js`, `patrones/juego.py` → `datos/juego/items.json`
     + mapas sin título en la rama `juego`): 229 días nuevos (20/04-04/12/2026, sin informe de AEMET; modelo final)
     + 75 de control (2020-2025, AEMET = modelo fuera de muestra con p ≥ 0,5, hasta 6 por patrón; 16 patrones).
     Elo: θ del jugador solo con los de control, dificultad por nivel (margen entre los dos primeros), se elige la
     pregunta con ~70 % de acierto esperado; 1 de cada 4 de control (las 3 primeras); 15 % de las nuevas con otro
     patrón de los siguientes (exploración); izquierda/derecha al azar. **Sin cuentas** (decisión del usuario: «llegar
     y clasificar»): UUID anónimo en localStorage + alias opcional. Respuestas → `servicios/juego/` (Cloudflare
     Worker + D1, **pendiente de desplegar por el usuario**: cuenta gratuita); sin `endpoint` en
     `web/juego-config.js`, «modo práctica». Todo escrito como si el repo fuera público (decisión del usuario). **Portada para compartir (15/12/2026)**: QR (`web/qr-juego.svg`) + WhatsApp/copiar/compartir +
     vista previa `og:` (`web/juego-portada.png`; ambos de `patrones/qr_juego.py`), clasificación de jugadores
     (`GET /clasificacion`, puntos calculados en el servicio: 10 por acierto de control, 3 por respuesta nueva) y
     patrones que más/menos acierta el modelo. Cloudflare: cuenta del usuario (entra con GitHub), D1
     `sinopticofont-juego` creada con su tabla, `EXPORT_TOKEN` en Cloudflare y `JUEGO_EXPORT_TOKEN` en GitHub,
     **servicio en marcha (15/12/2026): https://sinopticofont-juego.sinopticofont.workers.dev** (en
     `web/juego-config.js`). El subdominio y la activación de workers.dev solo funcionaron desde el panel (la API y
     wrangler daban el error 10013).
     Ojo: `wrangler deploy` fuera de `servicios/juego` crea un `wrangler.jsonc` y sube `_site` como otro Worker
     (pasó una vez; borrado): usar siempre `--config wrangler.toml` desde esa carpeta.
2. **Clasificador por elementos** (la idea del usuario: el predictor se fija en lo que destaca): detectar en cada mapa
   anticiclones, borrascas, dorsales, vaguadas y DANAs (posición, intensidad, extensión) → tabla de pocos rasgos con
   sentido → clasificador del patrón. Explicable («es un 4 porque hay un anticiclón sobre la Península»). Después,
   opcional, un **grafo** con esos elementos como nodos (no antes: el intento anterior con grafos fracasó por
   exceso de modelo).
3. Elegir el mejor modelo (o el más sensato a largo plazo).
4. **Juego de asignación de patrones en GitHub Pages** (amplía la idea de los votos). **Rediseño del usuario
   (14/12/2026)**: en vez de evaluar y luego preguntar el patrón abiertamente, **comparación por pares/tríos**: «¿a
   cuál se parece más este día?», con el mapa incógnita, dos patrones de referencia, «otro» y «no lo sé» (no hace
   falta saber Font). Las parejas salen del modelo (sus dos primeros: refina las dudas y las confusiones frecuentes,
   5↔20, 9↔5, 1↔2, 22↔23) y la **dificultad sube** de días con un patrón claramente por encima a días igualados.
   Fiabilidad del jugador = días de control con respuesta conocida (AEMET y modelo de acuerdo) + coherencia con el
   resto; nueva base de datos de colaboradores con puntuación → etiquetas `votos` con peso. Precedentes: Cyclone
   Center (Dvorak convertido en preguntas visuales para voluntarios, BAMS 2015), Galaxy Zoo (peso por coherencia),
   Dawid-Skene (matriz de confusión por jugador), Elo para jugador y día (Pelánek 2016), ESP Game (acuerdo).
   Necesita guardar respuestas: GitHub Pages es estático (decidir backend).
   **Finalidad (usuario, 14/12/2026): mejorar el modelo y etiquetar más días.** Se empieza por los días de **2026
   sin informe de AEMET** (desde el 20/04): cuando AEMET publique, se contrasta la etiqueta del juego con la suya
   (prueba limpia de la fiabilidad de los jugadores y del sistema de puntuación) y, si funciona, se extiende a los
   años sin etiquetas. Los días de control salen de otros días (con AEMET), nunca de los que se van a contrastar.

## Decisiones del usuario (01-02/12/2026)

- **Repositorio nuevo, privado hasta que esté listo** (al menos hasta el hito 3); luego público.
- **Variables**: presión a nivel del mar (MSLP), geopotencial de 500 hPa (Z500) y temperatura de 850 hPa (T850).
  **Sin viento** (redundante con el gradiente de presión).
- **Arquitectura aceptada**: codificador + clasificador por prototipos + ensemble del ECMWF (ver «Modelo»).
- **Web**: GitHub Pages, con pronóstico y voto sí/no del público (giscus como primera opción) con reglas de corrección.
- **Estadísticas incendios ↔ patrones**: página HTML integrada en la GitHub Page (no un notebook), tomando como base
  el trabajo de Peio Oria (AEMET) citado abajo.
- Un intento anterior (red de grafos con MSLP, Z500, T850 y viento a 10 m, ventana muy amplia) se abandonó y su
  repositorio ya no existe. Lecciones: demasiado modelo para tan pocas etiquetas, dominio demasiado grande y objetivo
  mal definido (semana en vez de día).
- **Trabajo hito a hito**, uno cada vez (y un solo agente cada vez: la cuota se agota con varios en paralelo).
- El usuario hizo un bootcamp de data science (ML clásico, algo de deep learning: CNN, RNN). Lo más avanzado
  (contrastivo, prototipos, calibración) hay que explicarlo con analogías a lo que conoce antes de implementarlo.

## Fuentes de referencia

- **Nota Técnica 27 de AEMET**, «Recuperación de la clasificación sinóptica de Font» (C. Santos, A. Subías, A. Roa,
  2019): los 23 patrones de Font (2000, 1983) con su **fecha de ejemplo** (años 1970-1980) dibujada con ERA40 (MSLP +
  Z500), texto de cada tipo y la clasificación objetiva de Ribalaygua y Borén (1995).
  PDF: https://www.aemet.es/documentos/es/conocermas/recursos_en_linea/publicaciones_y_estudios/publicaciones/NT_27_AEMET/NT_27_AEMET.pdf
  (45 págs.; las fechas de cada tipo están en las figuras del anexo, no en el texto: hay que leerlas de las imágenes.
  Ejemplo en el texto: tipo 11 «Anticiclón centroeuropeo» = 27/02/1975.) Resumen en el blog:
  https://aemetblog.es/2022/03/29/recuperacion-de-la-clasificacion-sinoptica-de-font-reconstruccion-con-el-reanalisis-era40-parte-i/
  y …/2022/03/31/…-parte-ii/
- **Peio Oria (delegado de AEMET en Navarra) y col.**, «Patrones sinópticos en la Península Ibérica y Baleares»
  (aemetblog, 29/05/2022): https://aemetblog.es/2022/05/29/patrones-sinopticos-en-la-peninsula-iberica-y-baleares/
  y ponencia en las Jornadas de la AME: https://jornadas.ame-web.org/resumenes/086.pdf ·
  https://jornadas.ame-web.org/resumenes/Presentacion-086.pdf. Lo esencial:
  - Clasifica cada día 2001-2015 con ERA5 (**MSLP + Z500 a las 12 UTC**) por **centroide más cercano**, con los
    centroides fijados en los 23 días de Font de la NT-27 (un «k-medias» sin iterar). Es justo nuestra línea base.
  - Cruza con la EGIF (Estadística General de Incendios Forestales, MITECO/CCINIF): días con incendio y con GIF
    (> 500 ha). El **tipo 9** «Altas presiones sobre el Atlántico y Europa» es el de más peso; los tipos **4, 5, 9 y
    21** reúnen casi el 75 % de los incendios > 100 ha. En la cornisa cantábrica destaca el **tipo 4** (anticiclón
    peninsular, viento sur resecado).
  - Tendencia 1950-2021 (mayo-septiembre): los días al año del tipo 9 se duplican y su temporada se alarga ~30 días.
  - Más frecuentes en 2001-2015: tipos 1, 5, 9, 18 y 21 (~la mitad de los días).
- **Informes operativos semanales de AEMET** (aemetblog.es, «Informe operativo semanal del … al …»): las ETIQUETAS.
  La Oficina ya sabe listarlos y leerlos: `~/Documentos/EPRIF/LaOficina/app/incendios.py` (`_descargar_informes`,
  `semana_de_titulo`, `texto_informe`; API de WordPress `https://aemetblog.es/wp-json/wp/v2/posts`). Copiar la lógica,
  no importar La Oficina (tiene GDAL y otras dependencias).
  Recuento del 01/12/2026 (247 informes, 24/02/2018 → 19/04/2026, con meses de retraso en la publicación):
  | Año | Con patrón de Font | Con régimen euroatlántico |
  |---|---|---|
  | 2018-2020 | 6 / 55 | 16 |
  | 2022 | 18 / 23 | 23 |
  | 2023 | 35 / 49 | 49 |
  | 2024 | 38 / 53 | 53 |
  | 2025 | 52 / 52 | 52 |
  | 2026 | 10 / 15 | 15 |
  ≈ 160 semanas con Font; muchas lo dan **por días** («“anticiclón atlántico-mediterráneo” de martes a viernes y
  “anticiclón subtropical atlántico” de sábado a domingo») → ~1.000-1.100 días etiquetados. Fórmulas típicas: «patrón
  de la clasificación de Font para Península y Baleares denominado “…”», «ejemplo del patrón número N de dicha
  clasificación de nombre “…”». También dan Canarias (clasificación propia: NO la usamos) y el **régimen
  euroatlántico** (NAO+, NAO−, bloqueo escandinavo, dorsal atlántica), útil como tarea auxiliar.
  Clases muy desequilibradas: 9, 12, 5 y 1 frecuentes; 14, 15 y 18 con 1-3 semanas.
  **Hipótesis a comprobar**: AEMET podría estar etiquetando con el mismo método objetivo de Oria (centroides de Font).
  Si la línea base del hito 3 reproduce sus etiquetas casi al 100 %, el problema cambia (ver hito 3).
- Otras: Font-Tullot (1983, 2000), «Climatología de España y Portugal»; Ribalaygua y Borén (1995); Tveito et al.
  (2011, clasificaciones de tipos de tiempo en Europa, COST733); Snell et al. (2017), *Prototypical Networks*.

## Datos

- **Entrenamiento**: ERA5 diario a las **12 UTC** (como Oria), 1940-hoy, del **CDS de Copernicus** (`patrones/era5.py`,
  clave `CDS_API_KEY` en `.env`; recorte en el servidor, ~75 MB por año a 0,25°). ARCO-ERA5 de Google se descartó: sus
  bloques son globales (~170 MB por día para sacar un recorte de unos KB). El CDS rechaza peticiones si hay
  demasiadas en cola por conjunto (en niveles de presión, solo 1): una cola en serie por conjunto; las peticiones en
  curso se anotan en `datos/era5/trabajos.json` para retomarlas. El CDS está saturado (días de espera); sus resultados
  caducan a los pocos días (404 → se reenvía: no suspender el portátil mucho tiempo); si MARS falla o la petición es
  demasiado grande, el bloque se parte. Los 46 instantes de Font (23 días × 00/12 UTC) se sacaron de ARCO-ERA5
  (`font_desde_arco`, almacén de 6 h y 13 niveles; coincide con el CDS a < 0,02 m en Z500). Procesado en
  `patrones/campos.py` (media ponderada 5 × 5 a 1°, climatología, anomalías) y mapas de control en
  `patrones/mapas.py` (`docs/control_era5/`). La errata «02 UTC» de la NT-27 (tipos 4, 5, 13-18) es 12 UTC: lo
  confirma el pie de Font («12 TMG»). El dominio de la NT-27 es algo mayor al N y al E: el anticiclón ruso del
  tipo 15 queda casi fuera del nuestro (vigilarlo en el hito 3).
- **Inferencia**: ECMWF open data, **ENS (51 miembros)** de las 00 UTC a 0,25° (descarga propia por rangos,
  `patrones/ecmwf.py`; sin HRES: la media del ENS gana al control), D+0…D+14 a las 12 UTC, `msl`, `gh` 500 hPa y
  `t` 850 hPa. CC BY 4.0. data.ecmwf.int solo guarda unos días; el archivo de AWS, desde el 18/01/2023.
  **Qué se archiva (decisión del 14/12/2026)**: no las pasadas completas (8 MB/día ≈ 3 GB/año; se pueden volver a
  bajar de AWS), sino el JSON de probabilidades de cada día (`datos/pronosticos/`, para medir la calidad por plazo)
  y el control a D+0 de cada pasada (`datos/ecmwf/analisis/`, KB; hace de análisis para las tendencias). De las
  pasadas completas solo quedan las 3 últimas.
- **Limpieza al pasar a producción** (decisión del usuario, 14/12/2026): cuando se cierre todo, borrar los ERA5
  brutos de `datos/era5/descarga/` (4,8 GB; ya están en el cubo de 1°) salvo 2026 y los de los ejemplos de Font,
  y cambiar `campos.py` para que añada días nuevos al cubo sin reconstruirlo desde esos ficheros.
- **Dominio**: Atlántico norte y Europa occidental, ~**35°O-15°E × 25°N-60°N a 1°** (~36 × 51 puntos). Ajustarlo al
  de las figuras de la NT-27 si difiere. No ampliarlo «por si acaso»: diluye la señal.
- **Preproceso**: anomalías respecto a la climatología del día del año (media móvil de 31 días, 1991-2020) y
  estandarización por variable. Guardar también los campos brutos (los prototipos de Font se ven mejor en bruto).
- **Incendios** (hito 8): EGIF (MITECO; hasta ~2015-2020 según disponibilidad), EFFIS (áreas quemadas, 2000-hoy) y,
  para Galicia, los datos de La Oficina.

- **Hora de los ejemplos de Font**: los 23 días de la NT-27 son de las **00 UTC** (15 tipos) o las **12 UTC** (tipos 4, 5,
  13-18); está en `hora_ejemplo_utc`. Oria usa siempre 12 UTC: en el hito 2/3 comparar ambas opciones para los centroides.
- Condiciones de uso de aemetblog/AEMET y de la NT-27 (figuras © EUSAL, no copiar): `docs/fuentes.md`.

- **Decisiones sobre el catálogo (02/12/2026)**: horas de los ejemplos aceptadas (las «02 UTC» de la NT-27 = 12 UTC).
  Canarias, aparte por ahora (no se usa). **Indefinido** es una clase propia, para el patrón y para el régimen
  («indefinida», «sin régimen»). **Transición** = cambio hacia un tipo concreto: se etiqueta `transicion` con el tipo
  destino (`patron_destino` / `regimen_destino`), sacado del informe («transición que dio paso a…» o el tipo
  siguiente en la secuencia de la semana); si no se menciona el destino, es `indefinido`. Los informes usan ambas
  palabras tanto en la secuencia de Font como en la de regímenes.
- **Meses típicos** (`meses_frecuentes` / `meses_raros` del catálogo): sirven para **desempatar** cuando dos patrones
  tienen probabilidad parecida (decisión del usuario). Implementarlo en la inferencia como regla de desempate (o como
  un prior estacional suave, contrastado en validación).

## Modelo (explicado al usuario el 01/12/2026)

1. **Entrada**: cada día es una «imagen» de 3 canales (MSLP, Z500, T850) de ~36 × 51 píxeles.
2. **Codificador**: convierte el día en un vector (embedding) en el que días parecidos quedan cerca.
   - a) **PCA/EOF** sobre ERA5 (20-30 componentes): lineal, rápido, interpretable. Primero esto.
   - b) **CNN pequeña** (~100 k parámetros) **preentrenada de forma contrastiva** con ~31.000 días de ERA5 sin
     etiquetas (dos versiones del mismo día, desplazadas o con ruido, o 06/18 UTC → vectores cercanos; días
     distintos → lejanos). Solo si mejora claramente a la PCA en validación.
3. **Prototipos**: el prototipo de cada patrón es la media de los vectores de sus días etiquetados (se puede iniciar
   con el día de Font de la NT-27). Probabilidades = softmax(−distancia / T). Clases raras: sirven con 3 ejemplos.
   Etiqueta nueva → recalcular la media: **aprendizaje continuo sin reentrenar**. Ajuste fino del codificador
   (*prototypical networks*) de vez en cuando y solo si mejora la validación.
4. **Calibración**: T (temperatura) ajustada en validación para que «70 %» acierte ~70 % (gráfico de fiabilidad).
5. **Ensemble**: clasificar cada uno de los 51 miembros del ENS, cada día → media de probabilidades = confianza, que
   junta la incertidumbre del clasificador y la de la atmósfera.
6. **Transiciones**: cambio del patrón más probable entre días con probabilidad suficiente, o subida de la
   **entropía** (situación indefinida). Opcional: matriz de transición entre patrones estimada de las etiquetas
   (cadena de Markov / HMM) para suavizar la secuencia diaria.
7. **Tarea auxiliar**: régimen euroatlántico (4 clases, más ejemplos).

**Validación**: por bloques de tiempo (dejar fuera un año entero; nunca mezclar días al azar: días seguidos se
parecen). Métricas: acierto top-1 y top-3, F1 macro, Brier y calibración. Objetivo realista: top-1 del 60-70 %; la
probabilidad y el top-3 importan más. Etiquetas débiles (días sin detalle que heredan el patrón semanal) con peso menor.

## Extractor de etiquetas (hito 1, 02/12/2026)

- `patrones/informes.py` descarga los informes (API de WordPress, caché en `datos/cache/aemetblog/`); `patrones/etiquetas.py`
  aísla la secuencia de Font («marco sinóptico… Península y Baleares») y la del régimen, busca los tipos por nombre (no
  por número: AEMET a veces se equivoca de número) y reparte los días probando varias lecturas (días detrás del tipo,
  delante, por frases, por cercanía) hasta cubrir la semana sin contradicciones.
- Lo que no resuelve va a `config/correcciones_etiquetas.yaml` (7 valores por semana, leídos del texto, con nota).
  Etiquetas `aemet` = solo lo que AEMET nombra; nunca interpretar la situación del día. Si el informe no nombra un día,
  se queda sin etiqueta (muchos dicen «de lunes a sábado»); solo se prolonga si el texto lo dice.
- Control independiente: el pie de figura («ejemplo del patrón número N… de nombre “…”») debe estar en la secuencia
  extraída. 2 discrepancias, ambas incoherencias del propio AEMET (manda el texto; se anota en `notas`).
- Revisión independiente (agente Sonnet, 02/12/2026, muestra de 25 semanas): 2,3 % de días mal en Font y 1,7 % en
  régimen, por la lectura «por cercanía». Orden de lecturas: frase > delante > cercanía > detrás. Las semanas en que
  varias lecturas encajan pero discrepan (31) se revisaron a mano; quedan anotadas en `notas` («varias lecturas»).
- 2018-2020 apenas traen Font (15 informes aprovechables, a mano); 2021 no tiene informes. Un título de AEMET trae mal
  el año (2018 → 2020): campo `lunes` en las correcciones.
- Informes nuevos (hito 7): Groq como segundo lector de la secuencia (tabla L-D) cuando el extractor no resuelve
  la semana **o** marca «varias lecturas». Si Groq y el extractor coinciden, se acepta; si no, queda pendiente de
  revisión del usuario (corrección en el YAML). Groq no decide solo: también se equivoca.

## Base de datos pública

- `datos/etiquetas.csv`: `fecha, patron, patron_destino, regimen, regimen_destino, origen
  (aemet|experto|votos|font_nt27), peso, enlace, notas`. `patron` = 1-23, `indefinido` o `transicion`; `regimen` =
  nao+, nao-, bloqueo_escandinavo, dorsal_atlantica, `indefinido` o `transicion`.
  Prioridad: **AEMET** manda siempre (aunque llegue tarde) > **experto** (el usuario) > **votos**.
- `datos/pronosticos/AAAA/AAAA-MM-DD.json`: lo pronosticado cada día (probabilidades por día de plazo), para medir la
  calidad por plazo cuando lleguen las etiquetas.
- `datos/votos.csv`: votos agregados por día.
- Cubos de ERA5 y salidas brutas del ECMWF **fuera de git** (`.gitignore`); se regeneran con scripts.
- Licencias: código **EUPL-1.2**; datos propios **CC BY 4.0**, citando AEMET (etiquetas, con enlace al informe) y
  ECMWF/Copernicus. **Revisar las condiciones de uso de aemetblog** antes de publicar las etiquetas derivadas. Los
  PDF de terceros (NT-27, ponencias) no se suben: se enlazan.

## Web (GitHub Pages) y votos

- Estática, la reconstruye una GitHub Action diaria: pronóstico a 15 días (barras de probabilidad por día, patrón
  más probable con su mapa tipo, transiciones), análisis de ayer con voto, calidad acumulada por plazo, y la página
  de estadísticas incendios ↔ patrones (HTML tipo presentación; base: Oria).
- **giscus**: widget (una etiqueta `<script>`) que incrusta GitHub Discussions en cualquier página, también en GitHub
  Pages. Una Discussion por día (término = fecha); voto con las reacciones 👍/👎 del post; si 👎, el patrón
  alternativo en un comentario (top-3 sugerido). Los votos se leen con la API GraphQL de GitHub desde la Action.
  Limitaciones: el votante necesita **cuenta de GitHub** y el repositorio de las Discussions debe ser **público** →
  mientras el principal sea privado, usar un repositorio público aparte solo para las Discussions (giscus lo
  permite). Alternativa si el público no tiene GitHub: Cloudflare Worker + base de datos pequeña.
- **Reglas de corrección (propuesta)**: se vota el **análisis de ayer**, no el pronóstico; los votos solo cuentan con
  **quórum** (≥ 5) y **acuerdo** (≥ 70 %); entran como etiqueta débil (peso bajo); AEMET y el experto los sustituyen.

## Plan de trabajo (un hito cada vez)

| # | Hito | Entregable | Criterio |
|---|---|---|---|
| 0 | Arranque y catálogo | Repo privado, `.venv`, `patrones.yaml` con los 23 tipos (número, código Font —IZ, IZi, IMe…—, nombre, alias de redacción de los informes, **fecha de ejemplo de la NT-27**, estación típica); condiciones de uso de aemetblog | Catálogo revisado por el usuario |
| 1 | Etiquetas | Extractor de los informes (regex + Groq para casos raros) → `datos/etiquetas.csv` por días, con régimen | Revisión de una muestra; < 5 % de errores |
| 2 | ERA5 | Recorte del dominio, 12 UTC, 1940-hoy, brutos + anomalías (Zarr/NetCDF) | Mapas de control de los 23 días de Font frente a la NT-27 |
| 3 | Línea base | (a) Oria: centroide más cercano a los 23 días de Font; (b) PCA + k vecinos / regresión logística con las etiquetas de AEMET; validación por años | Cifras de referencia. Si (a) reproduce a AEMET casi al 100 %, replantear (el valor pasa a estar en pronosticar bien, no en clasificar) |
| 4 | CNN + prototipos | Preentrenamiento contrastivo, prototipos, calibración | Mejora clara sobre el hito 3; si no, se queda la línea base |
| 5 | Inferencia ENS | Descarga diaria del ECMWF open data, 51 miembros × 15 días, probabilidades, transiciones, archivo | JSON estable en local y en una Action |
| 6 | Web | GitHub Page con pronóstico + voto (giscus) | El usuario la da por buena |
| 7 | Bucle semanal | Action: informes nuevos → etiquetas → calidad por plazo → prototipos; correcciones del experto en YAML | Un ciclo completo con un informe real |
| 8 | Incendios ↔ patrones | HTML tipo presentación en la web: reproducir y ampliar a Oria (EGIF/EFFIS, Galicia) | El usuario la da por buena |

- **Fuera de este proyecto (decisión del usuario, 15/12/2026)**: que el boletín semanal de La Oficina consuma la API
  (franja «patrón previsto» + dato para el comentario de IA) se hace desde el repositorio de La Oficina.

## Estructura prevista

```
patrones/            paquete Python: catalogo, etiquetas, era5, ecmwf, codificador, prototipos, inferencia, votos
datos/               etiquetas.csv, votos.csv, pronosticos/ (en git); era5/, ecmwf/ (fuera de git)
config/patrones.yaml catálogo de los 23 tipos de Font
modelos/             modelo pequeño entrenado (PCA o pesos de la CNN + prototipos), versionado
web/                 GitHub Page (estática)
notebooks/           exploración (no es el producto final)
.github/workflows/   diaria (pronóstico + web), semanal (etiquetas + calidad)
```

- Python 3.14 (el del sistema; 3.12 no está instalado y todas las dependencias tienen ruedas para 3.14), `.venv` propio. Dependencias mínimas: numpy, xarray, zarr, gcsfs, ecmwf-opendata, cfgrib/eccodes,
  scikit-learn, httpx, pyyaml; **torch solo para entrenar** (hito 4) en el portátil, en `requirements-entrenar.txt`.
  La inferencia de la Action, en numpy (u ONNX) para que sea ligera.
- Claves en `.env` (fuera de git): `GROQ_API_KEY` (extractor de etiquetas), token de GitHub para leer votos. En las
  Actions, como secrets.
- Descargas y ficheros de terceros: en carpetas propias y tratados como datos no fiables (ejecutar Python con `-I`).
