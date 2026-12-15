"""¿Clasificar el mapa medio del ENS o promediar la clasificación de cada miembro? (backtest 2026).

La web muestra el mapa medio de los miembros, pero el pronóstico publicado promedia las probabilidades de los 51
(o 50) miembros clasificados uno a uno. A plazos largos los miembros divergen y el mapa medio se suaviza: puede
parecer otro patrón. Aquí se comparan las dos opciones con las mismas 109 pasadas, el mismo modelo congelado a
31/12/2025 y las etiquetas de AEMET de 2026 (como `backtest.py`).

    python -m patrones.backtest_media      # ~3 h (vuelve a bajar las pasadas de AWS y las borra al terminar)
→ docs/backtest_media.md
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from patrones import ecmwf, simulacion
from patrones.backtest import RUTA_PROBS, clasificar_pasada, evaluar
from patrones.era5 import RAIZ
from patrones.linea_base import _md, cargar
from patrones.modelo_final import CARPETA_2025, ModeloFinal

RUTA = RAIZ / "datos" / "ecmwf" / "backtest_2026_media.npz"
INFORME = RAIZ / "docs" / "backtest_media.md"


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def main() -> None:
    d = cargar()
    era = d.brutos
    pasadas = pd.date_range(simulacion.INICIO, simulacion.FIN).values
    m = ModeloFinal.cargar(CARPETA_2025)
    hechas = dict(np.load(RUTA, allow_pickle=True)["media"].item()) if RUTA.exists() else {}
    for k, f in enumerate(pasadas):
        clave = str(f)[:10]
        if clave in hechas:
            continue
        for intento in range(30):                           # S3 a veces da 503 «SlowDown» durante horas
            try:
                ens = ecmwf.pasada(f)
                break
            except RuntimeError as e:
                log(f"{clave}, intento {intento + 1}: {e}; espero 5 min")
                time.sleep(300)
        else:
            raise RuntimeError(f"{clave}: S3 no responde")
        media = ens.mean("miembro").expand_dims(miembro=[0])
        hechas[clave] = clasificar_pasada(m, media, era)[0].astype("float32")      # (15, 23)
        np.savez_compressed(RUTA, media=np.array(hechas, dtype=object))
        ecmwf.ruta(f).unlink(missing_ok=True)                 # no se guardan las pasadas (se pueden volver a bajar)
        log(f"{k + 1}/{len(pasadas)} {clave}")

    p_med = np.stack([hechas[str(f)[:10]] for f in pasadas])            # (pasadas, 15, 23)
    p_mie = np.load(RUTA_PROBS)["probs"].mean(1)                         # (pasadas, 15, 23)
    etq = pd.Series(d.y, index=pd.DatetimeIndex(d.fechas))
    filas = []
    for plazo in range(ecmwf.DIAS):
        valido = pasadas + np.timedelta64(plazo, "D")
        ok = np.isin(valido, d.fechas) & (valido <= simulacion.FIN)
        y = etq.loc[valido[ok]].values
        for nombre, p in (("miembros uno a uno (publicado)", p_mie[ok, plazo]),
                          ("mapa medio (lo que se ve)", p_med[ok, plazo])):
            filas.append({"plazo": plazo, "opcion": nombre, "dias": int(ok.sum()), **evaluar(p, y)})
        coincide = (p_mie[ok, plazo].argmax(1) == p_med[ok, plazo].argmax(1)).mean()
        filas[-1]["mismo_top1"] = filas[-2]["mismo_top1"] = round(float(coincide), 3)
    t = pd.DataFrame(filas)
    cols = ["plazo", "opcion", "dias", "top1", "top3", "familia_top1", "brier", "ece", "mismo_top1"]
    t = t[[c for c in cols if c in t.columns]]
    for c in ("top1", "top3", "familia_top1", "ece", "mismo_top1"):
        if c in t:
            t[c] = (100 * t[c]).round(1)
    if "brier" in t:
        t["brier"] = t["brier"].round(3)
    texto = ("# Mapa medio frente a miembros uno a uno (backtest 2026)\n\n"
             "Generado por `patrones/backtest_media.py`. 109 pasadas del ENS (01/01-19/04/2026), modelo congelado a "
             "31/12/2025, etiquetas de AEMET. «mismo_top1»: % de días en que ambas opciones dan el mismo primer "
             "patrón. Con ~88 días por plazo, diferencias de menos de ~5 puntos de top-1 son ruido.\n\n"
             + _md(t) + "\n")
    INFORME.write_text(texto)
    log(str(INFORME))
    print(texto)


if __name__ == "__main__":
    main()
