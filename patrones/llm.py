"""Hito 4: prueba de un LLM (Groq) como clasificador, con el mapa descrito en palabras.

Un LLM no lee bien un mapa numérico, pero sí una descripción como la que haría un predictor («alta de 1036 hPa al
oeste de Azores con dorsal hacia Vizcaya; vaguada en 500 hPa sobre el golfo de Cádiz; flujo del NE…»). La
descripción sale de los elementos detectados (`patrones/elementos.py`, `patrones/pares.py`); el LLM la compara con
el catálogo de Font (`config/patrones.yaml`: nombre, rasgos y época del año), como hace un predictor de AEMET.

Dos variantes, sobre una muestra de días etiquetados:
- «solo»: elige entre los 23 patrones (y da dos alternativas → top-3);
- «reordena»: elige entre el top-3 del mejor modelo (validado por años: el modelo no ha visto ese año). Los
  candidatos se le dan desordenados y sin probabilidades, para que no se limite a copiar al modelo.

Respuestas en caché (`datos/cache/llm/`, fuera de git): la prueba se puede cortar y retomar (límites de Groq).
Informe: `docs/llm.md`.

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.llm import main; main(n=200)"
"""
from __future__ import annotations

import json
import os
import random
import re
import time

import httpx
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

from patrones.catalogo import catalogo
from patrones.elementos import ZONAS, boosting
from patrones.era5 import RAIZ
from patrones.linea_base import N_PCA, Datos, _md, cargar, por_anos, rasgos
from patrones.pares import RUTA_TABLA

RUTA_INFORME = RAIZ / "docs" / "llm.md"
CACHE = RAIZ / "datos" / "cache" / "llm"
RUTA_PROBS = CACHE / "probs_modelo.pkl"
MODELO_LLM = "openai/gpt-oss-120b"
URL = "https://api.groq.com/openai/v1/chat/completions"

NOMBRE_ZONA = {
    "azores": "Azores", "atlantico_norte": "Atlántico norte", "britanicas": "Islas Británicas",
    "vizcaya": "golfo de Vizcaya", "europa_central": "Europa central", "escandinavia": "Escandinavia/mar del Norte",
    "peninsula": "Península Ibérica", "mediterraneo": "Mediterráneo occidental", "cadiz": "golfo de Cádiz",
    "norte_africa": "norte de África",
}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
BORDE_LAT, BORDE_LON = (25.0, 60.0), (-35.0, 15.0)
RUMBOS = ["E", "NE", "N", "NO", "O", "SO", "S", "SE"]


# --- descripción del mapa ------------------------------------------------------------------------------------------
def _rumbo(seno: float, coseno: float) -> str:
    """Rumbo (y = norte, x = este) → punto cardinal."""
    return RUMBOS[int(np.round(np.degrees(np.arctan2(seno, coseno)) / 45)) % 8]


def _de_donde(seno: float, coseno: float) -> str:
    """Un flujo que va hacia (x, y) viene del rumbo contrario."""
    return _rumbo(-seno, -coseno)


def _pos(lat: float, lon: float) -> str:
    return f"{lat:.0f}°N {abs(lon):.0f}°{'O' if lon < 0 else 'E'}"


def _nivel(v: float, cortes: tuple[float, float]) -> str:
    return "débil" if v < cortes[0] else "moderado" if v < cortes[1] else "fuerte"


