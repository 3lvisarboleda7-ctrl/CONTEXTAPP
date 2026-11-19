"""El consumidor de adaptación contra las dos bases de verdad (Supabase y la PC)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from adaptacion_svc import consumidor
from conftest import LIMA, SIN_ENTORNO, sobre
from contextapp_comun import Permanente
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]

LOG = obs.configurar_log("prueba")
LUNES = datetime(2026, 11, 16, 10, 0, tzinfo=LIMA)


@pytest.fixture
async def base(servicios):
    async with servicios.cursor() as cur:
        await consumidor.preparar(cur)
    return servicios


def evaluado(participante, *, nivel="medio", accion="pidio_pin", modo="activo",
             puntaje=0.73, momento=LUNES, origen="real", riesgo_id=None, **extra) -> dict:
    data = {"eventoRiesgoId": riesgo_id or str(uuid.uuid4()), "modeloVersion": "v1",
            "puntaje": puntaje, "nivel": nivel, "accion": accion, "modo": modo,
            "esCritica": True, "categoria": "banca", "actividad": "quieto", **extra}
    return sobre("riesgo.evaluado.v1", data, participante, origen=origen, momento=momento)


def confirmado(participante, riesgo_id, *, fui_yo=True, momento=LUNES + timedelta(seconds=20)):
    return sobre("riesgo.confirmado.v1", {"eventoRiesgoId": riesgo_id, "fuiYo": fui_yo},
                 participante, momento=momento)


async def atender(base, datos, crudo: dict) -> None:
    await consumidor.procesar(base, datos, sb.leer(crudo), LOG)


async def filas_riesgo(datos, participante) -> list[tuple]:
    async with datos.cursor() as cur:
        await cur.execute(
            "select evento_id::text, puntaje, nivel, accion, modo, actividad, origen,"
            " fui_yo, respondido_en from public.eventos_riesgo"
            " where participante_id = %s order by ocurrido_en, evento_id",
            (participante,),
        )
        return await cur.fetchall()


async def tasas(base, participante) -> list:
    async with base.cursor() as cur:
        return [tasa for _, tasa in await consumidor.tasas_por_dia(cur, participante)]


async def marcado(base, crudo) -> bool:
    async with base.cursor() as cur:
        await cur.execute("select 1 from adaptacion.eventos_procesados where evento_id = %s",
                          (crudo["id"],))
        return await cur.fetchone() is not None


async def test_una_evaluacion_llega_a_eventos_riesgo_con_su_id_de_riesgo(base, datos, alta):
    crudo = evaluado(alta)
    await atender(base, datos, crudo)
    [fila] = await filas_riesgo(datos, alta)
    # evento_id es el eventoRiesgoId del dato (el que cita la confirmación), no el id del sobre.
    assert fila[0] == crudo["data"]["eventoRiesgoId"] != crudo["id"]
    assert fila[1:8] == (0.73, "medio", "pidio_pin", "activo", "quieto", "real", None)
    assert await marcado(base, crudo)


async def test_repetida_no_duplica_nada_ni_en_supabase_ni_en_la_tasa(base, datos, alta):
    crudo = evaluado(alta)
    await atender(base, datos, crudo)
    await atender(base, datos, crudo)  # el mismo sobre, reentregado
    # Otro sobre con la misma evaluación (el celular la reenvió).
    otra_vez = evaluado(alta, riesgo_id=crudo["data"]["eventoRiesgoId"])
    await atender(base, datos, otra_vez)
    assert len(await filas_riesgo(datos, alta)) == 1
    async with base.cursor() as cur:
        await cur.execute("select count(*) from adaptacion.evaluaciones where participante = %s",
                          (alta,))
        assert (await cur.fetchone())[0] == 1


async def test_si_la_pc_falla_despues_de_supabase_el_reintento_completa_sin_duplicar(
    base, datos, alta
):
    crudo = evaluado(alta)
    async with datos.transaction(), datos.cursor() as cur:
        await consumidor.a_supabase(cur, sb.leer(crudo), LOG)  # y aquí "se cae"
    assert not await marcado(base, crudo)
    await atender(base, datos, crudo)
    assert len(await filas_riesgo(datos, alta)) == 1
    assert await marcado(base, crudo)


async def test_puntaje_nulo_y_modo_sombra(base, datos, alta):
    await atender(base, datos, evaluado(alta, puntaje=None, nivel="alto", accion="permitio",
                                        modo="sombra"))
    [fila] = await filas_riesgo(datos, alta)
    assert (fila[1], fila[2], fila[3], fila[4]) == (None, "alto", "permitio", "sombra")


async def test_lo_que_la_tabla_rechaza_va_a_la_dlq_sin_marcar(base, datos, alta):
    # El contrato ya exige lo mismo que las reglas de la tabla, así que ningún
    # sobre válido las rompe hoy. Una regla de más en la base desechable hace de
    # una regla futura de la tabla que el contrato todavía no conoce.
    async with datos.cursor() as cur:
        await cur.execute("alter table public.eventos_riesgo add constraint prueba_rechaza"
                          " check (modelo_version <> 'rechazada') not valid")
    try:
        crudo = evaluado(alta)
        crudo["data"]["modeloVersion"] = "rechazada"
        with pytest.raises(Permanente, match="eventos_riesgo rechazó"):
            await atender(base, datos, crudo)
    finally:
        async with datos.cursor() as cur:
            await cur.execute("alter table public.eventos_riesgo drop constraint prueba_rechaza")
    assert await filas_riesgo(datos, alta) == []
    assert not await marcado(base, crudo)


async def test_un_puntaje_que_la_columna_no_puede_guardar_va_a_la_dlq(base, datos, alta):
    # El contrato pide number >= 0 sin máximo, y en Supabase un 1e400 del celular
    # pasa por jsonb como un entero de 401 cifras: no es pasajero, no se reintenta.
    crudo = evaluado(alta, puntaje=10**400)
    with pytest.raises(Permanente, match="puntaje no finito"):
        await atender(base, datos, crudo)
    assert await filas_riesgo(datos, alta) == []
    assert not await marcado(base, crudo)


async def test_un_puntaje_decimal_que_se_vuelve_infinito_va_a_la_dlq(base, datos, alta):
    # jsonb guarda el decimal exacto; al pasar a float sale inf, que la columna
    # sí aceptaría. Debe correr la misma suerte que el entero de 401 cifras.
    crudo = evaluado(alta)
    texto = json.dumps(crudo).replace('"puntaje": 0.73', '"puntaje": 1' + "0" * 400 + ".5")
    assert texto != json.dumps(crudo)
    with pytest.raises(Permanente, match="puntaje no finito"):
        await consumidor.procesar(base, datos, sb.leer(texto), LOG)
    assert await filas_riesgo(datos, alta) == []
    assert not await marcado(base, crudo)


@pytest.mark.parametrize("hora", ["0001-01-01T00:00:00Z", "9999-12-31T23:59:59-10:00"])
async def test_una_hora_sin_dia_en_lima_va_a_la_dlq_sin_tocar_supabase(base, datos, alta, hora):
    # Si Supabase la guardara y la PC no pudiera contarla, se reintentaría para siempre.
    crudo = evaluado(alta)
    crudo["time"] = hora
    with pytest.raises(Permanente, match="no tiene día"):
        await atender(base, datos, crudo)
    assert await filas_riesgo(datos, alta) == []
    assert not await marcado(base, crudo)


async def test_un_texto_que_la_base_no_guarda_va_a_la_dlq(base, datos, alta):
    # El contrato acepta un NUL en modeloVersion; Postgres no lo guarda en un texto.
    crudo = evaluado(alta, modeloVersion="v\x00")
    with pytest.raises(Permanente, match="eventos_riesgo rechazó"):
        await atender(base, datos, crudo)
    assert await filas_riesgo(datos, alta) == []
    assert not await marcado(base, crudo)


async def test_el_origen_se_guarda_tal_cual_en_eventos_riesgo(base, datos, alta):
    # De ahí sale el FRR de campo: un simulacro guardado como real lo contaminaría.
    for origen in ("real", "simulacro", "prueba"):
        await atender(base, datos, evaluado(alta, origen=origen))
    assert sorted(f[6] for f in await filas_riesgo(datos, alta)) == ["prueba", "real", "simulacro"]


async def test_la_hora_es_la_del_celular_y_no_la_de_llegada(base, datos, alta):
    crudo = evaluado(alta)
    llegada = (LUNES + timedelta(hours=10)).astimezone(UTC)
    crudo["recibidoen"] = llegada.isoformat().replace("+00:00", "Z")
    await atender(base, datos, crudo)
    async with datos.cursor() as cur:
        await cur.execute(
            "select ocurrido_en from public.eventos_riesgo where participante_id = %s", (alta,)
        )
        assert await cur.fetchall() == [(LUNES,)]


async def test_en_sombra_y_en_pausa_cuenta_lo_que_habria_pedido_el_pin(base, datos, alta):
    # El launcher dejó pasar, pero el nivel medio habría pedido el PIN: la tasa
    # mide al modelo, no lo que hizo el launcher en ese modo.
    for modo in ("sombra", "pausado"):
        await atender(base, datos, evaluado(alta, modo=modo, nivel="medio", accion="permitio"))
    async with base.cursor() as cur:
        await cur.execute(
            "select con_pin from adaptacion.evaluaciones where participante = %s", (alta,)
        )
        assert await cur.fetchall() == [(True,), (True,)]


async def test_fui_yo_responde_la_evaluacion_y_la_primera_respuesta_manda(base, datos, alta):
    ev = evaluado(alta)
    rid = ev["data"]["eventoRiesgoId"]
    await atender(base, datos, ev)
    await atender(base, datos, confirmado(alta, rid, fui_yo=True))
    await atender(base, datos, confirmado(alta, rid, fui_yo=False,
                                          momento=LUNES + timedelta(minutes=5)))
    [fila] = await filas_riesgo(datos, alta)
    assert fila[7] is True
    assert fila[8] == LUNES + timedelta(seconds=20)


async def test_no_fui_yo_tambien_se_registra(base, datos, alta):
    ev = evaluado(alta)
    await atender(base, datos, ev)
    await atender(base, datos, confirmado(alta, ev["data"]["eventoRiesgoId"], fui_yo=False))
    assert (await filas_riesgo(datos, alta))[0][7] is False


async def pendientes(base, participante) -> list[tuple]:
    async with base.cursor() as cur:
        await cur.execute(
            "select evento_riesgo_id::text, fui_yo from adaptacion.respuestas_pendientes"
            " where participante = %s",
            (participante,),
        )
        return await cur.fetchall()


async def test_una_respuesta_que_llega_antes_que_su_evaluacion_se_aplica_al_llegar(
    base, datos, alta
):
    # Lo que pasa cuando la evaluación falla una vez por un error pasajero: el
    # bus la devuelve a la cola DETRÁS de su confirmación.
    ev = evaluado(alta)
    rid = ev["data"]["eventoRiesgoId"]
    primera = confirmado(alta, rid, fui_yo=True)
    await atender(base, datos, primera)
    await atender(base, datos, confirmado(alta, rid, fui_yo=False,
                                          momento=LUNES + timedelta(minutes=5)))
    assert await marcado(base, primera)
    assert await pendientes(base, alta) == [(rid, True)]  # la primera manda
    await atender(base, datos, ev)
    [fila] = await filas_riesgo(datos, alta)
    assert (fila[7], fila[8]) == (True, LUNES + timedelta(seconds=20))
    assert await pendientes(base, alta) == []


async def test_nadie_responde_por_la_evaluacion_de_otro(base, datos, alta):
    otro = str(uuid.uuid4())
    async with datos.cursor() as cur:
        await cur.execute("insert into auth.users (id, aud, role)"
                          " values (%s, 'authenticated', 'authenticated')", (otro,))
    ajena = evaluado(otro)
    await atender(base, datos, ajena)
    await atender(base, datos, confirmado(alta, ajena["data"]["eventoRiesgoId"]))
    assert (await filas_riesgo(datos, otro))[0][7] is None
    # Queda como pendiente de alta, que nunca tendrá esa evaluación: no se aplica.
    await atender(base, datos, evaluado(otro, riesgo_id=ajena["data"]["eventoRiesgoId"]))
    assert (await filas_riesgo(datos, otro))[0][7] is None


async def test_una_respuesta_anterior_a_la_evaluacion_se_descarta(base, datos, alta):
    ev = evaluado(alta)
    await atender(base, datos, ev)
    crudo = confirmado(alta, ev["data"]["eventoRiesgoId"], momento=LUNES - timedelta(minutes=1))
    await atender(base, datos, crudo)
    assert (await filas_riesgo(datos, alta))[0][7] is None
    assert await pendientes(base, alta) == []
    assert await marcado(base, crudo)


async def test_despues_del_retiro_no_revive_nada(base, datos, alta):
    ev = evaluado(alta)
    await atender(base, datos, ev)
    await retirar(datos, alta)
    tarde = evaluado(alta)
    await atender(base, datos, tarde)
    await atender(base, datos, confirmado(alta, ev["data"]["eventoRiesgoId"]))
    assert await filas_riesgo(datos, alta) == []
    assert await marcado(base, tarde)


def retiro(participante) -> dict:
    crudo = sobre("participante.retirado.v1", {"retiradoEn": "2026-11-17T15:00:00Z"},
                  participante)
    crudo["source"] = "/contextapp/supabase"
    return crudo


async def retirar(datos, participante) -> None:
    """Lo que deja la coreografía del retiro en Supabase."""
    async with datos.cursor() as cur:
        await cur.execute("update public.participantes set retirado_en = now() where id = %s",
                          (participante,))
        await cur.execute("delete from public.eventos_riesgo where participante_id = %s",
                          (participante,))


async def test_el_retiro_borra_lo_de_la_pc_y_sus_marcas(base, datos, alta):
    ev = evaluado(alta)
    await atender(base, datos, ev)
    await atender(base, datos, confirmado(alta, str(uuid.uuid4())))  # queda pendiente
    await retirar(datos, alta)
    await atender(base, datos, retiro(alta))
    assert await tasas(base, alta) == []
    assert await pendientes(base, alta) == []
    assert not await marcado(base, ev)


async def test_una_evaluacion_que_llega_despues_del_retiro_no_deja_nada_en_la_pc(
    base, datos, alta
):
    await atender(base, datos, evaluado(alta))
    await retirar(datos, alta)
    await atender(base, datos, retiro(alta))
    tarde = evaluado(alta)
    await atender(base, datos, tarde)
    await atender(base, datos, confirmado(alta, str(uuid.uuid4())))
    async with base.cursor() as cur:
        await cur.execute("select count(*) from adaptacion.evaluaciones where participante = %s",
                          (alta,))
        assert (await cur.fetchone())[0] == 0
    assert await pendientes(base, alta) == []
    assert await filas_riesgo(datos, alta) == []


async def test_la_tasa_de_pin_por_dia_en_hora_de_lima_solo_con_uso_real(base, datos, alta):
    # 23:30 del lunes en Lima ya es martes en UTC: cuenta para el lunes.
    noche = LUNES.replace(hour=23, minute=30)
    for i, nivel in enumerate(["medio", "bajo", "bajo", "bajo", "bajo"]):
        accion = {"bajo": "permitio", "medio": "pidio_pin"}[nivel]
        await atender(base, datos, evaluado(alta, nivel=nivel, accion=accion,
                                            momento=noche + timedelta(seconds=i)))
    # Ni un simulacro ni una prueba hablan de los hábitos del dueño.
    for origen in ("simulacro", "prueba"):
        await atender(base, datos, evaluado(alta, origen=origen, momento=noche))
    assert await tasas(base, alta) == [pytest.approx(0.2)]
    assert len(await filas_riesgo(datos, alta)) == 7
    async with base.cursor() as cur:
        await cur.execute(
            "select distinct dia from adaptacion.evaluaciones where participante = %s", (alta,)
        )
        assert await cur.fetchall() == [(noche.date(),)]


async def test_con_menos_de_5_evaluaciones_el_dia_no_se_juzga(base, datos, alta):
    for i in range(4):
        await atender(base, datos, evaluado(alta, momento=LUNES + timedelta(minutes=i)))
    assert await tasas(base, alta) == [None]


async def test_un_tipo_desconocido_va_a_la_dlq(base, datos, alta):
    crudo = sobre("ubicacion.muestreada.v1",
                  {"latitud": -12.05, "longitud": -77.04, "fuente": "gps"}, alta)
    with pytest.raises(Permanente, match="no sabe"):
        await atender(base, datos, crudo)


async def test_un_consentimiento_solo_se_marca(base, datos, alta):
    crudo = sobre("consentimiento.cambiado.v1", {"tipo": "ubicacion", "vigente": False}, alta)
    crudo["source"] = "/contextapp/supabase"
    await atender(base, datos, crudo)
    assert await marcado(base, crudo)
    assert await filas_riesgo(datos, alta) == []


async def test_el_dia_se_cuenta_en_lima_aunque_la_hora_venga_en_utc(base, datos, alta):
    crudo = evaluado(alta)
    crudo["time"] = "2026-11-17T04:30:00Z"  # 23:30 del 16/11 en Lima
    await atender(base, datos, crudo)
    async with base.cursor() as cur:
        await cur.execute("select dia::text from adaptacion.evaluaciones where participante = %s",
                          (alta,))
        assert await cur.fetchall() == [("2026-11-16",)]


async def test_ocultar_tambien_cuenta_como_pin(base, datos, alta):
    await atender(base, datos, evaluado(alta, nivel="alto", accion="oculto"))
    for i in range(4):
        await atender(base, datos, evaluado(alta, nivel="bajo", accion="permitio",
                                            momento=LUNES + timedelta(minutes=i + 1)))
    assert await tasas(base, alta) == [pytest.approx(0.2)]


async def test_las_tasas_van_del_dia_mas_viejo_al_mas_nuevo(base, datos, alta):
    for dia in range(4):
        for i in range(5):
            con_pin = dia < 3 and i < 2  # 40 % tres días; el cuarto, 0 %
            await atender(base, datos, evaluado(
                alta, nivel="medio" if con_pin else "bajo",
                accion="pidio_pin" if con_pin else "permitio",
                momento=LUNES + timedelta(days=dia, minutes=i)))
    assert await tasas(base, alta) == [pytest.approx(x) for x in (0.4, 0.4, 0.4, 0.0)]
