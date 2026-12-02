from datetime import date

from patrones.catalogo import buscar, catalogo, es_canarias, especial, normalizar, regimen


def test_23_patrones():
    c = catalogo()
    assert sorted(c) == list(range(1, 24))
    assert all(1 <= m <= 12 for p in c.values() for m in p.meses_frecuentes + p.meses_raros)
    assert all(not set(p.meses_frecuentes) & set(p.meses_raros) for p in c.values())
    assert all(p.hora_ejemplo_utc in (0, 12) for p in c.values())


def test_ejemplo_del_texto_de_la_nt27():
    p = catalogo()[11]
    assert p.nombre == "Anticiclón centroeuropeo" and p.fecha_ejemplo == date(1975, 2, 27)


def test_buscar_variantes():
    assert buscar("Anticiclón británico-escandinavo") == 16
    assert buscar("anticiclon britanico escandinavo") == 16
    assert buscar("“Altas presiones en el Atlántico y Europa”") == 9
    assert buscar("Altas presiones en el Atlántico subtropical") == 1
    assert buscar("circulación ondulada en bajas latitudes") == 23
    assert buscar("tipo normal de alisio") is None


def test_canarias_y_regimenes():
    assert es_canarias("Tipo normal de alisio")
    assert regimen("NAO +") == "nao+" and regimen("NAO-") == "nao-"
    assert regimen("Bloqueo escandinavo") == "bloqueo_escandinavo"
    assert regimen("indefinido") is None


def test_normalizar():
    assert normalizar("  Depresión  atlántico-ibérica ") == "depresion atlantico iberica"


def test_especiales():
    assert especial("indefinida") == especial("Sin régimen") == especial(" indefinido ") == "indefinido"
    assert especial("transición") == "transicion"
    assert especial("anticiclón peninsular") is None
    assert buscar("indefinida") is None and regimen("sin régimen") is None
    assert regimen("NAO –") == "nao-" and regimen("NAO+") == "nao+"
    assert regimen("NAO") is None