def describir(f: pd.Series, fecha: pd.Timestamp, cortes: dict) -> str:
    """Texto con los elementos del día (12 UTC). `f` = fila de la tabla de elementos + pares."""
    lineas = [f"Fecha: {fecha.day} de {MESES[fecha.month - 1]} (12 UTC). Dominio: 25-60°N, 35°O-15°E."]
    for tipo, txt in (("alta", "Centros de alta presión (MSLP)"), ("baja", "Centros de baja presión (MSLP)")):
        hay, vistos = [], set()
        for z, (la0, la1, lo0, lo1) in ZONAS.items():
            if f[f"{tipo}_{z}_prom"] > 0:
                lat, lon = (la0 + la1) / 2 + f[f"{tipo}_{z}_dlat"], (lo0 + lo1) / 2 + f[f"{tipo}_{z}_dlon"]
                # zonas solapadas → el mismo centro dos veces; en el borde del dominio no es un centro, es pendiente
                if (lat, lon) in vistos or lat in BORDE_LAT or lon in BORDE_LON:
                    continue
                vistos.add((lat, lon))
                hay.append(f"{f[f'{tipo}_{z}_valor']:.0f} hPa en {NOMBRE_ZONA[z]} ({_pos(lat, lon)}, "
                           f"destaca {f[f'{tipo}_{z}_prom']:.0f} hPa sobre su entorno)")
        lineas.append(f"{txt}: " + ("; ".join(hay) if hay else "ninguno destacado") + ".")
    for tipo, txt in (("alta", "alta"), ("baja", "baja")):
        if not np.isnan(f[f"{tipo}_cercana_dist"]):
            lineas.append(f"La {txt} más cercana a la Península ({f[f'{tipo}_cercana_valor']:.0f} hPa) está a "
                          f"{f[f'{tipo}_cercana_dist']:.0f} km del centro peninsular, hacia el "
                          f"{_rumbo(f[f'{tipo}_cercana_seno'], f[f'{tipo}_cercana_coseno'])}.")
    danas = [NOMBRE_ZONA[z] for z in ZONAS if f[f"dana_{z}"] > 0]
    if danas:
        lineas.append("Depresiones aisladas en 500 hPa (DANA, mínimo cerrado de geopotencial): " + ", ".join(danas)
                      + ".")
    elif not np.isnan(f["dana_cercana_dist"]) and f["dana_cercana_dist"] < 1500:
        lineas.append(f"Hay un mínimo cerrado en 500 hPa a {f['dana_cercana_dist']:.0f} km hacia el "
                      f"{_rumbo(f['dana_cercana_seno'], f['dana_cercana_coseno'])} de la Península.")
    else:
        lineas.append("Sin DANA cerca de la Península.")
    dors = []
    for z in ZONAS:
        v = f[f"dorsal_{z}"]
        if abs(v) >= 60:
            dors.append(f"{'dorsal' if v > 0 else 'vaguada'} en {NOMBRE_ZONA[z]} ({v:+.0f} m respecto a la media "
                        "de su latitud)")
    lineas.append("En 500 hPa: " + ("; ".join(dors) if dors else "sin dorsales ni vaguadas marcadas") + ".")
    lineas.append(f"Flujo en superficie sobre la Península: del {_de_donde(f['flujo_seno'], f['flujo_coseno'])}, "
                  f"{_nivel(f['flujo_intensidad'], cortes['flujo_intensidad'])}.")
    for z, nom in (("peninsula", "la Península"), ("cadiz", "el golfo de Cádiz")):
        lineas.append(f"Flujo en 500 hPa sobre {nom}: del "
                      f"{_de_donde(f[f'flujo500_{z}_seno'], f[f'flujo500_{z}_coseno'])}, "
                      f"{_nivel(f[f'flujo500_{z}_intensidad'], cortes[f'flujo500_{z}_intensidad'])}.")
    lineas.append(f"Valores medios en la Península: MSLP {f['msl_peninsula']:.0f} hPa, Z500 "
                  f"{f['z500_peninsula']:.0f} m, T850 {f['t850_peninsula']:.0f} °C.")
    return "\n".join(lineas)


def _cortes(tab: pd.DataFrame) -> dict:
    cols = ["flujo_intensidad", "flujo500_peninsula_intensidad", "flujo500_cadiz_intensidad"]
    return {c: tuple(tab[c].quantile([1 / 3, 2 / 3]).values) for c in cols}


def texto_catalogo(numeros=None) -> str:
    cat = catalogo()
    return "\n".join(f"- Tipo {p.numero}: «{p.nombre}». {p.resumen} Época: {p.estacion}."
                     for n, p in cat.items() if numeros is None or n in numeros)


SISTEMA = (
    "Eres un predictor experto de AEMET. Clasificas la situación sinóptica de un día según la clasificación de Font "
    "para la Península Ibérica y Baleares. Recibes una descripción del mapa (elementos detectados automáticamente en "
    "el reanálisis ERA5) y una lista de tipos candidatos con sus rasgos. Elige el tipo que mejor describe la "
    "situación, fijándote en la posición de altas y bajas respecto a la Península, la configuración en 500 hPa y la "
    "época del año. Responde solo con JSON: "
    '{"patron": <número>, "alternativas": [<segundo>, <tercero>], "razon": "<una frase>"}. '
    "Las alternativas deben ser tipos de la lista distintos del elegido.")


