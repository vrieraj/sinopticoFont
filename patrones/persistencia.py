"""Hito 4, fase 3: persistencia con un modelo oculto de Markov (HMM) sobre las probabilidades diarias.

Cada día el clasificador (el jerárquico de la fase 1) da P(patrón | mapa del día). Al entrenarse con clases
equilibradas, esas probabilidades hacen de «verosimilitud» de cada patrón. El HMM las combina con la matriz de
transiciones contada en las etiquetas de AEMET (de un día al siguiente) y, con el algoritmo de avance-retroceso,
da para cada día la probabilidad de cada patrón vista la secuencia entera (días anteriores y siguientes).

- α (alfa) templa la confianza del clasificador: emisión = P^α. Con α pequeño pesa más la persistencia.
- ε mezcla la matriz con una uniforme: ningún cambio queda prohibido.

El año de validación se recorre entero, día a día (el cubo ERA5 es continuo); solo se puntúan los días con
etiqueta. Informe: `docs/persistencia.md`.

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.persistencia import main; main()"
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

from patrones.era5 import RAIZ
from patrones.familias import jerarquico, metricas_familia
from patrones.linea_base import CLASES, N_PCA, Datos, _md, cargar, metricas, rasgos

RUTA_INFORME = RAIZ / "docs" / "persistencia.md"
SUAVIZADO = 0.5     # recuentos ficticios por casilla de la matriz de transiciones (Laplace)


def rasgos_todos(d: Datos) -> np.ndarray:
    """(todos los días del cubo, 25 componentes + seno y coseno del día del año)."""
    todo = rasgos(d, "brutos", ("msl", "z500", "t850"))
    z = PCA(N_PCA, svd_solver="randomized", random_state=0).fit(todo).transform(todo)
    ang = 2 * np.pi * (pd.DatetimeIndex(d.brutos["fecha"].values).dayofyear.values - 1) / 365.25
    return np.column_stack([z, np.sin(ang), np.cos(ang)])


def transiciones(fechas: np.ndarray, y: np.ndarray, peso: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Matriz A[i, j] = P(mañana j | hoy i) con los pares de días seguidos etiquetados, y la frecuencia inicial."""
    n = len(CLASES)
    cuenta = np.full((n, n), SUAVIZADO)
    seguidos = np.diff(fechas).astype("timedelta64[D]") == np.timedelta64(1, "D")
    np.add.at(cuenta, (y[:-1][seguidos] - 1, y[1:][seguidos] - 1), np.minimum(peso[:-1], peso[1:])[seguidos])
    inicial = np.bincount(y - 1, weights=peso, minlength=n) + SUAVIZADO
    return cuenta / cuenta.sum(1, keepdims=True), inicial / inicial.sum()


def avance_retroceso(emision: np.ndarray, a: np.ndarray, inicial: np.ndarray) -> np.ndarray:
    """Probabilidad de cada estado en cada día dada la secuencia completa (normalizando paso a paso)."""
    t, n = emision.shape
    alfa, beta = np.zeros((t, n)), np.ones((t, n))
    alfa[0] = inicial * emision[0]
    alfa[0] /= alfa[0].sum()
    for k in range(1, t):
        alfa[k] = (alfa[k - 1] @ a) * emision[k]
        alfa[k] /= alfa[k].sum()
    for k in range(t - 2, -1, -1):
        beta[k] = a @ (emision[k + 1] * beta[k + 1])
        beta[k] /= beta[k].sum()
    post = alfa * beta
    return post / post.sum(1, keepdims=True)


def viterbi(emision: np.ndarray, a: np.ndarray, inicial: np.ndarray) -> np.ndarray:
    """La secuencia de patrones (1-23) más verosímil."""
    t, n = emision.shape
    la, le = np.log(a), np.log(np.clip(emision, 1e-300, None))
    v, atras = np.log(inicial) + le[0], np.zeros((t, n), int)
    for k in range(1, t):
        m = v[:, None] + la
        atras[k] = m.argmax(0)
        v = m.max(0) + le[k]
    camino = [int(v.argmax())]
    for k in range(t - 1, 0, -1):
        camino.append(atras[k, camino[-1]])
    return CLASES[np.array(camino[::-1])]


