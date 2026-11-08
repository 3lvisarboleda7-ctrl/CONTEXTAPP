"""Casos de la política para probar `PoliticaProteccion.kt` contra este motor.

    cd backend
    uv run python -m adaptacion_svc.vectores    # reescribe adaptacion/politica_vectores.json

Es lo mismo que `ml/paridad/` hace con las variables: un archivo fijo de casos
con su resultado, que los dos lados tienen que reproducir. Un puntaje no finito
viaja como `null` (JSON no admite NaN); Kotlin lo lee como `Double.NaN`.
`test_politica.py` falla si el archivo quedó desactualizado.
"""

from __future__ import annotations

import json
from pathlib import Path

from .umbrales import ACTIVO, PAUSADO, SOMBRA, accion, nivel

ARCHIVO = Path(__file__).resolve().parents[1] / "politica_vectores.json"

# Pares de umbrales en escalas distintas (#96): probabilidad, kNN, y el caso
# borde de dos umbrales iguales.
UMBRALES = [(0.73, 0.915), (2.71, 5.6), (0.5, 0.5)]


def casos() -> list[dict]:
    salida = []
    for medio, alto in UMBRALES:
        puntajes = [0.0, medio / 2, medio, (medio + alto) / 2, alto, alto * 1.5, None]
        for p in puntajes:
            for critica in (True, False):
                n = nivel(p, medio, alto, critica)
                salida.append({
                    "puntaje": p, "umbralMedio": medio, "umbralAlto": alto, "critica": critica,
                    "nivel": n,
                    "accion": {m: accion(n, m) for m in (ACTIVO, SOMBRA, PAUSADO)},
                })
    return salida


def contenido() -> str:
    return json.dumps({"version": 1, "casos": casos()}, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    ARCHIVO.write_bytes(contenido().encode("utf-8"))
    print(f"{len(casos())} casos en {ARCHIVO}")
