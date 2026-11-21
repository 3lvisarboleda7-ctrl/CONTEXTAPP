"""RabbitMQ: publicar al exchange y correr un consumidor.

Topología en `infra/rabbitmq/definitions.json`, que es la fuente única: aquí
las colas se abren **pasivamente**. Si el código las declarara con sus
argumentos, cualquier diferencia con el archivo —un `delivery-limit` distinto,
otro tipo de cola— daría `PRECONDITION_FAILED` al arrancar. Abrirlas sin
declarar falla con un mensaje claro ("la cola no existe: correr
rabbitmq-topologia") en vez de con un error de AMQP.

La distinción que importa está en `Permanente` y `Transitorio`:

- **Permanente** (sobre inválido, schema desconocido, un `data` que no cumple
  su contrato): reintentar da exactamente el mismo resultado cinco veces y
  retrasa todo lo que viene detrás. Va directo a la DLQ. También cuentan como
  permanentes los errores de Postgres que solo dependen del valor que se quiso
  guardar (`DATO_QUE_NO_CABE`).
- **Transitorio** (la base no responde, se cayó la red): se devuelve a la cola
  tras una pausa, y sigue ahí hasta que se pueda procesar. El `delivery-limit`
  de la política no lo manda a la DLQ: en RabbitMQ 4 un `nack` con `requeue` no
  cuenta para ese límite (medido el 03/11, prueba
  `test_un_transitorio_sigue_en_la_cola_y_no_va_a_la_dlq`). Es lo que conviene
  en un corte largo, pero un error que no se arregla solo se reintenta para
  siempre: se ve en el log y hay que atenderlo.

Confundirlas tiene las dos consecuencias malas: tratar un permanente como
transitorio atasca la cola, y un transitorio como permanente pierde datos que
se podían recuperar.
"""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

import aio_pika
from aio_pika.abc import AbstractIncomingMessage, AbstractRobustConnection
from psycopg import errors as pg

from . import observabilidad as obs
from .sobre import Sobre, SobreInvalido, leer

EXCHANGE = "contextapp.eventos"

# Errores de Postgres que dependen solo del valor que se quiso guardar: con el
# mismo evento dan siempre lo mismo. La clase 22 (`DataError`: un número que no
# cabe en su columna, un texto que no es fecha) y una restricción `check`. El
# contrato no acota todo (`duracionS` no tiene máximo y la columna es
# `integer`): el 21/11, un 3 000 000 000 se reintentaba para siempre, cada vez
# con la pausa de abajo y la cola esperando detrás. No están las de unicidad ni
# las de clave foránea: esas dependen de lo que ya hay en la base.
DATO_QUE_NO_CABE: tuple[type[Exception], ...] = (pg.DataError, pg.CheckViolation)


def motivo(e: BaseException) -> str:
    """El error para el log, sin la fila que falló.

    Postgres pone en `DETAIL` la fila entera que rechazó (`Failing row
    contains (...)`): en `ubicaciones` son coordenadas y uids completos. Solo
    va el mensaje principal, como en `adaptacion`.
    """
    if isinstance(e, pg.Error) and e.diag.message_primary:
        return f"{type(e).__name__}: {e.diag.message_primary}"
    return f"{type(e).__name__}: {e}"

# Sin esta pausa, un transitorio vuelve al instante: el 03/11 fueron unos 10
# reintentos por segundo durante un corte. Como los mensajes se atienden de a
# uno, también frena a los que esperan, y eso está bien: si la base no responde,
# tampoco les iba a responder a ellos.
ESPERA_TRANSITORIO_S = 5.0


class Permanente(Exception):
    """El evento nunca va a poder procesarse. A la DLQ, sin reintentos."""


class Transitorio(Exception):
    """Falló algo de fuera (la base, la red). Se devuelve a la cola."""


class ConsumidorCancelado(Exception):
    """El broker canceló el consumidor: el servicio ya no recibe nada de esa cola.

    aio_pika solo se vuelve a suscribir al reconectar. Sin esta excepción, el
    proceso sigue vivo y sin consumir, con el contenedor en healthy (06/11: de
    13:33 a 18:17, con la cola creciendo). Morir es lo correcto: el contenedor
    se reinicia y la suscripción se abre de nuevo.
    """


def amqp_url() -> str:
    if url := os.getenv("AMQP_URL"):
        return url
    raise RuntimeError("Falta AMQP_URL. Copiar infra/.env.example a infra/.env.")


@asynccontextmanager
async def conectar(nombre: str):
    """Conexión robusta: aio_pika reconecta solo si RabbitMQ se reinicia."""
    conexion: AbstractRobustConnection = await aio_pika.connect_robust(
        amqp_url(), client_properties={"connection_name": f"contextapp-{nombre}"}
    )
    try:
        yield conexion
    finally:
        await conexion.close()


class Publicador:
    """Publica sobres al exchange. La routing key sale del propio sobre."""

    def __init__(self, canal: aio_pika.abc.AbstractChannel) -> None:
        self._canal = canal
        self._exchange: aio_pika.abc.AbstractExchange | None = None

    async def preparar(self) -> None:
        # Pasivo: lo crea rabbitmq-topologia, no nosotros.
        self._exchange = await self._canal.get_exchange(EXCHANGE, ensure=True)

    async def publicar(self, sobre: Sobre | dict) -> None:
        if self._exchange is None:
            raise RuntimeError("llamar a preparar() antes de publicar")
        crudo = sobre.crudo if isinstance(sobre, Sobre) else sobre
        s = sobre if isinstance(sobre, Sobre) else leer(crudo)
        await self._exchange.publish(
            aio_pika.Message(
                body=json.dumps(crudo, ensure_ascii=False).encode("utf-8"),
                content_type="application/json",
                message_id=s.id,
                correlation_id=s.correlacion,
                # Sobrevive a un reinicio del broker. Sin esto, un corte de luz
                # en la PC se come lo que estuviera en vuelo.
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                type=s.tipo,
            ),
            routing_key=s.routing_key,
        )


