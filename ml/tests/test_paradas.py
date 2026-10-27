from datetime import timedelta

import pandas as pd
import pytest
from conftest import CASA, LUNES, UNI, puntos

from contextapp_ml.paradas import detectar_paradas, lugares_de, segundos_en_ventana


def df(filas):
    d = pd.DataFrame(filas)
    d["capturado_en"] = pd.to_datetime(d["capturado_en"])
    return d


def test_una_parada_larga_y_su_centro():
    paradas = detectar_paradas(df(puntos(LUNES + timedelta(hours=9), 2, UNI)))
    assert len(paradas) == 1
    assert paradas.loc[0, "duracion_s"] == 2 * 3600
    assert paradas.loc[0, "latitud"] == pytest.approx(UNI[0])


def test_menos_de_cinco_minutos_no_es_parada():
    filas = puntos(LUNES, 0.05, UNI, cada_min=1)  # 3 min
    assert detectar_paradas(df(filas)).empty


def test_un_hueco_largo_corta_la_parada():
    filas = puntos(LUNES, 1, UNI) + puntos(LUNES + timedelta(hours=5), 1, UNI)
    assert len(detectar_paradas(df(filas))) == 2


def test_moverse_mas_de_65_m_termina_la_parada():
    lejos = (UNI[0] + 0.001, UNI[1])  # ~110 m
    filas = puntos(LUNES, 1, UNI) + puntos(LUNES + timedelta(hours=1, minutes=15), 1, lejos)
    assert len(detectar_paradas(df(filas))) == 2


def test_ventana_de_casa_cruza_la_medianoche_y_salta_el_fin_de_semana():
    lunes_20 = LUNES + timedelta(hours=20)
    assert (
        segundos_en_ventana(
            pd.Timestamp(lunes_20), pd.Timestamp(lunes_20 + timedelta(hours=8)), (20, 4)
        )
        == 8 * 3600
    )
    sabado_20 = LUNES + timedelta(days=5, hours=20)
    assert (
        segundos_en_ventana(
            pd.Timestamp(sabado_20), pd.Timestamp(sabado_20 + timedelta(hours=8)), (20, 4)
        )
        == 0
    )


def test_encuentra_la_casa_y_la_uni(semana):
    _, lugares = lugares_de(semana)
    assert len(lugares) == 2
    casa = lugares[lugares["tipo"] == "casa"].iloc[0]
    trabajo = lugares[lugares["tipo"] == "trabajo"].iloc[0]
    assert (casa["latitud"], casa["longitud"]) == pytest.approx(CASA, abs=1e-4)
    assert (trabajo["latitud"], trabajo["longitud"]) == pytest.approx(UNI, abs=1e-4)


def test_una_visita_unica_no_es_lugar_habitual(semana):
    otro = (-12.1000, -77.0000)
    filas = semana.to_dict("records") + puntos(LUNES + timedelta(days=5, hours=12), 2, otro)
    paradas, lugares = lugares_de(df(filas).sort_values("capturado_en"))
    assert (paradas["lugar_id"] == -1).sum() == 1
    assert len(lugares) == 2
