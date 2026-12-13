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
RUTA_MODELO_FISICO = RAIZ / "modelos" / "cnn_fisica.pt"
RUTA_INFORME = RAIZ / "docs" / "cnn.md"
RUTA_INFORME_FISICO = RAIZ / "docs" / "cnn_fisica.md"
VARIABLES = ("msl", "z500", "t850")
DIM = 64
torch.set_num_threads(8)


def log(m: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


# --- datos ---------------------------------------------------------------------------------------------------------
def canales_fisicos(d: Datos) -> dict[str, np.ndarray]:
    """Lo que un predictor «ve» en el mapa, calculado (como haría OpenCV, con scipy), para que la CNN no tenga que
    aprenderlo con pocas etiquetas:
    - gradiente de MSLP: dónde se aprietan las isobaras (viento);
    - laplaciano de MSLP y de Z500 (∝ vorticidad geostrófica): curvatura ciclónica (+) o anticiclónica (−);
    - dorsal/vaguada en 500 hPa (Z500 menos la media de su latitud);
    - máscaras suavizadas de los centros de alta y de baja detectados (`elementos._extremos`)."""
    from scipy import ndimage

    from patrones.elementos import PROMINENCIA_P, _extremos
    lat = d.brutos["lat"].values
    coslat = np.cos(np.deg2rad(lat))[None, :, None]
    out = {}
    for v in ("msl", "z500"):
        s = ndimage.gaussian_filter(d.brutos[v].values.astype("float64"), sigma=(0, 1, 1), mode="nearest")
        gy, gx = np.gradient(s, axis=1), np.gradient(s, axis=2) / coslat
        if v == "msl":
            out["gradiente_msl"] = np.hypot(gx, gy)
        out[f"laplaciano_{v}"] = np.gradient(gy, axis=1) + np.gradient(gx, axis=2) / coslat
        del s, gy, gx
    z = d.brutos["z500"].values
    out["dorsal"] = z - z.mean(axis=2, keepdims=True)
    msl = d.brutos["msl"].values.astype("float64")
    for nombre, maximo in (("altas", True), ("bajas", False)):
        out[f"mascara_{nombre}"] = ndimage.gaussian_filter(_extremos(msl, maximo, PROMINENCIA_P),
                                                           sigma=(0, 1.5, 1.5), mode="constant")
    return out


def imagenes(d: Datos, fisicos: bool = False) -> tuple[torch.Tensor, dict]:
    """(días, canales, 36, 51) estandarizado por canal con la media y la desviación de 1991-2020. Con `fisicos`,
    a los 3 campos se añaden los 6 canales de `canales_fisicos`."""
    campos = {v: d.brutos[v].values for v in VARIABLES}
    if fisicos:
        campos |= canales_fisicos(d)
    ref = (d.brutos["fecha"].values >= np.datetime64(CLIMA[0])) & (d.brutos["fecha"].values <= np.datetime64(CLIMA[1]))
    norm = {k: (float(c[ref].mean()), float(c[ref].std())) for k, c in campos.items()}
    x = np.stack([((c - norm[k][0]) / norm[k][1]).astype("float32") for k, c in campos.items()], axis=1)
    return torch.from_numpy(x), norm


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

    def __init__(self, canales: int = 3):
        super().__init__()
        self.conv = nn.Sequential(_bloque(canales, 24), nn.MaxPool2d(2), _bloque(24, 48), nn.MaxPool2d(2),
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
    cod = Codificador(x.shape[1])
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


def entrenar_red(x_img: torch.Tensor, ie: np.ndarray, ye: np.ndarray, pe: np.ndarray, inicial: dict | None,
                 epocas: int = 40, semilla: int = 0) -> Clasificador:
    """Entrena la CNN (patrón + familia) con los días `ie` (posiciones en `x_img`) y la devuelve en modo evaluación."""
    fam = torch.as_tensor(familia_de())
    torch.manual_seed(semilla)
    cod = Codificador(x_img.shape[1])
    if inicial is not None:
        cod.load_state_dict(inicial)
    red = Clasificador(cod, int(fam.max()) + 1)
    grupos = [{"params": red.cod.parameters(), "lr": 3e-4 if inicial else 1e-3},
              {"params": list(red.patron.parameters()) + list(red.familia.parameters()), "lr": 1e-3}]
    opt = torch.optim.AdamW(grupos, weight_decay=1e-3)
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
            if len(o) < 2:                      # un lote de 1 día no sirve para la BatchNorm
                continue
            lp, lf = red(aumentar(x_img[ie[o.numpy()]]))
            perdida = ((F.cross_entropy(lp, y[o], weight=peso_clase, reduction="none", label_smoothing=0.1)
                        + 0.5 * F.cross_entropy(lf, fam[y[o]], weight=peso_fam, reduction="none")) * w[o]).mean()
            opt.zero_grad()
            perdida.backward()
            opt.step()
    return red.eval()


def probabilidades(red: Clasificador, x: torch.Tensor, lote: int = 512) -> np.ndarray:
    with torch.no_grad():
        return np.concatenate([torch.softmax(red(x[i:i + lote])[0], 1).numpy() for i in range(0, len(x), lote)])


def ajuste_fino(x_img: torch.Tensor, i_etq: np.ndarray, inicial: dict | None, epocas: int = 40,
                semilla: int = 0):
    """Un Modelo (como los del hito 3) que entrena la CNN con los días de entrenamiento. Los rasgos que recibe son
    las posiciones de los días en el cubo (columna 0)."""
    def modelo(xe, ye, pe, xp):
        red = entrenar_red(x_img, xe[:, 0].astype(int), ye, pe, inicial, epocas, semilla)
        return probabilidades(red, x_img[xp[:, 0].astype(int)])
    return modelo


# --- experimentos --------------------------------------------------------------------------------------------------
def experimentos(d: Datos, x_img: torch.Tensor, cod: Codificador, solo_ajuste: bool = False) -> pd.DataFrame:
    i_etq = np.searchsorted(d.brutos["fecha"].values, d.fechas)
    ang = 2 * np.pi * (pd.DatetimeIndex(d.fechas).dayofyear.values - 1) / 365.25
    z = vectores(cod, x_img)[i_etq]
    xz = np.column_stack([z, np.sin(ang), np.cos(ang)])
    filas = []

    def anotar(nombre: str, p: np.ndarray, t0: float) -> None:
        filas.append({"variante": nombre, **metricas(p, d.y), **metricas_familia(p, d.y)})
        log(f"{nombre:55} " + " ".join(f"{k} {v:.3f}" for k, v in filas[-1].items() if isinstance(v, float))
            + f" ({time.time() - t0:.0f} s)")

    congeladas = [("CNN congelada + centroides AEMET", sin_estacion(centroides_aemet)),
                  ("CNN congelada + logística C=0.1", sin_estacion(logistica(0.1))),
                  ("CNN congelada + jerárquico C=0.1/0.1 + seno/coseno", jerarquico(0.1, 0.1))]
    for nombre, m in congeladas[2:] if solo_ajuste else congeladas:
        t0 = time.time()
        anotar(nombre, por_anos(xz, d, m), t0)
    pos = i_etq[:, None].astype(float)
    estado = {k: v.clone() for k, v in cod.state_dict().items()}
    variantes = [("CNN preentrenada + ajuste fino", estado), ("CNN desde cero (sin preentrenar)", None)]
    for nombre, ini in variantes[:1] if solo_ajuste else variantes:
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


def main(epocas: int = 60, fisicos: bool = False) -> None:
    """`fisicos=True`: CNN con los 6 canales físicos añadidos (preentrenamiento propio, solo ajuste fino)."""
    d = cargar()
    x_img, norm = imagenes(d, fisicos)
    ruta = RUTA_MODELO_FISICO if fisicos else RUTA_MODELO
    log(f"{x_img.shape[1]} canales: {', '.join(norm)}")
    if ruta.exists():
        guardado = torch.load(ruta)
        cod = Codificador(x_img.shape[1])
        cod.load_state_dict(guardado["estado"])
        log(f"codificador cargado de {ruta}")
    else:
        cod = preentrenar(x_img, epocas)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"estado": cod.state_dict(), "normalizacion": norm, "canales": list(norm)}, ruta)
    tabla = experimentos(d, x_img, cod, solo_ajuste=fisicos)
    destino = RUTA_INFORME_FISICO if fisicos else RUTA_INFORME
    texto = informe(d, tabla)
    if fisicos:
        texto = texto.replace("# Hito 4 · Fase 2: CNN", "# Hito 4 · CNN con canales físicos\n\nCanales: "
                              + ", ".join(norm) + f". Preentrenamiento contrastivo de {epocas} épocas. Referencia "
                              "sin canales físicos (`docs/cnn.md`): preentrenada + ajuste fino 35,8 / 63,0 / F1 30,4.")
    destino.write_text(texto)
    log(str(destino))


if __name__ == "__main__":
    main()
