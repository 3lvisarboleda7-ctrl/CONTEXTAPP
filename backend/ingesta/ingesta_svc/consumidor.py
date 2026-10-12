"""Consume `ingesta.q` y persiste cada evento en Supabase.

Escribe en Supabase y no en el Postgres local a propósito: `ml/extraccion.py`
saca el dataset de ahí, Supabase está siempre encendido y la minimización del
22/12 (`fn_reducir_precision_ubicaciones`) opera sobre esas tablas. El Postgres
local guarda solo el registro de idempotencia de este servicio.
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

from .normalizador import ESQUEMA, normalizar

SERVICIO = "ingesta"
COLA = "ingesta.q"


def url_servicios() -> str:
    if url := os.getenv("SERVICIOS_DB_URL"):
        return url
    raise RuntimeError("Falta SERVICIOS_DB_URL. Copiar infra/.env.example a infra/.env.")


def url_supabase() -> str:
    if url := os.getenv("SUPABASE_DB_URL"):
        return url
    raise RuntimeError("Falta SUPABASE_DB_URL.")


async def correr(parar: asyncio.Event | None = None) -> None:
    log = obs.configurar_log(SERVICIO)
    parar = parar or asyncio.Event()

    # Dos bases: el registro de idempotencia es local (de este servicio) y los
    # datos van a Supabase.
    con_local = await psycopg.AsyncConnection.connect(url_servicios(), autocommit=True)
    con_datos = await psycopg.AsyncConnection.connect(url_supabase(), autocommit=False)

    async with con_local.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
    log.info("esquema %s listo", ESQUEMA)

    async def manejar(s: Sobre) -> None:
        await _procesar(con_local, con_datos, s, log)

    try:
        await bus.consumir(SERVICIO, COLA, manejar, parar=parar)
    finally:
        await con_local.close()
        await con_datos.close()


async def _procesar(
    con_local: psycopg.AsyncConnection,
    con_datos: psycopg.AsyncConnection,
    s: Sobre,
    log: logging.Logger,
) -> None:
    """Marca y normaliza.

    La marca vive en una base y los datos en otra, así que NO pueden ir en una
    sola transacción. El orden elegido es: primero los datos, después la marca.
    Si el proceso muere entre las dos, el evento se reentrega, los `on conflict
    do nothing` no duplican nada y la marca se escribe en el segundo intento.
    Al revés —marcar primero— una caída dejaría el evento marcado y sus datos
    sin guardar, y el reintento lo ignoraría por repetido: se perdería para
    siempre.
    """
    async with con_local.cursor() as cur:
        if await idempotencia.ya_procesado(cur, ESQUEMA, s.id):
            obs.EVENTOS_REPETIDOS.labels(SERVICIO, s.routing_key).inc()
            return

    async with con_datos.transaction(), con_datos.cursor() as cur:
        await normalizar(cur, s, log)

    async with con_local.cursor() as cur:
        # El retiro también borra las marcas de ese participante, en la base
        # local: normalizar() no puede, porque su cursor es el de Supabase. Va
        # después del commit de arriba, para que un fallo a mitad del borrado
        # deje las marcas puestas y el reintento vuelva a pasar.
        if s.routing_key == "participante.retirado":
            n = await idempotencia.olvidar_participante(cur, ESQUEMA, s.participante)
            log.info("olvidadas %d marca(s) de idempotencia", n)
        await idempotencia.marcar(cur, ESQUEMA, s.id, s.participante, s.tipo)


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
