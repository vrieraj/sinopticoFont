"""Hito 6: resumen de la evaluación del modelo para la web (página «Modelo») → `datos/modelo/evaluacion.json`.

Con las probabilidades del stacking fuera de muestra (cada año predicho por modelos que no lo vieron, 2020-2025):
acierto global, acierto por patrón (con su número de días y con qué se confunde), confusiones más frecuentes y
fiabilidad (cuando dice X %, cuánto acierta). Más el backtest por plazo con el ECMWF ENS de 2026.

Uso (~1 min, lee la caché del ensemble): python -I -c "import sys; sys.path.insert(0, '.'); from patrones.evaluacion_web import main; main()"
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from patrones import ensemble, simulacion
from patrones.era5 import RAIZ
from patrones.familias import familia_de
from patrones.linea_base import CLASES, cargar, metricas
from patrones.pronostico import ACIERTO_TOP1, ACIERTO_TOP3

RUTA = RAIZ / "datos" / "modelo" / "evaluacion.json"


def main() -> None:
    d = ensemble.con_cache(cargar())
    preds = {m: ensemble.predicciones(d, m) for m in ensemble.BASES}
    p = ensemble.apilar(d, preds, simulacion.C_JEFE, False)
    ok = d.fechas < np.datetime64("2026")
    p, y = p[ok], d.y[ok]
    pred = p.argmax(1) + 1
    top3 = (np.argsort(p, 1)[:, -3:] + 1 == y[:, None]).any(1)
    fam = familia_de()
    m = metricas(p, y)

    por_patron = []
    for c in CLASES:
        s = y == c
        if not s.any():
            por_patron.append({"patron": int(c), "dias": 0})
            continue
        errores = pd.Series(pred[s][pred[s] != c]).value_counts()
        por_patron.append({
            "patron": int(c), "dias": int(s.sum()), "top1": round(float((pred[s] == c).mean()), 3),
            "top3": round(float(top3[s].mean()), 3),
            "confundido_con": [{"patron": int(k), "fraccion": round(float(v / s.sum()), 3)}
                               for k, v in errores.head(3).items()],
        })

    conf = pd.crosstab(y, pred)
    pares = []
    for a in CLASES:
        for b in CLASES:
            if a < b:
                n = int(conf.get(b, {}).get(a, 0) + conf.get(a, {}).get(b, 0))
                if n:
                    pares.append({"a": int(a), "b": int(b), "dias": n,
                                  "misma_familia": bool(fam[a - 1] == fam[b - 1])})
    pares.sort(key=lambda x: -x["dias"])
    errores_total = int((pred != y).sum())
    misma_fam = sum(x["dias"] for x in pares if x["misma_familia"])

    ece, fiab = ensemble.fiabilidad(p, y)
    salida = {
        "periodo": "2020-2025, cada año predicho por modelos que no lo habían visto",
        "dias": int(len(y)),
        "global": {"top1": round(m["top1"], 3), "top3": round(m["top3"], 3),
                   "familia": round(float((fam[pred - 1] == fam[y - 1]).mean()), 3), "ece": round(ece, 3),
                   "azar": round(1 / len(CLASES), 3)},
        "errores_en_la_misma_familia": round(misma_fam / errores_total, 3),
        "por_patron": por_patron,
        "confusiones": pares[:10],
        "fiabilidad": [{"confianza_media": round(r.confianza_media, 3), "acierto": round(r.acierto, 3),
                        "dias": int(r.dias)} for r in fiab.itertuples()],
        "backtest_2026": {
            "descripcion": "Pronósticos reales del ECMWF ENS, 01/01-26/04/2026, modelo entrenado hasta 2025",
            "plazos": list(range(15)),
            "ens_top1": [round(x / 100, 3) for x in ACIERTO_TOP1],
            "ens_top3": [round(x / 100, 3) for x in ACIERTO_TOP3],
            "perfecto_top1": [0.489, 0.483, 0.483, 0.483, 0.477, 0.477, 0.471, 0.466, 0.471, 0.477, 0.477, 0.477,
                              0.482, 0.476, 0.476],
            "persistencia_top1": [0.432, 0.322, 0.230, 0.207, 0.244, 0.244, 0.195, 0.136, 0.149, 0.174, 0.186,
                                  0.163, 0.106, 0.119, 0.119],
        },
    }
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    RUTA.write_text(json.dumps(salida, ensure_ascii=False, indent=1))
    print(json.dumps(salida["global"]), salida["errores_en_la_misma_familia"], salida["confusiones"][:5])


if __name__ == "__main__":
    main()