def validar(d: Datos, xall: np.ndarray, alfas, epsilons) -> pd.DataFrame:
    fechas_cubo = d.brutos["fecha"].values
    i_etq = np.searchsorted(fechas_cubo, d.fechas)
    anos_etq = d.fechas.astype("datetime64[Y]")
    anos_cubo = fechas_cubo.astype("datetime64[Y]")
    modelo = jerarquico(0.1, 0.1)
    base = np.zeros((len(d.y), len(CLASES)))
    res = {(al, ep): (np.zeros_like(base), np.zeros(len(d.y), int)) for al in alfas for ep in epsilons}
    for a in np.unique(anos_etq):
        prueba = anos_etq == a
        ent = ~prueba
        dias = np.flatnonzero(anos_cubo == a)                      # el año entero, seguido
        p = modelo(xall[i_etq[ent]], d.y[ent], d.peso[ent], xall[dias])
        donde = np.searchsorted(dias, i_etq[prueba])
        base[prueba] = p[donde]
        mat, ini = transiciones(d.fechas[ent], d.y[ent], d.peso[ent])
        for al in alfas:
            em = np.clip(p, 1e-6, None) ** al
            for ep in epsilons:
                m = (1 - ep) * mat + ep / len(CLASES)
                post, vit = res[(al, ep)]
                post[prueba] = avance_retroceso(em, m, ini)[donde]
                vit[prueba] = viterbi(em, m, ini)[donde]
    filas = [{"variante": "Jerárquico C=0.1/0.1, sin HMM (fase 1)", **metricas(base, d.y),
              **metricas_familia(base, d.y), "top1_viterbi": np.nan, "cambios": _cambios(d, base.argmax(1) + 1)}]
    for (al, ep), (post, vit) in res.items():
        filas.append({"variante": f"+ HMM α={al} ε={ep}", **metricas(post, d.y), **metricas_familia(post, d.y),
                      "top1_viterbi": float((vit == d.y).mean()), "cambios": _cambios(d, post.argmax(1) + 1)})
        print(" ".join(f"{k} {v:.3f}" if isinstance(v, float) else str(v) for k, v in filas[-1].items()), flush=True)
    return pd.DataFrame(filas)


def _cambios(d: Datos, pred: np.ndarray) -> float:
    """Fracción de días seguidos (con etiqueta) en que cambia el patrón predicho (AEMET: ~18 %)."""
    seguidos = np.diff(d.fechas).astype("timedelta64[D]") == np.timedelta64(1, "D")
    return float((pred[1:] != pred[:-1])[seguidos].mean())


def informe(d: Datos, tabla: pd.DataFrame) -> str:
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro", "familia_top1", "top1_viterbi", "cambios"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    seguidos = np.diff(d.fechas).astype("timedelta64[D]") == np.timedelta64(1, "D")
    aemet = float((d.y[1:] != d.y[:-1])[seguidos].mean())
    return "\n".join([
        "# Hito 4 · Fase 3: persistencia (HMM)", "",
        f"Generado por `patrones/persistencia.py`. {len(d.y)} días de AEMET, validación por años. Clasificador: "
        "jerárquico de la fase 1 (familia → patrón, C=0.1/0.1, con seno/coseno del día). HMM con la matriz de "
        "transiciones de los años de entrenamiento; métricas con las probabilidades de avance-retroceso, salvo "
        "`top1_viterbi` (secuencia más verosímil). `cambios`: % de días seguidos en que cambia el patrón predicho "
        f"(AEMET: {100 * aemet:.1f} %). α, ε: ver el módulo. Se eligen mirando la propia validación (algo optimista).",
        "", _md(t), "",
    ])


def main() -> None:
    d = cargar()
    xall = rasgos_todos(d)
    tabla = validar(d, xall, alfas=(0.25, 0.5, 1.0), epsilons=(0.0, 0.05, 0.2))
    RUTA_INFORME.write_text(informe(d, tabla))
    print(RUTA_INFORME)


if __name__ == "__main__":
    main()
