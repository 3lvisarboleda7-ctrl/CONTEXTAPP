"""Registro de modelos contra RabbitMQ y Supabase de verdad (decisión H).

El bucket es `AlmacenMemoria`: Storage no existe en la imagen de pruebas. Las
llamadas HTTP a Storage las prueba registro_modelos/tests/test_almacen.py, y
contra Storage de verdad se prueba en el ensayo de dev (S6).
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
import os
import uuid

import psycopg
import pytest
from conftest import SIN_ENTORNO, sobre
from contextapp_comun import bus, idempotencia
from contextapp_comun import sobre as sb
from contextapp_comun.modelos import publicar_modelo
from registro_svc import consumidor, publicar
from registro_svc.almacen import AlmacenMemoria
from registro_svc.manifiesto import leer_carpeta
from registro_svc.publicador import armar_sobre
from relay_svc.vuelta import aplicar_resultado

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]
LOG = logging.getLogger("prueba")


def _carpeta(tmp_path, p: str, version: str = "v1"):
    contenido = os.urandom(4096)
    (tmp_path / "modelo.onnx").write_bytes(contenido)
    # El perfil del dueño (#172): un LTM no se publica sin él.
    perfil = json.dumps({"lugares": [], "historial": [[-12.05, -77.04]]}).encode()
    (tmp_path / "perfil.json").write_bytes(perfil)
    (tmp_path / "manifiesto.json").write_text(json.dumps({
        "participanteId": p, "version": version, "familia": "knn", "grupoVariables": "LTM",
        "archivo": "modelo.onnx", "sha256": hashlib.sha256(contenido).hexdigest(),
        "tamanoBytes": len(contenido), "umbralMedio": 2.71, "umbralAlto": 5.6,
        "metricas": {}, "paridad": {"vectores": 200, "errorMaximoAbsoluto": 1e-6},
        "trazabilidad": {"corte": "2026-12-03", "commit": "fd4afc3"},
        "perfil": {"archivo": "perfil.json", "sha256": hashlib.sha256(perfil).hexdigest(),
                   "tamanoBytes": len(perfil)},
    }), encoding="utf-8")
    return leer_carpeta(tmp_path)


async def _esta_en_la_cola(canal, cola: str, evento_id: str) -> bool:
    q = await canal.declare_queue(cola, passive=True)
    otros = []
    try:
        while (m := await q.get(fail=False, timeout=5)) is not None:
            if sb.leer(m.body).id == evento_id:
                await m.ack()
                return True
            otros.append(m)
        return False
    finally:
        for m in otros:  # los de otras pruebas vuelven a la cola
            await m.nack(requeue=True)


async def test_por_el_bus_llega_al_relay_y_queda_vigente(tmp_path, datos, alta):
    p = alta
    modelo = _carpeta(tmp_path, p)
    almacen = AlmacenMemoria()

    async with bus.conectar("prueba-registro") as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        pub = bus.Publicador(canal)
        await pub.preparar()

        # Hace de relay: una cola espía con la misma routing key, para no
        # robarle mensajes a relay.salida.q, que se revisa aparte. Va en su propio
        # canal y lee con `get`, sin iterador: con un iterador en el canal del
        # publicador, el `basic.cancel` del final a veces no recibía respuesta y
        # aiormq cerraba el canal (2 de 3 corridas, 08/11).
        canal_espia = await conexion.channel()
        espia = await canal_espia.declare_queue(
            f"prueba.espia.{uuid.uuid4().hex[:8]}", exclusive=True, auto_delete=True)
        await espia.bind(await canal_espia.get_exchange(bus.EXCHANGE, ensure=True),
                         routing_key="modelo.publicado")

        # Con su propia conexión, como el relay de verdad: si compartiera la del
        # comando, su transacción se mezclaría con las consultas de la espera.
        con_relay = await psycopg.AsyncConnection.connect(
            os.environ["SUPABASE_DB_URL"], autocommit=True)

        async def relay():
            while True:
                m = await espia.get(fail=False, timeout=5)
                if m is None:
                    await asyncio.sleep(0.1)
                    continue
                s = sb.leer(m.body)
                await m.ack()
                if s.participante == p:
                    await aplicar_resultado(con_relay, s, LOG)
                    return

        tarea = asyncio.create_task(relay())
        try:
            s = await publicar.publicar_uno(modelo, almacen=almacen, emitir=pub.publicar,
                                            datos=datos, origen="prueba", espera_s=20, log=LOG)
        finally:
            tarea.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await tarea
            await con_relay.close()
        # Que también llegó a relay.salida.q, la cola del relay de verdad. Se
        # busca el mensaje por su id: el conteo de una cola quorum justo después
        # de publicar no es confiable (dio 0 con el mensaje ya ruteado).
        assert await _esta_en_la_cola(await conexion.channel(), "relay.salida.q", s.id), (
            "definitions.json tiene que llevar modelo.publicado a relay.salida.q")

    assert almacen.archivos[f"{p}/v1.onnx"] == modelo.contenido
    assert almacen.archivos[f"{p}/v1.perfil.json"] == modelo.perfil
    async with datos.cursor() as cur:
        await cur.execute(
            "select ruta_onnx, sha256, umbral_medio, umbral_alto, vigente, ruta_perfil,"
            " sha256_perfil from public.modelos where participante_id = %s", (p,))
        assert await cur.fetchall() == [(f"{p}/v1.onnx", modelo.sha256, 2.71, 5.6, True,
                                         f"{p}/v1.perfil.json", modelo.sha256_perfil)]
    assert s.routing_key == "modelo.publicado"


async def test_una_fila_vieja_con_otro_archivo_no_cuenta_como_publicada(tmp_path, datos, alta):
    """Volver a exportar la misma versión cambia el archivo. Si el relay no
    escribe la fila nueva, la vieja, con otro sha256, no puede darse por buena:
    el launcher bajaría un archivo que no coincide con su huella."""
    p = alta
    modelo = _carpeta(tmp_path, p)
    viejo = armar_sobre(modelo, "prueba").crudo
    viejo["data"] = {**viejo["data"], "sha256": "b" * 64}
    await publicar_modelo(datos, sb.leer(viejo), LOG)

    async def emitir_al_vacio(s):
        return None

    with pytest.raises(publicar.NoPublicable, match="no quedó"):
        await publicar.publicar_uno(modelo, almacen=AlmacenMemoria(), emitir=emitir_al_vacio,
                                    datos=datos, origen="prueba", espera_s=2, log=LOG)


async def test_una_fila_vieja_con_otro_perfil_no_cuenta_como_publicada(tmp_path, datos, alta):
    """Volver a exportar puede cambiar solo el perfil: con el mismo ONNX, la fila
    vieja tiene el sha256 del perfil anterior, y el launcher rechazaría el nuevo."""
    modelo = _carpeta(tmp_path, alta)
    viejo = armar_sobre(modelo, "prueba").crudo
    viejo["data"] = {**viejo["data"], "sha256Perfil": "c" * 64}
    await publicar_modelo(datos, sb.leer(viejo), LOG)

    async def emitir_al_vacio(s):
        return None

    with pytest.raises(publicar.NoPublicable, match="no quedó"):
        await publicar.publicar_uno(modelo, almacen=AlmacenMemoria(), emitir=emitir_al_vacio,
                                    datos=datos, origen="prueba", espera_s=2, log=LOG)


async def test_una_fila_igual_pero_no_vigente_no_cuenta_como_publicada(tmp_path, datos, alta):
    modelo = _carpeta(tmp_path, alta)
    await publicar_modelo(datos, armar_sobre(modelo, "prueba"), LOG)
    async with datos.cursor() as cur:
        await cur.execute("update public.modelos set vigente = false where participante_id = %s",
                          (alta,))

    async def emitir_al_vacio(s):
        return None

    with pytest.raises(publicar.NoPublicable, match="no quedó"):
        await publicar.publicar_uno(modelo, almacen=AlmacenMemoria(), emitir=emitir_al_vacio,
                                    datos=datos, origen="prueba", espera_s=2, log=LOG)


async def test_no_publica_nada_a_un_retirado(tmp_path, datos, alta):
    p = alta
    async with datos.cursor() as cur:
        await cur.execute("update public.participantes set retirado_en = now() where id = %s", (p,))
    almacen = AlmacenMemoria()

    async def emitir(s):
        raise AssertionError("no debía emitir")

    with pytest.raises(publicar.NoPublicable, match="retiró"):
        await publicar.publicar_uno(_carpeta(tmp_path, p), almacen=almacen, emitir=emitir,
                                    datos=datos, origen="prueba", espera_s=1, log=LOG)
    assert almacen.archivos == {}, "ni siquiera sube el archivo"


async def test_no_publica_a_quien_no_esta_en_este_proyecto(tmp_path, datos):
    with pytest.raises(publicar.NoPublicable, match="no existe"):
        await publicar.publicar_uno(_carpeta(tmp_path, str(uuid.uuid4())),
                                    almacen=AlmacenMemoria(), emitir=None, datos=datos,
                                    origen="prueba", espera_s=1, log=LOG)


async def test_sin_relay_no_dice_que_publico(tmp_path, datos, alta):
    """Emitir no basta: si la fila no aparece, el comando falla."""
    async def emitir_al_vacio(s):
        return None

    with pytest.raises(publicar.NoPublicable, match="no quedó"):
        await publicar.publicar_uno(_carpeta(tmp_path, alta), almacen=AlmacenMemoria(),
                                    emitir=emitir_al_vacio, datos=datos, origen="prueba",
                                    espera_s=2, log=LOG)


async def _servicios_tx():
    return await psycopg.AsyncConnection.connect(os.environ["SERVICIOS_DB_URL"], autocommit=False)


async def test_el_retiro_borra_su_carpeta_y_solo_la_suya(participante):
    p, otro = participante, str(uuid.uuid4())
    almacen = AlmacenMemoria()
    for r in (f"{p}/v1.onnx", f"{p}/v1.perfil.json", f"{p}/v2.onnx", f"{otro}/v1.onnx",
              f"{otro}/v1.perfil.json"):
        almacen.subir(r, b"x")
    retiro = sb.leer(sobre("participante.retirado.v1", {"retiradoEn": "2026-11-20T10:00:00Z"}, p))

    con = await _servicios_tx()
    try:
        async with con.transaction(), con.cursor() as cur:
            await idempotencia.preparar(cur, consumidor.ESQUEMA)
        for _ in range(2):  # el segundo es el reintento del mismo evento
            async with con.transaction(), con.cursor() as cur:
                await consumidor.procesar(cur, retiro, almacen, LOG)
    finally:
        await con.close()
    # El perfil son coordenadas del dueño: se va con su modelo (#172).
    assert sorted(almacen.archivos) == [f"{otro}/v1.onnx", f"{otro}/v1.perfil.json"]


async def test_si_el_borrado_falla_el_evento_se_reintenta(participante):
    p = participante
    retiro = sb.leer(sobre("participante.retirado.v1", {"retiradoEn": "2026-11-20T10:00:00Z"}, p))

    class NoBorra(AlmacenMemoria):
        def borrar(self, rutas):
            pass

    roto, sano = NoBorra(), AlmacenMemoria()
    roto.subir(f"{p}/v1.onnx", b"x")
    sano.subir(f"{p}/v1.onnx", b"x")

    con = await _servicios_tx()
    try:
        async with con.transaction(), con.cursor() as cur:
            await idempotencia.preparar(cur, consumidor.ESQUEMA)
        with pytest.raises(RuntimeError, match="quedaron"):
            async with con.transaction(), con.cursor() as cur:
                await consumidor.procesar(cur, retiro, roto, LOG)
        # La marca se deshizo con la transacción: el reintento sí borra.
        async with con.transaction(), con.cursor() as cur:
            await consumidor.procesar(cur, retiro, sano, LOG)
    finally:
        await con.close()
    assert sano.archivos == {}

