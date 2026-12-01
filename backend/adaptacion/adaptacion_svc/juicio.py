"""El juicio diario del cambio de hábitos y la recalibración (PLAN §10, decisión L).

Una vez por día de Lima, con la hora del servidor y nunca la del celular, se
juzga a cada participante sobre sus días ya cerrados. Juzgarlo con cada evento
dio un caso borde nuevo en cada una de 4 pasadas del probador (16/11); todos
venían de depender del orden de llegada o del reloj del celular:

- el día en curso a medias: solo cuentan los días que ya tuvieron tiempo de
  recibir sus datos tardíos (`DIAS_DE_ESPERA`, como la alerta de `calidad`);
- un evento atrasado que completa un día viejo: cada juicio vuelve a calcular
  todo desde cero, así que el atrasado entra en el juicio siguiente;
- días con pocas aperturas que llenaban la ventana: no hay ventana fija, y un
  día con menos de 5 evaluaciones no corta la racha ni la alarga;
- un reloj adelantado que apagaba los juicios: un día futuro no entra;
- el aviso repetido: se avisa solo al pasar de «no» a «sí»;
- la PC apagada unos días (probador, 22/11): al volver, juzga cada día que
  faltó, en orden, y avisa lo mismo que si hubiera estado prendida.

**Qué cuenta (decisión L, 22/11).** En la prueba de campo hay dos botones:
«Voy a prestar el celular», con el que el launcher no evalúa ni envía nada, y
«Pausar protección», que sigue evaluando en modo `pausado`. Lo de la pausa
cuenta en la tasa de PIN, porque el dueño puede pausar justo porque el PIN le
molesta, y sin eso el cambio de hábitos no se vería; pero **nunca entra a la
recalibración**, porque si quien lo usaba era otra persona, el modelo
aprendería sus puntajes como si fueran del dueño. Lo que el dueño marcó como
«no fui yo» no cuenta en nada, y los simulacros tampoco (son otra persona: el
consumidor ni siquiera los guarda en la PC).

**La recalibración (M17, acordada con Juan en el #169, 25/11)** usa los últimos
30 días y 100 puntajes como mínimo. Si se pidió el PIN, el puntaje entra solo con
un «Fui yo»: sin él no se sabe quién era. En sombra no se pide nada, así que no
hay a quién preguntarle y entra. Lo que cuesta: si el dueño no responde, se
recorta la cola alta y los umbrales bajarían con el tiempo. Por eso el juicio
dice cuántos puntajes dejó fuera (`sin_confirmar`). La PC no guarda la versión del
modelo: si se publica otro, los 30 días mezclan dos escalas hasta que pasen.

Simulación con las aperturas críticas reales de los días completos
(`simulacion_pausa.py`, docs/HALLAZGOS.md, 22/11): si la pausa entrara a esta
recalibración (entonces de una semana), 1 y 2 días prestados bajarían la detección
del impostor de 53 % a 44 % y 37 %; si no contara en la tasa, de los dueños con 5 %
de PIN que cambian a 30 % y pausan la mitad de los días se vería el 8,5 % en vez
del 40 %. Solo un tercio de las semanas juntaba los 100 puntajes de `recalibrar`
(M17).

El juicio no publica umbrales nuevos al celular: los deja propuestos en
`adaptacion.juicios`, y se publican con `registro_svc.publicar` después de que
Juan los revise.

Para la prueba de campo, que corre en dev y sin relay (decisión J), el mismo
cálculo se hace al final sobre el outbox de dev. `--hoy` es el día en que se
corre: juzga hasta dos días antes, como en la PC.

    cd backend
    uv run --env-file <entorno de dev> python -m adaptacion_svc.juicio --outbox --hoy 2026-12-17
"""

from __future__ import annotations

import argparse
import logging
import math
import os
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg
from contextapp_comun import SobreInvalido, bucle
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb

from .cambio_habitos import DIAS_SOSTENIDOS, cambio_de_habitos, tasa_pin
from .metricas import CAMBIOS  # aparte: con `-m`, este archivo se carga dos veces
from .recalibracion import PERCENTIL_ALTO, PERCENTIL_MEDIO, recalibrar
from .umbrales import ALTO, BAJO, MEDIO, PAUSADO, SOMBRA

