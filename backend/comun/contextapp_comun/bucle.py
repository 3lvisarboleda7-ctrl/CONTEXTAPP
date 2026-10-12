"""Arrancar el bucle de asyncio que psycopg necesita.

En Windows, `asyncio.run()` usa `ProactorEventLoop` desde Python 3.8, y psycopg
en modo asíncrono **no funciona con ese bucle**: lanza

    InterfaceError: Psycopg cannot use the 'ProactorEventLoop' to run in async
    mode

al primer `connect()`. La PC del equipo es Windows (es la que corre la Fase 1),
así que esto no es un detalle de las pruebas: sin esto, el relay y los
consumidores no se conectan a Supabase y el backend no arranca.

En Linux —el CI y los contenedores de la Fase 2— el bucle por defecto ya es
compatible y esto no cambia nada. Por eso se arregla aquí, en un solo lugar,
y no con un `if sys.platform` repetido en cada servicio.
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Coroutine
from typing import Any


def preparar_politica() -> None:
    """Deja el bucle compatible con psycopg. Idempotente.

    También la usan las pruebas, donde el bucle lo crea pytest-asyncio y no
    `ejecutar()`.
    """
    if sys.platform == "win32":
        politica = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
        if politica is not None and not isinstance(
            asyncio.get_event_loop_policy(), politica
        ):
            asyncio.set_event_loop_policy(politica())


def ejecutar[T](corutina: Coroutine[Any, Any, T]) -> T:
    """`asyncio.run()` con el bucle correcto. Punto de entrada de los servicios."""
    preparar_politica()
    return asyncio.run(corutina)
