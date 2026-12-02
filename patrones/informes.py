"""Informes operativos semanales de AEMET en aemetblog.es (API de WordPress).

Lógica copiada (no importada) de La Oficina (`app/incendios.py`). Los textos se guardan en caché local
(`datos/cache/aemetblog/`, fuera de git) y se tratan como datos no fiables: solo se leen con expresiones regulares.
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import httpx

API = "https://aemetblog.es/wp-json/wp/v2/posts"
CACHE = Path(__file__).resolve().parent.parent / "datos" / "cache" / "aemetblog"
AGENTE = "sinopticoFont/0.1 (+https://github.com/vrieraj/sinopticoFont)"

MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_RX_SEMANA = re.compile(
    r"\bdel?\s+(\d{1,2})(?:\s+de\s+([a-z]+))?(?:\s+de\s+(\d{4}))?\s+al\s+(\d{1,2})\s+(?:de\s+)?([a-z]+)"
    r"(?:\s+(?:de\s+)?(\d{4}))?", re.I)


def sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def texto_plano(h: str) -> str:
    """HTML → texto en una línea."""
    t = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", h or "")
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"\s+", " ", t).strip()


def semana_de_titulo(titulo: str, publicado: date) -> tuple[date, date] | None:
    """«Informe operativo semanal del 29 de diciembre de 2025 al 4 de enero de 2026» → (2025-12-29, 2026-01-04).
    Sin año, el de la publicación (o el anterior si el mes aún no había llegado)."""
    t = sin_tildes(texto_plano(titulo)).lower()
    m = _RX_SEMANA.search(t)
    if not m:
        return None
    d1, mes1, a1, d2, mes2, a2 = m.groups()
    if mes2 not in MESES or (mes1 and mes1 not in MESES):
        return None
    m2 = MESES[mes2]
    y2 = int(a2) if a2 else (publicado.year if m2 <= publicado.month else publicado.year - 1)
    m1 = MESES[mes1] if mes1 else m2
    y1 = int(a1) if a1 else (y2 if m1 <= m2 else y2 - 1)
    try:
        ini, fin = date(y1, m1, int(d1)), date(y2, m2, int(d2))
    except ValueError:
        return None
    return (ini, fin) if timedelta(0) <= fin - ini <= timedelta(days=10) else None


def descargar(refrescar: bool = False) -> list[dict]:
    """Lista de informes operativos semanales con su texto:
    [{desde, hasta, titulo, enlace, publicado, texto}], ordenada por semana. Caché en CACHE/informes.json."""
    ruta = CACHE / "informes.json"
    if ruta.exists() and not refrescar:
        return json.loads(ruta.read_text(encoding="utf-8"))
    out, pagina = [], 1
    with httpx.Client(headers={"User-Agent": AGENTE}, timeout=60, follow_redirects=True) as cli:
        while pagina <= 20:
            r = cli.get(API, params={"search": "informe operativo", "per_page": 100, "page": pagina,
                                     "_fields": "date,modified,link,title,content"})
            if r.status_code == 400 and pagina > 1:     # rest_post_invalid_page_number: no hay más
                break
            r.raise_for_status()
            lote = r.json()
            for p in lote:
                titulo = texto_plano((p.get("title") or {}).get("rendered") or "")
                if "operativo" not in titulo.lower():
                    continue
                pub = date.fromisoformat(p["date"][:10])
                sem = semana_de_titulo(titulo, pub)
                if not sem:
                    continue
                out.append({"desde": sem[0].isoformat(), "hasta": sem[1].isoformat(), "titulo": titulo,
                            "enlace": p.get("link"), "publicado": pub.isoformat(),
                            "modificado": (p.get("modified") or "")[:10],
                            "texto": texto_plano((p.get("content") or {}).get("rendered") or "")})
            if len(lote) < 100 or int(r.headers.get("x-wp-totalpages") or pagina) <= pagina:
                break
            pagina += 1
    out.sort(key=lambda i: (i["desde"], i["publicado"]))
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    tmp.replace(ruta)
    return out
