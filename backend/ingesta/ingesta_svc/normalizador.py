"""Del sobre a las tablas de datos.

Desde la versión 2.2 del plan (§8.5) cada evento se reparte en dos bases:

- **La PC** (`a_la_pc`): una copia del sobre en `ingesta.eventos` y, según el
  tipo, `ingesta.sesiones`, `ingesta.usos` o `ingesta.movimiento`. Es el grueso
  del histórico y lo lee solo `ml/`.
- **Supabase** (`a_supabase`): `ubicaciones` y `simulacros`, que necesitan
  `fn_exportar_datos` (derecho de acceso) y la reducción de coordenadas.

Cada función recibe el cursor de una transacción ya abierta en su base, así que
o se guardan todas las escrituras de esa base o ninguna. Todas llevan
`on conflict do nothing` sobre el id del evento: si un evento llega dos veces,
el índice único evita la fila duplicada aunque la marca de idempotencia fallara.
"""

from __future__ import annotations

import json
import logging

from contextapp_comun import Permanente, Sobre
from psycopg import AsyncCursor

ESQUEMA = "ingesta"

# Los tipos que sabe normalizar. Se comprueba antes de escribir nada en ninguna
# de las dos bases: un tipo desconocido va a la DLQ sin dejar medio evento.
CONOCIDOS = frozenset(
    {
        "sesion.iniciada",
        "sesion.terminada",
        "uso.registrado",
        "ubicacion.muestreada",
        "movimiento.cambiado",
        "celular.muestreado",
        "simulacro.iniciado",
        "simulacro.terminado",
        "consentimiento.cambiado",
        "participante.retirado",
    }
)

# Los únicos tipos que escriben en Supabase (ver a_supabase). Para el resto, que
# son 9 de cada 10 eventos, la ingesta no abre la transacción allá: vacía igual
# costaba ~200 ms por evento (BEGIN y COMMIT hasta São Paulo, medido el 20/11) y
# topaba la ingesta en ~150 eventos por minuto. test_normalizador.py comprueba
# que esta lista coincide con lo que a_supabase escribe de verdad.
A_SUPABASE = frozenset(
    {
        "ubicacion.muestreada",
        "simulacro.iniciado",
        "simulacro.terminado",
        "participante.retirado",
    }
)

# Lo que se borra al retirarse, en cada base. En la PC, `usos` primero porque
# es la tabla grande, y `eventos` al final, porque es la copia que permitiría
# rehacer las demás si el borrado se cortara a la mitad.
#
# En Supabase solo quedan `participantes` (su código no se reutiliza) y
# `consentimientos` (la prueba de qué aceptó y cuándo se retiró). Una prueba de
# integración falla si aparece una tabla nueva con `participante_id` que no esté
# aquí: test_derechos.py.
TABLAS_SUPABASE_DEL_PARTICIPANTE = (
    "ubicaciones",
    "simulacros",
    "perfil_participante",
    "apps_criticas_participante",
    "usos",
    "sesiones",
    "movimiento",
    "eventos_riesgo",
    "modelos",
)
TABLAS_PC_DEL_PARTICIPANTE = ("usos", "movimiento", "celular", "sesiones", "eventos")


def comprobar(s: Sobre) -> None:
    """Lanza Permanente si no sabe qué es el evento."""
    if s.routing_key not in CONOCIDOS:
        # La cola está enlazada a tipos concretos. Si llega otro, alguien
        # cambió definitions.json sin tocar esto: a la DLQ, no a reintentos.
        raise Permanente(f"ingesta no sabe normalizar {s.routing_key!r}")


# --- Supabase ----------------------------------------------------------------


async def a_supabase(cur: AsyncCursor, s: Sobre, log: logging.Logger) -> None:
    match s.routing_key:
        case "ubicacion.muestreada":
            await _ubicacion(cur, s)
        case "simulacro.iniciado" | "simulacro.terminado":
            await _simulacro(cur, s)
        case "participante.retirado":
            await _borrar(cur, "public", TABLAS_SUPABASE_DEL_PARTICIPANTE, s, log, "Supabase")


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


# --- La PC -------------------------------------------------------------------


async def a_la_pc(cur: AsyncCursor, s: Sobre, log: logging.Logger) -> None:
    if s.routing_key == "participante.retirado":
        # Ni la copia cruda del retiro se guarda: lo único que queda es la
        # marca de idempotencia de este evento (ver consumidor).
        await _borrar(cur, ESQUEMA, TABLAS_PC_DEL_PARTICIPANTE, s, log, "la PC")
        return

    await _copia(cur, s)
    match s.routing_key:
        case "sesion.iniciada":
            await _sesion_iniciada(cur, s)
        case "sesion.terminada":
            await _sesion_terminada(cur, s)
        case "uso.registrado":
            await _uso(cur, s)
        case "movimiento.cambiado":
            await _movimiento(cur, s)
        case "celular.muestreado":
            await _celular(cur, s)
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


async def _copia(cur: AsyncCursor, s: Sobre) -> None:
    await cur.execute(
        f"insert into {ESQUEMA}.eventos (id, participante_id, tipo, sobre, recibido_en)"
        " values (%s, %s, %s, %s, %s) on conflict (id) do nothing",
        (s.id, s.participante, s.tipo, json.dumps(s.crudo, ensure_ascii=False), s.recibido_en),
    )


async def _sesion_iniciada(cur: AsyncCursor, s: Sobre) -> None:
    await cur.execute(
        f"insert into {ESQUEMA}.sesiones"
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
        f"insert into {ESQUEMA}.sesiones"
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


async def _uso(cur: AsyncCursor, s: Sobre) -> None:
    await cur.execute(
        f"insert into {ESQUEMA}.usos"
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


async def _movimiento(cur: AsyncCursor, s: Sobre) -> None:
    await cur.execute(
        f"insert into {ESQUEMA}.movimiento"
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


async def _celular(cur: AsyncCursor, s: Sobre) -> None:
    """Batería y tipo de conexión (PLAN §7.1, §11.1). No es variable del modelo:
    sirve para medir el consumo de la app y explicar huecos de captura."""
    await cur.execute(
        f"insert into {ESQUEMA}.celular"
        " (participante_id, evento_id, capturado_en, bateria_pct, cargando,"
        "  ahorro_energia, red, origen)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s)"
        " on conflict (evento_id) do nothing",
        (
            s.participante,
            s.id,
            s.ocurrido_en,
            s.campo("bateriaPct"),
            s.campo("cargando"),
            s.campo("ahorroEnergia"),
            s.campo("red"),
            s.origen,
        ),
    )


# --- Retiro ------------------------------------------------------------------


async def _borrar(
    cur: AsyncCursor,
    esquema: str,
    tablas: tuple[str, ...],
    s: Sobre,
    log: logging.Logger,
    donde: str,
) -> None:
    """Coreografía de `participante.retirado`: cada base borra lo suyo.

    Las tablas con `on delete cascade` sobre `participantes` no se vacían
    solas: el participante sigue existiendo (solo tiene `retirado_en`), porque
    su código no se puede reutilizar. Hay que borrar tabla por tabla.
    """
    borrados = {}
    for tabla in tablas:
        await cur.execute(
            f"delete from {esquema}.{tabla} where participante_id = %s", (s.participante,)
        )
        borrados[tabla] = cur.rowcount

    log.warning(
        "participante %s retirado: en %s se borró %s",
        s.participante[:8],
        donde,
        ", ".join(f"{n} de {t}" for t, n in borrados.items() if n) or "nada",
    )
