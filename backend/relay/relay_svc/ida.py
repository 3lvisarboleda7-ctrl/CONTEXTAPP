"""Ida: outbox de Supabase → RabbitMQ."""

from __future__ import annotations

import logging

import psycopg
from contextapp_comun import Publicador, SobreInvalido
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb

from . import outbox


async def publicar_pendientes(
    con: psycopg.AsyncConnection,
    publicador: Publicador,
    log: logging.Logger,
) -> int:
    """Publica todo lo pendiente, de a lotes. Devuelve cuántos publicó.

    Se llama al arrancar, cada vez que llega un NOTIFY y cada minuto. Es
    idempotente: si no hay nada pendiente, no hace nada.
    """
    total = 0
    while True:
        lote = await outbox.pendientes(con)
        if not lote:
            break

        for fila in lote:
            # El sobre lo armó fn_publicar_evento, así que debería ser válido.
            # Se valida igual: si alguna vez no lo fuera, es mejor que se note
            # aquí —donde el log lo dice y la fila queda pendiente— que dejar
            # que un consumidor lo rechace a la DLQ sin contexto.
            try:
                s = sb.leer(fila["sobre"])
            except SobreInvalido as e:
                log.error(
                    "fila %s (seq %s) tiene un sobre inválido y NO se publica: %s",
                    fila["id"],
                    fila["seq"],
                    e,
                )
                # No se marca: queda pendiente a propósito, para que aparezca en
                # la métrica de retraso y alguien la mire. Marcarla la haría
                # desaparecer en silencio.
                continue

            await publicador.publicar(s)
            # Después de publicar, nunca antes: ver marcar_publicado().
            await outbox.marcar_publicado(con, fila["id"])
            obs.RELAY_PUBLICADOS.inc()
            total += 1
            log.debug("publicado %s", s)

        # Si el lote vino lleno puede haber más; si no, ya está.
        if len(lote) < outbox.TAMANO_LOTE:
            break

    if total:
        log.info("publicados %d evento(s) al bus", total)
    return total


async def actualizar_metricas(con: psycopg.AsyncConnection) -> tuple[int, float]:
    """Refresca las dos alarmas del relay y devuelve sus valores."""
    n, seg = await outbox.retraso(con)
    obs.RELAY_PENDIENTES.set(n)
    obs.RELAY_RETRASO.set(seg)
    return n, seg
