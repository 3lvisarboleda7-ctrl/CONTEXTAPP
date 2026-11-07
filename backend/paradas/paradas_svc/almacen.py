"""Las tablas del esquema `paradas` en el Postgres de la PC.

**Esto no alimenta el modelo.** `ml/` calcula sus lugares aparte y solo con los
días de entrenamiento de cada persona: usar esta vista, armada con todo el
historial, filtraría datos de prueba al entrenamiento. Aquí están las paradas
del día a día, para vigilar la recolección.

Cada punto recalcula el día completo de esa persona, en vez de ir sumando a una
parada abierta: el resultado es el mismo aunque los eventos lleguen repetidos o
en otro orden, cosa que pasa cuando un celular vuelve a tener señal. Por eso una
parada que cruza la medianoche queda como dos, una por día.

**Coordenadas:** las tres tablas guardan 4 decimales, así que entran en la
reducción del 31/12 (ADR 0004): `reducir_precision()`.
"""

from __future__ import annotations

from datetime import date, datetime

from psycopg import AsyncCursor

from . import lugares as lg
from .deteccion import Parada, Punto, detectar_paradas, quitar_saltos

ESQUEMA = "paradas"

DDL = f"""
create table if not exists {ESQUEMA}.puntos (
  evento_id       uuid primary key,
  participante_id uuid not null,
  dia             date not null,
  capturado_en    timestamptz not null,
  latitud         numeric(6,4) not null,
  longitud        numeric(7,4) not null
);

create index if not exists puntos_participante_dia
  on {ESQUEMA}.puntos (participante_id, dia, capturado_en);

comment on table {ESQUEMA}.puntos is
  'Copia de las ubicaciones válidas (sin simulacros ni pruebas) de la que se '
  'recalculan las paradas. La fuente de verdad es public.ubicaciones, en Supabase.';

create table if not exists {ESQUEMA}.paradas (
  participante_id uuid not null,
  inicio          timestamptz not null,
  fin             timestamptz not null,
  dia             date not null,
  duracion_s      integer not null check (duracion_s >= 0),
  latitud         numeric(6,4) not null,
  longitud        numeric(7,4) not null,
  n_puntos        integer not null check (n_puntos >= 2),
  lugar_id        integer,
  primary key (participante_id, inicio)
);

create index if not exists paradas_participante_dia
  on {ESQUEMA}.paradas (participante_id, dia);

create table if not exists {ESQUEMA}.lugares (
  participante_id uuid not null,
  lugar_id        integer not null,
  latitud         numeric(6,4) not null,
  longitud        numeric(7,4) not null,
  tiempo_s        integer not null check (tiempo_s >= 0),
  visitas         integer not null check (visitas >= 2),
  tipo            text not null check (tipo in ('casa', 'trabajo', 'otro')),
  primary key (participante_id, lugar_id)
);

comment on table {ESQUEMA}.lugares is
  'Lugares habituales con todo el historial de la persona. No usar para '
  'entrenar: ml/ arma los suyos solo con los días de entrenamiento.';
"""


async def preparar(cur: AsyncCursor) -> None:
    """Crea las tablas si faltan. Va después de idempotencia.preparar(),
    que crea el esquema."""
    await cur.execute(DDL)


async def guardar_punto(
    cur: AsyncCursor,
    evento_id: str,
    participante: str,
    capturado_en: datetime,
    latitud: float,
    longitud: float,
) -> date:
    """Guarda el punto y devuelve su día en Lima, que es el que hay que recalcular."""
    dia = capturado_en.astimezone(lg.ZONA).date()
    await cur.execute(
        f"insert into {ESQUEMA}.puntos"
        " (evento_id, participante_id, dia, capturado_en, latitud, longitud)"
        " values (%s, %s, %s, %s, %s, %s) on conflict (evento_id) do nothing",
        (evento_id, participante, dia, capturado_en, latitud, longitud),
    )
    return dia


async def recalcular(cur: AsyncCursor, participante: str, dia: date) -> None:
    """Rehace las paradas de ese día y los lugares habituales de esa persona."""
    await cur.execute(
        f"select capturado_en, latitud::float8, longitud::float8 from {ESQUEMA}.puntos"
        " where participante_id = %s and dia = %s order by capturado_en",
        (participante, dia),
    )
    puntos = [Punto(*fila) async for fila in cur]
    # Dos muestras con la misma hora pesarían doble y romperían la velocidad.
    unicos = list({p.capturado_en: p for p in puntos}.values())

    await cur.execute(
        f"delete from {ESQUEMA}.paradas where participante_id = %s and dia = %s",
        (participante, dia),
    )
    for p in detectar_paradas(quitar_saltos(unicos)):
        await cur.execute(
            f"insert into {ESQUEMA}.paradas"
            " (participante_id, inicio, fin, dia, duracion_s, latitud, longitud, n_puntos)"
            " values (%s, %s, %s, %s, %s, %s, %s, %s)",
            (participante, p.inicio, p.fin, dia, p.duracion_s, p.latitud, p.longitud, p.n_puntos),
        )
    await _recalcular_lugares(cur, participante)


async def _recalcular_lugares(cur: AsyncCursor, participante: str) -> None:
    await cur.execute(
        f"select inicio, fin, latitud::float8, longitud::float8, n_puntos"
        f" from {ESQUEMA}.paradas where participante_id = %s order by inicio",
        (participante,),
    )
    paradas = [Parada(*fila) async for fila in cur]
    etiquetas = lg.agrupar(paradas)

    for parada, etiqueta in zip(paradas, etiquetas, strict=True):
        await cur.execute(
            f"update {ESQUEMA}.paradas set lugar_id = %s"
            " where participante_id = %s and inicio = %s",
            (None if etiqueta == lg.SIN_LUGAR else etiqueta, participante, parada.inicio),
        )

    await cur.execute(
        f"delete from {ESQUEMA}.lugares where participante_id = %s", (participante,)
    )
    for lugar in lg.resumir(paradas, etiquetas):
        await cur.execute(
            f"insert into {ESQUEMA}.lugares"
            " (participante_id, lugar_id, latitud, longitud, tiempo_s, visitas, tipo)"
            " values (%s, %s, %s, %s, %s, %s, %s)",
            (
                participante,
                lugar.lugar_id,
                lugar.latitud,
                lugar.longitud,
                lugar.tiempo_s,
                lugar.visitas,
                lugar.tipo,
            ),
        )


async def olvidar_datos(cur: AsyncCursor, participante: str) -> None:
    """Borra lo calculado de esa persona. Sus marcas de idempotencia no se tocan."""
    for tabla in ("lugares", "paradas", "puntos"):
        await cur.execute(
            f"delete from {ESQUEMA}.{tabla} where participante_id = %s", (participante,)
        )


async def reducir_precision(cur: AsyncCursor) -> None:
    """La minimización del 31/12 (ADR 0004), para lo que vive en este esquema."""
    for tabla in ("puntos", "paradas", "lugares"):
        await cur.execute(
            f"update {ESQUEMA}.{tabla}"
            " set latitud = round(latitud, 3), longitud = round(longitud, 3)"
        )