# --- llamada a Groq ------------------------------------------------------------------------------------------------
def _clave() -> str:
    if os.environ.get("GROQ_API_KEY"):
        return os.environ["GROQ_API_KEY"]
    for linea in (RAIZ / ".env").read_text().splitlines():
        if linea.startswith("GROQ_API_KEY="):
            return linea.split("=", 1)[1].strip().strip("\"'")
    raise RuntimeError("Falta GROQ_API_KEY en .env")


def _segundos(texto: str) -> float:
    """«1m26.4s» / «18.292s» / «850ms» → segundos."""
    total = 0.0
    for num, unidad in re.findall(r"([\d.]+)(ms|m|s|h)", texto):
        total += float(num) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[unidad]
    return total


def _pausa(cabeceras) -> None:
    """Plan gratuito: ~8.000 tokens por minuto. Si queda poco margen, espera a que se recargue."""
    if int(cabeceras.get("x-ratelimit-remaining-tokens", 10 ** 6)) < 4500:
        time.sleep(_segundos(cabeceras.get("x-ratelimit-reset-tokens", "30s")) + 1)


def preguntar(cliente: httpx.Client, usuario: str, validos: set[int]) -> dict:
    cuerpo = {"model": MODELO_LLM, "temperature": 0, "reasoning_effort": "medium",
              "response_format": {"type": "json_object"},
              "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": usuario}]}
    for intento in range(8):
        r = cliente.post(URL, json=cuerpo)
        if r.status_code == 429 or r.status_code >= 500:
            espera = float(r.headers.get("retry-after", 20 * (intento + 1)))
            print(f"  Groq {r.status_code}: espero {espera:.0f} s", flush=True)
            time.sleep(min(espera, 600))
            continue
        if r.status_code == 400:            # p. ej. «json_validate_failed»: el modelo no cerró bien el JSON
            print(f"  Groq 400: {r.text[:200]}; repito", flush=True)
            cuerpo["temperature"] = 0.3     # a temperatura 0 repetiría lo mismo
            time.sleep(10)
            continue
        r.raise_for_status()
        _pausa(r.headers)
        try:
            res = json.loads(r.json()["choices"][0]["message"]["content"])
            p = int(res["patron"])
            alt = [int(a) for a in res.get("alternativas", []) if int(a) in validos and int(a) != p][:2]
        except (KeyError, ValueError, TypeError, json.JSONDecodeError):
            print("  respuesta no válida; repito", flush=True)
            continue
        if p in validos:
            return {"patron": p, "alternativas": alt, "razon": str(res.get("razon", ""))[:500],
                    "tokens": r.json().get("usage", {}).get("total_tokens")}
    raise RuntimeError("Groq no da una respuesta válida")


# --- experimento ---------------------------------------------------------------------------------------------------
def probs_modelo(d: Datos, tab: pd.DataFrame) -> np.ndarray:
    """Probabilidades del mejor modelo (elementos + pares + PCA, gradient boosting), validadas por años."""
    if RUTA_PROBS.exists():
        guardado = pd.read_pickle(RUTA_PROBS)
        if np.array_equal(guardado["fechas"], d.fechas):
            return guardado["p"]
    i = np.searchsorted(d.brutos["fecha"].values, d.fechas)
    todo = rasgos(d, "brutos", ("msl", "z500", "t850"))
    xpca = PCA(N_PCA, svd_solver="randomized", random_state=0).fit(todo).transform(todo)[i]
    p = por_anos(np.column_stack([tab.values[i], xpca]), d, boosting)
    CACHE.mkdir(parents=True, exist_ok=True)
    pd.to_pickle({"fechas": d.fechas, "p": p}, RUTA_PROBS)
    return p


def muestra(d: Datos, n: int, semilla: int = 0) -> np.ndarray:
    """Índices de n días etiquetados al azar (orden fijo: con más n se amplía la misma muestra)."""
    orden = list(range(len(d.y)))
    random.Random(semilla).shuffle(orden)
    return np.array(orden[:n])


