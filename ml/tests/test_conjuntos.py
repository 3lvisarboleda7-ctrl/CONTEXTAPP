from datetime import date, timedelta

import pandas as pd
from conftest import APERTURA_REAL, DUENO, LUNES, OTRO, uso

from contextapp_ml import conjuntos
from contextapp_ml.conjuntos import (
    armar_conjuntos,
    asignar_division,
    asignar_escenario,
    simulacros_validos,
)


def usos_de(filas):
    d = pd.DataFrame(filas)
    d["abierta_en"] = pd.to_datetime(d["abierta_en"])
    return d


def un_mes(participante, categorias=("mensajeria", "banca"), dias=35):
    return [
        uso(participante, LUNES + timedelta(days=d, hours=10 + i), c)
        for d in range(dias)
        for i, c in enumerate(categorias)
    ]


SIN_SIMULACROS = pd.DataFrame(
    columns=["participante_id", "escenario", "iniciado_en", "terminado_en"]
)


def test_las_fechas_del_reparto_son_las_del_169():
    assert conjuntos.FIN_ENTRENAMIENTO == date(2026, 11, 16)
    assert conjuntos.FIN_VALIDACION == date(2026, 11, 23)


def test_division_por_fechas_con_validacion_de_una_semana_completa():
    """LUNES es el 02/11: entrena hasta el 16/11, valida del 17 al 23 y prueba del
    24/11 a su día 30 (01/12). El 02/12 y después ya no está autorizado."""
    usos = usos_de(un_mes(DUENO, dias=35))
    division = asignar_division(usos)
    dias = (usos["abierta_en"] - LUNES).dt.days
    assert set(dias[division == "entrenamiento"]) == set(range(15))
    assert set(dias[division == "validacion"]) == set(range(15, 22))
    assert set(dias[division == "prueba"]) == set(range(22, 30))
    assert set(division[dias >= 30]) == {"fuera_de_periodo"}


def test_las_fechas_son_las_mismas_para_todos_y_el_tope_corta_al_que_empezo_tarde():
    """OTRO empezó el 09/11: su día 30 sería el 08/12, pero el tope es el 02/12."""
    tarde = [uso(OTRO, LUNES + timedelta(days=7 + d, hours=10)) for d in range(28)]
    usos = usos_de(un_mes(DUENO) + tarde)
    division = asignar_division(usos)[usos["participante_id"] == OTRO]
    dias = (usos.loc[division.index, "abierta_en"] - LUNES).dt.days
    assert set(dias[division == "entrenamiento"]) == set(range(7, 15))
    assert set(dias[division == "validacion"]) == set(range(15, 22))
    assert set(dias[division == "prueba"]) == set(range(22, 31))  # hasta el 02/12
    assert set(division[dias >= 31]) == {"fuera_de_periodo"}


def test_quien_empezo_despues_del_16_11_no_entrena_pero_es_impostor():
    tarde = [uso(OTRO, LUNES + timedelta(days=15 + d, hours=10)) for d in range(14)]
    usos = usos_de(un_mes(DUENO) + tarde)
    del_otro = armar_conjuntos(usos, SIN_SIMULACROS, OTRO)
    assert del_otro["entrenamiento"].empty
    assert (del_otro["validacion"]["etiqueta"] == 0).all()
    del_dueno = armar_conjuntos(usos, SIN_SIMULACROS, DUENO)
    assert (del_dueno["validacion"]["etiqueta"] == 1).sum() == 7


def test_un_impostor_tampoco_cuenta_fuera_de_su_periodo():
    otro = [uso(OTRO, LUNES + timedelta(days=d, hours=12)) for d in range(35)]
    dueno = [uso(DUENO, LUNES + timedelta(days=d, hours=10)) for d in range(5, 35)]
    c = armar_conjuntos(usos_de(otro + dueno), SIN_SIMULACROS, DUENO)["prueba_cruzados"]
    ultimo = (c["abierta_en"] - pd.Timestamp(LUNES)).dt.days.groupby(c["etiqueta"]).max()
    assert ultimo[0] == 30  # DUENO empezó el 07/11: hasta el tope, 02/12
    assert ultimo[1] == 29  # OTRO empezó el 02/11: hasta su día 30, 01/12


