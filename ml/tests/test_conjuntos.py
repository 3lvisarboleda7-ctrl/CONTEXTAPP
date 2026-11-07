from datetime import timedelta

import pandas as pd
from conftest import DUENO, LUNES, OTRO, uso

from contextapp_ml.conjuntos import armar_conjuntos, asignar_division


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


def test_division_temporal_por_semanas_desde_el_primer_dia():
    usos = usos_de(un_mes(DUENO))
    division = asignar_division(usos)
    dias = (usos["abierta_en"] - LUNES).dt.days
    assert set(division[dias < 16]) == {"entrenamiento"}
    assert set(division[(dias >= 16) & (dias < 23)]) == {"validacion"}
    assert set(division[dias >= 23]) == {"prueba"}


def test_en_30_dias_la_prueba_es_una_semana_completa():
    """Con 21/7/resto, 30 días dejaban solo 2 días de prueba (decisión del 06/11)."""
    usos = usos_de(un_mes(DUENO, dias=30))
    division = asignar_division(usos)
    dias = (usos["abierta_en"] - LUNES).dt.days
    assert dias[division == "entrenamiento"].nunique() == 16
    assert dias[division == "validacion"].nunique() == 7
    assert dias[division == "prueba"].nunique() == 7


def test_cada_participante_cuenta_desde_su_propio_inicio():
    tarde = [uso(OTRO, LUNES + timedelta(days=7 + d, hours=10)) for d in range(28)]
    usos = usos_de(un_mes(DUENO) + tarde)
    division = asignar_division(usos)
    del_otro = usos["participante_id"] == OTRO
    primer_dia_prueba = LUNES + timedelta(days=7 + 23)
    assert set(division[del_otro & (usos["abierta_en"] >= primer_dia_prueba)]) <= {"prueba"}
    assert (
        division[del_otro & (usos["abierta_en"] < LUNES + timedelta(days=23))]
        .eq("entrenamiento")
        .all()
    )


def test_impostores_sin_las_categorias_que_el_dueno_no_usa():
    usos = usos_de(un_mes(DUENO) + un_mes(OTRO, categorias=("mensajeria", "entretenimiento")))
    c = armar_conjuntos(usos, SIN_SIMULACROS, DUENO)
    impostores = c["prueba_cruzados"][c["prueba_cruzados"]["etiqueta"] == 1]
    assert set(impostores["categoria"]) == {"mensajeria"}
    assert set(impostores["participante_id"]) == {OTRO}
    dias_dueno = set(c["prueba_cruzados"].loc[c["prueba_cruzados"]["etiqueta"] == 0, "dia"])
    assert set(impostores["dia"]) <= dias_dueno


def test_simulacros_solo_en_su_escenario_y_nunca_en_entrenamiento():
    inicio_a = LUNES + timedelta(days=30, hours=15)
    inicio_b = LUNES + timedelta(days=31, hours=15)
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
    ultimo_dia_entrena = uso(DUENO, LUNES + timedelta(days=15, hours=20))
    assert asignar_division(usos_de([inicio, ultimo_dia_entrena])).tolist() == [
        "entrenamiento",
        "entrenamiento",
    ]


def test_un_simulacro_anterior_no_corre_el_inicio_del_participante():
    """Los días se cuentan desde el primer uso REAL (el docstring de asignar_division)."""
    simulado = uso(DUENO, LUNES - timedelta(days=10), "banca", origen="simulacro")
    real = uso(DUENO, LUNES + timedelta(hours=10))
    assert asignar_division(usos_de([simulado, real])).iloc[1] == "entrenamiento"
    real_tardio = uso(DUENO, LUNES + timedelta(days=15, hours=10))
    division = asignar_division(usos_de([simulado, real, real_tardio]))
    assert division.iloc[2] == "entrenamiento"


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
    del_dueno = un_mes(DUENO) + [uso(DUENO, LUNES + timedelta(days=30, hours=15), "compras")]
    ajenos = [uso(OTRO, LUNES + timedelta(days=30, hours=16), "compras")]
    conjuntos = armar_conjuntos(usos_de(del_dueno + ajenos), SIN_SIMULACROS, DUENO)
    assert (conjuntos["prueba_cruzados"]["etiqueta"] == 1).sum() == 0
