"""Deduplicación por `id` del evento.

RabbitMQ entrega **al menos una vez**: un consumidor que procesó un mensaje y
se cayó antes de confirmarlo lo vuelve a recibir. Sin esto, un corte de luz en
la PC duplicaría filas de uso y ubicación, y el dataset quedaría con el mismo
evento contado dos veces.

El registro vive en el esquema de cada servicio, no en uno compartido: así la
Fase 2 (una base por servicio) es mover un esquema y no reescribir código, y
dos servicios pueden procesar el mismo evento sin pisarse.

**La marca y el trabajo van en la MISMA transacción** cuando están en la misma
base. Si se marcara aparte, una caída entre las dos dejaría el evento marcado y
el trabajo sin hacer, y ya no habría forma de recuperarlo: el reintento lo
vería como repetido y lo ignoraría. Por eso `marcar()` recibe el cursor de la
transacción en curso.

La tabla guarda el `subject` además del id. No hace falta para deduplicar
—bastaría el id— pero sin él un participante que se retira dejaría aquí un
rastro de cuántos eventos mandó y cuándo, que nadie podría borrar. Con la
columna, `olvidar_participante()` cierra la coreografía de
`participante.retirado` (PLAN §8.3).
"""

from __future__ import annotations

from psycopg import AsyncCursor

DDL = """
create schema if not exists {esquema};

create table if not exists {esquema}.eventos_procesados (
  evento_id    uuid primary key,
  participante uuid not null,
  tipo         text not null,
  procesado_en timestamptz not null default now()
);

create index if not exists eventos_procesados_participante
  on {esquema}.eventos_procesados (participante);

comment on table {esquema}.eventos_procesados is
  'Ids ya procesados por este servicio (RabbitMQ entrega al menos una vez). '
  'Guarda el participante para poder borrarlo cuando se retira.';
"""


def _validar_esquema(esquema: str) -> None:
    # El nombre del esquema se interpola en el SQL, así que no puede venir de
    # ninguna parte que no sea el código del propio servicio.
    if not esquema.isidentifier():
        raise ValueError(f"nombre de esquema inválido: {esquema!r}")


async def preparar(cur: AsyncCursor, esquema: str) -> None:
    """Crea el esquema y la tabla si faltan. Se llama al arrancar el servicio."""
    _validar_esquema(esquema)
    await cur.execute(DDL.format(esquema=esquema))


async def marcar(
    cur: AsyncCursor, esquema: str, evento_id: str, participante: str, tipo: str
) -> bool:
    """Marca el evento como procesado. Devuelve False si ya lo estaba.

    Se llama al PRINCIPIO de la transacción: si devuelve False, el consumidor
    confirma el mensaje y no hace nada más. Si devuelve True, hace su trabajo
    en esta misma transacción, y el commit guarda las dos cosas o ninguna.
    """
    _validar_esquema(esquema)
    await cur.execute(
        f"insert into {esquema}.eventos_procesados (evento_id, participante, tipo)"
        " values (%s, %s, %s) on conflict (evento_id) do nothing",
        (evento_id, participante, tipo),
    )
    return cur.rowcount == 1


async def ya_procesado(cur: AsyncCursor, esquema: str, evento_id: str) -> bool:
    """Para cuando la marca y el trabajo están en bases distintas (ingesta)."""
    _validar_esquema(esquema)
    await cur.execute(
        f"select 1 from {esquema}.eventos_procesados where evento_id = %s",
        (evento_id,),
    )
    return await cur.fetchone() is not None


async def olvidar_participante(cur: AsyncCursor, esquema: str, participante: str) -> int:
    """Borra las marcas de un participante retirado. Devuelve cuántas borró.

    Parte de la coreografía de `participante.retirado`: cada servicio borra lo
    suyo. Se llama DESPUÉS de borrar los datos, porque si se borrara antes y el
    retiro fallara a medias, un reintento del evento vería las marcas limpias y
    volvería a pasar por los datos ya borrados.
    """
    _validar_esquema(esquema)
    await cur.execute(
        f"delete from {esquema}.eventos_procesados where participante = %s",
        (participante,),
    )
    return cur.rowcount
