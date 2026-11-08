"""Umbrales a partir de los puntajes del dueño (PLAN §9.7 y §10).

El mismo cálculo que `ml/contextapp_ml/evaluar.py::umbrales`: percentiles 95 y
99 con la interpolación lineal de `numpy.percentile`. Se reimplementa aquí
porque `backend/` y `ml/` no comparten paquetes, y una prueba lo compara con
valores calculados con numpy.

No recalibra con pocos puntajes. Con 100, el P99 ya se apoya en un solo valor; con
menos, es el máximo disfrazado. El launcher solo evalúa las aperturas críticas,
de 1 a 21 al día por persona (M14), así que en los 5 días de la prueba de campo lo
esperable es que no alcance: entonces se conservan los umbrales del modelo.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

PERCENTIL_MEDIO = 95
PERCENTIL_ALTO = 99
MINIMO_PUNTAJES = 100


def percentil(valores: Sequence[float], p: float) -> float:
    """Como `numpy.percentile(valores, p)` con su método por defecto, 'linear'."""
    x = sorted(valores)
    if not x:
        raise ValueError("sin valores")
    h = (len(x) - 1) * p / 100
    abajo = math.floor(h)
    arriba = min(abajo + 1, len(x) - 1)
    return x[abajo] + (h - abajo) * (x[arriba] - x[abajo])


def recalibrar(puntajes_del_dueno: Sequence[float | None]) -> tuple[float, float] | None:
    """(P95, P99) de los puntajes finitos del dueño, o `None` si no alcanzan."""
    finitos = [p for p in puntajes_del_dueno if p is not None and math.isfinite(p)]
    if len(finitos) < MINIMO_PUNTAJES:
        return None
    return percentil(finitos, PERCENTIL_MEDIO), percentil(finitos, PERCENTIL_ALTO)
