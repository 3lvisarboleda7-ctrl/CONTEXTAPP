"""Tasa de PIN y cambio sostenido de hábitos (PLAN §10, Wen et al.).

«Pedir el PIN» cuenta los niveles medio y alto: en los dos, el dueño necesita
el PIN para abrir la app. Se cuenta sobre las aperturas críticas, que son las
únicas que el launcher evalúa.
"""

from __future__ import annotations

from collections.abc import Sequence

from .umbrales import ALTO, MEDIO

LIMITE_PIN = 0.10
# Con menos evaluaciones en el día, un solo PIN ya es más del 10 % (1 de 5 es
# 20 %): no alcanza para decidir nada, y el día no cuenta.
MINIMO_EVALUACIONES = 5
DIAS_SOSTENIDOS = 3


def tasa_pin(niveles: Sequence[str]) -> float | None:
    """La fracción de aperturas críticas que pidieron (o habrían pedido) el PIN.

    `None` si el día tiene menos de MINIMO_EVALUACIONES: no se puede juzgar.
    """
    if len(niveles) < MINIMO_EVALUACIONES:
        return None
    return sum(n in (MEDIO, ALTO) for n in niveles) / len(niveles)


def cambio_de_habitos(tasas_por_dia: Sequence[float | None]) -> bool:
    """True si los últimos DIAS_SOSTENIDOS días con datos pasan del límite.

    Los días sin datos suficientes (`None`) se saltan: no cortan la racha ni la
    alargan. Una anomalía de un día no basta (Wen et al.: sostenido vs. puntual).
    """
    con_datos = [t for t in tasas_por_dia if t is not None]
    if len(con_datos) < DIAS_SOSTENIDOS:
        return False
    return all(t > LIMITE_PIN for t in con_datos[-DIAS_SOSTENIDOS:])
