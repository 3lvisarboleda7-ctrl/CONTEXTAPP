"""El modo de cada día de la prueba de campo (#66, decisión J).

Día 1 en sombra: el launcher calcula y registra lo que habría hecho, sin actuar.
Se activa al día siguiente del primer día con datos suficientes que no pasó del
10 % de PIN, y desde ahí queda activo: la sombra decide si se activa, no lo
apaga. Una subida sostenida después la atiende el cambio de hábitos (3 días).
La pausa del voluntario manda sobre todo y queda registrada.

En la prueba de campo esto corre en el celular (en dev no hay relay): es la
especificación que sigue el launcher.
"""

from __future__ import annotations

from collections.abc import Sequence

from .cambio_habitos import LIMITE_PIN
from .umbrales import ACTIVO, PAUSADO, SOMBRA


def modo_del_dia(dia: int, tasas_anteriores: Sequence[float | None], pausado: bool) -> str:
    """`dia` empieza en 1. `tasas_anteriores`, la tasa de PIN de cada día previo."""
    if dia < 1:
        raise ValueError("el primer día de la prueba es el 1")
    if len(tasas_anteriores) != dia - 1:
        # Un historial que no corresponde al día haría que se activara (o no)
        # por datos de otro día: mejor fallar que proteger mal.
        raise ValueError(f"el día {dia} necesita {dia - 1} tasas anteriores,"
                         f" llegaron {len(tasas_anteriores)}")
    if pausado:
        return PAUSADO
    if dia == 1:
        return SOMBRA
    if any(t is not None and t <= LIMITE_PIN for t in tasas_anteriores):
        return ACTIVO
    return SOMBRA
