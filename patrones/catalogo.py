"""Catálogo de los 23 patrones sinópticos de Font (config/patrones.yaml).

Uso:
    from patrones.catalogo import catalogo, buscar
    catalogo()[9].nombre                      # 'Altas presiones sobre el Atlántico y Europa'
    buscar("anticiclón británico escandinavo")  # 16
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

import yaml

RUTA = Path(__file__).resolve().parent.parent / "config" / "patrones.yaml"
N_PATRONES = 23


@dataclass(frozen=True)
class Patron:
    numero: int
    codigo: str
    nombre: str
    alias: tuple[str, ...]
    fecha_ejemplo: date
    hora_ejemplo_utc: int
    meses_frecuentes: tuple[int, ...]
    meses_raros: tuple[int, ...]
    estacion: str
    duracion: str
    resumen: str


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes, guiones y comillas como espacios, espacios simples."""
    t = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn").lower()
    t = re.sub(r"[-‐–—_“”\"«»'.,;:]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@cache
def _yaml(ruta: Path = RUTA) -> dict:
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


@cache
def catalogo(ruta: Path = RUTA) -> dict[int, Patron]:
    """{número: Patron}, validado (23 tipos, números 1-23, nombres y alias sin choques)."""
    pats = {}
    for p in _yaml(ruta)["patrones"]:
        pat = Patron(numero=int(p["numero"]), codigo=p["codigo"], nombre=p["nombre"],
                     alias=tuple(p.get("alias") or ()), fecha_ejemplo=p["fecha_ejemplo"],
                     hora_ejemplo_utc=int(p["hora_ejemplo_utc"]),
                     meses_frecuentes=tuple(p["meses_frecuentes"]), meses_raros=tuple(p["meses_raros"]),
                     estacion=p["estacion"], duracion=p["duracion"], resumen=p["resumen"])
        if pat.numero in pats:
            raise ValueError(f"Patrón {pat.numero} repetido")
        pats[pat.numero] = pat
    if sorted(pats) != list(range(1, N_PATRONES + 1)):
        raise ValueError(f"Se esperaban los patrones 1-{N_PATRONES}: {sorted(pats)}")
    _indice(ruta)  # valida choques de nombres
    return pats


@cache
def _indice(ruta: Path = RUTA) -> dict[str, int]:
    """Nombre o alias normalizado → número."""
    idx: dict[str, int] = {}
    for p in _yaml(ruta)["patrones"]:
        for n in [p["nombre"], *(p.get("alias") or [])]:
            k = normalizar(n)
            if idx.get(k, p["numero"]) != p["numero"]:
                raise ValueError(f"«{n}» apunta a los patrones {idx[k]} y {p['numero']}")
            idx[k] = p["numero"]
    for n in _yaml(ruta).get("canarias") or []:
        if normalizar(n) in idx:
            raise ValueError(f"«{n}» está a la vez en Canarias y en Font")
    return idx


def buscar(nombre: str, ruta: Path = RUTA) -> int | None:
    """Número de patrón de Font para un nombre tal y como aparece en un informe; None si no es de Font."""
    return _indice(ruta).get(normalizar(nombre))


def es_canarias(nombre: str, ruta: Path = RUTA) -> bool:
    return normalizar(nombre) in {normalizar(n) for n in _yaml(ruta).get("canarias") or []}


def especial(nombre: str, ruta: Path = RUTA) -> str | None:
    """'indefinido' o 'transicion' si el nombre es una de esas situaciones; None si no."""
    k = normalizar(nombre)
    for clave, alias in (_yaml(ruta).get("especiales") or {}).items():
        if k in {normalizar(a) for a in alias}:
            return clave
    return None


def regimen(nombre: str, ruta: Path = RUTA) -> str | None:
    """Clave del régimen euroatlántico (nao+, nao-, bloqueo_escandinavo, dorsal_atlantica) o None.
    Las situaciones «indefinido» y «transición» se reconocen con especial()."""
    def clave_regimen(t: str) -> str:   # conserva el signo de la NAO (normalizar quitaría el guion)
        t = re.sub(r"[-‐–—−]", "-", t)
        return normalizar(t.replace("-", " menos ").replace("+", " mas ")).replace(" ", "")

    k = clave_regimen(nombre)
    for clave, alias in (_yaml(ruta).get("regimenes") or {}).items():
        if k in {clave_regimen(a) for a in alias}:
            return clave
    return None
