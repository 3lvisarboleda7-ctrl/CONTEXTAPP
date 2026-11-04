"""Consume `paradas.q`: paradas y lugares habituales por participante y día.

Idempotente por `id` del evento, con la marca y el trabajo en la misma
transacción. No publica nada: es una vista para vigilar la recolección, y `ml/`
no la usa (ver `almacen.py`).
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
from psycopg import AsyncCursor

from . import almacen
from .deteccion import muestra_valida

SERVICIO = "paradas"
COLA = "paradas.q"
ESQUEMA = almacen.ESQUEMA


def url_servicios() -> str:
    if url := os.getenv("SERVICIOS_DB_URL"):
        return url
    raise RuntimeError("Falta SERVICIOS_DB_URL. Copiar infra/.env.example a infra/.env.")


async def _conectar() -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(url_servicios(), autocommit=False)


async def procesar(cur: AsyncCursor, s: Sobre, log: logging.Logger) -> None:
    """Atiende un evento. El cursor ya viene dentro de una transacción."""
    if not await idempotencia.marcar(cur, ESQUEMA, s.id, s.participante, s.tipo):
        obs.EVENTOS_REPETIDOS.labels(SERVICIO, s.routing_key).inc()
        return

    match s.routing_key:
        case "participante.retirado":
            await almacen.olvidar_datos(cur, s.participante)
            await idempotencia.olvidar_participante(cur, ESQUEMA, s.participante)
            log.warning("paradas de %s borradas", s.participante[:8])

        case "consentimiento.cambiado":
            # El contrato pide no usar el dato mientras esté revocado. Lo de aquí
            # es derivado y solo sirve mientras se usa, así que se borra; si lo
            # vuelve a otorgar, se reconstruye con lo que llegue desde entonces.
            if s.campo("tipo") == "ubicacion" and not s.campo("vigente"):
                await almacen.olvidar_datos(cur, s.participante)
                log.warning("ubicación revocada: paradas de %s borradas", s.participante[:8])

        case "ubicacion.muestreada":
            # Un simulacro es otra persona con el celular, y una prueba es el
            # equipo desarrollando: ninguno dice dónde suele estar el dueño.
            if s.es_prueba or s.es_simulacro:
                return
            if not muestra_valida(s.ocurrido_en, s.recibido_en, s.campo("precisionM")):
                return
            dia = await almacen.guardar_punto(
                cur, s.id, s.participante, s.ocurrido_en, s.campo("latitud"), s.campo("longitud")
            )
            await almacen.recalcular(cur, s.participante, dia)


async def correr(parar: asyncio.Event | None = None) -> None:
    log = obs.configurar_log(SERVICIO)
    parar = parar or asyncio.Event()

    con = await _conectar()
    async with con.transaction(), con.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await almacen.preparar(cur)
    log.info("esquema %s listo", ESQUEMA)

    async def manejar(s: Sobre) -> None:
        # Una conexión cortada no se recupera sola, y el error no tumba el
        # servicio: solo devuelve el evento a la cola (ver ingesta_svc).
        nonlocal con
        if con.closed:
            log.warning("se cortó la conexión a la PC: reconectando")
            con = await _conectar()
        async with con.transaction(), con.cursor() as cur:
            await procesar(cur, s, log)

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

    await salud.correr_con_salud(SERVICIO, correr(parar), sonda, defecto=9104)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        bucle.ejecutar(main())
