"""Filtra puntos atípicos del GPS y detecta paradas (PLAN §9.2).

Radio de 65 m y permanencia >= 5 min, lo que cubre también el descarte de las
paradas de menos de 120 s (Pereira y Sofia 2023; Girardini et al. 2026).

Mismas reglas y mismos valores que `ml/contextapp_ml/limpieza.py` y `paradas.py`,
escritas otra vez a propósito: los servicios no comparten paquete con `ml/`, y
esta imagen no carga pandas ni scikit-learn solo para esto.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

RADIO_TIERRA_M = 6_371_000.0
RADIO_M = 65.0
PERMANENCIA_MIN_S = 300.0
# La captura es cada 15 min: un hueco más largo es celular apagado o sin señal,
# y no se puede afirmar que la persona siguió ahí.
HUECO_MAX_S = 2 * 3600.0

PRECISION_MAX_M = 100.0
# ~200 km/h. Más rápido entre dos muestras de 15 min no es un viaje, es un error del GPS.
VELOCIDAD_MAX_MS = 55.0
TOLERANCIA_RELOJ = timedelta(seconds=120)


@dataclass(frozen=True)
class Punto:
    capturado_en: datetime
    latitud: float
    longitud: float


@dataclass(frozen=True)
class Parada:
    inicio: datetime
    fin: datetime
    latitud: float
    longitud: float
    n_puntos: int

    @property
    def duracion_s(self) -> float:
        return (self.fin - self.inicio).total_seconds()


def distancia_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine en metros."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * RADIO_TIERRA_M * math.asin(min(1.0, math.sqrt(a)))


def muestra_valida(
    capturado_en: datetime, recibido_en: datetime | None, precision_m: float | None
) -> bool:
    """False si la precisión es mala o si el reloj del celular va adelantado.

    Una muestra sin precisión informada se conserva: `precisionM` es opcional en
    el contrato, y `ml/` tampoco la descarta.
    """
    if precision_m is not None and precision_m > PRECISION_MAX_M:
        return False
    return recibido_en is None or capturado_en <= recibido_en + TOLERANCIA_RELOJ


def _velocidad_ms(a: Punto, b: Punto) -> float:
    segundos = (b.capturado_en - a.capturado_en).total_seconds()
    metros = distancia_m(a.latitud, a.longitud, b.latitud, b.longitud)
    if segundos <= 0:
        return math.inf if metros > 0 else 0.0
    return metros / segundos


def quitar_saltos(puntos: list[Punto], velocidad_max: float = VELOCIDAD_MAX_MS) -> list[Punto]:
    """Quita los picos: un punto al que se llega y del que se sale a velocidad imposible.

    Un salto que no vuelve (un viaje rápido de verdad) tiene una sola velocidad
    alta, así que se conserva.
    """
    if len(puntos) < 3:
        return list(puntos)
    return [
        p
        for i, p in enumerate(puntos)
        if not (
            0 < i < len(puntos) - 1
            and _velocidad_ms(puntos[i - 1], p) > velocidad_max
            and _velocidad_ms(p, puntos[i + 1]) > velocidad_max
        )
    ]


def detectar_paradas(
    puntos: list[Punto],
    radio_m: float = RADIO_M,
    permanencia_min_s: float = PERMANENCIA_MIN_S,
    hueco_max_s: float = HUECO_MAX_S,
) -> list[Parada]:
    """Puntos consecutivos dentro del radio de su primer punto, sin huecos largos."""
    orden = sorted(puntos, key=lambda p: p.capturado_en)
    paradas: list[Parada] = []
    i, n = 0, len(orden)
    while i < n:
        ancla = orden[i]
        j = i + 1
        while (
            j < n
            and distancia_m(ancla.latitud, ancla.longitud, orden[j].latitud, orden[j].longitud)
            <= radio_m
            and (orden[j].capturado_en - orden[j - 1].capturado_en).total_seconds() <= hueco_max_s
        ):
            j += 1
        grupo = orden[i:j]
        if (grupo[-1].capturado_en - grupo[0].capturado_en).total_seconds() >= permanencia_min_s:
            paradas.append(
                Parada(
                    inicio=grupo[0].capturado_en,
                    fin=grupo[-1].capturado_en,
                    latitud=sum(p.latitud for p in grupo) / len(grupo),
                    longitud=sum(p.longitud for p in grupo) / len(grupo),
                    n_puntos=len(grupo),
                )
            )
            i = j
        else:
            i += 1
    return paradas