# El mismo esquema que `consumidor` (una prueba lo comprueba): este módulo no lo
# importa porque el consumidor lo importa a él.
ESQUEMA = "adaptacion"
LIMA = ZoneInfo("America/Lima")
# PLAN §10. Hasta el 25/11 era la última semana, que casi nunca juntaba 100 (M17).
DIAS_RECALIBRACION = 30
# Como `calidad_svc.cobertura.DIAS_DE_ESPERA_ALERTA`: al 08/11, el 10 % de los
# eventos llegaba más de 13 h tarde y el 1 %, más de 23,6 h. Juzgar ayer a
# medianoche daría avisos falsos con un día a medias; el juicio de hoy llega
# hasta anteayer, y el aviso sale un día después, pero dice la verdad.
DIAS_DE_ESPERA = 2
# Si la PC estuvo apagada, el juicio se pone al día hasta 30 días atrás: lo que
# dura la recolección de cada participante. Así, un reloj del celular atrasado
# años no lo hace recorrer día por día.
DIAS_PARA_PONERSE_AL_DIA = 30

DDL = f"""
create table if not exists {ESQUEMA}.juicios (
    -- uuid, como el resto de la PC: así entra solo en la copia de derechos
    -- (ingesta_svc.copia), que recorre toda tabla con esta columna.
    participante uuid not null,
    -- El último día que se juzgó, en Lima: el anterior al corte.
    dia date not null,
    juzgado_en timestamptz not null default now(),
    dias_con_datos integer not null check (dias_con_datos >= 0),
    -- Las tasas de PIN de los últimos días con datos: las que decidieron.
    ultimas_tasas double precision[] not null,
    cambio boolean not null,
    puntajes integer not null check (puntajes >= 0),
    -- Propuestos, en la escala del modelo: nulos si no hubo 100 puntajes.
    umbral_medio double precision,
    umbral_alto double precision,
    primary key (participante, dia),
    check ((umbral_medio is null) = (umbral_alto is null)),
    check (umbral_medio <= umbral_alto)
);
-- Los puntajes con PIN pedido y sin «Fui yo», que no entraron (M17, 25/11).
alter table {ESQUEMA}.juicios
    add column if not exists sin_confirmar integer not null default 0
        check (sin_confirmar >= 0)
"""


@dataclass(frozen=True, slots=True)
class Evaluacion:
    """Lo que el juicio necesita de una evaluación del launcher."""

    dia: date  # el día en Lima, con la hora del celular
    con_pin: bool  # pidió (o habría pedido, en sombra o en pausa) el PIN
    modo: str | None = None  # None: guardada antes de que la PC lo anotara
    puntaje: float | None = None
    fui_yo: bool | None = None


@dataclass(frozen=True, slots=True)
class Juicio:
    dia: date
    dias_con_datos: int
    ultimas_tasas: tuple[float, ...]
    cambio: bool
    puntajes: int
    umbrales: tuple[float, float] | None
    sin_confirmar: int = 0  # con PIN pedido y sin «Fui yo»: fuera de los puntajes


def corte_de(hoy: date) -> date:
    """El primer día que todavía no se juzga cuando el juicio corre `hoy`."""
    return hoy - timedelta(days=DIAS_DE_ESPERA - 1)


def _falta_confirmar(e: Evaluacion) -> bool:
    """Se pidió el PIN y nadie dijo «Fui yo». En sombra no se pide nada; sin modo
    anotado, cuenta como activo."""
    return e.con_pin and e.modo != SOMBRA and e.fui_yo is not True


