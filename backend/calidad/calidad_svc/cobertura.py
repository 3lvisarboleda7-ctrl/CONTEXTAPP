"""Cobertura de captura por participante y día.

Es la métrica que decide si el estudio existe. Un participante válido necesita
≥ 28 días con datos y ≥ 70 % de las ventanas esperadas (PLAN §6.1): con 25
instalaciones y la meta de 18 válidos, perder a alguien por un fabricante que
mata procesos en segundo plano y no enterarse hasta el 23/11 es el riesgo más
caro del proyecto.

**Una ventana cuenta como cubierta si llegó cualquier evento en ella**, no solo
un uso de app. Un participante que dejó el celular en la mesa cuatro horas no
abrió ninguna app: su captura funciona perfecto y sus ventanas vacías no son un
hueco. Lo que define un hueco es que no llegue NADA, ni siquiera la ventana
vacía que la app manda cada 15 minutos.

El conteo vive en el esquema `calidad` del Postgres local, no en Supabase: es
estado derivado del servicio, se puede recalcular desde los eventos y no tiene
por qué ocupar la base que guarda los datos personales.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from psycopg import AsyncCursor

ESQUEMA = "calidad"

# El estudio es en Lima. TODA cuenta de dias y ventanas se hace en esta zona,
# nunca en la del servidor ni en la del dato que llega.
#
# Esto NO es una preferencia de formato. `recibido_en` lo pone Supabase con
# now(), que es UTC, y en UTC el dia de un limeno se corta a las 19:00: un
# evento de las 21:00 del martes cae en el miercoles, y la cobertura de cada
# dia mezcla dos. Con 34 dias de recoleccion eso corre el conteo entero y
# cambia quien cuenta como participante valido.
ZONA = ZoneInfo("America/Lima")

# La app captura cada 15 min, que es el mínimo de WorkManager en Android.
MINUTOS_VENTANA = 15
VENTANAS_POR_DIA = 24 * 60 // MINUTOS_VENTANA  # 96

# Por debajo de esto se avisa al equipo. Es el umbral del participante válido
# (PLAN §6.1); se avisa en el mismo número y no antes para no mandar alertas
# por un día flojo.
UMBRAL_ALERTA = 0.70

DDL = """
create schema if not exists calidad;

create table if not exists calidad.cobertura_diaria (
  participante uuid not null,
  dia          date not null,
  -- Ventanas de 15 min distintas en las que llego algo.
  ventanas     integer not null default 0,
  -- Eventos totales. Mide cuanto uso el celular, no si la captura funciono.
  eventos      integer not null default 0,
  primary key (participante, dia)
);

comment on table calidad.cobertura_diaria is
  'Ventanas de 15 min con datos, por participante y dia. Estado derivado:'
  ' se puede recalcular desde los eventos.';

create table if not exists calidad.alertas_enviadas (
  participante uuid not null,
  dia          date not null,
  codigo       text not null,
  enviada_en   timestamptz not null default now(),
  primary key (participante, dia, codigo)
);

comment on table calidad.alertas_enviadas is
  'Para no repetir la misma alerta todos los dias. Sin esto, un participante'
  ' con cobertura baja llenaria el log del equipo.';

