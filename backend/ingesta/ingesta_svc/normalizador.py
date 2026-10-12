"""Del sobre a las tablas de datos de Supabase.

Un `match` por routing key y una función por tipo de evento. Cada una recibe el
cursor de una transacción ya abierta, así que o se guardan todas las escrituras
de un evento o ninguna.

Todas las escrituras llevan `on conflict do nothing` sobre `evento_id`, que es
el segundo cinturón: si la marca de idempotencia se perdiera por cualquier
motivo, el índice único de la tabla evita la fila duplicada igual.
"""

from __future__ import annotations

import logging

from contextapp_comun import Permanente, Sobre
from psycopg import AsyncCursor

ESQUEMA = "ingesta"

# Lo que se borra al retirarse, en este orden. `usos` primero porque es la
# tabla grande; si el borrado se cortara a la mitad, lo que queda es menos.
TABLAS_DEL_PARTICIPANTE = ("usos", "ubicaciones", "movimiento", "sesiones", "simulacros")


async def normalizar(cur: AsyncCursor, s: Sobre, log: logging.Logger) -> None:
    """Persiste el evento. Lanza Permanente si no sabe qué es."""
    match s.routing_key:
        case "sesion.iniciada":
            await _sesion_iniciada(cur, s)
        case "sesion.terminada":
            await _sesion_terminada(cur, s)
        case "uso.registrado":
            await _uso(cur, s)
        case "ubicacion.muestreada":
            await _ubicacion(cur, s)
        case "movimiento.cambiado":
            await _movimiento(cur, s)
        case "simulacro.iniciado" | "simulacro.terminado":
            await _simulacro(cur, s)
        case "consentimiento.cambiado":
            # No hay nada que normalizar: el estado vive en `consentimientos`,
            # que escribe Supabase. Lo que importa es que el evento llegó y
            # quedó marcado; el que actúa sobre la revocación es cada servicio
            # al decidir si usa ese tipo de dato.
            log.info(
                "consentimiento de %s: %s = %s",
                s.participante[:8],
                s.campo("tipo"),
                s.campo("vigente"),
            )
        case "participante.retirado":
            await _retirar(cur, s, log)
        case otro:
            # La cola está enlazada a tipos concretos. Si llega otro, alguien
            # cambió definitions.json sin tocar esto: a la DLQ, no a reintentos.
            raise Permanente(f"ingesta no sabe normalizar {otro!r}")


# --- Sesiones -----------------------------------------------------------------


async def _sesion_iniciada(cur: AsyncCursor, s: Sobre) -> None:
    await cur.execute(
        "insert into public.sesiones"
        " (participante_id, sesion_id, iniciada_en, origen)"
        " values (%s, %s, %s, %s)"
        " on conflict (participante_id, sesion_id) do nothing",
        (s.participante, s.campo("sesionId"), s.ocurrido_en, s.origen),
    )


async def _sesion_terminada(cur: AsyncCursor, s: Sobre) -> None:
    """Cierra la sesión. Si el evento de apertura no llegó, la crea.

    El orden está garantizado por el `seq` del outbox, así que esto no debería
    pasar. Pero si pasara —un evento de apertura con sobre inválido, por
    ejemplo— perder el cierre y sus agregados sería peor que tener una sesión
    con `iniciada_en` deducida restando la duración.
    """
    await cur.execute(
        "insert into public.sesiones"
        " (participante_id, sesion_id, iniciada_en, terminada_en, duracion_s,"
        "  apps_abiertas, apps_criticas_abiertas, origen)"
        " values (%s, %s, %s - make_interval(secs => %s), %s, %s, %s, %s, %s)"
        " on conflict (participante_id, sesion_id) do update set"
        "  terminada_en = excluded.terminada_en,"
        "  duracion_s = excluded.duracion_s,"
        "  apps_abiertas = excluded.apps_abiertas,"
        "  apps_criticas_abiertas = excluded.apps_criticas_abiertas",
        (
            s.participante,
            s.campo("sesionId"),
            s.ocurrido_en,
            s.campo("duracionS"),
            s.ocurrido_en,
            s.campo("duracionS"),
            s.campo("appsAbiertas"),
            s.campo("appsCriticasAbiertas"),
            s.origen,
        ),
    )


# --- Uso de apps --------------------------------------------------------------


