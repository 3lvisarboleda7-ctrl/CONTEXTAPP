"""Ida: outbox de Supabase → RabbitMQ."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import psycopg
from contextapp_comun import Publicador, SobreInvalido
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb

from . import outbox


async def _publicar_lote(
    publicador: Publicador, validas: list[tuple[Any, sb.Sobre]]
) -> tuple[list[Any], BaseException | None]:
    """Publica el lote con todas sus confirmaciones en vuelo a la vez.

    Devuelve los ids que RabbitMQ confirmó y el error de la primera fila (por
    `seq`) que falló, si alguna falló.

    **Por qué en vuelo y no de a uno (20/11):** con colas quorum en Docker
    Desktop, cada confirmación tarda unos 350 ms, porque el broker escribe el
    mensaje a disco antes de confirmarlo. Esperar cada una antes de mandar la
    siguiente vaciaba unos 150 eventos por minuto; 200 en vuelo se confirman en
    unos 2 s.

    **El orden se mantiene.** Las tareas se crean en el orden de `seq`, y cada
    una llega sin ceder el control al candado del canal de aiormq, que numera y
    escribe cada publicación en el orden en que se pidió. RabbitMQ entrega a
    cada cola en el orden en que el canal publicó. Lo comprueba
    `test_el_relay_publica_un_lote_en_orden`.

    **Salvo un rechazo a mitad del lote.** Si RabbitMQ rechaza (nack) la fila 1
    de [1, 2, 3], la 2 y la 3 ya están en el bus y se marcan; la 1 sale en el
    próximo barrido, detrás de ellas. Con las publicaciones en vuelo no hay
    forma de evitarlo (dejar sin marcar la 2 y la 3 solo las duplicaría). Antes,
    de a una, un fallo frenaba lo que venía detrás. Se acepta porque con la
    topología actual (`reject-publish` sin `max-length`) el broker no debería
    rechazar nada, porque si se corta la conexión lo que falla es la cola final
    del lote, que sale después en orden, y porque los consumidores ya toleran
    eventos fuera de orden: un error pasajero devuelve el evento a la cola
    detrás de lo que ya llegó (HALLAZGOS, 16/11).

    `BaseException` y no `Exception`: aiormq lanza `CancelledError` cuando se
    cierra el canal, y una publicación cancelada no está confirmada. Tratarla
    como confirmada la marcaría sin estar en el bus, y el evento se perdería.
    """
    tareas = [asyncio.create_task(publicador.publicar(s)) for _, s in validas]
    resultados = await asyncio.gather(*tareas, return_exceptions=True)

    confirmados: list[Any] = []
    error: BaseException | None = None
    for (evento_id, _), r in zip(validas, resultados, strict=True):
        if isinstance(r, BaseException):
            error = error or r
        else:
            confirmados.append(evento_id)
    return confirmados, error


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
    ultimo_seq = 0
    while True:
        lote = await outbox.pendientes(con, despues_de=ultimo_seq)
        if not lote:
            break
        ultimo_seq = lote[-1]["seq"]

        validas: list[tuple[Any, sb.Sobre]] = []
        for fila in lote:
            # El sobre lo armó fn_publicar_evento, así que debería ser válido.
            # Se valida igual: si alguna vez no lo fuera, es mejor que se note
            # aquí —donde el log lo dice y la fila queda pendiente— que dejar
            # que un consumidor lo rechace a la DLQ sin contexto.
            try:
                validas.append((fila["id"], sb.leer(fila["sobre"])))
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

        confirmados, error = await _publicar_lote(publicador, validas)
        # Después de las confirmaciones, nunca antes, y solo lo confirmado:
        # ver marcar_publicados(). Si una publicación falló, lo confirmado del
        # lote se marca igual antes de propagar el error, para no volver a
        # mandarlo entero cuando el relay se reinicie.
        await outbox.marcar_publicados(con, confirmados)
        obs.RELAY_PUBLICADOS.inc(len(confirmados))
        total += len(confirmados)
        if error is not None:
            log.error(
                "%d de %d publicación(es) del lote fallaron; lo confirmado quedó marcado",
                len(validas) - len(confirmados),
                len(validas),
            )
            if isinstance(error, asyncio.CancelledError):
                # Nadie canceló esta tarea: fue una publicación (aiormq la
                # cancela al cerrarse el canal). Relanzar CancelledError haría
                # pasar la caída por un apagado pedido, sin «murió» en el log.
                raise RuntimeError(
                    "una publicación se canceló sin confirmar; casi siempre es"
                    " que se cerró el canal con RabbitMQ"
                ) from error
            raise error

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
