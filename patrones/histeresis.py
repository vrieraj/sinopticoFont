"""Hito 4 (cierre): histéresis y marca de «transición» sobre las probabilidades del stacking.

No se tocan las probabilidades (siguen calibradas); solo el patrón que se muestra:
- **Histéresis** (como un termostato): se mantiene el patrón de ayer salvo que el más probable hoy lo supere por más
  de `margen` puntos de probabilidad.
- **Marca de transición**: un día se marca si (a) los dos primeros están a menos de `delta`, o (b) el más probable no
  es el que se muestra (la histéresis aún no ha dado el cambio por bueno: «transición hacia X»).

Ajuste con 2020-2025 (probabilidades del stacking fuera de muestra, solo días con etiqueta: la histéresis se
reinicia en los huecos) y prueba en 2026 con el modelo congelado a 31/12/2025 sobre todos los días seguidos
(01/01-19/04), donde además se compara la marca con los días que AEMET llama «transición» o «indefinido».

Informe: `docs/histeresis.md`.
Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.histeresis import main; main()"
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from patrones import ensemble, simulacion
from patrones.era5 import RAIZ
from patrones.linea_base import RUTA_ETIQUETAS, _columnas, _md, cargar

RUTA_INFORME = RAIZ / "docs" / "histeresis.md"
MARGENES = [0.0, 0.10, 0.15, 0.20, 0.30]
SUELOS = [0.0, 0.10, 0.20]
DELTAS = [0.05, 0.10, 0.15]


def histeresis(p: np.ndarray, margen: float | np.ndarray, suelo: float = 0.0, corte: np.ndarray | None = None,
               apoyo: np.ndarray | None = None, apoyo_min: float = 0.0) -> np.ndarray:
    """Patrón mostrado (índice 0-22) día a día: se cambia si el más probable supera al de ayer en más de `margen` o
    si el de ayer cae por debajo de `suelo` (si no, se queda «enganchado» cuando la probabilidad se reparte).
    `margen` puede ser uno por día (p. ej., menor en el tramo de tendencia del pronóstico).
    `corte[t]` = True reinicia (hueco en la serie).
    `apoyo[t, k]` (pronóstico con el ENS): fracción de miembros cuyo patrón más probable es k; también se cambia si el
    de ayer lo dan menos de `apoyo_min` (si no, puede quedarse un patrón que ningún miembro da: 22/12/2026, el 7 con
    el 15 % de probabilidad y 0 de 50 miembros frente al 1 con el 40 % y 42 de 50)."""
    mg = np.broadcast_to(np.asarray(margen, dtype=float), (len(p),))
    out = np.zeros(len(p), dtype=int)
    for t in range(len(p)):
        m = int(p[t].argmax())
        if t == 0 or (corte is not None and corte[t]):
            out[t] = m
        else:
            prev = out[t - 1]
            sin_apoyo = apoyo is not None and apoyo[t, prev] < apoyo_min
            out[t] = m if (p[t, m] - p[t, prev] > mg[t] or p[t, prev] < suelo or sin_apoyo) else prev
    return out


def marca(p: np.ndarray, mostrado: np.ndarray, delta: float) -> np.ndarray:
    orden = np.sort(p, axis=1)
    return (orden[:, -1] - orden[:, -2] < delta) | (p.argmax(1) != mostrado)


def evaluar(p, y, mostrado, seguidos, flag=None) -> dict:
    acierto = mostrado + 1 == y
    cambio_aemet = np.r_[False, (y[1:] != y[:-1]) & seguidos]
    r = {"top1": acierto.mean(), "cambios": (mostrado[1:] != mostrado[:-1])[seguidos].mean()}
    if flag is not None:
        r |= {"marcados": flag.mean(), "acierto_sin_marca": acierto[~flag].mean(),
              "acierto_con_marca": acierto[flag].mean() if flag.any() else np.nan,
              "cambios_aemet_marcados": flag[cambio_aemet].mean() if cambio_aemet.any() else np.nan}
    return r


def main() -> None:
    d = cargar()
    anos = d.fechas.astype("datetime64[Y]")

    # --- todos los días de 2020-2026, cada año predicho por modelos que no lo han visto ------------------------------
    # (hasta el 22/12/2026 se ajustaba solo con los días etiquetados, reiniciando la secuencia en cada hueco: al
    # pronosticar no hay huecos)
    d = ensemble.con_cache(d)
    preds = {m: ensemble.predicciones(d, m) for m in ensemble.BASES}
    f_todos, p_todos = ensemble.apilar_diarias(d, preds, {m: ensemble.diarias(d, m) for m in ensemble.BASES},
                                               simulacion.C_JEFE)
    anos = d.fechas.astype("datetime64[Y]")
    antes = f_todos < np.datetime64("2026")
    sel = anos < np.datetime64("2026")
    pv_todos, yv, fv = p_todos[antes], d.y[sel], d.fechas[sel]
    i_v = np.searchsorted(f_todos[antes], fv)
    pv = pv_todos[i_v]
    seguidos_v = np.diff(fv).astype("timedelta64[D]") == np.timedelta64(1, "D")
    filas_v = []
    for mg in MARGENES:
        for su in SUELOS:
            mos = histeresis(pv_todos, mg, su)[i_v]
            for dl in DELTAS:
                filas_v.append({"margen": mg, "suelo": su, "delta": dl,
                                **evaluar(pv, yv, mos, seguidos_v, marca(pv, mos, dl))})
    tv = pd.DataFrame(filas_v)
    aemet_v = float((yv[1:] != yv[:-1])[seguidos_v].mean())

    # --- prueba: 2026, todos los días seguidos -----------------------------------------------------------------
    s26 = (f_todos >= simulacion.INICIO) & (f_todos <= simulacion.FIN)
    f26, p26 = f_todos[s26], p_todos[s26]
    e = pd.read_csv(RUTA_ETIQUETAS, parse_dates=["fecha"], dtype={"patron": str}).set_index("fecha")
    etq = e["patron"].reindex(pd.DatetimeIndex(f26))
    con = etq.str.fullmatch(r"\d+").fillna(False).values             # días con patrón 1-23
    trans = etq.isin(["transicion", "indefinido"]).values             # días de transición o indefinidos de AEMET
    y26 = etq[con].astype(int).values
    seguidos_26 = np.diff(f26[con]).astype("timedelta64[D]") == np.timedelta64(1, "D")
    aemet_26 = float((y26[1:] != y26[:-1])[seguidos_26].mean())
    filas_t = []
    for mg in MARGENES:
      for su in SUELOS:
        mos = histeresis(p26, mg, su)                                 # sobre los 109 días seguidos
        for dl in DELTAS:
            fl = marca(p26, mos, dl)
            filas_t.append({"margen": mg, "suelo": su, "delta": dl,
                            **evaluar(p26[con], y26, mos[con], seguidos_26, fl[con]),
                            "transicion_aemet_marcados": fl[trans].mean(),
                            "marcados_todos": fl.mean()})
    tt = pd.DataFrame(filas_t)

    # secuencia de 2026 con el margen y delta elegidos en 2020-2025
    # elección: sin perder más de medio punto de top-1 frente a no usar histéresis, lo más parecido a AEMET en cambios
    # con suelo ≥ 0,1: sin él, el patrón mostrado se queda «enganchado» días con el 0-5 % de probabilidad
    base_v = tv[tv["margen"] == 0]["top1"].iloc[0]
    tv["puntuacion"] = -(tv["cambios"] - aemet_v).abs()
    elegido = tv[(tv["delta"] == 0.10) & (tv["suelo"] >= 0.10) & (tv["top1"] >= base_v - 0.005)].sort_values("puntuacion").iloc[-1]
    mg, su, dl = float(elegido["margen"]), float(elegido["suelo"]), float(elegido["delta"])
    mos = histeresis(p26, mg, su)
    fl = marca(p26, mos, dl)
    secuencia = pd.DataFrame({
        "fecha": pd.DatetimeIndex(f26).strftime("%d/%m"),
        "AEMET": etq.fillna("—").replace({"transicion": "T", "indefinido": "I"}).values,
        "sin_histeresis": p26.argmax(1) + 1, "mostrado": mos + 1,
        "prob": (100 * p26[np.arange(len(p26)), mos]).round(0).astype(int),
        "marca": np.where(fl, "transición" + np.where(p26.argmax(1) != mos,
                                                      " → " + (p26.argmax(1) + 1).astype(str), ""), ""),
    })
    RUTA_INFORME.write_text(informe(tv, tt, aemet_v, aemet_26, mg, su, dl, secuencia))
    print(_md(tv.round(3)))
    print(_md(tt.round(3)))
    print(f"elegido margen {mg} suelo {su} delta {dl}; AEMET cambios {aemet_v:.3f} / {aemet_26:.3f}")


def informe(tv, tt, aemet_v, aemet_26, mg, su, dl, secuencia) -> str:
    def pct(t):
        t = t.copy()
        for c in t.columns:
            if c not in ("margen", "suelo", "delta", "puntuacion"):
                t[c] = (100 * t[c]).round(1)
        return t.drop(columns=["puntuacion"], errors="ignore")
    return "\n".join([
        "# Hito 4 · Histéresis y marca de transición", "",
        "Generado por `patrones/histeresis.py`. Las probabilidades no cambian; solo el patrón mostrado. `margen`: "
        "puntos que el nuevo patrón debe sacar al de ayer para cambiar; `suelo`: si el de ayer baja de ahí, se "
        "cambia igualmente. `delta`: se marca «transición» si los dos "
        "primeros están a menos de `delta` o si el más probable aún no es el mostrado. `cambios`: % de días seguidos "
        "en que cambia el patrón mostrado. `cambios_aemet_marcados`: de los días en que AEMET cambia de patrón, % "
        "marcados. Todo en %.", "",
        f"## Ajuste: 2020-2025, todos los días (stacking fuera de muestra; AEMET cambia el {100 * aemet_v:.0f} % de los días)", "",
        _md(pct(tv)), "",
        f"## Prueba: 2026, modelo congelado, 109 días seguidos (AEMET cambia el {100 * aemet_26:.0f} %)", "",
        "`transicion_aemet_marcados`: de los 21 días que AEMET llama «transición» o «indefinido», % marcados; "
        "`marcados_todos`: % de los 109 días marcados.", "",
        _md(pct(tt)), "",
        f"## Secuencia de 2026 con margen {mg}, suelo {su} y delta {dl} (elegidos en 2020-2025)", "",
        "AEMET: T = transición, I = indefinido, — = sin informe. `prob`: probabilidad del patrón mostrado.", "",
        _md(secuencia), "",
    ])


if __name__ == "__main__":
    main()
