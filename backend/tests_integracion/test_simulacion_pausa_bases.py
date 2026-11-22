"""La simulación de la decisión L lee de las bases solo los días completos y reales."""

from __future__ import annotations

import os
import uuid
from datetime import date, datetime, time, timedelta

import psycopg
import pytest
from adaptacion_svc import simulacion_pausa as sim
from conftest import LIMA, SIN_ENTORNO
from contextapp_comun import idempotencia
from ingesta_svc import almacen_local

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]

HOY = date(2026, 11, 14)


def en_lima(dia: date, hora: int, minuto: int = 0) -> datetime:
    return datetime.combine(dia, time(hora, minuto), tzinfo=LIMA)


async def aperturas(servicios, p, dia, n, *, origen="real", critica=True, hora=10):
    async with servicios.cursor() as cur:
        for i in range(n):
            await cur.execute(
                "insert into ingesta.usos (participante_id, evento_id, sesion_id, paquete_hash,"
                " categoria, es_critica, abierta_en, duracion_s, posicion_en_sesion,"
                " segundos_desde_desbloqueo, origen)"
                " values (%s, %s, %s, 'h', 'social', %s, %s, 5, 1, 0, %s)",
                (p, str(uuid.uuid4()), str(uuid.uuid4()), critica,
                 en_lima(dia, hora) + timedelta(seconds=i), origen))


async def test_cuenta_solo_los_dias_completos_y_reales(datos, servicios, alta, monkeypatch):
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, "ingesta")  # crea el esquema
        await almacen_local.preparar(cur)
    # El primer envío, a las 23:30 del 10 en Lima (el 11 en UTC): el día 1 es el 10.
    async with datos.cursor() as cur:
        await cur.execute("update public.participantes set inicio_recoleccion = %s where id = %s",
                          (en_lima(date(2026, 11, 10), 23, 30), alta))
    await aperturas(servicios, alta, date(2026, 11, 9), 20)  # antes del primer envío
    await aperturas(servicios, alta, date(2026, 11, 10), 3)  # el día 1
    await aperturas(servicios, alta, date(2026, 11, 11), 10)
    await aperturas(servicios, alta, date(2026, 11, 11), 4, critica=False)  # no suman
    await aperturas(servicios, alta, date(2026, 11, 12), 10, hora=23)  # 04:xx UTC del 13
    await aperturas(servicios, alta, date(2026, 11, 12), 7, origen="prueba")
    await aperturas(servicios, alta, date(2026, 11, 12), 5, origen="simulacro")
    await aperturas(servicios, alta, date(2026, 11, 13), 2, critica=False)  # día con 0
    await aperturas(servicios, alta, HOY, 6)  # hoy, a medias

    with psycopg.connect(os.environ["SUPABASE_DB_URL"]) as con:
        inicios = sim.leer_inicios(con)
    with psycopg.connect(os.environ["SERVICIOS_DB_URL"]) as con:
        suyas = [a for a in sim.leer_aperturas(con) if a[0] == alta]
    assert inicios[alta] == date(2026, 11, 10)
    assert suyas == [  # en orden: la misma semilla da las mismas cifras
        (alta, date(2026, 11, 9), 20), (alta, date(2026, 11, 10), 3),
        (alta, date(2026, 11, 11), 10), (alta, date(2026, 11, 12), 10),
        (alta, date(2026, 11, 13), 0), (alta, HOY, 6)]
    assert sim.dias_completos(suyas, inicios, HOY) == [10, 10, 0]

    # Las dos bases juntas, solo con lo suyo (la base puede tener lo de otras
    # corridas): hoy, a medias, entra recién mañana.
    leer = sim.leer_aperturas
    monkeypatch.setattr(sim, "leer_aperturas", lambda con: [a for a in leer(con) if a[0] == alta])
    assert sim.conteos_de_las_bases(HOY) == [10, 10, 0]
    assert sim.conteos_de_las_bases(HOY + timedelta(days=1)) == [10, 10, 0, 6]


async def test_sin_retirados_ni_quien_no_empezo(datos, alta, participante):
    otro = str(uuid.uuid4())
    async with datos.cursor() as cur:
        await cur.execute(
            "insert into auth.users (id, aud, role) values (%s, 'authenticated', 'authenticated')",
            (otro,))
        await cur.execute(
            "update public.participantes set inicio_recoleccion = now(), retirado_en = now()"
            " where id = %s", (otro,))
    with psycopg.connect(os.environ["SUPABASE_DB_URL"]) as con:
        inicios = sim.leer_inicios(con)
    assert otro not in inicios
    assert alta not in inicios  # sin primer envío todavía
