"""ERA5 (Copernicus CDS): descarga por bloques de años del recorte del dominio.

Variables: presión a nivel del mar (MSLP), geopotencial de 500 hPa (Z500) y temperatura de 850 hPa (T850).
Se pide a 0,25° un rectángulo medio grado más ancho que el dominio, para luego promediar a 1° (cada celda de 1°
centrada en un grado entero = media ponderada de 5 × 5 puntos de 0,25°).

La cola del CDS tarda horas por petición, sea cual sea su tamaño, y admite pocas en cola por usuario y conjunto
de datos: se piden bloques de ~10 años, en serie por conjunto. Cada petición enviada se anota en
datos/era5/trabajos.json; si el script se para, al relanzarlo retoma sus peticiones en vez de repetirlas (no quedan
peticiones huérfanas ocupando la cola).

Uso (con -I, Python no ve el paquete: se añade la raíz a sys.path):
    python -I -c "import sys; sys.path.insert(0, '.'); from patrones.era5 import main; main()"
Clave: CDS_API_KEY en el .env del proyecto (o en el entorno). Licencia: CC BY 4.0, citar Copernicus/ECMWF.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
ERA5 = RAIZ / "datos" / "era5"
DESCARGA = ERA5 / "descarga"
TRABAJOS = ERA5 / "trabajos.json"
URL_CDS = "https://cds.climate.copernicus.eu/api"
CONJUNTOS = {"sl": "reanalysis-era5-single-levels", "pl": "reanalysis-era5-pressure-levels"}
# tipo de fichero → (conjunto, variables y niveles). El límite del CDS cuenta campos: una variable por petición.
TIPOS = {"sl": ("sl", {"variable": ["mean_sea_level_pressure"]}),
         "z500": ("pl", {"variable": ["geopotential"], "pressure_level": ["500"]}),
         "t850": ("pl", {"variable": ["temperature"], "pressure_level": ["850"]}),
         "pl": ("pl", {"variable": ["geopotential", "temperature"], "pressure_level": ["500", "850"]})}

# Dominio (centros de celda de 1°) y área pedida (bordes de esas celdas): [N, O, S, E]
LAT = (25, 60)
LON = (-35, 15)
AREA = [LAT[1] + 0.5, LON[0] - 0.5, LAT[0] - 0.5, LON[1] + 0.5]
PRIMER_ANO = 1940
RETRASO_DIAS = 6          # ERA5 (ERA5T) se publica con ~5 días de retraso
ESPERA = 120              # segundos entre consultas a la cola
_cerrojo = threading.Lock()


class ColaLlena(Exception):
    """El CDS rechaza la petición por cola llena y hay otra nuestra del mismo conjunto ya en cola: atender esa antes."""


class Demasiado(Exception):
    """Hay que partir el bloque: el CDS lo rechaza por tamaño (cost limits) o MARS falla al servirlo."""


@dataclass(frozen=True)
class Bloque:
    desde: int
    hasta: int
    horas: tuple[str, ...] = ("12:00",)

    @property
    def nombre(self) -> str:
        h = "" if self.horas == ("12:00",) else "_" + "-".join(x[:2] for x in self.horas)
        return f"{self.desde}-{self.hasta}{h}"

    @classmethod
    def de_nombre(cls, nombre: str) -> Bloque:
        m = re.fullmatch(r"(\d{4})-(\d{4})(?:_(\d\d(?:-\d\d)*))?", nombre)
        horas = tuple(f"{h}:00" for h in m.group(3).split("-")) if m.group(3) else ("12:00",)
        return cls(int(m.group(1)), int(m.group(2)), horas)

    def partir(self) -> list[Bloque]:
        m = (self.desde + self.hasta) // 2
        return [Bloque(self.desde, m, self.horas), Bloque(m + 1, self.hasta, self.horas)]


# Los años de los 23 ejemplos de Font, a las 00 y 12 UTC (sirve también como 12 UTC de esos años)
FONT = Bloque(1967, 1979, ("00:00", "12:00"))


def bloques(hoy: date | None = None) -> list[Bloque]:
    """Primero Font, luego los años de las etiquetas de AEMET, luego el resto; el año en curso, aparte."""
    hoy = hoy or date.today()
    ultimo = (hoy - timedelta(days=RETRASO_DIAS)).year
    # bloques grandes (~25 años a 12 UTC ≈ 9.000 campos): la espera en la cola es por petición, no por tamaño
    fijos = [FONT, Bloque(2018, ultimo - 1), Bloque(1993, 2017), Bloque(1980, 1992), Bloque(PRIMER_ANO, 1966)]
    return fijos + [Bloque(ultimo, ultimo)]


def _clave() -> str:
    if os.environ.get("CDS_API_KEY"):
        return os.environ["CDS_API_KEY"]
    env = RAIZ / ".env"
    if env.exists():
        for linea in env.read_text().splitlines():
            k, _, v = linea.partition("=")
            if k.strip() == "CDS_API_KEY":
                return v.strip().strip('"').strip("'")
    sys.exit("Falta CDS_API_KEY (en .env o en el entorno)")


def _cabeceras() -> dict:
    return {"PRIVATE-TOKEN": _clave()}


def ruta(b: Bloque, tipo: str) -> Path:
    return DESCARGA / f"{b.nombre}_{tipo}.nc"


def peticion(b: Bloque, tipo: str, hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    fin = hoy - timedelta(days=RETRASO_DIAS)
    meses = range(1, 13) if b.hasta < fin.year else range(1, fin.month + 1)
    req = {"product_type": ["reanalysis"], "year": [str(a) for a in range(b.desde, b.hasta + 1)],
           "month": [f"{m:02d}" for m in meses], "day": [f"{d:02d}" for d in range(1, 32)], "time": list(b.horas),
           "area": AREA, "data_format": "netcdf", "download_format": "unarchived"}
    return {**req, **TIPOS[tipo][1]}


# --- peticiones enviadas (para retomarlas) -------------------------------------------------------------------------

def _leer_trabajos() -> dict:
    return json.loads(TRABAJOS.read_text()) if TRABAJOS.exists() else {}


def _anotar(clave: str, job: str | None) -> None:
    with _cerrojo:
        t = _leer_trabajos()
        if job:
            t[clave] = job
        else:
            t.pop(clave, None)
        TRABAJOS.parent.mkdir(parents=True, exist_ok=True)
        TRABAJOS.write_text(json.dumps(t, indent=1))


# --- API REST del CDS ----------------------------------------------------------------------------------------------

def _enviar(tipo: str, req: dict) -> dict:
    r = requests.post(f"{URL_CDS}/retrieve/v1/processes/{CONJUNTOS[TIPOS[tipo][0]]}/execution", json={"inputs": req},
                      headers=_cabeceras(), timeout=120)
    r.raise_for_status()
    return r.json()


def _estado(job: str) -> dict:
    r = requests.get(f"{URL_CDS}/retrieve/v1/jobs/{job}", headers=_cabeceras(), timeout=120)
    r.raise_for_status()
    return r.json()


def _resultados(job: str) -> requests.Response:
    return requests.get(f"{URL_CDS}/retrieve/v1/jobs/{job}/results", headers=_cabeceras(), timeout=120)


def _bajar_resultado(job: str, destino: Path) -> None:
    r = _resultados(job)
    r.raise_for_status()
    href = r.json()["asset"]["value"]["href"]
    tmp = destino.with_suffix(".part")
    with requests.get(href, stream=True, timeout=(30, 120)) as d:
        d.raise_for_status()
        with open(tmp, "wb") as f:
            for trozo in d.iter_content(1 << 20):
                f.write(trozo)
    tmp.replace(destino)


def _caducada(e: requests.RequestException) -> bool:
    """404: la petición o su resultado ya no existen (el CDS los borra a los pocos días, p. ej. con el portátil
    suspendido)."""
    return getattr(e, "response", None) is not None and e.response.status_code == 404


def descargar(b: Bloque, tipo: str, log=print) -> Path:
    """Descarga un bloque (idempotente). Retoma la petición anotada si la hay; si no, envía una nueva, reintentando
    mientras la cola esté llena."""
    destino = ruta(b, tipo)
    if destino.exists():
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    clave = f"{b.nombre}_{tipo}"
    job = _leer_trabajos().get(clave)
    anterior = None
    while True:
        if not job:
            try:
                job = _enviar(tipo, peticion(b, tipo))["jobID"]
            except requests.RequestException as e:
                texto = e.response.text[:200] if getattr(e, "response", None) is not None else str(e)
                if "too large" in texto and b.desde < b.hasta:
                    raise Demasiado(clave) from e
                log(f"{clave}: envío fallido: {texto}")
                time.sleep(ESPERA * 2)
                continue
            _anotar(clave, job)
            log(f"{clave}: enviada ({job})")
        try:
            st = _estado(job)["status"]
        except requests.RequestException as e:
            if _caducada(e):
                log(f"{clave}: la petición ya no existe en el CDS (caducó); se reenvía")
                _anotar(clave, None)
                job, anterior = None, None
                continue
            log(f"{clave}: error al consultar ({str(e)[:120]}); se reintenta")
            time.sleep(ESPERA)
            continue
        if st != anterior:
            log(f"{clave}: {st}")
            anterior = st
        if st == "successful":
            try:
                _bajar_resultado(job, destino)
            except requests.RequestException as e:
                if not _caducada(e):        # corte de red (p. ej. el portátil se suspendió a medias): se reintenta
                    log(f"{clave}: descarga interrumpida ({str(e)[:120]}); se reintenta")
                    time.sleep(ESPERA)
                    continue
                log(f"{clave}: el resultado caducó antes de bajarlo; se reenvía")
                _anotar(clave, None)
                job, anterior = None, None
                continue
            _anotar(clave, None)
            return destino
        if st in ("failed", "rejected", "dismissed", "deleted"):
            detalle = _resultados(job).text[:400]
            _anotar(clave, None)
            if "queued requests" in detalle:
                otras = [k for k in _leer_trabajos() if TIPOS[k.rpartition("_")[2]][0] == TIPOS[tipo][0]]
                if otras:
                    log(f"{clave}: cola llena por {otras}; se atiende antes")
                    raise ColaLlena(clave)
                log(f"{clave}: cola llena; se espera y se reenvía")
                job, anterior = None, None
                time.sleep(ESPERA * 2)
                continue
            if "MarsRuntimeError" in _resultados(job).text and b.desde < b.hasta:
                raise Demasiado(clave)        # fallo de MARS con un bloque grande: se pide en trozos
            raise RuntimeError(f"{clave}: {st}: {detalle}")
        time.sleep(ESPERA)


def _cola(tareas: list[tuple[Bloque, str]]) -> list[str]:
    """Una cola en serie por conjunto de datos (el CDS limita las peticiones en cola por conjunto)."""
    def log(m: str) -> None:
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {m}", flush=True)
    fallos, pendientes = [], list(tareas)
    while pendientes:
        b, tipo = pendientes.pop(0)
        try:
            p = descargar(b, tipo, log)
            log(f"{b.nombre}_{tipo}: {p.stat().st_size / 1e6:.1f} MB")
        except ColaLlena:
            anotadas = set(_leer_trabajos())
            i = max((j for j, (x, t) in enumerate(pendientes) if f"{x.nombre}_{t}" in anotadas), default=-1)
            pendientes.insert(i + 1, (b, tipo))
        except Demasiado:
            log(f"{b.nombre}_{tipo}: se parte en {[x.nombre for x in b.partir()]}")
            pendientes[:0] = [(x, tipo) for x in b.partir()]
        except Exception as e:  # noqa: BLE001 — se informa y se sigue con el resto
            fallos.append(f"{b.nombre}_{tipo}")
            log(f"{b.nombre}_{tipo}: ERROR {str(e)[:400]}")
    return fallos


def tareas_por_conjunto() -> dict[str, list[tuple[Bloque, str]]]:
    """Primero las peticiones anotadas (en cola en el CDS), luego los bloques del plan."""
    colas: dict[str, list[tuple[Bloque, str]]] = {"sl": [], "pl": []}
    for clave in _leer_trabajos():
        nombre, _, tipo = clave.rpartition("_")
        colas[TIPOS[tipo][0]].append((Bloque.de_nombre(nombre), tipo))
    for b in bloques():
        colas["sl"].append((b, "sl"))
        colas["pl"] += [(b, "z500"), (b, "t850")]
    return colas


def main() -> None:
    colas = tareas_por_conjunto()
    with ThreadPoolExecutor(len(colas)) as ex:
        fallos = [x for f in [ex.submit(_cola, t) for t in colas.values()] for x in f.result()]
    print("Hecho.", f"Fallos: {fallos}" if fallos else "Sin fallos.")


if __name__ == "__main__":
    main()


# --- ejemplos de Font desde ARCO-ERA5 (Google) ---------------------------------------------------------------------
# El CDS puede tardar días (miles de peticiones en cola). Para los 46 instantes de Font (23 días × 00/12 UTC) basta el
# almacén público de Google de 13 niveles cada 6 h: bloques globales por instante (~61 MB las tres variables), 2,8 GB.
ARCO = "gs://gcp-public-data-arco-era5/ar/1959-2022-6h-1440x721.zarr"
NOMBRES_ARCO = {"sl": ("mean_sea_level_pressure", "msl", None), "z500": ("geopotential", "z", 500),
                "t850": ("temperature", "t", 850)}


def font_desde_arco() -> list[Path]:
    """Escribe descarga/font-arco_{sl,z500,t850}.nc con el mismo formato que los ficheros del CDS."""
    import numpy as np
    import xarray as xr
    from patrones.catalogo import catalogo
    instantes = sorted(np.datetime64(f"{p.fecha_ejemplo.isoformat()}T{h:02d}:00", "ns")
                       for p in catalogo().values() for h in (0, 12))
    ds = xr.open_zarr(ARCO, chunks=None, storage_options={"token": "anon"})
    lat = slice(AREA[0], AREA[2])
    lon = np.r_[np.arange(360 + AREA[1], 360, 0.25), np.arange(0, AREA[3] + 0.01, 0.25)]

    def uno(tipo: str, t) -> xr.DataArray:
        var, nombre, nivel = NOMBRES_ARCO[tipo]
        da = ds[var].sel(time=t)
        if nivel is not None:
            da = da.sel(level=nivel)
        da = da.sel(latitude=lat, longitude=lon).load()
        return da.assign_coords(longitude=np.where(da.longitude > 180, da.longitude - 360, da.longitude)).rename(nombre)

    salidas = []
    for tipo in NOMBRES_ARCO:
        destino = DESCARGA / f"font-arco_{tipo}.nc"
        if destino.exists():
            salidas.append(destino)
            continue
        partes = [uno(tipo, t) for t in instantes]       # en serie: con hilos, gcsfs se queda colgado
        da = xr.concat(partes, "time").rename(time="valid_time")
        da = da.drop_vars([c for c in da.coords if c not in ("valid_time", "latitude", "longitude")])
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = destino.with_suffix(".part")
        da.to_dataset().to_netcdf(tmp)
        tmp.replace(destino)
        print(f"{destino.name}: {da.sizes}", flush=True)
        salidas.append(destino)
    return salidas
