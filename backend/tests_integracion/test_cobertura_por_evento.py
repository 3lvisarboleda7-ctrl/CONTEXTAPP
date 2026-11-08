"""El recálculo de la cobertura por hora del evento (S14), contra la base de la PC."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from calidad_svc import cobertura, recalcular
from conftest import SIN_ENTORNO
from contextapp_comun import idempotencia
from ingesta_svc import almacen_local

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]
LIMA = timezone(timedelta(hours=-5))


def lima(mes, dia, hora, minuto=0):
    return datetime(2026, mes, dia, hora, minuto, tzinfo=LIMA)


async def _evento(cur, p, tipo, ocurrido, recibido, origen="real"):
    sobre = {"time": ocurrido.isoformat(), "origen": origen}
    await cur.execute(
        "insert into ingesta.eventos (id, participante_id, tipo, sobre, recibido_en)"
        " values (%s, %s, %s, %s, %s)",
        (str(uuid.uuid4()), p, f"pe.uni.contextapp.{tipo}.v1", json.dumps(sobre), recibido))


async def _ventanas(cur, p, dia):
    await cur.execute(
        "select ventana from calidad.ventanas_vistas where participante = %s and dia = %s"
        " order by ventana", (p, dia))
    return [f[0] for f in await cur.fetchall()]


async def test_reconstruye_por_hora_del_evento_sin_tocar_lo_demas():
    p, otro = str(uuid.uuid4()), str(uuid.uuid4())
    dia = lima(11, 10, 0).date()
    async with await psycopg.AsyncConnection.connect(
        os.environ["SERVICIOS_DB_URL"], autocommit=True
    ) as con:
        async with con.cursor() as cur:
            await idempotencia.preparar(cur, "ingesta")
            await almacen_local.preparar(cur)
            await cobertura.preparar(cur)
            noche = lima(11, 10, 20)  # el celular mandó todo junto a las 20:00
            await _evento(cur, p, "uso.registrado", lima(11, 10, 8), noche)
            await _evento(cur, p, "celular.muestreado", lima(11, 10, 8, 20), noche)
            await _evento(cur, p, "uso.registrado", lima(11, 10, 9), noche, origen="prueba")
            await _evento(cur, p, "ubicacion.muestreada", lima(11, 10, 10), noche)
            # Once días de atraso: más que el tope, cuenta por la recepción (20:00).
            await _evento(cur, p, "uso.registrado", lima(10, 30, 7), noche)
            # Lo que dejó el conteo viejo, por recepción: la ventana de las 20:00.
            for q in (p, otro):
                await cobertura.registrar(cur, q, noche)
            # Un día anterior a la copia cruda: no se toca.
            await cobertura.registrar(cur, p, lima(11, 1, 12))

        sin_aplicar = await recalcular.recalcular(con, aplicar=False, participantes=[p])
        async with con.cursor() as cur:
            assert await _ventanas(cur, p, dia) == [80], "sin --aplicar no cambia nada"
        assert sin_aplicar[0]["ventanas"] == 3

        for _ in range(2):  # repetirlo da lo mismo
            await recalcular.recalcular(con, aplicar=True, participantes=[p])
            async with con.cursor() as cur:
                assert await _ventanas(cur, p, dia) == [32, 33, 80], (
                    "08:00 y 08:20 por la hora del evento; el atrasado, por la recepción;"
                    " ni la prueba ni la ubicación")
                await cur.execute(
                    "select ventanas, eventos from calidad.cobertura_diaria"
                    " where participante = %s and dia = %s", (p, dia))
                assert await cur.fetchone() == (3, 3)
                assert await _ventanas(cur, p, lima(11, 1, 0).date()) == [48], (
                    "antes del 02/11 no hay copia cruda: ese día se conserva")
                assert await _ventanas(cur, otro, dia) == [80], "el filtro no toca a otros"
