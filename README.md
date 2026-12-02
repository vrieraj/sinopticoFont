# sinopticoFont

Pronóstico del **patrón sinóptico de Font** (23 tipos para la Península y Baleares) a partir del ECMWF a medio
plazo, con su grado de confianza. Proyecto en construcción (privado hasta el hito 3). El plan completo está en
`CLAUDE.md`.

## Arranque

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest
```

## Contenido

- `config/patrones.yaml`: catálogo de los 23 tipos de Font (número, código, nombre, alias de los informes, fecha de
  ejemplo de la NT-27, meses típicos).
- `patrones/catalogo.py`: carga y valida el catálogo; `buscar(nombre)` → número de patrón.
- `docs/fuentes.md`: fuentes y condiciones de uso.

## Fuentes y licencias

Código: EUPL-1.2. Datos propios: CC BY 4.0.

Información elaborada utilizando, entre otras, la obtenida de la Agencia Estatal de Meteorología (AEMET): Nota
Técnica 27 (Santos, Subías y Roa, 2019, https://doi.org/10.31978/639-19-013-7) e informes operativos semanales de
aemetblog.es. **AEMET no participa en este proyecto ni lo respalda.** La clasificación es de Font-Tullot (2000,
1983).
