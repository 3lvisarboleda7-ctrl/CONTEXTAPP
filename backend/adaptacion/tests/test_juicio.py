"""El juicio diario: los casos borde del 16/11 y las reglas de la decisión L."""

from __future__ import annotations

import inspect
import io
import json
import math
import sys
import uuid
from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from adaptacion_svc import consumidor, juicio
from adaptacion_svc.juicio import Evaluacion, juzgar
from contextapp_comun import bucle
from contextapp_comun import sobre as sb

# `juzgar` recibe el corte: el primer día que no se juzga (ver `corte_de`).
HOY = date(2026, 12, 20)
LIMA = timezone(timedelta(hours=-5))


def dia(n: int) -> date:
    """El día `n` antes del corte (1 = el último que se juzga)."""
    return HOY - timedelta(days=n)


def test_el_juicio_de_hoy_llega_hasta_anteayer():
    """Como la alerta de `calidad`: ayer todavía recibe datos tardíos."""
    assert juicio.corte_de(date(2026, 12, 21)) == date(2026, 12, 20)
    corte = juicio.corte_de(HOY)
    assert juzgar(alto(dia(1)), corte) is None  # ayer, todavía no
    j = juzgar(alto(dia(2)) + alto(dia(1)), corte)
    assert (j.dia, j.dias_con_datos) == (dia(2), 1)


def un_dia(d: date, *, total=10, con_pin=0, modo="activo", puntaje=0.5, fui_yo=None):
    return [
        Evaluacion(d, i < con_pin, modo, puntaje, fui_yo) for i in range(total)
    ]


def alto(d: date, **kw):  # 3 de 10: 30 % de PIN, sobre el 10 %
    return un_dia(d, con_pin=3, **kw)


def bajo(d: date, **kw):  # 0 de 10
    return un_dia(d, con_pin=0, **kw)


# --- Los casos borde del 16/11 ---------------------------------------------------


def test_tres_dias_cerrados_sobre_el_limite_son_un_cambio():
    j = juzgar(alto(dia(3)) + alto(dia(2)) + alto(dia(1)), HOY)
    assert j.cambio
    assert j.dias_con_datos == 3
    assert j.ultimas_tasas == (0.3, 0.3, 0.3)
    assert j.dia == dia(1)


def test_el_dia_en_curso_no_entra_aunque_este_a_medias():
    # Dos cerrados altos y hoy, a medias, alto: todavía no son tres.
    j = juzgar(alto(dia(2)) + alto(dia(1)) + alto(HOY), HOY)
    assert not j.cambio
    assert j.dias_con_datos == 2


def test_un_dia_futuro_no_entra_ni_apaga_el_juicio():
    """Un reloj adelantado un año dejaba un día «bajo» como el último."""
    futuro = HOY + timedelta(days=365)
    j = juzgar(alto(dia(3)) + alto(dia(2)) + alto(dia(1)) + bajo(futuro), HOY)
    assert j.cambio
    assert j.dias_con_datos == 3


def test_un_atrasado_que_completa_un_dia_viejo_entra_en_el_juicio_siguiente():
    viejo = un_dia(dia(3), total=4, con_pin=4)  # 4 evaluaciones: no se juzga
    resto = alto(dia(2)) + alto(dia(1))
    assert not juzgar(viejo + resto, HOY).cambio
    atrasado = [Evaluacion(dia(3), True, "activo", 0.9)]
    assert juzgar(viejo + resto + atrasado, HOY).cambio


def test_los_dias_con_pocas_aperturas_no_cortan_la_racha_ni_la_alargan():
    corto = un_dia(dia(3), total=4, con_pin=0)
    j = juzgar(alto(dia(5)) + alto(dia(4)) + corto + alto(dia(2)), HOY)
    assert j.cambio  # el corto no corta
    j = juzgar(alto(dia(3)) + alto(dia(2)) + un_dia(dia(1), total=4, con_pin=4), HOY)
    assert not j.cambio  # ni cuenta como tercer día
    assert j.dias_con_datos == 2
    assert j.ultimas_tasas == (0.3, 0.3)


