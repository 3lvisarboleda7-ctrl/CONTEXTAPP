"""Copia a la PC lo que ya se había ingerido en Supabase. Se corre UNA vez.

Hasta la versión 2.2 del plan, `usos`, `sesiones` y `movimiento` se escribían
en Supabase. Los eventos de esa época tienen marca de idempotencia, así que el
consumidor nuevo los ignoraría: este script los vuelve a pasar por `a_la_pc`
leyéndolos del outbox, que todavía los guarda todos.

Es idempotente (todas las escrituras llevan `on conflict do nothing`), así que
se puede repetir sin miedo. Tiene que correr antes de que el barrido borre algo
de esa época; el barrido, por su lado, nunca borra un evento sin marca.

    cd backend
    uv run python -m ingesta_svc.rellenar

Salta a los participantes retirados: sus datos ya se borraron y no deben volver.
"""

from __future__ import annotations

import contextlib

import psycopg
from contextapp_comun import SobreInvalido, bucle, idempotencia
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb

from . import almacen_local
from .consumidor import url_servicios, url_supabase
from .normalizador import ESQUEMA, a_la_pc

LOTE = 500


async def rellenar() -> tuple[int, int]:
    """Devuelve (copiados, inválidos)."""
    log = obs.configurar_log("ingesta-rellenar")
    copiados = invalidos = 0
    ultimo_seq = 0
    async with (
        await psycopg.AsyncConnection.connect(url_servicios(), autocommit=True) as local,
        await psycopg.AsyncConnection.connect(url_supabase(), autocommit=True) as datos,
    ):
        async with local.cursor() as cur:
            await idempotencia.preparar(cur, ESQUEMA)
            await almacen_local.preparar(cur)

        while True:
            async with datos.cursor() as cur:
                await cur.execute(
                    "select e.seq, e.sobre from public.eventos_entrada e"
                    " join public.participantes p on p.id = e.participante_id"
                    " where e.publicado_en is not null and p.retirado_en is null"
                    "   and e.tipo <> 'pe.uni.contextapp.participante.retirado.v1'"
                    "   and e.seq > %s order by e.seq limit %s",
                    (ultimo_seq, LOTE),
                )
                filas = await cur.fetchall()
            if not filas:
                break
            ultimo_seq = filas[-1][0]

            for _, crudo in filas:
                try:
                    s = sb.leer(crudo)
                except SobreInvalido as e:
                    invalidos += 1
                    log.warning("sobre inválido en el outbox, se salta: %s", e)
                    continue
                async with local.transaction(), local.cursor() as cur:
                    await a_la_pc(cur, s, log)
                    await idempotencia.marcar(cur, ESQUEMA, s.id, s.participante, s.tipo)
                copiados += 1

    log.info("copiados a la PC: %d evento(s); inválidos: %d", copiados, invalidos)
    return copiados, invalidos


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        bucle.ejecutar(rellenar())