def test_impostores_sin_las_categorias_que_el_dueno_no_usa():
    usos = usos_de(un_mes(DUENO) + un_mes(OTRO, categorias=("mensajeria", "entretenimiento")))
    c = armar_conjuntos(usos, SIN_SIMULACROS, DUENO)
    impostores = c["prueba_cruzados"][c["prueba_cruzados"]["etiqueta"] == 1]
    assert set(impostores["categoria"]) == {"mensajeria"}
    assert set(impostores["participante_id"]) == {OTRO}
    dias_dueno = set(c["prueba_cruzados"].loc[c["prueba_cruzados"]["etiqueta"] == 0, "dia"])
    assert set(impostores["dia"]) <= dias_dueno


def test_simulacros_solo_en_su_escenario_y_nunca_en_entrenamiento():
    # Días 26 y 27 del dueño: dentro de la ventana de simulacros (24 a 30).
    inicio_a = LUNES + timedelta(days=25, hours=15)
    inicio_b = LUNES + timedelta(days=26, hours=15)
    simulados = [
        uso(DUENO, inicio_a + timedelta(minutes=5), "banca", origen="simulacro"),
        uso(DUENO, inicio_b + timedelta(minutes=5), "banca", origen="simulacro"),
        uso(
            DUENO, LUNES + timedelta(days=5, hours=15), "banca", origen="simulacro"
        ),  # sin simulacro abierto
    ]
    simulacros = pd.DataFrame(
        {
            "participante_id": [DUENO, DUENO],
            "escenario": ["A", "B"],
            "iniciado_en": pd.to_datetime([inicio_a, inicio_b]),
            "terminado_en": pd.to_datetime(
                [inicio_a + timedelta(minutes=30), inicio_b + timedelta(minutes=30)]
            ),
        }
    )
    c = armar_conjuntos(usos_de(un_mes(DUENO) + simulados), simulacros, DUENO)
    for nombre in ("entrenamiento", "validacion", "prueba_cruzados"):
        assert (c[nombre]["origen"] == "real").all()
    for escenario in ("A", "B"):
        positivos = c[f"prueba_{escenario}"][c[f"prueba_{escenario}"]["etiqueta"] == 1]
        assert len(positivos) == 1
        assert (positivos["escenario"] == escenario).all()


def test_solo_eventos_de_prueba_no_entrenan_ni_hacen_fallar_los_conjuntos():
    usos = usos_de(un_mes(DUENO) + un_mes(OTRO))
    usos["origen"] = "prueba"
    conjuntos = armar_conjuntos(usos, SIN_SIMULACROS, DUENO)
    assert set(conjuntos) == {"entrenamiento", "validacion", "prueba_cruzados", "prueba_A", "prueba_B"}
    assert all(tabla.empty for tabla in conjuntos.values())


def test_conjuntos_vacios_conservan_el_formato_sin_fallar():
    usos = usos_de(un_mes(DUENO)).iloc[0:0]
    conjuntos = armar_conjuntos(usos, SIN_SIMULACROS, DUENO)
    assert all(tabla.empty for tabla in conjuntos.values())
    assert all("etiqueta" in tabla.columns for tabla in conjuntos.values())


def test_el_corte_de_semanas_usa_el_dia_de_lima():
    """Las 20:00 en Lima ya son el día siguiente en UTC: el corte no puede depender de eso."""
    inicio = uso(DUENO, LUNES + timedelta(hours=10))
    finales = [uso(DUENO, LUNES + timedelta(days=d, hours=20)) for d in (14, 21, 29)]
    # El 02/12 a las 20:00 en Lima, de quien empezó el 03/11, todavía cuenta.
    otro = [uso(OTRO, LUNES + timedelta(days=1)), uso(OTRO, LUNES + timedelta(days=30, hours=20))]
    assert asignar_division(usos_de([inicio, *finales, *otro])).tolist() == [
        "entrenamiento", "entrenamiento", "validacion", "prueba", "entrenamiento", "prueba",
    ]


def test_un_simulacro_anterior_no_corre_el_inicio_del_participante():
    """Los días se cuentan desde el primer uso REAL (el docstring de asignar_division)."""
    simulado = uso(DUENO, LUNES - timedelta(days=10), "banca", origen="simulacro")
    real = uso(DUENO, LUNES + timedelta(hours=10))
    assert asignar_division(usos_de([simulado, real])).iloc[1] == "entrenamiento"
    # Contando desde el simulacro, su día 30 sería el 21/11 y esto quedaría fuera.
    real_tardio = uso(DUENO, LUNES + timedelta(days=25, hours=10))
    division = asignar_division(usos_de([simulado, real, real_tardio]))
    assert division.iloc[2] == "prueba"