def test_un_dia_bajo_entre_los_ultimos_tres_corta_el_cambio():
    assert not juzgar(alto(dia(3)) + bajo(dia(2)) + alto(dia(1)), HOY).cambio


def test_guarda_las_tasas_de_los_ultimos_tres_dias_con_datos():
    dias = [un_dia(dia(6 - i), con_pin=k) for i, k in enumerate((0, 1, 3, 4, 5))]
    j = juzgar([e for d in dias for e in d], HOY)
    assert j.ultimas_tasas == (0.3, 0.4, 0.5)
    assert j.dias_con_datos == 5


def test_los_dias_van_en_orden_de_fecha_y_no_de_llegada():
    """Un día viejo que llega al final (un celular que estuvo sin red) no es el último."""
    j = juzgar(alto(dia(1)) + alto(dia(2)) + bajo(dia(5)) + alto(dia(3)), HOY)
    assert j.cambio
    assert j.ultimas_tasas == (0.3, 0.3, 0.3)


def test_sin_nada_cerrado_no_hay_juicio():
    assert juzgar([], HOY) is None
    assert juzgar(alto(HOY), HOY) is None


# --- Decisión L: la pausa cuenta en la tasa, nunca en la recalibración -----------


def test_lo_de_la_pausa_cuenta_en_la_tasa():
    """Si el dueño pausa porque el PIN le molesta, el cambio tiene que verse."""
    j = juzgar(alto(dia(3), modo="pausado") + alto(dia(2), modo="pausado")
               + alto(dia(1), modo="pausado"), HOY)
    assert j.cambio
    assert j.ultimas_tasas == (0.3, 0.3, 0.3)


def test_lo_de_la_pausa_nunca_entra_a_la_recalibracion():
    propios = [Evaluacion(dia(1), False, "activo", float(i)) for i in range(100)]
    ajenos = [Evaluacion(dia(1), True, "pausado", 1000.0) for _ in range(50)]
    j = juzgar(propios + ajenos, HOY)
    assert j.puntajes == 100
    assert j.umbrales == pytest.approx((91.08, 97.02))  # numpy.percentile(0…99, 92) y (…, 98)


def test_la_sombra_si_entra_a_la_recalibracion():
    j = juzgar([Evaluacion(dia(1), False, "sombra", float(i)) for i in range(100)], HOY)
    assert j.puntajes == 100
    assert j.umbrales is not None


def test_sin_modo_anotado_cuenta_como_activo():
    j = juzgar([Evaluacion(dia(1), False, None, float(i)) for i in range(100)], HOY)
    assert j.puntajes == 100


def test_no_fui_yo_no_cuenta_en_nada():
    j = juzgar(alto(dia(3)) + alto(dia(2)) + bajo(dia(1))
               + un_dia(dia(1), total=10, con_pin=10, fui_yo=False), HOY)
    assert not j.cambio  # con ellas, el día 1 tendría 50 %
    assert j.ultimas_tasas == (0.3, 0.3, 0.0)
    # Los 6 PIN sin respuesta no entran a la recalibración; los negados ni se cuentan.
    assert (j.puntajes, j.sin_confirmar) == (24, 6)


def test_fui_yo_si_cuenta():
    j = juzgar(alto(dia(3), fui_yo=True) + alto(dia(2)) + alto(dia(1)), HOY)
    assert j.cambio
    assert (j.puntajes, j.sin_confirmar) == (24, 6)  # 10 confirmados, 7 y 7


# --- M17 (#169): 30 días, y lo que pidió PIN solo con «Fui yo» ---------------------


def test_lo_que_pidio_pin_entra_a_la_recalibracion_solo_con_fui_yo():
    propios = [Evaluacion(dia(1), False, "activo", float(i)) for i in range(99)]
    for fui_yo, entra in ((True, True), (None, False), (False, False)):
        j = juzgar([*propios, Evaluacion(dia(1), True, "activo", 1000.0, fui_yo)], HOY)
        assert j.puntajes == (100 if entra else 99)
        assert j.sin_confirmar == (1 if fui_yo is None else 0)
        assert (j.umbrales is not None) is entra
        if entra:
            assert j.umbrales[1] > 97  # el puntaje alto del dueño sube el P98 (sin él, 96,02)


