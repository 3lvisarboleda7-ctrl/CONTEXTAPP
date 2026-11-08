"""Lo que el consentimiento promete: borrar lo tuyo y darte una copia de todo."""

from __future__ import annotations

import asyncio
import json
import os
import uuid

import psycopg
import pytest
from conftest import SIN_ENTORNO, sobre
from contextapp_comun import Publicador, bus, idempotencia
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb
from ingesta_svc import almacen_local, consumidor, copia
from ingesta_svc.consumidor import _procesar
from ingesta_svc.normalizador import ESQUEMA, TABLAS_SUPABASE_DEL_PARTICIPANTE
from relay_svc import ida

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]

LOG = obs.configurar_log("prueba")
SESION = "7f3a1c20-0000-4000-8000-0000000000bb"
# Se quedan a propósito: el código no se reutiliza, los consentimientos son la
# prueba de lo que aceptó, y el outbox lo vacía el barrido (test_flujo.py).
QUEDAN_EN_SUPABASE = {"consentimientos", "eventos_entrada"}


async def _sembrar_supabase(datos, p: str) -> None:
    """Una fila en cada tabla de datos, como las deja el flujo real."""
    filas = [
        "insert into public.perfil_participante"
        " (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)"
        " values (%(p)s, '25-34', 'soltero', '2501_5000', 'ambos')",
        "insert into public.apps_criticas_participante (participante_id, paquete)"
        " values (%(p)s, 'com.inversiones.propia')",
        "insert into public.ubicaciones"
        " (participante_id, evento_id, capturado_en, latitud, longitud)"
        " values (%(p)s, gen_random_uuid(), now(), -12.0464, -77.0428)",
        "insert into public.simulacros (participante_id, escenario, iniciado_en, terminado_en)"
        " values (%(p)s, 'A', now() - interval '1 hour', now())",
        "insert into public.sesiones (participante_id, sesion_id, iniciada_en)"
        " values (%(p)s, gen_random_uuid(), now())",
        "insert into public.usos (participante_id, evento_id, sesion_id, paquete_hash, categoria,"
        " es_critica, abierta_en, duracion_s, posicion_en_sesion, segundos_desde_desbloqueo)"
        " values (%(p)s, gen_random_uuid(), gen_random_uuid(), repeat('a', 64), 'redes',"
        " false, now(), 5, 1, 1)",
        "insert into public.movimiento (participante_id, evento_id, cambiado_en, actividad,"
        " transicion) values (%(p)s, gen_random_uuid(), now(), 'quieto', 'entro')",
        "insert into public.eventos_riesgo (participante_id, evento_id, ocurrido_en,"
        " modelo_version, puntaje, nivel, accion)"
        " values (%(p)s, gen_random_uuid(), now(), 'v1', 0.5, 'bajo', 'permitio')",
        "insert into public.modelos (participante_id, version, ruta_onnx, sha256, familia,"
        " grupo_variables, umbral_medio, umbral_alto)"
        " values (%(p)s, 'v1', %(ruta)s, repeat('a', 64), 'arbol', 'T',"
        " 0.5, 0.9)",
    ]
    async with datos.cursor() as cur:
        for sentencia in filas:
            await cur.execute(sentencia, {"p": p, "ruta": f"{p}/v1.onnx"})


async def _ingerir(servicios, crudo: dict) -> None:
    async with servicios.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await almacen_local.preparar(cur)
    con = await psycopg.AsyncConnection.connect(os.environ["SUPABASE_DB_URL"], autocommit=False)
    try:
        await _procesar(servicios, con, sb.leer(crudo), LOG)
    finally:
        await con.close()


async def _filas_en_supabase(datos, p: str) -> dict[str, int]:
    async with datos.cursor() as cur:
        await cur.execute(
            "select c.table_name from information_schema.columns c"
            " join information_schema.tables t using (table_schema, table_name)"
            " where c.table_schema = 'public' and c.column_name = 'participante_id'"
            "   and t.table_type = 'BASE TABLE'"
        )
        tablas = [f[0] for f in await cur.fetchall()]
        conteo = {}
        for tabla in tablas:
            await cur.execute(
                f"select count(*) from public.{tabla} where participante_id = %s", (p,)
            )
            conteo[tabla] = (await cur.fetchone())[0]
    return conteo


