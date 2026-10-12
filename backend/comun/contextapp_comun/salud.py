"""Puerto de salud y métricas de cada servicio.

Dos rutas:
  /salud    200 si el servicio está vivo y sus dependencias responden
  /metrics  lo que raspa Prometheus (infra/prometheus/prometheus.yml)

Por defecto escucha SOLO en 127.0.0.1: la PC del equipo no debe ser alcanzable
desde la red, y estas rutas dicen cuántos eventos entraron y de cuántos
participantes.

Dentro de Docker eso no sirve: Prometheus corre en otro contenedor y necesita
llegar a `backend:9100`, así que el compose pone `HOST_METRICAS=0.0.0.0`. Ahí
es seguro porque esos puertos no se publican al host: solo existen en la red
interna de Compose. El valor por defecto es el restrictivo a propósito, para
que correr un servicio a mano no abra nada sin querer.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Awaitable, Callable

import uvicorn
from fastapi import FastAPI, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

# Devuelve (está_sano, detalle). El detalle no lleva datos del participante.
Sonda = Callable[[], Awaitable[tuple[bool, str]]]


def crear_app(servicio: str, sonda: Sonda | None = None) -> FastAPI:
    app = FastAPI(title=f"contextapp-{servicio}", docs_url=None, redoc_url=None)

    @app.get("/salud")
    async def salud() -> Response:
        if sonda is None:
            return Response(content="vivo", media_type="text/plain")
        try:
            ok, detalle = await sonda()
        except Exception as e:
            # Una sonda que explota es un servicio enfermo, no un 500 del
            # endpoint: si devolviera 500 sin cuerpo, no se sabría por qué.
            return Response(
                content=f"enfermo: la sonda falló: {type(e).__name__}: {e}",
                status_code=503,
                media_type="text/plain",
            )
        return Response(
            content=detalle,
            status_code=200 if ok else 503,
            media_type="text/plain",
        )

    @app.get("/metrics")
    async def metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


def puerto(defecto: int) -> int:
    return int(os.getenv("PUERTO_METRICAS", defecto))


def host() -> str:
    """Dónde escuchar. 127.0.0.1 salvo que el entorno diga otra cosa."""
    return os.getenv("HOST_METRICAS", "127.0.0.1")


async def servir(servicio: str, sonda: Sonda | None = None, *, defecto: int = 9100):
    """Levanta el servidor. Se corre como tarea junto al consumidor."""
    config = uvicorn.Config(
        crear_app(servicio, sonda),
        host=host(),
        port=puerto(defecto),
        log_level="warning",
        access_log=False,
    )
    await uvicorn.Server(config).serve()


async def correr_con_salud(
    servicio: str,
    trabajo: Awaitable[None],
    sonda: Sonda | None = None,
    *,
    defecto: int = 9100,
) -> None:
    """Corre el trabajo del servicio y su puerto de salud a la vez.

    Si el trabajo termina —o explota— el servidor de salud se cancela también:
    un servicio que dejó de consumir pero sigue respondiendo 200 en /salud es
    peor que uno caído, porque nadie se da cuenta.
    """
    tarea_salud = asyncio.create_task(servir(servicio, sonda, defecto=defecto))
    tarea_trabajo = asyncio.create_task(trabajo)
    try:
        await tarea_trabajo
    finally:
        tarea_salud.cancel()
        await asyncio.gather(tarea_salud, return_exceptions=True)
