"""Consume `adaptacion.q`: decisiones del launcher → `eventos_riesgo`, y tasa de PIN por día.

Dos bases, como la ingesta (ver `ingesta_svc.consumidor.procesar`):

- **Supabase**, `public.eventos_riesgo`: la decisión de cada apertura crítica
  (`riesgo.evaluado`) y la respuesta «fui yo» (`riesgo.confirmado`). Ahí la lee
  el participante (0009) y de ahí sale el FRR medido en campo.
- **La PC**, esquema `adaptacion`: la marca de idempotencia, las respuestas que
  llegaron antes que su evaluación, y cada evaluación real con su día (hora de
  Lima), si pidió PIN, su modo y su puntaje. Las lee el juicio diario del
  cambio de hábitos y de la recalibración (`juicio.py`), que corre en este
  mismo proceso, una vez por hora, descarta lo marcado «no fui yo» en Supabase
  y escribe en `adaptacion.juicios`. `tasas_por_dia` las cuenta todas, sin
  descartar nada: es para mirarlas a mano.

Supabase va primero y es idempotente por sí solo (`on conflict`, `fui_yo is
null`); la PC después, con la marca en la misma transacción que la tasa: un
reintento no cuenta dos veces la misma evaluación.

`evento_id` de `eventos_riesgo` guarda el `eventoRiesgoId` del dato, no el `id`
del sobre: es el que cita `riesgo.confirmado`, y también es único.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import math
import os
import signal
from datetime import datetime
from zoneinfo import ZoneInfo

import psycopg
from contextapp_comun import Permanente, Sobre, bucle, bus, idempotencia, salud
from contextapp_comun import observabilidad as obs
from prometheus_client import Counter
from psycopg import AsyncCursor

from . import juicio
from .cambio_habitos import tasa_pin
from .umbrales import ALTO, BAJO, MEDIO

SERVICIO = "adaptacion"
COLA = "adaptacion.q"
ESQUEMA = "adaptacion"
# El candado de `preparar`: un número fijo y propio de este esquema.
CANDADO_DDL = 7_330_601
LIMA = ZoneInfo("America/Lima")
CONOCIDOS = {
    "riesgo.evaluado",
    "riesgo.confirmado",
    "participante.retirado",
    "consentimiento.cambiado",
}

EVALUACIONES = Counter(
    "contextapp_riesgo_evaluaciones",
    "Aperturas críticas evaluadas por el launcher que llegaron a eventos_riesgo.",
    ["modo", "accion", "origen"],
)
CONFIRMACIONES = Counter(
    "contextapp_riesgo_confirmaciones",
    "Respuestas al PIN registradas en eventos_riesgo.",
    ["fui_yo"],
)

# Una fila por evaluación, única por eventoRiesgoId: si el celular reenvía la
# misma evaluación en otro sobre, no cuenta dos veces. La tasa del día se suma
# de aquí (`tasas_por_dia`).
DDL_EVALUACIONES = f"""
create table if not exists {ESQUEMA}.evaluaciones (
    evento_riesgo_id uuid primary key,
    -- uuid, como en el resto de la PC: la copia de derechos (ingesta_svc.copia)
    -- recorre toda tabla con esta columna y la compara con el uid.
    participante uuid not null,
    dia date not null,
    con_pin boolean not null
);
create index if not exists evaluaciones_participante_dia
    on {ESQUEMA}.evaluaciones (participante, dia);
-- El juicio diario las necesita para recalibrar sin lo de la pausa (decisión L).
-- Las guardadas antes del 22/11 quedan con nulo: no había ninguna en real.
alter table {ESQUEMA}.evaluaciones
    add column if not exists modo text,
    add column if not exists puntaje double precision;
