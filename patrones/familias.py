"""Hito 4, fase 1: clasificación en dos niveles (familia → patrón) y estación.

- Familias: `config/familias.yaml`. P(patrón) = P(familia) × P(patrón | familia); un clasificador de familias y un
  especialista por familia que solo distingue sus 3-6 patrones.
- Estación: día juliano como seno y coseno (el 31/12 queda junto al 1/1). Dos usos: como rasgo de entrada, o como
  prior estacional (frecuencia de cada patrón en esa época del año en los años de entrenamiento, ventana de ±30 días)
  que multiplica las probabilidades del modelo.

Rasgos: PCA de 25 componentes de los campos brutos (MSLP, Z500, T850), la mejor entrada del hito 3. Validación por
años, como en `linea_base.py`. Informe: `docs/familias.md`.

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.familias import main; main()"
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import yaml
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from patrones.era5 import RAIZ
from patrones.linea_base import (CLASES, N_PCA, Datos, Modelo, _columnas, _md, cargar, centroides_aemet, metricas,
                                 por_anos, rasgos)

RUTA_FAMILIAS = RAIZ / "config" / "familias.yaml"
RUTA_INFORME = RAIZ / "docs" / "familias.md"
VENTANA_PRIOR = 30          # días a cada lado
SUAVIZADO_PRIOR = 1.0       # días «ficticios» por patrón (Laplace): ningún patrón queda con probabilidad 0


def familias() -> dict[str, dict]:
    return yaml.safe_load(RUTA_FAMILIAS.read_text())["familias"]


def familia_de() -> np.ndarray:
    """Índice de familia (0…) de cada patrón 1-23."""
    f = np.full(len(CLASES), -1)
    for i, fam in enumerate(familias().values()):
        f[np.asarray(fam["patrones"]) - 1] = i
    assert (f >= 0).all() and sum(len(x["patrones"]) for x in familias().values()) == len(CLASES)
    return f


# --- rasgos --------------------------------------------------------------------------------------------------------
def rasgos_pca(d: Datos) -> np.ndarray:
    """(días etiquetados, 25 componentes + seno y coseno del día del año). La PCA se ajusta con todo ERA5."""
    todo = rasgos(d, "brutos", ("msl", "z500", "t850"))
    z = PCA(N_PCA, svd_solver="randomized", random_state=0).fit(todo).transform(todo)
    i = np.searchsorted(d.brutos["fecha"].values, d.fechas)
    ang = 2 * np.pi * (pd.DatetimeIndex(d.fechas).dayofyear.values - 1) / 365.25
    return np.column_stack([z[i], np.sin(ang), np.cos(ang)])


def _angulo(x: np.ndarray) -> np.ndarray:
    return np.arctan2(x[:, -2], x[:, -1])


def sin_estacion(modelo: Modelo) -> Modelo:
    return lambda xe, ye, pe, xp: modelo(xe[:, :-2], ye, pe, xp[:, :-2])


# --- modelos -------------------------------------------------------------------------------------------------------
def _logistica(xe, ye, pe, c: float):
    esc = StandardScaler().fit(xe)
    m = LogisticRegression(C=c, class_weight="balanced", max_iter=2000).fit(esc.transform(xe), ye, sample_weight=pe)
    return lambda x: (m.classes_, m.predict_proba(esc.transform(x)))


def logistica(c: float) -> Modelo:
    def modelo(xe, ye, pe, xp):
        clases, p = _logistica(xe, ye, pe, c)(xp)
        return _columnas(clases, p)
    return modelo


def jerarquico(c_familia: float, c_patron: float) -> Modelo:
    """P(patrón) = P(familia) × P(patrón | familia). Familia con un solo patrón en el entrenamiento: P = 1 dentro."""
    fam = familia_de()

    def modelo(xe, ye, pe, xp):
        fe = fam[ye - 1]
        clases_f, pf = _logistica(xe, fe, pe, c_familia)(xp)
        out = np.zeros((len(xp), len(CLASES)))
        for j, f in enumerate(clases_f):
            dentro = fe == f
            presentes = np.unique(ye[dentro])
            if len(presentes) == 1:
                out[:, presentes[0] - 1] = pf[:, j]
                continue
            clases_p, pp = _logistica(xe[dentro], ye[dentro], pe[dentro], c_patron)(xp)
            out[:, clases_p - 1] += pf[:, [j]] * pp
        return out
    return modelo


def con_prior(modelo: Modelo, fuerza: float = 1.0) -> Modelo:
    """Multiplica por la frecuencia de cada patrón en ±VENTANA_PRIOR días del año (años de entrenamiento),
    dividida por su frecuencia anual (el modelo ya lleva la frecuencia global), elevada a `fuerza`."""
    def nuevo(xe, ye, pe, xp):
        p = modelo(xe, ye, pe, xp)
        ae, ap = _angulo(xe), _angulo(xp)
        cerca = np.abs(np.angle(np.exp(1j * (ap[:, None] - ae[None])))) <= 2 * np.pi * VENTANA_PRIOR / 365.25
        uno = (ye[:, None] == CLASES).astype(float) * pe[:, None]
        local = (cerca.astype(float) @ uno + SUAVIZADO_PRIOR) / (cerca.astype(float) @ pe[:, None] + 23 * SUAVIZADO_PRIOR)
        glob = (uno.sum(0) + SUAVIZADO_PRIOR) / (pe.sum() + 23 * SUAVIZADO_PRIOR)
        q = p * (local / glob) ** fuerza
        return q / q.sum(axis=1, keepdims=True)
    return nuevo


# --- experimentos --------------------------------------------------------------------------------------------------
def metricas_familia(p: np.ndarray, y: np.ndarray) -> dict[str, float]:
    fam = familia_de()
    pf = np.zeros((len(p), fam.max() + 1))
    np.add.at(pf.T, fam, p.T)
    return {"familia_top1": float((pf.argmax(1) == fam[y - 1]).mean())}


def experimentos(d: Datos, X: np.ndarray) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    filas, probs = [], {}
    variantes: list[tuple[str, Modelo]] = [
        ("Plano · centroides AEMET (ref. hito 3)", sin_estacion(centroides_aemet)),
        ("Plano · logística C=0.1 (ref. hito 3)", sin_estacion(logistica(0.1))),
        ("Plano · logística C=0.1 + seno/coseno", logistica(0.1)),
        ("Plano · centroides AEMET + prior estacional", con_prior(sin_estacion(centroides_aemet))),
        ("Plano · logística C=0.1 + prior estacional", con_prior(sin_estacion(logistica(0.1)))),
    ]
    for cf, cp in ((0.1, 0.1), (0.1, 1.0), (1.0, 1.0)):
        variantes += [(f"Jerárquico C={cf}/{cp}", sin_estacion(jerarquico(cf, cp))),
                      (f"Jerárquico C={cf}/{cp} + seno/coseno", jerarquico(cf, cp)),
                      (f"Jerárquico C={cf}/{cp} + prior estacional", con_prior(sin_estacion(jerarquico(cf, cp))))]
    variantes += [(f"Jerárquico C=0.1/1.0 + seno/coseno + prior ×{f}", con_prior(jerarquico(0.1, 1.0), f))
                  for f in (0.5, 1.0)]
    for nombre, modelo in variantes:
        t = time.time()
        p = por_anos(X, d, modelo)
        probs[nombre] = p
        filas.append({"variante": nombre, **metricas(p, d.y), **metricas_familia(p, d.y)})
        print(f"{nombre:52} " + " ".join(f"{k} {v:.3f}" for k, v in filas[-1].items() if isinstance(v, float))
              + f"  ({time.time() - t:.0f} s)", flush=True)
    return pd.DataFrame(filas), probs


def informe(d: Datos, tabla: pd.DataFrame) -> str:
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro", "familia_top1"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    fams = "\n".join(f"- **{k} · {f['nombre']}**: {', '.join(map(str, f['patrones']))}" for k, f in familias().items())
    return "\n".join([
        "# Hito 4 · Fase 1: familias y estación", "",
        f"Generado por `patrones/familias.py`. {len(d.y)} días de AEMET, validación por años. Rasgos: PCA de "
        f"{N_PCA} componentes de los campos brutos (MSLP, Z500, T850). Top-1, top-3, F1 macro y acierto de familia "
        "en %; Brier multiclase. Las C se eligen mirando la propia validación (algo optimista).", "",
        "Familias (`config/familias.yaml`):", "", fams, "", _md(t), "",
    ])


def main() -> None:
    d = cargar()
    X = rasgos_pca(d)
    tabla, _ = experimentos(d, X)
    RUTA_INFORME.write_text(informe(d, tabla))
    print(RUTA_INFORME)


if __name__ == "__main__":
    main()
