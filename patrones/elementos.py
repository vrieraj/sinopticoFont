"""Hito 4: clasificador por elementos sinópticos (lo que mira el predictor: anticiclones, borrascas, dorsales,
vaguadas, DANAs, y dónde están).

1. Detección en cada mapa a 1°:
   - centros de alta y baja presión: máximos/mínimos locales de la MSLP suavizada (ventana de ±4°) que destacan al
     menos 2 hPa sobre su entorno de ±7° («prominencia»);
   - depresiones aisladas en 500 hPa (DANAs): mínimos locales cerrados del Z500 que destacan ≥ 20 m;
   - dorsales y vaguadas: Z500 menos su media en esa latitud (positivo = dorsal, negativo = vaguada).
2. Tabla de rasgos con sentido, por zonas (Azores, Atlántico norte, Islas Británicas, Vizcaya, Europa central,
   Escandinavia, Península, Mediterráneo occidental, golfo de Cádiz, norte de África): si hay alta o baja, su
   prominencia y su posición; dorsal/vaguada media; DANA cerca. Más el flujo sobre la Península (dirección e
   intensidad del viento geostrófico, del gradiente de presión), la MSLP, el Z500 y la T850 peninsulares.
3. Clasificación con esos rasgos: gradient boosting (no lineal: aprende reglas del tipo «alta en Azores y baja en la
   Península → 5»), logística y el jerárquico de la fase 1; también elementos + PCA.

Validación por años como en el hito 3. Informe: `docs/elementos.md`.

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.elementos import main; main()"
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from scipy import ndimage
from sklearn.decomposition import PCA
from sklearn.ensemble import HistGradientBoostingClassifier

from patrones.era5 import RAIZ
from patrones.familias import jerarquico, logistica, metricas_familia
from patrones.linea_base import CLASES, N_PCA, Datos, Modelo, _columnas, _md, cargar, metricas, por_anos, rasgos

RUTA_INFORME = RAIZ / "docs" / "elementos.md"

# zona: (lat mín, lat máx, lon mín, lon máx)
ZONAS = {
    "azores": (30, 42, -35, -15), "atlantico_norte": (45, 60, -35, -15), "britanicas": (50, 60, -12, 2),
    "vizcaya": (43, 48, -10, 0), "europa_central": (45, 55, 2, 15), "escandinavia": (55, 60, 2, 15),
    "peninsula": (36, 44, -10, 3), "mediterraneo": (36, 44, 3, 12), "cadiz": (30, 38, -15, -5),
    "norte_africa": (25, 33, -10, 10),
}
VENTANA_EXTREMO = 9         # ±4°
VENTANA_ENTORNO = 15        # ±7°
PROMINENCIA_P = 2.0         # hPa
PROMINENCIA_Z = 20.0        # m


def _extremos(campo: np.ndarray, maximo: bool, prominencia: float) -> np.ndarray:
    """(días, lat, lon) → prominencia del extremo en los puntos que lo son (0 en el resto)."""
    suave = ndimage.gaussian_filter(campo, sigma=(0, 1, 1), mode="nearest")
    filtro = ndimage.maximum_filter if maximo else ndimage.minimum_filter
    es = suave == filtro(suave, size=(1, VENTANA_EXTREMO, VENTANA_EXTREMO), mode="nearest")
    prom = suave - ndimage.uniform_filter(suave, size=(1, VENTANA_ENTORNO, VENTANA_ENTORNO), mode="nearest")
    prom = prom if maximo else -prom
    # en la fila o columna del borde no se sabe si es un centro o si el campo sigue subiendo fuera del mapa (hasta el
    # 22/12/2026 se contaban: eran el 45 % de las altas y el 60 % de las bajas y DANAs detectadas)
    es[:, [0, -1], :] = es[:, :, [0, -1]] = False
    return np.where(es & (prom >= prominencia), prom, 0.0)


def _en_zona(lat: np.ndarray, lon: np.ndarray, z: tuple) -> tuple[np.ndarray, np.ndarray]:
    return (lat >= z[0]) & (lat <= z[1]), (lon >= z[2]) & (lon <= z[3])


def _centro_en_zona(prom: np.ndarray, valor: np.ndarray, lat, lon, z) -> dict[str, np.ndarray]:
    """El extremo más prominente de la zona: prominencia (0 si no hay), valor, y posición respecto al centro."""
    mlat, mlon = _en_zona(lat, lon, z)
    p = prom[:, mlat][:, :, mlon].reshape(len(prom), -1)
    v = valor[:, mlat][:, :, mlon].reshape(len(prom), -1)
    la, lo = np.meshgrid(lat[mlat], lon[mlon], indexing="ij")
    k = p.argmax(1)
    hay = p.max(1) > 0
    filas = np.arange(len(p))
    return {"prom": p.max(1), "valor": np.where(hay, v[filas, k], np.nan),
            "dlat": np.where(hay, la.ravel()[k] - (z[0] + z[1]) / 2, np.nan),
            "dlon": np.where(hay, lo.ravel()[k] - (z[2] + z[3]) / 2, np.nan)}


def tabla_elementos(d: Datos) -> pd.DataFrame:
    """Rasgos por día (todo el cubo). NaN = no hay ese elemento (el gradient boosting lo entiende)."""
    lat, lon = d.brutos["lat"].values, d.brutos["lon"].values
    msl, z500, t850 = (d.brutos[v].values.astype("float64") for v in ("msl", "z500", "t850"))
    altas, bajas = _extremos(msl, True, PROMINENCIA_P), _extremos(msl, False, PROMINENCIA_P)
    danas = _extremos(z500, False, PROMINENCIA_Z)
    remolino = z500 - z500.mean(axis=2, keepdims=True)          # dorsal (+) / vaguada (−)
    col = {}
    for nombre, z in ZONAS.items():
        for tipo, prom in (("alta", altas), ("baja", bajas)):
            for k, v in _centro_en_zona(prom, msl, lat, lon, z).items():
                col[f"{tipo}_{nombre}_{k}"] = v
        mlat, mlon = _en_zona(lat, lon, z)
        col[f"dorsal_{nombre}"] = remolino[:, mlat][:, :, mlon].mean((1, 2))
        col[f"msl_{nombre}"] = msl[:, mlat][:, :, mlon].mean((1, 2))
        col[f"dana_{nombre}"] = danas[:, mlat][:, :, mlon].max((1, 2))
    # flujo geostrófico sobre la Península (del gradiente de presión: el viento deja las bajas a la izquierda)
    mlat, mlon = _en_zona(lat, lon, ZONAS["peninsula"])
    p = msl[:, mlat][:, :, mlon]
    dpdy = -np.gradient(p, axis=1).mean((1, 2))                 # lat va de N a S: se cambia el signo
    dpdx = np.gradient(p, axis=2).mean((1, 2)) / np.cos(np.deg2rad(40))
    u, v = -dpdy, dpdx                                         # proporcional al viento geostrófico
    col["flujo_intensidad"] = np.hypot(u, v)
    col["flujo_seno"], col["flujo_coseno"] = v / (np.hypot(u, v) + 1e-9), u / (np.hypot(u, v) + 1e-9)
    col["t850_peninsula"] = t850[:, mlat][:, :, mlon].mean((1, 2))
    col["z500_peninsula"] = z500[:, mlat][:, :, mlon].mean((1, 2))
    col["indice_zonal"] = (z500[:, (lat >= 35) & (lat <= 40)].mean((1, 2)) - z500[:, (lat >= 55) & (lat <= 60)].mean((1, 2)))
    col["n_altas"], col["n_bajas"] = (altas > 0).sum((1, 2)), (bajas > 0).sum((1, 2))
    ang = 2 * np.pi * (pd.DatetimeIndex(d.brutos["fecha"].values).dayofyear.values - 1) / 365.25
    col["dia_seno"], col["dia_coseno"] = np.sin(ang), np.cos(ang)
    return pd.DataFrame(col, index=pd.DatetimeIndex(d.brutos["fecha"].values))


# --- modelos -------------------------------------------------------------------------------------------------------
def nuevo_boosting() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=10,
                                          l2_regularization=1.0, class_weight="balanced", random_state=0)


def boosting(xe, ye, pe, xp):
    m = nuevo_boosting().fit(xe, ye, sample_weight=pe)
    return _columnas(m.classes_, m.predict_proba(xp))


def sin_nan(modelo: Modelo) -> Modelo:
    """Para los modelos lineales: elemento ausente → prominencia 0 y posición 0 (centro de la zona)."""
    return lambda xe, ye, pe, xp: modelo(np.nan_to_num(xe), ye, pe, np.nan_to_num(xp))


def experimentos(d: Datos, tab: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    i = np.searchsorted(d.brutos["fecha"].values, d.fechas)
    xe = tab.values[i]
    todo = rasgos(d, "brutos", ("msl", "z500", "t850"))
    xpca = PCA(N_PCA, svd_solver="randomized", random_state=0).fit(todo).transform(todo)[i]
    ang = tab[["dia_seno", "dia_coseno"]].values[i]
    filas, probs = [], {}
    variantes = [
        ("PCA + jerárquico (referencia fase 1)", np.column_stack([xpca, ang]), jerarquico(0.1, 0.1)),
        ("Elementos + logística C=0.1", xe, sin_nan(logistica(0.1))),
        ("Elementos + jerárquico C=0.1/0.1", xe, sin_nan(jerarquico(0.1, 0.1))),
        ("Elementos + gradient boosting", xe, boosting),
        ("Elementos + PCA + jerárquico", np.column_stack([xe, xpca]), sin_nan(jerarquico(0.1, 0.1))),
        ("Elementos + PCA + gradient boosting", np.column_stack([xe, xpca]), boosting),
    ]
    for nombre, x, m in variantes:
        t = time.time()
        p = por_anos(x, d, m)
        probs[nombre] = p
        filas.append({"variante": nombre, **metricas(p, d.y), **metricas_familia(p, d.y)})
        print(f"{nombre:42} " + " ".join(f"{k} {v:.3f}" for k, v in filas[-1].items() if isinstance(v, float))
              + f" ({time.time() - t:.0f} s)", flush=True)
    return pd.DataFrame(filas), probs


def importancia(d: Datos, tab: pd.DataFrame, n: int = 20) -> pd.DataFrame:
    """Qué rasgos usa más el gradient boosting (permutación sobre un año fuera)."""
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


def informe(d: Datos, tabla: pd.DataFrame, imp: pd.DataFrame, tab: pd.DataFrame) -> str:
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro", "familia_top1"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    return "\n".join([
        "# Hito 4 · Clasificador por elementos sinópticos", "",
        f"Generado por `patrones/elementos.py`. {len(d.y)} días de AEMET, validación por años. {tab.shape[1]} rasgos "
        "por día: centros de alta y baja por zonas (prominencia y posición), dorsal/vaguada, DANAs, flujo "
        "geostrófico y valores peninsulares. Top-1, top-3, F1 macro y familia en %; Brier multiclase.", "",
        _md(t), "", "## Rasgos más usados por el gradient boosting (último año fuera, permutación)", "", _md(imp), "",
    ])


def main() -> None:
    d = cargar()
    t0 = time.time()
    tab = tabla_elementos(d)
    print(f"{tab.shape[1]} rasgos de {tab.shape[0]} días ({time.time() - t0:.0f} s)", flush=True)
    tabla, _ = experimentos(d, tab)
    imp = importancia(d, tab)
    print(imp.to_string(index=False))
    RUTA_INFORME.write_text(informe(d, tabla, imp, tab))
    print(RUTA_INFORME)


if __name__ == "__main__":
    main()
