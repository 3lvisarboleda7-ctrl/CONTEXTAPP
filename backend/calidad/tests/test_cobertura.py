"""La aritmética de las ventanas, sin base de datos.

Es la parte más fácil de equivocar y la que decide quién cuenta como
participante válido (PLAN §6.1): si el cálculo está mal, el 23/11 el dataset
dice que hay 18 válidos y en realidad hay 12, o al revés.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from calidad_svc import cobertura


def test_hay_96_ventanas_al_dia():
    """15 min es el mínimo de WorkManager en Android, no una elección nuestra."""
    assert cobertura.VENTANAS_POR_DIA == 96
    assert cobertura.MINUTOS_VENTANA == 15


@pytest.mark.parametrize(
    "hora,minuto,esperada",
    [
        (0, 0, 0),      # primera del día
        (0, 14, 0),     # sigue siendo la primera
        (0, 15, 1),     # cambia justo en el minuto 15
        (12, 0, 48),    # mediodía, la mitad
        (23, 45, 95),   # última
        (23, 59, 95),   # el último minuto no crea una ventana 96
    ],
)
def test_indice_de_ventana(hora, minuto, esperada):
    dia, v = cobertura.ventana_de(datetime(2026, 10, 20, hora, minuto))
    assert v == esperada
    assert dia == date(2026, 10, 20)


def test_el_indice_nunca_se_sale_del_rango():
    """`ventanas_vistas` tiene un check de 0 a 95: un índice fuera de rango
    haría fallar el insert y el evento se reintentaría para siempre."""
    for h in range(24):
        for m in (0, 7, 14, 15, 29, 30, 44, 45, 59):
            _, v = cobertura.ventana_de(datetime(2026, 10, 20, h, m))
            assert 0 <= v <= 95


def test_se_usa_la_hora_local_y_no_utc():
    """«Su día» es el día que vivió esa persona.

    En Lima (UTC-5), las 21:00 del 20/10 son las 02:00 UTC del 21/10. Si se
    contara en UTC, el día de cada participante se cortaría a las 19:00 y la
    cobertura de un día mezclaría dos.
    """
    lima = datetime(2026, 10, 20, 21, 0, tzinfo=timezone(timedelta(hours=-5)))
    dia, v = cobertura.ventana_de(lima)
    assert dia == date(2026, 10, 20), "el día tiene que ser el local, no el UTC"
    assert v == 84  # 21 * 60 / 15


def test_el_umbral_es_el_del_participante_valido():
    """Avisar antes llenaría el log de alertas por un día flojo; avisar después
    sería avisar cuando ya se perdió al participante."""
    assert cobertura.UMBRAL_ALERTA == 0.70


def test_dia_anterior():
    assert cobertura.dia_anterior(date(2026, 10, 20)) == date(2026, 10, 19)
    # Cruce de mes, que es donde suele romperse un cálculo hecho a mano.
    assert cobertura.dia_anterior(date(2026, 11, 1)) == date(2026, 10, 31)
