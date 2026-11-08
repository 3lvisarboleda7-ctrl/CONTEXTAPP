"""Consume `registro.q`: borra del bucket los modelos de quien se retira.

El retiro es una coreografía (0010): cada servicio borra lo suyo al recibir
`participante.retirado`. La ingesta borra la fila de `modelos` en Supabase,
pero el ONNX sigue en el bucket, y es un derivado de los datos de esa persona.
Nadie más lo borra: por eso existe este consumidor.

Publicar no pasa por aquí: lo hace el comando `registro_svc.publicar`, que se
corre a mano después de cada congelamiento (decisión H).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import signal
from collections.abc import Callable

import psycopg
from contextapp_comun import Sobre, bucle, bus, idempotencia, salud
from contextapp_comun import observabilidad as obs
from psycopg import AsyncCursor

from .almacen import Almacen, AlmacenSupabase

SERVICIO = "registro"
COLA = "registro.q"
ESQUEMA = "registro"


def url_servicios() -> str:
    if url := os.getenv("SERVICIOS_DB_URL"):
        return url
    raise RuntimeError("Falta SERVICIOS_DB_URL. Copiar infra/.env.example a infra/.env.")


async def _conectar() -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(url_servicios(), autocommit=False)


async def borrar_modelos(almacen: Almacen, participante: str) -> int:
    """Borra la carpeta del participante. Devuelve cuántos archivos había."""
    rutas = await asyncio.to_thread(almacen.listar, participante)
    await asyncio.to_thread(almacen.borrar, rutas)
    quedan = await asyncio.to_thread(almacen.listar, participante)
    if quedan:
        # Si el borrado no se completó, el evento vuelve a la cola y se reintenta.
        raise RuntimeError(f"quedaron {len(quedan)} archivos de {participante[:8]} en el bucket")
    return len(rutas)


async def procesar(
    cur: AsyncCursor,
    s: Sobre,
    almacen: Almacen | Callable[[], Almacen],
    log: logging.Logger,
) -> None:
    """Atiende un evento. El cursor ya viene dentro de una transacción.

    `almacen` puede ser una función que lo crea: así las credenciales de Storage
    se piden recién con el primer retiro (ver `correr`).
    """
    if not await idempotencia.marcar(cur, ESQUEMA, s.id, s.participante, s.tipo):
        obs.EVENTOS_REPETIDOS.labels(SERVICIO, s.routing_key).inc()
        return

    match s.routing_key:
        case "participante.retirado":
            # Primero el bucket: si falla, la transacción se deshace y la marca
            # de idempotencia también, así que el reintento vuelve a borrar.
            if callable(almacen) and not hasattr(almacen, "listar"):
                almacen = almacen()
            n = await borrar_modelos(almacen, s.participante)
            await idempotencia.olvidar_participante(cur, ESQUEMA, s.participante)
            log.warning("modelos de %s borrados del bucket: %d archivo(s)",
                        obs.corto(s.participante), n)
        case "consentimiento.cambiado":
            # Revocar no borra (decisión E, 06/11). Un modelo ya publicado se
            # queda hasta el retiro.
            pass


async def correr(parar: asyncio.Event | None = None, almacen: Almacen | None = None) -> None:
    log = obs.configurar_log(SERVICIO)
    parar = parar or asyncio.Event()
    # Las credenciales de Storage se piden recién al procesar un retiro, no al
    # arrancar. Si faltan, ese retiro falla con el error en el log y se
    # reintenta hasta que existan; los demás servicios del lanzador siguen. Al
    # arrancar, su falta detenía a todos, la ingesta incluida (lo atrapó el CI,
    # «El lanzador arranca y se detiene limpio», el 08/11).
    fuente: Almacen | Callable[[], Almacen] = almacen or AlmacenSupabase.desde_entorno

    con = await _conectar()
    async with con.transaction(), con.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
    log.info("esquema %s listo", ESQUEMA)

    async def manejar(s: Sobre) -> None:
        nonlocal con
        if con.closed:
            log.warning("se cortó la conexión a la PC: reconectando")
            con = await _conectar()
        async with con.transaction(), con.cursor() as cur:
            await procesar(cur, s, fuente, log)

    try:
        await bus.consumir(SERVICIO, COLA, manejar, parar=parar)
    finally:
        await con.close()


async def main() -> None:
    parar = asyncio.Event()
    b = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            b.add_signal_handler(sig, parar.set)

    async def sonda() -> tuple[bool, str]:
        return True, "vivo"

    await salud.correr_con_salud(SERVICIO, correr(parar), sonda, defecto=9105)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        bucle.ejecutar(main())
