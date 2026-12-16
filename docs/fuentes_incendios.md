# Fuentes sobre incendios forestales y situaciones sinópticas

Investigación bibliográfica del 15/12/2026 para el futuro análisis incendios ↔ patrones de Font (hito 8). No incluye a Oria (AEMET, 2022), ya conocido. Búsqueda web estándar, sin acceso a bases como Scopus o Google Scholar; no es exhaustiva.

Estado de verificación: **[V]** = abrí el documento y leí título, autores y contenido; **[P]** = leí el resumen o el extracto de la página, no el texto completo; **[S]** = solo lo vi en un resultado de búsqueda (no comprobado). Los PDF se leyeron en local fuera del repositorio.

## Resumen rápido

- Solo dos fuentes encontradas usan **explícitamente los tipos de Font** con incendios: el TFG de la Universidade de Vigo (Galicia, 2024) y, con Oria, la ponencia de AEMET ya conocida. El trabajo de Castro Arias et al. (AEMET) no cruza con incendios, pero es la clasificación de Font hecha con redes neuronales (competidor directo y fuente de etiquetas, ver más abajo).
- El resto del corpus español usa **otras clasificaciones**: Jenkinson-Collison/Lamb (Zaragoza, Cantabria), situaciones descritas a mano (Cataluña, Comunitat Valenciana) o tipos de tiempo de incendio (Trigo, Portugal/Iberia).
- **No encontré** informes públicos de la unidad de análisis de incendios de la Generalitat Valenciana con descripción sinóptica, ni trabajos de Botella y Soriano sobre situaciones sinópticas (ver «No encontrado»).

## Fuentes con tipos de Font

| Fuente | Datos | Clasificación | Qué asocia a incendios | Utilidad |
|---|---|---|---|---|
| **Barbado Monterrubio, J. (2024)**. «Relación estadística entre los incendios forestales de Galicia y la climatología mesoescalar para el periodo 2000-…». Póster de TFG, Escola de Enxeñería Forestal (Pontevedra), Universidade de Vigo, dir. Juan Picos Martín. https://forestales.uvigo.es/images/docs/docencia/tfg/posters/2023-24/Poster_TFG_2023-24_12.pdf **[V]** (solo el póster; el TFG completo no lo he localizado) | Incendios de Galicia (fuente y periodo exacto no legibles en el póster) | **Font (Tullot, 1983), 23 patrones** | Gráficos de incidencias y superficie quemada por patrón y estación; «ciertos patrones abarcan un mayor número de incendios». Propone la situación sinóptica como «factor corrector del nivel de riesgo a 3-4 días vista». Los valores concretos están en los gráficos (no extraídos). | **Alta** (misma clasificación, Galicia, misma idea de uso operativo). Pedir el TFG completo a la Universidade de Vigo / Juan Picos (contacto afín a La Oficina). |
| **Castro Arias, J.; Bello Millán, F. J.; Subías Díaz-Blanco, A.; García-Valero, J. A.** «Uso de redes neuronales para la identificación de las situaciones sinópticas de Font». XXXVI Jornadas Científicas de la AME (AEMET). https://repositorio.aemet.es/bitstream/20.500.11765/16875/1/XXXVI_JAME_Castro_Arias.pdf **[V]** (año de las jornadas no comprobado en el texto; el estudio usa 2020-2023) | Etiquetas diarias 2020-2023 del ATAP de AEMET | **Font**, 10 CNN en conjunto con MSLP y Z500 | No cruza con incendios. Dato clave: «desde 2020, el ATAP asigna subjetivamente cada día la situación de Font más representativa»; precisión del conjunto: 100 % en entrenamiento, 63 % en validación y 82 % en test (según el texto, a revisar con el original). | **Alta como referencia del modelo** (compararse con ellos) y como **fuente de etiquetas de 2020 en adelante** (el ATAP tiene la serie diaria, ya anotada en CLAUDE.md). Baja para incendios. |

## Fuentes de incendios con otras clasificaciones o descripciones sinópticas

