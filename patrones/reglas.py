"""Reglas físicas: 50 rasgos con sentido, calculados con la presión, la altura de 500 hPa y la T850.

Son la entrada del tercer experto (logística, C = 0,1) que se junta con los otros en el «jefe de sala»
(`patrones/ensemble.py`). Origen de cada grupo:
- **gradientes y nivel** (15): gradiente, rango y desviación de la presión, superficie plana, gradiente del Z500, y
  MSLP, Z500 y T850 de la Península;
- **calmas** (8): parte de la zona con viento geostrófico < 20 km/h en superficie, < 40 km/h en 500 hPa y ambas, y su
  media de 3 días (definición de Font del pantano barométrico, NT-27: sin gradiente en un área extensa, con calmas en
  altura y varios días de duración);
- **informe de Toén** (6; «Análise de 300 lumes en Galicia»): viento del sur y del nordeste en Galicia, Europa frente
  al oeste de Lisboa (superficie y 500 hPa), baja térmica peninsular, anomalía de T850 en el noroeste;
- **época del año** (2);
- **flujo en 500 hPa** (15) en el nordeste, Galicia y el centro: velocidad, componentes, curvatura y difluencia, como
  la clasificación de Aragón (NT 3 de AEMET; Gobierno de Aragón, 2016);
- **curvatura de la presión** (4) en Galicia, el centro, el Mediterráneo y el golfo de Cádiz.

El viento es geostrófico: sale de la presión, no es un dato nuevo, y no ve el rozamiento, las brisas ni los valles.
Las reglas no se usan como ajuste final de las probabilidades: así mejoraban la validación con ERA5, pero empeoraban
con el ECMWF desde D+4 (22/12/2026).
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
import xarray as xr
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from patrones.era5 import RAIZ

RUTA_CLIMA_T850 = RAIZ / "config" / "clima_t850_noroeste.csv"   # media 1991-2020 (±15 días) por día del año
C_REGLAS = 0.1
ZONAS = {"pen": (36, 44, -10, 3), "amplia": (33, 47, -14, 8)}
PLANO = 0.5                                                  # hPa por 100 km: por debajo, superficie «plana»
CALMA_SUP, CALMA_ALT = 20.0, 40.0                            # km/h, geostrófico
DE_LA_TABLA = ["flujo_intensidad", "flujo500_peninsula_intensidad", "msl_peninsula", "z500_peninsula",
               "t850_peninsula"]                             # ya calculados en elementos.py y pares.py
KM_GRADO, OMEGA, RHO, G = 111.0, 7.292e-5, 1.2, 9.81
NOROESTE = (41, 44, -9, -6)
FLUJO500 = {"nordeste": ((41, -1), (43, -3), (40, 1)), "galicia": ((43, -8), (45, -10), (41, -6)),
            "centro": ((40, -4), (43, -8), (38, 0))}         # punto central, esquina NO y esquina SE
CURVATURA_SUP = {"galicia": (43, -8), "centro": (40, -4), "mediterraneo": (40, 2), "cadiz": (36, -8)}


def _coriolis(lat):
    return 2 * OMEGA * np.sin(np.deg2rad(lat))


def _gradiente(x: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """Módulo del gradiente por 100 km (rejilla de 1°)."""
    gy = np.gradient(x, axis=1) / KM_GRADO * 100
    gx = np.gradient(x, axis=2) / (KM_GRADO * np.cos(np.deg2rad(lat))[None, :, None]) * 100
    return np.hypot(gx, gy)


def _caja(ds: xr.Dataset, v: str, la0, la1, lo0, lo1) -> np.ndarray:
    lat, lon = ds["lat"].values, ds["lon"].values
    x = ds[v].values[:, (lat >= la0) & (lat <= la1)][:, :, (lon >= lo0) & (lon <= lo1)]
    return x.reshape(len(x), -1).mean(1).astype(float)


def _punto(ds: xr.Dataset, v: str, la0: float, lo0: float, d: int = 2):
    """Viento geostrófico (u, v; m/s) y su vorticidad (10⁻⁵/s) en un punto, con diferencias a ±d grados."""
    lat, lon, x = ds["lat"].values, ds["lon"].values, ds[v].values
    en = lambda a, o: x[:, int(np.argmin(abs(lat - a))), int(np.argmin(abs(lon - o)))].astype(float)
    c = (G if v == "z500" else 100 / RHO) / _coriolis(la0)
    dx, dy = d * KM_GRADO * 1e3 * np.cos(np.deg2rad(la0)), d * KM_GRADO * 1e3
    e, o, n, s, m = en(la0, lo0 + d), en(la0, lo0 - d), en(la0 + d, lo0), en(la0 - d, lo0), en(la0, lo0)
    return -c * (n - s) / (2 * dy), c * (e - o) / (2 * dx), c * ((e + o - 2 * m) / dx**2 + (n + s - 2 * m) / dy**2) * 1e5


@lru_cache
def _clima_t850() -> np.ndarray:
    return pd.read_csv(RUTA_CLIMA_T850)["t850"].values


def guardar_clima(brutos: xr.Dataset) -> None:
    f = pd.DatetimeIndex(brutos["fecha"].values)
    t, dia, ref = _caja(brutos, "t850", *NOROESTE), f.dayofyear.values, (f.year >= 1991) & (f.year <= 2020)
    dif = lambda q: np.minimum(abs(dia - q), 365 - abs(dia - q))
    pd.DataFrame({"dia": range(1, 367), "t850": [t[ref & (dif(q) <= 15)].mean() for q in range(1, 367)]}
                 ).to_csv(RUTA_CLIMA_T850, index=False)


def tabla_reglas(brutos: xr.Dataset, tabla: pd.DataFrame) -> pd.DataFrame:
    """(días, 50). `tabla`: elementos + pares de los mismos días, que han de ser seguidos: la duración de la calma usa
    los 2 anteriores (al principio de la serie, los que haya)."""
    lat, lon = brutos["lat"].values, brutos["lon"].values
    p, z = brutos["msl"].values.astype(float), brutos["z500"].values.astype(float)
    gp, gz = _gradiente(p, lat), _gradiente(z, lat)
    f = _coriolis(lat)[None, :, None]
    calma_s, calma_a = gp * 1e-3 / (RHO * f) * 3.6 < CALMA_SUP, gz * 1e-5 * G / f * 3.6 < CALMA_ALT
    col, calmas = {}, {}
    for nombre, (la0, la1, lo0, lo1) in ZONAS.items():
        zona = lambda x: x[:, (lat >= la0) & (lat <= la1)][:, :, (lon >= lo0) & (lon <= lo1)].reshape(len(x), -1)
        q = zona(p)
        col |= {f"gradiente_{nombre}": zona(gp).mean(1), f"rango_{nombre}": q.max(1) - q.min(1),
                f"desviacion_{nombre}": q.std(1), f"plano_{nombre}": (zona(gp) < PLANO).mean(1),
                f"gradiente500_{nombre}": zona(gz).mean(1)}
        calmas |= {f"calma_sup_{nombre}": zona(calma_s).mean(1), f"calma_alt_{nombre}": zona(calma_a).mean(1),
                   f"calma_ambas_{nombre}": zona(calma_s & calma_a).mean(1)}
    col |= {c: tabla[c].values for c in DE_LA_TABLA} | calmas
    for nombre in ZONAS:
        col[f"calma_3dias_{nombre}"] = pd.Series(calmas[f"calma_ambas_{nombre}"]).rolling(3, min_periods=1).mean().values

    # informe de Toén
    k = 100 / (RHO * _coriolis(43)) * 3.6
    msl = lambda *c: _caja(brutos, "msl", *c)
    sur = (msl(41, 45, -6, -4) - msl(41, 45, -12, -10)) / (6 * KM_GRADO * 1e3 * np.cos(np.deg2rad(43))) * k
    oeste = -(msl(45, 46, -10, -6) - msl(40, 41, -10, -6)) / (5 * KM_GRADO * 1e3) * k
    dia = pd.DatetimeIndex(brutos["fecha"].values).dayofyear.values
    ang = 2 * np.pi * dia / 365.25
    col |= {"viento_sur_galicia": sur, "nordes_galicia": -(oeste + sur) / 2**0.5,
            "europa_menos_lisboa": msl(45, 52, 2, 14) - msl(36, 41, -16, -11),
            "norte_menos_lisboa500": _caja(brutos, "z500", 46, 50, -16, -8) - _caja(brutos, "z500", 36, 41, -16, -11),
            "baja_termica": msl(43, 46, -14, -10) - msl(38, 41, -5, -2),
            "t850_anomalia_noroeste": _caja(brutos, "t850", *NOROESTE) - _clima_t850()[dia - 1],
            "epoca_seno": np.sin(ang), "epoca_coseno": np.cos(ang)}

    # flujo en 500 hPa (Aragón): la difluencia es el giro del viento entre las dos esquinas (0 si el viento es < 5 m/s)
    for nombre, (centro, no, se) in FLUJO500.items():
        (u, v, vort), (ub, vb, _), (uc, vc, _) = (_punto(brutos, "z500", *q) for q in (centro, no, se))
        giro = np.degrees(np.arctan2(uc * vb - vc * ub, uc * ub + vc * vb))
        fuerza = np.minimum(1, np.minimum(np.hypot(ub, vb), np.hypot(uc, vc)) / 5)
        col |= {f"vel500_{nombre}": np.hypot(u, v), f"u500_{nombre}": u, f"v500_{nombre}": v,
                f"curvatura500_{nombre}": vort, f"difluencia500_{nombre}": giro * fuerza}
    for nombre, q in CURVATURA_SUP.items():
        col[f"curvatura_sup_{nombre}"] = _punto(brutos, "msl", *q)[2]
    return pd.DataFrame(col, index=pd.DatetimeIndex(brutos["fecha"].values)).add_prefix("r_")


def nuevo_modelo():
    return make_pipeline(StandardScaler(), LogisticRegression(C=C_REGLAS, max_iter=2000))
