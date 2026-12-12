"""Casos reales de redacción de los informes operativos (abreviados)."""
from patrones.etiquetas import analizar, correcciones, patrones_del_pie, tramo


def dias(frag, que="font"):
    s = analizar(frag, que)
    assert not s.problema, s.problema
    return [s.dias[d] for d in range(7)]


def test_secuencia_tipica():
    f = ("El marco sinóptico predominante sobre la Península y Baleares comenzó con el patrón denominado “depresión "
         "del golfo de Cádiz” el lunes y martes, siguió con una “circulación ondulada a bajas latitudes” desde el "
         "miércoles hasta el viernes y terminó con el patrón de nombre “anticiclón Atlántico-Mediterráneo” el sábado "
         "y domingo.")
    assert [e for e, _ in dias(f)] == ["13", "13", "23", "23", "23", "3", "3"]


def test_transicion_con_destino_y_sin_comillas():
    f = ("El marco sinóptico predominante sobre la Península y Baleares durante toda la semana comenzó con el patrón "
         "denominado “anticiclón de las Azores y depresión térmica peninsular” desde el lunes hasta el miércoles, "
         "siguió una transición el juevesy concluyó la semana con el patrón de nombre “altas presiones en el "
         "Atlántico y Europa”.")
    assert dias(f) == [("5", ""), ("5", ""), ("5", ""), ("transicion", "9"), ("9", ""), ("9", ""), ("9", "")]


def test_transicion_final_sin_destino_es_indefinido():
    f = ("El marco sinóptico predominante sobre la Península y Baleares comenzó con el patrón de nombre “anticiclón "
         "atlántico y depresión térmica peninsular” de lunes a miércoles, continuó con el tipo denominado “depresión "
         "peninsular fría de verano” desde el jueves hasta el sábado y terminó la semana con una transición.")
    assert dias(f)[3:] == [("20", ""), ("20", ""), ("20", ""), ("indefinido", "")]


def test_duraciones_sin_dias():
    f = ("El régimen euroatlántico predominante durante la semana comenzó con el tipo de nombre “dorsal atlántica” , "
         "el lunes y martes, continuó durante cuatro días con una situación indefinida y terminó la semana con una "
         "“NAO +” .")
    assert [e for e, _ in dias(f, "regimen")] == ["dorsal_atlantica"] * 2 + ["indefinido"] * 4 + ["nao+"]
    f = ("El marco sinóptico predominante sobre la Península y Baleares durante la semana comenzó con el patrón de la "
         "clasificación de Font de nombre “depresión del golfo de Vizcaya”, siguió con dos días de transición , "
         "continuó con el patrón denominado “depresión balear” el jueves y viernes,y terminó la semanacon el patrón "
         "de nombre “depresión del golfo de Cádiz” el sábado y domingo.")
    assert dias(f) == [("6", ""), ("transicion", "14"), ("transicion", "14"), ("14", ""), ("14", ""), ("13", ""),
                       ("13", "")]


def test_dias_delante_y_entre():
    f = ("El marco sinóptico sobre la Península y Baleares, entre el lunes y el jueves se estableció el patrón de Font "
         "denominado “anticiclón británico-escandinavo”. El viernes desembocó en una situación de transición que se "
         "definió el sábado con el dominio de un nuevo patrón definido como “depresión atlántico-ibérica”.")
    s = analizar(f, "font")
    assert not s.problema
    assert [s.dias[d][0] for d in range(6)] == ["16"] * 4 + ["transicion", "12"] and 6 not in s.dias


def test_signo_de_la_nao():
    f = ("El régimen euro-atlántico de la semana ha sido de “bloqueo escandinavo” de lunes a martes, con una “dorsal "
         "atlántica” el miércoles, “sin régimen” el jueves y “NAO –“ desde el viernes hasta el domingo.")
    assert [e for e, _ in dias(f, "regimen")] == (["bloqueo_escandinavo"] * 2 + ["dorsal_atlantica", "indefinido"]
                                                  + ["nao-"] * 3)


def test_semana_sin_detalle_peso_bajo():
    s = analizar("El marco sinóptico predominante sobre la Península y Baleares fue el “anticiclón peninsular”.", "font")
    assert len(s.dias) == 7 and s.peso == 0.5
    s = analizar("El marco sinóptico sobre la Península y Baleares fue durante toda la semana el “anticiclón "
                 "peninsular”.", "font")
    assert s.peso == 1.0


def test_tramo_ignora_canarias_y_pies():
    texto = ("Bla. El marco sinóptico predominante sobre la Península y Baleares fue el “anticiclón peninsular” de "
             "lunes a domingo. El archipiélago canario comenzó con una transición el lunes y siguió con el “tipo normal "
             "de alisio”. Situación sinóptica dominante en la Península y Baleares, donde el panel representa un "
             "ejemplo del patrón número 4 de la clasificación de Font de nombre “anticiclón peninsular”.")
    f = tramo(texto, "font")
    assert "alisio" not in f and "panel" not in f
    assert patrones_del_pie(texto) == {"4"}


def test_correcciones_validas():
    c = correcciones()
    assert all(len(v.get(k, [0] * 7)) == 7 for v in c.values() for k in ("font", "regimen"))
    assert c["2018-02-24"]["lunes"] == "2020-02-24"


def test_dias_delante_tras_otra_secuencia():
    # revisión independiente del 02/12/2026: la lectura por cercanía daba el 16 hasta el sábado y el 12 el domingo
    f = ("El marco sinóptico predominante sobre la Península y Baleares continuó desde el lunes hasta el miércoles con "
         "el mismo patrón con el que había terminado la semana anterior, “anticiclón británico-escandinavo”  Entre el "
         "jueves y el sábado, la presencia al oeste de la Península de una profunda borrasca configuró un patrón del "
         "tipo “depresión atlántico-ibérica”  Por su parte, el")
    s = analizar(f, "font")
    assert [s.dias.get(d, ("·",))[0] for d in range(7)] == ["16"] * 3 + ["12"] * 3 + ["·"]
    f = ("El régimen euro-atlántico de la semana comenzó el lunes con un “bloqueo escandinavo”, continuó el martes con "
         "“NAO +”, el miércoles, jueves y viernes resultó “indefinido” y el sábado y el domingo retornó de nuevo el "
         "“bloqueo escandinavo”")
    assert [e for e, _ in dias(f, "regimen")] == (["bloqueo_escandinavo", "nao+"] + ["indefinido"] * 3
                                                  + ["bloqueo_escandinavo"] * 2)


def test_resumenes_tecnicos_validos():
    """Las etiquetas de los resúmenes técnicos (2020-2022) cargan, son válidas y no repiten fechas."""
    from patrones.etiquetas import resumenes
    r = resumenes()
    fechas = [x["fecha"] for x in r]
    assert len(r) > 500 and len(set(fechas)) == len(fechas)
    assert min(fechas) >= "2020-06-01" and max(fechas) <= "2022-12-31"