async def _uso(cur: AsyncCursor, s: Sobre) -> None:
    await cur.execute(
        "insert into public.usos"
        " (participante_id, evento_id, sesion_id, paquete, paquete_hash,"
        "  categoria, es_critica, abierta_en, duracion_s, posicion_en_sesion,"
        "  segundos_desde_desbloqueo, categoria_anterior, latitud, longitud,"
        "  actividad, origen)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
        " on conflict (evento_id) do nothing",
        (
            s.participante,
            s.id,
            s.campo("sesionId"),
            s.campo("paquete"),
            s.campo("paqueteHash"),
            s.campo("categoria"),
            s.campo("esCritica"),
            s.campo("abiertaEn"),
            s.campo("duracionS"),
            s.campo("posicionEnSesion"),
            s.campo("segundosDesdeDesbloqueo"),
            s.campo("categoriaAnterior"),
            s.campo("latitud"),
            s.campo("longitud"),
            s.campo("actividad"),
            s.origen,
        ),
    )


# --- Ubicación y movimiento ---------------------------------------------------


async def _ubicacion(cur: AsyncCursor, s: Sobre) -> None:
    await cur.execute(
        "insert into public.ubicaciones"
        " (participante_id, evento_id, capturado_en, latitud, longitud,"
        "  precision_m, fuente, origen)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s)"
        " on conflict (evento_id) do nothing",
        (
            s.participante,
            s.id,
            s.ocurrido_en,
            s.campo("latitud"),
            s.campo("longitud"),
            s.campo("precisionM"),
            s.campo("fuente"),
            s.origen,
        ),
    )


async def _movimiento(cur: AsyncCursor, s: Sobre) -> None:
    await cur.execute(
        "insert into public.movimiento"
        " (participante_id, evento_id, cambiado_en, actividad, transicion,"
        "  velocidad_ms, origen)"
        " values (%s, %s, %s, %s, %s, %s, %s)"
        " on conflict (evento_id) do nothing",
        (
            s.participante,
            s.id,
            s.ocurrido_en,
            s.campo("actividad"),
            s.campo("transicion"),
            s.campo("velocidadMs"),
            s.origen,
        ),
    )


# --- Simulacros ---------------------------------------------------------------


async def _simulacro(cur: AsyncCursor, s: Sobre) -> None:
    """Reconcilia la fila de `simulacros`.

    La app ya la escribe directo por RLS (para eso está su política), así que
    normalmente aquí no hay nada que hacer. Esto existe para el caso en que la
    app no pudo: el `update` del cierre necesita red en ese momento, mientras
    que el evento se queda en el buffer local y llega cuando haya conexión. Sin
    esta reconciliación, un simulacro cerrado sin cobertura quedaría abierto
    para siempre y el índice único impediría abrir el siguiente.
    """
    simulacro_id = s.campo("simulacroId")
    if s.routing_key == "simulacro.iniciado":
        await cur.execute(
            "insert into public.simulacros"
            " (id, participante_id, escenario, iniciado_en)"
            " values (%s, %s, %s, %s) on conflict (id) do nothing",
            (simulacro_id, s.participante, s.campo("escenario"), s.ocurrido_en),
        )
    else:
        await cur.execute(
            "update public.simulacros set terminado_en = %s"
            " where id = %s and participante_id = %s and terminado_en is null",
            (s.ocurrido_en, simulacro_id, s.participante),
        )


# --- Retiro -------------------------------------------------------------------


async def _retirar(cur: AsyncCursor, s: Sobre, log: logging.Logger) -> None:
    """Coreografía de `participante.retirado`: borrar lo propio.

    Las tablas con `on delete cascade` sobre `participantes` no se vacían
    solas: el participante sigue existiendo (solo tiene `retirado_en`), porque
    su código no se puede reutilizar. Hay que borrar tabla por tabla.

    Las marcas de idempotencia NO se borran aquí: viven en el Postgres local
    del servicio y esta transacción es de Supabase. Las borra el consumidor,
    después de que esta transacción haya hecho commit.
    """
    borrados = {}
    for tabla in TABLAS_DEL_PARTICIPANTE:
        await cur.execute(
            f"delete from public.{tabla} where participante_id = %s", (s.participante,)
        )
        borrados[tabla] = cur.rowcount

    log.warning(
        "participante %s retirado: borrado %s",
        s.participante[:8],
        ", ".join(f"{n} de {t}" for t, n in borrados.items() if n) or "nada",
    )