def test_sin_pin_el_puntaje_entra_aunque_nadie_responda():
    j = juzgar([Evaluacion(dia(1), False, "activo", 1.0) for _ in range(100)], HOY)
    assert (j.puntajes, j.sin_confirmar) == (100, 0)


def test_en_sombra_no_se_pide_el_pin_y_el_puntaje_entra_sin_fui_yo():
    j = juzgar([Evaluacion(dia(1), True, "sombra", 1.0) for _ in range(100)], HOY)
    assert (j.puntajes, j.sin_confirmar) == (100, 0)


def test_con_pin_y_sin_modo_anotado_necesita_el_fui_yo():
    j = juzgar([Evaluacion(dia(1), True, None, 1.0, f) for f in (None, True)], HOY)
    assert (j.puntajes, j.sin_confirmar) == (1, 1)


def test_lo_de_la_pausa_queda_fuera_aunque_diga_fui_yo_y_no_se_cuenta_como_sin_confirmar():
    j = juzgar([Evaluacion(dia(1), True, "pausado", 1.0, f) for f in (None, True)], HOY)
    assert (j.puntajes, j.sin_confirmar) == (0, 0)


def test_sin_confirmar_cuenta_solo_lo_que_habria_entrado():
    fuera = [
        Evaluacion(dia(31), True, "activo", 1.0),       # fuera de la ventana
        Evaluacion(HOY, True, "activo", 1.0),           # el día del corte
        Evaluacion(dia(1), True, "activo", None),       # sin puntaje
        Evaluacion(dia(1), True, "activo", math.inf),   # no finito
    ]
    assert juzgar([*fuera, Evaluacion(dia(30), True, "activo", 1.0)], HOY).sin_confirmar == 1


def test_lo_sin_confirmar_sigue_contando_en_la_tasa_de_pin():
    j = juzgar(alto(dia(3)) + alto(dia(2)) + alto(dia(1)), HOY)
    assert j.cambio and j.ultimas_tasas == (0.3, 0.3, 0.3)


def test_la_recalibracion_usa_los_ultimos_30_dias():
    vieja = [Evaluacion(dia(31), False, "activo", 1000.0) for _ in range(100)]
    j = juzgar(vieja + [Evaluacion(dia(30), False, "activo", 1.0) for _ in range(99)], HOY)
    assert j.puntajes == 99  # el día 31 queda fuera; el 30 entra
    assert j.umbrales is None  # con 99 no se recalibra


def test_con_100_puntajes_de_la_ventana_se_recalibra():
    j = juzgar([Evaluacion(dia(30), False, "activo", 1.0) for _ in range(100)], HOY)
    assert j.umbrales == (1.0, 1.0)


def test_un_puntaje_nulo_cuenta_en_la_tasa_pero_no_en_la_recalibracion():
    j = juzgar(alto(dia(3), puntaje=None) + alto(dia(2), puntaje=None)
               + alto(dia(1), puntaje=math.nan), HOY)
    assert j.cambio
    assert j.puntajes == 0


def test_el_esquema_es_el_del_consumidor():
    assert juicio.ESQUEMA == consumidor.ESQUEMA


def test_el_consumidor_juzga_cada_hora():
    cada = inspect.signature(consumidor.juzgar_cada_hora).parameters["cada"].default
    assert cada == 3600


def test_hoy_es_el_dia_de_lima_y_no_el_de_utc(monkeypatch):
    instante = datetime(2026, 12, 20, 2, 0, tzinfo=UTC)  # las 21:00 del 19 en Lima

    class Reloj(datetime):
        @classmethod
        def now(cls, tz=None):
            return instante.astimezone(tz) if tz else instante.replace(tzinfo=None)

        @classmethod
        def utcnow(cls):
            return instante.replace(tzinfo=None)

    monkeypatch.setattr(juicio, "datetime", Reloj)
    assert juicio.hoy_en_lima() == date(2026, 12, 19)


