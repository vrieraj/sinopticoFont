"""Hito 5: pronóstico diario de patrones de Font con el ECMWF ENS → `datos/pronosticos/AAAA/AAAA-MM-DD.json`.

Flujo de cada día (pasada de las 00 UTC, publicada hacia las 08 UTC):
1. Descarga de la pasada (51 miembros × D+0…D+14, `ecmwf.pasada`) desde data.ecmwf.int (o el archivo de AWS).
2. Los 2 días anteriores, para las tendencias: en tiempo real no hay ERA5, así que se usa el **HRES a D+0 de las
   pasadas de ayer y anteayer** (`ecmwf.hres_d0`, 3 campos; en caché en `datos/ecmwf/analisis/`, unos KB por día; el
   control del ENS ya no está en el open data desde el 13/05/2026).
   Si no hay, el cubo de ERA5; si tampoco, sin tendencias (el boosting lo admite).
3. Cada miembro con el modelo final (`modelos/final/`); probabilidad = media de los 50-51.
4. Patrón mostrado con histéresis (margen 0,2 hasta D+7 y 0,1 en la tendencia), empezando por el de ayer (D−1 del
   JSON de ayer); estado «definido» o «indefinido» con las situaciones probables; aviso de duda, acuerdo entre
   miembros y **transiciones**: cambio del patrón mostrado de un día al siguiente, con cuántas de las pasadas
   anteriores (JSON de ayer y anteayer) ya lo veían (mismo cambio a ±1 día). Si varias pasadas seguidas lo ven, es
   fiable; si aparece y desaparece, es ruido (de una pasada a la siguiente cambia el patrón más probable el 10-20 %
   de las veces hasta D+4 y el 30-45 % desde D+7; backtest de 2026).
5. Mapas del pronóstico para la web (`mapas_pronostico.py`): cada día, media de los miembros que dan el patrón mostrado
   (no de todos: a varios días vista esa media suaviza y parece otro patrón); solo los de la última pasada.
6. Limpieza: de las pasadas completas solo se guardan las últimas `GUARDAR` (8 MB cada una); los JSON y los controles
   del HRES a D+0 se quedan (para medir la calidad por plazo cuando lleguen las etiquetas).

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.pronostico import main; main()"
     (`main('2026-04-19', base=ecmwf.AWS)` para una fecha pasada).
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
import xarray as xr

from patrones import ecmwf
from patrones.campos import RUTA_BRUTOS
from patrones.era5 import RAIZ
from patrones.histeresis import histeresis, marca
from patrones.linea_base import CLASES
from patrones.modelo_final import ModeloFinal, tabla_rasgos

CARPETA = RAIZ / "datos" / "pronosticos"
ANALISIS = RAIZ / "datos" / "ecmwf" / "analisis"
GUARDAR = 3                                           # pasadas completas que se guardan
TRAMO_PRONOSTICO = 7                                  # D+0…D+7: como el pronóstico perfecto; después, «tendencia»
MARGEN_TENDENCIA = 0.10   # histéresis más suave en D+8…D+14 (ENS de 2026: cambios 30 → 16 %, mismo top-1)
# «indefinido»: el más probable no llega a UMBRAL_INDEFINIDO o hay otros a menos de DELTA_PROBABLES → se dan las
# situaciones probables (hasta 3). Backtest D+0-7: ~44 % de los días; AEMET está en la lista el 66 % (2,5 patrones de
# media) y el resto acierta el 53 %. En D+8-14 lo son casi todos (la media de 50 miembros reparte la probabilidad).
# Hasta D+7, un día indefinido da siempre 3 situaciones: la primera, la más probable; la 2.ª y la 3.ª, por probabilidad /
# frecuencia^CORRECCION_RAROS (≥ PROB_MINIMA). Si no, los patrones con pocas etiquetas (2, 14, 15, 18-21) casi nunca
# salen: con el ENS de 2026, AEMET pasa a estar en la lista el 68 % de esos días en vez del 55 % (raros, 8 → 41 %).
# Desde D+8 no mejora. Las probabilidades y el patrón mostrado no cambian.
# Sin filtro por estación: AEMET pone el 9 % de los días patrones en sus «meses raros» de Font y quitarlos empeora.
UMBRAL_INDEFINIDO, DELTA_PROBABLES, MAX_PROBABLES = 0.25, 0.10, 3
CORRECCION_RAROS, PROB_MINIMA = 0.5, 0.05
# backtest de 2026 (docs/backtest_2026.md), ENS: % de acierto por plazo, para mostrarlo junto al pronóstico
ACIERTO_TOP1 = [48.9, 47.1, 48.3, 46.0, 46.5, 45.3, 40.2, 38.6, 31.0, 33.7, 31.4, 34.9, 34.1, 28.6, 29.8]
ACIERTO_TOP3 = [83.0, 83.9, 83.9, 83.9, 79.1, 79.1, 72.4, 68.2, 64.4, 61.6, 55.8, 55.8, 52.9, 57.1, 47.6]


# además de la histéresis del modelo: se deja de mostrar un patrón si lo dan menos del 10 % de los miembros
APOYO_MIN = 0.1


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def ruta(fecha) -> "Path":
    f = pd.Timestamp(fecha)
    return CARPETA / f"{f:%Y}" / f"{f:%Y-%m-%d}.json"


def _analisis(fecha: pd.Timestamp, base: str) -> xr.Dataset | None:
    """HRES a D+0 de la pasada de `fecha` (caché → descarga → cubo de ERA5 → None)."""
    destino = ANALISIS / f"{fecha:%Y}" / f"{fecha:%Y-%m-%d}.nc"
    if destino.exists():
        return xr.open_dataset(destino).load()
    for fuente in dict.fromkeys([base, ecmwf.AWS]):
        try:
            ds = ecmwf.hres_d0(fecha, fuente)
            destino.parent.mkdir(parents=True, exist_ok=True)
            ds.to_netcdf(destino)
            return ds
        except (FileNotFoundError, RuntimeError):
            continue
    if not RUTA_BRUTOS.exists():                             # en la Action no está el cubo
        return None
    with xr.open_dataset(RUTA_BRUTOS) as cubo:
        if fecha.to_datetime64() in cubo["fecha"].values:
            return cubo[list(ecmwf.CAMPOS.values())].sel(fecha=[fecha.to_datetime64()]).load()
    return None


def _previos(f: pd.Timestamp, base: str) -> list[xr.Dataset]:
    """D−2 y D−1 seguidos (o solo D−1, o nada): las tendencias exigen días consecutivos."""
    d1 = _analisis(f - pd.Timedelta(days=1), base)
    if d1 is None:
        return []
    d2 = _analisis(f - pd.Timedelta(days=2), base)
    return [d1] if d2 is None else [d2, d1]


def clasificar(m: ModeloFinal, ens: xr.Dataset, previos: list[xr.Dataset]) -> np.ndarray:
    """(miembros, días, 23)."""
    n = len(previos)
    tablas, campos = [], []
    for k in ens["miembro"].values:
        sec = xr.concat([*previos, ens.sel(miembro=k, drop=True)], dim="fecha")
        tablas.append(tabla_rasgos(sec).iloc[n:])
        campos.append(sec.isel(fecha=slice(n, None)))
    p = m.probabilidades(xr.concat(campos, dim="fecha"), pd.concat(tablas))
    return p.reshape(len(ens["miembro"]), len(ens["fecha"]), len(CLASES))


def mapa_dia(votos: np.ndarray, mostrado: int) -> dict:
    """Qué miembros se promedian para el mapa del día: los que dan el patrón mostrado (si ninguno lo da, por la
    histéresis, los del patrón que más miembros dan). La media de todos los miembros, a más de una semana, suaviza
    tanto que parece otro patrón (`patrones/backtest_media.py`: a D+11-14 acierta el 27 % frente al 48 % del voto)."""
    k = mostrado if (votos == mostrado).any() else int(np.bincount(votos).argmax())
    return {"patron": int(CLASES[k]), "miembros": [int(i) for i in np.flatnonzero(votos == k)]}


def situacion(p: np.ndarray, frecuencia: np.ndarray | None = None) -> dict:
    """«definido» o «indefinido» con las situaciones probables: patrones a menos de DELTA_PROBABLES del primero o, con
    la `frecuencia` de cada patrón en las etiquetas, 3 con la 2.ª y la 3.ª corregidas (ver CORRECCION_RAROS)."""
    cand = np.flatnonzero(p >= p.max() - DELTA_PROBABLES)
    cand = cand[np.argsort(p[cand])[::-1]][:MAX_PROBABLES]
    indefinido = p.max() < UMBRAL_INDEFINIDO or len(cand) > 1
    if indefinido and frecuencia is not None:
        orden = np.argsort(-p / frecuencia**CORRECCION_RAROS)
        otros = [k for k in orden if k != p.argmax() and p[k] >= PROB_MINIMA]
        cand = np.array(sorted([p.argmax(), *otros[:MAX_PROBABLES - 1]], key=lambda k: -p[k]))
    return {"estado": "indefinido" if indefinido else "definido",
            "probables": [{"patron": int(CLASES[k]), "prob": round(float(p[k]), 3)} for k in cand]}


def _anterior(f: pd.Timestamp, dias: int) -> dict | None:
    r = ruta(f - pd.Timedelta(days=dias))
    return json.loads(r.read_text()) if r.exists() else None


def transiciones(fechas: pd.DatetimeIndex, mostrado: np.ndarray, p: np.ndarray, anteriores: list[dict]) -> list[dict]:
    out = []
    for t in range(1, len(fechas)):
        de, a = int(CLASES[mostrado[t - 1]]), int(CLASES[mostrado[t]])
        if de == a:
            continue
        coinciden = sum(any(tr["de"] == de and tr["a"] == a
                            and abs((pd.Timestamp(tr["fecha"]) - fechas[t]).days) <= 1 for tr in j["transiciones"])
                        for j in anteriores)
        out.append({"fecha": f"{fechas[t]:%Y-%m-%d}", "plazo": t, "de": de, "a": a,
                    "prob_a": round(float(p[t, mostrado[t]]), 3),
                    "pasadas_que_coinciden": coinciden, "pasadas_comparadas": len(anteriores)})
    return out


def pronostico(fecha, base: str = ecmwf.ECMWF, m: ModeloFinal | None = None) -> dict:
    f = pd.Timestamp(fecha).normalize()
    m = m or ModeloFinal.cargar()
    ens = ecmwf.pasada(f, base)
    _analisis(f, base)                                       # el HRES a D+0 de hoy servirá mañana y pasado
    previos = _previos(f, base)
    pm = clasificar(m, ens, previos)                         # (51, 15, 23)
    p = pm.mean(0)

    # histéresis empezando por lo mostrado ayer (si hay JSON de ayer)
    anteriores = [j for j in (_anterior(f, 1), _anterior(f, 2)) if j is not None]
    semilla = next((d for d in (anteriores[0]["dias"] if anteriores else []) if d["fecha"] == f"{f - pd.Timedelta(days=1):%Y-%m-%d}"), None)
    p_sec = np.vstack([np.array(semilla["probabilidades"])[None], p]) if semilla else p
    h = m.meta["histeresis"]
    margen = np.where(np.arange(len(p_sec)) - (1 if semilla else 0) <= TRAMO_PRONOSTICO, h["margen"], MARGEN_TENDENCIA)
    votos = pm.argmax(2)                                      # patrón más probable de cada miembro
    apoyo = np.stack([np.bincount(votos[:, t], minlength=len(CLASES)) / len(votos) for t in range(votos.shape[1])])
    apoyo_sec = np.vstack([np.ones((1, len(CLASES))), apoyo]) if semilla else apoyo
    mos = histeresis(p_sec, margen, h["suelo"], apoyo=apoyo_sec, apoyo_min=APOYO_MIN)[1 if semilla else 0:]
    duda = marca(p, mos, h["delta_duda"])
    fechas = pd.DatetimeIndex(ens["fecha"].values)

    frecuencia = np.array(m.meta["frecuencias"])
    dias = []
    for t in range(len(fechas)):
        orden = np.argsort(p[t])[::-1][:3]
        dias.append({
            "fecha": f"{fechas[t]:%Y-%m-%d}", "plazo": t,
            "tramo": "pronóstico" if t <= TRAMO_PRONOSTICO else "tendencia",
            "mostrado": int(CLASES[mos[t]]), "prob_mostrado": round(float(p[t, mos[t]]), 3),
            "mas_probable": int(CLASES[p[t].argmax()]), "duda": bool(duda[t]),
            **situacion(p[t], frecuencia if t <= TRAMO_PRONOSTICO else None),
            "acuerdo_miembros": round(float((votos[:, t] == mos[t]).mean()), 3),
            "mapa": mapa_dia(votos[:, t], mos[t]),
            "top3": [{"patron": int(CLASES[k]), "prob": round(float(p[t, k]), 3)} for k in orden],
            "acierto_backtest": {"top1": round(ACIERTO_TOP1[t] / 100, 3), "top3": round(ACIERTO_TOP3[t] / 100, 3)},
            "probabilidades": [round(float(x), 4) for x in p[t]],
        })
    salida = {
        "pasada": f"{f:%Y-%m-%d} 00 UTC", "generado": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "fuente": "ECMWF IFS ENS, open data (CC BY 4.0)", "miembros": int(len(ens["miembro"])),
        "modelo": {"entrenado": m.meta["entrenado"], "etiquetas": m.meta["etiquetas"],
                   "hasta": m.meta["hasta"]},
        "dias_previos": [f"{pd.Timestamp(d['fecha'].values[0]):%Y-%m-%d}" for d in previos],
        "patrones": [int(c) for c in CLASES],
        "dias": dias,
        "transiciones": transiciones(fechas, mos, p, anteriores),
    }
    r = ruta(f)
    r.parent.mkdir(parents=True, exist_ok=True)
    r.write_text(json.dumps(salida, ensure_ascii=False, indent=1))
    return salida


def limpiar(hoy: pd.Timestamp) -> None:
    """Borra las pasadas completas salvo las `GUARDAR` más recientes (hasta `hoy`)."""
    pasadas = sorted(p for p in ecmwf.CARPETA.glob("*/*.nc") if pd.Timestamp(p.stem) <= hoy)
    for p in pasadas[:-GUARDAR]:
        p.unlink()


def publicar_api(f: pd.Timestamp) -> None:
    """La «API» (ficheros estáticos que sirve GitHub Pages): `ultimo.json` (= el pronóstico más reciente) e
    `indice.json` (fechas disponibles)."""
    fechas = sorted(p.stem for p in CARPETA.glob("*/*.json"))
    (CARPETA / "ultimo.json").write_text(ruta(fechas[-1]).read_text())
    (CARPETA / "indice.json").write_text(json.dumps(
        {"ultimo": fechas[-1], "fechas": fechas, "ruta": "AAAA/AAAA-MM-DD.json",
         "licencia": "CC BY 4.0 (datos: ECMWF open data, CC BY 4.0)"}, ensure_ascii=False, indent=1))


def main(fecha=None, base: str = ecmwf.ECMWF, rehacer: bool = False) -> None:
    """`fecha`: pasada de las 00 UTC (por omisión, hoy en UTC). Si ya hay JSON de ese día, no se repite."""
    f = pd.Timestamp(fecha or pd.Timestamp.now("UTC").date()).normalize()
    if fecha is None and pd.Timestamp.now("UTC").hour < 7:   # la pasada de las 00 UTC sale hacia las 7-8 UTC
        log("aún no está la pasada de hoy (GitHub a veces lanza tarde la del día anterior): nada que hacer")
        return
    if ruta(f).exists() and not rehacer:
        log(f"{ruta(f)} ya existe")
        return
    t = time.time()
    s = pronostico(f, base)
    try:                                                   # mapas para la web: si fallan, el pronóstico vale igual
        from patrones.mapas_pronostico import dibujar
        dibujar(ecmwf.pasada(f, base), [d["mapa"] for d in s["dias"]])
    except Exception as e:  # noqa: BLE001
        log(f"sin mapas: {e!r}")
    limpiar(f)
    publicar_api(f)
    log(f"{ruta(f)} ({time.time() - t:.0f} s)")
    for d in s["dias"]:
        alt = " / ".join(f"{x['patron']} ({100 * x['prob']:.0f} %)" for x in d["probables"])
        print(f"{d['fecha']} D+{d['plazo']:<2} {d['mostrado']:>2} ({100 * d['prob_mostrado']:.0f} %, "
              f"miembros {100 * d['acuerdo_miembros']:.0f} %)"
              + (f"  indefinido: {alt}" if d["estado"] == "indefinido" else ""))
    for tr in s["transiciones"]:
        print(f"transición {tr['de']} → {tr['a']} el {tr['fecha']} (D+{tr['plazo']}): "
              f"{tr['pasadas_que_coinciden']}/{tr['pasadas_comparadas']} pasadas anteriores la veían")


if __name__ == "__main__":
    main()