def juzgar(evaluaciones: Iterable[Evaluacion], corte: date) -> Juicio | None:
    """El juicio de un participante con lo anterior a `corte`, o None si no hay nada."""
    pins_por_dia: dict[date, list[bool]] = defaultdict(list)
    puntajes: list[float] = []
    sin_confirmar = 0
    desde = corte - timedelta(days=DIAS_RECALIBRACION)
    for e in evaluaciones:
        if e.dia >= corte or e.fui_yo is False:
            continue
        pins_por_dia[e.dia].append(e.con_pin)
        if (
            e.dia >= desde
            and e.modo != PAUSADO
            and e.puntaje is not None
            and math.isfinite(e.puntaje)
        ):
            if _falta_confirmar(e):
                sin_confirmar += 1
            else:
                puntajes.append(e.puntaje)
    if not pins_por_dia:
        return None
    tasas = [
        tasa_pin([MEDIO if p else BAJO for p in pins_por_dia[d]]) for d in sorted(pins_por_dia)
    ]
    con_datos = [t for t in tasas if t is not None]
    return Juicio(
        dia=corte - timedelta(days=1),
        dias_con_datos=len(con_datos),
        ultimas_tasas=tuple(con_datos[-DIAS_SOSTENIDOS:]),
        cambio=cambio_de_habitos(tasas),
        puntajes=len(puntajes),
        umbrales=recalibrar(puntajes),
        sin_confirmar=sin_confirmar,
    )


def hoy_en_lima() -> date:
    return datetime.now(LIMA).date()


# --- Con la PC: lo que guardó el consumidor -----------------------------------


async def juzgar_lo_cerrado(
    local: psycopg.AsyncConnection,
    datos: psycopg.AsyncConnection,
    log: logging.Logger,
    hoy: date | None = None,
) -> dict[str, Juicio]:
    """Juzga a quien todavía no tiene juicio del último día que toca. Idempotente.

    Devuelve el juicio de ese día de cada participante juzgado ahora; antes,
    guarda los que le falten desde el último (`_juzgar_uno`).

    `local` (la PC) con autocommit: cada participante va en su propia
    transacción, y un juicio queda guardado aunque falle el siguiente. `datos`
    (Supabase) solo se lee, para el «fui yo»: Supabase es la autoridad sobre
    esa respuesta. Un participante que falla no frena a los demás: sin juicio,
    vuelve a la lista en la pasada siguiente.
    """
    corte = corte_de(hoy or hoy_en_lima())
    async with local.cursor() as cur:
        await cur.execute(
            f"select distinct e.participante::text from {ESQUEMA}.evaluaciones e"
            f" where e.dia < %s and not exists (select 1 from {ESQUEMA}.juicios j"
            "   where j.participante = e.participante and j.dia = %s)"
            " order by 1",
            (corte, corte - timedelta(days=1)),
        )
        pendientes = [p for (p,) in await cur.fetchall()]
    juicios = {}
    for participante in pendientes:
        try:
            j = await _juzgar_uno(local, datos, participante, corte, log)
        except psycopg.OperationalError:
            raise  # la conexión se cortó: lo demás fallaría igual
        except Exception:
            log.exception("el juicio de %s falló; se reintenta en la pasada siguiente",
                          participante[:8])
            continue
        if j is not None:
            juicios[participante] = j
    return juicios


async def _respuestas(datos: psycopg.AsyncConnection, participante: str) -> dict[str, bool]:
    async with datos.cursor() as cur:
        await cur.execute(
            "select evento_id::text, fui_yo from public.eventos_riesgo"
            " where participante_id = %s and fui_yo is not null",
            (participante,),
        )
        return dict(await cur.fetchall())


