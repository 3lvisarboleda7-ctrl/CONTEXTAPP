"""Consume `ingesta.q` y reparte cada evento entre la PC y Supabase.

Desde la versión 2.2 del plan (§8.5), el histórico (`usos`, `sesiones`,
`movimiento` y la copia de cada sobre) vive en el Postgres de la PC, y en
Supabase quedan `ubicaciones` y `simulacros`. Ver `normalizador.py` y
`almacen_local.py`.

Además, una vez por hora barre el outbox de Supabase (`barrido.py`): borra lo
que ya está a salvo en la PC y tiene más de 3 días.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import signal

import psycopg
from contextapp_comun import Sobre, bucle, bus, idempotencia, salud
from contextapp_comun import observabilidad as obs
from prometheus_client import Histogram

from . import almacen_local, barrido
from .normalizador import A_SUPABASE, ESQUEMA, a_la_pc, a_supabase, comprobar

SERVICIO = "ingesta"
COLA = "ingesta.q"
BARRIDO_CADA_S = 3600

# Cuánto pesa cada base en el tiempo de un evento. La ingesta va de a uno, así
# que su tope por minuto es 60 / (supabase + pc): con esto se ve cuál frena.
PASO = Histogram(
    "contextapp_ingesta_paso_segundos",
    "Cuánto tarda cada parte de procesar un evento en la ingesta.",
    ["paso"],
)


def url_servicios() -> str:
    if url := os.getenv("SERVICIOS_DB_URL"):
        return url
    raise RuntimeError("Falta SERVICIOS_DB_URL. Copiar infra/.env.example a infra/.env.")


def url_supabase() -> str:
    if url := os.getenv("SUPABASE_DB_URL"):
        return url
    raise RuntimeError("Falta SUPABASE_DB_URL.")


async def _conectar_local() -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(url_servicios(), autocommit=True)


async def _conectar_datos() -> psycopg.AsyncConnection:
    """_procesar abre transacciones, así que necesita autocommit apagado."""
    return await psycopg.AsyncConnection.connect(url_supabase(), autocommit=False)


async def correr(parar: asyncio.Event | None = None) -> None:
    log = obs.configurar_log(SERVICIO)
    parar = parar or asyncio.Event()

    con_local = await _conectar_local()
    con_datos = await _conectar_datos()

    async with con_local.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await almacen_local.preparar(cur)
    log.info("esquema %s listo", ESQUEMA)

    async def manejar(s: Sobre) -> None:
        # Una conexión cortada no se recupera sola, y el error no tumba el
        # servicio: solo devuelve el evento a la cola. Sin reabrirla aquí se
        # reintenta para siempre (pasó el 03/11, con el contenedor en healthy).
        nonlocal con_local, con_datos
        if con_local.closed:
            log.warning("se cortó la conexión a la PC: reconectando")
            con_local = await _conectar_local()
        if con_datos.closed:
            log.warning("se cortó la conexión a Supabase: reconectando")
            con_datos = await _conectar_datos()
        await _procesar(con_local, con_datos, s, log)

    tarea_barrido = asyncio.create_task(_barrer_cada_hora(parar, log), name="barrido")
    try:
        await bus.consumir(SERVICIO, COLA, manejar, parar=parar)
    finally:
        tarea_barrido.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await tarea_barrido
        await con_local.close()
        await con_datos.close()


async def _procesar(
    con_local: psycopg.AsyncConnection,
    con_datos: psycopg.AsyncConnection,
    s: Sobre,
    log: logging.Logger,
) -> None:
    """Supabase primero; después la PC, con la marca en su misma transacción.

    La marca vive en la PC, así que va en la MISMA transacción que la copia del
    sobre y las tablas de la PC: o quedan las dos cosas o ninguna. Lo de
    Supabase va antes y aparte. Si el proceso muere entre las dos, el evento se
    reentrega, los `on conflict do nothing` de Supabase no duplican nada y la
    PC lo guarda en el segundo intento. Al revés —la PC primero— una caída
    dejaría el evento marcado sin su parte de Supabase, y el reintento lo
    ignoraría por repetido.
    """
    comprobar(s)

    async with con_local.cursor() as cur:
        if await idempotencia.ya_procesado(cur, ESQUEMA, s.id):
            obs.EVENTOS_REPETIDOS.labels(SERVICIO, s.routing_key).inc()
            return

    # Solo si el tipo escribe algo allá: una transacción vacía en Supabase
    # cuesta ~200 ms y no cambia nada (ver A_SUPABASE).
    if s.routing_key in A_SUPABASE:
        with PASO.labels("supabase").time():
            async with con_datos.transaction(), con_datos.cursor() as cur:
                await a_supabase(cur, s, log)

    with PASO.labels("pc").time():
        async with con_local.transaction(), con_local.cursor() as cur:
            await a_la_pc(cur, s, log)
            if s.routing_key == "participante.retirado":
                n = await idempotencia.olvidar_participante(cur, ESQUEMA, s.participante)
                log.info("olvidadas %d marca(s) de idempotencia", n)
            await idempotencia.marcar(cur, ESQUEMA, s.id, s.participante, s.tipo)


async def _barrer_cada_hora(parar: asyncio.Event, log: logging.Logger) -> None:
    """Conexiones propias: las del consumidor no se pueden usar a la vez."""
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(parar.wait(), timeout=60)  # deja arrancar primero
    while not parar.is_set():
        try:
            async with (
                await psycopg.AsyncConnection.connect(url_servicios(), autocommit=True) as local,
                await psycopg.AsyncConnection.connect(url_supabase(), autocommit=True) as datos,
            ):
                await barrido.barrer(local, datos, log)
        except Exception as e:  # noqa: BLE001 - un barrido fallido no tumba la ingesta
            log.warning("el barrido del outbox falló, se reintenta en una hora: %s", e)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(parar.wait(), timeout=BARRIDO_CADA_S)


async def main() -> None:
    parar = asyncio.Event()
    b = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            b.add_signal_handler(sig, parar.set)

    async def sonda() -> tuple[bool, str]:
        return True, "vivo"

    await salud.correr_con_salud(SERVICIO, correr(parar), sonda, defecto=9102)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        bucle.ejecutar(main())
