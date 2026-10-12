"""El lado Supabase del relay: leer el outbox y marcar lo publicado.

Patrón *transactional outbox* (Richardson). `fn_publicar_evento` escribe el
evento en la misma transacción que valida la identidad y el consentimiento, así
que una fila en `eventos_entrada` ya está autorizada: el relay no vuelve a
validar nada de eso, solo transporta.

Dos cosas que no son obvias y que el proyecto anterior aprendió a golpes:

1. **Hay que conectarse por el pooler en modo SESIÓN (puerto 5432).** El modo
   transacción (6543) no soporta `LISTEN`, y la conexión directa
   `db.<ref>.supabase.co` es solo IPv6 en el plan gratuito.

2. **`NOTIFY` solo despierta; no es el mecanismo de entrega.** Las
   notificaciones de Postgres no se guardan: si la PC estaba apagada, se
   perdieron. Lo que garantiza que nada se queda atrás es el barrido de
   `publicado_en is null` ordenado por `seq`, que corre al arrancar y cada
   minuto. El `LISTEN` solo sirve para que, con la PC encendida, la latencia
   sea de milisegundos en vez de hasta un minuto.

El orden por `seq` importa: `sesion.iniciada` tiene que llegar antes que los
`uso.registrado` que la citan, o el consumidor de ingesta vería un sesionId que
todavía no existe.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from typing import Any

import psycopg
from psycopg.rows import dict_row

CANAL = "eventos_entrada"

# Se publican de a lotes: con 500 filas pendientes tras un fin de semana con la
# PC apagada, traerlas todas de una vez y mantenerlas en memoria mientras
# RabbitMQ confirma una por una es peor que ir por tandas.
TAMANO_LOTE = 200


def url_supabase() -> str:
    if url := os.getenv("SUPABASE_DB_URL"):
        return url
    raise RuntimeError(
        "Falta SUPABASE_DB_URL. Tiene que ser el Session pooler (puerto 5432): "
        "el modo transacción no soporta LISTEN."
    )


async def conectar() -> psycopg.AsyncConnection:
    """Conexión al outbox. autocommit porque LISTEN no puede ir en transacción."""
    return await psycopg.AsyncConnection.connect(url_supabase(), autocommit=True)


async def pendientes(
    con: psycopg.AsyncConnection, limite: int = TAMANO_LOTE
) -> list[dict[str, Any]]:
    """Las filas sin publicar, en orden de `seq`."""
    # row_factory en el cursor y no en la conexion: asi estas funciones andan
    # con cualquier conexion y no dependen en silencio de como se abrio.
    async with con.cursor(row_factory=dict_row) as cur:
        await cur.execute(
            "select id, seq, tipo, sobre from public.eventos_entrada"
            " where publicado_en is null order by seq limit %s",
            (limite,),
        )
        return await cur.fetchall()


async def marcar_publicado(con: psycopg.AsyncConnection, evento_id: str) -> None:
    """Marca la fila. Se llama DESPUES de que RabbitMQ confirma.

    Si el proceso muere entre la confirmación y esta marca, la fila se vuelve a
    publicar en el próximo barrido: el evento llega dos veces al bus y los
    consumidores lo deduplican por su id. Al revés —marcar antes de publicar—
    perdería el evento para siempre, y eso no se puede arreglar.
    """
    async with con.cursor() as cur:
        await cur.execute(
            "update public.eventos_entrada set publicado_en = now()"
            " where id = %s and publicado_en is null",
            (evento_id,),
        )


async def retraso(con: psycopg.AsyncConnection) -> tuple[int, float]:
    """(cuántas pendientes, antigüedad en segundos de la más vieja).

    Es lo que alimenta las dos alarmas del relay: si las pendientes crecen y no
    bajan, el relay no está dando vuelta.
    """
    async with con.cursor(row_factory=dict_row) as cur:
        await cur.execute(
            "select count(*) as n,"
            " coalesce(extract(epoch from now() - min(recibido_en)), 0) as seg"
            " from public.eventos_entrada where publicado_en is null"
        )
        fila = await cur.fetchone()
        return int(fila["n"]), float(fila["seg"])


async def escuchar(con: psycopg.AsyncConnection) -> AsyncIterator[None]:
    """Cede el control cada vez que llega un NOTIFY al canal del outbox.

    Solo es un despertador: quien decide qué publicar es el barrido.
    """
    async with con.cursor() as cur:
        await cur.execute(f"listen {CANAL}")
    async for _ in con.notifies():
        yield None