async def _juzgar_uno(
    local: psycopg.AsyncConnection,
    datos: psycopg.AsyncConnection,
    participante: str,
    corte: date,
    log: logging.Logger,
) -> Juicio | None:
    """Juzga cada día que le falta, en orden, hasta el anterior a `corte`.

    Empieza el día siguiente a su último juicio, o su primer día con datos, y
    no más de `DIAS_PARA_PONERSE_AL_DIA` atrás: con la PC apagada unos días,
    avisa lo mismo que si hubiera estado prendida. Devuelve el juicio del
    último día, o None si no hubo nada que juzgar.
    """
    j, avisos = None, []
    async with local.transaction(), local.cursor() as cur:
        # `for share`: si el participante se retira mientras tanto, el borrado
        # del consumidor espera a que esto termine y se lleva también el juicio.
        await cur.execute(
            f"select evento_riesgo_id::text, dia, con_pin, modo, puntaje"
            f" from {ESQUEMA}.evaluaciones where participante = %s and dia < %s for share",
            (participante, corte),
        )
        filas = await cur.fetchall()
        if not filas:
            return None  # se retiró entre la lista y ahora
        await cur.execute(
            f"select max(dia) from {ESQUEMA}.juicios where participante = %s and dia < %s",
            (participante, corte),
        )
        (ultimo,) = await cur.fetchone()
        respuestas = await _respuestas(datos, participante)
        evaluaciones = [
            Evaluacion(dia, con_pin, modo, puntaje, respuestas.get(rid))
            for rid, dia, con_pin, modo, puntaje in filas
        ]
        dia = max(
            ultimo + timedelta(days=1) if ultimo else min(e.dia for e in evaluaciones),
            corte - timedelta(days=DIAS_PARA_PONERSE_AL_DIA),
        )
        while dia < corte:
            # None mientras todo lo anterior sea «no fui yo»: ese día no se guarda.
            if (de_ese_dia := juzgar(evaluaciones, dia + timedelta(days=1))) is not None:
                j = de_ese_dia
                if await _guardar(cur, participante, j):
                    avisos.append(j)
            dia += timedelta(days=1)
    for aviso in avisos:  # recién guardados: un aviso no sale de un juicio que no quedó
        CAMBIOS.inc()
        log.warning(
            "cambio de hábitos de %s al %s: tasas de PIN %s; umbrales propuestos %s",
            participante[:8], aviso.dia, _como_pct(aviso.ultimas_tasas), aviso.umbrales,
        )
    return j


async def _guardar(cur: psycopg.AsyncCursor, participante: str, j: Juicio) -> bool:
    """Guarda el juicio si es nuevo; True si además pasa de «no» a «sí»."""
    await cur.execute(
        f"select cambio from {ESQUEMA}.juicios where participante = %s and dia < %s"
        " order by dia desc limit 1",
        (participante, j.dia),
    )
    antes = await cur.fetchone()
    medio, alto = j.umbrales or (None, None)
    await cur.execute(
        f"insert into {ESQUEMA}.juicios (participante, dia, dias_con_datos,"
        " ultimas_tasas, cambio, puntajes, umbral_medio, umbral_alto, sin_confirmar)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s, %s) on conflict do nothing",
        (participante, j.dia, j.dias_con_datos, list(j.ultimas_tasas), j.cambio,
         j.puntajes, medio, alto, j.sin_confirmar),
    )
    return cur.rowcount == 1 and j.cambio and not (antes and antes[0])


def _como_pct(tasas: Iterable[float]) -> str:
    # Con un decimal: 3 de 29 (10,3 %) pasa el límite, y sin decimales se leía «10%».
    return ", ".join(f"{t:.1%}" for t in tasas)


# --- Sin la PC: la prueba de campo, desde el outbox de dev ----------------------


