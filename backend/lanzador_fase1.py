"""Fase 1: los consumidores en un solo proceso.

    uv run python lanzador_fase1.py

En la Fase 2 cada uno pasa a su propio contenedor **sin cambiar su código**:
por eso cada servicio tiene su `correr(parar)` que no sabe nada de los demás, y
este archivo es lo único que los junta. Si algún servicio tuviera que importar
a otro, la Fase 2 dejaría de ser un cambio de despliegue.

Los que ya están escritos se levantan; los que no, se anuncian y se saltean.
Así esto funciona desde la S1 y no hay que acordarse de editarlo cuando
aparezca `paradas/`.

Si un servicio muere, se detienen todos: con varios consumidores en un proceso,
que uno caiga en silencio significa un tipo de dato que deja de persistirse y
nadie se entera hasta que falta en el dataset.
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import signal

from contextapp_comun import bucle, salud
from contextapp_comun import observabilidad as obs

# (nombre, módulo, función). El relay no va aquí: corre aparte porque es el
# único que tiene la clave de Supabase y conviene poder reiniciarlo solo.
SERVICIOS = [
    ("ingesta", "ingesta_svc.consumidor", "correr"),
    ("calidad", "calidad_svc.consumidor", "correr"),
    ("paradas", "paradas_svc.consumidor", "correr"),
    ("registro_modelos", "registro_svc.consumidor", "correr"),
    ("adaptacion", "adaptacion_svc.consumidor", "correr"),
]


async def _trabajo(parar: asyncio.Event) -> None:
    log = obs.configurar_log("lanzador")
    tareas: list[asyncio.Task] = []
    faltan: list[str] = []

    for nombre, ruta, funcion in SERVICIOS:
        try:
            modulo = importlib.import_module(ruta)
            correr = getattr(modulo, funcion)
        except (ImportError, AttributeError):
            faltan.append(nombre)
            continue
        tareas.append(asyncio.create_task(correr(parar), name=nombre))

    if faltan:
        log.info("todavía sin escribir, se saltean: %s", ", ".join(faltan))
    if not tareas:
        log.error("no hay ningún servicio que levantar")
        return

    log.info("Fase 1 arriba con: %s", ", ".join(t.get_name() for t in tareas))

    hechas, pendiente = await asyncio.wait(tareas, return_when=asyncio.FIRST_COMPLETED)
    for t in pendiente:
        t.cancel()
    await asyncio.gather(*pendiente, return_exceptions=True)

    for t in hechas:
        if (e := t.exception()) is not None:
            log.error("%s murió: %s: %s", t.get_name(), type(e).__name__, e)
            raise e
        log.info("%s terminó", t.get_name())


async def main() -> None:
    """Levanta los consumidores y UN puerto de métricas para todos.

    Los consumidores comparten proceso, así que comparten el registro de
    prometheus_client: un solo endpoint expone las métricas de todos, con la
    etiqueta `servicio` distinguiéndolas. Es lo que raspa Prometheus en
    `backend:9110` (infra/prometheus/prometheus.yml).

    Sin esto, en la Fase 1 nadie exponía métricas: cada servicio levanta su
    puerto en su propio `main()`, y el lanzador llama a `correr()` y se los
    saltea. El panel de cobertura habría quedado a medias.

    El puerto es 9110 y **no 9100**: 9100 es el que usa Flutter DevTools por
    defecto, y la PC del equipo es también donde se desarrolla la app, así que
    chocaban cada vez que alguien tenía la app corriendo. (9100 es además el
    puerto convencional de node_exporter, otra razón para no ocuparlo.)
    """
    parar = asyncio.Event()
    bucle_ev = asyncio.get_running_loop()
    for s in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            bucle_ev.add_signal_handler(s, parar.set)

    async def sonda() -> tuple[bool, str]:
        return True, "vivo"

    await salud.correr_con_salud("backend", _trabajo(parar), sonda, defecto=9110)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        bucle.ejecutar(main())
