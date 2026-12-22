"""Hito 4: rasgos de pares entre elementos (un «grafo aplanado»).

El clasificador por elementos (`patrones/elementos.py`) ve cada zona por separado: «hay alta en Azores», «hay baja
en Cádiz». Font describe relaciones: alta *al norte* de una baja, gradiente *entre* dos centros, flujo resultante.
Un árbol de decisión no calcula bien diferencias ni ángulos entre columnas, así que se los damos hechos:

- diferencias de MSLP y de dorsal/vaguada entre cada par de zonas (el gradiente a gran escala entre ellas);
- Z500 medio por zona (con la MSLP: baja fría —también en altura— frente a baja térmica —solo en superficie—);
- la alta y la baja principales del dominio y su relación: vector de una a otra, distancia, rumbo, diferencia de
  presión y gradiente;
- la alta, la baja y la DANA más cercanas a la Península: distancia, rumbo (hacia dónde están), valor, prominencia;
- el flujo en 500 hPa (viento geostrófico del gradiente del Z500) sobre la Península y el golfo de Cádiz.

Si estos rasgos suben el acierto, un grafo de verdad (elementos = nodos, relaciones = aristas) tiene sentido; si no,
no hace falta. Validación por años. Informe: `docs/pares.md`.

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.pares import main; main()"
"""
from __future__ import annotations

import itertools
import time

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

from patrones.elementos import (PROMINENCIA_P, PROMINENCIA_Z, ZONAS, _en_zona, _extremos, boosting, sin_nan,
                                tabla_elementos)
from patrones.era5 import RAIZ
from patrones.familias import logistica, metricas_familia
from patrones.linea_base import N_PCA, Datos, _md, cargar, metricas, por_anos, rasgos

RUTA_INFORME = RAIZ / "docs" / "pares.md"
RUTA_TABLA = RAIZ / "datos" / "cache" / "elementos_pares.pkl"   # para la prueba con el LLM (fuera de git)
CENTRO_PENINSULA = (40.0, -4.0)
KM_GRADO = 111.0


