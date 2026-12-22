"""Hito 4: tendencias de los elementos (hacia dónde va el mapa).

Los elementos y los pares (`elementos.py`, `pares.py`) describen el mapa de un instante. Aquí se añade su evolución:
el rasgo de hoy menos el de ayer y menos el de anteayer (presión en cada zona, dorsal/vaguada, Z500, flujo, posición
y valor de la alta y la baja principales, distancia de la alta, la baja y la DANA más cercanas a la Península…).
Una alta que se retira y otra que avanza dan mapas parecidos el mismo día, pero tendencias opuestas.

Solo días anteriores: en el pronóstico, el «mañana» es menos fiable. Seguir centros concretos de un día al otro
(velocidad, profundización) queda para después, si esto aporta. Validación por años. Informe: `docs/tendencias.md`.

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.tendencias import main; main()"
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from patrones.elementos import ZONAS, boosting, sin_nan
from patrones.era5 import RAIZ
from patrones.familias import logistica, metricas_familia
from patrones.linea_base import Datos, _md, cargar, metricas, por_anos
from patrones.pares import RUTA_TABLA, importancia

RUTA_INFORME = RAIZ / "docs" / "tendencias.md"
RETARDOS = (1, 2)


def columnas_tendencia(tab: pd.DataFrame) -> list[str]:
    zonas = [f"{p}_{z}" for z in ZONAS for p in ("msl", "dorsal", "z500")]
    centros = [f"{t}_{z}_prom" for z in ZONAS for t in ("alta", "baja")]
    otras = ["flujo_intensidad", "flujo_seno", "flujo_coseno", "t850_peninsula", "indice_zonal",
             "alta_principal_lat", "alta_principal_lon", "alta_principal_valor",
             "baja_principal_lat", "baja_principal_lon", "baja_principal_valor", "alta_a_baja_dp", "alta_a_baja_dist",
             "alta_cercana_dist", "alta_cercana_valor", "baja_cercana_dist", "baja_cercana_valor",
             "dana_cercana_dist", "dana_cercana_prom"]
    otras += [f"flujo500_{z}_{k}" for z in ("peninsula", "cadiz") for k in ("intensidad", "seno", "coseno")]
    return [c for c in zonas + centros + otras if c in tab.columns]


def tabla_tendencias(tab: pd.DataFrame) -> pd.DataFrame:
    """Diferencias con 1 y 2 días antes (el cubo es diario y continuo)."""
    assert (np.diff(tab.index.values).astype("timedelta64[D]") == np.timedelta64(1, "D")).all()
    base = tab[columnas_tendencia(tab)]
    return pd.concat([(base - base.shift(k)).add_prefix(f"d{k}_") for k in RETARDOS], axis=1)


def tabla_guardada() -> pd.DataFrame:
    """Elementos + pares (la tabla de `pares.py`) + tendencias, para todo el cubo: la entrada del boosting."""
    tab = pd.read_pickle(RUTA_TABLA)
    tab = tab.loc[:, ~tab.columns.duplicated()]
    return pd.concat([tab, tabla_tendencias(tab)], axis=1)


def experimentos(d: Datos, tab: pd.DataFrame, tend: pd.DataFrame) -> pd.DataFrame:
    i = np.searchsorted(tab.index.values, d.fechas)
    x, xt = tab.values[i], tend.values[i]
    variantes = [
        ("Elementos + pares + logística (referencia)", x, sin_nan(logistica(0.1))),
        ("Elementos + pares + tendencias + logística", np.column_stack([x, xt]), sin_nan(logistica(0.1))),
        ("Elementos + pares + tendencias + gradient boosting", np.column_stack([x, xt]), boosting),
    ]
    filas = []
    for nombre, xx, m in variantes:
        t = time.time()
        p = por_anos(xx, d, m)
        filas.append({"variante": nombre, **metricas(p, d.y), **metricas_familia(p, d.y)})
        print(f"{nombre:52} " + " ".join(f"{k} {v:.3f}" for k, v in filas[-1].items() if isinstance(v, float))
              + f" ({time.time() - t:.0f} s)", flush=True)
    return pd.DataFrame(filas)


def informe(d: Datos, tabla: pd.DataFrame, imp: pd.DataFrame, n_tend: int) -> str:
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro", "familia_top1"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    return "\n".join([
        "# Hito 4 · Tendencias de los elementos", "",
        f"Generado por `patrones/tendencias.py`. {len(d.y)} días de AEMET, validación por años. A los rasgos de "
        f"elementos y pares se añaden {n_tend} de tendencia (hoy menos ayer y menos anteayer). Referencia sin "
        "tendencias con gradient boosting: `docs/pares.md` (mismo código y semilla). Top-1, top-3, F1 macro y "
        "familia en %; Brier multiclase.", "",
        _md(t), "", "## Rasgos más usados (con tendencias, gradient boosting, último año fuera, permutación)", "",
        _md(imp), "",
    ])


def main() -> None:
    d = cargar()
    tab = pd.read_pickle(RUTA_TABLA)
    tab = tab.loc[:, ~tab.columns.duplicated()]
    tend = tabla_tendencias(tab)
    print(f"{tab.shape[1]} + {tend.shape[1]} rasgos", flush=True)
    tabla = experimentos(d, tab, tend)
    imp = importancia(d, pd.concat([tab, tend], axis=1))
    print(imp.to_string(index=False))
    RUTA_INFORME.write_text(informe(d, tabla, imp, tend.shape[1]))
    print(RUTA_INFORME)


if __name__ == "__main__":
    main()
