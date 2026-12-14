"""Hito 6: preguntas y mapas del juego «¿a qué patrón se parece más?» (web/juego.html).

Dos tipos de pregunta, cada una con su pareja de patrones (los dos más probables según el modelo):
- **nuevas**: los días de 2026 que AEMET aún no ha etiquetado (desde el 20/04 hasta el final del cubo de ERA5). Lo
  que se busca: etiquetarlos y, cuando AEMET los publique, comprobar si el juego acierta.
- **control**: días de 2020-2025 en que AEMET y el modelo (fuera de muestra) coinciden con seguridad. La respuesta es
  conocida: miden la fiabilidad del jugador. Nunca son días de 2026 (no contaminan la comprobación).
Nivel de dificultad (1-4) por la diferencia entre los dos primeros patrones: cuanto más igualados, más difícil.

Mapas **sin título** (no dicen el patrón), mismo estilo que los demás: el del día (ERA5 a 1°, pasado a 0,25° para
dibujar) y los de referencia (día de ejemplo de Font, ERA5 a 0,25°).

Salida: `datos/juego/items.json` (en git) y `datos/juego/mapas/{dias,ref}/*.png` (fuera de git: se suben a la rama
`juego`, un solo commit que se sobrescribe, y `web.yml` los coge de ahí).
Uso (~10 min): python -I -c "import sys; sys.path.insert(0, '.'); from patrones.juego import main; main()"
"""
from __future__ import annotations

import json
import time

import matplotlib

matplotlib.use("Agg")
import cartopy.crs as ccrs  # noqa: E402
import cartopy.feature as cfeature  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import xarray as xr  # noqa: E402
from scipy.ndimage import zoom  # noqa: E402

from patrones import ensemble, simulacion  # noqa: E402
from patrones.campos import ejemplos_font  # noqa: E402
from patrones.catalogo import catalogo  # noqa: E402
from patrones.era5 import LAT, LON, RAIZ  # noqa: E402
from patrones.linea_base import CLASES, RUTA_ETIQUETAS, cargar  # noqa: E402
from patrones.mapas_pronostico import NIVELES_P, NIVELES_Z  # noqa: E402
from patrones.modelo_final import ModeloFinal  # noqa: E402

CARPETA = RAIZ / "datos" / "juego"
DESDE_NUEVAS = np.datetime64("2026-04-20")       # el día siguiente al último informe de AEMET publicado
CONTROL_POR_PATRON, P_CONTROL = 6, 0.5
NIVELES = [0.40, 0.20, 0.10]                     # margen entre los dos primeros: ≥ 0,4 → nivel 1 … < 0,1 → nivel 4


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def nivel(margen: float) -> int:
    return 1 + sum(margen < u for u in NIVELES)


