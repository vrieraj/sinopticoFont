"""Hito 4, fase 2: CNN pequeña que «lee» el mapa (anticiclones, bajas, dorsales y dónde están).

Entrada: cada día es una imagen de 3 canales (MSLP, Z500, T850 brutos, estandarizados por canal) de 36 × 51.

1. Preentrenamiento contrastivo (sin etiquetas, los ~21.500 días de ERA5): dos versiones del mismo día, algo
   desplazadas (±2 puntos), con ruido y con la intensidad retocada, deben dar vectores parecidos; días distintos,
   vectores distintos (pérdida NT-Xent, como SimCLR). La red aprende a reconocer estructuras sin saber de patrones.
2. Evaluación, validando por años como en el hito 3:
   a) vector de la CNN congelada + los mismos clasificadores que con la PCA (centroides de AEMET, logística,
      jerárquico): compara directamente «CNN frente a PCA» como forma de resumir el mapa;
   b) ajuste fino con las etiquetas de AEMET (patrón + familia como tarea auxiliar), partiendo del preentrenamiento;
   c) lo mismo desde cero (sin preentrenar), para ver cuánto aporta el preentrenamiento.

Modelo guardado: `modelos/cnn_contrastivo.pt`. Informe: `docs/cnn.md`.

Uso: python -I -c "import sys; sys.path.insert(0, '.'); from patrones.cnn import main; main()"
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch import nn

from patrones.era5 import RAIZ
from patrones.familias import familia_de, jerarquico, logistica, metricas_familia, sin_estacion
from patrones.linea_base import CLASES, CLIMA, Datos, _md, cargar, centroides_aemet, metricas, por_anos

RUTA_MODELO = RAIZ / "modelos" / "cnn_contrastivo.pt"
RUTA_INFORME = RAIZ / "docs" / "cnn.md"
VARIABLES = ("msl", "z500", "t850")
DIM = 64
torch.set_num_threads(8)


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


# --- datos ---------------------------------------------------------------------------------------------------------
def imagenes(d: Datos) -> tuple[torch.Tensor, dict]:
    """(días, 3, 36, 51) estandarizado por canal con la media y la desviación de 1991-2020."""
    ref = d.brutos.sel(fecha=slice(*CLIMA))
    norm = {v: (float(ref[v].mean()), float(ref[v].std())) for v in VARIABLES}
    x = np.stack([(d.brutos[v].values - norm[v][0]) / norm[v][1] for v in VARIABLES], axis=1)
    return torch.from_numpy(x.astype("float32")), norm


def aumentar(x: torch.Tensor, desplazamiento: float = 2.0, ruido: float = 0.1, escala: float = 0.05) -> torch.Tensor:
    """Desplazamiento aleatorio de hasta ±2 puntos (bordes replicados), ruido y retoque de intensidad por canal."""
    n, _, h, w = x.shape
    t = (torch.rand(n, 2) * 2 - 1) * desplazamiento
    theta = torch.zeros(n, 2, 3)
    theta[:, 0, 0] = theta[:, 1, 1] = 1
    theta[:, 0, 2], theta[:, 1, 2] = 2 * t[:, 0] / w, 2 * t[:, 1] / h
    rejilla = F.affine_grid(theta, list(x.shape), align_corners=False)
    y = F.grid_sample(x, rejilla, padding_mode="border", align_corners=False)
    y = y * (1 + escala * (torch.rand(n, x.shape[1], 1, 1) * 2 - 1))
    return y + ruido * torch.randn_like(y)


# --- red -----------------------------------------------------------------------------------------------------------
def _bloque(a: int, b: int) -> nn.Sequential:
    return nn.Sequential(nn.Conv2d(a, b, 3, padding=1), nn.BatchNorm2d(b), nn.ReLU(),
                         nn.Conv2d(b, b, 3, padding=1), nn.BatchNorm2d(b), nn.ReLU())


class Codificador(nn.Module):
    """36 × 51 → 18 × 25 → 9 × 12 → 4 × 6 (se conserva dónde está cada estructura) → vector de 64."""

    def __init__(self):
        super().__init__()
        self.conv = nn.Sequential(_bloque(3, 24), nn.MaxPool2d(2), _bloque(24, 48), nn.MaxPool2d(2),
                                  _bloque(48, 48), nn.AdaptiveAvgPool2d((4, 6)))
        self.fc = nn.Sequential(nn.Flatten(), nn.Dropout(0.2), nn.Linear(48 * 4 * 6, DIM))

    def forward(self, x):
        return self.fc(self.conv(x))


def nt_xent(z1: torch.Tensor, z2: torch.Tensor, t: float = 0.1) -> torch.Tensor:
    """Cada vector debe reconocer a su pareja (el mismo día, otra versión) entre todos los del lote."""
    z = F.normalize(torch.cat([z1, z2]), dim=1)
    sim = z @ z.T / t
    sim.fill_diagonal_(-1e9)
    n = len(z1)
    objetivo = torch.cat([torch.arange(n, 2 * n), torch.arange(0, n)])
    return F.cross_entropy(sim, objetivo)


def preentrenar(x: torch.Tensor, epocas: int = 60, lote: int = 256, semilla: int = 0) -> Codificador:
    torch.manual_seed(semilla)
    cod = Codificador()
    cabeza = nn.Sequential(nn.Linear(DIM, DIM), nn.ReLU(), nn.Linear(DIM, DIM))
    opt = torch.optim.AdamW(list(cod.parameters()) + list(cabeza.parameters()), lr=1e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epocas)
    log(f"preentrenamiento: {sum(p.numel() for p in cod.parameters())} parámetros, {len(x)} días, {epocas} épocas")
    for ep in range(epocas):
        cod.train()
        orden, total = torch.randperm(len(x)), 0.0
        for i in range(0, len(x) - lote + 1, lote):
            b = x[orden[i:i + lote]]
            perdida = nt_xent(cabeza(cod(aumentar(b))), cabeza(cod(aumentar(b))))
            opt.zero_grad()
            perdida.backward()
            opt.step()
            total += perdida.item()
        sched.step()
        if ep % 5 == 0 or ep == epocas - 1:
            log(f"  época {ep + 1}: pérdida {total / (len(x) // lote):.3f}")
    return cod


@torch.no_grad()
def vectores(cod: Codificador, x: torch.Tensor) -> np.ndarray:
    cod.eval()
    return torch.cat([cod(x[i:i + 1024]) for i in range(0, len(x), 1024)]).numpy()


# --- ajuste fino con etiquetas -------------------------------------------------------------------------------------
class Clasificador(nn.Module):
    def __init__(self, cod: Codificador, n_familias: int):
        super().__init__()
        self.cod = cod
        self.patron = nn.Linear(DIM, len(CLASES))
        self.familia = nn.Linear(DIM, n_familias)

    def forward(self, x):
        z = F.relu(self.cod(x))
        return self.patron(z), self.familia(z)


def ajuste_fino(x_img: torch.Tensor, i_etq: np.ndarray, inicial: dict | None, epocas: int = 40,
                semilla: int = 0):
    """Un Modelo (como los del hito 3) que entrena la CNN con los días de entrenamiento. Los rasgos que recibe son
    las posiciones de los días en el cubo (columna 0)."""
    fam = torch.as_tensor(familia_de())

    def modelo(xe, ye, pe, xp):
        torch.manual_seed(semilla)
        cod = Codificador()
        if inicial is not None:
            cod.load_state_dict(inicial)
        red = Clasificador(cod, int(fam.max()) + 1)
        grupos = [{"params": red.cod.parameters(), "lr": 3e-4 if inicial else 1e-3},
                  {"params": list(red.patron.parameters()) + list(red.familia.parameters()), "lr": 1e-3}]
        opt = torch.optim.AdamW(grupos, weight_decay=1e-3)
        ie, ip = xe[:, 0].astype(int), xp[:, 0].astype(int)
        y = torch.as_tensor(ye - 1)
        w = torch.as_tensor(pe, dtype=torch.float32)
        frec = torch.bincount(y, minlength=len(CLASES)).float()
        peso_clase = torch.where(frec > 0, frec.sum() / (len(CLASES) * frec.clamp(min=1)), torch.zeros(()))
        peso_clase = peso_clase.clamp(max=5)
        frec_f = torch.bincount(fam[y], minlength=int(fam.max()) + 1).float()
        peso_fam = frec_f.sum() / (len(frec_f) * frec_f.clamp(min=1))
        for _ in range(epocas):
            red.train()
            orden = torch.randperm(len(ie))
            for i in range(0, len(ie), 64):
                o = orden[i:i + 64]
                lp, lf = red(aumentar(x_img[ie[o]]))
                perdida = ((F.cross_entropy(lp, y[o], weight=peso_clase, reduction="none", label_smoothing=0.1)
                            + 0.5 * F.cross_entropy(lf, fam[y[o]], weight=peso_fam, reduction="none")) * w[o]).mean()
                opt.zero_grad()
                perdida.backward()
                opt.step()
        red.eval()
        with torch.no_grad():
            return torch.softmax(red(x_img[ip])[0], 1).numpy()
    return modelo


# --- experimentos --------------------------------------------------------------------------------------------------
def experimentos(d: Datos, x_img: torch.Tensor, cod: Codificador) -> pd.DataFrame:
    i_etq = np.searchsorted(d.brutos["fecha"].values, d.fechas)
    ang = 2 * np.pi * (pd.DatetimeIndex(d.fechas).dayofyear.values - 1) / 365.25
    z = vectores(cod, x_img)[i_etq]
    xz = np.column_stack([z, np.sin(ang), np.cos(ang)])
    filas = []

    def anotar(nombre: str, p: np.ndarray, t0: float) -> None:
        filas.append({"variante": nombre, **metricas(p, d.y), **metricas_familia(p, d.y)})
        log(f"{nombre:55} " + " ".join(f"{k} {v:.3f}" for k, v in filas[-1].items() if isinstance(v, float))
            + f" ({time.time() - t0:.0f} s)")

    for nombre, m in [("CNN congelada + centroides AEMET", sin_estacion(centroides_aemet)),
                      ("CNN congelada + logística C=0.1", sin_estacion(logistica(0.1))),
                      ("CNN congelada + jerárquico C=0.1/0.1 + seno/coseno", jerarquico(0.1, 0.1))]:
        t0 = time.time()
        anotar(nombre, por_anos(xz, d, m), t0)
    pos = i_etq[:, None].astype(float)
    estado = {k: v.clone() for k, v in cod.state_dict().items()}
    for nombre, ini in [("CNN preentrenada + ajuste fino", estado), ("CNN desde cero (sin preentrenar)", None)]:
        t0 = time.time()
        anotar(nombre, por_anos(pos, d, ajuste_fino(x_img, i_etq, ini)), t0)
    return pd.DataFrame(filas)


def informe(d: Datos, tabla: pd.DataFrame) -> str:
    t = tabla.copy()
    for c in ("top1", "top3", "f1_macro", "familia_top1"):
        t[c] = (100 * t[c]).round(1)
    t["brier"] = t["brier"].round(3)
    return "\n".join([
        "# Hito 4 · Fase 2: CNN", "",
        f"Generado por `patrones/cnn.py`. {len(d.y)} días de AEMET, validación por años. Referencias: PCA + "
        "jerárquico 33,8 % top-1 / 60,3 % top-3 / Brier 0,812 / familia 70,3 % (`docs/familias.md`).", "",
        _md(t), "",
    ])


def main(epocas: int = 60) -> None:
    d = cargar()
    x_img, norm = imagenes(d)
    if RUTA_MODELO.exists():
        guardado = torch.load(RUTA_MODELO)
        cod = Codificador()
        cod.load_state_dict(guardado["estado"])
        log(f"codificador cargado de {RUTA_MODELO}")
    else:
        cod = preentrenar(x_img, epocas)
        RUTA_MODELO.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"estado": cod.state_dict(), "normalizacion": norm, "variables": VARIABLES}, RUTA_MODELO)
    tabla = experimentos(d, x_img, cod)
    RUTA_INFORME.write_text(informe(d, tabla))
    log(str(RUTA_INFORME))


if __name__ == "__main__":
    main()
