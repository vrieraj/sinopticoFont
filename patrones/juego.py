"""Hito 6: preguntas y mapas del juego «¿a qué patrón se parece más?» (web/juego.html).

Dos tipos de pregunta, cada una con su pareja de patrones (los dos más probables según el modelo):
- **nuevas**: los días de 2026 que AEMET aún no ha etiquetado (desde el 20/04 hasta el final del cubo de ERA5). Lo
  que se busca: etiquetarlos y, cuando AEMET los publique, comprobar si el juego acierta.
- **control**: días de 2020-2025 en que AEMET y el modelo (fuera de muestra) coinciden con seguridad. La respuesta es
  conocida: miden la fiabilidad del jugador. Nunca son días de 2026 (no contaminan la comprobación).
- **evaluables**: días de 2026 que se ofrecieron como nuevos y que AEMET ya ha etiquetado con un patrón: pasan a tener
  respuesta conocida (tipo «control», mismo id). Los de «transición» o «indefinido» dejan de preguntarse.
Si el jugador dice «otro», se le van proponiendo los demás patrones de uno en uno según `orden`: los 23, de más a menos
probable con la **corrección por frecuencia** (p / frecuencia^TAU: quita ventaja a los patrones frecuentes); el primero
que se propone es siempre un **raro** (los que en validación entran en el top-3 menos de la mitad de sus días).
Nivel de dificultad (1-4) por la diferencia entre los dos primeros patrones: cuanto más igualados, más difícil.

Mapas **sin título** (no dicen el patrón), mismo estilo que los demás: el del día (ERA5 a 1°, pasado a 0,25° para
dibujar) y los de referencia (día de ejemplo de Font, ERA5 a 0,25°).

Salida: `datos/juego/items.json` (en git) y `datos/juego/mapas/{dias,ref}/*.png` (fuera de git: se suben a la rama
`juego`, un solo commit que se sobrescribe, y `web.yml` los coge de ahí).
Uso (~10 min): python -I -c "import sys; sys.path.insert(0, '.'); from patrones.juego import main; main()"
Tras un informe nuevo de AEMET (~2 min, sin mapas ni controles nuevos): lo mismo con `actualizar` en vez de `main`;
escribe además `servicios/juego/soluciones.sql`, que revalora en el servicio las respuestas ya dadas.
"""
from __future__ import annotations

import json
import time
from types import SimpleNamespace

import matplotlib

matplotlib.use("Agg")
import cartopy.crs as ccrs  # noqa: E402
import cartopy.feature as cfeature  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import xarray as xr  # noqa: E402
from scipy.ndimage import zoom  # noqa: E402

from patrones import ensemble, simulacion  # noqa: E402
from patrones.campos import ejemplos_font  # noqa: E402
from patrones.catalogo import catalogo  # noqa: E402
from patrones.era5 import LAT, LON, RAIZ  # noqa: E402
from patrones.linea_base import CLASES, RUTA_ETIQUETAS, cargar  # noqa: E402
from patrones.mapas_pronostico import NIVELES_P, NIVELES_Z  # noqa: E402
from patrones.modelo_final import ModeloFinal  # noqa: E402

CARPETA = RAIZ / "datos" / "juego"
DESDE_NUEVAS = np.datetime64("2026-04-20")       # el día siguiente al último informe de AEMET publicado
CONTROL_POR_PATRON, P_CONTROL = 6, 0.5
NIVELES = [0.40, 0.20, 0.10]                     # margen entre los dos primeros: ≥ 0,4 → nivel 1 … < 0,1 → nivel 4

TAU = 0.75                                       # corrección por frecuencia: 0 = nada, 1 = todos parten igual
TOP3_RARO = 0.5
RUTA_SOLUCIONES = RAIZ / "servicios" / "juego" / "soluciones.sql"


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def nivel(margen: float) -> int:
    return 1 + sum(margen < u for u in NIVELES)


