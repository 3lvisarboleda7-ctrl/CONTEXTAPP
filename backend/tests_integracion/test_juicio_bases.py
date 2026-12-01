"""El juicio diario contra las dos bases (la PC y Supabase) y contra el outbox."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import subprocess
import sys
import uuid
from datetime import date, datetime, time, timedelta

import psycopg
import pytest
from adaptacion_svc import consumidor, juicio
from conftest import LIMA, SIN_ENTORNO, como_json, sobre
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb
from prometheus_client import REGISTRY

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]

HOY = date(2026, 12, 20)
# El día en que corre el juicio que llega hasta HOY - 1 (espera un día, como calidad).
# `_juzgar_uno` recibe el corte: HOY.
CORRE = HOY + timedelta(days=juicio.DIAS_DE_ESPERA - 1)


class Avisos(logging.Handler):
    """Los avisos de cambio de hábitos de un participante."""

    def __init__(self, participante: str):
        super().__init__(logging.WARNING)
        self.de, self.avisos = participante[:8], []

    def emit(self, record):
        texto = record.getMessage()
        if texto.startswith("cambio de hábitos de " + self.de):
            self.avisos.append(texto)


@pytest.fixture
def log(alta):
    registro = logging.getLogger(f"juicio-{uuid.uuid4()}")
    registro.setLevel(logging.INFO)
    registro.addHandler(avisos := Avisos(alta))
    registro.avisos = avisos.avisos
    return registro


@pytest.fixture
async def base(servicios):
    async with servicios.cursor() as cur:
        await consumidor.preparar(cur)
    return servicios


def hace(n: int, hora: int = 10) -> datetime:
    return datetime.combine(HOY - timedelta(days=n), time(hora), tzinfo=LIMA)


def evaluado(p, *, momento, nivel="bajo", modo="activo", puntaje=0.5, origen="real",
             riesgo_id=None):
    accion = "pidio_pin" if modo == "activo" and nivel != "bajo" else "permitio"
    data = {"eventoRiesgoId": riesgo_id or str(uuid.uuid4()), "modeloVersion": "v1",
            "puntaje": puntaje, "nivel": nivel, "accion": accion, "modo": modo,
            "esCritica": True}
    return sobre("riesgo.evaluado.v1", data, p, origen=origen, momento=momento)


def confirmado(p, riesgo_id, fui_yo, *, momento):
    return sobre("riesgo.confirmado.v1", {"eventoRiesgoId": riesgo_id, "fuiYo": fui_yo},
                 p, momento=momento)


async def atender(base, datos, crudo):
    await consumidor.procesar(base, datos, sb.leer(crudo), obs.configurar_log("prueba"))


async def un_dia(base, datos, p, n, *, con_pin, total=10, **kw) -> list[str]:
    """`total` evaluaciones el día `n` antes de HOY, `con_pin` de ellas con PIN."""
    ids = []
    for i in range(total):
        ev = evaluado(p, momento=hace(n) + timedelta(minutes=i),
                      nivel="medio" if i < con_pin else "bajo", **kw)
        await atender(base, datos, ev)
        ids.append(ev["data"]["eventoRiesgoId"])
    return ids


async def conectar(variable: str) -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(os.environ[variable], autocommit=True)


def cambios_avisados() -> float:
    return REGISTRY.get_sample_value("contextapp_adaptacion_cambios_de_habito_total") or 0.0


async def retirar(base, datos, p) -> None:
    async with datos.cursor() as cur:
        await cur.execute("update public.participantes set retirado_en = now() where id = %s",
                          (p,))
    retiro = sobre("participante.retirado.v1", {"retiradoEn": "2026-12-20T15:00:00Z"}, p)
    retiro["source"] = "/contextapp/supabase"
    await atender(base, datos, retiro)


async def juicios_de(base, p) -> list[tuple]:
    async with base.cursor() as cur:
        await cur.execute(
            "select dia, dias_con_datos, ultimas_tasas, cambio, puntajes, umbral_medio,"
            " umbral_alto from adaptacion.juicios where participante = %s order by dia", (p,))
        return await cur.fetchall()


async def sin_confirmar_de(base, p) -> list[int]:
    async with base.cursor() as cur:
        await cur.execute("select sin_confirmar from adaptacion.juicios where participante = %s"
                          " order by dia", (p,))
        return [n for (n,) in await cur.fetchall()]


async def test_la_pc_guarda_el_modo_y_el_puntaje(base, datos, alta):
    await atender(base, datos, evaluado(alta, momento=hace(1), modo="pausado", puntaje=0.25))
    await atender(base, datos, evaluado(alta, momento=hace(1), modo="sombra", puntaje=None,
                                        nivel="alto"))
    async with base.cursor() as cur:
        await cur.execute("select modo, puntaje, con_pin from adaptacion.evaluaciones"
                          " where participante = %s order by modo", (alta,))
        assert await cur.fetchall() == [("pausado", 0.25, False), ("sombra", None, True)]


async def test_juzga_lo_cerrado_una_sola_vez_por_dia(base, datos, alta, log):
    for n in (3, 2, 1):
        await un_dia(base, datos, alta, n, con_pin=3)
    await un_dia(base, datos, alta, 0, con_pin=0)  # el día antes del juicio: todavía no entra

    hechos = await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)
    assert hechos[alta].cambio
    # Su primer juicio: desde su primer día, como si la PC lo hubiera juzgado cada día.
    assert await juicios_de(base, alta) == [
        (HOY - timedelta(days=3), 1, [0.3], False, 7, None, None),
        (HOY - timedelta(days=2), 2, [0.3, 0.3], False, 14, None, None),
        (HOY - timedelta(days=1), 3, [0.3, 0.3, 0.3], True, 21, None, None)]
    assert await sin_confirmar_de(base, alta) == [3, 6, 9]
    assert len(log.avisos) == 1

    # Otra vez el mismo día (la hora siguiente, o tras un reinicio): nada nuevo.
    assert alta not in await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)
    assert len(await juicios_de(base, alta)) == 3
    assert len(log.avisos) == 1


async def test_dos_juicios_del_mismo_dia_avisan_una_vez(base, datos, alta, log):
    """Dos procesos a la vez (dos lanzadores), y otro más después."""
    for n in (3, 2, 1):
        await un_dia(base, datos, alta, n, con_pin=3)
    async with await conectar("SERVICIOS_DB_URL") as otra:
        await asyncio.gather(juicio._juzgar_uno(base, datos, alta, HOY, log),
                             juicio._juzgar_uno(otra, datos, alta, HOY, log))
    await juicio._juzgar_uno(base, datos, alta, HOY, log)
    assert len(await juicios_de(base, alta)) == 3
    assert len(log.avisos) == 1


async def test_avisa_solo_al_pasar_de_no_a_si(base, datos, alta, log):
    antes = cambios_avisados()
    # Cada día llega en su día, y el juicio de la mañana siguiente lo ve cerrado.
    await un_dia(base, datos, alta, 4, con_pin=3)
    await un_dia(base, datos, alta, 3, con_pin=3)
    await juicio.juzgar_lo_cerrado(base, datos, log, CORRE - timedelta(days=2))  # 2 días: no
    await un_dia(base, datos, alta, 2, con_pin=3)
    await juicio.juzgar_lo_cerrado(base, datos, log, CORRE - timedelta(days=1))  # 3: sí
    await un_dia(base, datos, alta, 1, con_pin=3)
    await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)  # sigue en sí
    cambios = [fila[3] for fila in await juicios_de(base, alta)]
    assert cambios == [False, False, True, True]
    assert len(log.avisos) == 1  # al pasar a «sí»; el cuarto sigue en «sí»
    assert cambios_avisados() == antes + 1
    assert all(alta not in a for a in log.avisos)  # en el log, solo el comienzo del uuid


async def test_si_la_pc_estuvo_apagada_al_volver_juzga_cada_dia_que_falto(base, datos, alta,
                                                                          log):
    """Sí, no, no, no, sí: con la PC prendida son dos avisos, y apagada también."""
    antes = cambios_avisados()
    for n in range(7, 0, -1):  # del día 7 al 1 antes de HOY, 30 % de PIN salvo el día 4
        await un_dia(base, datos, alta, n, con_pin=0 if n == 4 else 3)
    for faltan in (6, 5, 4):  # prendida tres días
        await juicio.juzgar_lo_cerrado(base, datos, log, CORRE - timedelta(days=faltan))
    # Apagada tres días: el juicio siguiente es el de CORRE.
    hechos = await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)
    assert hechos[alta].dia == HOY - timedelta(days=1)
    assert [(dia, cambio) for dia, _, _, cambio, *_ in await juicios_de(base, alta)] == [
        (HOY - timedelta(days=n), n == 5 or n == 1) for n in range(7, 0, -1)]
    assert len(log.avisos) == 2
    assert cambios_avisados() == antes + 2


async def test_se_pone_al_dia_hasta_30_dias_atras(base, datos, alta, log):
    """Un reloj del celular atrasado no hace recorrer el juicio día por día."""
    await un_dia(base, datos, alta, 40, con_pin=3)
    await un_dia(base, datos, alta, 1, con_pin=3)
    await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)
    dias = [fila[0] for fila in await juicios_de(base, alta)]
    assert dias[0] == HOY - timedelta(days=juicio.DIAS_PARA_PONERSE_AL_DIA)
    assert dias[-1] == HOY - timedelta(days=1)
    assert len(dias) == juicio.DIAS_PARA_PONERSE_AL_DIA == 30


async def test_quien_solo_tiene_no_fui_yo_no_tiene_juicio(base, datos, alta, log, capsys):
    for n in (3, 2, 1):
        for rid in await un_dia(base, datos, alta, n, con_pin=3):
            await atender(base, datos, confirmado(alta, rid, False, momento=hace(n, 12)))
    hechos = await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)
    assert alta not in hechos
    assert await juicios_de(base, alta) == []
    juicio._imprimir(hechos)  # la línea de comandos lo imprime sin reventar
    assert alta[:8] not in capsys.readouterr().out


async def test_ayer_todavia_no_se_juzga(base, datos, alta, log):
    """El 10 % de los eventos llega más de 13 h tarde: con el día a medias habría
    un aviso falso (20 % de PIN); completo, el día da 10 % y no hay cambio."""
    await un_dia(base, datos, alta, 3, con_pin=3)
    await un_dia(base, datos, alta, 2, con_pin=3)
    await un_dia(base, datos, alta, 1, con_pin=1, total=5)  # lo llegado antes de medianoche
    await juicio.juzgar_lo_cerrado(base, datos, log, HOY)  # a las 00:xx del día siguiente
    for i in range(5):  # el resto del día 1, sin PIN, llega tarde
        await atender(base, datos, evaluado(alta, momento=hace(1, 22) + timedelta(minutes=i)))
    await juicio.juzgar_lo_cerrado(base, datos, log, HOY + timedelta(days=1))
    filas = await juicios_de(base, alta)
    assert [(dia, cambio) for dia, _, _, cambio, *_ in filas] == [
        (HOY - timedelta(days=3), False), (HOY - timedelta(days=2), False),
        (HOY - timedelta(days=1), False)]
    assert filas[2][2] == [0.3, 0.3, 0.1]
    assert log.avisos == []


async def _alta_antes_que_nadie(datos) -> str:
    """Un participante que va primero en la lista del juicio (ordenada por uuid)."""
    p = "00000000-0000-4000-8000-" + uuid.uuid4().hex[:12]
    async with datos.cursor() as cur:
        await cur.execute(
            "insert into auth.users (id, aud, role) values (%s, 'authenticated', 'authenticated')",
            (p,))
    return p


async def test_si_falla_un_participante_se_juzga_a_los_demas(base, datos, alta, log,
                                                             monkeypatch):
    primero = await _alta_antes_que_nadie(datos)
    for p in (primero, alta):
        for n in (3, 2, 1):
            await un_dia(base, datos, p, n, con_pin=3)
    original = juicio._juzgar_uno

    async def falla_el_primero(local, con_datos, p, corte, registro):
        if p == primero:
            raise RuntimeError("un dato que nadie esperaba")
        return await original(local, con_datos, p, corte, registro)

    monkeypatch.setattr(juicio, "_juzgar_uno", falla_el_primero)
    hechos = await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)
    assert alta in hechos
    assert primero not in hechos
    assert await juicios_de(base, primero) == []  # vuelve a la lista la pasada siguiente
    monkeypatch.setattr(juicio, "_juzgar_uno", original)
    assert primero in await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)


async def test_si_se_corta_la_conexion_el_juicio_se_detiene(base, datos, alta, log,
                                                             monkeypatch):
    await un_dia(base, datos, alta, 1, con_pin=3)
    llamadas = []

    async def cortada(*args):
        llamadas.append(args)
        raise psycopg.OperationalError("se cortó la conexión")

    monkeypatch.setattr(juicio, "_juzgar_uno", cortada)
    with pytest.raises(psycopg.OperationalError):
        await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)
    assert len(llamadas) == 1


async def test_cada_juicio_queda_guardado_al_terminar_el_suyo(base, datos, alta, log,
                                                              monkeypatch):
    """Si el proceso muere a mitad de la pasada, lo ya avisado quedó guardado."""
    for n in (3, 2, 1):
        await un_dia(base, datos, alta, n, con_pin=3)
    original = juicio._juzgar_uno
    vistos, parar = [], asyncio.Event()
    async with await conectar("SERVICIOS_DB_URL") as vigia:

        async def y_mirar(local, con_datos, p, corte, registro):
            j = await original(local, con_datos, p, corte, registro)
            if p == alta:
                vistos.append(await juicios_de(vigia, alta))  # desde otra conexión
                parar.set()
            return j

        monkeypatch.setattr(juicio, "_juzgar_uno", y_mirar)
        monkeypatch.setattr(juicio, "hoy_en_lima", lambda: CORRE)
        await asyncio.wait_for(consumidor.juzgar_cada_hora(parar, log, cada=0.05), 60)
    assert len(vistos) == 1
    assert len(vistos[0]) == 3  # sus tres días


async def test_un_atrasado_entra_en_el_juicio_siguiente(base, datos, alta, log):
    await un_dia(base, datos, alta, 3, con_pin=4, total=4)  # 4: el día no se juzga
    await un_dia(base, datos, alta, 2, con_pin=3)
    await un_dia(base, datos, alta, 1, con_pin=3)
    assert not (await juicio.juzgar_lo_cerrado(base, datos, log, CORRE))[alta].cambio
    # Llega tarde la quinta evaluación del día 3.
    await atender(base, datos, evaluado(alta, momento=hace(3, 20), nivel="medio"))
    assert (await juicio.juzgar_lo_cerrado(base, datos, log, CORRE + timedelta(days=1)))[
        alta].cambio
    assert len(log.avisos) == 1


async def test_no_fui_yo_se_lee_de_supabase_y_no_cuenta(base, datos, alta, log):
    await un_dia(base, datos, alta, 3, con_pin=3)
    await un_dia(base, datos, alta, 2, con_pin=3)
    negadas = await un_dia(base, datos, alta, 1, con_pin=3)
    for rid in negadas[:3]:  # los tres PIN del día 1: «no fui yo»
        await atender(base, datos, confirmado(alta, rid, False, momento=hace(1, 12)))
    j = (await juicio.juzgar_lo_cerrado(base, datos, log, CORRE))[alta]
    assert j.ultimas_tasas == (0.3, 0.3, 0.0)
    assert not j.cambio
    assert (j.puntajes, j.sin_confirmar) == (21, 6)  # las 3 negadas no cuentan en nada
    assert log.avisos == []


async def test_la_respuesta_de_otro_en_su_fila_no_niega_la_propia(base, datos, alta, log):
    """Otro evaluó primero ese id, como simulacro, y lo niega: la fila de Supabase
    es suya. La evaluación de `alta` con el mismo id sigue contando."""
    otro, compartido = await _alta_antes_que_nadie(datos), str(uuid.uuid4())
    await atender(base, datos, evaluado(otro, momento=hace(1, 9), nivel="medio",
                                        origen="simulacro", riesgo_id=compartido))
    await atender(base, datos, evaluado(alta, momento=hace(1, 9), nivel="medio",
                                        riesgo_id=compartido))
    for i in range(4):
        await atender(base, datos, evaluado(alta, momento=hace(1) + timedelta(minutes=i),
                                            nivel="medio"))
    await atender(base, datos, confirmado(otro, compartido, False, momento=hace(1, 12)))
    j = (await juicio.juzgar_lo_cerrado(base, datos, log, CORRE))[alta]
    assert j.ultimas_tasas == (1.0,)  # las 5: con 4, el día no se juzgaría


async def test_la_linea_de_comandos_juzga_en_la_pc_y_lo_imprime(base, datos, alta, log,
                                                                monkeypatch, capsys):
    for n in (3, 2, 1):
        await un_dia(base, datos, alta, n, con_pin=3)
    monkeypatch.setattr(juicio, "hoy_en_lima", lambda: CORRE)
    await juicio.main([])
    assert len(await juicios_de(base, alta)) == 3
    lineas = capsys.readouterr().out.splitlines()
    assert any(linea.startswith(f"{alta[:8]}  al {HOY - timedelta(days=1)}")
               and "CAMBIO DE HÁBITOS" in linea for linea in lineas)


async def test_la_linea_de_comandos_en_una_pc_sin_desplegar_crea_lo_que_falta(datos, monkeypatch,
                                                                              capsys):
    """La PC del 20/11: el consumidor de antes, sin `modo`, `puntaje` ni `juicios`."""
    servicios, nombre = os.environ["SERVICIOS_DB_URL"], "sin_desplegar_" + uuid.uuid4().hex[:8]
    async with await conectar("SERVICIOS_DB_URL") as admin:
        await admin.execute(f"create database {nombre}")
    try:
        url = psycopg.conninfo.make_conninfo(servicios, dbname=nombre)
        quien = str(uuid.uuid4())
        async with await psycopg.AsyncConnection.connect(url, autocommit=True) as vieja:
            await vieja.execute(
                "create schema adaptacion; create table adaptacion.evaluaciones"
                " (evento_riesgo_id uuid primary key, participante uuid not null,"
                " dia date not null, con_pin boolean not null)")
            for n in (3, 2, 1):  # tres días cerrados al 30 % de PIN, guardados sin modo
                for i in range(10):
                    await vieja.execute(
                        "insert into adaptacion.evaluaciones values (%s, %s, %s, %s)",
                        (str(uuid.uuid4()), quien, HOY - timedelta(days=n), i < 3))
        monkeypatch.setenv("SERVICIOS_DB_URL", url)
        monkeypatch.setattr(juicio, "hoy_en_lima", lambda: CORRE)
        await juicio.main([])
        assert any(linea.startswith(quien[:8]) and "CAMBIO DE HÁBITOS" in linea
                   for linea in capsys.readouterr().out.splitlines())
        async with await psycopg.AsyncConnection.connect(url, autocommit=True) as vieja:
            filas = await (await vieja.execute(
                "select dia, cambio from adaptacion.juicios where participante = %s order by dia",
                (quien,))).fetchall()
        assert filas == [(HOY - timedelta(days=n), n == 1) for n in (3, 2, 1)]
    finally:
        async with await psycopg.AsyncConnection.connect(servicios, autocommit=True) as admin:
            await admin.execute(f"drop database {nombre} with (force)")


def _correr_como_modulo(env) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "adaptacion_svc.juicio"], env=env | {"PYTHONIOENCODING": "utf-8"},
        capture_output=True, encoding="utf-8", timeout=120)


async def test_tres_arranques_a_la_vez_no_chocan_al_crear_las_tablas(datos):
    """Al desplegar, el consumidor y el comando a mano pueden arrancar juntos:
    `create table if not exists` no es atómico, y sin candado uno se caía."""
    servicios, nombre = os.environ["SERVICIOS_DB_URL"], "a_la_vez_" + uuid.uuid4().hex[:8]
    async with await conectar("SERVICIOS_DB_URL") as admin:
        await admin.execute(f"create database {nombre}")
    try:
        env = os.environ | {"SERVICIOS_DB_URL":
                            psycopg.conninfo.make_conninfo(servicios, dbname=nombre)}
        corridas = await asyncio.gather(
            *(asyncio.to_thread(_correr_como_modulo, env) for _ in range(3)))
        assert [c.returncode for c in corridas] == [0, 0, 0], [
            c.stderr[-600:] for c in corridas if c.returncode]
    finally:
        async with await psycopg.AsyncConnection.connect(servicios, autocommit=True) as admin:
            await admin.execute(f"drop database {nombre} with (force)")


@contextlib.asynccontextmanager
async def _base_nueva(prefijo: str):
    servicios, nombre = os.environ["SERVICIOS_DB_URL"], prefijo + uuid.uuid4().hex[:8]
    async with await conectar("SERVICIOS_DB_URL") as admin:
        await admin.execute(f"create database {nombre}")
    try:
        yield psycopg.conninfo.make_conninfo(servicios, dbname=nombre)
    finally:
        async with await psycopg.AsyncConnection.connect(servicios, autocommit=True) as admin:
            await admin.execute(f"drop database {nombre} with (force)")


async def test_el_arranque_del_consumidor_retiene_el_candado_hasta_el_commit():
    """Como `correr`: `preparar` dentro de `transaction()` sobre una conexión
    autocommit. Si el candado se suelta antes del commit, el comando a mano que
    esperaba no ve el esquema todavía y choca al crearlo."""
    async with (_base_nueva("arranque_") as url,
                await psycopg.AsyncConnection.connect(url, autocommit=True) as del_consumidor,
                await psycopg.AsyncConnection.connect(url, autocommit=True) as a_mano):

        async def preparar_a_mano():
            async with a_mano.cursor() as cur:
                await consumidor.preparar(cur)

        async with del_consumidor.transaction(), del_consumidor.cursor() as cur:
            await consumidor.preparar(cur)
            otra = asyncio.create_task(preparar_a_mano())
            await asyncio.sleep(1)  # la otra entra mientras esta no commitea
            assert not otra.done()
        await asyncio.wait_for(otra, 10)  # sin UniqueViolation


async def _candados_tomados(url: str) -> int:
    async with await psycopg.AsyncConnection.connect(url, autocommit=True) as con:
        cur = await con.execute(
            "select count(*) from pg_locks l join pg_database d on d.oid = l.database"
            " where l.locktype = 'advisory' and l.objid = %s and l.granted"
            " and d.datname = current_database()", (consumidor.CANDADO_DDL,))
        return (await cur.fetchone())[0]


async def test_sin_autocommit_lo_creado_queda_commiteado_al_soltar_el_candado():
    """Con una conexión sin autocommit, la primera consulta abre una transacción:
    un candado que se suelta antes del commit deja al otro esperando el índice."""
    async with (_base_nueva("sin_autocommit_") as url,
                await psycopg.AsyncConnection.connect(url) as primera,
                await psycopg.AsyncConnection.connect(url) as segunda):
        async with primera.cursor() as cur:
            await consumidor.preparar(cur)  # sin commit a mano
        async with segunda.cursor() as cur:
            await asyncio.wait_for(consumidor.preparar(cur), 10)
        assert await _candados_tomados(url) == 0


async def test_si_otro_tiene_el_candado_el_arranque_del_consumidor_espera():
    async with (_base_nueva("espera_") as url,
                await psycopg.AsyncConnection.connect(url, autocommit=True) as otro,
                await psycopg.AsyncConnection.connect(url, autocommit=True) as del_consumidor):
        await otro.execute("select pg_advisory_lock(%s)", (consumidor.CANDADO_DDL,))

        async def arranque():
            async with del_consumidor.transaction(), del_consumidor.cursor() as cur:
                await consumidor.preparar(cur)

        tarea = asyncio.create_task(arranque())
        await asyncio.sleep(1)
        assert not tarea.done()  # espera, no sigue de largo
        await otro.execute("select pg_advisory_unlock(%s)", (consumidor.CANDADO_DDL,))
        await asyncio.wait_for(tarea, 10)
        assert await _candados_tomados(url) == 0


@pytest.mark.parametrize("autocommit", [True, False])
async def test_si_crear_falla_se_ve_el_error_y_no_queda_ningun_candado(autocommit):
    async with (_base_nueva("rota_") as url,
                await psycopg.AsyncConnection.connect(url, autocommit=autocommit) as con):
        async with await psycopg.AsyncConnection.connect(url, autocommit=True) as vieja:
            await vieja.execute(  # una tabla vieja que no se puede completar
                "create schema adaptacion;"
                " create table adaptacion.evaluaciones (evento_riesgo_id uuid primary key)")
        with pytest.raises(psycopg.errors.UndefinedColumn):
            async with con.cursor() as cur:
                await consumidor.preparar(cur)
        assert await _candados_tomados(url) == 0


async def test_la_linea_de_comandos_corre_como_modulo(base, datos):
    """Como se corre a mano: con `-m`, juicio.py se carga dos veces (como __main__
    y al importarlo el consumidor), y sus métricas no pueden registrarse dos veces."""
    corrida = await asyncio.to_thread(_correr_como_modulo, dict(os.environ))
    assert corrida.returncode == 0, corrida.stderr[-2000:]
    assert corrida.stdout.strip()  # imprime los juicios, o «nadie que juzgar»


async def test_fui_yo_si_cuenta(base, datos, alta, log):
    await un_dia(base, datos, alta, 3, con_pin=3)
    await un_dia(base, datos, alta, 2, con_pin=3)
    confirmadas = await un_dia(base, datos, alta, 1, con_pin=3)
    for rid in confirmadas[:3]:
        await atender(base, datos, confirmado(alta, rid, True, momento=hace(1, 12)))
    j = (await juicio.juzgar_lo_cerrado(base, datos, log, CORRE))[alta]
    assert j.ultimas_tasas == (0.3, 0.3, 0.3)
    assert j.cambio
    assert (j.puntajes, j.sin_confirmar) == (24, 6)  # las 3 con «fui yo» sí entran
    assert (await sin_confirmar_de(base, alta))[-1] == 6
    async with base.cursor() as cur:  # volver a arrancar no borra lo guardado
        await consumidor.preparar(cur)
    assert (await sin_confirmar_de(base, alta))[-1] == 6


async def test_en_sombra_el_pin_no_pedido_no_espera_fui_yo(base, datos, alta, log):
    for n in (3, 2, 1):
        await un_dia(base, datos, alta, n, con_pin=3, modo="sombra")
    j = (await juicio.juzgar_lo_cerrado(base, datos, log, CORRE))[alta]
    assert j.ultimas_tasas == (0.3, 0.3, 0.3)
    assert (j.puntajes, j.sin_confirmar) == (30, 0)
    assert await sin_confirmar_de(base, alta) == [0, 0, 0]


async def test_una_pc_con_los_juicios_de_antes_los_conserva(datos):
    """La tabla del 22/11, sin `sin_confirmar`: al desplegar se agrega y no pierde nada."""
    async with (_base_nueva("juicios_de_antes_") as url,
                await psycopg.AsyncConnection.connect(url, autocommit=True) as con):
        vieja = juicio.DDL.split(";")[0]
        assert "sin_confirmar" not in vieja
        await con.execute("create schema adaptacion")
        await con.execute(vieja)
        await con.execute("insert into adaptacion.juicios (participante, dia, dias_con_datos,"
                          " ultimas_tasas, cambio, puntajes)"
                          " values (%s, %s, 1, '{0.3}', false, 10)",
                          (str(uuid.uuid4()), HOY))
        for _ in range(2):  # y volver a arrancar no falla
            async with con.cursor() as cur:
                await consumidor.preparar(cur)
        filas = await (await con.execute(
            "select puntajes, sin_confirmar from adaptacion.juicios")).fetchall()
        assert filas == [(10, 0)]


async def test_la_pausa_cuenta_en_la_tasa_y_no_en_la_recalibracion(base, datos, alta, log):
    for n in (3, 2, 1):
        await un_dia(base, datos, alta, n, con_pin=3, modo="pausado", puntaje=9.0)
    for i in range(100):
        await atender(base, datos, evaluado(alta, momento=hace(1, 8) + timedelta(seconds=i),
                                            puntaje=float(i)))
    j = (await juicio.juzgar_lo_cerrado(base, datos, log, CORRE))[alta]
    assert j.ultimas_tasas[:2] == (0.3, 0.3)  # el día 1 se diluye con los 100 bajos
    assert j.puntajes == 100
    filas = await juicios_de(base, alta)
    assert filas[-1][5:] == pytest.approx((91.08, 97.02))  # P92 y P98 de los 100 activos


async def test_el_simulacro_no_llega_al_juicio(base, datos, alta, log):
    for n in (3, 2, 1):
        await un_dia(base, datos, alta, n, con_pin=3, origen="simulacro")
    assert alta not in await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)


async def test_el_retiro_borra_los_juicios(base, datos, alta, log):
    await un_dia(base, datos, alta, 1, con_pin=3)
    await juicio.juzgar_lo_cerrado(base, datos, log, CORRE)
    assert await juicios_de(base, alta)
    await retirar(base, datos, alta)
    assert await juicios_de(base, alta) == []


async def _esperando_un_bloqueo(vigia) -> bool:
    async with vigia.cursor() as cur:
        await cur.execute(
            "select exists (select 1 from pg_stat_activity where wait_event_type = 'Lock'"
            " and query like 'delete from adaptacion.%%')")
        return (await cur.fetchone())[0]


async def test_un_retiro_a_mitad_del_juicio_se_lleva_tambien_el_juicio(
    base, datos, alta, log, monkeypatch
):
    for n in (3, 2, 1):
        await un_dia(base, datos, alta, n, con_pin=3)
    entro, soltar = asyncio.Event(), asyncio.Event()
    leer = juicio._respuestas

    async def lento(con, p):  # el juicio se detiene con las evaluaciones ya leídas
        entro.set()
        await soltar.wait()
        return await leer(con, p)

    monkeypatch.setattr(juicio, "_respuestas", lento)
    async with (await conectar("SERVICIOS_DB_URL") as local,
                await conectar("SUPABASE_DB_URL") as otra,
                await conectar("SERVICIOS_DB_URL") as vigia):
        juzgando = asyncio.create_task(juicio._juzgar_uno(local, otra, alta, HOY, log))
        await asyncio.wait_for(entro.wait(), 10)
        retiro = asyncio.create_task(retirar(base, datos, alta))
        for _ in range(100):  # hasta que el retiro espere al juicio (o termine sin esperar)
            if retiro.done() or await _esperando_un_bloqueo(vigia):
                break
            await asyncio.sleep(0.05)
        soltar.set()
        await asyncio.wait_for(juzgando, 10)
        await asyncio.wait_for(retiro, 10)
    assert await juicios_de(base, alta) == []
    async with base.cursor() as cur:
        await cur.execute("select count(*) from adaptacion.evaluaciones where participante = %s",
                          (alta,))
        assert (await cur.fetchone())[0] == 0


async def test_el_consumidor_lanza_el_juicio(monkeypatch):
    lanzado = asyncio.Event()

    async def falso(parar, registro, cada=3600):
        lanzado.set()
        await parar.wait()

    monkeypatch.setattr(consumidor, "juzgar_cada_hora", falso)
    parar = asyncio.Event()
    tarea = asyncio.create_task(consumidor.correr(parar))
    try:
        await asyncio.wait_for(lanzado.wait(), 15)
    finally:
        parar.set()
        await asyncio.wait_for(tarea, 15)


async def test_si_el_consumo_se_cae_el_consumidor_termina_con_el_error(monkeypatch):
    """El juicio de cada hora no lo deja colgado esperando."""

    async def se_cae(*args, **kwargs):
        raise RuntimeError("se cayó RabbitMQ")

    async def falso(parar, registro, cada=3600):
        await parar.wait()

    monkeypatch.setattr(consumidor.bus, "consumir", se_cae)
    monkeypatch.setattr(consumidor, "juzgar_cada_hora", falso)
    tarea = asyncio.create_task(consumidor.correr(asyncio.Event()))
    try:
        hechas, _ = await asyncio.wait({tarea}, timeout=15)
        assert tarea in hechas
        assert isinstance(tarea.exception(), RuntimeError)
    finally:
        tarea.cancel()
        with contextlib.suppress(BaseException):
            await tarea


async def test_cada_hora_sigue_aunque_un_juicio_falle(monkeypatch, alta, log):
    llamadas = []
    parar = asyncio.Event()

    async def falso(local, datos, registro, hoy=None):
        llamadas.append(hoy)
        if len(llamadas) == 1:
            raise RuntimeError("se cayó la red")
        parar.set()
        return {}

    monkeypatch.setattr(juicio, "juzgar_lo_cerrado", falso)
    await asyncio.wait_for(consumidor.juzgar_cada_hora(parar, log, cada=0.05), 10)
    assert len(llamadas) == 2


# --- El outbox de dev -----------------------------------------------------------


@contextlib.asynccontextmanager
async def _sin_los_triggers_del_outbox(datos):
    """Insertar en el outbox como si ya hubiera entrado: sin sus triggers."""
    async with datos.transaction(), datos.cursor() as cur:
        await cur.execute("set local session_replication_role = replica")
        yield cur


async def al_outbox(datos, sobres) -> None:
    async with _sin_los_triggers_del_outbox(datos) as cur:
        for s in sobres:
            await cur.execute(
                "insert into public.eventos_entrada"
                " (id, participante_id, tipo, sobre, publicado_en)"
                " values (%s, %s, %s, %s, now())",
                (s["id"], s["subject"], s["type"], como_json(s)))


async def codigo_de(datos, p) -> str:
    async with datos.cursor() as cur:
        await cur.execute("select codigo from public.participantes where id = %s", (p,))
        return (await cur.fetchone())[0]


def tres_dias_de_prueba(p) -> list[dict]:
    """Días 3, 2 y 1 antes de HOY: 10 evaluaciones cada uno, las 3 primeras con PIN."""
    return [evaluado(p, momento=hace(n) + timedelta(minutes=i),
                     nivel="medio" if i < 3 else "bajo", origen="prueba")
            for n in (3, 2, 1) for i in range(10)]


async def test_el_outbox_de_dev_se_juzga_igual(datos, alta, log):
    sobres = tres_dias_de_prueba(alta)
    sobres.append(evaluado(alta, momento=hace(1), nivel="alto", origen="simulacro"))
    malo = evaluado(alta, momento=hace(1), origen="prueba")
    # Uno que no cumple el contrato se salta sin frenar a los demás.
    await al_outbox(datos, [*sobres, {**malo, "data": {}}])

    j = (await juicio.juzgar_el_outbox(datos, CORRE, log))[await codigo_de(datos, alta)]
    assert j.cambio
    assert j.ultimas_tasas == (0.3, 0.3, 0.3)
    assert (j.puntajes, j.sin_confirmar) == (21, 9)


async def test_en_el_outbox_un_fui_yo_mete_el_puntaje_en_la_recalibracion(datos, alta, log):
    sobres = tres_dias_de_prueba(alta)
    for s in sobres[20:22]:  # dos de los tres PIN del día 1
        sobres.append(confirmado(alta, s["data"]["eventoRiesgoId"], True, momento=hace(1, 12)))
    await al_outbox(datos, sobres)
    j = (await juicio.juzgar_el_outbox(datos, CORRE, log))[await codigo_de(datos, alta)]
    assert (j.puntajes, j.sin_confirmar) == (23, 7)


async def test_en_el_outbox_la_sombra_no_espera_fui_yo(datos, alta, log):
    sobres = [evaluado(alta, momento=hace(n) + timedelta(minutes=i), modo="sombra",
                       nivel="medio" if i < 3 else "bajo", origen="prueba")
              for n in (3, 2, 1) for i in range(10)]
    await al_outbox(datos, sobres)
    j = (await juicio.juzgar_el_outbox(datos, CORRE, log))[await codigo_de(datos, alta)]
    assert j.ultimas_tasas == (0.3, 0.3, 0.3)
    assert (j.puntajes, j.sin_confirmar) == (30, 0)


async def test_el_outbox_tambien_llega_hasta_anteayer(datos, alta, log):
    ayer = [evaluado(alta, momento=hace(0) + timedelta(minutes=i), nivel="medio",
                     origen="prueba") for i in range(10)]  # el día antes de CORRE, todo PIN
    await al_outbox(datos, tres_dias_de_prueba(alta) + ayer)
    j = (await juicio.juzgar_el_outbox(datos, CORRE, log))[await codigo_de(datos, alta)]
    assert j.dia == HOY - timedelta(days=1)
    assert j.ultimas_tasas == (0.3, 0.3, 0.3)


async def test_el_outbox_lee_el_no_fui_yo(datos, alta, log):
    sobres = tres_dias_de_prueba(alta)
    for s in sobres[20:23]:  # los tres PIN del día 1
        sobres.append(confirmado(alta, s["data"]["eventoRiesgoId"], False, momento=hace(1, 12)))
    await al_outbox(datos, sobres)
    j = (await juicio.juzgar_el_outbox(datos, CORRE, log))[await codigo_de(datos, alta)]
    assert j.ultimas_tasas == (0.3, 0.3, 0.0)
    assert not j.cambio
    assert (j.puntajes, j.sin_confirmar) == (21, 6)


async def test_en_el_outbox_la_primera_evaluacion_que_llego_manda(datos, alta, log):
    sobres = tres_dias_de_prueba(alta)
    repetida = {**sobres[22], "id": str(uuid.uuid4()),
                "data": {**sobres[22]["data"], "nivel": "bajo", "accion": "permitio"}}
    await al_outbox(datos, [*sobres, repetida])  # la repetida llega después, sin PIN
    j = (await juicio.juzgar_el_outbox(datos, CORRE, log))[await codigo_de(datos, alta)]
    assert j.ultimas_tasas == (0.3, 0.3, 0.3)


async def test_el_outbox_no_juzga_a_quien_se_retiro(datos, alta, log):
    retirado = str(uuid.uuid4())
    async with datos.cursor() as cur:
        await cur.execute(
            "insert into auth.users (id, aud, role) values (%s, 'authenticated', 'authenticated')",
            (retirado,))
        await cur.execute("update public.participantes set retirado_en = now() where id = %s",
                          (retirado,))
    # Lo publicado sigue en el outbox hasta el barrido.
    await al_outbox(datos, tres_dias_de_prueba(alta) + tres_dias_de_prueba(retirado))
    async with datos.cursor() as cur:
        await cur.execute("select count(*) from public.eventos_entrada where participante_id = %s",
                          (retirado,))
        assert (await cur.fetchone())[0] == 30
    juicios = await juicio.juzgar_el_outbox(datos, CORRE, log)
    assert await codigo_de(datos, alta) in juicios
    assert await codigo_de(datos, retirado) not in juicios
