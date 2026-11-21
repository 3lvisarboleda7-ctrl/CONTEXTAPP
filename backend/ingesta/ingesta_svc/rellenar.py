"""Vuelve a normalizar lo que está en el outbox, en la PC y en Supabase.

Dos usos:

1. **Al pasar a la versión 2.2 del plan** (una vez): hasta entonces `usos`,
   `sesiones` y `movimiento` se escribían en Supabase, y esos eventos tienen
   marca de idempotencia, así que el consumidor nuevo los ignoraría.
2. **Para recuperar datos perdidos.** El 01/11/2026 se vio que el error de los
   mensajes en paralelo (PR #57) no solo reintentaba: cuando dos transacciones
   se mezclaban en la misma conexión, una deshacía las escrituras de la otra y
   el evento quedaba marcado igual. Se perdieron 28 de 38 usos, 5 de 15
   sesiones y 2 de 10 ubicaciones de P11. Este script los repuso desde el
   outbox (`infra/README.md` → «Fallas conocidas»).

Cada evento pasa por `a_la_pc` (copia cruda, usos, sesiones, movimiento) y por
`a_supabase` (ubicaciones, simulacros), las mismas funciones del consumidor.
Es idempotente (todas las escrituras llevan `on conflict do nothing`), así que
se puede repetir sin miedo. Solo ve lo que sigue en el outbox: lo barrido hace
más de 3 días ya tiene su copia en la PC.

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
from contextapp_comun.bus import DATO_QUE_NO_CABE, motivo

from . import almacen_local
from .consumidor import url_servicios, url_supabase
from .normalizador import ESQUEMA, a_la_pc, a_supabase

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
                    # Como texto, para que sb.leer aparte una fila que Python
                    # no puede leer (ver sb.leer) en vez de cortar el comando.
                    "select e.seq, e.sobre::text from public.eventos_entrada e"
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
                # Mismo orden que el consumidor: Supabase primero, después la
                # PC con la marca en su transacción.
                try:
                    async with datos.transaction(), datos.cursor() as cur:
                        await a_supabase(cur, s, log)
                    async with local.transaction(), local.cursor() as cur:
                        await a_la_pc(cur, s, log)
                        await idempotencia.marcar(cur, ESQUEMA, s.id, s.participante, s.tipo)
                except DATO_QUE_NO_CABE as e:
                    # El consumidor lo mandó a la DLQ y el barrido no lo borra
                    # (no tiene copia en la PC): sigue en el outbox y cortaría
                    # cada corrida antes de reponer lo que viene detrás.
                    invalidos += 1
                    log.warning("%s no cabe en la base, se salta: %s", s, motivo(e))
                    continue
                copiados += 1

    log.info("normalizados de nuevo: %d evento(s); inválidos: %d", copiados, invalidos)
    return copiados, invalidos


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        bucle.ejecutar(rellenar())
