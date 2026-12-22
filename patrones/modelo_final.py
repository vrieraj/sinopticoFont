"""Hito 4 (cierre): el modelo elegido, entrenado con todas las etiquetas y guardado en `modelos/final/`.

Stacking de tres expertos (validado: 44,1 % top-1 / 74,8 % top-3 / Brier 0,710 / ECE 4,5 % por años; 48,9 % / 80,7 %
en 2026):
- gradient boosting sobre elementos + pares + tendencias (`boosting.joblib`);
- CNN de 3 canales preentrenada de forma contrastiva + ajuste fino (`cnn.pt`, con la normalización de los canales);
- reglas físicas: logística sobre 50 rasgos con sentido meteorológico (`reglas.joblib`, `patrones/reglas.py`);
- «jefe de sala»: logística C = 0,01 sobre el logaritmo de las 69 probabilidades, ajustada con las predicciones de
  cada año hechas por modelos que no lo habían visto (`jefe.joblib`).
Patrón mostrado: histéresis (margen 0,2, suelo 0,1) y aviso de duda si los dos primeros están a menos de 10 puntos
(`meta.json`). Las probabilidades no se tocan.

Los rasgos solo dependen de los campos brutos (fecha, lat, lon, msl, z500, t850 a 1° en el dominio del cubo), así
que sirve igual para ERA5 que para cada miembro del ENS: `ModeloFinal.cargar().probabilidades(brutos)`. Para las
tendencias hacen falta los 2 días anteriores al primero que se quiera clasificar (si faltan, quedan vacías y el
boosting lo admite, pero acierta algo menos).

Uso (entrenar, ~10 min): python -I -c "import sys; sys.path.insert(0, '.'); from patrones.modelo_final import main; main()"
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from types import SimpleNamespace

import joblib
import numpy as np
import pandas as pd
import sklearn
import torch
import xarray as xr

from patrones import ensemble, reglas, simulacion
from patrones.cnn import RUTA_MODELO, VARIABLES, Clasificador, Codificador, entrenar_red, imagenes, probabilidades
from patrones.elementos import nuevo_boosting, tabla_elementos
from patrones.era5 import RAIZ
from patrones.familias import familia_de
from patrones.histeresis import histeresis, marca
from patrones.linea_base import CLASES, _columnas, cargar
from patrones.pares import tabla_pares
from patrones.tendencias import tabla_guardada, tabla_tendencias

CARPETA = RAIZ / "modelos" / "final"
CARPETA_2025 = RAIZ / "datos" / "cache" / "modelo_hasta_2025"   # para medir 2026 sin trampas (fuera de git)
# margen ajustado el 22/12/2026 con todos los días de 2020-2025 (`docs/histeresis.md`); antes, 0,30 con solo los
# etiquetados: con la secuencia completa hacía perder 1,2 puntos de top-1
HISTERESIS = {"margen": 0.20, "suelo": 0.10, "delta_duda": 0.10}


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def tabla_rasgos(brutos: xr.Dataset) -> pd.DataFrame:
    """Elementos + pares + tendencias + reglas físicas (columnas `r_`) de unos campos brutos diarios y seguidos."""
    ns = SimpleNamespace(brutos=brutos)
    tab = pd.concat([tabla_elementos(ns), tabla_pares(ns)], axis=1)
    tab = tab.loc[:, ~tab.columns.duplicated()]
    return pd.concat([tab, tabla_tendencias(tab), reglas.tabla_reglas(brutos, tab)], axis=1)


def _imagenes(brutos: xr.Dataset, norm: dict) -> torch.Tensor:
    x = np.stack([((brutos[v].values - norm[v][0]) / norm[v][1]).astype("float32") for v in VARIABLES], axis=1)
    return torch.from_numpy(x)


@dataclass
class ModeloFinal:
    boosting: object
    red: Clasificador
    norm: dict
    reglas: object
    jefe: object
    meta: dict

    @classmethod
    def cargar(cls, carpeta=CARPETA) -> "ModeloFinal":
        meta = json.loads((carpeta / "meta.json").read_text())
        cnn = torch.load(carpeta / "cnn.pt", weights_only=True)
        red = Clasificador(Codificador(len(VARIABLES)), int(familia_de().max()) + 1)
        red.load_state_dict(cnn["estado"])
        norm = {k: tuple(v) for k, v in meta["normalizacion_cnn"].items()}
        return cls(joblib.load(carpeta / "boosting.joblib"), red.eval(), norm, joblib.load(carpeta / "reglas.joblib"),
                   joblib.load(carpeta / "jefe.joblib"), meta)

    def probabilidades(self, brutos: xr.Dataset, tabla: pd.DataFrame | None = None) -> np.ndarray:
        """(días, 23) para cada día de `brutos`. `tabla`: rasgos ya calculados (si no, se calculan)."""
        tab = tabla_rasgos(brutos) if tabla is None else tabla
        x = tab.reindex(columns=self.meta["columnas"]).values
        pb = _columnas(self.boosting.classes_, self.boosting.predict_proba(x))
        pc = probabilidades(self.red, _imagenes(brutos, self.norm))
        pr = _columnas(self.reglas.classes_, self.reglas.predict_proba(tab[self.meta["columnas_reglas"]].values))
        return _columnas(self.jefe.classes_, self.jefe.predict_proba(ensemble._entrada([pb, pc, pr])))

    def mostrar(self, p: np.ndarray) -> pd.DataFrame:
        """Patrón mostrado (histéresis), su probabilidad y el aviso de duda, para una secuencia de días seguidos."""
        h = self.meta["histeresis"]
        mos = histeresis(p, h["margen"], h["suelo"])
        return pd.DataFrame({"patron": mos + 1, "prob": p[np.arange(len(p)), mos],
                             "mas_probable": p.argmax(1) + 1, "duda": marca(p, mos, h["delta_duda"])})


def frecuencias(y: np.ndarray) -> np.ndarray:
    """Parte de las etiquetas que tiene cada patrón (sumando 1 día a cada uno: ninguno queda a cero)."""
    n = np.bincount(y, minlength=len(CLASES) + 1)[1:] + 1
    return n / n.sum()


def main(hasta_2025: bool = False) -> None:
    """Con `hasta_2025`, solo con las etiquetas de 2020-2025 (el «congelado» de la simulación), en `CARPETA_2025`."""
    d = cargar()
    carpeta = CARPETA_2025 if hasta_2025 else CARPETA
    carpeta.mkdir(parents=True, exist_ok=True)
    if hasta_2025:
        ent = d.fechas < simulacion.INICIO
        d.fechas, d.y, d.peso = d.fechas[ent], d.y[ent], d.peso[ent]
    fechas_cubo = d.brutos["fecha"].values
    i_etq = np.searchsorted(fechas_cubo, d.fechas)

    # 1. gradient boosting con todas las etiquetas
    t = time.time()
    tab = tabla_guardada()
    gb = nuevo_boosting().fit(tab.values[i_etq], d.y, sample_weight=d.peso)
    joblib.dump(gb, carpeta / "boosting.joblib", compress=3)
    log(f"boosting: {tab.shape[1]} rasgos, {len(d.y)} días ({time.time() - t:.0f} s)")

    # 2. CNN: ajuste fino con todas las etiquetas
    t = time.time()
    x_img, norm = imagenes(d)
    red = entrenar_red(x_img, i_etq, d.y, d.peso, torch.load(RUTA_MODELO)["estado"])
    torch.save({"estado": red.state_dict()}, carpeta / "cnn.pt")
    del x_img
    log(f"CNN ({time.time() - t:.0f} s)")

    # 3. reglas físicas
    tab_reglas = reglas.tabla_reglas(d.brutos, tab)
    joblib.dump(reglas.nuevo_modelo().fit(tab_reglas.values[i_etq], d.y, logisticregression__sample_weight=d.peso),
                carpeta / "reglas.joblib")

    # 4. jefe de sala: predicciones de cada año con modelos que no lo habían visto (todas en caché)
    if hasta_2025:
        jefe = simulacion.jefe_de_sala(cargar())
    else:
        dc = ensemble.con_cache(d)
        preds = {m: ensemble.predicciones(dc, m) for m in ensemble.BASES}
        xe = ensemble._entrada([ensemble.exteriores(dc, preds[m]) for m in preds])
        jefe = ensemble.LogisticRegression(C=simulacion.C_JEFE, max_iter=3000).fit(xe, dc.y, sample_weight=dc.peso)
    joblib.dump(jefe, carpeta / "jefe.joblib")

    meta = {
        "entrenado": time.strftime("%Y-%m-%d"),
        "etiquetas": int(len(d.y)), "desde": str(d.fechas.min())[:10], "hasta": str(d.fechas.max())[:10],
        "clases": [int(c) for c in CLASES], "columnas": list(tab.columns), "columnas_reglas": list(tab_reglas.columns),
        "variables_cnn": list(VARIABLES),
        "frecuencias": frecuencias(d.y).round(5).tolist(),
        "normalizacion_cnn": {k: list(v) for k, v in norm.items()},
        "histeresis": HISTERESIS, "c_jefe": simulacion.C_JEFE,
        "validacion": {"por_anos": {"top1": 0.441, "top3": 0.748, "f1_macro": 0.332, "brier": 0.710,
                                    "familia_top1": 0.728, "ece": 0.045},
                       "2026_congelado": {"top1": 0.489, "top3": 0.807, "brier": 0.650, "dias": 88}},
        "versiones": {"sklearn": sklearn.__version__, "torch": torch.__version__, "numpy": np.__version__},
    }
    (carpeta / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    log(f"guardado en {carpeta}")

    # 5. comprobación: el camino de inferencia (rasgos calculados desde los campos) da lo mismo que el de la caché
    final = ModeloFinal.cargar(carpeta)
    trozo = d.brutos.sel(fecha=slice("2026-03-30", "2026-04-19"))
    p_nuevo = final.probabilidades(trozo)
    p_cache = final.probabilidades(trozo, pd.concat([tab, tab_reglas], axis=1).loc[trozo["fecha"].values])
    log(f"inferencia desde campos vs caché (sin los 2 primeros días): "
        f"máx. diferencia {np.abs(p_nuevo[2:] - p_cache[2:]).max():.2e}")
    print(final.mostrar(p_nuevo).assign(fecha=pd.DatetimeIndex(trozo["fecha"].values).strftime("%d/%m"))
          .round(2).to_string(index=False))


if __name__ == "__main__":
    main()
