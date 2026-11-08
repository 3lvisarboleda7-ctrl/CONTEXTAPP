"""La reducción de coordenadas del 31/12 (ADR 0004, consentimiento `2026-11`).

El consentimiento promete que el 31/12/2026 las ubicaciones pasan de ~11 m a
~110 m: de 4 a 3 decimales. Este comando lo cumple en las dos bases:

- **La PC**: todos sus esquemas (`ingesta`, `paradas` y los que se agreguen).
- **Supabase**: el esquema `public` (`ubicaciones`, `usos` y los sobres del outbox).

No usa una lista de tablas: **descubre** toda columna numérica `latitud` o
`longitud` y todo JSON, y redondea esas claves a cualquier profundidad. Así
también cubre una tabla que se agregue después. Se eligió así el 08/11 frente a
una lista fija (que deja escapar tablas nuevas) y frente a borrar la copia
cruda de `ingesta.eventos` (que perdía los 200 000 sobres de la prueba y dejaba
sin tocar el outbox y `public.usos`). Comparación en docs/HALLAZGOS.md.

Cada base va en **una transacción**: al final, el mismo descubrimiento cuenta lo
que quede con más de 3 decimales, y si queda algo se deshace todo.

    cd backend
    uv run --env-file ../infra/.env python -m ingesta_svc.reduccion            # solo cuenta
    uv run --env-file ../infra/.env python -m ingesta_svc.reduccion --aplicar  # el 31/12

**Es irreversible.** Antes del 31/12 se niega a aplicar, para que nadie degrade
el dataset antes del análisis por error.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo

import psycopg

DECIMALES = 3
FECHA = date(2026, 12, 31)
CLAVES = ("latitud", "longitud")

# Una coordenada con más de 3 decimales, en cualquier lugar del JSON. Los
# números de jsonb son `numeric` exactos, así que `x * 1000` no arrastra error.
_RUTA = 'lax $.**.{k} ? (@.type() == "number" && @ * 1000 != (@ * 1000).floor())'
RUTAS = tuple(_RUTA.format(k=k) for k in CLAVES)

# Temporal: vive solo en la sesión del comando y no deja nada en la base.
REDONDEAR = """
create or replace function pg_temp.redondear_coordenadas(j jsonb) returns jsonb
language plpgsql immutable as $f$
declare k text; v jsonb; r jsonb;
begin
  if jsonb_typeof(j) = 'object' then
    r := '{}'::jsonb;
    for k, v in select * from jsonb_each(j) loop
      if k in ('latitud', 'longitud') and jsonb_typeof(v) = 'number' then
        r := r || jsonb_build_object(k, round((v #>> '{}')::numeric, 3));
      else
        r := r || jsonb_build_object(k, pg_temp.redondear_coordenadas(v));
      end if;
    end loop;
    return r;
  elsif jsonb_typeof(j) = 'array' then
    select coalesce(jsonb_agg(pg_temp.redondear_coordenadas(e) order by n), '[]'::jsonb)
      into r from jsonb_array_elements(j) with ordinality as x(e, n);
    return r;
  end if;
  return j;
end $f$;
"""


class ReduccionIncompleta(RuntimeError):
    """Después de reducir quedó algo con más de 3 decimales: se deshizo todo."""


def esquemas_de_la_pc(cur: psycopg.Cursor) -> list[str]:
    cur.execute(
        "select nspname from pg_namespace"
        " where nspname !~ '^pg_' and nspname <> 'information_schema' order by 1"
    )
    return [fila[0] for fila in cur.fetchall()]


def _columnas(cur: psycopg.Cursor, esquemas: list[str], tipos: list[str], nombres=None):
    sql = (
        "select c.table_schema, c.table_name, c.column_name"
        " from information_schema.columns c"
        " join information_schema.tables t using (table_schema, table_name)"
        " where t.table_type = 'BASE TABLE' and c.table_schema = any(%s)"
        " and c.data_type = any(%s)"
    )
    args: list = [esquemas, tipos]
    if nombres:
        sql += " and c.column_name = any(%s)"
        args.append(list(nombres))
    cur.execute(sql + " order by 1, 2, 3", args)
    return cur.fetchall()


def _nombre(esquema: str, tabla: str) -> str:
    return f'"{esquema}"."{tabla}"'


def pendientes(cur: psycopg.Cursor, esquemas: list[str]) -> dict[str, int]:
    """Filas con alguna coordenada de más de 3 decimales, por tabla y columna.

    Mira también las columnas `json` (no solo `jsonb`): si alguna tiene
    coordenadas, `reducir` no las toca y esto lo delata.
    """
    resultado: dict[str, int] = {}
    for s, t, c in _columnas(cur, esquemas, ["numeric"], CLAVES):
        cur.execute(f'select count(*) from {_nombre(s, t)} where "{c}" <> round("{c}", 3)')
        if n := cur.fetchone()[0]:
            resultado[f"{s}.{t}.{c}"] = n
    for s, t, c in _columnas(cur, esquemas, ["jsonb", "json"]):
        cur.execute(
            f"select count(*) from {_nombre(s, t)}"
            f' where jsonb_path_exists("{c}"::jsonb, %s) or jsonb_path_exists("{c}"::jsonb, %s)',
            RUTAS,
        )
        if n := cur.fetchone()[0]:
            resultado[f"{s}.{t}.{c}"] = n
    return resultado


def reducir(cur: psycopg.Cursor, esquemas: list[str]) -> dict[str, int]:
    """Redondea a 3 decimales y devuelve cuántas filas cambió en cada lugar.

    No confirma la transacción: eso lo decide quien llama, después de comprobar
    con `pendientes` que no quedó nada.
    """
    cur.execute("set local statement_timeout = 0")
    cur.execute(REDONDEAR)
    cambios: dict[str, int] = {}
    for s, t, c in _columnas(cur, esquemas, ["numeric"], CLAVES):
        cur.execute(
            f'update {_nombre(s, t)} set "{c}" = round("{c}", 3) where "{c}" <> round("{c}", 3)'
        )
        if cur.rowcount:
            cambios[f"{s}.{t}.{c}"] = cur.rowcount
    for s, t, c in _columnas(cur, esquemas, ["jsonb"]):
        cur.execute(
            f'update {_nombre(s, t)} set "{c}" = pg_temp.redondear_coordenadas("{c}")'
            f' where jsonb_path_exists("{c}", %s) or jsonb_path_exists("{c}", %s)',
            RUTAS,
        )
        if cur.rowcount:
            cambios[f"{s}.{t}.{c}"] = cur.rowcount
    return cambios


def aplicar_en(url: str, esquemas: list[str] | None) -> dict[str, int]:
    """Reduce una base en una sola transacción. Si queda algo, la deshace."""
    with psycopg.connect(url) as con:
        with con.transaction(), con.cursor() as cur:
            esquemas = esquemas or esquemas_de_la_pc(cur)
            cambios = reducir(cur, esquemas)
            if quedan := pendientes(cur, esquemas):
                raise ReduccionIncompleta(
                    f"quedaron coordenadas con más de {DECIMALES} decimales: {quedan}."
                    " Se deshizo todo en esta base."
                )
        return cambios


def contar_en(url: str, esquemas: list[str] | None) -> dict[str, int]:
    with psycopg.connect(url) as con, con.cursor() as cur:
        return pendientes(cur, esquemas or esquemas_de_la_pc(cur))


BASES = (("la PC", "SERVICIOS_DB_URL", None), ("Supabase", "SUPABASE_DB_URL", ["public"]))

AFUERA = """
Fuera de las bases también hay coordenadas a 4 decimales. Revisar a mano:
  - Respaldos: hacer uno nuevo (bash infra/respaldos/respaldar.sh) y borrar los
    anteriores al de hoy en C:\\respaldos\\contextapp.
  - Colas v1 de RabbitMQ (historial.q, contexto.q…): borrarlas (S4).
  - Parquet de ml/datos en cada máquina: borrarlos (decisión D).
"""


def hoy_en_lima() -> date:
    return datetime.now(ZoneInfo("America/Lima")).date()


def main(argv: list[str] | None = None, hoy: date | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reducción de coordenadas del 31/12 (ADR 0004)")
    parser.add_argument("--aplicar", action="store_true", help="aplicar: es irreversible")
    parser.add_argument(
        "--antes-de-fecha",
        action="store_true",
        help=f"permite aplicar antes del {FECHA:%d/%m/%Y}; solo para una base de prueba",
    )
    args = parser.parse_args(argv)

    faltan = [v for _, v, _ in BASES if not os.environ.get(v)]
    if faltan:
        print(f"Falta {' y '.join(faltan)}: usar --env-file ../infra/.env", file=sys.stderr)
        return 2

    hoy = hoy or hoy_en_lima()
    if args.aplicar and hoy < FECHA and not args.antes_de_fecha:
        print(
            f"Hoy es {hoy:%d/%m/%Y}: la reducción se aplica desde el {FECHA:%d/%m/%Y}, con el"
            " análisis terminado. No se cambió nada.",
            file=sys.stderr,
        )
        return 2

    if not args.aplicar:
        print("Solo cuenta, no cambia nada. Filas con coordenadas de más de 3 decimales:")
        for nombre, variable, esquemas in BASES:
            quedan = contar_en(os.environ[variable], esquemas)
            print(f"  {nombre}: {sum(quedan.values())} filas")
            for lugar, n in quedan.items():
                print(f"    {lugar}: {n}")
        print("Para aplicar, el 31/12: --aplicar")
        return 0

    for nombre, variable, esquemas in BASES:
        try:
            cambios = aplicar_en(os.environ[variable], esquemas)
        except ReduccionIncompleta as e:
            print(f"{nombre}: {e}", file=sys.stderr)
            return 1
        print(f"{nombre}: {sum(cambios.values())} filas reducidas a {DECIMALES} decimales")
        for lugar, n in cambios.items():
            print(f"    {lugar}: {n}")
    print("Comprobado: no quedó ninguna coordenada con más de 3 decimales en las dos bases.")
    print(AFUERA)
    return 0


if __name__ == "__main__":
    sys.exit(main())
