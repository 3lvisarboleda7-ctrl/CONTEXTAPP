"""Puerto de salud y métricas de cada servicio.

Dos rutas:
  /salud    200 si el servicio está vivo y sus dependencias responden
  /metrics  lo que raspa Prometheus (infra/prometheus/prometheus.yml)

Por defecto escucha SOLO en 127.0.0.1: la PC del equipo no debe ser alcanzable
desde la red, y estas rutas dicen cuántos eventos entraron y de cuántos
participantes.

Dentro de Docker eso no sirve: Prometheus corre en otro contenedor y necesita
llegar a `backend:9110`, así que el compose pone `HOST_METRICAS=0.0.0.0`. Ahí
es seguro porque esos puertos no se publican al host: solo existen en la red
interna de Compose. El valor por defecto es el restrictivo a propósito, para
que correr un servicio a mano no abra nada sin querer.

MAPA DE PUERTOS. Lo fija `PUERTO_METRICAS`; estos son los valores por defecto:

    9110  lanzador_fase1 (los consumidores comparten proceso y registro)
    9101  relay
    9102  ingesta          (solo en la Fase 2, con un contenedor por servicio)
    9103  calidad
    9104  paradas
    9105  registro_modelos
    9106  adaptacion

**9100 no se usa a propósito.** Es el puerto por defecto de Flutter DevTools,
y la PC del equipo es también donde se desarrolla la app, así que chocaba cada
vez que alguien tenía la app corriendo. Es además el puerto convencional de
node_exporter de Prometheus. Al elegir el de un servicio nuevo, mirar antes
esta lista y `infra/docker-compose.fase2.yml`.
"""

from __future__ import annotations

import asyncio
import os
import socket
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


def _comprobar_puerto_libre(direccion: str, puerto_: int, servicio: str) -> None:
    """Falla con un mensaje útil si el puerto ya está ocupado.

    Se comprueba antes de arrancar uvicorn porque uvicorn no devuelve un error:
    llama a `sys.exit(3)`. Y asyncio propaga `SystemExit` fuera del bucle de
    inmediato, sin pasar por el resultado de la tarea, así que no hay dónde
    envolverlo para explicar qué significa. Comprobando antes, el mensaje sale.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((direccion, puerto_))
        except OSError as e:
            raise RuntimeError(
                f"El puerto de métricas de {servicio} ({direccion}:{puerto_}) ya "
                f"está ocupado. Sin él el servicio correría sin métricas, el "
                f"panel de cobertura saldría a medias y nada lo explicaría, así "
                f"que no se arranca. Suele ser otra instancia del mismo servicio "
                f"todavía viva; cambiar de puerto con PUERTO_METRICAS."
            ) from e


async def servir(servicio: str, sonda: Sonda | None = None, *, defecto: int = 9109):
    """Levanta el servidor. Se corre como tarea junto al consumidor."""
    _comprobar_puerto_libre(host(), puerto(defecto), servicio)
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
    defecto: int = 9109,
) -> None:
    """Corre el trabajo del servicio y su puerto de salud a la vez.

    Si cualquiera de los dos termina, se detiene el otro. Las dos direcciones
    importan y por motivos distintos:

    - Si muere el TRABAJO, un servidor de salud que siga respondiendo 200 es
      peor que un servicio caído: nadie se entera de que dejó de consumir.
    - Si muere el SERVIDOR DE SALUD, el servicio se queda sin métricas y el
      panel de cobertura sale a medias, sin ninguna señal de por qué. Pasa de
      verdad: si el puerto está ocupado, uvicorn registra el error y **vuelve
      sin lanzar excepción**, así que esperar solo al trabajo lo dejaba pasar
      en silencio. Por eso aquí se trata «el servidor terminó» como un fallo,
      haya excepción o no: ese servidor no debería terminar nunca.
    """
    tarea_salud = asyncio.create_task(
        servir(servicio, sonda, defecto=defecto), name="salud"
    )
    tarea_trabajo = asyncio.create_task(trabajo, name="trabajo")

    hechas, pendientes = await asyncio.wait(
        {tarea_salud, tarea_trabajo}, return_when=asyncio.FIRST_COMPLETED
    )
    for t in pendientes:
        t.cancel()
    await asyncio.gather(*pendientes, return_exceptions=True)

    if tarea_salud in hechas:
        # uvicorn no devuelve un error: lanza SystemExit(3) cuando no puede
        # abrir el puerto. Se encadena para que el mensaje diga QUÉ significa,
        # y no solo un número de salida.
        causa: BaseException | None = None
        try:
            tarea_salud.result()
        except BaseException as e:  # noqa: BLE001 - incluye SystemExit
            causa = e
        raise RuntimeError(
            f"El puerto de salud de {servicio} ({host()}:{puerto(defecto)}) se "
            f"cerró solo. Casi siempre es que ese puerto ya está ocupado. Sin "
            f"él el servicio corre sin métricas, el panel de cobertura sale a "
            f"medias y nada lo explica, así que se detiene todo."
        ) from causa

    # Re-lanza la excepción del trabajo, si murió por una.
    for t in hechas:
        t.result()
