"""Barrido del outbox de Supabase (PLAN §8.5).

`eventos_entrada` guardaba todo para siempre. Con 80 participantes eso llena
los 500 MB del plan gratuito en unos 9 días, así que ahora es una ventana: se
borra lo que cumple las tres condiciones a la vez.

1. **Ya se publicó al bus** (`publicado_en` no nulo) hace más de 3 días.
2. **Su copia está en la PC** (`ingesta.eventos`). No basta la marca de
   idempotencia: los eventos ingeridos antes de la versión 2.2 tienen marca
   pero su copia recién la crea `rellenar.py`, y borrarlos antes sería
   perderlos. Sin copia no se borra, pase lo que pase: si la ingesta estuvo
   caída, el evento espera.
3. **O bien su participante se retiró.** Sus datos ya se borraron en las dos
   bases (coreografía de `participante.retirado`), copias incluidas, así que
   la condición 2 no se cumpliría nunca; conservar su outbox contradiría el
   derecho de cancelación. Cubre también el propio evento de retiro, que a
   propósito no deja copia.

Lo no publicado no se toca nunca: es lo que el relay todavía tiene que mover.

Consecuencia conocida: un reintento de la app con un `id` que ya se barrió
vuelve a entrar al outbox. No duplica nada, porque los consumidores deduplican
por el id del evento.
"""

from __future__ import annotations

import logging
import os

import psycopg

from .normalizador import ESQUEMA

DIAS = int(os.getenv("OUTBOX_DIAS", "3"))
LOTE = 2000


async def barrer(
    con_local: psycopg.AsyncConnection,
    con_datos: psycopg.AsyncConnection,
    log: logging.Logger,
    *,
    dias: int = DIAS,
) -> int:
    """Borra del outbox lo que ya está a salvo en la PC. Devuelve cuántas filas."""
    total = 0
    ultimo_seq = 0
    while True:
        async with con_datos.cursor() as cur:
            await cur.execute(
                "select e.id, e.seq, p.retirado_en is not null"
                " from public.eventos_entrada e"
                " join public.participantes p on p.id = e.participante_id"
                " where e.publicado_en < now() - make_interval(days => %s)"
                "   and e.seq > %s"
                " order by e.seq limit %s",
                (dias, ultimo_seq, LOTE),
            )
            candidatos = await cur.fetchall()
        if not candidatos:
            break
        ultimo_seq = candidatos[-1][1]

        ids = [str(c[0]) for c in candidatos]
        async with con_local.cursor() as cur:
            await cur.execute(
                f"select id from {ESQUEMA}.eventos where id = any(%s::uuid[])",
                (ids,),
            )
            en_pc = {str(f[0]) for f in await cur.fetchall()}

        borrables = [str(c[0]) for c in candidatos if str(c[0]) in en_pc or c[2]]
        if borrables:
            async with con_datos.transaction(), con_datos.cursor() as cur:
                await cur.execute(
                    "delete from public.eventos_entrada"
                    " where id = any(%s::uuid[]) and publicado_en is not null",
                    (borrables,),
                )
                total += cur.rowcount

        if len(candidatos) < LOTE:
            break

    if total:
        log.info("barrido del outbox: %d evento(s) de más de %d días borrado(s)", total, dias)
    return total
