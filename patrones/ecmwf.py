"""Hito 5: pronósticos del ECMWF (ENS, 51 miembros) reducidos al dominio y a 1°, como el cubo de ERA5.

De cada pasada de las 00 UTC se toman los pasos 12, 36, … 348 h (las 12 UTC de los días D+0 … D+14) y de cada paso
solo msl, gh 500 hPa y t 850 hPa del control (cf, miembro 0; el open data dejó de traerlo el 13/05/2026) y de las 50
perturbaciones (pf, 1-50): 150-153 campos de un fichero de ~6 GB. El `.index` (JSON por líneas) da la posición de cada campo y se descargan solo esos trozos, en
paralelo (unos 77 MB por paso, ~2 s). Después: recorte del dominio con medio grado de borde, media ponderada 5 × 5 a
1° (`campos.a_1grado`) y unidades del cubo (hPa, m geopotenciales, °C).

Fuentes (misma estructura de rutas):
- `AWS`: archivo de ECMWF open data en Amazon (desde el 18/01/2023), para el backtest;
- `ECMWF`: data.ecmwf.int, solo los últimos días, para el pronóstico diario.

Se guarda cada pasada en `datos/ecmwf/ens/AAAA/AAAA-MM-DD.nc` (miembro, fecha, lat, lon; fuera de git). Las
descargas son datos de terceros: solo se decodifican con eccodes (nunca se ejecuta nada de ellas).

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.ecmwf import pasada; pasada('2026-01-15')"
"""
from __future__ import annotations

import json
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import eccodes
import httpx
import numpy as np
import pandas as pd
import xarray as xr

from patrones.campos import a_1grado
from patrones.era5 import LAT, LON, RAIZ

AWS = "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"
ECMWF = "https://data.ecmwf.int/forecasts"
CARPETA = RAIZ / "datos" / "ecmwf" / "ens"
DIAS = 15
PASOS = [12 + 24 * k for k in range(DIAS)]                  # 12 UTC de D+0 … D+14
MIEMBROS = 51                                               # 0 = control
HILOS = 8
CAMPOS = {("msl", None): "msl", ("gh", "500"): "z500", ("t", "850"): "t850"}
CONVERSION = {"msl": lambda x: x / 100, "z500": lambda x: x, "t850": lambda x: x - 273.15}
# recorte de la rejilla global de 0,25° (lat 90 → −90, lon −180 → 179,75) con medio grado de borde, como ERA5
FILAS = slice(int((90 - (LAT[1] + 0.5)) / 0.25), int((90 - (LAT[0] - 0.5)) / 0.25) + 1)
COLUMNAS = slice(int((LON[0] - 0.5 + 180) / 0.25), int((LON[1] + 0.5 + 180) / 0.25) + 1)


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def ruta(fecha: str | np.datetime64) -> "Path":
    f = pd.Timestamp(fecha)
    return CARPETA / f"{f:%Y}" / f"{f:%Y-%m-%d}.nc"


def _url(base: str, fecha: pd.Timestamp, paso: int, flujo: str = "enfo") -> str:
    tipo = "ef" if flujo == "enfo" else "fc"
    return f"{base}/{fecha:%Y%m%d}/00z/ifs/0p25/{flujo}/{fecha:%Y%m%d}000000-{paso}h-{flujo}-{tipo}"


class _Ritmo:
    """Pausa común a todos los hilos que se adapta sola: se dobla con cada 503 «SlowDown» de S3 y baja poco a poco
    mientras todo va bien (como el control de congestión de TCP)."""
    def __init__(self):
        self.pausa, self.cerrojo = 0.0, threading.Lock()

    def esperar(self):
        time.sleep(self.pausa * (0.5 + random.random()))

    def bien(self):
        with self.cerrojo:
            self.pausa = max(0.0, self.pausa * 0.97 - 0.001)

    def mal(self):
        with self.cerrojo:
            self.pausa = min(10.0, self.pausa * 2 + 0.2)


RITMO = _Ritmo()


def _get(c: httpx.Client, url: str, cabeceras: dict | None = None, esperado: int = 200) -> bytes:
    """GET con reintentos (S3 responde 503 «SlowDown» si se le pide demasiado deprisa)."""
    estado = None
    for k in range(12):
        RITMO.esperar()
        try:
            r = c.get(url, headers=cabeceras)
            estado = r.status_code
            if r.status_code == esperado:
                RITMO.bien()
                return r.content
            if r.status_code == 404:
                raise FileNotFoundError(url)
            RITMO.mal()
        except httpx.TransportError:
            RITMO.mal()
        time.sleep(min(2 ** k, 120) * (0.5 + random.random()))   # con «jitter»: que no reintenten todos a la vez
    raise RuntimeError(f"{url}: {estado}")


