"""Los siete cuadernos importan esta función; no copian lógica de entrenamiento."""

import os
from pathlib import Path

import pandas as pd

from contextapp_ml import features
from contextapp_ml.evaluar import evaluar_todos
from contextapp_ml.extraccion import DATOS, leer
from contextapp_ml.limpieza import limpiar
from contextapp_ml.modelos import ALGORITMOS
from contextapp_ml.pipeline import datos_vigentes


def evaluar_algoritmo(algoritmo, datos=None, *, exploratorio=None):
    """Devuelve solo métricas agregadas por Pxx, algoritmo, escenario y grupo.

    Por defecto aplica M3. Para el ensayo se debe declarar expresamente
    CONTEXTAPP_EXPLORATORIO=1; jamás convierte eventos de prueba en reales.
    """
    if algoritmo not in ALGORITMOS:
        raise ValueError("Algoritmo desconocido")
    ruta = Path(datos or os.environ.get("CONTEXTAPP_DATOS", str(DATOS)))
    tablas = leer(ruta)
    if "usos" not in tablas:
        raise ValueError("No hay dataset extraído: configura CONTEXTAPP_DATOS con la carpeta privada")
    tablas = limpiar(datos_vigentes(tablas))
    modo = os.environ.get("CONTEXTAPP_EXPLORATORIO") == "1" if exploratorio is None else exploratorio
    partes = [evaluar_todos(tablas, grupo, exploratorio=modo, algoritmos=(algoritmo,))
              for grupo in features.GRUPOS]
    return pd.concat(partes, ignore_index=True)
