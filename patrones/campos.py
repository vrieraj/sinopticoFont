"""Procesado de ERA5: paso a 1°, cubo diario, climatología 1991-2020 y anomalías estandarizadas.

Ficheros (fuera de git, se regeneran):
    datos/era5/brutos_1grado.nc         msl (hPa), z500 (m geopotenciales), t850 (°C); dims fecha, lat, lon
    datos/era5/climatologia_1991_2020.nc  media por día del año (365), suavizada con media móvil circular de 31 días
    datos/era5/anomalias_1grado.nc      (bruto − climatología) / desviación típica de la variable (un número por
                                         variable, en atributos)

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.campos import main; main()"
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import xarray as xr

from patrones.era5 import DESCARGA, LAT, LON, RAIZ

ERA5 = RAIZ / "datos" / "era5"
RUTA_BRUTOS = ERA5 / "brutos_1grado.nc"
RUTA_CLIMA = ERA5 / "climatologia_1991_2020.nc"
RUTA_ANOMALIAS = ERA5 / "anomalias_1grado.nc"
VARIABLES = ("msl", "z500", "t850")
UNIDADES = {"msl": "hPa", "z500": "m", "t850": "°C"}
G = 9.80665
CLIMA = ("1991-01-01", "2020-12-31")
VENTANA = 31
PESOS = np.array([0.5, 1, 1, 1, 0.5]) / 4      # 5 puntos de 0,25° que cubren una celda de 1° (bordes a medias)


def a_1grado(a: np.ndarray) -> np.ndarray:
    """(…, lat, lon) a 0,25° con un borde de medio grado → (…, lat, lon) a 1°, media ponderada 5 × 5."""
    nlat, nlon = (a.shape[-2] - 1) // 4, (a.shape[-1] - 1) // 4
    f = sum(w * a[..., k:k + 4 * nlat - 3:4, :] for k, w in enumerate(PESOS))
    return sum(w * f[..., :, k:k + 4 * nlon - 3:4] for k, w in enumerate(PESOS))


# variable → (tipos de fichero que la traen, nombre en el NetCDF, nivel, conversión)
FUENTES = {"msl": (("sl",), "msl", None, lambda x: x / 100),
           "z500": (("z500", "pl"), "z", 500, lambda x: x / G),
           "t850": (("t850", "pl"), "t", 850, lambda x: x - 273.15)}


def _comprobar_rejilla(da: xr.DataArray) -> None:
    lat, lon = da["latitude"].values, da["longitude"].values
    assert np.isclose(lat[0], LAT[1] + 0.5) and np.isclose(lat[-1], LAT[0] - 0.5), lat[[0, -1]]
    assert np.isclose(lon[0], LON[0] - 0.5) and np.isclose(lon[-1], LON[1] + 0.5), lon[[0, -1]]


def _coords_1grado() -> dict:
    return {"lat": np.arange(LAT[1], LAT[0] - 1, -1.0), "lon": np.arange(LON[0], LON[1] + 1, 1.0)}


def ficheros(variable: str) -> list[Path]:
    tipos = FUENTES[variable][0]
    return sorted(p for p in DESCARGA.glob("*.nc") if p.stem.rpartition("_")[2] in tipos)


def _abrir(ruta_nc: Path, variable: str) -> xr.DataArray:
    """La variable de un fichero descargado, en unidades del fichero, dims (valid_time, latitude, longitude), perezosa
    (sin dask, cualquier operación aritmética la cargaría entera: la conversión de unidades se hace en `leer`)."""
    _, nombre, nivel, _ = FUENTES[variable]
    ds = xr.open_dataset(ruta_nc)
    da = ds[nombre]
    if nivel is not None and "pressure_level" in da.dims:
        da = da.sel(pressure_level=nivel)
    da = da.drop_vars([c for c in da.coords if c not in ("valid_time", "latitude", "longitude")])
    _comprobar_rejilla(da)
    return da.transpose("valid_time", "latitude", "longitude")


def instantes(variable: str, hora: int | None = 12) -> dict[np.datetime64, tuple[xr.DataArray, int]]:
    """Instante → (variable abierta de forma perezosa, posición en su fichero), sin cargar datos. hora=None, todas.
    Si un instante está en varios ficheros, vale el primero (orden alfabético)."""
    indice: dict[np.datetime64, tuple[xr.DataArray, int]] = {}
    for f in ficheros(variable):
        da = _abrir(f, variable)
        t = da["valid_time"].values
        for i in np.flatnonzero(np.ones(len(t), bool) if hora is None else da["valid_time"].dt.hour.values == hora):
            indice.setdefault(t[i], (da, int(i)))
    if not indice:
        raise FileNotFoundError(f"No hay ficheros descargados de {variable}")
    return indice


def leer(variable: str, indice: dict, tiempos) -> np.ndarray:
    """(tiempo, lat, lon) a 0,25°, en unidades finales, para esos instantes; lee de cada fichero solo lo necesario."""
    grupos: dict[int, tuple[xr.DataArray, list[int], list[int]]] = {}
    for k, t in enumerate(tiempos):
        da, i = indice[t]
        _, pos, dst = grupos.setdefault(id(da), (da, [], []))
        pos.append(i)
        dst.append(k)
    da0 = next(iter(grupos.values()))[0]
    out = np.empty((len(tiempos), da0.sizes["latitude"], da0.sizes["longitude"]), "float64")
    for da, pos, dst in grupos.values():
        orden = np.argsort(pos)
        out[np.asarray(dst)[orden]] = da.isel(valid_time=np.asarray(pos)[orden]).values
    return FUENTES[variable][3](out)


def construir_brutos() -> xr.Dataset:
    """Cubo diario a 1° (12 UTC) con los días que tengan las tres variables. Se procesa por años (memoria)."""
    indices = {v: instantes(v) for v in VARIABLES}
    comunes = np.array(sorted(set.intersection(*(set(i) for i in indices.values()))))
    anos = np.unique(comunes.astype("datetime64[Y]"))
    datos = {v: [] for v in VARIABLES}
    for a in anos:
        t = comunes[comunes.astype("datetime64[Y]") == a]
        for v in VARIABLES:
            datos[v].append(a_1grado(leer(v, indices[v], t)).astype("float32"))
    fechas = comunes.astype("datetime64[D]").astype("datetime64[ns]")
    ds = xr.Dataset({v: (("fecha", "lat", "lon"), np.concatenate(datos[v]), {"units": UNIDADES[v]})
                     for v in VARIABLES}, coords={"fecha": fechas, **_coords_1grado()})
    ds.attrs = {"fuente": "ERA5 (Copernicus Climate Change Service / ECMWF), 12 UTC, promedio a 1°",
                "licencia": "CC BY 4.0"}
    _guardar(ds, RUTA_BRUTOS)
    return ds


def _dia_del_ano(fechas: xr.DataArray) -> np.ndarray:
    """0-364, con el 29 de febrero contado como el 28."""
    doy = fechas.dt.dayofyear.values - 1
    bisiesto = fechas.dt.is_leap_year.values
    return np.where(bisiesto & (doy >= 59), doy - 1, doy)


def climatologia(brutos: xr.Dataset) -> xr.Dataset:
    ref = brutos.sel(fecha=slice(*CLIMA))
    if ref.sizes["fecha"] < 365 * 30:
        raise ValueError(f"Climatología incompleta: {ref.sizes['fecha']} días de 1991-2020")
    ref = ref.assign_coords(dia=("fecha", _dia_del_ano(ref["fecha"])))
    media = ref.groupby("dia").mean("fecha")
    suave = media.pad(dia=VENTANA // 2, mode="wrap").rolling(dia=VENTANA, center=True).mean()
    suave = suave.isel(dia=slice(VENTANA // 2, VENTANA // 2 + 365)).assign_coords(dia=np.arange(365))
    suave.attrs = {"periodo": "1991-2020", "suavizado": f"media móvil circular de {VENTANA} días"}
    _guardar(suave, RUTA_CLIMA)
    return suave


def anomalias(brutos: xr.Dataset, clima: xr.Dataset) -> xr.Dataset:
    dia = xr.DataArray(_dia_del_ano(brutos["fecha"]), dims="fecha")
    anom = brutos - clima.isel(dia=dia).drop_vars("dia")
    ref = anom.sel(fecha=slice(*CLIMA))
    for v in VARIABLES:
        sd = float(ref[v].std())
        anom[v] = (anom[v] / sd).astype("float32")
        anom[v].attrs = {"desviacion_tipica": sd, "unidades_originales": UNIDADES[v]}
    anom.attrs = {"descripcion": "anomalía respecto a la climatología 1991-2020 del día del año, dividida por la "
                                 "desviación típica de cada variable (1991-2020)"}
    _guardar(anom, RUTA_ANOMALIAS)
    return anom


def _guardar(ds: xr.Dataset, ruta_nc: Path) -> None:
    tmp = ruta_nc.with_suffix(".tmp.nc")
    ds.to_netcdf(tmp, encoding={v: {"zlib": True, "complevel": 4} for v in ds.data_vars})
    tmp.replace(ruta_nc)


def ejemplos_font(resolucion: str = "1grado") -> xr.Dataset:
    """Los 23 días de Font a las 00 y 12 UTC: dims (patron, hora, lat, lon). resolucion: '1grado' o '0p25'."""
    from patrones.catalogo import catalogo
    cat = catalogo()
    nums = sorted(cat)
    instantes_font = {(n, h): np.datetime64(f"{cat[n].fecha_ejemplo.isoformat()}T{h:02d}:00", "ns")
                      for n in nums for h in (0, 12)}
    out, coords = {}, _coords_1grado()
    for v in VARIABLES:
        idx = instantes(v, hora=None)
        faltan = [k for k, t in instantes_font.items() if t not in idx]
        if faltan:
            raise FileNotFoundError(f"{v}: faltan {len(faltan)} instantes de Font, p. ej. {faltan[:3]}")
        x = leer(v, idx, [instantes_font[(n, h)] for n in nums for h in (0, 12)])
        x = x.reshape(len(nums), 2, *x.shape[1:])
        if resolucion == "1grado":
            x = a_1grado(x)
        else:
            da = next(iter(idx.values()))[0]
            coords = {"lat": da["latitude"].values, "lon": da["longitude"].values}
        out[v] = (("patron", "hora", "lat", "lon"), x.astype("float32"), {"units": UNIDADES[v]})
    return xr.Dataset(out, coords={"patron": nums, "hora": [0, 12], **coords})


def main() -> None:
    brutos = construir_brutos()
    print(f"{RUTA_BRUTOS}: {brutos.sizes['fecha']} días ({str(brutos.fecha.values[0])[:10]} → "
          f"{str(brutos.fecha.values[-1])[:10]})")
    clima = climatologia(brutos)
    anomalias(brutos, clima)
    print(f"{RUTA_CLIMA}\n{RUTA_ANOMALIAS}")


if __name__ == "__main__":
    main()
