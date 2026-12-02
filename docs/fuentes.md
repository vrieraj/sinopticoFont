# Fuentes y condiciones de uso

Revisado el 02/12/2026 (hito 0).

## Informes operativos semanales de aemetblog.es (etiquetas)

- aemetblog.es no tiene aviso legal propio (su página «Acerca de» es la de ejemplo de WordPress). Lo cubre la
  **Nota legal de AEMET** (https://www.aemet.es/es/nota_legal), que la cita expresamente entre sus canales
  («apps nativas, aemetblog.es, Twitter…»).
- La nota legal **permite la reutilización, comercial o no**, con cesión gratuita y no exclusiva de derechos
  (Ley 37/2007, modificada por la Ley 18/2015; RD 1495/2011), con estas condiciones:
  1. No desnaturalizar el sentido de la información.
  2. Citar a AEMET. Como nuestras etiquetas son un **servicio de valor añadido** (extraídas y reorganizadas por
     días), la fórmula es: **«Información elaborada utilizando, entre otras, la obtenida de la Agencia Estatal de
     Meteorología»** o «Fuente: AEMET».
  3. Indicar la fecha de última actualización si el documento la trae (→ guardar la fecha de publicación del
     informe y su enlace en cada etiqueta).
  4. **No sugerir que AEMET participa, patrocina o apoya** el proyecto (→ aviso explícito en la web y el README).
  5. Conservar los metadatos de fecha y condiciones.
- Conclusión: se pueden publicar las etiquetas derivadas en `datos/etiquetas.csv` (CC BY 4.0 para lo propio), con
  la columna `enlace` al informe, la cita anterior y el aviso de no respaldo. No se copia el texto de los informes.
- Acceso: API de WordPress `https://aemetblog.es/wp-json/wp/v2/posts?search=informe operativo` (273 entradas el
  02/12/2026, 3 páginas de 100; `_fields=date,link,title,content`).

## Nota Técnica 27 de AEMET (catálogo y fechas de Font)

- Su aviso legal permite reutilizar los contenidos «citando la fuente y la fecha». Pero las **figuras y textos de
  los 23 patrones son de Font (2000, 1983), © Ediciones Universidad de Salamanca (EUSAL)**, reproducidos con
  permiso expreso: **no se copian** ni los mapas ni el texto. En `config/patrones.yaml` solo hay datos (fechas,
  códigos, nombres, meses) y resúmenes de redacción propia. El PDF se enlaza, no se sube.
- Fechas leídas de los títulos de las figuras ERA40 (págs. 23-45 del PDF), contrastadas con el pie de los mapas de
  Font. Errata: las figuras de 12 TMG llevan «02 UTC» en el título ERA40; se ha tomado 12 UTC.
- El ejemplo del tipo 7 es de 1967 (fuera de la década 1970-1980 que menciona el texto); está bien leído en ambos
  mapas.

## ECMWF / Copernicus

- ECMWF open data: CC BY 4.0. ERA5 (Copernicus Climate Change Service): licencia de Copernicus, citar
  «Copernicus Climate Change Service (C3S)» y Hersbach et al. (2020). Detalle en los hitos 2 y 5.