async def _retirarse(datos, p: str) -> None:
    """Como la app: la función, con la sesión del propio participante."""
    async with datos.transaction(), datos.cursor() as cur:
        await cur.execute("select set_config('request.jwt.claim.sub', %s, true)", (p,))
        await cur.execute(
            "select set_config('request.jwt.claims', %s, true)",
            (json.dumps({"sub": p, "role": "authenticated"}),),
        )
        await cur.execute("select set_config('role', 'authenticated', true)")
        await cur.execute("select public.fn_retirar_participante()")


async def test_toda_tabla_con_datos_del_participante_tiene_decidido_su_destino(datos, alta):
    """Una tabla nueva sin esto dejaría datos después del retiro, sin que nadie lo note."""
    tablas = set(await _filas_en_supabase(datos, alta))
    assert tablas == set(TABLAS_SUPABASE_DEL_PARTICIPANTE) | QUEDAN_EN_SUPABASE


async def test_retirarse_de_punta_a_punta_no_deja_nada(servicios, datos, alta, monkeypatch):
    """Función de la app → outbox → relay → bus → ingesta → las dos bases."""
    monkeypatch.setattr(bus, "ESPERA_TRANSITORIO_S", 0.1)
    p = alta
    await _sembrar_supabase(datos, p)
    await _ingerir(servicios, sobre("sesion.iniciada.v1", {"sesionId": SESION}, p))

    antes = await _filas_en_supabase(datos, p)
    assert all(antes[t] >= 1 for t in TABLAS_SUPABASE_DEL_PARTICIPANTE), antes

    async with datos.cursor() as cur:
        await cur.execute("delete from public.eventos_entrada where publicado_en is null")
    await _retirarse(datos, p)
    async with datos.cursor() as cur:
        await cur.execute(
            "select id::text from public.eventos_entrada"
            " where participante_id = %s and tipo like '%%participante.retirado%%'",
            (p,),
        )
        retiro_id = (await cur.fetchone())[0]

    async with bus.conectar("prueba") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        await (await canal.declare_queue("ingesta.q", passive=True)).purge()
        pub = Publicador(canal)
        await pub.preparar()
        assert await ida.publicar_pendientes(datos, pub, LOG) == 1

        parar = asyncio.Event()
        tarea = asyncio.create_task(consumidor.correr(parar))
        try:
            for _ in range(100):
                async with servicios.cursor() as cur:
                    await cur.execute(
                        f"select 1 from {ESQUEMA}.eventos_procesados where evento_id = %s",
                        (retiro_id,),
                    )
                    if await cur.fetchone():
                        break
                await asyncio.sleep(0.2)
            else:
                pytest.fail("el retiro no llegó a la ingesta")
        finally:
            parar.set()
            await asyncio.wait_for(tarea, 15)

    despues = await _filas_en_supabase(datos, p)
    sobran = {
        t: n for t, n in despues.items() if n and t not in QUEDAN_EN_SUPABASE
    }
    assert not sobran, f"quedaron datos en Supabase: {sobran}"
    assert despues["consentimientos"] >= 1, "la prueba de lo que aceptó se conserva"

    async with servicios.cursor() as cur:
        for tabla in ("sesiones", "usos", "movimiento", "celular", "eventos"):
            await cur.execute(
                f"select count(*) from {ESQUEMA}.{tabla} where participante_id = %s", (p,)
            )
            assert (await cur.fetchone())[0] == 0, f"quedaron filas en {tabla} (PC)"


async def _codigo(datos, p: str) -> str:
    async with datos.cursor() as cur:
        await cur.execute("select codigo from public.participantes where id = %s", (p,))
        return (await cur.fetchone())[0]


async def _copia(datos, servicios, p: str) -> dict:
    """Con el código real, fuera del bucle: copia.py usa conexiones síncronas."""
    codigo = await _codigo(datos, p)
    return await asyncio.to_thread(
        copia.armar, os.environ["SUPABASE_DB_URL"], os.environ["SERVICIOS_DB_URL"], codigo
    )


