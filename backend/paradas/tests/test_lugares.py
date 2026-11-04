from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
from paradas_svc.deteccion import Parada
from paradas_svc.lugares import (
    SIN_LUGAR,
    VENTANA_CASA,
    agrupar,
    resumir,
    segundos_en_ventana,
)

LIMA = timezone(timedelta(hours=-5))
LUNES = datetime(2026, 11, 2, tzinfo=LIMA)
CASA = (-12.0500, -77.0400)
UNI = (-12.0230, -77.0480)
OTRO = (-12.1000, -77.0000)


def parada(inicio: datetime, horas: float, lugar: tuple[float, float]) -> Parada:
    return Parada(inicio, inicio + timedelta(hours=horas), lugar[0], lugar[1], 5)


def semana() -> list[Parada]:
    filas = []
    for d in range(5):
        dia = LUNES + timedelta(days=d)
        filas.append(parada(dia + timedelta(hours=-4), 12, CASA))
        filas.append(parada(dia + timedelta(hours=9), 8, UNI))
    return filas


def test_la_ventana_de_casa_cruza_la_medianoche():
    lunes_20 = LUNES + timedelta(hours=20)
    assert segundos_en_ventana(lunes_20, lunes_20 + timedelta(hours=8), VENTANA_CASA) == 8 * 3600


def test_la_ventana_de_casa_salta_el_fin_de_semana():
    sabado_20 = LUNES + timedelta(days=5, hours=20)
    assert segundos_en_ventana(sabado_20, sabado_20 + timedelta(hours=8), VENTANA_CASA) == 0


def test_la_ventana_se_cuenta_en_hora_de_lima_aunque_llegue_en_utc():
    """Las 22:00 UTC del lunes son las 17:00 en Lima: la noche todavía no empieza."""
    inicio = datetime(2026, 11, 2, 22, 0, tzinfo=UTC)
    assert segundos_en_ventana(inicio, inicio + timedelta(hours=1), VENTANA_CASA) == 0


def test_encuentra_la_casa_y_la_uni():
    paradas = semana()
    lugares = resumir(paradas, agrupar(paradas))
    assert len(lugares) == 2
    casa = next(x for x in lugares if x.tipo == "casa")
    trabajo = next(x for x in lugares if x.tipo == "trabajo")
    assert (casa.latitud, casa.longitud) == pytest.approx(CASA, abs=1e-4)
    assert (trabajo.latitud, trabajo.longitud) == pytest.approx(UNI, abs=1e-4)
    assert casa.visitas == trabajo.visitas == 5


def test_una_visita_unica_no_es_lugar_habitual():
    paradas = [*semana(), parada(LUNES + timedelta(days=5, hours=12), 2, OTRO)]
    etiquetas = agrupar(paradas)
    assert etiquetas[-1] == SIN_LUGAR
    assert len(resumir(paradas, etiquetas)) == 2


def test_sin_tiempo_en_ninguna_ventana_todo_es_otro():
    """Dos visitas de sábado a mediodía: lugar habitual, ni casa ni trabajo."""
    paradas = [
        parada(LUNES + timedelta(days=5, hours=12), 2, OTRO),
        parada(LUNES + timedelta(days=12, hours=12), 2, OTRO),
    ]
    [lugar] = resumir(paradas, agrupar(paradas))
    assert lugar.tipo == "otro"


def test_sin_paradas_no_hay_lugares():
    assert agrupar([]) == []
    assert resumir([], []) == []
