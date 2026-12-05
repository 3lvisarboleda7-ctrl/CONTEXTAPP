"""Extrae solo agregados para el reporte visual (sin coordenadas ni UUID).

Lee Supabase real (identidad, consentimientos, perfil, ubicaciones,
simulacros) y el Postgres de la PC (histórico). Todo en solo lectura.
Guarda un JSON con tablas pequeñas en la carpeta de salida.

Las consultas de movilidad (GEOMETRICAS) usan las coordenadas, pero solo
dentro de la base: Postgres calcula distancias y estados, y de ahí salen
kilómetros, metros y categorías, nunca un punto. Lo vigilan
test_participantes.py (ninguna coordenada en el select principal) y
participantes.revisar_privacidad() (ningún número negativo en esas tablas).
"""

from __future__ import annotations

import csv
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import participantes as pa
import psycopg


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

# ---- Movilidad (pedido del 12/11) -------------------------------------------
# Las mismas reglas que el resto del sistema, escritas en SQL para que las
# coordenadas no salgan de la base:
# - VELOCIDAD_MAX_MS: paradas_svc.deteccion.quitar_saltos() (~200 km/h).
# - RADIO_LUGAR_M: ml/contextapp_ml/features.py (en_lugar_habitual), que es
#   también el radio de las paradas.
# - La ubicación de una apertura es el último punto de los 15 min previos
#   (regla M15, decisión K), como en el entrenamiento.
VELOCIDAD_MAX_MS = 55.0
RADIO_LUGAR_M = 65.0


def _metros(la1: str, lo1: str, la2: str, lo2: str) -> str:
    """Haversine en metros, en SQL: la fórmula de paradas_svc.deteccion.distancia_m().

    El tope en 1 del asin va como (1 + s − |1 − s|) / 2 y no con least(): en
    Postgres least(1, NULL) es 1, así que el primer punto del día (sin anterior)
    sumaba media vuelta al mundo (20 015 km) en vez de nada (12/11).
    """
    s = (f"sqrt(power(sin(radians({la2} - {la1}) / 2), 2)"
         f" + cos(radians({la1})) * cos(radians({la2})) * power(sin(radians({lo2} - {lo1}) / 2), 2))")
    return f"(2 * 6371000.0 * asin((1.0 + {s} - abs(1.0 - {s})) / 2))"


# Puntos limpios y clasificados, compartidos por las tres consultas de movilidad:
# 1. una muestra por instante, como paradas_svc.almacen.recalcular();
# 2. sin los saltos del GPS: fuera el punto al que se llega y del que se sale a
#    más de VELOCIDAD_MAX_MS, por participante y sin cortar en la medianoche,
#    como ml/contextapp_ml/limpieza.quitar_saltos(): la ubicación de una
#    apertura tiene que ser la misma con que se entrena el modelo. (paradas_svc
#    limpia día por día; solo difiere con un salto justo al cambiar de día.) Se
#    conservan el primer y el último punto de cada participante;
# 3. estado de cada punto: el lugar habitual más cercano a RADIO_LUGAR_M o menos
#    (casa, trabajo u otro_lugar); si no, «parada» si cae dentro de una parada
#    de ese día; si no, «transito».
_GEO = f"""
    with crudos as (
        select distinct on (participante_id, capturado_en)
               participante_id, dia, capturado_en,
               latitud::float8 as la, longitud::float8 as lo
          from paradas.puntos
         order by participante_id, capturado_en, evento_id),
    vecinos as (
        select c.*,
               lag(la) over w as la_a, lag(lo) over w as lo_a, lag(capturado_en) over w as t_a,
               lead(la) over w as la_d, lead(lo) over w as lo_d, lead(capturado_en) over w as t_d
          from crudos c
        window w as (partition by participante_id order by capturado_en)),
    limpios as (
        select participante_id, dia, capturado_en, la, lo
          from vecinos
         where t_a is null or t_d is null
            or {_metros("la_a", "lo_a", "la", "lo")}
               / extract(epoch from capturado_en - t_a)::float8 <= {VELOCIDAD_MAX_MS}
            or {_metros("la", "lo", "la_d", "lo_d")}
               / extract(epoch from t_d - capturado_en)::float8 <= {VELOCIDAD_MAX_MS}),
    puntos as (
        select l.*, g.lugar_id, p.p_la, p.p_lo,
               case when g.tipo in ('casa', 'trabajo') then g.tipo
                    when g.tipo is not null then 'otro_lugar'
                    when p.p_la is not null then 'parada'
                    else 'transito' end as estado
          from limpios l
          left join lateral (
              select x.lugar_id, x.tipo
                from paradas.lugares x
               where x.participante_id = l.participante_id
                 and {_metros("l.la", "l.lo", "x.latitud::float8", "x.longitud::float8")} <= {RADIO_LUGAR_M}
               order by {_metros("l.la", "l.lo", "x.latitud::float8", "x.longitud::float8")}, x.lugar_id
               limit 1) g on true
          left join lateral (
              select y.latitud::float8 as p_la, y.longitud::float8 as p_lo
                from paradas.paradas y
               where y.participante_id = l.participante_id and y.dia = l.dia
                 and l.capturado_en between y.inicio and y.fin
               order by y.inicio
               limit 1) p on true)"""