def emparejar(sobres: Iterable[sb.Sobre]) -> list[tuple[sb.Sobre, date, bool | None]]:
    """Cada evaluación con su día de Lima y la respuesta de su dueño, en orden de llegada.

    Incluye las de simulacros, que el juicio no usa y los resultados sí.

    Las mismas reglas que el consumidor (`consumidor.procesar`), paso por paso.
    Hay dos lugares por `eventoRiesgoId`, los dos únicos sin importar de quién:

    - la fila de `eventos_riesgo` en Supabase, donde se anota el «fui yo»: la
      ocupa la primera evaluación posible, también la de un simulacro;
    - la fila de la PC, la que cuenta para el juicio: la ocupa la primera
      evaluación posible que no es un simulacro. Aquí `prueba` sí cuenta: en
      dev, todo lo de los voluntarios llega así.

    Una evaluación imposible (sin día en Lima, o con un puntaje no finito) va a
    la DLQ y no ocupa nada. Una respuesta se anota solo en la fila de quien
    responde: si su evaluación todavía no llegó, queda pendiente, y solo la
    primera (las siguientes que también llegan antes se pierden). La primera
    respuesta que la tabla acepta manda: una con hora anterior a la evaluación
    (otro reloj) la rechaza 0009 y no tapa a la siguiente.
    """
    en_supabase: dict[str, tuple[sb.Sobre, date]] = {}
    en_la_pc: dict[str, tuple[sb.Sobre, date]] = {}
    respuestas: dict[str, bool] = {}
    pendientes: dict[tuple[str, str], tuple[bool, datetime]] = {}

    def responder(participante: str, rid: str, fui_yo: bool, cuando: datetime) -> None:
        fila = en_supabase.get(rid)
        if (
            fila and fila[0].participante == participante and rid not in respuestas
            and cuando >= fila[0].ocurrido_en
        ):
            respuestas[rid] = fui_yo

    for s in sobres:
        rid = s.campo("eventoRiesgoId")
        if s.routing_key == "riesgo.evaluado":
            if (posible := _dia_y_puntaje(s)) is None:
                continue
            pendiente = pendientes.pop((s.participante, rid), None)
            en_supabase.setdefault(rid, (s, posible[0]))
            if pendiente is not None:
                responder(s.participante, rid, *pendiente)
            if not s.es_simulacro:
                en_la_pc.setdefault(rid, (s, posible[0]))
        elif s.routing_key == "riesgo.confirmado":
            fila = en_supabase.get(rid)
            if fila is not None and fila[0].participante == s.participante:
                responder(s.participante, rid, s.campo("fuiYo"), s.ocurrido_en)
            else:
                pendientes.setdefault((s.participante, rid), (s.campo("fuiYo"), s.ocurrido_en))

    # Como `_respuestas`: cuenta la respuesta de la fila de Supabase, si es suya.
    pares = []
    for rid, (s, dia) in en_la_pc.items():
        suya = en_supabase[rid][0].participante == s.participante
        pares.append((s, dia, respuestas.get(rid) if suya else None))
    pares += [
        (s, dia, respuestas.get(rid)) for rid, (s, dia) in en_supabase.items() if s.es_simulacro
    ]
    return pares


def desde_sobres(sobres: Iterable[sb.Sobre]) -> dict[str, list[Evaluacion]]:
    """Lo que cuenta para el juicio, por participante: sin los simulacros."""
    por_participante: dict[str, list[Evaluacion]] = defaultdict(list)
    for s, dia, fui_yo in emparejar(sobres):
        if s.es_simulacro:
            continue
        puntaje = s.campo("puntaje")
        por_participante[s.participante].append(Evaluacion(
            dia=dia,
            con_pin=s.campo("nivel") in (MEDIO, ALTO),
            modo=s.campo("modo"),
            puntaje=None if puntaje is None else float(puntaje),
            fui_yo=fui_yo,
        ))
    return por_participante


def _dia_y_puntaje(s: sb.Sobre) -> tuple[date, float | None] | None:
    """None si la hora no tiene día en Lima o el puntaje no es finito: el
    consumidor manda esas evaluaciones a la DLQ, así que aquí tampoco cuentan."""
    try:
        dia = s.ocurrido_en.astimezone(LIMA).date()
        puntaje = s.campo("puntaje")
        puntaje = None if puntaje is None else float(puntaje)
    except OverflowError:
        return None
    if puntaje is not None and not math.isfinite(puntaje):
        return None
    return dia, puntaje


async def leer_outbox(
    datos: psycopg.AsyncConnection, log: logging.Logger
) -> tuple[list[sb.Sobre], dict[str, str]]:
    """Lo del launcher en el outbox, de los participantes activos, y el código de cada uno.

    Solo para dev: en real el outbox guarda 3 días y el histórico está en la PC.
    Lo que no se puede leer se salta y se cuenta, como en `rellenar`.
    """
    async with datos.cursor() as cur:
        await cur.execute(
            "select p.codigo, e.sobre::text from public.eventos_entrada e"
            " join public.participantes p on p.id = e.participante_id"
            " where p.retirado_en is null and e.tipo = any(%s) order by e.seq",
            ([sb.PREFIJO + t for t in ("riesgo.evaluado.v1", "riesgo.confirmado.v1")],),
        )
        filas = await cur.fetchall()
    codigos, sobres, invalidos = {}, [], 0
    for codigo, texto in filas:
        try:
            s = sb.leer(texto)
        except SobreInvalido as e:
            invalidos += 1
            log.warning("sobre inválido de %s, saltado: %s", codigo, e)
            continue
        codigos[s.participante] = codigo
        sobres.append(s)
    if invalidos:
        log.warning("%d sobres inválidos saltados", invalidos)
    return sobres, codigos