def mapa(lat, lon, z, p, ruta, factor: int = 1) -> None:
    if factor > 1:
        lat_f = np.linspace(lat[0], lat[-1], (len(lat) - 1) * factor + 1)
        lon_f = np.linspace(lon[0], lon[-1], (len(lon) - 1) * factor + 1)
        z = zoom(z, factor, order=3)[:len(lat_f), :len(lon_f)]
        p = zoom(p, factor, order=3)[:len(lat_f), :len(lon_f)]
        lat, lon = lat_f, lon_f
    fig, ax = plt.subplots(figsize=(6, 4.6), subplot_kw={"projection": ccrs.PlateCarree()})
    ax.contourf(lon, lat, z, levels=NIVELES_Z, cmap="RdYlBu_r", extend="both", transform=ccrs.PlateCarree())
    cp = ax.contour(lon, lat, p, levels=NIVELES_P, colors="k", linewidths=0.6, transform=ccrs.PlateCarree())
    ax.clabel(cp, NIVELES_P, fontsize=7, fmt="%d")
    ax.add_feature(cfeature.COASTLINE.with_scale("50m"), linewidth=0.5, edgecolor="0.25")
    ax.set_extent([LON[0], LON[1], LAT[0], LAT[1]], ccrs.PlateCarree())
    ax.gridlines(linewidth=0.3, color="0.5", xlocs=range(-40, 21, 10), ylocs=range(25, 61, 5))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=120, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def raros() -> list[int]:
    ev = json.loads((RAIZ / "datos" / "modelo" / "evaluacion.json").read_text())
    return [x["patron"] for x in ev["por_patron"] if x["dias"] and x["top3"] < TOP3_RARO]


def orden_corregido(p: np.ndarray, y: np.ndarray) -> list[list[int]]:
    """Los 23 patrones de cada día, de más a menos probable tras la corrección por frecuencia (`y`: etiquetas)."""
    n = np.bincount(y, minlength=len(CLASES) + 1)[1:] + 1
    return (np.argsort(-p / (n / n.sum()) ** TAU, axis=1) + 1).tolist()


def etiquetas() -> pd.DataFrame:
    return pd.read_csv(RUTA_ETIQUETAS, dtype=str).set_index("fecha")


def prob_control(d) -> tuple[np.ndarray, np.ndarray]:
    """(índices de 2020-2025, probabilidades fuera de muestra). Sin 2026: su caché cambia con cada informe."""
    k = np.flatnonzero(d.fechas < np.datetime64("2026"))
    s = SimpleNamespace(brutos=d.brutos, fechas=d.fechas[k], y=d.y[k], peso=d.peso[k])
    preds = {b: ensemble.predicciones(s, b) for b in ensemble.BASES}
    return k, ensemble.apilar(s, preds, simulacion.C_JEFE, False)


def nuevas(d, etq: pd.DataFrame) -> list[dict]:
    """Días de 2026 desde DESDE_NUEVAS, con el modelo final; los que AEMET ya ha etiquetado, evaluables."""
    fechas_cubo = d.brutos["fecha"].values
    items = []
    m = ModeloFinal.cargar()
    i0 = int(np.searchsorted(fechas_cubo, DESDE_NUEVAS))
    trozo = d.brutos.isel(fecha=slice(i0 - 2, len(fechas_cubo)))
    p = m.probabilidades(trozo)[2:]
    f_nuevas = fechas_cubo[i0:]
    for f, pf, oc in zip(f_nuevas, p, orden_corregido(p, d.y)):
        e = etq["patron"].get(str(f)[:10])
        if isinstance(e, str) and not e.isdigit():               # transición o indefinido: ya no se pregunta
            continue
        orden = np.argsort(pf)[::-1]
        items.append({"id": f"n{str(f)[:10]}", "tipo": "nueva", "fecha": str(f)[:10],
                      "a": int(CLASES[orden[0]]), "b": int(CLASES[orden[1]]),
                      "alternativas": [int(CLASES[k]) for k in orden[2:6]],
                      "margen": round(float(pf[orden[0]] - pf[orden[1]]), 3),
                      "nivel": nivel(float(pf[orden[0]] - pf[orden[1]])), "orden": oc})
        if isinstance(e, str):
            it = items[-1]
            it.update(tipo="control", respuesta=int(e), enlace=etq["enlace"][it["fecha"]])
            if int(e) not in (it["a"], it["b"]):                 # hay que encontrarlo pulsando «otro»
                it["nivel"] = 4
    log(f"2026: {len(items)} días ({str(f_nuevas[0])[:10]} → {str(f_nuevas[-1])[:10]}), "
        f"{sum(i['tipo'] == 'control' for i in items)} ya evaluables")
    return items


