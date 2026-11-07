"""La copia completa de lo que el estudio tiene de un participante.

`fn_exportar_datos` (el botón de la app) solo alcanza lo que vive en Supabase.
Desde el plan 2.2 el grueso del histórico está en la PC, y el consentimiento
promete una copia de todo. Esto junta las dos partes, cuando alguien la pide:

    cd backend
    uv run --env-file ../infra/.env python -m ingesta_svc.copia --codigo P02 --resumen
    uv run --env-file ../infra/.env python -m ingesta_svc.copia --codigo P02 --salida C:/x/P02.json

`--resumen` solo cuenta y no escribe nada. Lo único que hace en las bases es
leer: la transacción de Supabase termina en rollback.

Las tablas de la PC se descubren en vez de listarse, para que un servicio nuevo
entre solo en la copia. Quedan fuera dos que no agregan datos: la copia cruda de
los sobres (repite lo normalizado, con coordenadas a 4 decimales) y las marcas
de idempotencia. Las coordenadas salen a 3 decimales, igual que en
`fn_exportar_datos`: una copia no deja un historial detallado fuera del servidor.

El archivo tiene datos personales: nunca dentro del repositorio.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql

EXCLUIDAS = {"eventos", "eventos_procesados"}
COLUMNAS_PARTICIPANTE = ("participante_id", "participante")
COLUMNAS_COORDENADA = {"latitud", "longitud"}
CODIGO = re.compile(r"^P[0-9]{2,4}$")
RAIZ_REPO = Path(__file__).resolve().parents[3]


class CopiaInvalida(ValueError):
    """El pedido no se puede atender tal como vino."""


def limpiar_fila(fila: dict[str, Any]) -> dict[str, Any]:
    """Quita el uuid interno y deja las coordenadas a 3 decimales."""
    limpia = {}
    for columna, valor in fila.items():
        if columna in COLUMNAS_PARTICIPANTE:
            continue
        if columna in COLUMNAS_COORDENADA and valor is not None:
            valor = round(float(valor), 3)
        limpia[columna] = valor
    return limpia


def comprobar_destino(salida: Path, raiz: Path = RAIZ_REPO) -> None:
    """Los datos de participantes nunca quedan dentro del repositorio."""
    destino = salida.resolve()
    if destino.is_relative_to(raiz.resolve()):
        raise CopiaInvalida(f"{destino} está dentro del repositorio: elegir otra carpeta")
    if destino.exists():
        raise CopiaInvalida(f"{destino} ya existe: no se sobrescribe")


def _de_supabase(url: str, codigo: str) -> tuple[str, dict[str, Any]]:
    """Reutiliza `fn_exportar_datos`, con la identidad del participante.

    Así la parte de Supabase es la misma que ve desde la app, y no una segunda
    lista de tablas que se pueda desactualizar.
    """
    with psycopg.connect(url) as con, con.cursor() as cur:
        cur.execute("select id::text from public.participantes where codigo = %s", (codigo,))
        fila = cur.fetchone()
        if fila is None:
            raise CopiaInvalida(f"no existe el participante {codigo}")
        uid = fila[0]
        cur.execute("select set_config('request.jwt.claim.sub', %s, true)", (uid,))
        cur.execute(
            "select set_config('request.jwt.claims', %s, true)",
            (json.dumps({"sub": uid, "role": "authenticated"}),),
        )
        cur.execute("select public.fn_exportar_datos()")
        copia = cur.fetchone()[0]
        con.rollback()
    return uid, copia


def _de_la_pc(url: str, uid: str) -> dict[str, list[dict[str, Any]]]:
    tablas: dict[str, list[dict[str, Any]]] = {}
    with psycopg.connect(url) as con, con.cursor() as cur:
        cur.execute(
            "select c.table_schema, c.table_name, c.column_name"
            " from information_schema.columns c"
            " join information_schema.tables t"
            "   on t.table_schema = c.table_schema and t.table_name = c.table_name"
            " where t.table_type = 'BASE TABLE'"
            "   and c.table_schema not in ('pg_catalog', 'information_schema', 'public')"
            "   and c.column_name = any(%s)"
            " order by 1, 2",
            (list(COLUMNAS_PARTICIPANTE),),
        )
        for esquema, tabla, columna in cur.fetchall():
            if tabla in EXCLUIDAS:
                continue
            consulta = sql.SQL("select to_jsonb(t) from {}.{} t where {} = %s::uuid").format(
                sql.Identifier(esquema), sql.Identifier(tabla), sql.Identifier(columna)
            )
            cur.execute(consulta, (uid,))
            filas = [limpiar_fila(f[0]) for f in cur.fetchall()]
            filas.sort(key=lambda f: json.dumps(f, sort_keys=True))
            tablas[f"{esquema}.{tabla}"] = filas
    return tablas


def armar(url_supabase: str, url_pc: str, codigo: str) -> dict[str, Any]:
    if not CODIGO.match(codigo):
        raise CopiaInvalida(f"{codigo!r} no es un código de participante (P01, P02…)")
    uid, nube = _de_supabase(url_supabase, codigo)
    return {
        "generadoEn": datetime.now(UTC).isoformat(),
        "codigo": codigo,
        "enLaNube": nube,
        "enLaPC": _de_la_pc(url_pc, uid),
    }


def resumir(copia: dict[str, Any]) -> dict[str, int]:
    """Solo cuántas filas hay en cada parte, sin ningún dato."""
    conteo: dict[str, int] = {}
    for seccion, valor in copia["enLaNube"].items():
        if isinstance(valor, list):
            conteo[f"nube.{seccion}"] = len(valor)
    conteo["nube.perfil"] = 0 if copia["enLaNube"].get("perfil") is None else 1
    for tabla, filas in copia["enLaPC"].items():
        conteo[f"pc.{tabla}"] = len(filas)
    return conteo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Copia completa de un participante")
    parser.add_argument("--codigo", required=True, help="P01, P02…")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--salida", type=Path, help="archivo JSON, fuera del repositorio")
    grupo.add_argument("--resumen", action="store_true", help="solo contar, sin escribir nada")
    args = parser.parse_args(argv)

    faltan = [v for v in ("SUPABASE_DB_URL", "SERVICIOS_DB_URL") if not os.environ.get(v)]
    if faltan:
        print(f"Falta {' y '.join(faltan)}: usar --env-file ../infra/.env", file=sys.stderr)
        return 2
    try:
        if args.salida:
            comprobar_destino(args.salida)
        copia = armar(os.environ["SUPABASE_DB_URL"], os.environ["SERVICIOS_DB_URL"], args.codigo)
    except CopiaInvalida as e:
        print(e, file=sys.stderr)
        return 2

    for parte, n in resumir(copia).items():
        print(f"{parte}: {n}")
    if args.salida:
        with args.salida.open("x", encoding="utf-8") as archivo:
            json.dump(copia, archivo, ensure_ascii=False, indent=2)
        print(f"Copia en {args.salida}. Entregarla y borrarla: tiene datos personales.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
