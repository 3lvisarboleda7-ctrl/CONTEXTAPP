"""Niveles de protección y lo que hace el launcher con cada uno (PLAN §9.7 y §10).

Es la especificación de `launcher/PoliticaProteccion.kt`: los dos tienen que dar
lo mismo en los casos de `politica_vectores.json` (ver `vectores.py`). Los
nombres son los del contrato `riesgo.evaluado.v1`; en Kotlin, bajo/medio/alto
son NORMAL/PIN/OCULTA.

Un solo par de umbrales por modelo (decisión H, 08/11): un par aparte para el
movimiento no tiene muestras para estimar su P99.
"""

from __future__ import annotations

import math

BAJO, MEDIO, ALTO = "bajo", "medio", "alto"
ACTIVO, SOMBRA, PAUSADO = "activo", "sombra", "pausado"


def nivel(puntaje: float | None, umbral_medio: float, umbral_alto: float, critica: bool) -> str:
    """El nivel de una apertura.

    - Una app que no es crítica se abre siempre: el launcher protege solo lo
      que preocupa al dueño.
    - Un puntaje que no es un número finito (o `None`, como viaja en JSON) es
      riesgo alto: comparar con NaN da falso, y sin esta regla el launcher
      dejaría pasar justo cuando algo falla (M4).
    - Por encima del umbral alto, alto; por encima del medio, medio (desde el
      01/12, P95 y P92 de las críticas del dueño; P99 y P95 de todas sus
      aperturas si tenía pocas críticas). Estricto: igual al umbral es el nivel
      de abajo, como en Kotlin.
    """
    finitos = math.isfinite(umbral_medio) and math.isfinite(umbral_alto)
    if not finitos or umbral_medio > umbral_alto:
        raise ValueError(f"umbrales inválidos: {umbral_medio}, {umbral_alto}")
    if not critica:
        return BAJO
    if puntaje is None or not math.isfinite(puntaje):
        return ALTO
    if puntaje > umbral_alto:
        return ALTO
    if puntaje > umbral_medio:
        return MEDIO
    return BAJO


def accion(nivel_: str, modo: str) -> str:
    """Lo que hace el launcher. Fuera de activo, deja pasar siempre (0022)."""
    if modo not in (ACTIVO, SOMBRA, PAUSADO):
        raise ValueError(f"modo desconocido: {modo!r}")
    if modo != ACTIVO:
        return "permitio"
    return {BAJO: "permitio", MEDIO: "pidio_pin", ALTO: "oculto"}[nivel_]