def test_el_simulacro_de_otro_no_es_un_impostor_cruzado():
    filas = un_mes(DUENO) + [
        uso(OTRO, LUNES + timedelta(days=d, hours=10), "mensajeria", origen="simulacro")
        for d in range(35)
    ]
    conjuntos = armar_conjuntos(usos_de(filas), SIN_SIMULACROS, DUENO)
    for nombre in ("entrenamiento", "validacion", "prueba_cruzados"):
        assert (conjuntos[nombre]["etiqueta"] == 1).sum() == 0, nombre


def test_las_categorias_del_dueno_salen_solo_de_su_entrenamiento():
    """Si salieran también de la prueba, el conjunto de prueba decidiría a sus impostores."""
    del_dueno = un_mes(DUENO) + [uso(DUENO, LUNES + timedelta(days=25, hours=15), "compras")]
    ajenos = [uso(OTRO, LUNES + timedelta(days=25, hours=16), "compras")]
    conjuntos = armar_conjuntos(usos_de(del_dueno + ajenos), SIN_SIMULACROS, DUENO)
    assert (conjuntos["prueba_cruzados"]["etiqueta"] == 1).sum() == 0


# --- Ventana de simulacros (#42, S13): días 24 a 30 del dueño y hasta 60 min.


def _simulacro(participante, dia, minutos=30, hora=15, escenario="A", cerrado=True):
    """Un simulacro que empieza el día `dia` del participante (el día 1 es LUNES)."""
    inicio = LUNES + timedelta(days=dia - 1, hours=hora)
    return {
        "participante_id": participante,
        "escenario": escenario,
        "iniciado_en": pd.Timestamp(inicio),
        "terminado_en": pd.Timestamp(inicio + timedelta(minutes=minutos)) if cerrado else pd.NaT,
    }


def _validos(*simulacros, inicios=None):
    if inicios is None:
        inicios = pd.Series({DUENO: pd.Timestamp(LUNES)})
    return simulacros_validos(pd.DataFrame(list(simulacros)), inicios)


def test_solo_cuentan_los_simulacros_de_los_dias_24_a_30():
    dias = [1, 2, 23, 24, 27, 30, 31]
    validos = _validos(*[_simulacro(DUENO, d) for d in dias])
    empezados = (pd.to_datetime(validos["iniciado_en"]).dt.tz_convert("America/Lima") - pd.Timestamp(LUNES)).dt.days + 1
    assert sorted(empezados) == [24, 27, 30]


def _dias_de(validos, desde=LUNES):
    iniciados = pd.to_datetime(validos["iniciado_en"]).dt.tz_convert("America/Lima")
    return sorted((iniciados - pd.Timestamp(desde)).dt.days + 1)


def test_las_fechas_son_las_de_la_0024():
    """fn_tope_recoleccion() y fn_apertura_simulacros() de supabase/migrations/0024."""
    assert conjuntos.TOPE_RECOLECCION == date(2026, 12, 2)
    assert APERTURA_REAL == date(2026, 11, 24)


def test_desde_el_24_11_cuenta_un_simulacro_de_cualquier_dia(monkeypatch):
    """LUNES es el 02/11: el 24/11 es su día 23, y el 23/11, su día 22."""
    monkeypatch.setattr(conjuntos, "APERTURA_SIMULACROS", APERTURA_REAL)
    validos = _validos(*[_simulacro(DUENO, d) for d in (1, 22, 23, 24, 30, 31)])
    assert _dias_de(validos) == [23, 24, 30]


def test_la_apertura_empieza_a_las_00_de_lima(monkeypatch):
    monkeypatch.setattr(conjuntos, "APERTURA_SIMULACROS", APERTURA_REAL)
    # 23:50 del 23/11 en Lima (ya 24/11 en UTC): todavía no.
    tarde = _simulacro(DUENO, 22, hora=23, minutos=5)
    tarde["iniciado_en"] += pd.Timedelta(minutes=50)
    tarde["terminado_en"] += pd.Timedelta(minutes=50)
    assert _validos(tarde).empty
    assert len(_validos(_simulacro(DUENO, 23, hora=0))) == 1