def _paso(c: httpx.Client, base: str, fecha: pd.Timestamp, paso: int, flujo: str = "enfo"
          ) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """(números de miembro, {variable: (miembros, lat, lon) a 1°}) de un paso. `flujo`: "enfo" (ENS: control + 50
    perturbaciones; desde el 13/05/2026 el open data ya no trae el control, solo las 50) u "oper" (HRES, 1 campo)."""
    url = _url(base, fecha, paso, flujo)
    tipos = ("cf", "pf") if flujo == "enfo" else ("fc",)
    indice = [json.loads(l) for l in _get(c, url + ".index").decode().splitlines() if l.strip()]
    sel = [r for r in indice if (r["param"], r.get("levelist")) in CAMPOS and r.get("type") in tipos]
    numeros = sorted({0 if r["type"] in ("cf", "fc") else int(r["number"]) for r in sel})
    validos = (50, MIEMBROS) if flujo == "enfo" else (1,)
    if len(numeros) not in validos or len(sel) != len(CAMPOS) * len(numeros):
        raise ValueError(f"{url}: {len(sel)} campos, {len(numeros)} miembros en el índice")
    fila = {n: k for k, n in enumerate(numeros)}

    def bajar(r):
        return r, _get(c, url + ".grib2", {"Range": f"bytes={r['_offset']}-{r['_offset'] + r['_length'] - 1}"}, 206)

    out = {v: np.full((len(numeros), (FILAS.stop - FILAS.start - 1) // 4, (COLUMNAS.stop - COLUMNAS.start - 1) // 4),
                      np.nan, dtype="float32") for v in CAMPOS.values()}
    with ThreadPoolExecutor(HILOS) as ex:
        for r, datos in ex.map(bajar, sel):
            h = eccodes.codes_new_from_message(datos)
            try:
                assert eccodes.codes_get(h, "Ni") == 1440 and eccodes.codes_get(h, "Nj") == 721
                assert eccodes.codes_get(h, "step") == paso
                miembro = 0 if eccodes.codes_get(h, "dataType") in ("cf", "fc") else eccodes.codes_get(h, "number")
                v = CAMPOS[(r["param"], r.get("levelist"))]
                campo = eccodes.codes_get_values(h).reshape(721, 1440)[FILAS, COLUMNAS]
            finally:
                eccodes.codes_release(h)
            out[v][fila[miembro]] = a_1grado(CONVERSION[v](campo.astype("float64")))
    assert all(np.isfinite(x).all() for x in out.values())
    return np.array(numeros), out


def pasada(fecha: str | np.datetime64, base: str = AWS, rehacer: bool = False) -> xr.Dataset:
    """La pasada de las 00 UTC de `fecha`, reducida (desde la caché si ya está)."""
    destino = ruta(fecha)
    if destino.exists() and not rehacer:
        return xr.open_dataset(destino).load()
    f = pd.Timestamp(fecha)
    t = time.time()
    with httpx.Client(timeout=120, limits=httpx.Limits(max_connections=HILOS)) as c:
        pasos = [_paso(c, base, f, p) for p in PASOS]
    numeros = pasos[0][0]
    assert all((n == numeros).all() for n, _ in pasos)
    pasos = [x for _, x in pasos]
    lat = np.arange(LAT[1], LAT[0] - 1, -1.0)
    lon = np.arange(LON[0], LON[1] + 1, 1.0)
    fechas = pd.date_range(f, periods=DIAS).values
    ds = xr.Dataset({v: (("miembro", "fecha", "lat", "lon"), np.stack([p[v] for p in pasos], axis=1))
                     for v in CAMPOS.values()},
                    coords={"miembro": numeros, "fecha": fechas, "lat": lat, "lon": lon},
                    attrs={"pasada": f"{f:%Y-%m-%d} 00 UTC", "fuente": base, "modelo": "ECMWF IFS ENS 0,25°",
                           "licencia": "CC BY 4.0, ECMWF"})
    destino.parent.mkdir(parents=True, exist_ok=True)
    ds.to_netcdf(destino.with_suffix(".tmp"), encoding={v: {"zlib": True, "complevel": 4} for v in ds.data_vars})
    destino.with_suffix(".tmp").rename(destino)
    log(f"pasada {f:%Y-%m-%d}: {time.time() - t:.0f} s")
    return ds


def hres_d0(fecha: str | np.datetime64, base: str = AWS) -> xr.Dataset:
    """HRES de las 00 UTC de `fecha` a las 12 UTC del mismo día (3 campos, unos segundos): hace de «análisis» de ese
    día cuando no hay ERA5 (en tiempo real, para las tendencias del pronóstico)."""
    f = pd.Timestamp(fecha)
    with httpx.Client(timeout=120, limits=httpx.Limits(max_connections=HILOS)) as c:
        _, x = _paso(c, base, f, PASOS[0], flujo="oper")
    lat = np.arange(LAT[1], LAT[0] - 1, -1.0)
    lon = np.arange(LON[0], LON[1] + 1, 1.0)
    return xr.Dataset({v: (("fecha", "lat", "lon"), x[v]) for v in CAMPOS.values()},
                      coords={"fecha": [f.to_datetime64()], "lat": lat, "lon": lon})
