"""Hito 4: stacking de los dos modelos que miran el mapa de forma distinta.

- **Gradient boosting** sobre elementos + pares + tendencias (la «lista de comprobación» del predictor).
- **CNN** (con canales físicos si existe `modelos/cnn_fisica.pt`; si no, la de 3 canales), ajuste fino con AEMET
  (la «forma de conjunto» del mapa).

Cada uno da 23 probabilidades por día. El *stacking* es un tercer modelo (regresión logística, el «jefe de sala»)
que recibe las 46 (en logaritmo) y aprende cuándo fiarse de cada uno; sus probabilidades salen además calibradas.

Validación honesta, doble por años: para evaluar el año A, el jefe de sala aprende con predicciones que los modelos
base hicieron de cada otro año B sin haberlo visto (entrenados sin A ni B), y nunca ve A. Son 7 + 42 ajustes por
modelo base: cada uno se guarda en `datos/cache/ensemble/` (se puede cortar y retomar).

Informe: `docs/ensemble.md`, con la fiabilidad («cuando dice 70 %, ¿acierta el 70 %?»).

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.ensemble import main; main()"
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from patrones.elementos import boosting
from patrones.era5 import RAIZ
from patrones.familias import metricas_familia
from patrones.linea_base import CLASES, Datos, _columnas, _md, cargar, metricas
from patrones.pares import RUTA_TABLA
from patrones.tendencias import tabla_tendencias

RUTA_INFORME = RAIZ / "docs" / "ensemble.md"
CACHE = RAIZ / "datos" / "cache" / "ensemble"
EPS = 1e-4


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


# --- modelos base --------------------------------------------------------------------------------------------------
def base_boosting(d: Datos):
    tab = pd.read_pickle(RUTA_TABLA)
    tab = tab.loc[:, ~tab.columns.duplicated()]
    tab = pd.concat([tab, tabla_tendencias(tab)], axis=1)
    x = tab.values[np.searchsorted(tab.index.values, d.fechas)]
    return x, boosting


def base_cnn(d: Datos):
    import torch

    from patrones.cnn import RUTA_MODELO, RUTA_MODELO_FISICO, ajuste_fino, imagenes
    fisicos = RUTA_MODELO_FISICO.exists()
    x_img, _ = imagenes(d, fisicos)
    estado = torch.load(RUTA_MODELO_FISICO if fisicos else RUTA_MODELO)["estado"]
    i_etq = np.searchsorted(d.brutos["fecha"].values, d.fechas)
    log(f"CNN {'con canales físicos' if fisicos else 'de 3 canales'}")
    return i_etq[:, None].astype(float), ajuste_fino(x_img, i_etq, estado)


BASES = {"boosting": base_boosting, "cnn": base_cnn}


def predicciones(d: Datos, nombre: str) -> dict[tuple, np.ndarray]:
    """{(A, B): probabilidades de los días del año B con el modelo entrenado sin A ni B}; (A, A) = sin A."""
    anos = d.fechas.astype("datetime64[Y]")
    unicos = [str(a) for a in np.unique(anos)]
    carpeta = CACHE / nombre
    carpeta.mkdir(parents=True, exist_ok=True)
    pendientes = [(a, b) for a in unicos for b in unicos if not (carpeta / f"{a}_{b}.npy").exists()]
    if pendientes:
        x, modelo = BASES[nombre](d)
        for k, (a, b) in enumerate(pendientes):
            t = time.time()
            fuera = (anos == np.datetime64(a)) | (anos == np.datetime64(b))
            prueba = anos == np.datetime64(b)
            p = modelo(x[~fuera], d.y[~fuera], d.peso[~fuera], x[prueba])
            np.save(carpeta / f"{a}_{b}.npy", p)
            log(f"{nombre} sin {a}{'' if a == b else ' ni ' + b} → {b}: {time.time() - t:.0f} s "
                f"({k + 1}/{len(pendientes)})")
    return {(a, b): np.load(carpeta / f"{a}_{b}.npy") for a in unicos for b in unicos}


# --- stacking ------------------------------------------------------------------------------------------------------
def _entrada(ps: list[np.ndarray]) -> np.ndarray:
    return np.column_stack([np.log(np.clip(p, EPS, 1)) for p in ps])


def apilar(d: Datos, preds: dict[str, dict], c: float, equilibrado: bool) -> np.ndarray:
    anos = d.fechas.astype("datetime64[Y]")
    unicos = [str(a) for a in np.unique(anos)]
    out = np.zeros((len(d.y), len(CLASES)))
    for a in unicos:
        otros = [b for b in unicos if b != a]
        xe = np.vstack([_entrada([preds[m][(a, b)] for m in preds]) for b in otros])
        sel = np.concatenate([np.flatnonzero(anos == np.datetime64(b)) for b in otros])
        jefe = LogisticRegression(C=c, max_iter=3000, class_weight="balanced" if equilibrado else None)
        jefe.fit(xe, d.y[sel], sample_weight=d.peso[sel])
        prueba = anos == np.datetime64(a)
        out[prueba] = _columnas(jefe.classes_, jefe.predict_proba(_entrada([preds[m][(a, a)] for m in preds])))
    return out


def exteriores(d: Datos, pred: dict) -> np.ndarray:
    """Las probabilidades de cada año con el modelo entrenado sin ese año (validación por años normal)."""
    anos = d.fechas.astype("datetime64[Y]")
    out = np.zeros((len(d.y), len(CLASES)))
    for a in np.unique(anos):
        out[anos == a] = pred[(str(a), str(a))]
    return out


def fiabilidad(p: np.ndarray, y: np.ndarray, n: int = 10) -> tuple[float, pd.DataFrame]:
    """Error de calibración (ECE) y tabla: por tramos de la confianza del patrón elegido, cuánto acierta."""
    conf, acierto = p.max(1), (p.argmax(1) + 1 == y)
    tramo = np.minimum((conf * n).astype(int), n - 1)
    filas = [{"confianza": f"{k / n:.0%}-{(k + 1) / n:.0%}", "dias": int((tramo == k).sum()),
              "confianza_media": float(conf[tramo == k].mean()), "acierto": float(acierto[tramo == k].mean())}
             for k in range(n) if (tramo == k).any()]
    t = pd.DataFrame(filas)
    ece = float((t["dias"] * (t["confianza_media"] - t["acierto"]).abs()).sum() / len(y))
    return ece, t


def informe(d: Datos, tabla: pd.DataFrame, fiab: pd.DataFrame, mejor: str) -> str:
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro", "familia_top1", "ece"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    f = fiab.copy()
    f["confianza_media"], f["acierto"] = (100 * f["confianza_media"]).round(0), (100 * f["acierto"]).round(0)
    return "\n".join([
        "# Hito 4 · Stacking (gradient boosting + CNN)", "",
        f"Generado por `patrones/ensemble.py`. {len(d.y)} días de AEMET. Validación doble por años: el jefe de sala "
        "(logística sobre el logaritmo de las 46 probabilidades) aprende, para cada año evaluado, con predicciones "
        "de los otros años hechas por modelos que no los habían visto; nunca ve el año evaluado. Top-1, top-3, "
        "F1 macro, familia y ECE (error de calibración: diferencia media entre la confianza y el acierto) en %.", "",
        _md(t), "", f"## Fiabilidad de «{mejor}»", "",
        "Días agrupados por la probabilidad que da al patrón elegido: si está bien calibrado, el acierto se parece a "
        "la confianza.", "", _md(f), "",
    ])


def main() -> None:
    d = cargar()
    preds = {m: predicciones(d, m) for m in BASES}
    filas, probs = [], {}

    def anotar(nombre: str, p: np.ndarray) -> None:
        ece, _ = fiabilidad(p, d.y)
        probs[nombre] = p
        filas.append({"variante": nombre, **metricas(p, d.y), **metricas_familia(p, d.y), "ece": ece})
        log(f"{nombre:45} " + " ".join(f"{k} {v:.3f}" for k, v in filas[-1].items() if isinstance(v, float)))

    for m in preds:
        anotar(f"{m} solo", exteriores(d, preds[m]))
    for c in (0.01, 0.1, 1.0):
        for eq in (False, True):
            anotar(f"stacking C={c}{' equilibrado' if eq else ''}", apilar(d, preds, c, eq))
    tabla = pd.DataFrame(filas)
    apiladas = tabla[tabla["variante"].str.startswith("stacking")]
    mejor = apiladas.sort_values("brier").iloc[0]["variante"]
    _, fiab = fiabilidad(probs[mejor], d.y)
    RUTA_INFORME.write_text(informe(d, tabla, fiab, mejor))
    log(str(RUTA_INFORME))


if __name__ == "__main__":
    main()