def test_hoy_a_mano_solo_va_con_el_outbox(monkeypatch):
    monkeypatch.delenv("SUPABASE_DB_URL", raising=False)
    with pytest.raises(SystemExit) as e:
        bucle.ejecutar(juicio.main(["--hoy", "2026-12-20"]))
    assert e.value.code == 2


@pytest.mark.parametrize("hoy", ["0001-01-01", "0001-01-31", "2026-13-01"])
def test_hoy_a_mano_necesita_la_espera_y_los_dias_de_la_recalibracion(monkeypatch, hoy):
    monkeypatch.delenv("SUPABASE_DB_URL", raising=False)
    with pytest.raises(SystemExit) as e:
        bucle.ejecutar(juicio.main(["--outbox", "--hoy", hoy]))
    assert e.value.code == 2


def test_hoy_a_mano_con_justo_lo_necesario_vale(monkeypatch):
    monkeypatch.delenv("SUPABASE_DB_URL", raising=False)
    with pytest.raises(SystemExit) as e:  # pasa la fecha y se detiene en la URL
        bucle.ejecutar(juicio.main(["--outbox", "--hoy", "0001-02-01"]))
    assert "SUPABASE_DB_URL" in str(e.value.code)


def test_la_ayuda_se_puede_redirigir_a_un_archivo_en_windows(monkeypatch):
    """Con la salida redirigida, Windows escribe en cp1252: un carácter de fuera la tumbaba."""
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="cp1252"))
    with pytest.raises(SystemExit) as e:
        bucle.ejecutar(juicio.main(["--help"]))
    assert e.value.code == 0


def test_imprime_el_juicio_de_cada_uno(capsys):
    juicio._imprimir({
        "P02": juicio.Juicio(date(2026, 12, 19), 2, (0.3, 0.0), False, 40, None),
        "P01": juicio.Juicio(date(2026, 12, 19), 3, (0.3, 0.3, 0.3), True, 100, (1.0, 2.0)),
    })
    assert capsys.readouterr().out == (
        "P01  al 2026-12-19  3 días con datos  últimas tasas: 30.0%, 30.0%, 30.0%"
        "  CAMBIO DE HÁBITOS  P92 1, P98 2\n"
        "P02  al 2026-12-19  2 días con datos  últimas tasas: 30.0%, 0.0%"
        "  sin cambio  sin recalibrar (40 de 100 puntajes)\n"
    )


def test_imprime_cuantos_puntajes_quedaron_sin_confirmar(capsys):
    for umbrales in (None, (1.0, 2.0)):
        juicio._imprimir({"P01": juicio.Juicio(date(2026, 12, 19), 2, (0.3, 0.0), False, 40,
                                               umbrales, sin_confirmar=7)})
        assert capsys.readouterr().out.endswith("; 7 con PIN y sin «Fui yo», fuera\n")


def test_una_tasa_apenas_sobre_el_limite_no_se_lee_como_el_limite(capsys):
    """3 de 29 es 10,3 %: más del 10 %, y así se tiene que leer en el aviso."""
    juicio._imprimir({"P01": juicio.Juicio(date(2026, 12, 19), 3, (3 / 29,) * 3, True, 87, None)})
    assert "últimas tasas: 10.3%, 10.3%, 10.3%" in capsys.readouterr().out


def test_la_etiqueta_del_cambio_sale_del_juicio_y_no_de_la_ultima_tasa(capsys):
    """Un día bajo entre los tres últimos corta el cambio, aunque el último pase el 10 %."""
    juicio._imprimir({"P01": juicio.Juicio(date(2026, 12, 19), 3, (0.3, 0.05, 0.3), False, 30,
                                           None)})
    salida = capsys.readouterr().out
    assert "sin cambio" in salida
    assert "CAMBIO DE HÁBITOS" not in salida
    # Dos días altos todavía no son tres.
    juicio._imprimir({"P01": juicio.Juicio(date(2026, 12, 19), 2, (0.3, 0.3), False, 20, None)})
    assert "sin cambio" in capsys.readouterr().out