async def juzgar_el_outbox(
    datos: psycopg.AsyncConnection, hoy: date, log: logging.Logger
) -> dict[str, Juicio]:
    """El juicio de cada participante activo con lo que hay en el outbox, por código."""
    sobres, codigos = await leer_outbox(datos, log)
    corte = corte_de(hoy)
    juicios = {}
    for participante, evaluaciones in desde_sobres(sobres).items():
        if (j := juzgar(evaluaciones, corte)) is not None:
            juicios[codigos[participante]] = j
    return juicios


# --- Línea de comandos ----------------------------------------------------------


def _imprimir(juicios: dict[str, Juicio]) -> None:
    if not juicios:
        print("nadie que juzgar")
        return
    for quien, j in sorted(juicios.items()):
        umbrales = (
            f"P{PERCENTIL_MEDIO} {j.umbrales[0]:.6g}, P{PERCENTIL_ALTO} {j.umbrales[1]:.6g}"
            if j.umbrales
            else f"sin recalibrar ({j.puntajes} de 100 puntajes)"
        )
        if j.sin_confirmar:
            umbrales += f"; {j.sin_confirmar} con PIN y sin «Fui yo», fuera"
        print(
            f"{quien[:8]}  al {j.dia}  {j.dias_con_datos} días con datos"
            f"  últimas tasas: {_como_pct(j.ultimas_tasas) or '—'}"
            f"  {'CAMBIO DE HÁBITOS' if j.cambio else 'sin cambio'}  {umbrales}"
        )


def _url(nombre: str) -> str:
    if url := os.getenv(nombre):
        return url
    raise SystemExit(f"Falta {nombre}: correr con --env-file")


def _dia_del_juicio(texto: str) -> date:
    """`--hoy`: una fecha AAAA-MM-DD con lugar para la espera y los días de recalibración."""
    hoy = date.fromisoformat(texto)
    try:
        corte_de(hoy) - timedelta(days=DIAS_RECALIBRACION)
    except OverflowError:
        raise argparse.ArgumentTypeError(f"{texto} no tiene {DIAS_RECALIBRACION} días antes"
        ) from None
    return hoy


async def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m adaptacion_svc.juicio", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--outbox", action="store_true",
                   help="juzgar con el outbox de SUPABASE_DB_URL (la prueba de campo, en dev),"
                        " sin escribir nada")
    p.add_argument("--hoy", type=_dia_del_juicio, default=None,
                   help="con --outbox, juzgar como si se corriera este día (AAAA-MM-DD), que"
                        " llega hasta dos días antes; por defecto, hoy en Lima")
    args = p.parse_args(argv)
    if args.hoy and not args.outbox:
        # En la PC el juicio queda guardado: con otra fecha, el «antes» del
        # siguiente juicio sería falso y el aviso podría repetirse o perderse.
        p.error("--hoy solo va con --outbox")
    log = obs.configurar_log("juicio")
    hoy = args.hoy or hoy_en_lima()
    async with await psycopg.AsyncConnection.connect(_url("SUPABASE_DB_URL"),
                                                     autocommit=True) as datos:
        if args.outbox:
            _imprimir(await juzgar_el_outbox(datos, hoy, log))
            return
        from . import consumidor  # aquí y no arriba: el consumidor importa este módulo

        async with await psycopg.AsyncConnection.connect(_url("SERVICIOS_DB_URL"),
                                                         autocommit=True) as local:
            # Como `calidad_svc.recalcular`: en una PC sin el consumidor nuevo
            # desplegado, crea lo que falta en vez de terminar con un traceback.
            async with local.cursor() as cur:
                await consumidor.preparar(cur)
            _imprimir(await juzgar_lo_cerrado(local, datos, log, hoy))


if __name__ == "__main__":
    bucle.ejecutar(main())
