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

RUTA = RAIZ / "datos" / "modelo" / "evaluacion.json"


def main() -> None:
    d = cargar()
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
            "descripcion": "Pronósticos reales del ECMWF ENS, 01/01-19/04/2026, modelo entrenado hasta 2025",
            "plazos": list(range(15)),
            "ens_top1": [0.420, 0.471, 0.442, 0.424, 0.440, 0.482, 0.422, 0.410, 0.341, 0.358, 0.296, 0.333,
                         0.312, 0.278, 0.304],
            "ens_top3": [0.807, 0.805, 0.791, 0.776, 0.750, 0.759, 0.699, 0.687, 0.671, 0.679, 0.605, 0.580,
                         0.588, 0.570, 0.481],
            "perfecto_top1": [0.455, 0.448, 0.442, 0.447, 0.440, 0.446, 0.446, 0.446, 0.451, 0.457, 0.457, 0.457,
                              0.462, 0.456, 0.456],
            "persistencia_top1": [0.386, 0.253, 0.221, 0.188, 0.202, 0.229, 0.181, 0.145, 0.110, 0.123, 0.123,
                                  0.148, 0.138, 0.089, 0.051],
        },
    }
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    RUTA.write_text(json.dumps(salida, ensure_ascii=False, indent=1))
    print(json.dumps(salida["global"]), salida["errores_en_la_misma_familia"], salida["confusiones"][:5])


if __name__ == "__main__":
    main()