def test_el_outbox_sin_hoy_juzga_con_el_dia_de_lima(monkeypatch, capsys):
    class Conexion:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *excepcion):
            return False

    async def conectar(*args, **kwargs):
        return Conexion()

    vistos = []

    async def juzgar(datos, hoy, registro):
        vistos.append(hoy)
        return {}

    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://127.0.0.1:1/falsa")
    monkeypatch.setattr(juicio.psycopg.AsyncConnection, "connect", conectar)
    monkeypatch.setattr(juicio, "juzgar_el_outbox", juzgar)
    monkeypatch.setattr(juicio, "hoy_en_lima", lambda: date(2026, 12, 21))
    bucle.ejecutar(juicio.main(["--outbox"]))
    assert vistos == [date(2026, 12, 21)]
    assert capsys.readouterr().out.endswith("nadie que juzgar\n")
    # Con --hoy manda el día pedido, no el de hoy.
    bucle.ejecutar(juicio.main(["--outbox", "--hoy", "2026-12-17"]))
    assert vistos == [date(2026, 12, 21), date(2026, 12, 17)]


def test_imprime_solo_el_comienzo_del_uuid(capsys):
    quien = str(uuid.uuid4())
    juicio._imprimir({quien: juicio.Juicio(date(2026, 12, 19), 3, (0.3,) * 3, True, 30, None)})
    salida = capsys.readouterr().out
    assert salida.startswith(f"{quien[:8]}  al 2026-12-19")
    assert quien not in salida


def test_imprime_cuando_no_hay_nadie(capsys):
    juicio._imprimir({})
    assert capsys.readouterr().out == "nadie que juzgar\n"


# --- El outbox de dev (prueba de campo) ------------------------------------------

P1 = "11111111-1111-1111-1111-111111111111"
P2 = "22222222-2222-2222-2222-222222222222"
MOMENTO = datetime(2026, 12, 19, 10, 0, tzinfo=LIMA)


def _crudo(tipo, data, participante, *, origen="prueba", momento=MOMENTO) -> dict:
    return {
        "specversion": "1.0", "id": str(uuid.uuid4()),
        "source": "/contextapp/mobile", "type": f"pe.uni.contextapp.{tipo}",
        "time": momento.isoformat(), "subject": participante,
        "datacontenttype": "application/json", "dataschema": f"contracts/eventos/{tipo}.json",
        "correlationid": "7f3a1c20-0000-4000-8000-000000000001", "origen": origen,
        "recibidoen": "2026-12-19T15:00:00Z", "data": data,
    }


def _sobre(tipo, data, participante, **kw):
    return sb.leer(_crudo(tipo, data, participante, **kw))


def evaluado(participante, rid, *, nivel="medio", modo="activo", puntaje=0.7, **kw):
    accion = "pidio_pin" if modo == "activo" and nivel != "bajo" else "permitio"
    return _sobre("riesgo.evaluado.v1", {
        "eventoRiesgoId": rid, "modeloVersion": "v1", "puntaje": puntaje, "nivel": nivel,
        "accion": accion, "modo": modo, "esCritica": True}, participante, **kw)


def confirmado(participante, rid, fui_yo, *, momento=MOMENTO + timedelta(seconds=30)):
    return _sobre("riesgo.confirmado.v1", {"eventoRiesgoId": rid, "fuiYo": fui_yo},
                  participante, momento=momento)


def rid(n: int) -> str:
    return f"9e5f0000-0000-4000-8000-{n:012d}"


def test_del_outbox_la_prueba_cuenta_y_el_simulacro_no():
    ev = juicio.desde_sobres([
        evaluado(P1, rid(1)),
        evaluado(P1, rid(2), origen="simulacro"),
        evaluado(P1, rid(3), origen="real"),
    ])
    assert len(ev[P1]) == 2


