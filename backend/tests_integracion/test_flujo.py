"""El flujo completo: outbox → relay → bus → ingesta → tablas de datos.

Es lo único que prueba que las piezas encajan. Las pruebas unitarias dicen que
cada una hace lo suyo; esto dice que el sobre que escribe `fn_publicar_evento`
es el que lee el consumidor, que la routing key lleva el evento a la cola
correcta y que la fila termina donde `ml/extraccion.py` la va a buscar.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import uuid
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from calidad_svc import cobertura
from calidad_svc import consumidor as consumidor_calidad
from conftest import LIMA, SIN_ENTORNO, como_json, sobre
from contextapp_comun import Publicador, bus, idempotencia
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb
from ingesta_svc import almacen_local, barrido, consumidor, rellenar
from ingesta_svc.consumidor import _procesar
from ingesta_svc.normalizador import ESQUEMA
from psycopg import errors as pg
from relay_svc import ida, outbox

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]

SESION = "7f3a1c20-0000-4000-8000-0000000000aa"
LOG = obs.configurar_log("prueba")


async def _ingerir(servicios, datos, crudo: dict) -> None:  # noqa: ARG001
    """Pasa un sobre por el consumidor de ingesta, sin bus de por medio."""
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await almacen_local.preparar(cur)
    datos_tx = await _sin_autocommit()
    await _procesar(servicios, datos_tx, sb.leer(crudo), LOG)
    await datos_tx.close()


async def _sin_autocommit():
    """_procesar abre transacciones, así que necesita autocommit apagado."""
    return await psycopg.AsyncConnection.connect(
        os.environ["SUPABASE_DB_URL"], autocommit=False
    )


# --- Normalización -----------------------------------------------------------


async def test_lo_que_no_escribe_en_supabase_no_abre_transaccion_alla(servicios, alta):
    """20/11: una transacción vacía en Supabase costaba ~200 ms por evento y
    topaba la ingesta en ~150 por minuto. Con la conexión a Supabase cerrada,
    un uso tiene que guardarse igual en la PC; una ubicación, en cambio, sí la
    necesita y tiene que fallar sin dejar la marca de procesado."""
    p = alta
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await almacen_local.preparar(cur)
    cerrada = await _sin_autocommit()
    await cerrada.close()

    uso = sobre(
        "uso.registrado.v1",
        {
            "sesionId": SESION,
            "paquete": "com.bcp.innovacxion.yapeapp",
            "categoria": "billetera",
            "esCritica": True,
            "abiertaEn": "2026-10-20T08:15:04-05:00",
            "duracionS": 73,
            "posicionEnSesion": 1,
            "segundosDesdeDesbloqueo": 4,
            "latitud": -12.0464,
            "longitud": -77.0428,
            "actividad": "quieto",
        },
        p,
        sesion=SESION,
    )
    await _procesar(servicios, cerrada, sb.leer(uso), LOG)

    ubicacion = sobre(
        "ubicacion.muestreada.v1",
        {"latitud": -12.0464, "longitud": -77.0428, "precisionM": 12.5, "fuente": "gps"},
        p,
    )
    with pytest.raises(psycopg.OperationalError):
        await _procesar(servicios, cerrada, sb.leer(ubicacion), LOG)

    async with servicios.cursor() as cur:
        await cur.execute("select count(*) from ingesta.eventos where id = %s", (uso["id"],))
        assert (await cur.fetchone())[0] == 1, "el uso no llegó a la PC"
        assert await idempotencia.ya_procesado(cur, ESQUEMA, uso["id"])
        assert not await idempotencia.ya_procesado(cur, ESQUEMA, ubicacion["id"]), (
            "una ubicación que no llegó a Supabase quedó marcada como procesada"
        )


async def test_una_sesion_y_sus_usos_llegan_a_las_tablas(servicios, datos, alta):
    p = alta

    await _ingerir(servicios, datos, sobre("sesion.iniciada.v1", {"sesionId": SESION}, p))
    await _ingerir(
        servicios,
        datos,
        sobre(
            "uso.registrado.v1",
            {
                "sesionId": SESION,
                "paquete": "com.bcp.innovacxion.yapeapp",
                "categoria": "billetera",
                "esCritica": True,
                "abiertaEn": "2026-10-20T08:15:04-05:00",
                "duracionS": 73,
                "posicionEnSesion": 1,
                "segundosDesdeDesbloqueo": 4,
                "latitud": -12.0464,
                "longitud": -77.0428,
                "actividad": "quieto",
            },
            p,
            sesion=SESION,
        ),
    )
    await _ingerir(
        servicios,
        datos,
        sobre(
            "sesion.terminada.v1",
            {
                "sesionId": SESION,
                "duracionS": 184,
                "appsAbiertas": 1,
                "appsCriticasAbiertas": 1,
            },
            p,
            sesion=SESION,
        ),
    )

    # El histórico vive en la PC desde la versión 2.2 del plan (§8.5).
    async with servicios.cursor() as cur:
        await cur.execute(
            f"select duracion_s, apps_criticas_abiertas, terminada_en"
            f" from {ESQUEMA}.sesiones where participante_id = %s",
            (p,),
        )
        fila = await cur.fetchone()
        assert fila is not None, "la sesión no se guardó en la PC"
        assert fila[0] == 184, "sesion.terminada tiene que cerrar la que abrió la otra"
        assert fila[1] == 1
        assert fila[2] is not None

        await cur.execute(
            f"select categoria, es_critica, latitud, actividad, paquete_hash"
            f" from {ESQUEMA}.usos where participante_id = %s",
            (p,),
        )
        uso = await cur.fetchone()
        assert uso[0] == "billetera"
        assert uso[1] is True
        assert float(uso[2]) == pytest.approx(-12.0464)
        assert uso[3] == "quieto"
        assert uso[4] is None, "la app está en el catálogo: va el paquete, no el hash"

        await cur.execute(
            f"select count(*) from {ESQUEMA}.eventos where participante_id = %s", (p,)
        )
        assert (await cur.fetchone())[0] == 3, "cada sobre deja su copia cruda en la PC"

    async with datos.cursor() as cur:
        await cur.execute("select count(*) from public.usos where participante_id = %s", (p,))
        assert (await cur.fetchone())[0] == 0, "usos ya no se escribe en Supabase"


async def test_el_mismo_evento_dos_veces_no_duplica(servicios, datos, alta):
    """RabbitMQ entrega al menos una vez: esto pasa de verdad."""
    p = alta
    crudo = sobre(
        "ubicacion.muestreada.v1",
        {"latitud": -12.0464, "longitud": -77.0428, "fuente": "fused"},
        p,
    )

    await _ingerir(servicios, datos, crudo)
    await _ingerir(servicios, datos, crudo)
    await _ingerir(servicios, datos, crudo)

    async with datos.cursor() as cur:
        await cur.execute(
            "select count(*) from public.ubicaciones where participante_id = %s", (p,)
        )
        assert (await cur.fetchone())[0] == 1


async def test_un_uso_sin_ubicacion_se_guarda_igual(servicios, datos, alta):
    """Degradación elegante: el participante revocó la ubicación y el modelo T
    sigue teniendo con qué trabajar (PLAN §10)."""
    p = alta
    await _ingerir(
        servicios,
        datos,
        sobre(
            "uso.registrado.v1",
            {
                "sesionId": SESION,
                "paqueteHash": "a" * 64,
                "categoria": "otro",
                "esCritica": False,
                "abiertaEn": "2026-10-20T08:15:00-05:00",
                "duracionS": 5,
                "posicionEnSesion": 1,
                "segundosDesdeDesbloqueo": 0,
            },
            p,
        ),
    )
    async with servicios.cursor() as cur:
        await cur.execute(
            f"select paquete, paquete_hash, latitud from {ESQUEMA}.usos"
            " where participante_id = %s",
            (p,),
        )
        fila = await cur.fetchone()
        assert fila[0] is None
        assert fila[1] == "a" * 64, "una app fuera del catálogo va como hash"
        assert fila[2] is None


async def test_el_estado_del_celular_llega_a_la_pc(servicios, datos, alta):
    """El «Estado del celular» que promete el consentimiento (PLAN §7.1)."""
    p = alta
    await _ingerir(
        servicios,
        datos,
        sobre(
            "celular.muestreado.v1",
            {"bateriaPct": 64, "cargando": True, "ahorroEnergia": False, "red": "wifi"},
            p,
        ),
    )
    async with servicios.cursor() as cur:
        await cur.execute(
            f"select bateria_pct, cargando, ahorro_energia, red"
            f" from {ESQUEMA}.celular where participante_id = %s",
            (p,),
        )
        assert await cur.fetchone() == (64, True, False, "wifi")


async def test_retirarse_borra_todo_lo_del_participante(servicios, datos, alta):
    p = alta
    await _ingerir(servicios, datos, sobre("sesion.iniciada.v1", {"sesionId": SESION}, p))
    await _ingerir(
        servicios,
        datos,
        sobre(
            "ubicacion.muestreada.v1",
            {"latitud": -12.0, "longitud": -77.0, "fuente": "gps"},
            p,
        ),
    )

    retiro = sobre("participante.retirado.v1", {"retiradoEn": "2026-11-05T19:42:11Z"}, p)
    retiro["source"] = "/contextapp/supabase"
    await _ingerir(servicios, datos, retiro)

    async with datos.cursor() as cur:
        # El retiro completo, tabla por tabla, está en test_derechos.py.
        for tabla in ("ubicaciones", "simulacros"):
            await cur.execute(
                f"select count(*) from public.{tabla} where participante_id = %s", (p,)
            )
            assert (await cur.fetchone())[0] == 0, f"quedaron filas en {tabla} (Supabase)"

    async with servicios.cursor() as cur:
        for tabla in ("sesiones", "usos", "movimiento", "celular", "eventos"):
            await cur.execute(
                f"select count(*) from {ESQUEMA}.{tabla} where participante_id = %s", (p,)
            )
            assert (await cur.fetchone())[0] == 0, f"quedaron filas en {tabla} (PC)"

        await cur.execute(
            f"select count(*) from {ESQUEMA}.eventos_procesados where participante = %s",
            (p,),
        )
        # Queda solo la marca del propio evento de retiro.
        assert (await cur.fetchone())[0] == 1


# --- Recuperación ------------------------------------------------------------


async def test_rellenar_repone_lo_que_se_perdio_en_las_dos_bases(servicios, datos, alta):
    """La pérdida del 01/11: eventos marcados como procesados pero sin sus
    filas (una transacción mezclada deshizo las escrituras de otra). Mientras
    sigan en el outbox, rellenar los repone en la PC y en Supabase."""
    p = alta
    uso = sobre(
        "uso.registrado.v1",
        {
            "sesionId": SESION,
            "paqueteHash": "b" * 64,
            "categoria": "redes",
            "esCritica": False,
            "abiertaEn": "2026-10-28T17:50:00-05:00",
            "duracionS": 11,
            "posicionEnSesion": 1,
            "segundosDesdeDesbloqueo": 2,
        },
        p,
    )
    ubicacion = sobre(
        "ubicacion.muestreada.v1", {"latitud": -12.05, "longitud": -77.04, "fuente": "fused"}, p
    )
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await almacen_local.preparar(cur)
    async with datos.cursor() as cur:
        for s in (uso, ubicacion):
            await cur.execute(
                "insert into public.eventos_entrada"
                " (id, participante_id, tipo, sobre, recibido_en, publicado_en)"
                " values (%s, %s, %s, %s, now(), now())",
                (s["id"], p, s["type"], como_json(s)),
            )
    # Marcados como procesados, pero sin filas: lo que dejó el error.
    async with servicios.cursor() as cur:
        for s in (uso, ubicacion):
            await idempotencia.marcar(cur, ESQUEMA, s["id"], p, s["type"])

    await rellenar.rellenar()

    async with servicios.cursor() as cur:
        await cur.execute(f"select count(*) from {ESQUEMA}.usos where evento_id = %s", (uso["id"],))
        assert (await cur.fetchone())[0] == 1, "el uso perdido vuelve a la PC"
    async with datos.cursor() as cur:
        await cur.execute(
            "select count(*) from public.ubicaciones where evento_id = %s", (ubicacion["id"],)
        )
        assert (await cur.fetchone())[0] == 1, "la ubicación perdida vuelve a Supabase"

    await rellenar.rellenar()  # repetirlo no duplica nada
    async with servicios.cursor() as cur:
        await cur.execute(f"select count(*) from {ESQUEMA}.usos where evento_id = %s", (uso["id"],))
        assert (await cur.fetchone())[0] == 1



@contextlib.asynccontextmanager
async def _sin_los_triggers_del_outbox(datos):
    """Un cursor que inserta en el outbox sin pasar por sus triggers.

    Para cargar filas como las que entraban antes de la 0023 (S18): el backend
    tiene que seguir aguantándolas, porque pueden quedar en el outbox de un
    proyecto donde la migración llegó después. `session_replication_role =
    replica` apaga los triggers solo en esta transacción.
    """
    async with datos.transaction(), datos.cursor() as cur:
        await cur.execute("set local session_replication_role = replica")
        yield cur


async def test_rellenar_salta_lo_que_no_se_lee_o_no_cabe_y_repone_lo_de_atras(
    servicios, datos, alta, capsys
):
    """Lo que el consumidor manda a la DLQ sigue en el outbox (el barrido solo
    borra lo que tiene copia en la PC): si rellenar se cortara ahí, ninguna
    corrida repondría lo que viene detrás. Cada mala se cuenta una vez, como
    inválida, y no como copiada."""
    p = alta
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await almacen_local.preparar(cur)
    copiados_0, invalidos_0 = await rellenar.rellenar()  # lo que ya hay en la base

    data = {"sesionId": SESION, "duracionS": 0, "appsAbiertas": 0, "appsCriticasAbiertas": 0}
    enorme = sobre("sesion.terminada.v1", data, p)
    hondo = sobre("sesion.terminada.v1", data, p)
    grande = sobre("sesion.terminada.v1", {**data, "duracionS": 3_000_000_000}, p)
    # Un check violado en Supabase: el simulacro termina antes de empezar.
    sid = str(uuid.uuid4())
    t = datetime(2026, 11, 21, 10, 0, 0, tzinfo=LIMA)
    ini = sobre("simulacro.iniciado.v1", {"simulacroId": sid, "escenario": "A"}, p,
                origen="simulacro", momento=t)
    fin = sobre("simulacro.terminado.v1", {"simulacroId": sid}, p,
                origen="simulacro", momento=t - timedelta(hours=1))
    sano = sobre("sesion.iniciada.v1", {"sesionId": str(uuid.uuid4())}, p)
    filas = (enorme, hondo, grande, ini, fin, sano)  # en este orden de seq
    textos = {s["id"]: como_json(s) for s in filas}
    textos[enorme["id"]] = textos[enorme["id"]].replace('"duracionS": 0', '"duracionS": 1e5000')
    textos[hondo["id"]] = textos[hondo["id"]].replace(
        '"duracionS": 0', '"duracionS": ' + "[" * 3000 + "0" + "]" * 3000
    )
    # Desde la 0023 Supabase ya no deja entrar enorme, hondo ni grande: son
    # filas de antes, que el outbox de real puede tener todavía.
    async with _sin_los_triggers_del_outbox(datos) as cur:
        for s in filas:
            await cur.execute(
                "insert into public.eventos_entrada"
                " (id, participante_id, tipo, sobre, recibido_en, publicado_en)"
                " values (%s, %s, %s, %s, now(), now())",
                (s["id"], p, s["type"], textos[s["id"]]),
            )
    capsys.readouterr()

    copiados, invalidos = await rellenar.rellenar()

    assert invalidos - invalidos_0 == 4, "enorme, hondo, grande y fin"
    assert copiados - copiados_0 == 2, "ini y sano"
    assert await _guardado_en_la_pc(servicios, sano["id"]), "lo de atrás no se repuso"
    assert await _guardado_en_la_pc(servicios, ini["id"])
    assert not await _guardado_en_la_pc(servicios, grande["id"])
    assert not await _guardado_en_la_pc(servicios, fin["id"])
    salida = capsys.readouterr().out
    assert re.search(
        r'CheckViolation: new row .* violates check constraint "simulacros\w*"', salida
    )
    assert "Failing row" not in salida, "el log copió la fila rechazada"

# --- Barrido del outbox ------------------------------------------------------


async def _al_outbox(datos, p: str, *, publicado: str | None) -> str:
    """Una fila del outbox con `publicado_en` = now() - [publicado] (o nula)."""
    crudo = sobre("sesion.iniciada.v1", {"sesionId": SESION}, p)
    async with datos.cursor() as cur:
        await cur.execute(
            "insert into public.eventos_entrada"
            " (id, participante_id, tipo, sobre, recibido_en, publicado_en)"
            " values (%s, %s, %s, %s, now(),"
            "  case when %s::text is null then null else now() - %s::interval end)",
            (crudo["id"], p, crudo["type"], como_json(crudo), publicado, publicado),
        )
    return crudo["id"]


async def _sigue(datos, evento_id: str) -> bool:
    async with datos.cursor() as cur:
        await cur.execute("select 1 from public.eventos_entrada where id = %s", (evento_id,))
        return await cur.fetchone() is not None


async def test_el_barrido_borra_solo_lo_viejo_que_ya_esta_en_la_pc(servicios, datos, alta):
    """Es lo único que se borra en Supabase: nunca algo que la PC no tenga."""
    p = alta
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await almacen_local.preparar(cur)

    viejo_en_pc = await _al_outbox(datos, p, publicado="4 days")
    viejo_sin_pc = await _al_outbox(datos, p, publicado="4 days")
    nuevo_en_pc = await _al_outbox(datos, p, publicado="1 hour")
    sin_publicar = await _al_outbox(datos, p, publicado=None)

    async with servicios.cursor() as cur:
        for eid in (viejo_en_pc, nuevo_en_pc, sin_publicar):
            await cur.execute(
                f"insert into {ESQUEMA}.eventos (id, participante_id, tipo, sobre)"
                " values (%s, %s, 'pe.uni.contextapp.sesion.iniciada.v1', '{}')",
                (eid, p),
            )
        # Ingerido antes de la 2.2: tiene marca pero no copia. No se puede borrar.
        await idempotencia.marcar(
            cur, ESQUEMA, viejo_sin_pc, p, "pe.uni.contextapp.sesion.iniciada.v1"
        )

    await barrido.barrer(servicios, datos, LOG)

    assert not await _sigue(datos, viejo_en_pc), "publicado hace 4 días y en la PC: se borra"
    assert await _sigue(datos, viejo_sin_pc), "sin copia en la PC no se borra, aunque tenga marca"
    assert await _sigue(datos, nuevo_en_pc), "dentro de la ventana de 3 días se queda"
    assert await _sigue(datos, sin_publicar), "lo que el relay no movió no se toca"


async def test_el_barrido_borra_el_outbox_de_un_retirado(servicios, datos, alta):
    """Sus marcas ya se olvidaron: sin esta regla, su outbox quedaría para siempre."""
    p = alta
    eid = await _al_outbox(datos, p, publicado="4 days")
    async with datos.cursor() as cur:
        await cur.execute(
            "update public.participantes set retirado_en = now() where id = %s", (p,)
        )

    await barrido.barrer(servicios, datos, LOG)

    assert not await _sigue(datos, eid)


# --- Relay -------------------------------------------------------------------


async def test_el_relay_publica_el_outbox_y_lo_marca(datos, alta):
    """El camino crítico: si esto no funciona, nada sale de Supabase."""
    p = alta
    crudo = sobre("sesion.iniciada.v1", {"sesionId": SESION}, p)

    async with datos.cursor() as cur:
        # El outbox lo comparten todas las pruebas: sin esto, el lote traeria
        # tambien lo que dejo otra y el espia veria el evento equivocado.
        await cur.execute(
            "delete from public.eventos_entrada where publicado_en is null"
        )
        await cur.execute(
            "insert into public.eventos_entrada"
            " (id, participante_id, tipo, sobre, recibido_en)"
            " values (%s, %s, %s, %s, now())",
            (crudo["id"], p, crudo["type"], como_json(crudo)),
        )

    n_antes, _ = await outbox.retraso(datos)
    assert n_antes == 1

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        pub = Publicador(canal)
        await pub.preparar()

        # Una cola propia enlazada a la misma routing key, para ver lo que sale
        # sin robarle mensajes a ingesta.
        espia = await canal.declare_queue(
            f"prueba.espia.{uuid.uuid4().hex[:8]}", exclusive=True, auto_delete=True
        )
        exchange = await canal.get_exchange(bus.EXCHANGE, ensure=True)
        await espia.bind(exchange, routing_key="sesion.iniciada")

        publicados = await ida.publicar_pendientes(datos, pub, LOG)
        assert publicados == 1

        mensaje = await espia.get(timeout=10, fail=False)
        assert mensaje is not None, "el evento no llegó al bus"
        recibido = sb.leer(mensaje.body)
        assert recibido.id == crudo["id"]
        assert recibido.routing_key == "sesion.iniciada"
        await mensaje.ack()

    async with datos.cursor() as cur:
        await cur.execute(
            "select publicado_en from public.eventos_entrada where id = %s",
            (crudo["id"],),
        )
        assert (await cur.fetchone())[0] is not None, "no se marcó como publicado"

    # Volver a barrer no vuelve a publicar.
    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        pub = Publicador(canal)
        await pub.preparar()
        assert await ida.publicar_pendientes(datos, pub, LOG) == 0


async def test_el_relay_publica_un_lote_en_orden(datos, alta):
    """Con las confirmaciones en vuelo a la vez (20/11), el orden de `seq` tiene
    que seguir llegando intacto a las colas: `sesion.iniciada` antes que los
    `uso.registrado` que la citan. Lo garantiza el candado del canal de aiormq,
    que es un detalle de la librería: esta prueba avisa si una versión nueva lo
    cambia. Y con un lote de más de TAMANO_LOTE, también cruza de un lote al
    siguiente."""
    p = alta
    n = outbox.TAMANO_LOTE + 50
    crudos = [sobre("sesion.iniciada.v1", {"sesionId": SESION}, p) for _ in range(n)]

    async with datos.cursor() as cur:
        await cur.execute("delete from public.eventos_entrada where publicado_en is null")
        # Uno por insert, así `seq` sigue el orden de la lista.
        for c in crudos:
            await cur.execute(
                "insert into public.eventos_entrada"
                " (id, participante_id, tipo, sobre, recibido_en)"
                " values (%s, %s, %s, %s, now())",
                (c["id"], p, c["type"], como_json(c)),
            )
        # Una fila ya publicada en medio no se vuelve a publicar ni a marcar.
        ya = sobre("sesion.iniciada.v1", {"sesionId": SESION}, p)
        await cur.execute(
            "insert into public.eventos_entrada"
            " (id, participante_id, tipo, sobre, recibido_en, publicado_en)"
            " values (%s, %s, %s, %s, now(), '2026-11-01T00:00:00Z')",
            (ya["id"], p, ya["type"], como_json(ya)),
        )

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        pub = Publicador(canal)
        await pub.preparar()
        espia = await canal.declare_queue(
            f"prueba.espia.{uuid.uuid4().hex[:8]}", exclusive=True, auto_delete=True
        )
        exchange = await canal.get_exchange(bus.EXCHANGE, ensure=True)
        await espia.bind(exchange, routing_key="sesion.iniciada")

        assert await ida.publicar_pendientes(datos, pub, LOG) == n

        recibidos = []
        for _ in range(n + 1):
            m = await espia.get(timeout=10, fail=False)
            if m is None:
                break
            recibidos.append(sb.leer(m.body).id)
            await m.ack()

    assert recibidos == [c["id"] for c in crudos], "el bus recibió el lote desordenado"

    async with datos.cursor() as cur:
        await cur.execute(
            "select count(*) from public.eventos_entrada"
            " where id = any(%s::uuid[]) and publicado_en is null",
            ([c["id"] for c in crudos],),
        )
        assert (await cur.fetchone())[0] == 0, "quedaron filas sin marcar"
        await cur.execute(
            "select publicado_en from public.eventos_entrada where id = %s", (ya["id"],)
        )
        assert (await cur.fetchone())[0].isoformat().startswith("2026-11-01"), (
            "se volvió a marcar una fila que ya estaba publicada"
        )


async def test_pendientes_despues_de_excluye_el_seq_del_borde(datos, alta):
    """`despues_de` es exclusivo: con `>=`, la última fila de un lote lleno
    (por ejemplo un sobre inválido, que queda pendiente) se leería otra vez al
    pedir el lote siguiente."""
    p = alta
    a, b = (sobre("sesion.iniciada.v1", {"sesionId": SESION}, p) for _ in range(2))
    async with datos.cursor() as cur:
        await cur.execute("delete from public.eventos_entrada where publicado_en is null")
        for c in (a, b):
            await cur.execute(
                "insert into public.eventos_entrada"
                " (id, participante_id, tipo, sobre, recibido_en)"
                " values (%s, %s, %s, %s, now())",
                (c["id"], p, c["type"], como_json(c)),
            )

    todas = await outbox.pendientes(datos)
    assert [str(f["id"]) for f in todas] == [a["id"], b["id"]]

    siguiente = await outbox.pendientes(datos, despues_de=todas[0]["seq"])
    assert [str(f["id"]) for f in siguiente] == [b["id"]]
    assert await outbox.pendientes(datos, despues_de=todas[1]["seq"]) == []


async def test_marcar_publicados_marca_solo_las_que_le_pasan(datos, alta):
    p = alta
    a, b = (sobre("sesion.iniciada.v1", {"sesionId": SESION}, p) for _ in range(2))
    async with datos.cursor() as cur:
        for c in (a, b):
            await cur.execute(
                "insert into public.eventos_entrada"
                " (id, participante_id, tipo, sobre, recibido_en)"
                " values (%s, %s, %s, %s, now())",
                (c["id"], p, c["type"], como_json(c)),
            )

    assert await outbox.marcar_publicados(datos, []) == 0
    assert await outbox.marcar_publicados(datos, [a["id"]]) == 1
    assert await outbox.marcar_publicados(datos, [a["id"]]) == 0, "ya estaba marcada"

    async with datos.cursor() as cur:
        await cur.execute(
            "select id::text, publicado_en is not null from public.eventos_entrada"
            " where id = any(%s::uuid[])",
            ([a["id"], b["id"]],),
        )
        assert dict(await cur.fetchall()) == {a["id"]: True, b["id"]: False}


@pytest.mark.parametrize("falla", ["sin correlationid", "con un campo de más"])
async def test_un_sobre_invalido_en_el_outbox_no_se_publica_ni_se_marca(datos, alta, falla):
    """Queda pendiente a propósito: así aparece en la métrica de retraso y
    alguien lo mira. Marcarlo lo haría desaparecer en silencio. El relay tiene
    que ver el sobre tal como está en el outbox, sin quitarle nada."""
    p = alta
    malo = sobre("sesion.iniciada.v1", {"sesionId": SESION}, p)
    if falla == "sin correlationid":
        del malo["correlationid"]
    else:
        malo["x"] = 1
    eid = malo["id"]

    async with datos.cursor() as cur:
        await cur.execute(
            "insert into public.eventos_entrada"
            " (id, participante_id, tipo, sobre, recibido_en)"
            " values (%s, %s, %s, %s, now())",
            (eid, p, malo["type"], como_json(malo)),
        )

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        pub = Publicador(canal)
        await pub.preparar()
        await ida.publicar_pendientes(datos, pub, LOG)

    async with datos.cursor() as cur:
        await cur.execute(
            "select publicado_en from public.eventos_entrada where id = %s", (eid,)
        )
        assert (await cur.fetchone())[0] is None, "un sobre inválido no se marca"


async def _publicar_como_la_app(datos, p: str, crudo_json: str) -> None:
    """`fn_publicar_evento` con la sesión del participante, como la app."""
    async with datos.transaction(), datos.cursor() as cur:
        await cur.execute("select set_config('request.jwt.claim.sub', %s, true)", (p,))
        await cur.execute(
            "select set_config('request.jwt.claims', %s, true)",
            (json.dumps({"sub": p, "role": "authenticated"}),),
        )
        await cur.execute("select set_config('role', 'authenticated', true)")
        await cur.execute("select public.fn_publicar_evento(%s::jsonb)", (crudo_json,))


def _sin_lo_que_fija_supabase(crudo: dict) -> dict:
    return {k: v for k, v in crudo.items() if k not in ("recibidoen", "subject")}


async def test_un_numero_enorme_en_el_outbox_no_traba_el_relay(datos, alta):
    """Hasta la 0023, `fn_publicar_evento` dejaba entrar dos filas que Python
    no puede leer y que caben en 16 KB: un `1e5000`, que jsonb guarda como un
    entero de 5001 cifras (Python no convierte más de 4300), y un JSON anidado
    3000 niveles (en Windows; en Linux lo rechaza el schema). Cualquiera de las
    dos hacía fallar la lectura del lote, en cada barrido, y ningún evento de
    nadie salía del outbox. Ahora la app ya no puede publicarlas, pero las que
    entraron antes tienen que seguir sin trabar el relay."""
    p = alta
    async with datos.cursor() as cur:
        await cur.execute("delete from public.eventos_entrada where publicado_en is null")

    data = {"sesionId": SESION, "duracionS": 0, "appsAbiertas": 0, "appsCriticasAbiertas": 0}
    enorme = _sin_lo_que_fija_supabase(sobre("sesion.terminada.v1", data, p))
    texto = como_json(enorme).replace('"duracionS": 0', '"duracionS": 1e5000')
    assert "1e5000" in texto
    texto_hondo = como_json(
        hondo := _sin_lo_que_fija_supabase(sobre("sesion.terminada.v1", data, p))
    ).replace('"duracionS": 0', '"duracionS": ' + "[" * 3000 + "0" + "]" * 3000)
    assert len(texto_hondo) < 16384

    for malo in (texto, texto_hondo):
        with pytest.raises(psycopg.errors.RaiseException) as e:
            await _publicar_como_la_app(datos, p, malo)
        assert e.value.diag.message_hint == "sobre_invalido", "la 0023 no lo rechazó"

    async with _sin_los_triggers_del_outbox(datos) as cur:
        for fila, crudo in ((enorme, texto), (hondo, texto_hondo)):
            await cur.execute(
                "insert into public.eventos_entrada"
                " (id, participante_id, tipo, sobre, recibido_en)"
                " values (%s, %s, %s, %s, now())",
                (fila["id"], p, fila["type"], crudo),
            )
    bueno = sobre("sesion.iniciada.v1", {"sesionId": SESION}, p)
    await _publicar_como_la_app(datos, p, como_json(_sin_lo_que_fija_supabase(bueno)))

    async with datos.cursor() as cur:
        await cur.execute(
            "select length(sobre -> 'data' ->> 'duracionS') from public.eventos_entrada"
            " where id = %s",
            (enorme["id"],),
        )
        assert (await cur.fetchone())[0] == 5001, "jsonb no lo guardó como entero"

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        pub = Publicador(canal)
        await pub.preparar()
        espia = await canal.declare_queue(
            f"prueba.espia.{uuid.uuid4().hex[:8]}", exclusive=True, auto_delete=True
        )
        exchange = await canal.get_exchange(bus.EXCHANGE, ensure=True)
        await espia.bind(exchange, routing_key="sesion.*")

        assert await ida.publicar_pendientes(datos, pub, LOG) == 1

        mensaje = await espia.get(timeout=10, fail=False)
        assert mensaje is not None, "el evento sano no salió"
        assert sb.leer(mensaje.body).id == bueno["id"]
        await mensaje.ack()
        assert await espia.get(timeout=1, fail=False) is None, "salió el enorme"

    async with datos.cursor() as cur:
        await cur.execute(
            "select id::text, publicado_en is not null from public.eventos_entrada"
            " where id = any(%s::uuid[])",
            ([enorme["id"], hondo["id"], bueno["id"]],),
        )
        marcados = dict(await cur.fetchall())
    # Los dos quedan pendientes a propósito, como todo sobre inválido.
    assert marcados == {enorme["id"]: False, hondo["id"]: False, bueno["id"]: True}


async def _ingerir_por_el_bus(
    servicios, eventos: list[dict], en_dlq_esperados: int
) -> tuple[dict[str, int], int]:
    """Publica `eventos` en `ingesta.q` y los atiende con la ingesta real, hasta
    que se guarda el último. Devuelve (intentos por id, cuántos quedaron en la
    DLQ). Corta si un evento se reintenta más de 3 veces: sin el arreglo del
    21/11, eso era para siempre.

    El paso a la DLQ es asíncrono en RabbitMQ y, con el disco de Docker en el
    HDD (S17), a veces tarda más de un segundo: con una espera fija de 1 s la
    prueba fallaba de vez en cuando en la suite completa. Se pregunta hasta que
    hay `en_dlq_esperados` o pasan 15 s."""
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await almacen_local.preparar(cur)
    intentos: dict[str, int] = {}
    parar = asyncio.Event()
    con_datos = await psycopg.AsyncConnection.connect(
        os.environ["SUPABASE_DB_URL"], autocommit=False
    )

    async def manejar(s) -> None:
        intentos[s.id] = intentos.get(s.id, 0) + 1
        if intentos[s.id] > 3:
            parar.set()
        await _procesar(servicios, con_datos, s, LOG)
        if s.id == eventos[-1]["id"]:
            parar.set()

    try:
        async with bus.conectar("prueba") as conexion:
            canal = await conexion.channel(publisher_confirms=True)
            cola = await canal.declare_queue("ingesta.q", passive=True)
            dlq = await canal.declare_queue("ingesta.dlq", passive=True)
            await cola.purge()
            await dlq.purge()
            pub = Publicador(canal)
            await pub.preparar()
            for crudo in eventos:
                await pub.publicar(sb.leer(crudo))

            await asyncio.wait_for(bus.consumir("prueba", "ingesta.q", manejar, parar=parar), 20)

            limite = asyncio.get_running_loop().time() + 15
            while True:
                async with conexion.channel() as medidor:
                    en_dlq = await medidor.declare_queue("ingesta.dlq", passive=True)
                    n_dlq = en_dlq.declaration_result.message_count
                if n_dlq >= en_dlq_esperados or asyncio.get_running_loop().time() > limite:
                    break
                await asyncio.sleep(0.2)
            # Y un rato más: si llegara uno de más (otro evento que no debía ir
            # a la DLQ), que se note.
            await asyncio.sleep(1.0)
            async with conexion.channel() as medidor:
                en_dlq = await medidor.declare_queue("ingesta.dlq", passive=True)
                n_dlq = en_dlq.declaration_result.message_count
            await cola.purge()
            await dlq.purge()
    finally:
        await con_datos.close()
    return intentos, n_dlq


async def _guardado_en_la_pc(servicios, evento_id: str) -> bool:
    async with servicios.cursor() as cur:
        await cur.execute("select 1 from ingesta.eventos where id = %s", (evento_id,))
        return await cur.fetchone() is not None


async def test_un_dato_que_no_cabe_en_la_pc_va_a_la_dlq_sin_reintentos(
    servicios, alta, monkeypatch
):
    """`duracionS` no tiene máximo en el schema y la columna es `integer`:
    3 000 000 000 pasa la validación y Postgres lo rechaza al guardarlo. Es un
    error del dato, no del entorno: hasta el 21/11 se reintentaba para siempre,
    y cada vuelta dejaba a la ingesta, que va de a uno, 5 s sin atender nada."""
    monkeypatch.setattr(bus, "ESPERA_TRANSITORIO_S", 0.1)
    p = alta
    otra = str(uuid.uuid4())
    data = {"sesionId": otra, "duracionS": 3_000_000_000, "appsAbiertas": 1,
            "appsCriticasAbiertas": 0}
    grande = sobre("sesion.terminada.v1", data, p, sesion=otra)
    sb.leer(grande)  # el contrato lo acepta: el freno está en la base
    bueno = sobre("sesion.iniciada.v1", {"sesionId": SESION}, p)

    intentos, n_dlq = await _ingerir_por_el_bus(servicios, [grande, bueno], 1)

    assert intentos[grande["id"]] == 1, "un dato que no cabe se reintentó"
    assert n_dlq == 1, "no llegó a la DLQ"
    assert await _guardado_en_la_pc(servicios, bueno["id"]), "el evento de atrás no se guardó"


async def test_un_check_violado_en_supabase_va_a_la_dlq_sin_reintentos(
    servicios, alta, monkeypatch, capsys
):
    """Un simulacro que termina antes de empezar (el reloj del celular cambió
    en medio) cumple el contrato, y `simulacros` lo rechaza con su `check`.
    Con el mismo evento da siempre lo mismo."""
    monkeypatch.setattr(bus, "ESPERA_TRANSITORIO_S", 0.1)
    p = alta
    sid = str(uuid.uuid4())
    t = datetime(2026, 11, 21, 10, 0, 0, tzinfo=LIMA)
    ini = sobre("simulacro.iniciado.v1", {"simulacroId": sid, "escenario": "A"}, p,
                origen="simulacro", momento=t)
    fin = sobre("simulacro.terminado.v1", {"simulacroId": sid}, p,
                origen="simulacro", momento=t - timedelta(hours=1))
    bueno = sobre("sesion.iniciada.v1", {"sesionId": SESION}, p)

    intentos, n_dlq = await _ingerir_por_el_bus(servicios, [ini, fin, bueno], 1)

    assert intentos[fin["id"]] == 1, "un check violado se reintentó"
    salida = capsys.readouterr().out
    assert re.search(
        r'descartado simulacro\.terminado.*CheckViolation: new row .*'
        r'violates check constraint "simulacros\w*"',
        salida,
    )
    assert "Failing row" not in salida, "el log copió la fila rechazada"
    assert n_dlq == 1, "no llegó a la DLQ"
    assert await _guardado_en_la_pc(servicios, ini["id"])
    assert await _guardado_en_la_pc(servicios, bueno["id"]), "el evento de atrás no se guardó"


@pytest.mark.parametrize("error", [pg.ForeignKeyViolation, pg.UniqueViolation])
async def test_unicidad_y_clave_foranea_se_reintentan(alta, monkeypatch, error):
    """Dependen de lo que ya hay en la base, no solo del evento: pueden pasar
    al reintentar. No son DATO_QUE_NO_CABE, y no van a la DLQ."""
    monkeypatch.setattr(bus, "ESPERA_TRANSITORIO_S", 0.1)
    crudo = sobre("sesion.iniciada.v1", {"sesionId": SESION}, alta)
    vistos = 0
    parar = asyncio.Event()

    async def fallar(_s) -> None:
        nonlocal vistos
        vistos += 1
        if vistos >= 3:
            parar.set()
        raise error("depende de otra fila")

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        cola = await canal.declare_queue("ingesta.q", passive=True)
        dlq = await canal.declare_queue("ingesta.dlq", passive=True)
        await cola.purge()
        await dlq.purge()
        pub = Publicador(canal)
        await pub.preparar()
        await pub.publicar(sb.leer(crudo))

        await asyncio.wait_for(bus.consumir("prueba", "ingesta.q", fallar, parar=parar), 15)
        await asyncio.sleep(1.0)

        async with conexion.channel() as medidor:
            en_dlq = await medidor.declare_queue("ingesta.dlq", passive=True)
            en_cola = await medidor.declare_queue("ingesta.q", passive=True)
            assert en_dlq.declaration_result.message_count == 0, "se fue a la DLQ"
            assert en_cola.declaration_result.message_count == 1, "se perdió"
        await cola.purge()

    assert vistos == 3



async def test_el_log_de_un_reintento_no_copia_la_fila(servicios, alta, monkeypatch, capsys):
    """Un `not null` violado se reintenta (no es DATO_QUE_NO_CABE) y Postgres
    pone la fila entera en `DETAIL`. El log lleva solo el mensaje principal."""
    monkeypatch.setattr(bus, "ESPERA_TRANSITORIO_S", 0.1)
    crudo = sobre("sesion.iniciada.v1", {"sesionId": SESION}, alta)
    async with servicios.cursor() as cur:
        await cur.execute("create temp table prueba_fila (a text, b int not null)")
    vistos = 0
    parar = asyncio.Event()

    async def fallar(_s) -> None:
        nonlocal vistos
        vistos += 1
        if vistos >= 2:
            parar.set()
        async with servicios.cursor() as cur:
            await cur.execute("insert into prueba_fila values ('-12.0464,-77.0428', null)")

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        cola = await canal.declare_queue("ingesta.q", passive=True)
        await cola.purge()
        pub = Publicador(canal)
        await pub.preparar()
        await pub.publicar(sb.leer(crudo))
        capsys.readouterr()

        await asyncio.wait_for(bus.consumir("prueba", "ingesta.q", fallar, parar=parar), 15)
        await asyncio.sleep(0.5)
        await cola.purge()

    salida = capsys.readouterr().out
    assert re.search(
        r'se reintenta sesion\.iniciada.*NotNullViolation: null value in column "b"', salida
    )
    assert "Failing row" not in salida
    assert "-77.0428" not in salida, "el log copió la fila rechazada"

# --- Bus: de a uno y en orden ------------------------------------------------


async def test_el_consumidor_atiende_de_a_uno_y_en_orden(participante):
    """La regresión del 01/11: con prefetch 20, aio_pika atendía varios
    mensajes a la vez y sus transacciones se pisaban sobre la misma conexión
    (OutOfOrderTransactionNesting). Cada uno volvía a la cola, camino de la DLQ.
    """
    import aio_pika

    nombre = f"prueba.serie.{uuid.uuid4().hex[:8]}"
    sobres = [sobre("sesion.iniciada.v1", {"sesionId": SESION}, participante) for _ in range(30)]
    activos = maximo = 0
    vistos: list[str] = []
    parar = asyncio.Event()

    async def manejar(s) -> None:
        nonlocal activos, maximo
        activos += 1
        maximo = max(maximo, activos)
        await asyncio.sleep(0.01)  # cede el control, como una consulta a la base
        vistos.append(s.id)
        activos -= 1
        if len(vistos) == len(sobres):
            parar.set()

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel()
        # Durable: RabbitMQ 4 ya no admite colas transitorias no exclusivas, y
        # exclusiva no sirve porque bus.consumir abre su propia conexión.
        q = await canal.declare_queue(nombre, durable=True)
        try:
            for s in sobres:
                await canal.default_exchange.publish(
                    aio_pika.Message(body=como_json(s).encode("utf-8")), routing_key=nombre
                )
            await asyncio.wait_for(bus.consumir("prueba", nombre, manejar, parar=parar), 30)
        finally:
            await q.delete(if_unused=False, if_empty=False)

    assert maximo == 1, f"hubo {maximo} mensajes atendiéndose a la vez"
    assert vistos == [s["id"] for s in sobres], "se atendieron fuera de orden"


async def _consumir_y_borrar_la_cola(cortar_antes: bool, monkeypatch) -> None:
    """Consume una cola y la borra: así el broker cancela el consumidor."""
    nombre = f"prueba.cancelar.{uuid.uuid4().hex[:8]}"
    conexiones: list = []
    original = bus.aio_pika.connect_robust

    async def registrar(*a, **k):
        c = await original(*a, **k)
        conexiones.append(c)
        return c

    monkeypatch.setattr(bus.aio_pika, "connect_robust", registrar)

    async def manejar(_s) -> None:
        return None

    async def consumidores(canal) -> tuple:
        q = await canal.declare_queue(nombre, durable=True)
        return q, q.declaration_result.consumer_count

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel()
        q, _ = await consumidores(canal)
        tarea = asyncio.create_task(bus.consumir("prueba", nombre, manejar))
        try:
            for _ in range(100):
                q, n = await consumidores(canal)
                if n == 1:
                    break
                await asyncio.sleep(0.1)
            if cortar_antes:
                # La conexión de bus.consumir, no la de esta prueba: robust la reabre.
                await conexiones[1].transport.connection.close()
                await asyncio.sleep(1)
                for _ in range(100):
                    q, n = await consumidores(canal)
                    if n == 1:
                        break
                    await asyncio.sleep(0.2)
                assert n == 1, "el consumidor no volvió tras el corte"
                assert not tarea.done(), "un corte de red no debe tumbar el servicio"
            await q.delete(if_unused=False, if_empty=False)
            with pytest.raises(bus.ConsumidorCancelado):
                await asyncio.wait_for(tarea, 15)
        finally:
            if not tarea.done():
                tarea.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await tarea


async def test_si_el_broker_cancela_el_consumidor_el_servicio_muere(monkeypatch):
    """La regresión del 06/11: tras una suspensión de la PC, RabbitMQ canceló el
    consumidor de la ingesta y el proceso siguió vivo, en healthy y sin consumir.
    """
    await _consumir_y_borrar_la_cola(False, monkeypatch)


async def test_el_aviso_de_cancelacion_sigue_activo_tras_reconectar(monkeypatch):
    """Cada reconexión abre otro canal: el aviso tiene que seguir registrado."""
    await _consumir_y_borrar_la_cola(True, monkeypatch)


# --- Conexiones que se cortan ---------------------------------------------------


async def _esperar_guardado(servicios, evento_id: str, tiempo_s: float = 20) -> bool:
    async with servicios.cursor() as cur:
        for _ in range(int(tiempo_s / 0.2)):
            await cur.execute(f"select 1 from {ESQUEMA}.eventos where id = %s", (evento_id,))
            if await cur.fetchone():
                return True
            await asyncio.sleep(0.2)
    return False


async def test_la_ingesta_se_recupera_si_se_corta_la_conexion(
    servicios, datos, alta, monkeypatch
):
    """La falla del 03/11: un corte dejó muerta la conexión a Supabase, y como
    la ingesta la abría una sola vez, reintentó con ella hasta que alguien
    reinició el servicio. Los eventos no se perdían, pero tampoco entraban.
    """
    monkeypatch.setattr(bus, "ESPERA_TRANSITORIO_S", 0.1)
    p = alta
    antes = sobre(
        "ubicacion.muestreada.v1",
        {"latitud": -12.0, "longitud": -77.0, "fuente": "gps"},
        p,
        momento=datetime(2026, 10, 20, 8, 15, 0, tzinfo=LIMA),
    )
    despues = sobre(
        "ubicacion.muestreada.v1",
        {"latitud": -12.1, "longitud": -77.1, "fuente": "gps"},
        p,
        momento=datetime(2026, 10, 20, 8, 30, 0, tzinfo=LIMA),
    )

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        await (await canal.declare_queue("ingesta.q", passive=True)).purge()
        pub = Publicador(canal)
        await pub.preparar()

        parar = asyncio.Event()
        tarea = asyncio.create_task(consumidor.correr(parar))
        try:
            await pub.publicar(sb.leer(antes))
            assert await _esperar_guardado(servicios, antes["id"]), "ni siquiera sin corte"

            async with datos.cursor() as cur:
                await cur.execute(
                    "select count(pg_terminate_backend(pid)) from pg_stat_activity"
                    " where backend_type = 'client backend' and pid <> all(%s)",
                    ([datos.info.backend_pid, servicios.info.backend_pid],),
                )
                assert (await cur.fetchone())[0] >= 2, "no se cortaron las dos conexiones"

            await pub.publicar(sb.leer(despues))
            assert await _esperar_guardado(servicios, despues["id"]), "no se recuperó del corte"
        finally:
            parar.set()
            await asyncio.wait_for(tarea, 15)

    async with datos.cursor() as cur:
        await cur.execute(
            "select count(*) from public.ubicaciones where participante_id = %s", (p,)
        )
        assert (await cur.fetchone())[0] == 2, "el segundo evento no llegó a Supabase"


async def test_calidad_se_recupera_si_se_corta_la_conexion(servicios, datos, alta, monkeypatch):
    """El mismo patrón de la ingesta, con su conexión a la PC: tras un reinicio
    de Postgres, la cobertura dejaría de contarse sin que nada lo avisara.
    """
    monkeypatch.setattr(bus, "ESPERA_TRANSITORIO_S", 0.1)
    antes = sobre("sesion.iniciada.v1", {"sesionId": SESION}, alta)
    despues = sobre("sesion.iniciada.v1", {"sesionId": SESION}, alta)

    # Si no, la espera de abajo puede consultar la tabla antes de que el
    # consumidor la cree (pasó en el CI, no en Windows).
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, consumidor_calidad.ESQUEMA)

    async def contado(evento_id: str) -> bool:
        async with servicios.cursor() as cur:
            for _ in range(100):
                await cur.execute(
                    "select 1 from calidad.eventos_procesados where evento_id = %s", (evento_id,)
                )
                if await cur.fetchone():
                    return True
                await asyncio.sleep(0.2)
        return False

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        await (await canal.declare_queue("calidad.q", passive=True)).purge()
        pub = Publicador(canal)
        await pub.preparar()

        parar = asyncio.Event()
        tarea = asyncio.create_task(consumidor_calidad.correr(parar))
        try:
            await pub.publicar(sb.leer(antes))
            assert await contado(antes["id"]), "ni siquiera sin corte"

            async with datos.cursor() as cur:
                await cur.execute(
                    "select count(pg_terminate_backend(pid)) from pg_stat_activity"
                    " where backend_type = 'client backend' and pid <> all(%s)",
                    ([datos.info.backend_pid, servicios.info.backend_pid],),
                )
                assert (await cur.fetchone())[0] >= 1, "no se cortó la conexión"

            await pub.publicar(sb.leer(despues))
            assert await contado(despues["id"]), "no se recuperó del corte"
        finally:
            parar.set()
            await asyncio.wait_for(tarea, 15)


async def test_un_transitorio_sigue_en_la_cola_y_no_va_a_la_dlq(alta, monkeypatch):
    """En RabbitMQ 4, un `nack` con `requeue` no cuenta para el `delivery-limit`.

    Si esto cambia (otra versión del broker, otra política), un corte largo
    mandaría eventos sanos a la DLQ: hay que enterarse. Y sin la pausa, cada
    reintento vuelve al instante.
    """
    espera = 0.5  # sin pausa, cada ciclo tarda ~0,2 s: una más corta no prueba nada
    monkeypatch.setattr(bus, "ESPERA_TRANSITORIO_S", espera)
    crudo = sobre("sesion.iniciada.v1", {"sesionId": SESION}, alta)
    intentos = 8  # más que los 5 de la política
    vistos = 0
    parar = asyncio.Event()

    async def fallar(_s) -> None:
        nonlocal vistos
        vistos += 1
        if vistos >= intentos:
            parar.set()
        raise RuntimeError("base caída")

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        cola = await canal.declare_queue("ingesta.q", passive=True)
        dlq = await canal.declare_queue("ingesta.dlq", passive=True)
        await cola.purge()
        await dlq.purge()
        pub = Publicador(canal)
        await pub.preparar()
        await pub.publicar(sb.leer(crudo))

        inicio = asyncio.get_running_loop().time()
        await asyncio.wait_for(bus.consumir("prueba", "ingesta.q", fallar, parar=parar), 15)
        duracion = asyncio.get_running_loop().time() - inicio
        await asyncio.sleep(1.0)

        async with conexion.channel() as medidor:
            en_dlq = await medidor.declare_queue("ingesta.dlq", passive=True)
            en_cola = await medidor.declare_queue("ingesta.q", passive=True)
            assert en_dlq.declaration_result.message_count == 0, "se fue a la DLQ"
            assert en_cola.declaration_result.message_count == 1, "se perdió"
        await cola.purge()

    assert vistos == intentos
    assert duracion >= espera * (intentos - 1), "reintentó sin hacer la pausa"


# --- Bus: cola correcta ------------------------------------------------------


async def test_cada_evento_llega_a_la_cola_que_le_toca(alta):
    """Comprueba la topología contra la realidad, no contra el archivo.

    Es la prueba que habría atrapado el error de la v1, donde un consumidor
    escuchaba una cola a la que nadie enlazaba su routing key.
    """
    p = alta
    casos = [
        ("sesion.iniciada.v1", {"sesionId": SESION}, ["ingesta.q", "calidad.q"]),
        (
            "ubicacion.muestreada.v1",
            {"latitud": -12.0, "longitud": -77.0, "fuente": "gps"},
            ["ingesta.q", "paradas.q"],
        ),
        (
            "celular.muestreado.v1",
            {"bateriaPct": 41, "cargando": False, "ahorroEnergia": True, "red": "movil"},
            ["ingesta.q", "calidad.q"],
        ),
    ]

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        pub = Publicador(canal)
        await pub.preparar()

        for tipo, data, colas in casos:
            crudo = sobre(tipo, data, p)
            # Se purga lo que hayan dejado las otras pruebas: comparar
            # "antes y despues" sobre una cola compartida es fragil, y un
            # conteo exacto dice mas.
            for nombre in colas:
                q = await canal.declare_queue(nombre, passive=True)
                await q.purge()

            await pub.publicar(sb.leer(crudo))
            await asyncio.sleep(1.0)

            for nombre in colas:
                # Canal nuevo en cada medicion: el conteo viene del
                # declaration_result, que no se refresca sobre el mismo canal.
                async with conexion.channel() as medidor:
                    q = await medidor.declare_queue(nombre, passive=True)
                    cuantos = q.declaration_result.message_count
                assert cuantos == 1, (
                    f"{tipo} no llego a {nombre} (hay {cuantos}): revisar los "
                    f"bindings de infra/rabbitmq/definitions.json"
                )


# --- Cobertura ---------------------------------------------------------------


async def test_la_cobertura_cuenta_ventanas_y_no_eventos(servicios, participante):
    """Cinco eventos en la misma ventana de 15 min son UNA ventana cubierta.

    Si contara eventos, un participante que abre el celular veinte veces en una
    hora parecería tener más cobertura que uno que lo deja quieto, y la métrica
    que decide quién es válido mediría actividad en vez de captura.
    """
    async with servicios.cursor() as cur:
        await cobertura.preparar(cur)

        # Con zona horaria: ventana_de() rechaza un datetime naive a proposito,
        # porque asumiria la del servidor (UTC en un contenedor) y contaria las
        # ventanas corridas cinco horas.
        base = datetime(2026, 10, 20, 8, 2, tzinfo=LIMA)
        for minuto in (2, 5, 9, 13, 14):
            await cobertura.registrar(
                cur, participante, base.replace(minute=minuto)
            )
        # Otra ventana.
        await cobertura.registrar(cur, participante, base.replace(minute=20))

        con_datos, _esperadas, _prop = await cobertura.cobertura_de(
            cur, participante, base.date()
        )
        assert con_datos == 2, "5 eventos en una ventana son 1 ventana cubierta"

        # Las dos columnas miden cosas distintas a proposito: `ventanas` dice
        # si la captura funciono (es la de PLAN 6.1) y `eventos` dice cuanto
        # uso el celular. La primera es la que decide quien es valido.
        await cur.execute(
            "select eventos from calidad.cobertura_diaria"
            " where participante = %s and dia = %s",
            (participante, base.date()),
        )
        assert (await cur.fetchone())[0] == 6, "eventos cuenta eventos, no ventanas"


async def test_la_cobertura_usa_el_dia_de_lima_aunque_llegue_en_utc(
    servicios, participante
):
    """El caso real: `recibido_en` llega de Supabase en UTC.

    Las 21:00 del 12/10 en Lima son las 02:00 del 13/10 en UTC. Si la cobertura
    se contara con la hora que viene, esa ventana caeria en el dia siguiente y
    cada noche se iria al dia equivocado. Es la regresion que rompio el CI.
    """

    async with servicios.cursor() as cur:
        await cobertura.preparar(cur)

        noche_lima = datetime(2026, 10, 12, 21, 0, tzinfo=LIMA)
        await cobertura.registrar(cur, participante, noche_lima.astimezone(UTC))

        await cur.execute(
            "select dia, ventana from calidad.ventanas_vistas where participante = %s",
            (participante,),
        )
        dia, ventana = await cur.fetchone()
        assert str(dia) == "2026-10-12", f"se conto en {dia}, no en el dia de Lima"
        assert ventana == 84  # 21:00 -> 21*60/15
