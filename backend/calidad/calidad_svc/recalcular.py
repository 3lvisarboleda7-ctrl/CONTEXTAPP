"""Recalcula la cobertura con la hora del evento (S14), desde `ingesta.eventos`.

    cd backend
    uv run --env-file ../infra/.env python -m calidad_svc.recalcular            # antes y después
    uv run --env-file ../infra/.env python -m calidad_svc.recalcular --aplicar

Antes del 08/11, `calidad` contaba cada ventana por la hora de recepción. Esto
reconstruye `calidad.cobertura_diaria` y `calidad.ventanas_vistas` con la misma
regla que el consumidor usa ahora (`cobertura.momento_de_cobertura`), a partir de
la copia cruda de cada sobre. Solo desde el 02/11: antes no existía la copia, y
esos días son anteriores al día 1 de todos, así que no cuentan para la validez.

Cuenta los mismos tipos que llegan a `calidad.q` (una prueba lo compara con
`infra/rabbitmq/definitions.json`) y, como el consumidor, deja fuera lo de
origen `prueba`.

El servicio sigue en marcha mientras esto corre: las dos tablas se bloquean
dentro de la transacción, así que el consumidor espera y escribe después, sobre
el resultado nuevo. Correrlo con `ingesta.q` y `calidad.q` en 0.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict
from datetime import date

import psycopg
from contextapp_comun import bucle

from . import cobertura

DESDE = date(2026, 11, 2)
TIPOS = (
    "celular.muestreado",
    "consentimiento.cambiado",
    "sesion.iniciada",
    "sesion.terminada",
    "uso.registrado",
)


def _tipo_completo(corto: str) -> str:
    return f"pe.uni.contextapp.{corto}.v1"


async def _leer(cur, participantes: list[str] | None) -> list[tuple]:
    filtro, params = "", [[_tipo_completo(t) for t in TIPOS], DESDE]
    if participantes is not None:
        filtro, params = " and participante_id = any(%s::uuid[])", [*params, participantes]
    await cur.execute(
        "select participante_id::text, (sobre->>'time')::timestamptz, recibido_en"
        " from ingesta.eventos"
        " where tipo = any(%s) and coalesce(sobre->>'origen', 'real') <> 'prueba'"
        "   and recibido_en >= (%s::date - interval '7 days')" + filtro,
        params,
    )
    return await cur.fetchall()


def calcular(filas: list[tuple]) -> tuple[dict, set]:
    """(eventos por (participante, día), ventanas vistas), solo días >= DESDE."""
    eventos: dict[tuple[str, date], int] = defaultdict(int)
    vistas: set[tuple[str, date, int]] = set()
    for participante, ocurrido, recibido in filas:
        dia, ventana = cobertura.ventana_de(cobertura.momento_de_cobertura(ocurrido, recibido))
        if dia < DESDE:
            continue
        eventos[(participante, dia)] += 1
        vistas.add((participante, dia, ventana))
    return eventos, vistas


async def _actual(cur, participantes: list[str] | None) -> dict[str, tuple[int, int]]:
    filtro, params = "", [DESDE]
    if participantes is not None:
        filtro, params = " and participante = any(%s::uuid[])", [DESDE, participantes]
    await cur.execute(
        "select participante::text, count(*), sum(ventanas) from calidad.cobertura_diaria"
        " where dia >= %s" + filtro + " group by 1",
        params,
    )
    return {p: (int(d), int(v)) for p, d, v in await cur.fetchall()}


async def recalcular(
    con: psycopg.AsyncConnection, *, aplicar: bool, participantes: list[str] | None = None
) -> list[dict]:
    """Devuelve, por participante, días y ventanas antes y después."""
    async with con.transaction(), con.cursor() as cur:
        await cobertura.preparar(cur)
        if aplicar:
            await cur.execute(
                "lock table calidad.ventanas_vistas, calidad.cobertura_diaria"
                " in share row exclusive mode"
            )
        antes = await _actual(cur, participantes)
        eventos, vistas = calcular(await _leer(cur, participantes))

        por_dia: dict[tuple[str, date], int] = defaultdict(int)
        for p, d, _ in vistas:
            por_dia[(p, d)] += 1

        if aplicar:
            filtro, params = "", [DESDE]
            if participantes is not None:
                filtro, params = " and participante = any(%s::uuid[])", [DESDE, participantes]
            for tabla in ("ventanas_vistas", "cobertura_diaria"):
                await cur.execute(f"delete from calidad.{tabla} where dia >= %s" + filtro, params)
            await cur.executemany(
                "insert into calidad.ventanas_vistas (participante, dia, ventana)"
                " values (%s, %s, %s)",
                sorted(vistas),
            )
            await cur.executemany(
                "insert into calidad.cobertura_diaria (participante, dia, ventanas, eventos)"
                " values (%s, %s, %s, %s)",
                [(p, d, por_dia[(p, d)], n) for (p, d), n in sorted(eventos.items())],
            )

    resumen: dict[str, dict] = {}
    for (p, _dia), n in por_dia.items():
        r = resumen.setdefault(p, {"participante": p, "dias": 0, "ventanas": 0})
        r["dias"] += 1
        r["ventanas"] += n
    for p, (dias, ventanas) in antes.items():
        r = resumen.setdefault(p, {"participante": p, "dias": 0, "ventanas": 0})
        r["dias_antes"], r["ventanas_antes"] = dias, ventanas
    return sorted(resumen.values(), key=lambda r: r["participante"])


async def _main(args: argparse.Namespace) -> int:
    url = os.getenv("SERVICIOS_DB_URL")
    if not url:
        print("Falta SERVICIOS_DB_URL (infra/.env).", file=sys.stderr)
        return 1
    async with await psycopg.AsyncConnection.connect(url) as con:
        filas = await recalcular(con, aplicar=args.aplicar)
    print(f"{'participante':<12} {'días':>5} {'ventanas antes':>15} {'ventanas ahora':>15}")
    for r in filas:
        print(f"{r['participante'][:8]:<12} {r['dias']:>5} {r.get('ventanas_antes', 0):>15}"
              f" {r['ventanas']:>15}")
    print("\nAplicado." if args.aplicar else
          "\nNo se cambió nada: para aplicarlo, repetir con --aplicar.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="calidad_svc.recalcular", description=__doc__.split("\n")[0])
    p.add_argument("--aplicar", action="store_true")
    return bucle.ejecutar(_main(p.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())