def test_del_outbox_una_evaluacion_repetida_cuenta_una_vez():
    ev = juicio.desde_sobres([evaluado(P1, rid(1)), evaluado(P1, rid(1), nivel="bajo")])
    assert len(ev[P1]) == 1
    assert ev[P1][0].con_pin  # la primera manda


def test_del_outbox_la_primera_respuesta_valida_manda():
    ev = juicio.desde_sobres([
        evaluado(P1, rid(1)),
        confirmado(P1, rid(1), False, momento=MOMENTO - timedelta(minutes=1)),  # antes: no vale
        confirmado(P1, rid(1), True),
        confirmado(P1, rid(1), False, momento=MOMENTO + timedelta(minutes=5)),
    ])
    assert ev[P1][0].fui_yo is True


def test_del_outbox_la_respuesta_puede_llegar_antes_que_su_evaluacion():
    ev = juicio.desde_sobres([confirmado(P1, rid(1), False), evaluado(P1, rid(1))])
    assert ev[P1][0].fui_yo is False


def test_del_outbox_nadie_responde_por_la_evaluacion_de_otro():
    ev = juicio.desde_sobres([evaluado(P1, rid(1)), confirmado(P2, rid(1), False)])
    assert ev[P1][0].fui_yo is None


def test_del_outbox_el_dia_es_el_de_lima_y_guarda_modo_y_puntaje():
    tarde = datetime(2026, 12, 19, 23, 30, tzinfo=LIMA)  # 04:30 UTC del 20
    ev = juicio.desde_sobres([evaluado(P1, rid(1), modo="pausado", puntaje=None,
                                       nivel="alto", momento=tarde)])
    assert ev[P1] == [Evaluacion(date(2026, 12, 19), True, "pausado", None, None)]


def test_del_outbox_un_puntaje_imposible_no_cuenta():
    ev = juicio.desde_sobres([evaluado(P1, rid(1), puntaje=10**400), evaluado(P1, rid(2))])
    assert len(ev[P1]) == 1


@pytest.mark.parametrize("literal", ["1e400", "1" + "0" * 400 + ".5"])
def test_del_outbox_un_puntaje_que_se_vuelve_infinito_no_cuenta(literal):
    """Leído del texto del outbox, como en `juzgar_el_outbox`: llega como `inf`."""
    crudo = _crudo("riesgo.evaluado.v1", {
        "eventoRiesgoId": rid(1), "modeloVersion": "v1", "puntaje": "PUNTAJE",
        "nivel": "medio", "accion": "pidio_pin", "modo": "activo", "esCritica": True}, P1)
    infinito = sb.leer(json.dumps(crudo).replace('"PUNTAJE"', literal))
    assert math.isinf(infinito.campo("puntaje"))
    ev = juicio.desde_sobres([infinito, evaluado(P1, rid(2))])
    assert len(ev[P1]) == 1


def test_del_outbox_una_imposible_no_ocupa_el_lugar_de_la_siguiente():
    """El consumidor manda la primera a la DLQ y guarda la repetida que sí se puede."""
    ev = juicio.desde_sobres([evaluado(P1, rid(1), puntaje=10**400),
                              evaluado(P1, rid(1), nivel="bajo", puntaje=0.2)])
    assert ev[P1] == [Evaluacion(date(2026, 12, 19), False, "activo", 0.2, None)]


def test_del_outbox_una_hora_sin_dia_en_lima_no_cuenta():
    lejos = sb.leer(_crudo("riesgo.evaluado.v1", {
        "eventoRiesgoId": rid(1), "modeloVersion": "v1", "puntaje": 0.5, "nivel": "bajo",
        "accion": "permitio", "modo": "activo", "esCritica": True}, P1,
        momento=datetime(1, 1, 1, tzinfo=timezone(timedelta(hours=5)))))
    ev = juicio.desde_sobres([lejos, evaluado(P1, rid(2))])
    assert len(ev[P1]) == 1


def test_del_outbox_el_id_es_unico_entre_participantes():
    """Como en eventos_riesgo y en la PC: la primera evaluación con ese id lo ocupa."""
    ev = juicio.desde_sobres([evaluado(P1, rid(1), nivel="bajo"), evaluado(P2, rid(1))])
    assert len(ev[P1]) == 1
    assert P2 not in ev


