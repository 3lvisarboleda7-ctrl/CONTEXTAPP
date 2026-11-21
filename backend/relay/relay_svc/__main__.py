"""Punto de entrada: python -m relay_svc.

Dos tareas en un proceso, y si una muere se detienen las dos (como en el lanzador):

- Ida: barre el outbox al arrancar, cada vez que llega un NOTIFY y cada minuto.
  El barrido es lo que garantiza la entrega; el NOTIFY solo baja la latencia.
- Vuelta: consume `relay.salida.q` y deja los resultados en Supabase.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal

import psycopg
from contextapp_comun import Publicador, Sobre, bucle, bus, salud
from contextapp_comun import observabilidad as obs

from . import outbox
from .ida import actualizar_metricas, publicar_pendientes
from .vuelta import aplicar_resultado

SERVICIO = "relay"
COLA_VUELTA = "relay.salida.q"
BARRIDO_S = 60


async def _esperar(despertar: asyncio.Event, parar: asyncio.Event, segundos: float) -> None:
    tareas = [asyncio.create_task(despertar.wait()), asyncio.create_task(parar.wait())]
    _, pendientes = await asyncio.wait(
        tareas, timeout=segundos, return_when=asyncio.FIRST_COMPLETED
    )
    for t in pendientes:
        t.cancel()


async def _ida(parar: asyncio.Event, log: logging.Logger) -> None:
    # LISTEN ocupa su conexión esperando notificaciones: el barrido va por otra.
    con_escucha = await outbox.conectar()
    con = await outbox.conectar()
    despertar = asyncio.Event()

    async def escuchar() -> None:
        async for _ in outbox.escuchar(con_escucha):
            despertar.set()

    escucha = asyncio.create_task(escuchar(), name="listen")
    try:
        async with bus.conectar(f"{SERVICIO}-ida") as conexion:
            # Con confirmaciones del broker (el valor por defecto de aio_pika):
            # publicar() vuelve cuando RabbitMQ guardó el mensaje, y recién
            # entonces se marca la fila.
            publicador = Publicador(await conexion.channel())
            await publicador.preparar()
            obs.RELAY_CONECTADO.set(1)
            log.info("barriendo el outbox cada %d s y escuchando NOTIFY", BARRIDO_S)
            while not parar.is_set():
                despertar.clear()
                await publicar_pendientes(con, publicador, log)
                n, seg = await actualizar_metricas(con)
                if n:
                    log.warning("%d evento(s) siguen pendientes; el más viejo tiene %.0f s", n, seg)
                await _esperar(despertar, parar, BARRIDO_S)
                if escucha.done():
                    raise RuntimeError("se cortó el LISTEN del outbox") from escucha.exception()
    finally:
        obs.RELAY_CONECTADO.set(0)
        escucha.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await escucha
        await con_escucha.close()
        await con.close()


async def _vuelta(parar: asyncio.Event, log: logging.Logger) -> None:
    con = await psycopg.AsyncConnection.connect(outbox.url_supabase(), autocommit=True)

    async def manejar(s: Sobre) -> None:
        await aplicar_resultado(con, s, log)

    try:
        await bus.consumir(SERVICIO, COLA_VUELTA, manejar, parar=parar)
    finally:
        await con.close()


async def correr(parar: asyncio.Event | None = None) -> None:
    log = obs.configurar_log(SERVICIO)
    parar = parar or asyncio.Event()
    tareas = [
        asyncio.create_task(_ida(parar, log), name="ida"),
        asyncio.create_task(_vuelta(parar, log), name="vuelta"),
    ]
    hechas, pendientes = await asyncio.wait(tareas, return_when=asyncio.FIRST_COMPLETED)
    parar.set()
    for t in pendientes:
        t.cancel()
    await asyncio.gather(*pendientes, return_exceptions=True)
    for t in hechas:
        # Una tarea cancelada sin que nadie lo pidiera (aquí nadie cancela la
        # ida ni la vuelta) es una caída: t.exception() relanzaría el
        # CancelledError, el proceso moriría sin decir cuál y el log lo haría
        # pasar por un apagado normal.
        if t.cancelled():
            log.error("%s murió: terminó cancelada sin que se pidiera parar", t.get_name())
            raise RuntimeError(f"{t.get_name()} terminó cancelada")
        if (e := t.exception()) is not None:
            log.error("%s murió: %s: %s", t.get_name(), type(e).__name__, e)
            raise e


async def main() -> None:
    parar = asyncio.Event()
    b = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            b.add_signal_handler(sig, parar.set)

    async def sonda() -> tuple[bool, str]:
        return True, "vivo"

    await salud.correr_con_salud(SERVICIO, correr(parar), sonda, defecto=9101)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        bucle.ejecutar(main())
