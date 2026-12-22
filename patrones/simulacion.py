"""Hito 4 (cierre): simulación del flujo operativo en 2026, semana a semana.

Modelo entrenado con las etiquetas hasta el 31/12/2025. Cada semana de 2026 (lunes a domingo):
1. «pronóstico»: se clasifican los 7 días. Aún no hay pronósticos del ECMWF archivados: se usa ERA5 como pronóstico
   perfecto (mide el clasificador, el HMM y el reentrenamiento, no el error del pronóstico);
2. stacking (boosting + CNN → jefe de sala) y HMM sobre la semana, empezando por cómo acabó la anterior
   (filtro de avance hasta el lunes; dentro de la semana, avance-retroceso: los 7 días se pronostican a la vez);
3. «llegan» las etiquetas de AEMET de esa semana (en la realidad, con meses de retraso) → se evalúa;
4. se reentrenan el boosting y la CNN con ellas y se pasa a la semana siguiente.

El jefe de sala no se reentrena: se ajusta una vez con las predicciones de 2020-2025 hechas por modelos que no
habían visto cada año (las de `datos/cache/ensemble/`, sin 2026). Comparación: modelo congelado a 31/12/2025.

Emisión del HMM: las probabilidades del stacking divididas por la frecuencia de cada patrón (pasar de «P(patrón |
mapa)» a «verosimilitud del mapa», que es lo que combina el HMM con la matriz de transiciones), elevadas a α.

Informe: `docs/simulacion_2026.md`. Semanas en caché en `datos/cache/simulacion/` (se puede cortar y retomar).

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.simulacion import main; main()"
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import LogisticRegression

from patrones import ensemble
from patrones.cnn import RUTA_MODELO, ajuste_fino, imagenes
from patrones.elementos import boosting
from patrones.era5 import RAIZ
from patrones.familias import metricas_familia
from patrones.linea_base import CLASES, Datos, _columnas, _md, cargar, metricas
from patrones.pares import RUTA_TABLA
from patrones.persistencia import transiciones
from patrones.tendencias import tabla_tendencias

RUTA_INFORME = RAIZ / "docs" / "simulacion_2026.md"
CACHE = RAIZ / "datos" / "cache" / "simulacion"
INICIO, FIN = np.datetime64("2026-01-01"), np.datetime64("2026-04-19")    # último día con etiqueta
ANO = "2026"
C_JEFE = 0.01
HMM = [(1.0, 0.05), (1.0, 0.2), (0.5, 0.2)]                               # (α, ε)


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def jefe_de_sala(d: Datos, bases=tuple(ensemble.BASES)) -> LogisticRegression:
    """Ajustado con las predicciones de 2020-2025 de modelos entrenados sin 2026 ni el año predicho."""
    d = ensemble.con_cache(d)
    preds = {m: ensemble.predicciones(d, m) for m in bases}
    anos = d.fechas.astype("datetime64[Y]")
    otros = [str(a) for a in np.unique(anos) if str(a) != ANO]
    xe = np.vstack([ensemble._entrada([preds[m][(ANO, b)] for m in preds]) for b in otros])
    sel = np.concatenate([np.flatnonzero(anos == np.datetime64(b)) for b in otros])
    jefe = LogisticRegression(C=C_JEFE, max_iter=3000)
    return jefe.fit(xe, d.y[sel], sample_weight=d.peso[sel])


def semanas() -> list[tuple[np.datetime64, np.datetime64]]:
    lunes = INICIO - np.timedelta64((pd.Timestamp(INICIO).weekday()), "D")
    out = []
    while lunes <= FIN:
        out.append((max(lunes, INICIO), min(lunes + np.timedelta64(6, "D"), FIN)))
        lunes += np.timedelta64(7, "D")
    return out


def base_semana(d, x_tab, x_img, estado, i_etq, fechas_cubo, hasta, dias) -> np.ndarray:
    """Probabilidades de boosting y CNN para `dias` (índices del cubo), entrenados con etiquetas < `hasta`."""
    ent = d.fechas < hasta
    pb = boosting(x_tab[i_etq[ent]], d.y[ent], d.peso[ent], x_tab[dias])
    cnn = ajuste_fino(x_img, i_etq, estado)
    pc = cnn(i_etq[ent][:, None].astype(float), d.y[ent], d.peso[ent], dias[:, None].astype(float))
    return np.stack([pb, pc])


def hmm_semana(p: np.ndarray, previo: np.ndarray, a: np.ndarray, frec: np.ndarray, alfa: float
               ) -> tuple[np.ndarray, np.ndarray]:
    """Avance-retroceso dentro de la semana partiendo del estado filtrado al final de la anterior. Devuelve las
    probabilidades suavizadas de la semana y el estado filtrado (solo avance) del último día."""
    em = (np.clip(p, 1e-6, None) / frec) ** alfa
    t, n = em.shape
    fwd = np.zeros((t, n))
    fwd[0] = (previo @ a) * em[0]
    fwd[0] /= fwd[0].sum()
    for k in range(1, t):
        fwd[k] = (fwd[k - 1] @ a) * em[k]
        fwd[k] /= fwd[k].sum()
    bwd = np.ones((t, n))
    for k in range(t - 2, -1, -1):
        bwd[k] = a @ (em[k + 1] * bwd[k + 1])
        bwd[k] /= bwd[k].sum()
    post = fwd * bwd
    return post / post.sum(1, keepdims=True), fwd[-1]


def main() -> None:
    d = cargar()
    fechas_cubo = d.brutos["fecha"].values
    i_etq = np.searchsorted(fechas_cubo, d.fechas)
    tab = pd.read_pickle(RUTA_TABLA)
    tab = tab.loc[:, ~tab.columns.duplicated()]
    x_tab = pd.concat([tab, tabla_tendencias(tab)], axis=1).values
    x_img, _ = imagenes(d)
    estado = torch.load(RUTA_MODELO)["estado"]
    jefe = jefe_de_sala(d, ("boosting", "cnn"))           # la simulación es anterior al experto de reglas
    CACHE.mkdir(parents=True, exist_ok=True)

    # probabilidades base de cada semana: reentrenando cada semana y con el modelo congelado a 31/12/2025
    base = {"semanal": [], "congelado": []}
    lista = semanas()
    for k, (ini, fin) in enumerate(lista):
        dias = np.flatnonzero((fechas_cubo >= ini) & (fechas_cubo <= fin))
        for modo, hasta in (("semanal", ini), ("congelado", INICIO)):
            ruta = CACHE / f"{modo}_{ini}.npy"
            if modo == "congelado" and k > 0:
                continue                                   # el congelado se calcula una vez, para todo el periodo
            if not ruta.exists():
                t = time.time()
                todos = np.flatnonzero((fechas_cubo >= INICIO) & (fechas_cubo <= FIN))
                np.save(ruta, base_semana(d, x_tab, x_img, estado, i_etq, fechas_cubo, hasta,
                                          todos if modo == "congelado" else dias))
                log(f"{modo} {ini}: {time.time() - t:.0f} s ({k + 1}/{len(lista)})")
            base[modo].append(np.load(ruta))
    dias_todos = np.flatnonzero((fechas_cubo >= INICIO) & (fechas_cubo <= FIN))
    probs_base = {"semanal": np.concatenate(base["semanal"], axis=1), "congelado": base["congelado"][0]}

    # stacking y HMM, semana a semana
    resultados = {}
    for modo, pb in probs_base.items():
        p = _columnas(jefe.classes_, jefe.predict_proba(ensemble._entrada([pb[0], pb[1]])))
        resultados[f"{modo}, sin HMM"] = p
        for alfa, eps in HMM:
            out, previo = np.zeros_like(p), None
            for ini, fin in lista:
                sel = (fechas_cubo[dias_todos] >= ini) & (fechas_cubo[dias_todos] <= fin)
                hasta = ini if modo == "semanal" else INICIO
                ent = d.fechas < hasta
                a, inicial = transiciones(d.fechas[ent], d.y[ent], d.peso[ent])
                a = (1 - eps) * a + eps / len(CLASES)
                frec = inicial                     # frecuencia de cada patrón en el entrenamiento
                if previo is None:
                    previo = frec
                out[sel], previo = hmm_semana(p[sel], previo, a, frec, alfa)
            resultados[f"{modo}, HMM α={alfa} ε={eps}"] = out

    # evaluación en los días con etiqueta
    eval_ = (d.fechas >= INICIO) & (d.fechas <= FIN)
    pos = np.searchsorted(fechas_cubo[dias_todos], d.fechas[eval_])
    y = d.y[eval_]
    seguidos = np.diff(d.fechas[eval_]).astype("timedelta64[D]") == np.timedelta64(1, "D")
    filas = []
    for nombre, p in resultados.items():
        pe = p[pos]
        pred = pe.argmax(1) + 1
        ece, _ = ensemble.fiabilidad(pe, y)
        filas.append({"variante": nombre, **metricas(pe, y), **metricas_familia(pe, y), "ece": ece,
                      "cambios": float((pred[1:] != pred[:-1])[seguidos].mean())})
        log(" ".join(f"{k} {v:.3f}" if isinstance(v, float) else str(v) for k, v in filas[-1].items()))
    tabla = pd.DataFrame(filas)
    aemet_cambios = float((y[1:] != y[:-1])[seguidos].mean())

    # acierto por semana de la mejor variante con HMM y sin HMM (reentrenando)
    por_semana = []
    for ini, fin in lista:
        s = (d.fechas[eval_] >= ini) & (d.fechas[eval_] <= fin)
        if s.any():
            fila = {"semana": str(ini), "dias": int(s.sum())}
            for nombre in ("semanal, sin HMM", "congelado, sin HMM", f"semanal, HMM α={HMM[1][0]} ε={HMM[1][1]}"):
                fila[nombre] = f"{int((resultados[nombre][pos][s].argmax(1) + 1 == y[s]).sum())}/{int(s.sum())}"
            fila["AEMET"] = " ".join(str(v) for v in y[s])
            fila["modelo (semanal + HMM)"] = " ".join(
                str(v) for v in resultados[f"semanal, HMM α={HMM[1][0]} ε={HMM[1][1]}"][pos][s].argmax(1) + 1)
            por_semana.append(fila)
    RUTA_INFORME.write_text(informe(len(y), tabla, pd.DataFrame(por_semana), aemet_cambios))
    log(str(RUTA_INFORME))


def informe(n: int, tabla: pd.DataFrame, por_semana: pd.DataFrame, aemet_cambios: float) -> str:
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro", "familia_top1", "ece", "cambios"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    return "\n".join([
        "# Hito 4 · Simulación del flujo operativo en 2026", "",
        f"Generado por `patrones/simulacion.py`. Modelo entrenado hasta el 31/12/2025; {n} días de 2026 con etiqueta "
        f"(01/01-19/04), semana a semana: pronóstico (ERA5 como pronóstico perfecto) → stacking + HMM → llegan las "
        "etiquetas → evaluación → reentrenamiento del boosting y la CNN. «Congelado»: sin reentrenar. Error típico "
        f"del top-1 con {n} días: ±{100 * np.sqrt(0.4 * 0.6 / n):.0f} puntos. `cambios`: % de días seguidos en que "
        f"cambia el patrón (AEMET en estos días: {100 * aemet_cambios:.0f} %).", "",
        _md(t), "", "## Por semanas", "", _md(por_semana), "",
    ])


if __name__ == "__main__":
    main()