def ejecutar(d: Datos, tab: pd.DataFrame, p: np.ndarray, idx: np.ndarray) -> pd.DataFrame:
    cortes = _cortes(tab)
    filas = []
    with httpx.Client(headers={"Authorization": f"Bearer {_clave()}"}, timeout=120) as cliente:
        for k, i in enumerate(idx):
            fecha = pd.Timestamp(d.fechas[i])
            desc = describir(tab.loc[fecha], fecha, cortes)
            top3 = [int(c) for c in np.argsort(-p[i])[:3] + 1]
            fila = {"fecha": fecha.date().isoformat(), "aemet": int(d.y[i]), "modelo": top3}
            for variante in ("solo", "reordena"):
                ruta = CACHE / variante / f"{fecha.date()}.json"
                if ruta.exists():
                    res = json.loads(ruta.read_text())
                else:
                    if variante == "solo":
                        validos, cand = set(range(1, 24)), texto_catalogo()
                    else:
                        validos = set(top3)
                        barajados = random.Random(fecha.toordinal()).sample(top3, 3)
                        cand = texto_catalogo(barajados)
                    usuario = f"Descripción del mapa:\n{desc}\n\nTipos candidatos:\n{cand}"
                    res = preguntar(cliente, usuario, validos)
                    ruta.parent.mkdir(parents=True, exist_ok=True)
                    ruta.write_text(json.dumps(res, ensure_ascii=False))
                fila[variante] = [res["patron"], *res["alternativas"]]
                fila[f"razon_{variante}"] = res["razon"]
            filas.append(fila)
            print(f"{k + 1}/{len(idx)} {fila['fecha']} AEMET {fila['aemet']:2} modelo {top3} "
                  f"solo {fila['solo']} reordena {fila['reordena'][0]}", flush=True)
    return pd.DataFrame(filas)


def resumen(r: pd.DataFrame) -> pd.DataFrame:
    def acierto(col, k):
        return float(np.mean([a in lista[:k] for a, lista in zip(r["aemet"], r[col])]))
    return pd.DataFrame([
        {"variante": "Modelo (elementos + pares + PCA, gradient boosting)", "top1": acierto("modelo", 1),
         "top3": acierto("modelo", 3)},
        {"variante": "LLM solo (23 tipos)", "top1": acierto("solo", 1), "top3": acierto("solo", 3)},
        {"variante": "LLM reordena el top-3 del modelo", "top1": acierto("reordena", 1),
         "top3": acierto("modelo", 3)},
    ])


def informe(r: pd.DataFrame, res: pd.DataFrame, ejemplo: str) -> str:
    t = res.copy()
    for c in ("top1", "top3"):
        t[c] = (100 * t[c]).round(1)
    n = len(r)
    ee = 100 * np.sqrt(0.35 * 0.65 / n)
    acuerdo = float(np.mean([s[0] == m[0] for s, m in zip(r["solo"], r["modelo"])]))
    return "\n".join([
        "# Hito 4 · Prueba de un LLM (Groq) como clasificador", "",
        f"Generado por `patrones/llm.py`. Modelo `{MODELO_LLM}` (temperatura 0). {n} días etiquetados al azar; el "
        "modelo numérico, validado por años (no ha visto el año del día). El LLM recibe el mapa descrito con los "
        "elementos detectados y el catálogo de Font (rasgos y época de cada tipo). Error típico de un acierto del "
        f"35 % con {n} días: ±{ee:.1f} puntos.", "",
        _md(t), "",
        f"El LLM «solo» coincide con el top-1 del modelo el {100 * acuerdo:.0f} % de los días.", "",
        "## Ejemplo de descripción", "", "```", ejemplo, "```", "",
    ])


def main(n: int = 200) -> None:
    d = cargar()
    tab = pd.read_pickle(RUTA_TABLA)
    tab = tab.loc[:, ~tab.columns.duplicated()]
    elem_pca = probs_modelo(d, tab)
    idx = muestra(d, n)
    r = ejecutar(d, tab, elem_pca, idx)
    res = resumen(r)
    print(res.to_string(index=False))
    f0 = pd.Timestamp(d.fechas[idx[0]])
    RUTA_INFORME.write_text(informe(r, res, describir(tab.loc[f0], f0, _cortes(tab))))
    r.to_csv(CACHE / "resultados.csv", index=False)
    print(RUTA_INFORME)


if __name__ == "__main__":
    main()