| Fuente | Región | Clasificación | Qué asocia a incendios | Utilidad |
|---|---|---|---|---|
| **Serrano Eizaguerri, F. J. (2017)**. «Relación entre incendios forestales y tipos de tiempo en la España peninsular e Islas Baleares». TFG, Univ. de Zaragoza, dir. José Carlos González Hidalgo. https://zaguan.unizar.es/record/64931/files/TAZ-TFG-2017-3712.pdf **[V]** (leídos índice, método y conclusiones) | España peninsular y Baleares, por comunidades; 1968-2012 | Tipos de tiempo adaptados de **Jenkinson y Collison** (flujos direccionales), no Font | «Los flujos del Este y Noreste son los responsables de gran número de incendios y de la mayor parte de la superficie quemada en las comunidades del occidente e interior; los del NW y N en el arco mediterráneo y Baleares»; efecto foehn a sotavento. Tabla por comunidad en el anexo. | **Alta**: es la comparación nacional por comunidades; sirve de patrón para repetirla con Font y para traducir flujos ↔ patrones de Font. |
| **Millán, M. M.; Estrela, M. J.; Badenas, C. (1997)**. «Situaciones sinópticas asociadas a la dinámica de incendios forestales en la Comunidad Valenciana». *Ecología* 11: 3-29 (ICONA/MITECO). https://www.miteco.gob.es/content/dam/miteco/es/parques-nacionales-oapn/publicaciones/ecologia_11_01_tcm30-100637.pdf **[V]** (resumen) | Comunitat Valenciana | Descripción física de **3 situaciones**, sin catálogo estándar | (1) ciclos de brisa de mar y tierra con baja térmica peninsular; (2) **ponientes** por efecto foehn cuando una baja cruza la Península; (3) ciclos combinados (terral nocturno + oeste en altura). «La mayor frecuencia de fuegos, así como los incendios forestales más importantes, se han producido con predominio de vientos del Este.» | **Media-alta**: base física para relacionar los patrones de Font (bajas peninsulares, flujos de poniente) con la propagación en Valencia. |
| **Miralles Ortega, R.; Martín-Vide, J.; Llasat Botija, M. C. (2012)**. «Climatología de incendios forestales en Cataluña (1968-2008) en relación a situaciones sinópticas y teleconexiones». Publicaciones de la Asociación Española de Climatología, serie A, VIII. https://aeclim.org/wp-content/uploads/2016/02/0085_PU-SA-VIII-2012-R_MIRALLES.pdf **[V]** (resumen) | Cataluña | 4 situaciones descritas + índices NAO, MO, WeMO | Situaciones **del norte, noroeste, oeste y sur (ola de calor)** como las que han favorecido grandes incendios; correlaciones del número de incendios y hectáreas con NAOi, MOi, WeMOi. | **Media-alta**: mapa de correspondencia posible con Font; WeMO como complemento del régimen euroatlántico. |
| **Montserrat Aguadé, D. (2001)**. «Meteorogramas sinópticos medios relacionados con el inicio de grandes incendios forestales en Catalunya». Publ. AEC, serie A, II. https://repositorio.aemet.es/bitstream/20.500.11765/9231/1/0035_PU-SA-II-2001-D_MONTSERRAT.pdf **[V]** (resumen) | Cataluña | Reanálisis CDAS; 4 tipos sinópticos (de su trabajo de 1999, no localizado) | Describe la evolución sinóptica de los días previos al inicio de grandes incendios con series estandarizadas. | **Media** (metodología análoga a «anomalías estandarizadas antes del incendio»; ver evolución, no solo el día). |
| **Ribas-Muntaner, M.; García-Comendador, J.; Fortesa, J.; Company, J.; Ruiz, M.; Estrany, J. (2023)**. «Análisis de los incendios forestales causados por impactos de rayo en Mallorca». XXVIII Congreso AGE, pp. 155-164. DOI 10.21138/CG/2023.lc **[V]** (resumen del PDF descargado de la UNEX/AGE, enlace por búsqueda) | Mallorca, 2010-2019 | Situaciones a 500-850 hPa (propias) | Tres situaciones de tormenta: paso de línea frontal, inestabilidad centrada (DANA) y **tormenta seca**. Ignición por rayo. | **Media** para incendios por rayo y patrones con DANA/vaguada. |
| **García Codrón, J. C. et al. (2004)**, Cantabria, Jenkinson-Collison con 3 grupos; «las condiciones más propicias son las de vientos del tercer cuadrante». https://core.ac.uk/download/217353612.pdf **[S]** (título y autores completos sin comprobar) | Cantabria | Jenkinson-Collison | Flujos S y O (tercer cuadrante). | **Media** (cornisa cantábrica; coincide con el tipo 4 de Oria). |
| **Carracedo, V. et al. (2009)**, *Pirineos*, condiciones atmosféricas favorables a la propagación de incendios en Cantabria. https://pirineos.revistas.csic.es/index.php/pirineos/article/download/28/29/29 **[S]** (autoría y año no comprobados) | Cantabria | Tipos por vorticidad y flujo geostrófico + NFDRS | Condiciones favorables a la propagación (no leídas). | **Media-baja** hasta verificar. |

## Fuentes de ámbito ibérico (tipos de tiempo de incendio)