-- «Fui yo» que llegó antes que su evaluación (ver _confirmacion).
create table if not exists {ESQUEMA}.respuestas_pendientes (
    evento_riesgo_id uuid not null,
    participante uuid not null,
    fui_yo boolean not null,
    respondido_en timestamptz not null,
    primary key (evento_riesgo_id, participante)
)
"""


def url_supabase() -> str:
    if url := os.getenv("SUPABASE_DB_URL"):
        return url
    raise RuntimeError("Falta SUPABASE_DB_URL. Copiar infra/.env.example a infra/.env.")


def url_servicios() -> str:
    if url := os.getenv("SERVICIOS_DB_URL"):
        return url
    raise RuntimeError("Falta SERVICIOS_DB_URL. Copiar infra/.env.example a infra/.env.")


async def preparar(cur: AsyncCursor) -> None:
    """Crea lo que falta del esquema, de a un proceso por vez.

    Dos arranques a la vez (el consumidor y `python -m adaptacion_svc.juicio` a
    mano, al desplegar) chocaban en `create table if not exists`: Postgres no
    lo hace atómico, y el que perdía caía con `UniqueViolation`; si era el
    consumidor, se llevaba al lanzador entero (probador, 22/11). El candado
    los pone en fila, y dura hasta que lo creado se ve: el commit.

    Por eso es de transacción, en una transacción propia: con autocommit o
    sin él, se suelta con el commit (o el rollback, si algo falla); dentro de
    otra transacción, como en `correr`, es un savepoint y el candado dura hasta
    el commit de afuera. Un candado de sesión se soltaba antes del commit
    cuando la conexión ya tenía o abría una transacción, y el otro arranque
    chocaba igual.
    """
    async with cur.connection.transaction():
        await cur.execute("select pg_advisory_xact_lock(%s)", (CANDADO_DDL,))
        await idempotencia.preparar(cur, ESQUEMA)
        await cur.execute(DDL_EVALUACIONES)
        await cur.execute(juicio.DDL)


def comprobar(s: Sobre) -> None:
    if s.routing_key not in CONOCIDOS:
        raise Permanente(f"adaptacion no sabe qué hacer con {s.routing_key!r}")


# --- Supabase ------------------------------------------------------------------

# Lo que pasó en Supabase, para que la PC sepa qué guardar.
LISTO, RETIRADO, PENDIENTE = "listo", "retirado", "pendiente"


async def a_supabase(
    cur: AsyncCursor, s: Sobre, log: logging.Logger, pendiente: tuple | None = None
) -> str:
    match s.routing_key:
        case "riesgo.evaluado":
            return await _evaluacion(cur, s, log, pendiente)
        case "riesgo.confirmado":
            return await _confirmacion(cur, s, log)
    # El retiro lo borra la ingesta (TABLAS_SUPABASE_DEL_PARTICIPANTE incluye
    # eventos_riesgo); un consentimiento no cambia nada aquí.
    return LISTO


async def _activo(cur: AsyncCursor, participante: str) -> bool:
    await cur.execute(
        "select exists (select 1 from public.participantes where id = %s and retirado_en is null)",
        (participante,),
    )
    return (await cur.fetchone())[0]


def _puntaje(s: Sobre) -> float | None:
    """El puntaje como lo guarda la columna, o Permanente si no es un número finito.

    El contrato pide number >= 0 sin máximo, y jsonb guarda el decimal exacto: un
    1e400 llega como un entero de 401 cifras (que la columna no guarda) y un
    `1000…0.5` llega como `inf` al pasar a float (que la columna sí guardaría).
    Los dos son imposibles, así que van a la DLQ por igual. Nulo sigue siendo nulo.
    """
    valor = s.campo("puntaje")
    if valor is None:
        return None
    try:
        puntaje = float(valor)
    except OverflowError:
        puntaje = math.inf
    if not math.isfinite(puntaje):
        raise Permanente(f"eventos_riesgo rechazó {s}: puntaje no finito")
    return puntaje


def _dia(s: Sobre):
    """El día del evento en Lima, o Permanente si la hora no tiene día posible.

    `fn_publicar_evento` acepta cualquier hora RFC 3339 que Postgres convierta, y
    el año 1 o el 9999 con zona se salen del rango de Python al pasarlos a Lima.
    """
    try:
        return s.ocurrido_en.astimezone(LIMA).date()
    except OverflowError as e:
        raise Permanente(f"{s}: la hora {s.ocurrido_en} no tiene día en Lima") from e


async def _evaluacion(
    cur: AsyncCursor, s: Sobre, log: logging.Logger, pendiente: tuple | None
) -> str:
    # Antes de escribir en Supabase: si la PC no puede contarla después, el
    # mensaje se reintentaría para siempre con la fila ya guardada.
    puntaje = _puntaje(s)
    _dia(s)
    # Solo si el participante sigue activo: una evaluación atrasada que llega
    # después del retiro no debe revivir lo que la ingesta ya borró.
    try:
        await cur.execute(
            "insert into public.eventos_riesgo"
            " (participante_id, evento_id, ocurrido_en, modelo_version, puntaje, nivel,"
            "  accion, modo, actividad, origen)"
            " select p.id, %s, %s, %s, %s, %s, %s, %s, %s, %s"
            " from public.participantes p where p.id = %s and p.retirado_en is null"
            " on conflict (evento_id) do nothing",
            (
                s.campo("eventoRiesgoId"),
                s.ocurrido_en,
                s.campo("modeloVersion"),
                puntaje,
                s.campo("nivel"),
                s.campo("accion"),
                s.campo("modo"),
                s.campo("actividad"),
                s.origen,
                s.participante,
            ),
        )
    except (psycopg.errors.IntegrityError, psycopg.errors.DataError) as e:
        # Una regla de la tabla, o un valor que la columna no puede guardar (p. ej.
        # un NUL en un texto, que el contrato no prohíbe): reintentar no lo arregla.
        # A la DLQ, para mirarlo, y no a la cola, donde se reintentaría cada 5 s
        # para siempre (el delivery-limit no frena un nack con requeue).
        raise Permanente(f"eventos_riesgo rechazó {s}: {e.diag.message_primary}") from e
    if cur.rowcount == 1:
        EVALUACIONES.labels(s.campo("modo"), s.campo("accion"), s.origen).inc()
    elif not await _activo(cur, s.participante):
        return RETIRADO
    if pendiente is not None:
        await _responder(cur, s.campo("eventoRiesgoId"), s.participante, *pendiente, log)
    return LISTO


async def _responder(
    cur: AsyncCursor,
    evaluacion: str,
    participante: str,
    fui_yo: bool,
    respondido_en: datetime,
    log: logging.Logger,
) -> bool:
    """Anota «fui yo» en la evaluación. False si no estaba o ya tenía respuesta."""
    try:
        # Un savepoint: si la tabla rechaza la respuesta, lo demás sigue en pie.
        async with cur.connection.transaction():
            await cur.execute(
                "update public.eventos_riesgo set fui_yo = %s, respondido_en = %s"
                " where evento_id = %s and participante_id = %s and fui_yo is null",
                (fui_yo, respondido_en, evaluacion, participante),
            )
    except psycopg.errors.IntegrityError as e:
        # p. ej. una respuesta con hora anterior a la evaluación (otro reloj).
        log.warning("respuesta de %s descartada: %s", participante[:8], e.diag.message_primary)
        return False
    if cur.rowcount == 1:
        CONFIRMACIONES.labels("si" if fui_yo else "no").inc()
        return True
    return False


async def _confirmacion(cur: AsyncCursor, s: Sobre, log: logging.Logger) -> str:
    evaluacion = s.campo("eventoRiesgoId")
    if await _responder(cur, evaluacion, s.participante, s.campo("fuiYo"), s.ocurrido_en, log):
        return LISTO
    if not await _activo(cur, s.participante):
        return RETIRADO
    await cur.execute(
        "select 1 from public.eventos_riesgo where evento_id = %s and participante_id = %s",
        (evaluacion, s.participante),
    )
    if await cur.fetchone() is not None:
        return LISTO  # ya respondida (la primera respuesta manda) o la tabla la rechazó
    # Su evaluación todavía no está: un error pasajero la devuelve a la cola
    # DETRÁS de esta respuesta. Se guarda en la PC y se aplica cuando llegue.
    # Si cita la evaluación de otro participante, nunca se aplica.
    return PENDIENTE


# --- La PC ---------------------------------------------------------------------


def _tasa(evaluaciones: int, con_pin: int) -> float | None:
    """La regla de `tasa_pin` sobre los conteos del día (mismo mínimo y límite)."""
    return tasa_pin([MEDIO] * con_pin + [BAJO] * (evaluaciones - con_pin))


async def tasas_por_dia(cur: AsyncCursor, participante: str) -> list[tuple]:
    """(día, tasa de PIN) de cada día con evaluaciones, del más viejo al más nuevo.

    La tasa es la de `tasa_pin`: None si el día tuvo menos de 5 evaluaciones.
    """
    await cur.execute(
        f"select dia, count(*), count(*) filter (where con_pin) from {ESQUEMA}.evaluaciones"
        " where participante = %s group by dia order by dia",
        (participante,),
    )
    return [(dia, _tasa(n, pin)) for dia, n, pin in await cur.fetchall()]


async def _pendiente(cur: AsyncCursor, evaluacion: str, participante: str) -> tuple | None:
    """La respuesta que llegó antes que su evaluación, si hay: (fui_yo, respondido_en)."""
    await cur.execute(
        f"select fui_yo, respondido_en from {ESQUEMA}.respuestas_pendientes"
        " where evento_riesgo_id = %s and participante = %s",
        (evaluacion, participante),
    )
    return await cur.fetchone()


async def a_la_pc(cur: AsyncCursor, s: Sobre, log: logging.Logger, estado: str = LISTO) -> None:
    match s.routing_key:
        case "participante.retirado":
            for tabla in ("evaluaciones", "respuestas_pendientes", "juicios"):
                await cur.execute(
                    f"delete from {ESQUEMA}.{tabla} where participante = %s", (s.participante,)
                )
        case "riesgo.confirmado" if estado == PENDIENTE:
            await cur.execute(
                f"insert into {ESQUEMA}.respuestas_pendientes"
                " (evento_riesgo_id, participante, fui_yo, respondido_en)"
                " values (%s, %s, %s, %s) on conflict do nothing",  # la primera manda
                (s.campo("eventoRiesgoId"), s.participante, s.campo("fuiYo"), s.ocurrido_en),
            )
        case "riesgo.evaluado":
            await cur.execute(
                f"delete from {ESQUEMA}.respuestas_pendientes"
                " where evento_riesgo_id = %s and participante = %s",
                (s.campo("eventoRiesgoId"), s.participante),
            )
            # Un retirado no deja nada en la PC; un simulacro es otra persona con
            # el celular y una prueba es el equipo: ninguno habla de los hábitos.
            if estado == LISTO and s.origen == "real":
                await _contar(cur, s)


async def _contar(cur: AsyncCursor, s: Sobre) -> None:
    await cur.execute(
        f"insert into {ESQUEMA}.evaluaciones"
        " (evento_riesgo_id, participante, dia, con_pin, modo, puntaje)"
        " values (%s, %s, %s, %s, %s, %s)"
        " on conflict (evento_riesgo_id) do nothing",
        (
            s.campo("eventoRiesgoId"),
            s.participante,
            _dia(s),
            s.campo("nivel") in (MEDIO, ALTO),
            s.campo("modo"),
            _puntaje(s),
        ),
    )


async def procesar(
    con_local: psycopg.AsyncConnection,
    con_datos: psycopg.AsyncConnection,
    s: Sobre,
    log: logging.Logger,
) -> None:
    """Supabase primero; después la PC, con la marca en su misma transacción.

    Si el proceso muere entre las dos, el evento se reentrega y Supabase no
    duplica nada; al revés, una caída dejaría el evento marcado sin su parte de
    Supabase (el mismo razonamiento que la ingesta).
    """
    comprobar(s)

    pendiente = None
    async with con_local.cursor() as cur:
        if await idempotencia.ya_procesado(cur, ESQUEMA, s.id):
            obs.EVENTOS_REPETIDOS.labels(SERVICIO, s.routing_key).inc()
            return
        if s.routing_key == "riesgo.evaluado":
            pendiente = await _pendiente(cur, s.campo("eventoRiesgoId"), s.participante)

    async with con_datos.transaction(), con_datos.cursor() as cur:
        estado = await a_supabase(cur, s, log, pendiente)

    async with con_local.transaction(), con_local.cursor() as cur:
        await a_la_pc(cur, s, log, estado)
        if s.routing_key == "participante.retirado":
            await idempotencia.olvidar_participante(cur, ESQUEMA, s.participante)
        await idempotencia.marcar(cur, ESQUEMA, s.id, s.participante, s.tipo)


async def _conectar_local() -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(url_servicios(), autocommit=True)


async def _conectar_datos() -> psycopg.AsyncConnection:
    """procesar abre transacciones, así que necesita autocommit apagado (como la ingesta)."""
    return await psycopg.AsyncConnection.connect(url_supabase(), autocommit=False)


async def correr(parar: asyncio.Event | None = None) -> None:
    log = obs.configurar_log(SERVICIO)
    parar = parar or asyncio.Event()

    con_local = await _conectar_local()
    con_datos = await _conectar_datos()
    async with con_local.transaction(), con_local.cursor() as cur:
        await preparar(cur)
    log.info("esquema %s listo", ESQUEMA)

    async def manejar(s: Sobre) -> None:
        # Una conexión cortada no se recupera sola (ver ingesta_svc).
        nonlocal con_local, con_datos
        if con_local.closed:
            log.warning("se cortó la conexión a la PC: reconectando")
            con_local = await _conectar_local()
        if con_datos.closed:
            log.warning("se cortó la conexión a Supabase: reconectando")
            con_datos = await _conectar_datos()
        await procesar(con_local, con_datos, s, log)

    juicios = asyncio.create_task(juzgar_cada_hora(parar, log))
    try:
        await bus.consumir(SERVICIO, COLA, manejar, parar=parar)
    finally:
        juicios.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await juicios
        await con_local.close()
        await con_datos.close()


async def juzgar_cada_hora(
    parar: asyncio.Event, log: logging.Logger, cada: float = 3600
) -> None:
    """El juicio diario, con conexiones propias para no cruzarse con el consumo.

    Mira cada hora si terminó un día en Lima; si no, no hace nada. Como la PC
    no siempre está prendida, al arrancar se pone al día. Un juicio que falla
    no tumba el consumidor: se vuelve a intentar a la hora siguiente.
    """
    while not parar.is_set():
        try:
            async with (
                await psycopg.AsyncConnection.connect(url_servicios(), autocommit=True) as local,
                await psycopg.AsyncConnection.connect(url_supabase(), autocommit=True) as datos,
            ):
                if hechos := await juicio.juzgar_lo_cerrado(local, datos, log):
                    log.info("juicio diario: %d participantes", len(hechos))
        except Exception:
            log.exception("el juicio diario falló; se reintenta en %.0f s", cada)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(parar.wait(), cada)


async def main() -> None:
    parar = asyncio.Event()
    b = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            b.add_signal_handler(sig, parar.set)

    async def sonda() -> tuple[bool, str]:
        return True, "vivo"

    await salud.correr_con_salud(SERVICIO, correr(parar), sonda, defecto=9106)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        bucle.ejecutar(main())
