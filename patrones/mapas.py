"""Mapas de control de los 23 días de Font con ERA5 (criterio del hito 2: compararlos con las figuras de la NT-27).

Cada panel: Z500 en color (m geopotenciales) e isobaras de MSLP cada 4 hPa, a 0,25°, a la hora de la NT-27 o a las
12 UTC (la de Oria y la de nuestro cubo diario).

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.mapas import main; main()"
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import cartopy.crs as ccrs  # noqa: E402
import cartopy.feature as cfeature  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import textwrap  # noqa: E402

import numpy as np  # noqa: E402

from patrones.campos import ejemplos_font  # noqa: E402
from patrones.catalogo import catalogo  # noqa: E402
from patrones.era5 import LAT, LON, RAIZ  # noqa: E402

SALIDA = RAIZ / "docs" / "control_era5"
NIVELES_Z = np.arange(5000, 6001, 40)
NIVELES_P = np.arange(960, 1061, 4)
CITA = "ERA5 (Copernicus C3S / ECMWF), CC BY 4.0 · sinopticoFont"


def panel(ax, ds, n: int, hora: int, grande: bool = False):
    d = ds.sel(patron=n, hora=hora)
    lon, lat = d["lon"].values, d["lat"].values
    cz = ax.contourf(lon, lat, d["z500"].values, levels=NIVELES_Z, cmap="RdYlBu_r", extend="both",
                     transform=ccrs.PlateCarree())
    cp = ax.contour(lon, lat, d["msl"].values, levels=NIVELES_P, colors="k", linewidths=0.6,
                    transform=ccrs.PlateCarree())
    ax.clabel(cp, NIVELES_P[::2] if not grande else NIVELES_P, fontsize=8 if grande else 5, fmt="%d")
    ax.add_feature(cfeature.COASTLINE.with_scale("50m"), linewidth=0.5, edgecolor="0.25")
    ax.set_extent([LON[0], LON[1], LAT[0], LAT[1]], ccrs.PlateCarree())
    p = catalogo()[n]
    nombre = p.nombre if grande else textwrap.shorten(p.nombre, 34, placeholder="…")
    ax.set_title(f"{n} · {nombre}\n{p.fecha_ejemplo:%d/%m/%Y} {hora:02d} UTC", fontsize=12 if grande else 8)
    if grande:
        g = ax.gridlines(draw_labels=True, linewidth=0.3, color="0.5", xlocs=range(-40, 21, 10), ylocs=range(25, 61, 5))
        g.top_labels = g.right_labels = False
    return cz


def figura(ds, horas: dict[int, int], titulo: str, ruta: Path) -> Path:
    fig, axs = plt.subplots(4, 6, figsize=(18, 10.5), subplot_kw={"projection": ccrs.PlateCarree()})
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.02, wspace=0.04, hspace=0.25)
    cz = None
    for ax, n in zip(axs.flat, sorted(horas)):
        cz = panel(ax, ds, n, horas[n])
    axs.flat[-1].set_visible(False)
    cb = fig.colorbar(cz, ax=axs.flat[-1], orientation="vertical", fraction=0.8, aspect=12)
    cb.set_label("Z500 (m)")
    fig.suptitle(f"{titulo}\nColor: altura geopotencial de 500 hPa · líneas: presión a nivel del mar (cada 4 hPa)",
                 fontsize=11)
    fig.text(0.99, 0.005, CITA, ha="right", fontsize=7, color="0.4")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return ruta


def individuales(ds, horas: dict[int, int], carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    for n, h in sorted(horas.items()):
        fig, ax = plt.subplots(figsize=(8, 6.4), subplot_kw={"projection": ccrs.PlateCarree()})
        cz = panel(ax, ds, n, h, grande=True)
        fig.colorbar(cz, ax=ax, orientation="horizontal", fraction=0.05, pad=0.07, label="Z500 (m) · isobaras cada 4 hPa")
        fig.text(0.99, 0.01, CITA, ha="right", fontsize=7, color="0.4")
        fig.savefig(carpeta / f"{n:02d}.png", dpi=100, bbox_inches="tight")
        plt.close(fig)


def main() -> None:
    ds = ejemplos_font("0p25")
    cat = catalogo()
    a = figura(ds, {n: p.hora_ejemplo_utc for n, p in cat.items()},
               "Los 23 días de Font (NT-27) con ERA5, a la hora de la figura de la NT-27", SALIDA / "font_hora_nt27.png")
    b = figura(ds, {n: 12 for n in cat}, "Los 23 días de Font con ERA5, a las 12 UTC (como Oria)",
               SALIDA / "font_12utc.png")
    individuales(ds, {n: p.hora_ejemplo_utc for n, p in cat.items()}, SALIDA / "patrones")
    print(a, b, SALIDA / "patrones", sep="\n")


if __name__ == "__main__":
    main()
