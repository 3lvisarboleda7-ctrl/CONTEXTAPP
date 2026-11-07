"""Agrupa paradas con DBSCAN e infiere casa y trabajo (PLAN §9.2).

Casa = más tiempo entre 20:00 y 04:00 en días hábiles; trabajo o estudio = entre
09:00 y 17:00, sin contar la casa. Se guarda la etiqueta y nunca una dirección
(ADR 0004).

DBSCAN escrito a mano en vez de usar scikit-learn: son unas pocas decenas de
paradas por persona, y sumar numpy y scipy a la imagen de todos los servicios no
se justifica. Da los mismos grupos que el de `ml/` (se comparó al escribirlo).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .deteccion import RADIO_M, Parada, distancia_m

ZONA = ZoneInfo("America/Lima")
MIN_PARADAS_POR_LUGAR = 2
VENTANA_CASA = (20, 4)
VENTANA_TRABAJO = (9, 17)
SIN_LUGAR = -1


@dataclass(frozen=True)
class Lugar:
    lugar_id: int
    latitud: float
    longitud: float
    tiempo_s: float
    visitas: int
    tipo: str


def agrupar(
    paradas: Sequence[Parada],
    radio_m: float = RADIO_M,
    min_paradas: int = MIN_PARADAS_POR_LUGAR,
) -> list[int]:
    """El `lugar_id` de cada parada, en el mismo orden; -1 si no se repite."""
    n = len(paradas)
    vecinos = [
        [
            j
            for j in range(n)
            if distancia_m(
                paradas[i].latitud, paradas[i].longitud, paradas[j].latitud, paradas[j].longitud
            )
            <= radio_m
        ]
        for i in range(n)
    ]
    etiquetas = [SIN_LUGAR] * n
    actual = 0
    for i in range(n):
        if etiquetas[i] != SIN_LUGAR or len(vecinos[i]) < min_paradas:
            continue
        pila = [i]
        etiquetas[i] = actual
        while pila:
            k = pila.pop()
            if len(vecinos[k]) < min_paradas:
                continue
            for v in vecinos[k]:
                if etiquetas[v] == SIN_LUGAR:
                    etiquetas[v] = actual
                    pila.append(v)
        actual += 1
    return etiquetas


def segundos_en_ventana(inicio: datetime, fin: datetime, ventana: tuple[int, int]) -> float:
    """Segundos de [inicio, fin] dentro de la ventana horaria, solo de lunes a viernes.

    Una ventana que cruza la medianoche (20 → 4) pertenece al día en que empieza.
    Todo se cuenta en hora de Lima, sea cual sea la zona con la que llegue.
    """
    desde, hasta = ventana
    inicio, fin = inicio.astimezone(ZONA), fin.astimezone(ZONA)
    total = 0.0
    dia: date = inicio.date() - timedelta(days=1)
    while dia <= fin.date():
        if dia.weekday() < 5:
            medianoche = datetime.combine(dia, time(0), tzinfo=ZONA)
            a = medianoche + timedelta(hours=desde)
            b = medianoche + timedelta(hours=hasta, days=1 if hasta <= desde else 0)
            total += max(0.0, (min(fin, b) - max(inicio, a)).total_seconds())
        dia += timedelta(days=1)
    return total


def resumir(paradas: Sequence[Parada], etiquetas: Sequence[int]) -> list[Lugar]:
    """Un lugar por grupo, con su centro ponderado por tiempo y su tipo."""
    grupos: dict[int, list[Parada]] = {}
    for parada, etiqueta in zip(paradas, etiquetas, strict=True):
        if etiqueta != SIN_LUGAR:
            grupos.setdefault(etiqueta, []).append(parada)

    filas = []
    for lugar_id, grupo in sorted(grupos.items()):
        tiempo = sum(p.duracion_s for p in grupo)
        filas.append(
            {
                "lugar_id": lugar_id,
                "latitud": sum(p.latitud * p.duracion_s for p in grupo) / tiempo,
                "longitud": sum(p.longitud * p.duracion_s for p in grupo) / tiempo,
                "tiempo_s": tiempo,
                "visitas": len(grupo),
                "casa_s": sum(segundos_en_ventana(p.inicio, p.fin, VENTANA_CASA) for p in grupo),
                "trabajo_s": sum(
                    segundos_en_ventana(p.inicio, p.fin, VENTANA_TRABAJO) for p in grupo
                ),
            }
        )

    casa = max(filas, key=lambda f: f["casa_s"], default=None)
    if casa is not None and casa["casa_s"] <= 0:
        casa = None
    candidatos = [f for f in filas if f is not casa and f["trabajo_s"] > 0]
    trabajo = max(candidatos, key=lambda f: f["trabajo_s"], default=None)

    return [
        Lugar(
            lugar_id=f["lugar_id"],
            latitud=f["latitud"],
            longitud=f["longitud"],
            tiempo_s=f["tiempo_s"],
            visitas=f["visitas"],
            tipo="casa" if f is casa else "trabajo" if f is trabajo else "otro",
        )
        for f in filas
    ]