def test_con_la_apertura_cuenta_tambien_quien_empezo_tarde(monkeypatch):
    """OTRO empezó el 17/11: el 24/11 es su día 8, y el 23/11, su día 7."""
    monkeypatch.setattr(conjuntos, "APERTURA_SIMULACROS", APERTURA_REAL)
    inicios = pd.Series({OTRO: pd.Timestamp(LUNES + timedelta(days=15))})
    validos = _validos(_simulacro(OTRO, 22), _simulacro(OTRO, 23), inicios=inicios)
    assert _dias_de(validos) == [23]


def test_el_tope_del_02_12_cierra_la_ventana_antes_del_dia_30(monkeypatch):
    """OTRO empezó el 10/11: su día 30 sería el 09/12, pero el tope es el 02/12."""
    monkeypatch.setattr(conjuntos, "APERTURA_SIMULACROS", APERTURA_REAL)
    inicios = pd.Series({OTRO: pd.Timestamp(LUNES + timedelta(days=8))})
    validos = _validos(_simulacro(OTRO, 31), _simulacro(OTRO, 32), inicios=inicios)
    assert _dias_de(validos) == [31]  # el 02/12 sí; el 03/12 ya no


def test_el_dia_1_se_cuenta_por_su_dia_aunque_traiga_hora():
    """El inicio oficial trae la hora del primer envío (08:00); un simulacro a las
    07:00 de su día 24 cuenta igual."""
    inicios = pd.Series({DUENO: pd.Timestamp("2026-10-20 08:00", tz="America/Lima")})
    empieza = pd.Timestamp("2026-11-12 07:00", tz="America/Lima")
    simulacro = {"participante_id": DUENO, "escenario": "A", "iniciado_en": empieza,
                 "terminado_en": empieza + pd.Timedelta(minutes=30)}
    assert len(_validos(simulacro, inicios=inicios)) == 1


def test_el_dia_se_cuenta_en_hora_de_lima():
    # 23:30 en Lima del día 23 es el día 24 en UTC: no cuenta.
    tarde = _simulacro(DUENO, 23, hora=23, minutos=20)
    tarde["iniciado_en"] += pd.Timedelta(minutes=30)
    tarde["terminado_en"] += pd.Timedelta(minutes=30)
    assert _validos(tarde).empty
    # 00:10 en Lima del día 24 todavía es el día 24 en Lima: cuenta.
    temprano = _simulacro(DUENO, 24, hora=0, minutos=20)
    temprano["iniciado_en"] += pd.Timedelta(minutes=10)
    temprano["terminado_en"] += pd.Timedelta(minutes=10)
    assert len(_validos(temprano)) == 1


def test_cuentan_los_de_hasta_60_minutos_el_tope_de_la_app():
    # Uno olvidado lo cierra la app a los 60 min justos: es válido.
    validos = _validos(
        _simulacro(DUENO, 25, minutos=59),
        _simulacro(DUENO, 26, minutos=60),
        _simulacro(DUENO, 27, minutos=61),
        _simulacro(DUENO, 28, minutos=90),
    )
    duraciones = list(validos["terminado_en"] - validos["iniciado_en"])
    assert duraciones == [pd.Timedelta(minutes=59), pd.Timedelta(minutes=60)]


def test_un_simulacro_abierto_o_con_las_horas_al_reves_no_cuenta():
    al_reves = _simulacro(DUENO, 25)
    al_reves["terminado_en"] = al_reves["iniciado_en"] - pd.Timedelta(minutes=5)
    assert _validos(_simulacro(DUENO, 25, cerrado=False), al_reves).empty


def test_sin_dia_1_del_dueno_el_simulacro_no_cuenta():
    assert _validos(_simulacro(OTRO, 25)).empty


def test_cada_simulacro_cuenta_desde_su_propio_dueno():
    inicios = pd.Series({DUENO: pd.Timestamp(LUNES), OTRO: pd.Timestamp(LUNES + timedelta(days=10))})
    # Día 25 del calendario de DUENO es el día 15 de OTRO: el de OTRO no cuenta.
    validos = _validos(_simulacro(DUENO, 25), _simulacro(OTRO, 25), inicios=inicios)
    assert list(validos["participante_id"]) == [DUENO]


def test_sin_simulacros_no_falla():
    vacio = pd.DataFrame(columns=["participante_id", "escenario", "iniciado_en", "terminado_en"])
    assert simulacros_validos(vacio, pd.Series(dtype="object")).empty