def test_del_outbox_el_simulacro_ocupa_la_fila_de_supabase_pero_no_la_de_la_pc():
    """La respuesta se anota en la fila del simulacro, que es del mismo participante,
    y el juicio de la PC la lee por su id: también la evaluación de prueba queda negada."""
    ev = juicio.desde_sobres([
        evaluado(P1, rid(1), origen="simulacro"),
        evaluado(P1, rid(1)),
        confirmado(P1, rid(1), False),
    ])
    assert len(ev[P1]) == 1
    assert ev[P1][0].fui_yo is False


def test_del_outbox_la_respuesta_a_la_fila_de_otro_no_cuenta():
    """P2 evaluó primero con ese id: la fila de Supabase es suya, no de P1."""
    ev = juicio.desde_sobres([
        evaluado(P2, rid(1), origen="simulacro"),
        evaluado(P1, rid(1)),
        confirmado(P1, rid(1), False),
    ])
    assert ev[P1][0].fui_yo is None


def test_del_outbox_la_respuesta_de_otro_en_su_fila_no_niega_la_propia():
    """P2 niega su simulacro; la evaluación de P1 con ese id no tiene fila en Supabase."""
    ev = juicio.desde_sobres([
        evaluado(P2, rid(1), origen="simulacro"),
        evaluado(P1, rid(1)),
        confirmado(P2, rid(1), False),
    ])
    assert ev[P1][0].fui_yo is None


def test_del_outbox_una_imposible_no_se_lleva_la_respuesta_pendiente():
    """El consumidor manda la imposible a la DLQ con la pendiente intacta, y la
    aplica a la evaluación que sí se puede."""
    ev = juicio.desde_sobres([
        confirmado(P1, rid(1), False),
        evaluado(P1, rid(1), puntaje=10**400),
        evaluado(P1, rid(1), nivel="bajo", puntaje=0.2),
    ])
    assert ev[P1] == [Evaluacion(date(2026, 12, 19), False, "activo", 0.2, False)]


def test_del_outbox_una_respuesta_a_la_misma_hora_vale():
    ev = juicio.desde_sobres([evaluado(P1, rid(1)), confirmado(P1, rid(1), False, momento=MOMENTO)])
    assert ev[P1][0].fui_yo is False


def test_del_outbox_el_dia_de_una_hora_en_utc_es_el_de_lima():
    utc = datetime(2026, 12, 20, 4, 30, tzinfo=UTC)  # las 23:30 del 19 en Lima
    ev = juicio.desde_sobres([evaluado(P1, rid(1), momento=utc)])
    assert ev[P1][0].dia == date(2026, 12, 19)


def test_del_outbox_solo_queda_pendiente_la_primera_respuesta_anticipada():
    """Como en respuestas_pendientes (`on conflict do nothing`): si la primera
    tiene una hora anterior a la evaluación, la tabla la rechaza, y la segunda,
    que también llegó antes, ya se había perdido."""
    ev = juicio.desde_sobres([
        confirmado(P1, rid(1), False, momento=MOMENTO - timedelta(minutes=1)),
        confirmado(P1, rid(1), True),
        evaluado(P1, rid(1)),
    ])
    assert ev[P1][0].fui_yo is None


def test_del_outbox_tras_una_pendiente_rechazada_vale_la_que_llega_despues():
    ev = juicio.desde_sobres([
        confirmado(P1, rid(1), True, momento=MOMENTO - timedelta(minutes=1)),
        evaluado(P1, rid(1)),
        confirmado(P1, rid(1), False),
    ])
    assert ev[P1][0].fui_yo is False


def test_del_outbox_la_pendiente_manda_sobre_la_que_llega_despues():
    ev = juicio.desde_sobres([
        confirmado(P1, rid(1), True),
        evaluado(P1, rid(1)),
        confirmado(P1, rid(1), False),
    ])
    assert ev[P1][0].fui_yo is True