GEOMETRICAS = {
    # Por participante y día. km: dentro de una parada el punto pasa al centro de
    # la parada, para que el ruido del GPS de quien está quieto no sume; entre
    # dos puntos con un hueco cuenta la línea recta (es un mínimo). radio_m:
    # radio de giro del día (González et al., 2008). lugares: lugares habituales
    # visitados. entropia: en bits, sobre los puntos en lugares habituales
    # (Saeb et al., 2015); nula si no visitó ninguno.
    "movilidad_dia": _GEO + f""",
    trayecto as (
        select participante_id, dia, capturado_en, la, lo, lugar_id,
               coalesce(p_la, la) as t_la, coalesce(p_lo, lo) as t_lo
          from puntos),
    pasos as (
        select t.*, lag(t_la) over w as a_la, lag(t_lo) over w as a_lo
          from trayecto t
        window w as (partition by participante_id, dia order by capturado_en)),
    centro as (
        select participante_id, dia, avg(la) as c_la, avg(lo) as c_lo
          from limpios group by 1, 2),
    reparto as (
        select participante_id, dia, lugar_id, count(*)::float8 as n
          from puntos where lugar_id is not null group by 1, 2, 3),
    entropia as (
        select participante_id, dia, greatest(0.0, -sum(n / tot * ln(n / tot)) / ln(2)) as bits
          from (select r.*, sum(n) over (partition by participante_id, dia) as tot from reparto r) q
         group by 1, 2)
    select s.participante_id::text as id, s.dia,
           count(*)::int as puntos,
           count(distinct extract(hour from s.capturado_en at time zone 'America/Lima'))::int as horas_gps,
           round((coalesce(sum({_metros("s.a_la", "s.a_lo", "s.t_la", "s.t_lo")}), 0) / 1000)::numeric, 1)::float
               as km,
           round(sqrt(avg(power({_metros("s.la", "s.lo", "c.c_la", "c.c_lo")}, 2)))::numeric, -1)::float as radio_m,
           count(distinct s.lugar_id)::int as lugares,
           round(max(e.bits)::numeric, 2)::float as entropia
      from pasos s
      join centro c on c.participante_id = s.participante_id and c.dia = s.dia
      left join entropia e on e.participante_id = s.participante_id and e.dia = s.dia
     group by 1, 2""",
    # Dónde está cada participante a cada hora: puntos por estado.
    "estado_hora": _GEO + """
    select participante_id::text as id, dia,
           extract(hour from capturado_en at time zone 'America/Lima')::int as hora,
           estado, count(*)::int as n
      from puntos
     group by 1, 2, 3, 4""",
    # Dónde se abre cada app: el estado del último punto de los 15 min previos.
    # Con el día (en Lima), para que participantes.py cuente solo del día 1 al 30:
    # la app guarda lo de antes del primer envío y el servidor lo acepta.
    # Puntos y aperturas en una sola línea de tiempo por participante: cada
    # punto abre un tramo, y cada apertura toma el punto que abrió el suyo. Un
    # punto a la misma hora que la apertura va antes (cuenta, como en M15).
    "aperturas_lugar": _GEO + """,
    linea as (
        select participante_id, capturado_en as t, 0 as orden, estado, null::boolean as es_critica
          from puntos
        union all
        select participante_id, abierta_en, 1, null, es_critica
          from ingesta.usos where origen = 'real'),
    tramos as (
        select l.*, count(*) filter (where orden = 0)
                        over (partition by participante_id order by t, orden) as tramo
          from linea l),
    ultimo as (
        select participante_id, t, orden, es_critica,
               first_value(t) over v as t_punto, first_value(estado) over v as estado_punto
          from tramos
        window v as (partition by participante_id, tramo order by t, orden))
    select participante_id::text as id, (t at time zone 'America/Lima')::date as dia, es_critica,
           case when estado_punto is null or t - t_punto > interval '15 minutes' then 'sin_ubicacion'
                else estado_punto end as estado,
           count(*)::int as n
      from ultimo
     where orden = 1
     group by 1, 2, 3, 4""",
}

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
    **GEOMETRICAS,
}


