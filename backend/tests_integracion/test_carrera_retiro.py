"""Un envío simultáneo al retiro no sobrevive (0020, punto 6 de #90).

La carrera solo existe con dos sesiones, así que cada prueba abre dos conexiones
y deja una transacción a medias mientras la otra avanza. Sin el bloqueo de 0020,
las dos pruebas fallan: el evento queda en el outbox de alguien que se retiró.
"""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from datetime import UTC, datetime

import psycopg
import pytest
from conftest import SIN_ENTORNO

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]

# Lo bastante largo para no depender de la velocidad de la máquina, y lo bastante
# corto para que una prueba trabada falle en vez de colgar el CI.
ESPERA_MAXIMA_S = 10


def _evento(p: str) -> dict:
    """Un sobre como el que manda la app (sin `recibidoen`, que lo pone Supabase)."""
    eid = str(uuid.uuid4())
    return {
        "specversion": "1.0",
        "id": eid,
        "source": "/contextapp/mobile",
        "type": "pe.uni.contextapp.uso.registrado.v1",
        "time": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "datacontenttype": "application/json",
        "dataschema": "contracts/eventos/uso.registrado.v1.json",
        "correlationid": str(uuid.uuid4()),
        "origen": "real",
        "data": {},
    }


async def _conectar() -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(os.environ["SUPABASE_DB_URL"])


async def _como(cur, p: str) -> None:
    """La sesión de la app: rol authenticated con el uid del participante."""
    await cur.execute("select set_config('request.jwt.claim.sub', %s, true)", (p,))
    await cur.execute(
        "select set_config('request.jwt.claims', %s, true)",
        (json.dumps({"sub": p, "role": "authenticated"}),),
    )
    await cur.execute("select set_config('role', 'authenticated', true)")


async def _publicar(cur, p: str) -> None:
    await _como(cur, p)
    await cur.execute("select public.fn_publicar_evento(%s::jsonb)", (json.dumps(_evento(p)),))


async def _retirar(cur, p: str) -> None:
    await _como(cur, p)
    await cur.execute("select public.fn_retirar_participante()")


async def _ya_recolectando(p: str) -> None:
    """Un primer envío confirmado, como alguien a mitad de su recolección.

    Sin esto, el envío de la prueba sería el primero real, y el UPDATE con que
    0019 fija el día 1 bloquearía la fila por casualidad y taparía la carrera.
    Con el bloqueo de 0020 quitado, la carrera 1 pasaba igual por ese motivo.
    """
    con = await _conectar()
    try:
        async with con.cursor() as cur:
            await _publicar(cur, p)
        await con.commit()
    finally:
        await con.close()


async def _esta_esperando_un_bloqueo(datos, pid: int) -> bool:
    async with datos.cursor() as cur:
        await cur.execute(
            "select wait_event_type = 'Lock' from pg_stat_activity where pid = %s", (pid,)
        )
        fila = await cur.fetchone()
    return bool(fila and fila[0])


async def _esperar_bloqueo_o_fin(datos, pid: int, tarea: asyncio.Task) -> bool:
    """True si la otra sesión quedó esperando un bloqueo; False si terminó sin esperar."""
    for _ in range(ESPERA_MAXIMA_S * 20):
        if tarea.done():
            return False
        if await _esta_esperando_un_bloqueo(datos, pid):
            return True
        await asyncio.sleep(0.05)
    raise AssertionError("la otra sesión ni terminó ni quedó esperando un bloqueo")


async def _eventos_de_la_app(datos, p: str) -> int:
    async with datos.cursor() as cur:
        await cur.execute(
            "select count(*) from public.eventos_entrada"
            " where participante_id = %s and sobre ->> 'source' = '/contextapp/mobile'",
            (p,),
        )
        return (await cur.fetchone())[0]


async def test_un_envio_sin_confirmar_no_sobrevive_al_retiro(datos, alta):
    """Carrera 1: el envío pasó la comprobación y el retiro llega antes de que confirme."""
    p = alta
    await _ya_recolectando(p)
    envio, retiro = await _conectar(), await _conectar()
    try:
        async with envio.cursor() as cur:
            await _publicar(cur, p)  # transacción abierta, sin confirmar

        async def retirarse():
            async with retiro.cursor() as cur:
                await _retirar(cur, p)
            await retiro.commit()

        tarea = asyncio.create_task(retirarse())
        espero = await _esperar_bloqueo_o_fin(datos, retiro.info.backend_pid, tarea)
        await envio.commit()
        await asyncio.wait_for(tarea, ESPERA_MAXIMA_S)

        assert espero, "el retiro no esperó al envío en curso"
        assert await _eventos_de_la_app(datos, p) == 0, "el evento sobrevivió al retiro"
    finally:
        await envio.close()
        await retiro.close()


async def test_un_envio_durante_el_retiro_se_rechaza(datos, alta):
    """Carrera 2: el retiro marcó `retirado_en` y el envío llega antes de que confirme."""
    p = alta
    await _ya_recolectando(p)
    envio, retiro = await _conectar(), await _conectar()
    try:
        async with retiro.cursor() as cur:
            await _retirar(cur, p)  # transacción abierta, sin confirmar

        async def publicar():
            async with envio.cursor() as cur:
                await _publicar(cur, p)
            await envio.commit()

        tarea = asyncio.create_task(publicar())
        espero = await _esperar_bloqueo_o_fin(datos, envio.info.backend_pid, tarea)
        await retiro.commit()

        with pytest.raises(psycopg.errors.RaiseException) as error:
            await asyncio.wait_for(tarea, ESPERA_MAXIMA_S)
        assert error.value.diag.message_hint == "participante_retirado"
        assert espero, "el envío no esperó al retiro en curso"
        assert await _eventos_de_la_app(datos, p) == 0
    finally:
        await envio.close()
        await retiro.close()


async def test_dos_envios_del_mismo_participante_pasan_uno_tras_otro(datos, alta):
    """Sin retiro, el bloqueo solo pone en fila los envíos: los dos entran, sin error."""
    p = alta
    primero, segundo = await _conectar(), await _conectar()
    try:
        async with primero.cursor() as cur:
            await _publicar(cur, p)  # el primer evento real: 0019 fija el día 1

        async def publicar_segundo():
            async with segundo.cursor() as cur:
                await _publicar(cur, p)
            await segundo.commit()

        tarea = asyncio.create_task(publicar_segundo())
        await _esperar_bloqueo_o_fin(datos, segundo.info.backend_pid, tarea)
        await primero.commit()
        await asyncio.wait_for(tarea, ESPERA_MAXIMA_S)

        assert await _eventos_de_la_app(datos, p) == 2
    finally:
        await primero.close()
        await segundo.close()