Manejador = Callable[[Sobre], Awaitable[None]]


async def consumir(
    servicio: str,
    cola: str,
    manejador: Manejador,
    *,
    prefetch: int = 20,
    parar: asyncio.Event | None = None,
) -> None:
    """Consume `cola` llamando a `manejador` por cada sobre válido.

    El manejador tiene que ser idempotente: puede recibir dos veces el mismo
    evento (ver idempotencia.py). Si lanza Transitorio, el mensaje vuelve a la
    cola; cualquier otra excepción se trata como transitoria también, porque un
    error que no previmos es más probable que sea un fallo de entorno que un
    dato imposible. Solo Permanente, SobreInvalido y DATO_QUE_NO_CABE van
    directo a la DLQ.

    **Un mensaje a la vez, en el orden en que llegan.** aio_pika atiende cada
    mensaje en su propia tarea, hasta `prefetch` a la vez, y los manejadores
    comparten una sola conexión a la base: dos transacciones intercaladas en la
    misma conexión fallan con `OutOfOrderTransactionNesting`. Pasó el 01/11 al
    vaciar la cola que se acumuló con Docker colgado: cada evento fallaba y
    volvía a la cola, camino de la DLQ. El orden también importa:
    `sesion.iniciada` antes que los `uso.registrado` que la citan. Con menos de
    un evento por segundo no hace falta paralelismo; el `prefetch` sigue
    sirviendo para no esperar un viaje a RabbitMQ entre mensaje y mensaje.
    """
    log = obs.configurar_log(servicio)
    parar = parar or asyncio.Event()

    async with conectar(servicio) as conexion:
        canal = await conexion.channel()
        # prefetch acotado: sin él, un consumidor se trae toda la cola a la
        # memoria y, si se cae, todo eso se reentrega de golpe.
        await canal.set_qos(prefetch_count=prefetch)

        try:
            q = await canal.get_queue(cola, ensure=True)
        except Exception as e:
            raise RuntimeError(
                f"La cola {cola!r} no existe o no se pudo abrir. Levantar la "
                f"topología: docker compose -f infra/docker-compose.fase1.yml "
                f"up rabbitmq-topologia ({e})"
            ) from e

        log.info("escuchando %s (prefetch %d, de a uno)", cola, prefetch)

        # asyncio.Lock despierta a quien espera en el orden en que llegó, así
        # que los mensajes se atienden en el orden de entrega.
        candado = asyncio.Lock()

        async def atender(mensaje: AbstractIncomingMessage) -> None:
            async with candado:
                await _atender(mensaje)

        async def _atender(mensaje: AbstractIncomingMessage) -> None:
            try:
                sobre = leer(mensaje.body)
            except SobreInvalido as e:
                # No se sabe el tipo con certeza, así que la etiqueta es el
                # motivo y no la routing key.
                obs.EVENTOS_DESCARTADOS.labels(servicio, "sobre_invalido").inc()
                log.error("descartado por sobre inválido: %s", e)
                await mensaje.reject(requeue=False)
                return

            tipo = sobre.routing_key
            obs.EVENTOS_RECIBIDOS.labels(servicio, tipo).inc()

            try:
                with obs.DURACION.labels(servicio, tipo).time():
                    await manejador(sobre)
            except (Permanente, *DATO_QUE_NO_CABE) as e:
                obs.EVENTOS_DESCARTADOS.labels(servicio, "permanente").inc()
                log.error("descartado %s: %s", sobre, motivo(e))
                await mensaje.reject(requeue=False)
            except Exception as e:
                obs.EVENTOS_REINTENTADOS.labels(servicio).inc()
                log.warning("se reintenta %s: %s", sobre, motivo(e))
                await asyncio.sleep(ESPERA_TRANSITORIO_S)
                await mensaje.nack(requeue=True)
            else:
                obs.EVENTOS_PROCESADOS.labels(servicio, tipo).inc()
                await mensaje.ack()

        cancelado = asyncio.Event()
        etiqueta = await q.consume(atender)

        async def al_cancelar(aviso: Any) -> None:
            if aviso.consumer_tag == etiqueta:
                cancelado.set()

        async def vigilar(_canal: object = None) -> None:
            subyacente = await canal.get_underlay_channel()
            subyacente.on_consumer_cancel_callbacks.add(al_cancelar)

        # El aviso se registra en el canal de abajo, y cada reconexión abre uno
        # nuevo: sin volver a registrarlo, solo valdría hasta el primer corte.
        await vigilar()
        canal.reopen_callbacks.add(vigilar)

        esperas = [asyncio.create_task(e.wait()) for e in (parar, cancelado)]
        try:
            await asyncio.wait(esperas, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for espera in esperas:
                espera.cancel()

        if cancelado.is_set() and not parar.is_set():
            log.error("el broker canceló el consumidor de %s: se reinicia", cola)
            raise ConsumidorCancelado(cola)
        log.info("dejando de escuchar %s", cola)
