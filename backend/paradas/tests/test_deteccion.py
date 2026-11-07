"""Los mismos casos de `ml/tests/test_paradas.py`: las dos versiones deben coincidir."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from paradas_svc.deteccion import (
    Punto,
    detectar_paradas,
    distancia_m,
    muestra_valida,
    quitar_saltos,
)

LIMA = timezone(timedelta(hours=-5))
LUNES = datetime(2026, 11, 2, tzinfo=LIMA)
UNI = (-12.0230, -77.0480)


def puntos(desde: datetime, horas: float, lugar: tuple[float, float], cada_min: int = 15):
    n = int(horas * 60 / cada_min) + 1
    return [
        Punto(desde + timedelta(minutes=cada_min * i), lugar[0], lugar[1]) for i in range(n)
    ]


def test_distancia_de_un_grado_de_latitud():
    assert distancia_m(0, 0, 1, 0) == pytest.approx(111_195, abs=1)


def test_una_parada_larga_y_su_centro():
    [parada] = detectar_paradas(puntos(LUNES + timedelta(hours=9), 2, UNI))
    assert parada.duracion_s == 2 * 3600
    assert parada.latitud == pytest.approx(UNI[0])
    assert parada.n_puntos == 9


def test_menos_de_cinco_minutos_no_es_parada():
    assert detectar_paradas(puntos(LUNES, 0.05, UNI, cada_min=1)) == []  # 3 min


def test_un_hueco_largo_corta_la_parada():
    filas = puntos(LUNES, 1, UNI) + puntos(LUNES + timedelta(hours=5), 1, UNI)
    assert len(detectar_paradas(filas)) == 2


def test_moverse_mas_de_65_m_termina_la_parada():
    lejos = (UNI[0] + 0.001, UNI[1])  # ~110 m
    filas = puntos(LUNES, 1, UNI) + puntos(LUNES + timedelta(hours=1, minutes=15), 1, lejos)
    assert len(detectar_paradas(filas)) == 2


def test_el_orden_de_llegada_no_cambia_el_resultado():
    filas = puntos(LUNES, 2, UNI)
    assert detectar_paradas(list(reversed(filas))) == detectar_paradas(filas)


def test_un_pico_de_gps_se_quita():
    filas = puntos(LUNES, 1, UNI)
    pico = Punto(LUNES + timedelta(minutes=20), UNI[0] + 1.0, UNI[1])  # ~111 km en 5 min
    con_pico = sorted([*filas, pico], key=lambda p: p.capturado_en)
    assert pico not in quitar_saltos(con_pico)
    assert len(quitar_saltos(con_pico)) == len(filas)


def test_un_viaje_rapido_que_no_vuelve_se_conserva():
    ida = [
        Punto(LUNES, UNI[0], UNI[1]),
        Punto(LUNES + timedelta(minutes=5), UNI[0], UNI[1]),
        Punto(LUNES + timedelta(minutes=10), UNI[0] + 1.0, UNI[1]),
        Punto(LUNES + timedelta(minutes=15), UNI[0] + 1.0, UNI[1]),
    ]
    assert quitar_saltos(ida) == ida


@pytest.mark.parametrize(
    ("precision", "adelanto_s", "esperado"),
    [
        (None, 0, True),
        (100.0, 0, True),
        (100.1, 0, False),
        (10.0, 120, True),
        (10.0, 121, False),
    ],
)
def test_muestra_valida(precision, adelanto_s, esperado):
    capturado = LUNES + timedelta(seconds=adelanto_s)
    assert muestra_valida(capturado, LUNES, precision) is esperado


def test_muestra_sin_hora_de_recepcion_se_acepta():
    assert muestra_valida(LUNES, None, None) is True
