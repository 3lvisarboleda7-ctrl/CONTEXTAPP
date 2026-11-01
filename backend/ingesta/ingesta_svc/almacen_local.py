"""El histórico en la PC del equipo (PLAN §8.5, versión 2.2).

Con 80 participantes, el histórico no entra en los 500 MB del plan gratuito
de Supabase. Por eso `usos`, `sesiones` y `movimiento` —el grueso del
dataset, que solo lee `ml/`— viven en el Postgres de los servicios, en el
esquema de ingesta, junto con una copia de cada sobre tal como llegó
(`eventos`). Esa copia es la que permite reprocesar si un normalizador tenía
un error, y la que autoriza a borrar el outbox de Supabase (`barrido.py`).

En Supabase quedan `ubicaciones` y `simulacros`: las usan `fn_exportar_datos`
(derecho de acceso) y la reducción de coordenadas del 31/12, y pesan poco.

Mismas columnas que las tablas de `0011_datos.sql`, con `text` donde allá hay
tipos propios de Supabase: el sobre ya llega validado contra `contracts/`.
Sin claves foráneas a `participantes`, que vive en Supabase.

**Coordenadas:** `usos` y `eventos` guardan latitud y longitud a 4 decimales.
La reducción a 3 decimales del 31/12 (ADR 0004) tiene que aplicarse también
aquí: `reducir_precision()`.
"""

from __future__ import annotations

from psycopg import AsyncCursor

from .normalizador import ESQUEMA

DDL = f"""
create table if not exists {ESQUEMA}.eventos (
  id              uuid primary key,
  participante_id uuid not null,
  tipo            text not null,
  sobre           jsonb not null,
  recibido_en     timestamptz,
  guardado_en     timestamptz not null default now()
);

create index if not exists eventos_participante
  on {ESQUEMA}.eventos (participante_id, recibido_en);

comment on table {ESQUEMA}.eventos is
  'Copia de cada sobre tal como salió del outbox de Supabase. Permite '
  'reprocesar y es la prueba de que un evento ya está en la PC (barrido).';

create table if not exists {ESQUEMA}.sesiones (
  participante_id        uuid not null,
  sesion_id              uuid not null,
  iniciada_en            timestamptz not null,
  terminada_en           timestamptz,
  duracion_s             integer check (duracion_s >= 0),
  apps_abiertas          integer check (apps_abiertas >= 0),
  apps_criticas_abiertas integer check (apps_criticas_abiertas >= 0),
  origen                 text not null default 'real',
  recibido_en            timestamptz not null default now(),
  primary key (participante_id, sesion_id)
);

create index if not exists sesiones_participante_tiempo
  on {ESQUEMA}.sesiones (participante_id, iniciada_en);

create table if not exists {ESQUEMA}.usos (
  id                        bigint generated always as identity primary key,
  participante_id           uuid not null,
  evento_id                 uuid not null unique,
  sesion_id                 uuid not null,
  paquete                   text,
  paquete_hash              text,
  categoria                 text not null,
  es_critica                boolean not null,
  abierta_en                timestamptz not null,
  duracion_s                integer not null check (duracion_s >= 0),
  posicion_en_sesion        integer not null check (posicion_en_sesion >= 1),
  segundos_desde_desbloqueo integer not null check (segundos_desde_desbloqueo >= 0),
  categoria_anterior        text,
  latitud                   numeric(6,4),
  longitud                  numeric(7,4),
  actividad                 text,
  origen                    text not null default 'real',
  recibido_en               timestamptz not null default now(),
  check (num_nonnulls(paquete, paquete_hash) = 1),
  check ((latitud is null) = (longitud is null))
);

create index if not exists usos_participante_tiempo
  on {ESQUEMA}.usos (participante_id, abierta_en);

create table if not exists {ESQUEMA}.movimiento (
  id              bigint generated always as identity primary key,
  participante_id uuid not null,
  evento_id       uuid not null unique,
  cambiado_en     timestamptz not null,
  actividad       text not null,
  transicion      text not null,
  velocidad_ms    numeric(6,2),
  origen          text not null default 'real',
  recibido_en     timestamptz not null default now()
);

create index if not exists movimiento_participante_tiempo
  on {ESQUEMA}.movimiento (participante_id, cambiado_en);

create table if not exists {ESQUEMA}.celular (
  id              bigint generated always as identity primary key,
  participante_id uuid not null,
  evento_id       uuid not null unique,
  capturado_en    timestamptz not null,
  bateria_pct     smallint not null check (bateria_pct between 0 and 100),
  cargando        boolean not null,
  ahorro_energia  boolean not null,
  red             text not null,
  origen          text not null default 'real',
  recibido_en     timestamptz not null default now()
);

create index if not exists celular_participante_tiempo
  on {ESQUEMA}.celular (participante_id, capturado_en);

comment on table {ESQUEMA}.celular is
  'celular.muestreado.v1: batería y tipo de conexión cada 15 min. No es '
  'variable del modelo: mide el consumo de la app y explica huecos de captura.';
"""


async def preparar(cur: AsyncCursor) -> None:
    """Crea las tablas si faltan. Va después de idempotencia.preparar(),
    que crea el esquema."""
    await cur.execute(DDL)


async def reducir_precision(cur: AsyncCursor) -> None:
    """La minimización del 31/12 (ADR 0004), para lo que vive en la PC.

    Las coordenadas de `usos` pasan a 3 decimales (~110 m). La copia cruda
    (`eventos`) se borra entera: congelado el dataset ya no hace falta
    reprocesar, y reescribir cada jsonb para redondear dos campos es más
    frágil que borrarla.
    """
    await cur.execute(
        f"update {ESQUEMA}.usos"
        " set latitud = round(latitud, 3), longitud = round(longitud, 3)"
        " where latitud is not null"
    )
    await cur.execute(f"delete from {ESQUEMA}.eventos")
