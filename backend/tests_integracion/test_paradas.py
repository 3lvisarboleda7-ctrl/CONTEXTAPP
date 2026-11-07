"""El servicio de paradas contra Postgres y RabbitMQ de verdad."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

import pytest
from conftest import LIMA, SIN_ENTORNO, sobre
from contextapp_comun import Publicador, bus, idempotencia
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb
from paradas_svc import almacen, consumidor

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]

LOG = obs.configurar_log("prueba")
LUNES_22 = datetime(2026, 11, 2, 22, 0, tzinfo=LIMA)
CASA = {"latitud": -12.05, "longitud": -77.04, "fuente": "gps"}


@pytest.fixture
async def base(servicios):
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, almacen.ESQUEMA)
        await almacen.preparar(cur)
    return servicios


def muestras(participante: str, desde: datetime, n: int = 5, *, origen: str = "real") -> list[dict]:
    return [
        sobre(
            "ubicacion.muestreada.v1",
            CASA,
            participante,
            origen=origen,
            momento=desde + timedelta(minutes=15 * i),
        )
        for i in range(n)
    ]


def revocacion(participante: str, tipo: str) -> dict:
    crudo = sobre("consentimiento.cambiado.v1", {"tipo": tipo, "vigente": False}, participante)
    crudo["source"] = "/contextapp/supabase"
    return crudo


async def atender(con, crudo: dict) -> None:
    async with con.transaction(), con.cursor() as cur:
        await consumidor.procesar(cur, sb.leer(crudo), LOG)


async def contar(con, tabla: str, participante: str) -> int:
    columna = "participante" if tabla == "eventos_procesados" else "participante_id"
    async with con.cursor() as cur:
        await cur.execute(
            f"select count(*) from paradas.{tabla} where {columna} = %s", (participante,)
        )
        return (await cur.fetchone())[0]


async def test_las_muestras_de_dos_noches_forman_paradas_y_una_casa(base, participante):
    for desde in (LUNES_22, LUNES_22 + timedelta(days=1)):
        for crudo in muestras(participante, desde):
            await atender(base, crudo)

    async with base.cursor() as cur:
        await cur.execute(
            "select dia, duracion_s, n_puntos, lugar_id from paradas.paradas"
            " where participante_id = %s order by inicio",
            (participante,),
        )
        paradas = await cur.fetchall()
        await cur.execute(
            "select tipo, visitas, tiempo_s, latitud::float8 from paradas.lugares"
            " where participante_id = %s",
            (participante,),
        )
        lugares = await cur.fetchall()

    assert [p[1:] for p in paradas] == [(3600, 5, 0), (3600, 5, 0)]
    assert paradas[0][0].isoformat() == "2026-11-02"
    assert lugares == [("casa", 2, 7200, -12.05)]


async def test_el_dia_de_la_parada_es_el_de_lima_y_no_el_de_utc(base, participante):
    """Las 22:00 del lunes en Lima ya son martes en UTC."""
    for crudo in muestras(participante, LUNES_22):
        await atender(base, crudo)
    async with base.cursor() as cur:
        await cur.execute(
            "select dia::text from paradas.paradas where participante_id = %s", (participante,)
        )
        assert await cur.fetchall() == [("2026-11-02",)]


async def test_el_orden_de_llegada_y_los_repetidos_no_cambian_el_resultado(base, participante):
    filas = muestras(participante, LUNES_22)
    for crudo in [*reversed(filas), filas[2], filas[2]]:
        await atender(base, crudo)

    assert await contar(base, "puntos", participante) == 5
    async with base.cursor() as cur:
        await cur.execute(
            "select duracion_s, n_puntos from paradas.paradas where participante_id = %s",
            (participante,),
        )
        assert await cur.fetchall() == [(3600, 5)]


@pytest.mark.parametrize("origen", ["simulacro", "prueba"])
async def test_un_simulacro_o_una_prueba_no_son_lugares_del_dueno(base, participante, origen):
    for crudo in muestras(participante, LUNES_22, origen=origen):
        await atender(base, crudo)
    assert await contar(base, "puntos", participante) == 0
    assert await contar(base, "paradas", participante) == 0


async def test_una_muestra_con_mala_precision_no_se_guarda(base, participante):
    crudo = sobre(
        "ubicacion.muestreada.v1",
        {**CASA, "precisionM": 500},
        participante,
        momento=LUNES_22,
    )
    await atender(base, crudo)
    assert await contar(base, "puntos", participante) == 0


async def test_revocar_la_ubicacion_conserva_lo_ya_capturado(base, participante):
    """Decisión E (06/11): revocar corta desde esa fecha; borrar es solo al retirarse."""
    for crudo in muestras(participante, LUNES_22):
        await atender(base, crudo)
    antes = {t: await contar(base, t, participante) for t in ("puntos", "paradas", "lugares")}
    assert antes["puntos"] > 0 and antes["paradas"] == 1

    await atender(base, revocacion(participante, "movimiento"))
    await atender(base, revocacion(participante, "ubicacion"))

    for tabla, n in antes.items():
        assert await contar(base, tabla, participante) == n, f"cambió {tabla} al revocar"


async def test_retirarse_borra_todo_incluidas_las_marcas(base, participante):
    for desde in (LUNES_22, LUNES_22 + timedelta(days=1)):
        for crudo in muestras(participante, desde):
            await atender(base, crudo)
    assert await contar(base, "lugares", participante) == 1

    retiro = sobre("participante.retirado.v1", {"retiradoEn": "2026-11-05T19:42:11Z"}, participante)
    retiro["source"] = "/contextapp/supabase"
    await atender(base, retiro)

    for tabla in ("puntos", "paradas", "lugares", "eventos_procesados"):
        assert await contar(base, tabla, participante) == 0, f"quedaron filas en {tabla}"


async def test_reducir_precision_deja_tres_decimales(base, participante):
    desde = LUNES_22 + timedelta(days=30)
    for dia in (0, 1):
        for crudo in muestras(participante, desde + timedelta(days=dia)):
            crudo["data"] = {"latitud": -12.0567, "longitud": -77.0456, "fuente": "gps"}
            await atender(base, crudo)

    async with base.transaction(), base.cursor() as cur:
        await almacen.reducir_precision(cur)
        for tabla in ("puntos", "paradas", "lugares"):
            await cur.execute(
                f"select distinct latitud, longitud from paradas.{tabla}"
                " where participante_id = %s",
                (participante,),
            )
            filas = await cur.fetchall()
            assert [(float(a), float(b)) for a, b in filas] == [(-12.057, -77.046)], tabla


async def test_el_consumidor_lee_de_la_cola_y_se_recupera_si_se_corta_la_conexion(
    base, participante, monkeypatch
):
    monkeypatch.setattr(bus, "ESPERA_TRANSITORIO_S", 0.1)
    [antes, despues] = muestras(participante, LUNES_22, n=2)

    async def atendido(evento_id: str) -> bool:
        async with base.cursor() as cur:
            for _ in range(100):
                await cur.execute(
                    "select 1 from paradas.eventos_procesados where evento_id = %s", (evento_id,)
                )
                if await cur.fetchone():
                    return True
                await asyncio.sleep(0.2)
        return False

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        await (await canal.declare_queue(consumidor.COLA, passive=True)).purge()
        pub = Publicador(canal)
        await pub.preparar()

        parar = asyncio.Event()
        tarea = asyncio.create_task(consumidor.correr(parar))
        try:
            await pub.publicar(sb.leer(antes))
            assert await atendido(antes["id"]), "ni siquiera sin corte"

            async with base.cursor() as cur:
                await cur.execute(
                    "select count(pg_terminate_backend(pid)) from pg_stat_activity"
                    " where backend_type = 'client backend' and pid <> %s",
                    (base.info.backend_pid,),
                )
                assert (await cur.fetchone())[0] >= 1, "no se cortó la conexión"

            await pub.publicar(sb.leer(despues))
            assert await atendido(despues["id"]), "no se recuperó del corte"
        finally:
            parar.set()
            await asyncio.wait_for(tarea, 15)

    assert await contar(base, "paradas", participante) == 1