def mapa(lat, lon, z, p, ruta, factor: int = 1) -> None:
    if factor > 1:
        lat_f = np.linspace(lat[0], lat[-1], (len(lat) - 1) * factor + 1)
        lon_f = np.linspace(lon[0], lon[-1], (len(lon) - 1) * factor + 1)
        z = zoom(z, factor, order=3)[:len(lat_f), :len(lon_f)]
        p = zoom(p, factor, order=3)[:len(lat_f), :len(lon_f)]
        lat, lon = lat_f, lon_f
    fig, ax = plt.subplots(figsize=(6, 4.6), subplot_kw={"projection": ccrs.PlateCarree()})
    ax.contourf(lon, lat, z, levels=NIVELES_Z, cmap="RdYlBu_r", extend="both", transform=ccrs.PlateCarree())
    cp = ax.contour(lon, lat, p, levels=NIVELES_P, colors="k", linewidths=0.6, transform=ccrs.PlateCarree())
    ax.clabel(cp, NIVELES_P, fontsize=7, fmt="%d")
    ax.add_feature(cfeature.COASTLINE.with_scale("50m"), linewidth=0.5, edgecolor="0.25")
    ax.set_extent([LON[0], LON[1], LAT[0], LAT[1]], ccrs.PlateCarree())
    ax.gridlines(linewidth=0.3, color="0.5", xlocs=range(-40, 21, 10), ylocs=range(25, 61, 5))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=120, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def main() -> None:
    d = cargar()
    cat = catalogo()
    etq = pd.read_csv(RUTA_ETIQUETAS, dtype={"patron": str}).set_index("fecha")
    fechas_cubo = d.brutos["fecha"].values
    items = []

    # 1. nuevas: días de 2026 sin informe de AEMET, con el modelo final
    m = ModeloFinal.cargar()
    i0 = int(np.searchsorted(fechas_cubo, DESDE_NUEVAS))
    trozo = d.brutos.isel(fecha=slice(i0 - 2, len(fechas_cubo)))
    p = m.probabilidades(trozo)[2:]
    f_nuevas = fechas_cubo[i0:]
    for f, pf in zip(f_nuevas, p):
        orden = np.argsort(pf)[::-1]
        items.append({"id": f"n{str(f)[:10]}", "tipo": "nueva", "fecha": str(f)[:10],
                      "a": int(CLASES[orden[0]]), "b": int(CLASES[orden[1]]),
                      "alternativas": [int(CLASES[k]) for k in orden[2:6]],
                      "margen": round(float(pf[orden[0]] - pf[orden[1]]), 3),
                      "nivel": nivel(float(pf[orden[0]] - pf[orden[1]]))})
    log(f"nuevas: {len(f_nuevas)} días ({str(f_nuevas[0])[:10]} → {str(f_nuevas[-1])[:10]})")

    # 2. control: AEMET y el modelo (fuera de muestra) coinciden con seguridad, 2020-2025
    preds = {k: ensemble.predicciones(d, k) for k in ensemble.BASES}
    pv = ensemble.apilar(d, preds, simulacion.C_JEFE, False)
    ok = (d.fechas < np.datetime64("2026")) & (pv.argmax(1) + 1 == d.y) & (pv.max(1) >= P_CONTROL) & (d.peso >= 1)
    rng = np.random.default_rng(0)
    controles = []
    for c in CLASES:
        idx = np.flatnonzero(ok & (d.y == c))
        controles += list(rng.choice(idx, size=min(CONTROL_POR_PATRON, len(idx)), replace=False))
    for k in sorted(controles):
        pf = pv[k]
        orden = np.argsort(pf)[::-1]
        f = str(d.fechas[k])[:10]
        items.append({"id": f"c{f}", "tipo": "control", "fecha": f, "a": int(CLASES[orden[0]]),
                      "b": int(CLASES[orden[1]]), "respuesta": int(d.y[k]),
                      "margen": round(float(pf[orden[0]] - pf[orden[1]]), 3),
                      "nivel": nivel(float(pf[orden[0]] - pf[orden[1]])),
                      "enlace": str(etq.loc[f, "enlace"]) if f in etq.index else None})
    log(f"control: {len(controles)} días, {len(set(d.y[controles]))} patrones")

    # 3. mapas sin título
    lat, lon = d.brutos["lat"].values, d.brutos["lon"].values
    t = time.time()
    for it in items:
        dia = d.brutos.sel(fecha=np.datetime64(it["fecha"]))
        mapa(lat, lon, dia["z500"].values, dia["msl"].values, CARPETA / "mapas" / "dias" / f"{it['fecha']}.png", 4)
    font = ejemplos_font("0p25")
    for n, pat in cat.items():
        x = font.sel(patron=n, hora=pat.hora_ejemplo_utc)
        mapa(x["lat"].values, x["lon"].values, x["z500"].values, x["msl"].values,
             CARPETA / "mapas" / "ref" / f"{n:02d}.png")
    log(f"mapas: {len(items) + len(cat)} ({time.time() - t:.0f} s)")

    salida = {
        "generado": time.strftime("%Y-%m-%d"),
        "descripcion": "Preguntas del juego: «nueva» = día sin etiqueta de AEMET (2026); «control» = respuesta conocida.",
        "niveles": {"1": "un patrón destaca claramente", "2": "bastante claro", "3": "dudoso", "4": "muy igualado"},
        "items": items,
    }
    CARPETA.mkdir(parents=True, exist_ok=True)
    (CARPETA / "items.json").write_text(json.dumps(salida, ensure_ascii=False, indent=0))
    log(f"{CARPETA / 'items.json'}: {len(items)} preguntas; niveles "
        f"{pd.Series([i['nivel'] for i in items]).value_counts().sort_index().to_dict()}")


if __name__ == "__main__":
    main()