-- Que ventanas de cada dia ya se contaron. Sin esto no se puede saber si un
-- evento cae en una ventana nueva o en una que ya estaba cubierta, y la
-- cobertura se pasaria de 100 %.
create table if not exists calidad.ventanas_vistas (
  participante uuid not null,
  dia          date not null,
  ventana      smallint not null check (ventana between 0 and 95),
  primary key (participante, dia, ventana)
);
"""


async def preparar(cur: AsyncCursor) -> None:
    await cur.execute(DDL)


def ahora() -> datetime:
    """El instante actual en la zona del estudio."""
    return datetime.now(ZONA)


def hoy() -> date:
    """El día de hoy en Lima, que no siempre es el del servidor."""
    return ahora().date()


# La ventana se cuenta por la hora del EVENTO (S14, 08/11). Antes se contaba por
# la de recepción, y eso medía cada cuánto habla el celular con el servidor, no
# si faltan datos: Android espacia el trabajo periódico (M15) y los eventos
# llegan en tandas. En días completos, la cobertura por recepción daba 4 a 77 %
# y por hora del evento 30 a 90 %, y con la regla del 70 % habría dejado fuera a
# P04 y a P01 sin que les faltara nada.
#
# La recepción se eligió por un reloj mal puesto, y esa protección se mantiene:
# si la hora del evento no cae en [recepción − 7 días, recepción + 5 min], se usa
# la recepción. Los 7 días cubren todo lo observado al 08/11 (el evento más
# tardío llegó a las 146 h) y ninguno llegó con hora futura.
MAX_ATRASO = timedelta(days=7)
MAX_ADELANTO = timedelta(minutes=5)


def momento_de_cobertura(ocurrido: datetime, recibido: datetime | None) -> datetime:
    """El instante con el que se cuenta la ventana de un evento."""
    if recibido is None:
        return ocurrido
    if recibido - MAX_ATRASO <= ocurrido <= recibido + MAX_ADELANTO:
        return ocurrido
    return recibido


def ventana_de(momento: datetime) -> tuple[date, int]:
    """(día, índice de ventana 0–95) en la hora de Lima.

    **Convierte a la zona del estudio**; no se fía de la que traiga el dato.
    Ese era el error: `recibido_en` viene de Supabase en UTC, así que usar
    `momento.hour` tal cual contaba las ventanas con la hora UTC y corría el
    día cinco horas. El mismo instante daba dos resultados distintos según
    cómo estuviera representado.
    """
    if momento.tzinfo is None:
        # Un datetime sin zona asume la del servidor, que en un contenedor es
        # UTC. Es justo el error que esto evita, así que no se acepta.
        raise ValueError(
            f"ventana_de necesita un datetime con zona horaria, llegó {momento!r}"
        )
    local = momento.astimezone(ZONA)
    return local.date(), (local.hour * 60 + local.minute) // MINUTOS_VENTANA


async def registrar(cur: AsyncCursor, participante: str, momento: datetime) -> bool:
    """Cuenta un evento en su ventana. Devuelve True si la ventana era nueva."""
    dia, ventana = ventana_de(momento)

    await cur.execute(
        "insert into calidad.ventanas_vistas (participante, dia, ventana)"
        " values (%s, %s, %s) on conflict do nothing",
        (participante, dia, ventana),
    )
    nueva = cur.rowcount == 1

    await cur.execute(
        "insert into calidad.cobertura_diaria (participante, dia, ventanas, eventos)"
        " values (%s, %s, %s, 1)"
        " on conflict (participante, dia) do update set"
        "  ventanas = calidad.cobertura_diaria.ventanas + %s,"
        "  eventos = calidad.cobertura_diaria.eventos + 1",
        (participante, dia, 1 if nueva else 0, 1 if nueva else 0),
    )
    return nueva


async def cobertura_de(
    cur: AsyncCursor, participante: str, dia: date
) -> tuple[int, int, float]:
    """(ventanas con datos, esperadas, proporción) de un participante y día.

    Las esperadas de hoy son solo las transcurridas: a las 09:00 nadie puede
    tener 96 ventanas, y comparar contra 96 daría una alerta falsa cada mañana.
    """
    await cur.execute(
        "select ventanas from calidad.cobertura_diaria"
        " where participante = %s and dia = %s",
        (participante, dia),
    )
    fila = await cur.fetchone()
    con_datos = int(fila[0]) if fila else 0

    if dia == hoy():
        n = ahora()
        esperadas = max(1, (n.hour * 60 + n.minute) // MINUTOS_VENTANA)
    else:
        esperadas = VENTANAS_POR_DIA

    return con_datos, esperadas, min(1.0, con_datos / esperadas)


async def dias_con_datos(cur: AsyncCursor, participante: str) -> int:
    """Cuántos días distintos tienen al menos un evento. Meta: ≥ 28."""
    await cur.execute(
        "select count(*) from calidad.cobertura_diaria"
        " where participante = %s and ventanas > 0",
        (participante,),
    )
    return int((await cur.fetchone())[0])


async def resumen(cur: AsyncCursor, desde: date) -> list[dict]:
    """Lo que lee el panel de Grafana: una fila por participante."""
    await cur.execute(
        "select participante::text,"
        " count(*) as dias,"
        " sum(ventanas) as ventanas,"
        " sum(eventos) as eventos,"
        " min(dia) as primer_dia,"
        " max(dia) as ultimo_dia"
        " from calidad.cobertura_diaria where dia >= %s"
        " group by participante order by sum(ventanas)",
        (desde,),
    )
    filas = await cur.fetchall()
    return [
        {
            "participante": f[0],
            "dias": int(f[1]),
            "ventanas": int(f[2]),
            "eventos": int(f[3]),
            "primer_dia": f[4],
            "ultimo_dia": f[5],
        }
        for f in filas
    ]


async def olvidar_participante(cur: AsyncCursor, participante: str) -> None:
    """Coreografía de `participante.retirado`: borrar su cobertura."""
    for tabla in ("ventanas_vistas", "cobertura_diaria", "alertas_enviadas"):
        await cur.execute(
            f"delete from calidad.{tabla} where participante = %s", (participante,)
        )


def dia_anterior(referencia: date | None = None) -> date:
    """El último día cerrado, en Lima."""
    return (referencia or hoy()) - timedelta(days=1)


# Contando por hora del evento, un día sigue recibiendo datos después de cerrar:
# al 08/11, el 10 % de los eventos llegaba más de 13 h tarde y el 1 %, más de
# 23,6 h. Revisar ayer a medianoche daría alertas falsas. Anteayer deja más de
# 24 h de margen: la alerta sale un día después, pero dice la verdad.
DIAS_DE_ESPERA_ALERTA = 2


def dia_a_revisar(referencia: date | None = None) -> date:
    """El último día que ya tuvo tiempo de recibir sus datos tardíos."""
    return (referencia or hoy()) - timedelta(days=DIAS_DE_ESPERA_ALERTA)
