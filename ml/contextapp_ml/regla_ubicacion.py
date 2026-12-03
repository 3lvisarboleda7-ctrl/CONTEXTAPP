"""Referencia binaria: una ubicación no habitual o desconocida solicita un PIN."""

import numpy as np
import pandas as pd

from contextapp_ml import features
from contextapp_ml.evaluar import far_frr

_NOMBRES = features.nombres("LT")[len(features.nombres("T")) :]
_TIENE_UBICACION = _NOMBRES.index("tiene_ubicacion")
_HABITUAL = _NOMBRES.index("en_lugar_habitual")


def medir(usos: pd.DataFrame, perfil: features.PerfilDueno) -> dict[str, float | int]:
    """Usa las mismas aperturas y el mismo perfil de entrenamiento que el modelo.

    FAR: impostores que pasan sin PIN. FRR: dueño al que se le pide PIN.
    No se descarta el GPS ausente: no confirma un lugar habitual y solicita PIN.
    """
    etiquetas = usos["etiqueta"].to_numpy()
    ubicacion = np.array(
        [features.variables_ubicacion(uso, perfil) for uso in features.a_usos(usos)]
    ).reshape(-1, len(_NOMBRES))
    sin_ubicacion = ubicacion[:, _TIENE_UBICACION] == 0
    solicita_pin = ubicacion[:, _HABITUAL] == 0
    far, frr = far_frr(etiquetas, solicita_pin, 0.5)
    return {
        "n_dueno_sin_ubicacion": int(np.count_nonzero(sin_ubicacion & (etiquetas == 0))),
        "n_otros_sin_ubicacion": int(np.count_nonzero(sin_ubicacion & (etiquetas == 1))),
        "far_regla": far,
        "frr_regla": frr,
    }
