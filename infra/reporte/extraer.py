"""Extrae solo agregados para el reporte visual (sin coordenadas ni UUID).

Lee Supabase real (identidad, consentimientos, perfil, ubicaciones,
simulacros) y el Postgres de la PC (histórico). Todo en solo lectura.
Guarda un JSON con tablas pequeñas en la carpeta de salida.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg

import participantes as pa


def leer_env(ruta: Path) -> dict[str, str]:
    env = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            k, v = linea.split("=", 1)
            env[k.strip()] = v.strip().strip('"')
    return env


def filas(cur, sql, params=None):
    cur.execute(sql, params or ())
    cols = [d.name for d in cur.description]
    out = []
    for r in cur.fetchall():
        d = {}
        for c, v in zip(cols, r):
            if hasattr(v, "isoformat"):
                v = v.isoformat()
            elif v is not None and type(v).__name__ == "Decimal":
                v = float(v)
            d[c] = v
        out.append(d)
    return out


LIMA = "America/Lima"

SUPABASE = {
    "participantes": """
        select p.id::text as id, p.codigo, p.flavor, p.modelo_celular,
               p.version_android,
               (p.creado_en at time zone 'America/Lima')::date as creado,
               (p.inicio_recoleccion at time zone 'America/Lima')::date as inicio,
               p.retirado_en is not null as retirado,
               (select string_agg(distinct c.version_texto, ',')
                  from public.consentimientos c
                 where c.participante_id = p.id and c.revocado_en is null) as consentimiento,
               exists (select 1 from public.perfil_participante f
                        where f.participante_id = p.id) as tiene_perfil
          from public.participantes p
         order by p.codigo""",
    # Solo conteos por categoría: con n pequeño no se cruza con el código.
    "perfil_edad": """
        select rango_edad::text as valor, count(*)::int as n
          from public.perfil_participante group by 1 order by 1""",
    "perfil_civil": """
        select estado_civil::text as valor, count(*)::int as n
          from public.perfil_participante group by 1 order by 1""",
    "perfil_ingresos": """
        select rango_ingresos::text as valor, count(*)::int as n
          from public.perfil_participante group by 1 order by 1""",
    "perfil_ocupacion": """
        select ocupacion::text as valor, count(*)::int as n
          from public.perfil_participante group by 1 order by 1""",
    "ubicaciones_dia": """
        select u.participante_id::text as id,
               (u.capturado_en at time zone 'America/Lima')::date as dia,
               count(*)::int as n
          from public.ubicaciones u
         where u.origen = 'real'
         group by 1, 2 order by 1, 2""",
    "simulacros": """
        select escenario, count(*)::int as n from public.simulacros group by 1""",
    # Por participante: cuántos simulacros hizo, de qué escenario y cuánto duraron.
    "simulacros_part": """
        select participante_id::text as id, escenario, count(*)::int as n,
               coalesce(sum(extract(epoch from terminado_en - iniciado_en)) / 60, 0)::float as minutos
          from public.simulacros group by 1, 2""",
    # El catálogo es público (el mismo para todos): da el nombre de cada paquete.
    "catalogo": """
        select paquete, nombre, categoria, es_critica from public.catalogo_apps""",
    "outbox": """
        select count(*)::int as total,
               count(*) filter (where publicado_en is null)::int as pendientes
          from public.eventos_entrada""",
}

PC = {
    "eventos_tipo_dia": """
        select participante_id::text as id, tipo,
               (coalesce((sobre->>'time')::timestamptz, recibido_en)
                  at time zone 'America/Lima')::date as dia,
               count(*)::int as n
          from ingesta.eventos
         where sobre->>'origen' = 'real'
         group by 1, 2, 3 order by 3""",
    "eventos_origen": """
        select coalesce(sobre->>'origen', '?') as origen, count(*)::int as n,
               min(recibido_en) as primero, max(guardado_en) as ultimo_guardado
          from ingesta.eventos group by 1""",
    "cobertura": """
        select participante::text as id, dia, ventanas, eventos
          from calidad.cobertura_diaria order by dia""",
    "alertas": """
        select codigo, count(*)::int as n from calidad.alertas_enviadas group by 1""",
    "usos_hora": """
        select extract(isodow from abierta_en at time zone 'America/Lima')::int as dow,
               extract(hour from abierta_en at time zone 'America/Lima')::int as hora,
               count(*)::int as n,
               count(*) filter (where es_critica)::int as criticas
          from ingesta.usos where origen = 'real'
           -- Solo días completos: el promedio por día no admite el de hoy a medias.
           and (abierta_en at time zone 'America/Lima')::date
               < (now() at time zone 'America/Lima')::date
         group by 1, 2""",
    "usos_categoria": """
        select categoria, es_critica, count(*)::int as n,
               sum(duracion_s)::bigint as segundos
          from ingesta.usos where origen = 'real'
         group by 1, 2 order by 3 desc""",
    "usos_participante": """
        select participante_id::text as id, count(*)::int as aperturas,
               count(*) filter (where es_critica)::int as criticas,
               count(*) filter (where latitud is not null)::int as con_gps,
               count(distinct (abierta_en at time zone 'America/Lima')::date)::int as dias
          from ingesta.usos where origen = 'real'
         group by 1""",
    # Regla de M15: hay ubicación si llegó un punto GPS en los 15 min previos.
    "gps_en_aperturas": """
        select u.participante_id::text as id, u.es_critica,
               count(*)::int as aperturas,
               count(*) filter (where exists (
                   select 1 from paradas.puntos p
                    where p.participante_id = u.participante_id
                      and p.capturado_en between u.abierta_en - interval '15 minutes'
                                             and u.abierta_en))::int as con_gps
          from ingesta.usos u where u.origen = 'real'
         group by 1, 2""",
    "usos_posicion": """
        select least(posicion_en_sesion, 10) as posicion, es_critica,
               count(*)::int as n
          from ingesta.usos where origen = 'real'
         group by 1, 2""",
    "sesiones": """
        select participante_id::text as id, duracion_s, apps_abiertas,
               apps_criticas_abiertas,
               (iniciada_en at time zone 'America/Lima')::date as dia
          from ingesta.sesiones
         where origen = 'real' and duracion_s is not null""",
    "movimiento": """
        select actividad, count(*)::int as n
          from ingesta.movimiento where origen = 'real' and transicion = 'entro'
         group by 1 order by 2 desc""",
    "movimiento_todo": """
        select actividad, transicion, count(*)::int as n
          from ingesta.movimiento where origen = 'real' group by 1, 2""",
    "celular": """
        select participante_id::text as id,
               (capturado_en at time zone 'America/Lima')::date as dia,
               count(*)::int as muestras, avg(bateria_pct)::float as bateria,
               avg(case when cargando then 1 else 0 end)::float as cargando,
               avg(case when ahorro_energia then 1 else 0 end)::float as ahorro
          from ingesta.celular where origen = 'real'
         group by 1, 2""",
    "red": """
        select red, count(*)::int as n from ingesta.celular
         where origen = 'real' group by 1 order by 2 desc""",
    "lugares": """
        select participante_id::text as id, tipo, count(*)::int as n
          from paradas.lugares group by 1, 2""",
    "paradas_dia": """
        select participante_id::text as id, dia, count(*)::int as paradas,
               sum(duracion_s)::bigint as segundos
          from paradas.paradas group by 1, 2""",
    # ---- Por participante (pedido del docente el 10/11) -------------------
    "usos_hora_part": """
        select participante_id::text as id,
               extract(isodow from abierta_en at time zone 'America/Lima')::int as dow,
               extract(hour from abierta_en at time zone 'America/Lima')::int as hora,
               count(*)::int as n,
               count(*) filter (where es_critica)::int as criticas
          from ingesta.usos where origen = 'real'
           and (abierta_en at time zone 'America/Lima')::date
               < (now() at time zone 'America/Lima')::date
         group by 1, 2, 3""",
    "usos_dia_part": """
        select participante_id::text as id,
               (abierta_en at time zone 'America/Lima')::date as dia,
               count(*)::int as n,
               count(*) filter (where es_critica)::int as criticas,
               sum(duracion_s)::bigint as segundos
          from ingesta.usos where origen = 'real'
         group by 1, 2""",
    # Solo el nombre de las apps del catálogo: las demás llegan como hash con
    # sal y aquí quedan en NULL («fuera del catálogo»); el hash no sale de la base.
    "apps_part": """
        select participante_id::text as id, paquete,
               (abierta_en at time zone 'America/Lima')::date >= %(desde)s as desde_catalogo,
               count(*)::int as n,
               count(*) filter (where es_critica)::int as criticas,
               sum(duracion_s)::bigint as segundos
          from ingesta.usos where origen = 'real'
         group by 1, 2, 3""",
    # Uso de cada app del catálogo por hora del día, para ver a qué hora se usa qué.
    "apps_hora_part": """
        select participante_id::text as id, paquete,
               extract(hour from abierta_en at time zone 'America/Lima')::int as hora,
               count(*)::int as n, sum(duracion_s)::bigint as segundos
          from ingesta.usos where origen = 'real' and paquete is not null
           and (abierta_en at time zone 'America/Lima')::date >= %(desde)s
         group by 1, 2, 3""",
    "apps_distintas": """
        select participante_id::text as id,
               count(distinct coalesce(paquete, paquete_hash))::int as apps
          from ingesta.usos where origen = 'real' group by 1""",
    "categoria_part": """
        select participante_id::text as id, categoria, count(*)::int as n,
               count(*) filter (where es_critica)::int as criticas
          from ingesta.usos where origen = 'real' group by 1, 2""",
    "movimiento_part": """
        select participante_id::text as id, actividad, count(*)::int as n
          from ingesta.movimiento where origen = 'real' and transicion = 'entro'
         group by 1, 2""",
    "ultimo_envio": """
        select participante_id::text as id, max(recibido_en) as recibido,
               max((sobre->>'time')::timestamptz) as ocurrido
          from ingesta.eventos where sobre->>'origen' = 'real' group by 1""",
    "tamano": """
        select pg_size_pretty(pg_database_size(current_database())) as base,
               pg_database_size(current_database())::bigint as bytes""",
}


def main() -> None:
    raiz = Path(sys.argv[1])
    salida = Path(sys.argv[2])
    env = leer_env(raiz / "infra" / ".env")
    # Umbrales REPORTE_* de infra/.env; una variable de entorno del mismo nombre
    # manda sobre el archivo (p. ej. REPORTE_HORAS_SIN_ENVIO=48 bash generar.sh).
    P = pa.parametros({**env, **os.environ})
    print("parametros:", ", ".join(f"{k}={v}" for k, v in P.items()))
    datos: dict[str, object] = {
        "parametros": P,
        # Hora de la extracción: la usan el PDF y el cuaderno en vez de la suya.
        "extraido_en": datetime.now(ZoneInfo(LIMA)).isoformat(timespec="seconds"),
    }

    with psycopg.connect(env["SUPABASE_DB_URL"], connect_timeout=20) as con:
        con.read_only = True
        with con.cursor() as cur:
            for k, sql in SUPABASE.items():
                datos[k] = filas(cur, sql)
                print(f"supabase {k}: {len(datos[k])}")
            datos["supabase_tamano"] = filas(
                cur, "select pg_database_size(current_database())::bigint as bytes")

    with psycopg.connect(env["SERVICIOS_DB_URL"], connect_timeout=20) as con:
        con.read_only = True
        with con.cursor() as cur:
            for k, sql in PC.items():
                try:
                    datos[k] = filas(cur, sql, {"desde": P["catalogo_desde"]} if "%(desde)s" in sql else None)
                except psycopg.Error as e:
                    con.rollback()
                    print(f"pc {k}: ERROR {e}")
                    datos[k] = []
                    continue
                print(f"pc {k}: {len(datos[k])}")

    # Cambia el UUID por el código Pxx antes de escribir nada a disco.
    codigos = {p["id"]: p["codigo"] for p in datos["participantes"]}
    for k, v in datos.items():
        if isinstance(v, list):
            for fila in v:
                if "id" in fila and k != "participantes":
                    fila["codigo"] = codigos.get(fila.pop("id"), "?")
    for p in datos["participantes"]:
        p.pop("id")

    salida.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print("ok", salida)


if __name__ == "__main__":
    main()