| Fuente | Clasificación | Qué asocia a incendios | Utilidad |
|---|---|---|---|
| **Vieira, I.; Russo, A.; Trigo, R. M. (2020)**. «Identifying Local-Scale Weather Forcing Conditions Favorable to Generating Iberia's Largest Fires». *Forests* 11(5): 547. https://mdpi.com/1999-4907/11/5/547 **[V]** (resumen) | Conglomerados de variables locales (T, HR, viento) en 54 provincias ibéricas, sin patrones de presión | Dos tipos por provincia: **calor y sequedad** y **viento zonal intenso**: del este en el oeste/noroeste, del oeste en el este/Mediterráneo. | **Media-alta**: da la «firma local» de los grandes incendios por provincia, para cruzar con los patrones. |
| **Calheiros, T.; Benali, A.; Pereira, M.; Silva, J.; Nunes, J. (2022)**. «Drivers of extreme burnt area in Portugal: fire weather and vegetation». *NHESS* 22: 4019-4037. https://nhess.copernicus.org/articles/22/4019/2022/ **[V]** (resumen y parte del texto) | Índice DSR (FWI), no patrones | Extremos ligados a olas de calor y sequía; cita a Rodrigues et al. (2020) y Vieira et al. (2020) para tipos de tiempo. | **Baja-media**: contexto y referencias. |
| **DaCamara, C. C.; Trigo, R. M. et al. (2018)**, tipos de circulación de Lamb adaptados a Portugal y superficie quemada. **[S]** (solo por resultado de búsqueda; título, revista y enlace sin comprobar) | Lamb | Dos tercios de la variabilidad interanual de superficie quemada explicados por factores meteorológicos; flujos NE y E ligados a periodos de incendios extremos. | **Media** una vez verificada. |
| **Rodrigues, M. et al. (2020)**, *Agricultural and Forest Meteorology*, «Iberian atmospheric dynamics and large forest fires in mainland Portugal». https://estudogeral.sib.uc.pt/bitstream/10316/88939/1/Iberian%20atmospheric%20dynamics%20and%20large%20forest%20fires%20in%20mainland%20Portugal.pdf **[S]** (título y enlace desde la búsqueda; lista de autores, año y resultados sin comprobar) | Tipos de tiempo / dinámica atmosférica ibérica | Identifica patrones sinópticos ligados a grandes incendios en Portugal (según el resumen del buscador). | **Alta si se confirma**: es el equivalente portugués más cercano a lo que queremos. Leer primero. |

## No encontrado (conviene preguntar o buscar de forma dirigida)

