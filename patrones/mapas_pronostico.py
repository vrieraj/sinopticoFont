"""Hito 6: mapas del pronóstico para la web, con el mismo estilo y dominio que los de los patrones de Font
(`patrones/mapas.py`): Z500 en color e isobaras cada 4 hPa. Campo = media de los miembros del ENS que dan el
patrón mostrado ese día (`pronostico.mapa_dia`; la media de todos, a varios días vista, suaviza las borrascas y parece
otro patrón: `docs/backtest_media.md`), pasado de 1° a 0,25° solo para dibujar.

Salida: `datos/ecmwf/mapas/dNN.png` (D+0 … D+14) + `pasada.txt`; solo los de la última pasada (fuera de git; la
Action los sube a la rama `mapas`, que se sobrescribe cada día).
Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.mapas_pronostico import main; main('2026-12-14')"
"""
from __future__ import annotations

import shutil

import matplotlib

matplotlib.use("Agg")
import cartopy.crs as ccrs  # noqa: E402
import cartopy.feature as cfeature  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import xarray as xr  # noqa: E402
from scipy.ndimage import zoom  # noqa: E402

from patrones.era5 import LAT, LON, RAIZ  # noqa: E402

CARPETA = RAIZ / "datos" / "ecmwf" / "mapas"
NIVELES_Z = np.arange(5000, 6001, 40)          # los mismos que los mapas de los patrones
NIVELES_P = np.arange(960, 1061, 4)
CITA = "ECMWF ENS open data (© ECMWF, CC BY 4.0) · sinopticoFont"


def dibujar(ens: xr.Dataset, seleccion: list[dict] | None = None, destino=CARPETA) -> list[str]:
    """`seleccion`: por día, {"patron", "miembros"} (posiciones en `ens["miembro"]`) de `pronostico.mapa_dia`;
    sin ella, media de todos."""
    campos = ens[["msl", "z500"]]
    media = campos.mean("miembro")
    pasada = pd.Timestamp(ens["fecha"].values[0])
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    lat, lon = media["lat"].values, media["lon"].values
    lat_f = np.linspace(lat[0], lat[-1], (len(lat) - 1) * 4 + 1)
    lon_f = np.linspace(lon[0], lon[-1], (len(lon) - 1) * 4 + 1)
    nombres = []
    for t, f in enumerate(media["fecha"].values):
        sel = seleccion[t] if seleccion else None
        dia = (campos.isel(miembro=sel["miembros"]).mean("miembro") if sel else media).sel(fecha=f)
        quien = (f"media de los {len(sel['miembros'])} de {ens.sizes['miembro']} miembros que dan el patrón {sel['patron']}"
                 if sel else f"media de {ens.sizes['miembro']} miembros")
        z = zoom(dia["z500"].values, 4, order=3)[:len(lat_f), :len(lon_f)]
        p = zoom(dia["msl"].values, 4, order=3)[:len(lat_f), :len(lon_f)]
        fig, ax = plt.subplots(figsize=(8, 6.4), subplot_kw={"projection": ccrs.PlateCarree()})
        cz = ax.contourf(lon_f, lat_f, z, levels=NIVELES_Z, cmap="RdYlBu_r", extend="both",
                         transform=ccrs.PlateCarree())
        cp = ax.contour(lon_f, lat_f, p, levels=NIVELES_P, colors="k", linewidths=0.6, transform=ccrs.PlateCarree())
        ax.clabel(cp, NIVELES_P, fontsize=8, fmt="%d")
        ax.add_feature(cfeature.COASTLINE.with_scale("50m"), linewidth=0.5, edgecolor="0.25")
        ax.set_extent([LON[0], LON[1], LAT[0], LAT[1]], ccrs.PlateCarree())
        g = ax.gridlines(draw_labels=True, linewidth=0.3, color="0.5", xlocs=range(-40, 21, 10),
                         ylocs=range(25, 61, 5))
        g.top_labels = g.right_labels = False
        ax.set_title(f"Pronóstico para el {pd.Timestamp(f):%d/%m/%Y} 12 UTC (D+{t})\n"
                     f"pasada del {pasada:%d/%m/%Y} 00 UTC · {quien}", fontsize=11)
        fig.colorbar(cz, ax=ax, orientation="horizontal", fraction=0.05, pad=0.07,
                     label="Z500 (m) · isobaras cada 4 hPa")
        fig.text(0.99, 0.01, CITA, ha="right", fontsize=7, color="0.4")
        nombre = f"d{t:02d}.png"
        fig.savefig(destino / nombre, dpi=90, bbox_inches="tight")
        plt.close(fig)
        nombres.append(nombre)
    (destino / "pasada.txt").write_text(f"{pasada:%Y-%m-%d}\n")
    return nombres


def main(fecha) -> None:
    import json
    from patrones import ecmwf
    from patrones.pronostico import ruta
    dias = json.loads(ruta(fecha).read_text())["dias"]
    dibujar(ecmwf.pasada(fecha, ecmwf.ECMWF), [d.get("mapa") for d in dias] if all("mapa" in d for d in dias) else None)


if __name__ == "__main__":
    import sys
    main(sys.argv[1])
