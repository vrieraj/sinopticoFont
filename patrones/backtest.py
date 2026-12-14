"""Hito 5: backtest con pronósticos reales del ECMWF ENS en 2026 (pasadas de las 00 UTC del 01/01 al 19/04).

Para cada pasada (fecha D) se clasifica cada miembro en D+0 … D+14 con el modelo congelado a 31/12/2025
(`datos/cache/modelo_hasta_2025/`, el mismo de la simulación: nunca ha visto 2026). Las tendencias de D+0 y D+1
necesitan los dos días anteriores: se toman de ERA5 (en la realidad, el análisis de esos días). Probabilidad del
pronóstico = media de los 51 miembros.

Se evalúa por plazo contra AEMET (días con patrón 1-23), con las mismas métricas que antes, frente a:
- **pronóstico perfecto**: el modelo sobre ERA5 del día que se pronostica (el techo: solo error de clasificación);
- **control**: solo el miembro 0 (un pronóstico determinista);
- **persistencia**: el patrón del modelo sobre ERA5 de D−1 (lo último conocido al emitir), repetido;
- **climatología**: la frecuencia de cada patrón en ese mes (etiquetas 2020-2025).

Informe: `docs/backtest_2026.md`. Probabilidades en `datos/ecmwf/backtest_2026.npz` (fuera de git).
Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.backtest import main; main()"
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import xarray as xr

from patrones import ecmwf, ensemble, simulacion
from patrones.era5 import RAIZ
from patrones.familias import metricas_familia
from patrones.linea_base import CLASES, _md, cargar, metricas
from patrones.modelo_final import CARPETA_2025, ModeloFinal, tabla_rasgos

RUTA_INFORME = RAIZ / "docs" / "backtest_2026.md"
RUTA_PROBS = RAIZ / "datos" / "ecmwf" / "backtest_2026.npz"


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def clasificar_pasada(m: ModeloFinal, ens: xr.Dataset, era: xr.Dataset) -> np.ndarray:
    """(51 miembros, 15 días, 23) para una pasada; los 2 días anteriores, de ERA5."""
    d0 = ens["fecha"].values[0]
    previos = era.sel(fecha=[d0 - np.timedelta64(2, "D"), d0 - np.timedelta64(1, "D")])
    tablas, campos = [], []
    for k in ens["miembro"].values:
        sec = xr.concat([previos, ens.sel(miembro=k, drop=True)], dim="fecha")
        tablas.append(tabla_rasgos(sec).iloc[2:])
        campos.append(sec.isel(fecha=slice(2, None)))
    todo = xr.concat(campos, dim="fecha")                  # fechas repetidas: da igual, ya hay rasgos
    p = m.probabilidades(todo, pd.concat(tablas))
    return p.reshape(len(ens["miembro"]), len(ens["fecha"]), len(CLASES))


def evaluar(p: np.ndarray, y: np.ndarray) -> dict:
    ece, _ = ensemble.fiabilidad(p, y)
    return {**metricas(p, y), **metricas_familia(p, y), "ece": ece}


def main() -> None:
    d = cargar()
    era = d.brutos
    fechas_era = era["fecha"].values
    pasadas = pd.date_range(simulacion.INICIO, simulacion.FIN).values

    # 1. descarga (se puede cortar y retomar: cada pasada queda en datos/ecmwf/ens/)
    orden = np.concatenate([pasadas[0::3], pasadas[1::3], pasadas[2::3]])   # primero una de cada 3 días
    for k, f in enumerate(orden):
        for intento in range(4):
            if ecmwf.ruta(f).exists():
                break
            try:
                ecmwf.pasada(f)
                log(f"{k + 1}/{len(pasadas)}")
            except RuntimeError as e:                   # S3 saturado: se espera y se repite la pasada
                log(f"pasada {str(f)[:10]}, intento {intento + 1}: {e}; espero 5 min")
                time.sleep(300)

    # 2. clasificación
    m = ModeloFinal.cargar(CARPETA_2025)
    if RUTA_PROBS.exists():
        probs = np.load(RUTA_PROBS)["probs"]
    else:
        t = time.time()
        probs = np.stack([clasificar_pasada(m, ecmwf.pasada(f), era) for f in pasadas]).astype("float32")
        np.savez_compressed(RUTA_PROBS, probs=probs, pasadas=pasadas)
        log(f"clasificación: {time.time() - t:.0f} s")
    # probs: (pasadas, 51, 15, 23)

    # referencias sobre ERA5: el modelo congelado en los días de 2025-12-30 a 2026-04-19
    sel = (fechas_era >= simulacion.INICIO - np.timedelta64(3, "D")) & (fechas_era <= simulacion.FIN)
    p_era = m.probabilidades(era.isel(fecha=np.flatnonzero(sel)[0] - 2 + np.arange(sel.sum() + 2)))[2:]
    f_era = fechas_era[sel]
    anos = d.fechas.astype("datetime64[Y]")
    ent = anos < np.datetime64("2026")
    meses = pd.DatetimeIndex(d.fechas).month.values
    clima = np.stack([np.bincount(d.y[ent & (meses == mes)] - 1, weights=d.peso[ent & (meses == mes)],
                                  minlength=len(CLASES)) for mes in range(1, 13)])
    clima = (clima + 0.5) / (clima + 0.5).sum(1, keepdims=True)

    # 3. evaluación por plazo
    etq = pd.Series(d.y, index=pd.DatetimeIndex(d.fechas))
    filas = []
    for plazo in range(ecmwf.DIAS):
        valido = pasadas + np.timedelta64(plazo, "D")
        ok = np.isin(valido, d.fechas) & (valido <= simulacion.FIN)
        y = etq.loc[valido[ok]].values
        p_ens = probs[ok, :, plazo].mean(1)
        p_cf = probs[ok, 0, plazo]
        p_per = p_era[np.searchsorted(f_era, pasadas[ok] - np.timedelta64(1, "D"))]
        p_per = np.eye(len(CLASES))[p_per.argmax(1)] * 0.6 + 0.4 / len(CLASES)   # persistencia, algo suavizada
        p_perf = p_era[np.searchsorted(f_era, valido[ok])]
        p_clima = clima[pd.DatetimeIndex(valido[ok]).month.values - 1]
        for nombre, p in (("ENS (media de 51)", p_ens), ("control", p_cf), ("pronóstico perfecto (ERA5)", p_perf),
                          ("persistencia (D−1)", p_per), ("climatología del mes", p_clima)):
            filas.append({"plazo": plazo, "referencia": nombre, "dias": int(ok.sum()), **evaluar(p, y)})
        log(f"D+{plazo}: ENS top1 {filas[-5]['top1']:.3f}")
    tabla = pd.DataFrame(filas)
    RUTA_INFORME.write_text(informe(tabla))
    log(str(RUTA_INFORME))


def informe(tabla: pd.DataFrame) -> str:
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro", "familia_top1", "ece"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    cols = ["plazo", "referencia", "dias", "top1", "top3", "familia_top1", "brier", "ece"]
    resumen = t.pivot(index="plazo", columns="referencia", values="top1")
    return "\n".join([
        "# Hito 5 · Backtest con el ECMWF ENS (2026)", "",
        "Generado por `patrones/backtest.py`. Pasadas de las 00 UTC del 01/01 al 19/04/2026; modelo congelado a "
        "31/12/2025. Probabilidad del ENS = media de los 51 miembros. Evaluación con los días que AEMET etiqueta "
        "con un patrón 1-23 (~88 por plazo, error típico ±5 puntos). Top-1, top-3, familia y ECE en %.", "",
        "## Top-1 por plazo", "", _md(resumen.reset_index()), "", "## Todas las métricas", "", _md(t[cols]), "",
    ])


if __name__ == "__main__":
    main()
