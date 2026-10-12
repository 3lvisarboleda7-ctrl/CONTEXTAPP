#!/usr/bin/env python3
"""Corre las consultas de los paneles contra un Postgres de verdad.

Un panel de Grafana con un error de SQL no falla al provisionarse: aparece en
el tablero con un aspa roja y, si nadie lo abre ese día, nadie se entera. Esto
lo detecta antes.

    bash infra/grafana/dashboards/verificar.sh

Hace dos cosas:

1. Sustituye los macros de Grafana ($__timeFilter, $variable) por equivalentes
   reales, crea el esquema `calidad` con datos sintéticos y ejecuta cada
   consulta de Postgres.
2. Comprueba que cada métrica que citan los paneles de Prometheus EXISTE con
   ese nombre exacto. `prometheus_client` le agrega `_total` al nombre de todo
   Counter al exponerlo, así que una consulta a `contextapp_eventos_procesados`
   no encuentra nada: la serie se llama `contextapp_eventos_procesados_total`.
   Un panel así sale vacío y parece "no hay datos todavía".

No comprueba que el panel se vea bien: comprueba que lo que pide existe.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import psycopg

AQUI = Path(__file__).resolve().parent

# Lo que Grafana reemplaza en tiempo de consulta.
MACROS = {
    r"\$__timeFilter\((\w+(?:\.\w+)?)\)": r"\1 between current_date - 30 and current_date",
    r"\$umbral": "70",
}

# Datos sintéticos: 3 participantes con tres historias distintas, que son las
# tres que el panel tiene que distinguir.
SEMILLA = """
drop schema if exists calidad cascade;
create schema calidad;

create table calidad.cobertura_diaria (
  participante uuid not null, dia date not null,
  ventanas integer not null default 0, eventos integer not null default 0,
  primary key (participante, dia)
);
create table calidad.alertas_enviadas (
  participante uuid not null, dia date not null, codigo text not null,
  enviada_en timestamptz not null default now(),
  primary key (participante, dia, codigo)
);
create table calidad.ventanas_vistas (
  participante uuid not null, dia date not null,
  ventana smallint not null check (ventana between 0 and 95),
  primary key (participante, dia, ventana)
);

-- P01: captura sana, 30 dias al 90 %.
insert into calidad.cobertura_diaria (participante, dia, ventanas, eventos)
select '11111111-1111-1111-1111-111111111111', current_date - g, 86, 300
from generate_series(0, 29) g;

-- P02: se le rompio la captura hace 3 dias. Es el caso que el panel existe
-- para encontrar.
insert into calidad.cobertura_diaria (participante, dia, ventanas, eventos)
select '22222222-2222-2222-2222-222222222222', current_date - g, 80, 280
from generate_series(3, 29) g;

-- P03: siempre al limite, nunca llega al umbral.
insert into calidad.cobertura_diaria (participante, dia, ventanas, eventos)
select '33333333-3333-3333-3333-333333333333', current_date - g, 52, 150
from generate_series(0, 29) g;

insert into calidad.alertas_enviadas (participante, dia, codigo) values
  ('22222222-2222-2222-2222-222222222222', current_date - 1, 'sin_datos'),
  ('33333333-3333-3333-3333-333333333333', current_date - 1, 'cobertura_baja');
"""


def series_expuestas() -> set[str]:
    """Los nombres de serie que el backend expone de verdad.

    No se raspa `generate_latest()`: un Counter CON etiquetas no aparece ahi
    hasta que alguien llama a `.labels(...)`, asi que una metrica recien
    importada se veria como inexistente. Se leen los objetos de metrica y se
    aplica la regla de nombres de prometheus_client:

        Counter    -> <nombre>_total
        Gauge      -> <nombre>
        Histogram  -> <nombre>_bucket, _sum, _count
    """
    from contextapp_comun import observabilidad as obs

    nombres: set[str] = set()
    for valor in vars(obs).values():
        base = getattr(valor, "_name", None)
        tipo = getattr(valor, "_type", None)
        if not base or not tipo:
            continue
        if tipo == "counter":
            nombres.add(f"{base}_total")
        elif tipo == "histogram":
            nombres.update({f"{base}_bucket", f"{base}_sum", f"{base}_count"})
        else:
            nombres.add(base)
    return nombres


def metricas_citadas(doc: dict) -> set[str]:
    """Los nombres que los paneles de Prometheus piden."""
    citadas = set()
    for panel in doc.get("panels", []):
        for t in panel.get("targets", []):
            if expr := t.get("expr"):
                citadas.update(re.findall(r"\bcontextapp_[a-z_]+\b", expr))
    return citadas


def expandir(sql: str) -> str:
    for patron, reemplazo in MACROS.items():
        sql = re.sub(patron, reemplazo, sql)
    return sql


def main() -> int:
    url = os.getenv("PGURL")
    if not url:
        sys.exit("Falta PGURL. Usar: bash infra/grafana/dashboards/verificar.sh")

    tableros = sorted(AQUI.glob("*.json"))
    if not tableros:
        sys.exit("No hay ningún tablero que verificar")

    fallos: list[str] = []
    with psycopg.connect(url, autocommit=True) as con:
        with con.cursor() as cur:
            cur.execute(SEMILLA)
        print("esquema `calidad` creado con 3 participantes sintéticos\n")

        for tablero in tableros:
            doc = json.loads(tablero.read_text("utf-8"))
            print(f"{tablero.name}: {doc['title']}")

            for panel in doc.get("panels", []):
                for t in panel.get("targets", []):
                    sql = t.get("rawSql")
                    if not sql:
                        continue  # es de Prometheus, no de Postgres
                    titulo = panel.get("title", "(sin titulo)")
                    try:
                        with con.cursor() as cur:
                            cur.execute(expandir(sql))
                            filas = cur.fetchall()
                            cols = [d.name for d in cur.description]
                    except Exception as e:
                        print(f"  FALLA  {titulo}")
                        print(f"         {type(e).__name__}: {e}")
                        fallos.append(titulo)
                        continue

                    if not filas:
                        # Con los datos sintéticos, toda consulta debería
                        # devolver algo: cero filas significa que el panel va a
                        # salir vacío y nadie sabrá si es un bug o no hay datos.
                        print(f"  VACÍA  {titulo} — devuelve 0 filas")
                        fallos.append(f"{titulo} (0 filas)")
                        continue

                    print(f"  ok     {titulo}: {len(filas)} fila(s), {cols}")

    # --- Prometheus: que los nombres existan ---------------------------------
    print("\nmétricas de Prometheus")
    expuestas = series_expuestas()
    for tablero in tableros:
        doc = json.loads(tablero.read_text("utf-8"))
        for nombre in sorted(metricas_citadas(doc)):
            if nombre in expuestas:
                print(f"  ok     {nombre}")
            elif f"{nombre}_total" in expuestas:
                print(f"  FALLA  {nombre} — es un Counter: la serie se llama "
                      f"{nombre}_total")
                fallos.append(f"{nombre} (falta _total)")
            else:
                print(f"  FALLA  {nombre} — ningún servicio expone esa métrica")
                fallos.append(f"{nombre} (no existe)")

    print()
    if fallos:
        print(f"{len(fallos)} consulta(s) con problemas:")
        for f in fallos:
            print(f"  - {f}")
        return 1
    print("Todas las consultas de los paneles corren y devuelven datos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
