"""La aritmética de las ventanas, sin base de datos.

Es la parte más fácil de equivocar y la que decide quién cuenta como
participante válido (PLAN §6.1): si el cálculo está mal, el 23/11 el dataset
dice que hay 18 válidos y en realidad hay 12, o al revés.

La versión anterior de estas pruebas daba falsa confianza: le pasaba a
`ventana_de()` datetimes de Lima y comprobaba que el resultado fuera de Lima.
Nunca probó lo que de verdad pasa en producción, que es que el dato llega en
UTC, porque `recibido_en` lo pone Supabase con `now()`. Por eso el bug de las
cinco horas pasó desapercibido.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from calidad_svc import cobertura

LIMA = timezone(timedelta(hours=-5))


def en_lima(mes: int, dia: int, hora: int, minuto: int = 0) -> datetime:
    return datetime(2026, mes, dia, hora, minuto, tzinfo=LIMA)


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
    dia, v = cobertura.ventana_de(en_lima(10, 20, hora, minuto))
    assert v == esperada
    assert dia == date(2026, 10, 20)


def test_el_indice_nunca_se_sale_del_rango():
    """`ventanas_vistas` tiene un check de 0 a 95: un índice fuera de rango
    haría fallar el insert y el evento se reintentaría para siempre."""
    for h in range(24):
        for m in (0, 7, 14, 15, 29, 30, 44, 45, 59):
            _, v = cobertura.ventana_de(en_lima(10, 20, h, m))
            assert 0 <= v <= 95


# --- La regresión de las cinco horas -----------------------------------------


def test_el_mismo_instante_da_la_misma_ventana_venga_como_venga():
    """ESTA es la prueba que faltaba.

    `recibido_en` llega de Supabase en UTC, no en la hora de Lima. Si
    `ventana_de` usara la hora tal como viene, el mismo instante caería en dos
    días distintos según cómo estuviera representado, y la cobertura de un día
    mezclaría dos. Con 34 días de recolección, eso corre el conteo entero.
    """
    lima = en_lima(10, 12, 21, 0)       # 21:00 del lunes en Lima
    utc = lima.astimezone(UTC)          # 02:00 del martes en UTC

    assert lima == utc, "son el mismo instante, solo cambia la representación"
    assert cobertura.ventana_de(lima) == cobertura.ventana_de(utc)
    # Y el resultado es el día que vivió esa persona, no el de UTC.
    assert cobertura.ventana_de(utc) == (date(2026, 10, 12), 84)


def test_la_noche_de_lima_no_se_va_al_dia_siguiente():
    """Entre las 19:00 y la medianoche de Lima ya es el día siguiente en UTC.

    Es la franja donde más se usa el celular, así que si se contara en UTC el
    error no sería un detalle: se llevaría al día siguiente buena parte de las
    ventanas de cada noche.
    """
    for hora in (19, 20, 22, 23):
        momento = en_lima(10, 12, hora).astimezone(UTC)
        dia, _ = cobertura.ventana_de(momento)
        assert dia == date(2026, 10, 12), f"las {hora}:00 de Lima se fueron a {dia}"


def test_un_datetime_sin_zona_se_rechaza():
    """Un datetime naive asume la zona del servidor, que en un contenedor es
    UTC. Aceptarlo en silencio es exactamente el bug que esto evita."""
    with pytest.raises(ValueError, match="zona horaria"):
        cobertura.ventana_de(datetime(2026, 10, 12, 21, 0))


def test_hoy_es_el_dia_de_lima():
    """`date.today()` da el día del servidor. A partir de las 19:00 de Lima eso
    ya es mañana en UTC, y la cobertura "de hoy" se compararía contra un día
    que todavía no empezó."""
    assert cobertura.hoy() == cobertura.ahora().date()
    assert cobertura.ahora().tzinfo is not None


# --- Umbrales ----------------------------------------------------------------


def test_el_umbral_es_el_del_participante_valido():
    """Avisar antes llenaría el log de alertas por un día flojo; avisar después
    sería avisar cuando ya se perdió al participante."""
    assert cobertura.UMBRAL_ALERTA == 0.70


def test_dia_anterior():
    assert cobertura.dia_anterior(date(2026, 10, 20)) == date(2026, 10, 19)
    # Cruce de mes, que es donde suele romperse un cálculo hecho a mano.
    assert cobertura.dia_anterior(date(2026, 11, 1)) == date(2026, 10, 31)


# --- Por hora del evento, acotada por la recepción (S14) -----------------------


def test_cuenta_por_la_hora_del_evento():
    """Un lote que llega a las 20:00 con usos de las 08:00 cubre las 08:00: el
    dato existe desde entonces, aunque el celular lo mandara después (M15)."""
    ocurrido, recibido = en_lima(11, 10, 8, 0), en_lima(11, 10, 20, 0).astimezone(UTC)
    assert cobertura.momento_de_cobertura(ocurrido, recibido) == ocurrido


@pytest.mark.parametrize(
    ("atraso", "usa_el_evento"),
    [
        (timedelta(days=7), True),                          # el borde, todavía cuenta
        (timedelta(days=7, seconds=1), False),              # más viejo: manda la recepción
        (timedelta(minutes=-5), True),                      # reloj 5 min adelantado
        (timedelta(minutes=-5, seconds=-1), False),         # más adelantado: la recepción
    ],
)
def test_los_bordes_del_reloj_mal_puesto(atraso, usa_el_evento):
    recibido = en_lima(11, 20, 12, 0)
    ocurrido = recibido - atraso
    esperado = ocurrido if usa_el_evento else recibido
    assert cobertura.momento_de_cobertura(ocurrido, recibido) == esperado


def test_sin_recepcion_usa_el_evento():
    assert cobertura.momento_de_cobertura(en_lima(11, 20, 9), None) == en_lima(11, 20, 9)


def test_las_alertas_esperan_dos_dias():
    """Al 08/11, el 1 % de los eventos llegaba más de 23,6 h tarde: revisar ayer
    daría alertas falsas."""
    assert cobertura.dia_a_revisar(date(2026, 11, 20)) == date(2026, 11, 18)
    assert cobertura.dia_a_revisar(date(2026, 12, 1)) == date(2026, 11, 29)


def test_el_recalculo_cuenta_los_mismos_tipos_que_llegan_a_calidad():
    """Si definitions.json cambia y el recálculo no, el pasado se contaría
    distinto del presente."""
    import json
    from pathlib import Path

    from calidad_svc import recalcular

    definiciones = json.loads(
        (Path(__file__).resolve().parents[3] / "infra/rabbitmq/definitions.json").read_text(
            encoding="utf-8"))
    enlazados = {b["routing_key"] for b in definiciones["bindings"]
                 if b["destination"] == "calidad.q"}
    # participante.retirado borra la cobertura: no se cuenta como dato.
    assert set(recalcular.TIPOS) == enlazados - {"participante.retirado"}
