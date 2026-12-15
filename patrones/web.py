"""Hito 6: construye la web estática (GitHub Pages) en `_site/` a partir de `web/` y de los datos.

`_site/` = las páginas de `web/` + la API estática en `_site/api/`:
- `ultimo.json`, `indice.json`, `AAAA/AAAA-MM-DD.json`: los pronósticos (copia de `datos/pronosticos/`);
- `patrones.json`: catálogo de los 23 tipos con su familia;
- `etiquetas/AAAA.json` + `etiquetas/indice.json`: la base de datos de días etiquetados (de `datos/etiquetas.csv`);
- `modelo.json`: evaluación del modelo (`datos/modelo/evaluacion.json`, de `evaluacion_web.py`);
- `juego/items.json`: preguntas del juego (`datos/juego/items.json`, de `juego.py`); sus mapas, en `_site/juego/mapas/`
  (de `datos/juego/mapas/` o, en la Action, de la rama `juego`);
los mapas del último pronóstico en `_site/mapas/pronostico/` (si están en `datos/ecmwf/mapas/`; en la Action, de
la rama `mapas`) y los mapas de los 23 días de ejemplo de Font redibujados con ERA5 en `_site/mapas/NN.png`.

Solo usa la biblioteca estándar y PyYAML (para la Action, sin numpy ni torch).
Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.web import main; main()"
Vista previa: python -m http.server -d _site 8000
"""
from __future__ import annotations

import csv
import json
import shutil
from collections import defaultdict
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
SITIO = RAIZ / "_site"
PRONOSTICOS = RAIZ / "datos" / "pronosticos"
ETIQUETAS = RAIZ / "datos" / "etiquetas.csv"
MAPAS = RAIZ / "docs" / "control_era5" / "patrones"
MAPAS_PRONOSTICO = RAIZ / "datos" / "ecmwf" / "mapas"
EVALUACION = RAIZ / "datos" / "modelo" / "evaluacion.json"
JUEGO = RAIZ / "datos" / "juego"
LICENCIA = "CC BY 4.0 · sinopticoFont. Etiquetas: AEMET (cada una enlaza a su informe). Pronóstico: ECMWF open data."


NT27 = ("https://www.aemet.es/documentos/es/conocermas/recursos_en_linea/publicaciones_y_estudios/publicaciones/"
        "NT_27_AEMET/NT_27_AEMET.pdf")


def catalogo_json() -> dict:
    cat = yaml.safe_load((RAIZ / "config" / "patrones.yaml").read_text())["patrones"]
    fam = yaml.safe_load((RAIZ / "config" / "familias.yaml").read_text())["familias"]
    de = {n: (letra, f["nombre"]) for letra, f in fam.items() for n in f["patrones"]}
    patrones = []
    for p in cat:
        letra, nombre_fam = de[p["numero"]]
        patrones.append({
            "numero": p["numero"], "codigo": p["codigo"], "nombre": p["nombre"], "familia": letra,
            "resumen": p.get("resumen", ""), "estacion": p.get("estacion", ""), "duracion": p.get("duracion", ""),
            "fecha_ejemplo": str(p["fecha_ejemplo"]), "hora_ejemplo_utc": p["hora_ejemplo_utc"],
            "meses_frecuentes": p.get("meses_frecuentes", []), "mapa": f"mapas/{p['numero']:02d}.png",
            "tiempo": p.get("tiempo", ""),
            "nt27": f"{NT27}#page={p['pagina_nt27']}" if p.get("pagina_nt27") else None,
        })
    return {"fuente": "Font Tullot (1983, 2000); AEMET, Nota Técnica 27 (2019)",
            "familias": {k: {"nombre": f["nombre"], "patrones": f["patrones"]} for k, f in fam.items()},
            "patrones": patrones}


def etiquetas_json(destino: Path) -> None:
    por_ano = defaultdict(list)
    with ETIQUETAS.open(newline="") as f:
        for r in csv.DictReader(f):
            fila = {k: v for k, v in r.items() if v != ""}
            if "patron" in fila and fila["patron"].isdigit():
                fila["patron"] = int(fila["patron"])
            if "patron_destino" in fila and fila["patron_destino"].isdigit():
                fila["patron_destino"] = int(fila["patron_destino"])
            if "peso" in fila:
                fila["peso"] = float(fila["peso"])
            por_ano[r["fecha"][:4]].append(fila)
    destino.mkdir(parents=True, exist_ok=True)
    for ano, filas in por_ano.items():
        (destino / f"{ano}.json").write_text(json.dumps({"licencia": LICENCIA, "dias": filas}, ensure_ascii=False))
    (destino / "indice.json").write_text(json.dumps(
        {"anos": {a: len(f) for a, f in sorted(por_ano.items())}, "ruta": "AAAA.json",
         "campos": ["fecha", "patron", "patron_destino", "regimen", "regimen_destino", "origen", "peso", "enlace",
                    "notas"], "licencia": LICENCIA}, ensure_ascii=False, indent=1))


def main() -> None:
    if SITIO.exists():
        shutil.rmtree(SITIO)
    shutil.copytree(WEB, SITIO, ignore=shutil.ignore_patterns(".gitkeep"))
    api = SITIO / "api"
    shutil.copytree(PRONOSTICOS, api, ignore=shutil.ignore_patterns(".gitkeep"))
    (api / "patrones.json").write_text(json.dumps(catalogo_json(), ensure_ascii=False, indent=1))
    etiquetas_json(api / "etiquetas")
    shutil.copytree(MAPAS, SITIO / "mapas")
    if MAPAS_PRONOSTICO.exists():                     # en local; en la Action vienen de la rama `mapas`
        shutil.copytree(MAPAS_PRONOSTICO, SITIO / "mapas" / "pronostico")
    shutil.copy(EVALUACION, api / "modelo.json")
    (api / "juego").mkdir()
    shutil.copy(JUEGO / "items.json", api / "juego" / "items.json")
    if (JUEGO / "mapas").exists():                   # en local; en la Action vienen de la rama `juego`
        shutil.copytree(JUEGO / "mapas", SITIO / "juego" / "mapas")
    (SITIO / ".nojekyll").touch()
    print(f"{SITIO}: {sum(1 for _ in SITIO.rglob('*') if _.is_file())} ficheros")


if __name__ == "__main__":
    main()
