"""Hito 3: líneas base para clasificar cada día en uno de los 23 patrones de Font.

(a) Oria: centroide más cercano, con los 23 días de Font de la NT-27 como centroides (sin entrenar). Variantes:
    campos brutos o anomalías, día de Font a la hora de la figura o a las 12 UTC, MSLP + Z500 (como Oria) o + T850.
(b) Con las etiquetas de AEMET: PCA de los campos (todo ERA5, sin etiquetas) + regresión logística, k vecinos o
    centroides de AEMET (media de los días etiquetados de cada patrón: los «prototipos» del hito 4, en versión lineal).

Validación por años: se deja fuera un año entero cada vez. Las probabilidades de (a) y de los centroides salen de
softmax(−distancia / T), con T ajustada en los años de entrenamiento. Métricas: acierto top-1 y top-3, F1 macro y Brier.

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.linea_base import main; main()"
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd
import xarray as xr
from scipy.spatial.distance import cdist
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler

from patrones.campos import CLIMA, RUTA_ANOMALIAS, RUTA_BRUTOS, RUTA_CLIMA, _dia_del_ano, ejemplos_font
from patrones.catalogo import catalogo
from patrones.era5 import RAIZ

RUTA_ETIQUETAS = RAIZ / "datos" / "etiquetas.csv"
RUTA_INFORME = RAIZ / "docs" / "linea_base.md"
CLASES = np.arange(1, 24)
N_PCA = 25
TEMPERATURAS = np.geomspace(0.01, 100, 81)


# --- datos ---------------------------------------------------------------------------------------------------------
@dataclass
class Datos:
    brutos: xr.Dataset
    anomalias: xr.Dataset
    clima: xr.Dataset
    escala_brutos: dict[str, float]     # desviación típica total (espacio y tiempo, 1991-2020) de cada variable
    fechas: np.ndarray                  # días etiquetados con un patrón 1-23 que están en el cubo
    y: np.ndarray
    peso: np.ndarray


def cargar() -> Datos:
    brutos, anom, clima = (xr.open_dataset(r).load() for r in (RUTA_BRUTOS, RUTA_ANOMALIAS, RUTA_CLIMA))
    ref = brutos.sel(fecha=slice(*CLIMA))
    escala = {v: float(ref[v].std()) for v in brutos.data_vars}
    e = pd.read_csv(RUTA_ETIQUETAS, parse_dates=["fecha"], dtype={"patron": str})
    e = e[e["patron"].str.fullmatch(r"\d+") & e["fecha"].isin(pd.DatetimeIndex(brutos["fecha"].values))]
    return Datos(brutos, anom, clima, escala, e["fecha"].values.astype("datetime64[ns]"),
                 e["patron"].astype(int).values, e["peso"].values)


def _peso_latitud(lat: np.ndarray) -> np.ndarray:
    """√cos(lat): así la distancia al cuadrado pondera cada punto por su área."""
    return np.sqrt(np.cos(np.deg2rad(lat)))[:, None]


def matriz(campos: dict[str, np.ndarray], lat: np.ndarray, escala: dict[str, float]) -> np.ndarray:
    """{variable: (n, lat, lon)} → (n, rasgos): cada variable dividida por su escala y ponderada por el área."""
    w = _peso_latitud(lat)
    return np.concatenate([(campos[v] / escala[v] * w).reshape(len(campos[v]), -1).astype("float32")
                           for v in campos], axis=1)


def font(d: Datos, hora: str, tipo: str, variables: tuple[str, ...]) -> np.ndarray:
    """Los 23 centroides de Font (23, rasgos). hora: 'nt27' (la de la figura) o '12'; tipo: 'brutos' o 'anomalias'.
    Las anomalías de los días a las 00 UTC usan la climatología de las 12 UTC (sesgo diurno pequeño, sobre todo T850)."""
    ej = ejemplos_font("1grado")
    cat = catalogo()
    horas = [cat[n].hora_ejemplo_utc if hora == "nt27" else 12 for n in CLASES]
    campos = {v: np.stack([ej[v].sel(patron=n, hora=h).values for n, h in zip(CLASES, horas)]) for v in variables}
    if tipo == "anomalias":
        dias = _dia_del_ano(xr.DataArray(pd.DatetimeIndex([cat[n].fecha_ejemplo for n in CLASES]), dims="n"))
        campos = {v: (x - d.clima[v].values[dias]) / d.anomalias[v].attrs["desviacion_tipica"]
                  for v, x in campos.items()}
    return matriz(campos, ej["lat"].values, _escala(d, tipo))


def _escala(d: Datos, tipo: str) -> dict[str, float]:
    return d.escala_brutos if tipo == "brutos" else {v: 1.0 for v in d.anomalias.data_vars}


def rasgos(d: Datos, tipo: str, variables: tuple[str, ...], fechas: np.ndarray | None = None) -> np.ndarray:
    ds = d.brutos if tipo == "brutos" else d.anomalias
    if fechas is not None:
        ds = ds.sel(fecha=fechas)
    return matriz({v: ds[v].values for v in variables}, ds["lat"].values, _escala(d, tipo))


# --- probabilidades y métricas -------------------------------------------------------------------------------------
def softmax_distancias(dist: np.ndarray, t: float) -> np.ndarray:
    z = -dist / t
    z -= z.max(axis=1, keepdims=True)
    p = np.exp(z)
    return p / p.sum(axis=1, keepdims=True)


def _log_loss(p: np.ndarray, y: np.ndarray, peso: np.ndarray) -> float:
    return float(-np.average(np.log(np.clip(p[np.arange(len(y)), y - 1], 1e-12, None)), weights=peso))


def ajustar_t(dist: np.ndarray, y: np.ndarray, peso: np.ndarray) -> float:
    """La temperatura que mejor calibra las probabilidades (mínima pérdida logarítmica)."""
    escala = np.median(dist[dist < 1e5])
    return escala * min(TEMPERATURAS, key=lambda t: _log_loss(softmax_distancias(dist, escala * t), y, peso))


def metricas(p: np.ndarray, y: np.ndarray) -> dict[str, float]:
    orden = np.argsort(-p, axis=1)
    pred = CLASES[orden[:, 0]]
    top3 = (CLASES[orden[:, :3]] == y[:, None]).any(axis=1)
    uno = np.zeros_like(p)
    uno[np.arange(len(y)), y - 1] = 1
    return {"top1": float((pred == y).mean()), "top3": float(top3.mean()),
            "f1_macro": float(f1_score(y, pred, labels=np.unique(y), average="macro", zero_division=0)),
            "brier": float(((p - uno) ** 2).sum(axis=1).mean())}


# --- validación por años -------------------------------------------------------------------------------------------
# Un modelo: (X_entrenamiento, y, peso, X_prueba) → probabilidades (n_prueba, 23)
Modelo = Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray], np.ndarray]


def por_anos(X: np.ndarray, d: Datos, modelo: Modelo) -> np.ndarray:
    anos = d.fechas.astype("datetime64[Y]")
    p = np.zeros((len(d.y), len(CLASES)))
    for a in np.unique(anos):
        prueba = anos == a
        p[prueba] = modelo(X[~prueba], d.y[~prueba], d.peso[~prueba], X[prueba])
    return p


def _columnas(clases_modelo: np.ndarray, p: np.ndarray) -> np.ndarray:
    out = np.zeros((len(p), len(CLASES)))
    out[:, clases_modelo - 1] = p
    return out


def centroides_fijos(c: np.ndarray) -> Modelo:
    """Oria: los centroides no se aprenden; con el entrenamiento solo se ajusta T."""
    def modelo(xe, ye, pe, xp):
        de, dp = cdist(xe, c), cdist(xp, c)
        return softmax_distancias(dp, ajustar_t(de, ye, pe))
    return modelo


def centroides_aemet(xe, ye, pe, xp):
    """Media ponderada de los días de cada patrón; un patrón sin días en el entrenamiento no se puede predecir."""
    presentes = np.unique(ye)
    c = np.stack([np.average(xe[ye == k], axis=0, weights=pe[ye == k]) for k in presentes])
    de, dp = cdist(xe, c), cdist(xp, c)
    t = ajustar_t(_columnas(presentes, de) + np.where(np.isin(CLASES, presentes), 0, 1e6), ye, pe)
    return _columnas(presentes, softmax_distancias(dp, t))


def logistica(c: float) -> Modelo:
    def modelo(xe, ye, pe, xp):
        esc = StandardScaler().fit(xe)
        m = LogisticRegression(C=c, class_weight="balanced", max_iter=5000).fit(esc.transform(xe), ye, sample_weight=pe)
        return _columnas(m.classes_, m.predict_proba(esc.transform(xp)))
    return modelo


def vecinos(k: int) -> Modelo:
    def modelo(xe, ye, pe, xp):
        m = KNeighborsClassifier(k, weights="distance").fit(xe, ye)
        return _columnas(m.classes_, m.predict_proba(xp))
    return modelo


# --- experimentos --------------------------------------------------------------------------------------------------
def experimentos(d: Datos) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    filas, probs = [], {}

    def anotar(familia: str, nombre: str, p: np.ndarray) -> None:
        probs[f"{familia} · {nombre}"] = p
        filas.append({"familia": familia, "variante": nombre, **metricas(p, d.y)})
        print(f"{familia:6} {nombre:52} " + " ".join(f"{k} {v:.3f}" for k, v in filas[-1].items()
                                                     if isinstance(v, float)), flush=True)

    # (a) Oria
    for variables in (("msl", "z500"), ("msl", "z500", "t850")):
        for tipo in ("brutos", "anomalias"):
            X = rasgos(d, tipo, variables, d.fechas)
            for hora in ("nt27", "12"):
                nombre = f"{'+'.join(variables)}, {tipo}, Font a las {'hora NT-27' if hora == 'nt27' else '12 UTC'}"
                anotar("(a)", nombre, por_anos(X, d, centroides_fijos(font(d, hora, tipo, variables))))

    # (b) PCA (ajustada con todos los días de ERA5, sin etiquetas) + modelos con las etiquetas de AEMET
    variables = ("msl", "z500", "t850")
    i = np.searchsorted(d.brutos["fecha"].values, d.fechas)
    for tipo in ("anomalias", "brutos"):
        todo = rasgos(d, tipo, variables)
        pca = PCA(N_PCA, svd_solver="randomized", random_state=0).fit(todo)
        X = pca.transform(todo[i])
        expl = pca.explained_variance_ratio_.sum()
        anotar("(b)", f"PCA {N_PCA} ({tipo}, {expl:.0%} var.) + centroides AEMET", por_anos(X, d, centroides_aemet))
        for c in (0.01, 0.1, 1.0):
            anotar("(b)", f"PCA {N_PCA} ({tipo}) + logística C={c}", por_anos(X, d, logistica(c)))
        for k in (5, 15, 30):
            anotar("(b)", f"PCA {N_PCA} ({tipo}) + {k} vecinos", por_anos(X, d, vecinos(k)))
    return pd.DataFrame(filas), probs


def confusiones(p: np.ndarray, y: np.ndarray, n: int = 8) -> pd.DataFrame:
    pred = CLASES[p.argmax(axis=1)]
    malos = pd.DataFrame({"aemet": y, "modelo": pred})[pred != y]
    return malos.value_counts().head(n).rename("días").reset_index()


def por_clase(p: np.ndarray, y: np.ndarray) -> pd.DataFrame:
    pred = CLASES[p.argmax(axis=1)]
    nombres = {n: q.nombre for n, q in catalogo().items()}
    return pd.DataFrame([{"patron": k, "nombre": nombres[k], "dias": int((y == k).sum()),
                          "acierto": float((pred[y == k] == k).mean())} for k in np.unique(y)])


def _md(df: pd.DataFrame) -> str:
    filas = [list(map(str, df.columns))] + [[str(x) for x in r] for r in df.itertuples(index=False)]
    return "\n".join("| " + " | ".join(f) + " |" for f in [filas[0], ["---"] * len(df.columns)] + filas[1:])


def informe(d: Datos, tabla: pd.DataFrame, probs: dict[str, np.ndarray]) -> str:
    anos = pd.Series(d.fechas.astype("datetime64[Y]").astype(int) + 1970).value_counts().sort_index()
    mejor_a = tabla[tabla.familia == "(a)"].sort_values("top1").iloc[-1]
    mejor_b = tabla[tabla.familia == "(b)"].sort_values("top1").iloc[-1]
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    pa, pb = (probs[f"{m.familia} · {m.variante}"] for m in (mejor_a, mejor_b))
    clases = por_clase(pa, d.y).merge(por_clase(pb, d.y)[["patron", "acierto"]], on="patron", suffixes=("_a", "_b"))
    clases[["acierto_a", "acierto_b"]] = (100 * clases[["acierto_a", "acierto_b"]]).round(0).astype(int)
    return "\n".join([
        "# Hito 3 · Líneas base", "",
        f"Generado por `patrones/linea_base.py`. {len(d.y)} días etiquetados por AEMET con un patrón 1-23 dentro del "
        f"cubo ERA5 ({', '.join(f'{a}: {n}' for a, n in anos.items())}). Validación por años: cada año se predice "
        "con un modelo entrenado en los demás. Top-1/top-3 y F1 macro en %; Brier multiclase (0 = perfecto, "
        "2 = peor).", "",
        "- **(a) Oria**: centroide más cercano a los 23 días de Font (NT-27). Solo se ajusta la temperatura T.",
        f"- **(b)**: PCA ({N_PCA} componentes, ajustada con los {d.brutos.sizes['fecha']} días de ERA5) + modelos "
        "entrenados con las etiquetas de AEMET. La C de la logística y la k de los vecinos se eligen aquí mirando "
        "la propia validación: la mejor cifra de (b) es algo optimista.", "",
        _md(t), "",
        f"Mejor (a): {mejor_a.variante} · mejor (b): {mejor_b.variante}.", "",
        "## Acierto por patrón (mejor (a) y mejor (b), %)", "", _md(clases), "",
        "## Confusiones más frecuentes del mejor (b)", "", _md(confusiones(pb, d.y)), "",
    ])


def main() -> None:
    d = cargar()
    tabla, probs = experimentos(d)
    RUTA_INFORME.parent.mkdir(parents=True, exist_ok=True)
    RUTA_INFORME.write_text(informe(d, tabla, probs))
    print(RUTA_INFORME)


if __name__ == "__main__":
    main()
