"""Extractor de etiquetas diarias (patrón de Font y régimen euroatlántico) de los informes operativos de AEMET.

Cada informe describe la semana de lunes a domingo, por ejemplo:
    «El marco sinóptico predominante sobre la Península y Baleares comenzó con el patrón denominado “depresión del
    golfo de Cádiz” el lunes y martes, siguió con una “circulación ondulada a bajas latitudes” desde el miércoles
    hasta el viernes y terminó con el patrón de nombre “anticiclón Atlántico-Mediterráneo” el sábado y domingo.»

Método (determinista):
  1. Se aísla el tramo de texto de cada secuencia (Font: «marco sinóptico… Península y Baleares» hasta Canarias o
     el pie de figura; régimen: «régimen euroatlántico…»).
  2. En el tramo normalizado se buscan, en orden, los tipos (nombres del catálogo, sin depender de las comillas) y
     las situaciones especiales (transición, indefinido).
  3. Los días que siguen a cada tipo (hasta el siguiente) son los suyos; sin días, el primero se queda los
     anteriores, el último los restantes y uno solo, la semana entera.
  4. Transición → destino = siguiente tipo concreto de la secuencia; sin él, indefinido.
Si los 7 días no quedan cubiertos una sola vez, el informe se marca para revisión (Groq o el experto).
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cache
from pathlib import Path

from .catalogo import _yaml, catalogo, normalizar

DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
_D = "(" + "|".join(DIAS) + ")"
RUTA_CSV = Path(__file__).resolve().parent.parent / "datos" / "etiquetas.csv"
COLUMNAS = ["fecha", "patron", "patron_destino", "regimen", "regimen_destino", "origen", "peso", "enlace", "notas"]
PESO_DIARIO = 1.0      # el informe da el día explícitamente
PESO_SEMANAL = 0.5     # un solo tipo para la semana sin detalle de días


# ------------------------------------------------------------------------------------------------ vocabulario
@cache
def _vocabulario() -> dict[str, list[tuple[str, str]]]:
    """{'font': [(nombre normalizado, etiqueta)], 'regimen': [...]}; etiqueta = '1'..'23', clave de régimen,
    'indefinido', 'transicion' o 'canarias' (para descartar). Ordenado del nombre más largo al más corto."""
    y = _yaml()
    especiales = [(normalizar(a), k) for k, al in y["especiales"].items() for a in al]
    especiales += [("situacion indefinida", "indefinido"), ("tipo indefinido", "indefinido"),
                   ("regimen indefinido", "indefinido"), ("situaciones indefinidas", "indefinido"),
                   ("indefinidas", "indefinido"), ("indefinidos", "indefinido"), ("transiciones", "transicion")]
    font = [(normalizar(n), str(p.numero)) for p in catalogo().values() for n in (p.nombre, *p.alias)]
    font += [(normalizar(n), "canarias") for n in y.get("canarias") or []]
    reg = [(_norm_regimen(a), k) for k, al in y["regimenes"].items() for a in al]
    reg += [("anticiclon de bloqueo", "bloqueo_escandinavo")]
    orden = lambda lst: sorted(set(lst), key=lambda x: -len(x[0]))  # noqa: E731
    return {"font": orden(font + especiales), "regimen": orden(reg + especiales)}


def _norm_regimen(t: str) -> str:
    """Normaliza conservando el signo de la NAO («NAO –» → «nao menos»)."""
    t = re.sub(r"(?i)\bnao\s*[-‐–—−]", "nao menos ", t)
    t = re.sub(r"(?i)\bnao\s*\+", "nao mas ", t)
    return normalizar(t)


# ------------------------------------------------------------------------------------------------ tramos
_FIN_FRASE = re.compile(r"(?<=[a-záéíóúñ0-9”\"»)])\s?\.\s*(?=[A-ZÁÉÍÓÚ¿«“\"])")
_INI = {
    "font": re.compile(r"marco sin[oó]ptico|clasificaci[oó]n de Font|[Tt]ipos? de Font|patr[oó]n sin[oó]ptico|"
                       r"situaci[oó]n sin[oó]ptica de la semana|entorno (?:sin[oó]ptico|peninsular)|marco geogr[aá]fico|"
                       r"(?:sobre|en) (?:la )?Pen[ií]nsula (?:Ib[eé]rica )?y Baleares", re.I),
    "regimen": re.compile(r"r[eé]gimen(?:es)?\b[^.]{0,40}euro.?\s?atl[aá]ntic|ventana euro.?\s?atl[aá]ntica", re.I),
}
# frases que ya no son de la secuencia
_FUERA = {
    "font": re.compile(r"archipi[eé]lago|Canarias|\bpanel\b|ejemplo (?:modelo )?del (?:patr[oó]n|tipo)|"
                       r"Situaci[oó]n sin[oó]ptica dominante en|r[eé]gimen(?:es)? euro.?\s?atl[aá]ntic|"
                       r"Patrones sin[oó]pticos definidos|\bfiguras?\b", re.I),
    "regimen": re.compile(r"Pen[ií]nsula|marco sin[oó]ptico|\bFont\b|archipi[eé]lago|Canarias|Reg[ií]menes euro|"
                          r"\bpanel\b|\bimagen\b|izquierda|derecha|tipo de r[eé]gimen que|Imagen", re.I),
}
_CABECERA_FONT = re.compile(r"Pen[ií]nsula|Font|marco|entorno", re.I)


def _frases(texto: str) -> list[tuple[int, str]]:
    out, ini = [], 0
    for m in _FIN_FRASE.finditer(texto):
        out.append((ini, texto[ini:m.start() + 1]))
        ini = m.end()
    out.append((ini, texto[ini:]))
    return out


def candidatos(texto: str, que: str) -> list[str]:
    """Tramos posibles con la secuencia de la semana, en orden de aparición."""
    # fuera los paréntesis (referencias a figuras, siglas), salvo los que dan días: «“dorsal atlántica” (lunes)»
    texto = re.sub(r"\(([^()]{0,200})\)",
                   lambda m: m.group(1) if _unidades(normalizar(m.group(1))) else " ", texto)
    frases = _frases(texto)
    out = []
    for k, (_, f) in enumerate(frases):
        ini = _INI[que].search(f)
        if not ini:
            continue
        fuera = next((m for m in _FUERA[que].finditer(f) if m.start() > ini.start()), None)
        if fuera:
            f = f[: fuera.start()]
        if ini.start() > 120:          # frase mal cortada (sin punto delante): empezar en la fórmula de inicio
            f = f[ini.start():]
        trozo = [f]
        for _, g in frases[k + 1: k + 5]:
            m = _FUERA[que].search(g)
            if m:
                if m.start() > 0 and que == "font":
                    trozo.append(g[: m.start()])
                break
            if que == "regimen" and not re.search(r"\b(?:lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|"
                                                  r"domingo|semana|d[ií]as)\b", g, re.I):
                break
            trozo.append(g)
        out.append(" ".join(trozo))
    return out


def tramo(texto: str, que: str) -> str | None:
    """Fragmento del informe con la secuencia de la semana (que = 'font' | 'regimen'): el primer candidato que
    cubre la semana sin contradicciones; si ninguno, el primero con algún tipo."""
    mejor, nota = None, None
    for frag in candidatos(texto, que):
        items = [i for i in _items(frag, que) if i.etiqueta != "canarias"]
        if not any(i.etiqueta not in ("transicion", "indefinido") for i in items):
            continue
        prob = analizar(frag, que).problema
        if not prob:
            return frag
        n = len(prob.split(";"))
        if nota is None or n < nota:
            mejor, nota = frag, n
    return mejor


# ------------------------------------------------------------------------------------------------ análisis
@dataclass
class Item:
    etiqueta: str
    ini: int
    fin: int
    dias: list[int] = field(default_factory=list)


FRASE = "zzfrase"


def _normal(frag: str, que: str) -> str:
    """Texto normalizado con las fronteras de frase marcadas («zzfrase»)."""
    frag = _FIN_FRASE.sub(f" {FRASE} ", frag)
    t = _norm_regimen(frag) if que == "regimen" else normalizar(frag)
    t = re.sub(rf"\b{_D}(y|e)\b", r"\1 \2", t)          # «juevesy concluyó»
    t = re.sub(rf"\b{_D} \d{{1,2}}\b", r"\1", t)           # «lunes 23» → «lunes»
    return f" {t} "


def _items(frag: str, que: str) -> list[Item]:
    t = _normal(frag, que)
    ocupado = [False] * len(t)
    out = []
    for nombre, et in _vocabulario()[que]:
        for m in re.finditer(rf"(?<= ){re.escape(nombre)}(?= )", t):
            if any(ocupado[m.start():m.end()]):
                continue
            ocupado[m.start():m.end()] = [True] * (m.end() - m.start())
            out.append(Item(et, m.start(), m.end()))
    out.sort(key=lambda i: i.ini)
    return out


@dataclass
class Unidad:
    """Expresión de días en el texto normalizado: tipo 'dias' (lista cerrada) o 'hasta' (hasta el día d)."""
    ini: int
    fin: int
    dias: list[int]
    tipo: str = "dias"


def _unidades(t: str, base: int = 0) -> list[Unidad]:
    t = re.sub(r"\bfin de semana\b", "sabado y domingo", t)   # mismo largo no garantizado: solo para días
    out: list[Unidad] = []
    usado = [False] * len(t)

    def marcar(m):
        usado[m.start():m.end()] = [True] * (m.end() - m.start())

    for m in re.finditer(rf"\b(?:entre\s+(?:el\s+)?{_D}\s+y\s+(?:el\s+)?{_D}|{_D}\s+(?:a|al|hasta(?:\s+el)?|"
                         rf"y\s+hasta(?:\s+el)?)\s+{_D})\b", t):
        g = [x for x in m.groups() if x]
        a, b = DIAS.index(g[0]), DIAS.index(g[1])
        if a <= b:
            out.append(Unidad(base + m.start(), base + m.end(), list(range(a, b + 1))))
            marcar(m)
    for m in re.finditer(rf"\b(un|dos|tres|cuatro|cinco|seis) dias? hasta\s+(?:el\s+)?{_D}\b", t):
        if not any(usado[m.start():m.end()]):
            fin = DIAS.index(m.group(2))
            out.append(Unidad(base + m.start(), base + m.end(),
                              list(range(max(fin - _NUMEROS[m.group(1)] + 1, 0), fin + 1))))
            marcar(m)
    for m in re.finditer(rf"\ba partir del\s+{_D}\b", t):
        if not any(usado[m.start():m.end()]):
            out.append(Unidad(base + m.start(), base + m.end(), list(range(DIAS.index(m.group(1)), 7))))
            marcar(m)
    for m in re.finditer(rf"\bhasta\s+(?:el\s+)?{_D}\b", t):
        if not any(usado[m.start():m.end()]):
            out.append(Unidad(base + m.start(), base + m.end(), [DIAS.index(m.group(1))], "hasta"))
            marcar(m)
    for m in re.finditer(rf"\b{_D}\b", t):
        if not any(usado[m.start():m.end()]):
            out.append(Unidad(base + m.start(), base + m.end(), [DIAS.index(m.group(1))]))
    return sorted(out, key=lambda u: u.ini)


def _resolver(unidades: list[Unidad]) -> list[int]:
    """Días de un conjunto de unidades: «el jueves … hasta el domingo» → jueves a domingo."""
    dias = sorted({d for u in unidades if u.tipo == "dias" for d in u.dias})
    for u in unidades:
        if u.tipo == "hasta":
            desde = min(dias) if dias else 0
            dias = sorted(set(dias) | set(range(desde, u.dias[0] + 1)))
    return dias


def _dias_en(t: str) -> list[int]:
    """Días de la semana mencionados en un trozo de texto normalizado (rangos incluidos)."""
    return _resolver(_unidades(t))


@dataclass
class Secuencia:
    dias: dict[int, tuple[str, str]]          # día 0-6 → (etiqueta, destino)
    peso: float
    problema: str = ""
    aviso: str = ""


def _fusionar(items: list[Item], t: str) -> list[Item]:
    """Une tipos iguales seguidos sin días entre medias («situación indefinida, sin régimen»)."""
    out: list[Item] = []
    for it in items:
        if out and out[-1].etiqueta == it.etiqueta and not _dias_en(t[out[-1].fin:it.ini]):
            out[-1].fin = it.fin
        else:
            out.append(it)
    return out


def _huecos(items: list[Item], t: str) -> list[str]:
    """Texto entre tipos: huecos[0] antes del primero, huecos[k+1] detrás del k-ésimo."""
    cortes = [0] + [x for i in items for x in (i.ini, i.fin)] + [len(t)]
    return [t[cortes[2 * k]:cortes[2 * k + 1]] for k in range(len(items) + 1)]


def _asignar(items: list[Item], t: str, modo: str) -> list[list[int]]:
    """Días de cada tipo. modo 'detras': los días que siguen al tipo; 'delante': los que lo preceden; 'frase': los
    de detrás, salvo los que van tras un punto y antes del tipo siguiente (son de ese)."""
    h = _huecos(items, t)
    n = len(items)
    if modo == "cercania":
        grupos: list[list[Unidad]] = [[] for _ in range(n)]
        for u in _unidades(t):
            def distancia(it: Item) -> float:
                a, b = (u.fin, it.ini) if u.fin <= it.ini else (it.fin, u.ini)
                trozo = t[a:b]
                return len(trozo.split()) + 30 * trozo.count(FRASE) + (0.5 if u.fin <= it.ini else 0)
            k = min(range(n), key=lambda i: distancia(items[i]))
            grupos[k].append(u)
        return [_resolver(g) for g in grupos]
    if modo == "detras":
        return [_dias_en(h[k + 1]) or (_dias_en(h[0]) if k == 0 else []) for k in range(n)]
    if modo == "delante":
        return [_dias_en(h[k]) for k in range(n)]
    detras, delante = [[] for _ in range(n)], [[] for _ in range(n)]
    delante[0] = _dias_en(h[0])
    for k in range(n):
        g = h[k + 1]
        if FRASE in g and k + 1 < n:
            a, b = g.rsplit(FRASE, 1)
            detras[k], delante[k + 1] = _dias_en(a), _dias_en(b)
        else:
            detras[k] = _dias_en(g)
    return [detras[k] or delante[k] for k in range(n)]


_NUMEROS = {"un": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6}


def _duracion(t: str, siguientes: bool = False) -> int | None:
    """«dos días de transición» (delante del tipo) o «… los tres días siguientes» (detrás)."""
    rx = (r"\blos (un|dos|tres|cuatro|cinco|seis) dias siguientes\b" if siguientes else
          r"\b(un|dos|tres|cuatro|cinco|seis) (?:nuev[oa]s )?(?:dias?|situaciones)\b(?!.*\b(?:dias?|situaciones)\b)")
    m = re.search(rx, t)
    return _NUMEROS[m.group(1)] if m else None


def _completar(items: list[Item], dias: list[list[int]], t: str) -> tuple[list[list[int]], float, list[str]]:
    """Rellena tipos sin días (el primero, los anteriores; el último, los restantes; uno solo, la semana)."""
    dias = [list(d) for d in dias]
    notas = []
    resto = re.compile(r"\bresto de (?:la )?semana|\bresto de (?:los )?dias\b|\bel resto\b")
    toda = re.compile(r"\btoda la semana\b|\btoda esta semana\b|\bdurante la semana\b")
    h = _huecos(items, t)
    peso = PESO_DIARIO
    if len(items) == 1 and not dias[0]:
        if not toda.search(t):
            peso = PESO_SEMANAL
        return [list(range(7))], peso, notas
    # tipo sin días con duración («dos días de transición», «durante cuatro días», «los tres días siguientes»)
    for k in range(len(items)):
        n = _duracion(h[k][-45:]) or _duracion(h[k + 1][:35], siguientes=True)
        if dias[k] or not n:
            continue
        antes = max((d for x in dias[:k] for d in x), default=None)
        despues = min((d for x in dias[k + 1:] for d in x), default=None)
        if antes is not None:
            dias[k] = list(range(antes + 1, min(antes + 1 + n, 7)))
        elif despues is not None:
            dias[k] = list(range(max(despues - n, 0), despues))
    # tipo intermedio sin días: los libres entre el anterior y el siguiente
    for k in range(1, len(items) - 1):
        if not dias[k]:
            antes = max((d for x in dias[:k] for d in x), default=None)
            despues = min((d for x in dias[k + 1:] for d in x), default=None)
            if antes is not None and despues is not None:
                dias[k] = list(range(antes + 1, despues))
    for k in range(len(items)):
        if dias[k]:
            continue
        asignados = {d for x in dias for d in x}
        if k == len(items) - 1 or resto.search(h[k + 1]):
            desde = max(asignados) + 1 if asignados else 0
            dias[k] = [d for d in range(desde, 7) if d not in asignados]
        elif k == 0:
            sig = min((d for x in dias[1:] for d in x), default=7)
            dias[k] = list(range(0, sig))
    # si la semana acaba sin tipo, el último sigue hasta el domingo solo si el texto lo dice; si no, esos días se
    # quedan sin etiqueta (muchos informes dicen «de lunes a sábado» y no hablan del domingo)
    asignados = {d for x in dias for d in x}
    if asignados and max(asignados) < 6:
        k = max(range(len(items)), key=lambda i: max(dias[i], default=-1))
        if _HASTA_EL_FINAL.search(h[k + 1]):
            dias[k] += range(max(asignados) + 1, 7)
            notas.append(f"{items[k].etiqueta} se prolonga hasta el domingo (lo dice el texto)")
        else:
            notas.append("sin tipo desde el " + DIAS[max(asignados) + 1])
    return dias, peso, notas


_HASTA_EL_FINAL = re.compile(r"\b(?:hasta el final de (?:la )?semana|finalizo la semana|resto de (?:la )?semana|"
                             r"perdurando|hasta el fin de semana|termino la semana)\b")


def _validar(items: list[Item], dias: list[list[int]]) -> list[str]:
    prob, vistos = [], {}
    for it, ds in zip(items, dias):
        if not ds:
            prob.append(f"{it.etiqueta} sin días")
        for d in ds:
            if d in vistos and vistos[d] != it.etiqueta:
                prob.append(f"{DIAS[d]} doble ({vistos[d]} y {it.etiqueta})")
            vistos.setdefault(d, it.etiqueta)
    faltan = [DIAS[d] for d in range(7) if d not in vistos]
    if vistos and faltan and all(d > max(vistos) for d in (DIAS.index(x) for x in faltan)):
        faltan = []       # final de semana sin tipo: aviso (en _completar), no error
    if faltan:
        prob.append("faltan " + ", ".join(faltan))
    return prob


def analizar(frag: str, que: str) -> Secuencia:
    """Asigna una etiqueta a cada día de la semana a partir del tramo de texto."""
    t = _normal(frag, que)
    items = _fusionar([i for i in _items(frag, que) if i.etiqueta != "canarias"], t)
    if not items:
        return Secuencia({}, 0, "sin tipos")
    # Orden de preferencia de las lecturas, medido sobre las semanas en que varias encajan pero discrepan (revisión
    # del 02/12/2026): «frase» casi siempre acierta; si no encaja, «delante» (7 aciertos) antes que «cercania» (2).
    mejor, validas = None, []
    for modo in ("frase", "delante", "cercania", "detras"):
        dias, peso, notas = _completar(items, _asignar(items, t, modo), t)
        prob = _validar(items, dias)
        if mejor is None or len(prob) < len(mejor[3]):
            mejor = (dias, peso, notas, prob)
        if not prob:
            validas.append(dias)
    dias_items, peso, notas, prob = mejor
    if any(v != validas[0] for v in validas[1:]):
        notas = notas + ["el texto admite varias lecturas de los días (elegida la preferente)"]
    out: dict[int, tuple[str, str]] = {}
    for k, (it, ds) in enumerate(zip(items, dias_items)):
        etiqueta, destino = it.etiqueta, ""
        if etiqueta == "transicion":
            sig = next((i.etiqueta for i in items[k + 1:] if i.etiqueta not in ("transicion", "indefinido")), None)
            if sig:
                destino = sig
            else:
                etiqueta = "indefinido"
        for d in ds:
            out.setdefault(d, (etiqueta, destino))
    return Secuencia(out, peso, "; ".join(prob), "; ".join(notas))


# ------------------------------------------------------------------------------------------------ informes → filas
@dataclass
class Resultado:
    informe: dict
    font: Secuencia | None
    regimen: Secuencia | None

    @property
    def problemas(self) -> str:
        p = []
        for nombre, s in (("font", self.font), ("régimen", self.regimen)):
            if s is None:
                p.append(f"{nombre}: no encontrado")
            elif s.problema:
                p.append(f"{nombre}: {s.problema}")
        return " | ".join(p)


RUTA_CORRECCIONES = Path(__file__).resolve().parent.parent / "config" / "correcciones_etiquetas.yaml"


@cache
def correcciones(ruta: Path = RUTA_CORRECCIONES) -> dict[str, dict]:
    """{lunes ISO: {font: [7], regimen: [7], peso, nota…}} validado contra el catálogo."""
    import yaml
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    validos_font = {str(n) for n in catalogo()} | {"indefinido"}
    validos_reg = set(_yaml()["regimenes"]) | {"indefinido"}
    out = {}
    for clave, c in (datos or {}).items():
        clave = str(clave)
        lunes = str(c.get("lunes", clave))
        if date.fromisoformat(lunes).weekday() != 0:
            raise ValueError(f"Corrección {clave}: {lunes} no es lunes (use «lunes:» si el título trae mal la fecha)")
        c["lunes"] = lunes
        for que, validos in (("font", validos_font), ("regimen", validos_reg)):
            if que not in c:
                continue
            c[que] = ["" if v is None else str(v) for v in c[que]]
            if len(c[que]) != 7:
                raise ValueError(f"Corrección {lunes} {que}: hacen falta 7 días")
            for v in c[que]:
                if v and v.removeprefix("t>") not in validos:
                    raise ValueError(f"Corrección {lunes} {que}: valor desconocido «{v}»")
        out[clave] = c
    return out


def _secuencia_corregida(valores: list[str], peso: float | None) -> Secuencia:
    dias = {}
    for d, v in enumerate(valores):
        if v.startswith("t>"):
            dias[d] = ("transicion", v[2:])
        elif v:
            dias[d] = (v, "")
    return Secuencia(dias, PESO_DIARIO if peso is None else float(peso), "", "corregido a mano")


def lunes_de(informe: dict) -> date:
    """Lunes de la semana del informe (el de la corrección si el título trae mal la fecha)."""
    c = correcciones().get(informe["desde"])
    if c:
        return date.fromisoformat(c["lunes"])
    d = date.fromisoformat(informe["desde"])
    return d - timedelta(days=d.weekday())


def extraer(informe: dict) -> Resultado:
    txt = informe["texto"]
    corr = correcciones().get(informe["desde"]) or correcciones().get(lunes_de(informe).isoformat(), {})
    res = []
    for que in ("font", "regimen"):
        if que in corr:
            s = _secuencia_corregida(corr[que], corr.get(f"peso_{que}", corr.get("peso")))
            nota = corr.get(f"nota_{que}") or corr.get("nota") or ""
            s.aviso = "corregido a mano" + (f": {nota}" if nota else "")
            res.append(s)
            continue
        frag = tramo(txt, que)
        res.append(analizar(frag, que) if frag else None)
    return Resultado(informe, *res)


def filas(r: Resultado) -> list[dict]:
    lunes = lunes_de(r.informe)
    pie = contrastar_pies(r)
    aviso_pie = (f"el pie de figura nombra {', '.join(sorted(pie, key=int))}, que no está en el texto" if pie
                 else "")
    out = []
    for d in range(7):
        f = r.font.dias.get(d) if r.font else None
        g = r.regimen.dias.get(d) if r.regimen else None
        if not f and not g:
            continue
        pesos = [s.peso for s, x in ((r.font, f), (r.regimen, g)) if x]
        out.append({"fecha": (lunes + timedelta(days=d)).isoformat(),
                    "patron": f[0] if f else "", "patron_destino": f[1] if f else "",
                    "regimen": g[0] if g else "", "regimen_destino": g[1] if g else "",
                    "origen": "aemet", "peso": min(pesos), "enlace": r.informe["enlace"],
                    "notas": " | ".join(x for x in [r.problemas, aviso_pie] + [f"{n}: {s.aviso}" for n, s in
                                        (("font", r.font), ("régimen", r.regimen)) if s and s.aviso] if x)})
    return out


def escribir(todas: list[dict], ruta: Path = RUTA_CSV) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(sorted(todas, key=lambda x: x["fecha"]))
    tmp.replace(ruta)


# ------------------------------------------------------------------------------------------------ control
_PIE = re.compile(r"ejemplo (?:modelo )?del (?:patr[oó]n|tipo)[^“\"«]{0,160}[“\"«]\s*([^”\"»]{4,70}?)\s*[”\"»]", re.I)


def patrones_del_pie(texto: str) -> set[str]:
    """Patrones de Font que el pie de figura del informe da como dominantes en la semana (por su nombre)."""
    from .catalogo import buscar
    return {str(n) for m in _PIE.finditer(texto) if (n := buscar(m.group(1)))}


def contrastar_pies(r: Resultado) -> set[str]:
    """Patrones del pie de figura que no aparecen en la secuencia extraída (indicio de error de extracción)."""
    if not r.font:
        return set()
    vistos = {x for e, dst in r.font.dias.values() for x in (e, dst) if x}
    return patrones_del_pie(r.informe["texto"]) - vistos


# ------------------------------------------------------------------------------------------------ orden
def generar(refrescar: bool = False, solo_validas: bool = True) -> tuple[list[dict], list[Resultado]]:
    """Descarga (o lee de caché) los informes, extrae y devuelve (filas, resultados con problemas).
    Con solo_validas, las secuencias con problemas no generan filas (quedan para corrección)."""
    from .informes import descargar
    por_dia: dict[str, dict] = {}
    malos = []
    for inf in descargar(refrescar):               # ordenados por semana y publicación: el último manda
        r = extraer(inf)
        if r.problemas:
            malos.append(r)
            if solo_validas:
                r = Resultado(r.informe, None if (r.font and r.font.problema) else r.font,
                              None if (r.regimen and r.regimen.problema) else r.regimen)
        for f in filas(r):
            previo = por_dia.get(f["fecha"])
            if previo:   # semana publicada dos veces: completar lo que falte
                for k in ("patron", "patron_destino", "regimen", "regimen_destino"):
                    f[k] = f[k] or previo[k]
            por_dia[f["fecha"]] = f
    for f in resumenes():                          # solo días que los informes operativos no etiquetan
        por_dia.setdefault(f["fecha"], f)
    return list(por_dia.values()), malos


RUTA_RESUMENES = Path(__file__).resolve().parent.parent / "config" / "etiquetas_resumenes.csv"


def resumenes(ruta: Path = RUTA_RESUMENES) -> list[dict]:
    """Días de los «El tiempo de la semana… Resumen técnico» de aemetblog (2020-2022), leídos por un agente de IA y
    verificados por otro contra el texto (12/12/2026); solo los días que el verificador dio por correctos."""
    from .catalogo import catalogo
    validos = {str(n) for n in catalogo()} | {"indefinido", "transicion"}
    out = []
    with ruta.open(encoding="utf-8") as fh:
        for x in csv.DictReader(fh):
            assert x["patron"] in validos and (not x["patron_destino"] or x["patron_destino"] in validos), x
            out.append({"fecha": x["fecha"], "patron": x["patron"], "patron_destino": x["patron_destino"],
                        "regimen": x["regimen"], "regimen_destino": "", "origen": "aemet", "peso": PESO_DIARIO,
                        "enlace": x["enlace"], "notas": x["notas"]})
    return out


def muestra_revision(n_auto: int = 20, n_corregidas: int = 5, semilla: int = 1, ruta: Path | None = None) -> Path:
    """Documento Markdown para que el experto revise una muestra al azar de semanas (texto del informe + días)."""
    import random

    from .catalogo import catalogo
    from .informes import descargar
    cat = catalogo()

    def nombre(e: str, d: str) -> str:
        if not e:
            return "·"
        if e == "transicion":
            return f"t→{d}"
        return e

    inf = [i for i in descargar() if i["desde"] >= "2022"]
    corr = correcciones()
    rnd = random.Random(semilla)
    auto = rnd.sample([i for i in inf if i["desde"] not in corr], n_auto)
    manual = rnd.sample([i for i in inf if i["desde"] in corr], n_corregidas)
    lineas = ["# Revisión de etiquetas (hito 1)", "",
              f"{n_auto} semanas extraídas automáticamente y {n_corregidas} corregidas a mano, elegidas al azar "
              f"(semilla {semilla}). Para cada una: el texto del informe y lo extraído de lunes a domingo. "
              "Marca la casilla si está bien o anota el error. `t→N` = transición hacia el tipo N; `·` = sin tipo.",
              "", "Patrones: " + "; ".join(f"{n} {p.nombre}" for n, p in cat.items()), ""]
    for k, i in enumerate(sorted(auto + manual, key=lambda x: x["desde"]), 1):
        r = extraer(i)
        origen = "corregida a mano" if i["desde"] in corr else "automática"
        lineas += [f"## {k}. Semana del {lunes_de(i):%d/%m/%Y} ({origen})", "", f"[Informe]({i['enlace']})", ""]
        for que, s, etiqueta in (("font", r.font, "Font"), ("regimen", r.regimen, "Régimen")):
            frag = tramo(i["texto"], que) or " … ".join(candidatos(i["texto"], que))[:900]
            if frag:
                lineas += ["> " + frag.strip()[:900], ""]
            if s:
                fila = [nombre(*s.dias.get(d, ("", ""))) for d in range(7)]
                lineas += ["| | L | M | X | J | V | S | D |", "|---|---|---|---|---|---|---|---|",
                           f"| {etiqueta} | " + " | ".join(fila) + " |", ""]
                if s.aviso:
                    lineas += [f"*{s.aviso}*", ""]
        lineas += ["- [ ] correcta · error: ", ""]
    ruta = ruta or (RUTA_CSV.parent / "cache" / "revision_etiquetas.md")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    return ruta


if __name__ == "__main__":
    import argparse
    import collections

    ap = argparse.ArgumentParser(description="Genera datos/etiquetas.csv a partir de los informes de AEMET")
    ap.add_argument("--refrescar", action="store_true", help="volver a descargar los informes")
    ap.add_argument("--muestra", type=int, metavar="SEMILLA", help="generar además la muestra para revisión")
    a = ap.parse_args()
    if a.muestra is not None:
        print("Muestra para revisión:", muestra_revision(semilla=a.muestra))
    todas, malos = generar(a.refrescar)
    escribir(todas)
    n_font = sum(1 for f in todas if f["patron"])
    n_reg = sum(1 for f in todas if f["regimen"])
    print(f"{RUTA_CSV}: {len(todas)} días ({n_font} con patrón de Font, {n_reg} con régimen)")
    print("patrones:", dict(sorted(collections.Counter(f["patron"] for f in todas if f["patron"]).items(),
                                   key=lambda kv: (len(kv[0]), kv[0]))))
    from .informes import descargar
    desajustes = [(i["desde"], d) for i in descargar() if (d := contrastar_pies(extraer(i)))]
    print(f"{len(desajustes)} semanas cuyo pie de figura nombra un patrón que no está en la secuencia extraída:")
    for s, d in desajustes:
        print(f"  {s}  {sorted(d, key=int)}")
    print(f"{len(malos)} informes con alguna secuencia sin resolver (sin filas para esa secuencia):")
    for r in malos:
        print(f"  {r.informe['desde']}  {r.problemas}")