def soluciones(etq: pd.DataFrame) -> None:
    """SQL con lo que AEMET ha dicho de los días del juego: el servicio revalora con ello las respuestas ya dadas."""
    filas = []
    for f, r in etq[etq.index >= str(DESDE_NUEVAS)].iterrows():
        tr = r["patron"] == "transicion"
        n = r["patron_destino"] if tr else r["patron"]
        if r["origen"] == "aemet" and isinstance(n, str) and n.isdigit():
            filas.append(f"INSERT OR REPLACE INTO soluciones (fecha, patron, transicion) VALUES ('{f}', {n}, {int(tr)});")
    RUTA_SOLUCIONES.write_text("-- Generado por patrones/juego.py desde datos/etiquetas.csv.\n" + "\n".join(filas) + "\n")
    log(f"{RUTA_SOLUCIONES.name}: {len(filas)} días")


def guardar(items: list[dict]) -> None:
    salida = {
        "generado": time.strftime("%Y-%m-%d"),
        "descripcion": "Preguntas del juego: «nueva» = día sin etiqueta de AEMET (2026); «control» = respuesta conocida. "
                       "«orden»: patrones por probabilidad corregida por frecuencia, para cuando se responde «otro».",
        "niveles": {"1": "un patrón destaca claramente", "2": "bastante claro", "3": "dudoso", "4": "muy igualado"},
        "raros": raros(),
        "items": items,
    }
    CARPETA.mkdir(parents=True, exist_ok=True)
    (CARPETA / "items.json").write_text(json.dumps(salida, ensure_ascii=False, indent=0))
    log(f"{CARPETA / 'items.json'}: {len(items)} preguntas; niveles "
        f"{pd.Series([i['nivel'] for i in items]).value_counts().sort_index().to_dict()}")


def actualizar() -> None:
    """Pone al día las preguntas con las etiquetas actuales; conserva los controles de 2020-2025 y los mapas."""
    d, etq = cargar(), etiquetas()
    k, pv = prob_control(d)
    orden = dict(zip(d.fechas[k].astype("datetime64[D]").astype(str), orden_corregido(pv, d.y[k])))
    previos = json.loads((CARPETA / "items.json").read_text())["items"]
    controles = [{**i, "orden": orden[i["fecha"]]} for i in previos if i["id"].startswith("c")]
    guardar(nuevas(d, etq) + controles)
    soluciones(etq)


def main() -> None:
    d = cargar()
    cat = catalogo()
    etq = etiquetas()
    items = nuevas(d, etq)

    # control: AEMET y el modelo (fuera de muestra) coinciden con seguridad, 2020-2025
    k25, pv25 = prob_control(d)
    pv = np.zeros((len(d.y), len(CLASES)))
    pv[k25] = pv25
    orden_c = dict(zip(k25, orden_corregido(pv25, d.y[k25])))
    ok = (d.fechas < np.datetime64("2026")) & (pv.argmax(1) + 1 == d.y) & (pv.max(1) >= P_CONTROL) & (d.peso >= 1)
    rng = np.random.default_rng(0)
    controles = []
    for c in CLASES:
        idx = np.flatnonzero(ok & (d.y == c))
        controles += list(rng.choice(idx, size=min(CONTROL_POR_PATRON, len(idx)), replace=False))
    for k in sorted(controles):
        pf = pv[k]
        orden = np.argsort(pf)[::-1]
        f = str(d.fechas[k])[:10]
        items.append({"id": f"c{f}", "tipo": "control", "fecha": f, "a": int(CLASES[orden[0]]),
                      "b": int(CLASES[orden[1]]), "respuesta": int(d.y[k]),
                      "margen": round(float(pf[orden[0]] - pf[orden[1]]), 3),
                      "nivel": nivel(float(pf[orden[0]] - pf[orden[1]])),
                      "orden": orden_c[k],
                      "enlace": str(etq.loc[f, "enlace"]) if f in etq.index else None})
    log(f"control: {len(controles)} días, {len(set(d.y[controles]))} patrones")

    # mapas sin título
    lat, lon = d.brutos["lat"].values, d.brutos["lon"].values
    t = time.time()
    for it in items:
        dia = d.brutos.sel(fecha=np.datetime64(it["fecha"]))
        mapa(lat, lon, dia["z500"].values, dia["msl"].values, CARPETA / "mapas" / "dias" / f"{it['fecha']}.png", 4)
    font = ejemplos_font("0p25")
    for n, pat in cat.items():
        x = font.sel(patron=n, hora=pat.hora_ejemplo_utc)
        mapa(x["lat"].values, x["lon"].values, x["z500"].values, x["msl"].values,
             CARPETA / "mapas" / "ref" / f"{n:02d}.png")
    log(f"mapas: {len(items) + len(cat)} ({time.time() - t:.0f} s)")
    guardar(items)
    soluciones(etq)


if __name__ == "__main__":
    main()