# ---- Prueba de campo del launcher (dev) --------------------------------------
# Corre en las cuentas de prueba del proyecto dev (decisión J), con infra/.env.dev.
# Sus códigos son los de dev, no los de la base real.
DEV = {
    "campo_dia": """
        select p.codigo, ((e.sobre->>'time')::timestamptz at time zone 'America/Lima')::date as dia,
               e.sobre->'data'->>'modo' as modo, e.sobre->'data'->>'nivel' as nivel, count(*)::int as n
        from public.eventos_entrada e join public.participantes p on p.id = e.participante_id
        where e.tipo = 'pe.uni.contextapp.riesgo.evaluado.v1'
        group by 1, 2, 3, 4 order by 1, 2""",
    "campo_latencia": """
        select count(*)::int as n,
               percentile_cont(0.5) within group (order by (sobre->'data'->>'latenciaMs')::numeric) as mediana,
               percentile_cont(0.95) within group (order by (sobre->'data'->>'latenciaMs')::numeric) as p95,
               max((sobre->'data'->>'latenciaMs')::numeric) as maximo
        from public.eventos_entrada where tipo = 'pe.uni.contextapp.riesgo.evaluado.v1'""",
    "campo_modelos": """
        select p.codigo, m.version, m.umbral_medio, m.umbral_alto,
               (m.publicado_en at time zone 'America/Lima')::date as publicado
        from public.modelos m join public.participantes p on p.id = m.participante_id
        where m.vigente order by 1""",
    "campo_respuestas": """
        select (sobre->'data'->>'fuiYo')::boolean as fui_yo, count(*)::int as n
        from public.eventos_entrada where tipo = 'pe.uni.contextapp.riesgo.confirmado.v1'
        group by 1""",
}

# Columnas de cada CSV de la corrida de ml/ que pasan al reporte (participantes.ESQUEMA).
CSV_MODELOS = {
    "modelos_validez": ("validez.csv", ("codigo", "cobertura", "dias_con_datos", "motivo", "valido")),
    "modelos_seleccion": ("seleccion.csv", ("algoritmo", "auc_validacion", "calibracion", "codigo", "grupo")),
    "modelos_metricas": ("metricas.csv", tuple(sorted(pa.ESQUEMA["modelos_metricas"]))),
    # Solo con `pipeline --analisis`: caída de AUC al permutar cada variable y cada bloque.
    "modelos_importancias": ("importancias.csv", tuple(sorted(pa.ESQUEMA["modelos_importancias"]))),
    # Desde el 05/12: lo que costó cada dueño, para la escala a 1000 usuarios.
    "modelos_tiempos": ("tiempos.csv", tuple(sorted(pa.ESQUEMA["modelos_tiempos"]))),
    # Solo si se corrió contextapp_ml.regla_ubicacion sobre esta misma corrida.
    "modelos_regla": ("regla_ubicacion/resumen.csv", tuple(sorted(pa.ESQUEMA["modelos_regla"]))),
    "modelos_regla_dueno": ("regla_ubicacion/por_dueno.csv", tuple(sorted(pa.ESQUEMA["modelos_regla_dueno"]))),
    # Solo si se corrió contextapp_ml.correlaciones sobre esta misma corrida: agregados por par, sin Pxx.
    "modelos_correlacion": ("correlaciones/por_par.csv", tuple(sorted(pa.ESQUEMA["modelos_correlacion"]))),
}


def _valor(texto: str | None):
    """Del CSV de pandas: vacío → None, True/False → bool, número → int o float, el resto, texto."""
    if texto is None or texto == "":
        return None
    if texto in ("True", "False"):
        return texto == "True"
    try:
        n = float(texto)
    except ValueError:
        return texto
    return int(n) if n.is_integer() and "." not in texto and "e" not in texto.lower() else n


# Las corridas de ml/ que pueden llegar al reporte, por el prefijo de su carpeta (PIPELINE_JUAN):
# los controles, el ensayo del corte (03/12) y la oficial (06/12). Las de campo (campo_*) eligen
# el modelo de la prueba de campo con otro criterio y no son resultados del estudio.
CORRIDAS = ("control", "ensayo", "oficial")