async def test_la_copia_junta_la_nube_y_la_pc(servicios, datos, alta):
    p = alta
    await _sembrar_supabase(datos, p)
    uso = sobre(
        "uso.registrado.v1",
        {
            "sesionId": SESION,
            "paqueteHash": "c" * 64,
            "categoria": "redes",
            "esCritica": False,
            "abiertaEn": "2026-10-28T17:50:00-05:00",
            "duracionS": 11,
            "posicionEnSesion": 1,
            "segundosDesdeDesbloqueo": 2,
            "latitud": -12.0464,
            "longitud": -77.0428,
        },
        p,
        sesion=SESION,
    )
    await _ingerir(servicios, sobre("sesion.iniciada.v1", {"sesionId": SESION}, p))
    await _ingerir(servicios, uso)

    resultado = await _copia(datos, servicios, p)

    assert resultado["enLaNube"]["perfil"]["rango_ingresos"] == "2501_5000"
    assert resultado["enLaNube"]["ubicaciones"][0]["latitud"] == -12.046
    usos = resultado["enLaPC"]["ingesta.usos"]
    assert len(usos) == 1
    assert usos[0]["latitud"] == -12.046, "las coordenadas salen a 3 decimales, no a 4"
    assert "participante_id" not in usos[0], "no repite el uuid interno"
    assert len(resultado["enLaPC"]["ingesta.sesiones"]) == 1
    assert "ingesta.eventos" not in resultado["enLaPC"], "la copia cruda lleva 4 decimales"
    assert "ingesta.eventos_procesados" not in resultado["enLaPC"]
    # Lo que lee del JSON tiene que poder escribirse sin perder nada.
    assert json.loads(json.dumps(resultado))["codigo"] == resultado["codigo"]


async def test_la_copia_de_uno_no_trae_datos_de_otro(servicios, datos, alta):
    otro = str(uuid.uuid4())
    async with datos.cursor() as cur:
        await cur.execute(
            "insert into auth.users (id, aud, role) values (%s, 'authenticated', 'authenticated')",
            (otro,),
        )
    movimiento = {"actividad": "quieto", "transicion": "entro"}
    await _ingerir(servicios, sobre("movimiento.cambiado.v1", movimiento, otro))
    resultado = await _copia(datos, servicios, alta)
    assert resultado["enLaPC"]["ingesta.movimiento"] == []


async def test_una_tabla_nueva_de_la_pc_entra_sola_en_la_copia(servicios, datos, alta):
    """Es lo que evita repetir el hueco cuando un servicio guarde algo más."""
    esquema = f"prueba_{uuid.uuid4().hex[:8]}"
    async with servicios.cursor() as cur:
        await cur.execute(
            f"create schema {esquema}; create table {esquema}.lugares"
            " (participante uuid, latitud numeric(6,4), longitud numeric(7,4))"
        )
        await cur.execute(
            f"insert into {esquema}.lugares values (%s, -12.0464, -77.0428)", (alta,)
        )
    try:
        resultado = await _copia(datos, servicios, alta)
        assert resultado["enLaPC"][f"{esquema}.lugares"] == [
            {"latitud": -12.046, "longitud": -77.043}
        ]
    finally:
        async with servicios.cursor() as cur:
            await cur.execute(f"drop schema {esquema} cascade")


async def test_el_comando_escribe_el_archivo_y_el_resumen_no_muestra_datos(
    servicios, datos, alta, tmp_path, capsys
):
    codigo = await _codigo(datos, alta)
    await _sembrar_supabase(datos, alta)

    assert await asyncio.to_thread(copia.main, ["--codigo", codigo, "--resumen"]) == 0
    pantalla = capsys.readouterr().out
    assert "nube.perfil: 1" in pantalla
    assert "ambos" not in pantalla and "-12.046" not in pantalla, "el resumen solo cuenta"

    salida = tmp_path / "copia.json"
    assert await asyncio.to_thread(copia.main, ["--codigo", codigo, "--salida", str(salida)]) == 0
    leido = json.loads(salida.read_text(encoding="utf-8"))
    assert leido["codigo"] == codigo
    assert leido["enLaNube"]["perfil"]["ocupacion"] == "ambos"

    # Pedirla otra vez no pisa la que ya está.
    assert await asyncio.to_thread(copia.main, ["--codigo", codigo, "--salida", str(salida)]) == 2


async def test_la_copia_no_escribe_nada_en_supabase(servicios, datos, alta):
    p = alta
    await _sembrar_supabase(datos, p)
    antes = await _filas_en_supabase(datos, p)
    await _copia(datos, servicios, p)
    assert await _filas_en_supabase(datos, p) == antes
