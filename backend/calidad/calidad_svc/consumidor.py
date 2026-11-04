"""Consume `calidad.q` y revisa la cobertura una vez por hora.

Dos tareas:
  1. consumidor  cuenta cada evento en su ventana de 15 min
  2. revisión    cada hora comprueba si hay que avisar del día cerrado

La revisión corre cada hora y no una vez al día a propósito: la PC no está
siempre encendida, y una revisión diaria a una hora fija se perdería los días
en que la PC estuvo apagada a esa hora. `alertas_enviadas` evita que revisar
doce veces mande doce alertas.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal

import psycopg
from contextapp_comun import Publicador, Sobre, bucle, bus, idempotencia, salud
from contextapp_comun import observabilidad as obs

from . import alertas, cobertura

SERVICIO = "calidad"
COLA = "calidad.q"
ESQUEMA = cobertura.ESQUEMA
SEGUNDOS_REVISION = 3600


def url_servicios() -> str:
    if url := os.getenv("SERVICIOS_DB_URL"):
        return url
    raise RuntimeError("Falta SERVICIOS_DB_URL. Copiar infra/.env.example a infra/.env.")


async def _conectar() -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(url_servicios(), autocommit=False)


async def correr(parar: asyncio.Event | None = None) -> None:
    log = obs.configurar_log(SERVICIO)
    parar = parar or asyncio.Event()

    con = await _conectar()
    async with con.transaction(), con.cursor() as cur:
        await idempotencia.preparar(cur, ESQUEMA)
        await cobertura.preparar(cur)
    log.info("esquema %s listo", ESQUEMA)

    async with bus.conectar(SERVICIO) as conexion:
        canal = await conexion.channel(publisher_confirms=True)
        publicador = Publicador(canal)
        await publicador.preparar()

        async def manejar(s: Sobre) -> None:
            # Una conexión cortada no se recupera sola, y el error no tumba el
            # servicio: solo devuelve el evento a la cola (ver ingesta_svc).
            nonlocal con
            if con.closed:
                log.warning("se cortó la conexión a la PC: reconectando")
                con = await _conectar()
            async with con.transaction(), con.cursor() as cur:
                if not await idempotencia.marcar(
                    cur, ESQUEMA, s.id, s.participante, s.tipo
                ):
                    obs.EVENTOS_REPETIDOS.labels(SERVICIO, s.routing_key).inc()
                    return

                if s.routing_key == "participante.retirado":
                    await cobertura.olvidar_participante(cur, s.participante)
                    log.warning("cobertura de %s borrada", s.participante[:8])
                    return

                if s.es_prueba:
                    # Los eventos del equipo al desarrollar no cuentan como
                    # cobertura de nadie: inflarían la métrica que decide si un
                    # participante es válido.
                    return

                # Se cuenta por `recibidoen` y no por `time`: el reloj del
                # celular puede estar mal puesto, y un reloj adelantado movería
                # ventanas a días que todavía no pasaron.
                momento = s.recibido_en or s.ocurrido_en
                await cobertura.registrar(cur, s.participante, momento)

        async def revisar_periodicamente() -> None:
            while not parar.is_set():
                try:
                    # Conexión propia: la del consumidor no se puede usar a la vez.
                    async with (
                        await _conectar() as propia,
                        propia.transaction(),
                        propia.cursor() as cur,
                    ):
                        await alertas.revisar(cur, publicador, log)
                except Exception as e:
                    # Que falle la revisión no debe tumbar el conteo: lo que no
                    # se puede perder son los eventos. Se reintenta en una hora.
                    log.error(
                        "la revisión de cobertura falló: %s: %s", type(e).__name__, e
                    )
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(parar.wait(), timeout=SEGUNDOS_REVISION)

        tareas = [
            asyncio.create_task(
                bus.consumir(SERVICIO, COLA, manejar, parar=parar), name="consumidor"
            ),
            asyncio.create_task(revisar_periodicamente(), name="revision"),
        ]
        try:
            hechas, pendiente = await asyncio.wait(
                tareas, return_when=asyncio.FIRST_COMPLETED
            )
            for t in pendiente:
                t.cancel()
            await asyncio.gather(*pendiente, return_exceptions=True)
            for t in hechas:
                t.result()
        finally:
            await con.close()


async def main() -> None:
    parar = asyncio.Event()
    b = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            b.add_signal_handler(sig, parar.set)

    async def sonda() -> tuple[bool, str]:
        return True, "vivo"

    await salud.correr_con_salud(SERVICIO, correr(parar), sonda, defecto=9103)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        bucle.ejecutar(main())