def leer_modelos(corridas: Path) -> dict[str, list]:
    """La última corrida de ml/ (control, ensayo u oficial), solo con métricas por Pxx.

    Lee los CSV que deja contextapp_ml.pipeline en ml/datos/corridas/<tipo>_*,
    fuera de git. Gana la que sigue la regla de validez del plan (`validez_plan`)
    sobre una exploratoria, aunque la exploratoria sea más nueva; entre las del
    mismo tipo, la de corte más reciente, y con el mismo corte, la última escrita.
    Sin corridas devuelve {}: el reporte omite la sección. De las métricas pasan
    solo validación y prueba con impostores cruzados.
    """
    candidatas = []
    # El prefijo se compara exacto: en Windows, glob("ensayo_*") encuentra también ENSAYO_x, y su
    # «ENSAYO» lo rechazaría la lista blanca y detendría la extracción.
    for c in (sorted(corridas.iterdir()) if corridas.is_dir() else []):
        if c.name.split("_", 1)[0] not in CORRIDAS or "_" not in c.name:
            continue
        if (c / "corrida.json").is_file() and (c / "metricas.csv").is_file():
            corrida = json.loads((c / "corrida.json").read_text(encoding="utf-8"))
            if not corrida.get("corte"):
                continue
            candidatas.append((corrida.get("estado_muestra") == "validez_plan", str(corrida["corte"]),
                               (c / "metricas.csv").stat().st_mtime, c, corrida))
    if not candidatas:
        return {}
    *_, carpeta, corrida = max(candidatas, key=lambda x: x[:3])
    out: dict[str, list] = {"modelos_corrida": [{"corte": corrida["corte"],
                                                 "estado_muestra": corrida.get("estado_muestra") or "desconocido",
                                                 "corrida": carpeta.name.split("_", 1)[0]}]}
    for tabla, (archivo, columnas) in CSV_MODELOS.items():
        ruta = carpeta / archivo
        if not ruta.is_file():
            out[tabla] = []
            continue
        with ruta.open(encoding="utf-8", newline="") as f:
            out[tabla] = [{k: _valor(r.get(k)) for k in columnas} for r in csv.DictReader(f)]
    out["modelos_metricas"] = [r for r in out["modelos_metricas"]
                               if r["conjunto"] in ("validacion", "prueba_cruzados")]
    # La regla también se mide en los simulacros (prueba_A y prueba_B); el reporte compara solo
    # con impostores cruzados, y «prueba_A» no pasaría la forma de «conjunto».
    for tabla in ("modelos_regla", "modelos_regla_dueno"):
        out[tabla] = [r for r in out[tabla] if r["conjunto"] == "prueba_cruzados"]
    # De las importancias, solo las del modelo elegido de cada dueño: las de los otros 20
    # candidatos no se reportan y harían el datos.json mucho más grande.
    elegidos = {(r["codigo"], r["grupo"], r["algoritmo"]) for r in out["modelos_seleccion"]}
    out["modelos_importancias"] = [r for r in out["modelos_importancias"]
                                   if (r["codigo"], r["grupo"], r["algoritmo"]) in elegidos]
    print(f"modelos: {carpeta.name}, {len(out['modelos_metricas'])} métricas")
    return out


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

    datos.update(leer_modelos(raiz / "ml" / "datos" / "corridas"))

    env_dev = raiz / "infra" / ".env.dev"
    if env_dev.is_file():
        url_dev = leer_env(env_dev).get("SUPABASE_DB_URL")
        try:
            with psycopg.connect(url_dev, connect_timeout=20) as con:
                con.read_only = True
                with con.cursor() as cur:
                    for k, sql in DEV.items():
                        datos[k] = filas(cur, sql)
                        print(f"dev {k}: {len(datos[k])}")
        except psycopg.Error as e:
            # Sin la prueba de campo el reporte sigue: la sección se omite.
            print(f"dev: sin conexión ({type(e).__name__}); se omite la prueba de campo")
            for k in DEV:
                datos.pop(k, None)

    # Cambia el UUID por el código Pxx antes de escribir nada a disco, y falla
    # si queda un UUID, una coordenada o el hash de una app (participantes.py).
    pa.anonimizar(datos)

    salida.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print("ok", salida)


if __name__ == "__main__":
    main()