- **Generalitat Valenciana, unidad de análisis de incendios**: ningún informe público con análisis sinóptico de grandes incendios (Bejís, Vall d'Ebo, 2022). Solo documentos de emergencias y prensa. Encontré un documento «Entregable 10.1 Situación demográfica y social Bejís/Vall d'Ebo» (https://argos.gva.es/documents/354883759/371724913/Entregable+10.1_SitDemSocBejisVallD%27Ebo.pdf, **[S]**) que no parece meteorológico. Probable vía: pedirlo directamente a la unidad o a AVAMET/AEMET Valencia.
- **Botella y Soriano**: sí hay trabajos del equipo (Orozco, Barberà, Soriano, Cervera, Botella et al.) sobre descargas eléctricas que causaron incendios (2021-2025) y potencia radiativa de Vall d'Ebo, Bejís y Villanueva de Viver (revista-congresos.unex.es, https://revista-congresos.unex.es/index.php/CUEX/article/download/183/187/717, **[S]**; no leídos). No encontré ninguno con situaciones sinópticas; puede ser que existan en comunicaciones internas o de congresos que el buscador no indexa.
- **MeteoGalicia / Xunta**: sin documento sobre patrones sinópticos e incendios; solo el índice IRDI y el simulador Spigal (notas de prensa). Pablo Pérez Brenlla (TFM 2016, UAB, https://ddd.uab.cat/pub/trerecpro/2016/hdl_2072_260276/TFM_PabloPerezBrenlla.pdf, **[S]**) y la tesis de USC sobre récords meteorológicos de Galicia (https://minerva.usc.gal/bitstreams/192743ce-5ced-46f3-a911-7db86aac78bf/download, **[S]**) aparecen en los resultados, pero no verificados ni claramente sobre incendios.
- **Bombers GRAF (Cataluña)**: nada público sobre «situacions sinòptiques de risc» con tipos; el Pla Alfa se menciona en notas de prensa. Lo más cercano son Miralles y Montserrat (arriba).
- **Pyrolife y otras**: no localizados en esta búsqueda.
- **Jiménez-Ruano (tesis Zaragoza, 2019)** sobre piroregiones en España peninsular (https://zaguan.unizar.es/record/99374): **[S]**; útil como marco de zonificación de incendios, sin patrones sinópticos conocidos.

## Notas para el análisis incendios ↔ patrones

1. Solo Oria y el TFG de Vigo usan Font con incendios; ambos son pequeños. El hueco está en Font × superficie quemada por región y estación con datos EGIF/EFFIS. Pedir a Vigo el TFG completo da una comparación gratis para Galicia.
2. Para traducir las otras clasificaciones a Font (Jenkinson-Collison en Zaragoza/Cantabria; norte/NO/O/sur en Cataluña), usar la dirección del flujo geostrófico de nuestro clasificador por elementos (`patrones/elementos.py`).
3. El patrón común en la literatura: flujos del E/NE (Cantábrico, interior, Portugal), foehn y poniente en el Mediterráneo, olas de calor y tormentas secas (rayos). Es coherente con lo de Oria (tipos 4, 5, 9, 21).
4. Las etiquetas del ATAP (Castro Arias et al.) son la serie diaria de Font de AEMET desde 2020: la petición que el usuario ya planea a AEMET debería citar este trabajo.

## Análise de 300 lumes en Galicia (2004-2024), Equipo de Toén

**Hermo Olveira, P.; Martínez Méndez, M.; García Fernández, J.; Fernández Pereira, M.; Gómez Fernández, P.** «Análise
de 300 lumes en Galicia (2004-2024)». Equipo de Toén (bombeiros forestais), 55 págs. + anexos, en gallego, sin fecha
(PDF de noviembre de 2025). Copia local, **fuera de git** (documento de terceros, no se publica):
`docs/referencias/AnaliseLumes2004_2024.pdf`. Facilitado por el usuario el 16/12/2026. **[V]** (leído entero salvo
las figuras).

- **Datos**: los ~300 incendios de Galicia de **más de 250 ha** de 2004-2024 (< 1 % de los incendios, ~70 % de la
  superficie del último decenio; perímetros de X-Lumes/SPIF), con fecha; fichas de más de 50 con datos de
  superficie (T, viento, HR, sequía) y sondeos (Haines, FireCape, DCAPE, K). **La lista de incendios con su fecha y su
  situación no viene en el documento** (los anexos son tablas de tipología: viento, topográficos, convectivos):
  pedirla a los autores sería lo más valioso para cruzarla con nuestras etiquetas.
- **Font en Galicia** (asignación propia, no de AEMET):
  - **5 y 8** (anticiclón de Azores en cuña por Gran Bretaña + baja térmica peninsular): **nordés**; HR > 50 % en la
    costa norte, < 40 % por la tarde en Rías Baixas e interior (foehn); viento fuerte de la ría de Vilagarcía al
    norte. El 86 % de sus incendios, en **agosto** (ej.: 4-14/08/2006, 10/08/2016, Verín 18/08/2005).
  - **9** (anticiclón desde el norte de África sobre la Península): aire muy seco y cálido, también de noche; hace
    falta un perturbador (DANA, frente) y **lo peligroso es cómo se sale de él** (transición). Incendios repartidos de
    julio a octubre (ej.: 14-22/07/2022, días previos al 15/10/2017).
  - **21** (pantano barométrico): masa cálida y seca sin viento general (parte de **octubre de 2011**; los peores
    días fueron los de transición).
  - **11** (baja al oeste de Lisboa, anticiclón desplazado a Europa): **viento del sur**, HR baja y mucha
    inestabilidad; dura horas o un día (lo clasifican como 11 con un solo día por su peso). El 88 % en **septiembre-
    octubre**. Cuatro episodios en 8 años: **15/10/2017** (Ophelia), **13/09/2020**, **06/09/2021** (Ribas de Sil),
    **12/10/2023** (Trabada). Intermedio 9→11: masa africana + DANA al oeste de Lisboa (viento del sur en altura
    que baja por la tarde; perfil en «V» invertida).
- **Tendencias**: ~60 % de los incendios con paso de frente o entrada de inestabilidad, ~40 % con situación estable
  (nordés); en el último decenio, las de cambio e inestabilidad son el **90 %**. Bajan los ligados a 5/8 y suben los
  de 9 (citan a Oria). Agosto pasa del 62 % de los incendios > 250 ha en el primer decenio al 31 % en el último.
  Convectivos: del 14 % al 46 %. Pierde peso el viento del nordés y gana el del sur. Hay incendios > 250 ha en todos
  los meses salvo enero, mayo y noviembre.
- **Utilidad**: **muy alta** para el hito 8 en Galicia: hipótesis concretas por patrón (5/8 nordés-agosto, 9 calor y
  salida, 11 sur-otoño, 21 octubre 2011) y por **transición** (justifica mirar los días de cambio de patrón, no solo
  el patrón del día), y fechas de episodios para comprobar qué patrón da nuestro modelo con ERA5.
