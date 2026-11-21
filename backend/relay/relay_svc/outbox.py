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

# Se publican de a lotes: tras dos días con la PC apagada quedan más de 10 000
# filas pendientes, y traerlas todas de una vez a la memoria es peor que ir por
# tandas. Cada lote viaja entero al bus antes de esperar las confirmaciones
# (ver ida.py), así que el lote también acota cuántos mensajes van en vuelo.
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
    con: psycopg.AsyncConnection, limite: int = TAMANO_LOTE, despues_de: int = 0
) -> list[dict[str, Any]]:
    """Las filas sin publicar con `seq` mayor que `despues_de`, en orden de `seq`.

    `despues_de` deja avanzar el barrido aunque un lote entero quede pendiente
    (sobres inválidos, que no se marcan a propósito): sin él, el siguiente lote
    traería las mismas filas y el barrido no terminaría nunca.

    El sobre viene como **texto** (`sobre::text`) y lo lee `sb.leer`, fila por
    fila. Si psycopg lo convirtiera solo, una fila que Python no puede leer
    (ver `sb.leer`) haría fallar el `fetchall` del lote entero, en cada barrido:
    nada de nadie saldría del outbox.
    """
    # row_factory en el cursor y no en la conexion: asi estas funciones andan
    # con cualquier conexion y no dependen en silencio de como se abrio.
    async with con.cursor(row_factory=dict_row) as cur:
        await cur.execute(
            "select id, seq, tipo, sobre::text as sobre from public.eventos_entrada"
            " where publicado_en is null and seq > %s order by seq limit %s",
            (despues_de, limite),
        )
        return await cur.fetchall()


async def marcar_publicados(con: psycopg.AsyncConnection, ids: list[Any]) -> int:
    """Marca las filas de un lote en un solo viaje. Devuelve cuántas marcó.

    Se llama DESPUÉS de que RabbitMQ confirma cada una, y solo con las
    confirmadas. Si el proceso muere entre las confirmaciones y esta marca, el
    lote se vuelve a publicar en el próximo barrido: los eventos llegan dos
    veces al bus y los consumidores los deduplican por su id. Al revés —marcar
    antes de publicar— perdería eventos para siempre, y eso no se puede
    arreglar.

    Un solo `update` por lote y no uno por fila: Supabase está en São Paulo y
    cada viaje cuesta unos 100 ms desde Lima.
    """
    if not ids:
        return 0
    async with con.cursor() as cur:
        await cur.execute(
            "update public.eventos_entrada set publicado_en = now()"
            " where id = any(%s::uuid[]) and publicado_en is null",
            ([str(i) for i in ids],),
        )
        return cur.rowcount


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