def test_un_simulacro_del_dia_2_no_entra_a_la_prueba():
    """El caso de S13: P15, P21 y P22 abrieron simulacros en su día 1 o 2."""
    temprano = LUNES + timedelta(days=1, hours=15)
    usos = usos_de(un_mes(DUENO) + [uso(DUENO, temprano + timedelta(minutes=5), "banca", origen="simulacro")])
    sims = pd.DataFrame([_simulacro(DUENO, 2)])
    assert asignar_escenario(usos, sims).isna().all()
    c = armar_conjuntos(usos, sims, DUENO)
    assert (c["prueba_A"]["etiqueta"] == 1).sum() == 0


def test_la_ventana_usa_el_inicio_oficial_del_participante():
    # Inicio oficial 5 días después del primer uso: el día 26 por calendario es su día 21.
    usos = usos_de(un_mes(DUENO))
    sims = pd.DataFrame([_simulacro(DUENO, 26)])
    participantes = pd.DataFrame(
        {"participante_id": [DUENO], "inicio_recoleccion": [pd.Timestamp(LUNES + timedelta(days=5))]}
    )
    sim_uso = usos_de([uso(DUENO, LUNES + timedelta(days=25, hours=15, minutes=5), "banca", origen="simulacro")])
    todos = pd.concat([usos, sim_uso], ignore_index=True)
    assert asignar_escenario(todos, sims).notna().sum() == 1, "sin metadatos: día 26, cuenta"
    assert asignar_escenario(todos, sims, participantes).notna().sum() == 0, "con inicio oficial: día 21, no cuenta"


def test_sin_ningun_dia_1_no_falla_y_no_cuenta_nada():
    sin_inicios = pd.Series(dtype="datetime64[ns, America/Lima]")
    assert simulacros_validos(pd.DataFrame([_simulacro(DUENO, 26)]), sin_inicios).empty
    abiertos = pd.DataFrame([_simulacro(DUENO, 26, cerrado=False)])
    assert simulacros_validos(abiertos, sin_inicios).empty
    # Solo eventos de simulacro, sin uso real ni metadatos: nadie tiene día 1.
    solo_simulacro = usos_de([uso(DUENO, LUNES + timedelta(days=25, hours=15, minutes=5), "banca", origen="simulacro")])
    assert asignar_escenario(solo_simulacro, pd.DataFrame([_simulacro(DUENO, 26)])).isna().all()


def test_sin_usos_no_falla():
    vacios = usos_de(un_mes(DUENO)).iloc[0:0]
    assert asignar_escenario(vacios, pd.DataFrame([_simulacro(DUENO, 26)])).empty


def test_armar_conjuntos_usa_el_inicio_oficial_para_los_simulacros():
    usos = usos_de(un_mes(DUENO))
    sim_uso = usos_de([uso(DUENO, LUNES + timedelta(days=25, hours=15, minutes=5), "banca", origen="simulacro")])
    todos = pd.concat([usos, sim_uso], ignore_index=True)
    sims = pd.DataFrame([_simulacro(DUENO, 26)])
    participantes = pd.DataFrame(
        {"participante_id": [DUENO], "inicio_recoleccion": [pd.Timestamp(LUNES + timedelta(days=5))]}
    )
    assert (armar_conjuntos(todos, sims, DUENO)["prueba_A"]["etiqueta"] == 1).sum() == 1
    con_oficial = armar_conjuntos(todos, sims, DUENO, participantes)
    assert (con_oficial["prueba_A"]["etiqueta"] == 1).sum() == 0, "con inicio oficial es su día 21"


def test_de_un_simulacro_que_cruza_el_ultimo_dia_solo_cuenta_lo_autorizado(monkeypatch):
    """OTRO empezó el 10/11: su último día es el 02/12 por el tope."""
    monkeypatch.setattr(conjuntos, "APERTURA_SIMULACROS", APERTURA_REAL)
    base = [uso(OTRO, LUNES + timedelta(days=d, hours=10), "banca") for d in range(8, 30)]
    noche = LUNES + timedelta(days=30, hours=23, minutes=40)  # 02/12, 23:40
    simulados = [uso(OTRO, noche + timedelta(minutes=m), "banca", origen="simulacro") for m in (5, 30)]
    sims = pd.DataFrame([{"participante_id": OTRO, "escenario": "A", "iniciado_en": pd.Timestamp(noche),
                          "terminado_en": pd.Timestamp(noche + timedelta(minutes=50))}])
    c = armar_conjuntos(usos_de(base + simulados), sims, OTRO)["prueba_A"]
    assert c.loc[c["etiqueta"] == 1, "abierta_en"].dt.day.tolist() == [2]