def _vector(lat0, lon0, lat1, lon1) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Distancia (km) y rumbo (seno, coseno; x = este, y = norte) de (lat0, lon0) a (lat1, lon1)."""
    dy = (lat1 - lat0) * KM_GRADO
    dx = (lon1 - lon0) * KM_GRADO * np.cos(np.deg2rad((lat0 + lat1) / 2))
    dist = np.hypot(dx, dy)
    return dist, dy / (dist + 1e-9), dx / (dist + 1e-9)


def _lista(prom: np.ndarray, valor: np.ndarray, lat, lon) -> pd.DataFrame:
    """Todos los extremos de todos los días: día, lat, lon, prominencia, valor."""
    t, i, j = np.nonzero(prom)
    return pd.DataFrame({"dia": t, "lat": lat[i], "lon": lon[j], "prom": prom[t, i, j], "valor": valor[t, i, j]})


def _por_dia(lista: pd.DataFrame, n: int, criterio: str, menor: bool) -> pd.DataFrame:
    """Un extremo por día (el de menor o mayor `criterio`); días sin ninguno → NaN."""
    # empates (dos centros a la misma distancia): el más prominente, luego el más al norte y al oeste; sin esto el
    # resultado dependía de cuántos días se procesaran a la vez
    otros = [c for c in ("prom", "lat", "lon") if c != criterio]
    clave = lista.assign(**{criterio: lista[criterio].round(6)})
    orden = clave.sort_values([criterio, *otros], ascending=[menor, *(c == "lon" for c in otros)], kind="stable")
    orden = lista.loc[orden.index].drop_duplicates("dia")
    return orden.set_index("dia").reindex(range(n))


def tabla_pares(d: Datos) -> pd.DataFrame:
    lat, lon = d.brutos["lat"].values, d.brutos["lon"].values
    msl, z500 = (d.brutos[v].values.astype("float64") for v in ("msl", "z500"))
    n = len(msl)
    col = {}
    medias = {}
    remolino = z500 - z500.mean(axis=2, keepdims=True)
    for nombre, z in ZONAS.items():
        mlat, mlon = _en_zona(lat, lon, z)
        medias[nombre] = (msl[:, mlat][:, :, mlon].mean((1, 2)), remolino[:, mlat][:, :, mlon].mean((1, 2)))
        if nombre != "peninsula":                               # ese ya está en elementos.py
            col[f"z500_{nombre}"] = z500[:, mlat][:, :, mlon].mean((1, 2))
    del remolino
    for a, b in itertools.combinations(ZONAS, 2):
        col[f"dmsl_{a}__{b}"] = medias[a][0] - medias[b][0]
        col[f"ddorsal_{a}__{b}"] = medias[a][1] - medias[b][1]

    altas = _lista(_extremos(msl, True, PROMINENCIA_P), msl, lat, lon)
    bajas = _lista(_extremos(msl, False, PROMINENCIA_P), msl, lat, lon)
    danas = _lista(_extremos(z500, False, PROMINENCIA_Z), z500, lat, lon)

    # alta y baja principales (las más prominentes del dominio) y su relación
    ha, hb = _por_dia(altas, n, "prom", False), _por_dia(bajas, n, "prom", False)
    for pref, h in (("alta_principal", ha), ("baja_principal", hb)):
        for k in ("lat", "lon", "prom", "valor"):
            col[f"{pref}_{k}"] = h[k].values
    dist, s, c = _vector(ha["lat"].values, ha["lon"].values, hb["lat"].values, hb["lon"].values)
    col["alta_a_baja_dist"], col["alta_a_baja_seno"], col["alta_a_baja_coseno"] = dist, s, c
    col["alta_a_baja_dp"] = ha["valor"].values - hb["valor"].values
    col["alta_a_baja_gradiente"] = col["alta_a_baja_dp"] / (dist / 1000 + 0.1)   # hPa por 1000 km

    # los elementos más cercanos a la Península (hacia dónde están: «altas al norte», «baja al suroeste»…)
    for pref, lista in (("alta_cercana", altas), ("baja_cercana", bajas), ("dana_cercana", danas)):
        lista = lista.copy()
        lista["dist"], lista["seno"], lista["coseno"] = _vector(*CENTRO_PENINSULA, lista["lat"].values,
                                                                lista["lon"].values)
        h = _por_dia(lista, n, "dist", True)
        for k in ("dist", "seno", "coseno", "prom", "valor"):
            col[f"{pref}_{k}"] = h[k].values

    # flujo en 500 hPa (geostrófico: el viento deja las bajas alturas a la izquierda)
    for nombre in ("peninsula", "cadiz"):
        mlat, mlon = _en_zona(lat, lon, ZONAS[nombre])
        p = z500[:, mlat][:, :, mlon]
        dzdy = -np.gradient(p, axis=1).mean((1, 2))
        dzdx = np.gradient(p, axis=2).mean((1, 2)) / np.cos(np.deg2rad(np.mean(ZONAS[nombre][:2])))
        u, v = -dzdy, dzdx
        col[f"flujo500_{nombre}_intensidad"] = np.hypot(u, v)
        col[f"flujo500_{nombre}_seno"] = v / (np.hypot(u, v) + 1e-9)
        col[f"flujo500_{nombre}_coseno"] = u / (np.hypot(u, v) + 1e-9)
    return pd.DataFrame(col, index=pd.DatetimeIndex(d.brutos["fecha"].values))


def experimentos(d: Datos, elem: pd.DataFrame, pares: pd.DataFrame) -> pd.DataFrame:
    i = np.searchsorted(d.brutos["fecha"].values, d.fechas)
    xe, xp = elem.values[i], pares.values[i]
    todo = rasgos(d, "brutos", ("msl", "z500", "t850"))
    xpca = PCA(N_PCA, svd_solver="randomized", random_state=0).fit(todo).transform(todo)[i]
    del todo
    variantes = [
        ("Elementos + logística (referencia)", xe, sin_nan(logistica(0.1))),
        ("Elementos + PCA + gradient boosting (referencia)", np.column_stack([xe, xpca]), boosting),
        ("Elementos + pares + logística", np.column_stack([xe, xp]), sin_nan(logistica(0.1))),
        ("Elementos + pares + gradient boosting", np.column_stack([xe, xp]), boosting),
        ("Elementos + pares + PCA + gradient boosting", np.column_stack([xe, xp, xpca]), boosting),
    ]
    filas = []
    for nombre, x, m in variantes:
        t = time.time()
        p = por_anos(x, d, m)
        filas.append({"variante": nombre, **metricas(p, d.y), **metricas_familia(p, d.y)})
        print(f"{nombre:50} " + " ".join(f"{k} {v:.3f}" for k, v in filas[-1].items() if isinstance(v, float))
              + f" ({time.time() - t:.0f} s)", flush=True)
    return pd.DataFrame(filas)


def importancia(d: Datos, tab: pd.DataFrame, n: int = 25) -> pd.DataFrame:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.inspection import permutation_importance
    i = np.searchsorted(d.brutos["fecha"].values, d.fechas)
    x, anos = tab.values[i], d.fechas.astype("datetime64[Y]")
    prueba = anos == anos.max()
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=10,
                                       l2_regularization=1.0, class_weight="balanced", random_state=0)
    m.fit(x[~prueba], d.y[~prueba], sample_weight=d.peso[~prueba])
    r = permutation_importance(m, x[prueba], d.y[prueba], n_repeats=5, random_state=0)
    return (pd.DataFrame({"rasgo": tab.columns, "importancia": r.importances_mean.round(4)})
            .sort_values("importancia", ascending=False).head(n))


def informe(d: Datos, tabla: pd.DataFrame, imp: pd.DataFrame, n_pares: int) -> str:
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro", "familia_top1"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    return "\n".join([
        "# Hito 4 · Rasgos de pares entre elementos («grafo aplanado»)", "",
        f"Generado por `patrones/pares.py`. {len(d.y)} días de AEMET, validación por años. A los 120 rasgos de "
        f"`elementos.py` se añaden {n_pares} de relación: diferencias de MSLP y dorsal entre zonas, Z500 por zona, "
        "alta y baja principales y su vector, elementos más cercanos a la Península (distancia y rumbo) y flujo en "
        "500 hPa. Top-1, top-3, F1 macro y familia en %; Brier multiclase.", "",
        _md(t), "", "## Rasgos más usados (elementos + pares, gradient boosting, último año fuera, permutación)", "",
        _md(imp), "",
    ])


def main() -> None:
    d = cargar()
    t0 = time.time()
    elem = tabla_elementos(d)
    pares = tabla_pares(d)
    print(f"{elem.shape[1]} + {pares.shape[1]} rasgos ({time.time() - t0:.0f} s)", flush=True)
    RUTA_TABLA.parent.mkdir(parents=True, exist_ok=True)
    pd.concat([elem, pares], axis=1).to_pickle(RUTA_TABLA)
    tabla = experimentos(d, elem, pares)
    imp = importancia(d, pd.concat([elem, pares], axis=1))
    print(imp.to_string(index=False))
    RUTA_INFORME.write_text(informe(d, tabla, imp, pares.shape[1]))
    print(RUTA_INFORME)


if __name__ == "__main__":
    main()
