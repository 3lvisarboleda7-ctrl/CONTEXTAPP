"""Ayudas de las pruebas del registro: una carpeta de modelo como la deja ml/."""

from __future__ import annotations

import hashlib
import json
import os

P = "11111111-1111-1111-1111-111111111111"

# El perfil del dueño de un modelo LT o LTM (#172), como lo deja ml/.
PERFIL = {
    "lugares": [{"latitud": -12.05, "longitud": -77.04, "frecuencia_franja": [0.9, 0.3, 0.2, 0.8]}],
    "historial": [[-12.05, -77.04], [-12.0501, -77.0402]],
}


def escribir(carpeta, contenido: bytes | None = None, perfil: dict | str | bytes | None = PERFIL,
             **cambios):
    """`perfil`: un dict se escribe como JSON; str o bytes, tal cual; None, sin perfil."""
    contenido = os.urandom(2048) if contenido is None else contenido
    (carpeta / "modelo.onnx").write_bytes(contenido)
    m = {
        "participanteId": P, "version": "2026-12-03-ltm", "familia": "knn", "grupoVariables": "LTM",
        "archivo": "modelo.onnx", "sha256": hashlib.sha256(contenido).hexdigest(),
        "tamanoBytes": len(contenido), "umbralMedio": 2.71, "umbralAlto": 5.6,
        "metricas": {"cruzados": {"auc_roc": 0.78}},
        "paridad": {"vectores": 200, "errorMaximoAbsoluto": 3e-6},
        "trazabilidad": {"corte": "2026-12-03", "commit": "fd4afc3"},
    }
    if perfil is not None:
        datos = perfil if isinstance(perfil, bytes) else (
            perfil if isinstance(perfil, str) else json.dumps(perfil)).encode("utf-8")
        (carpeta / "perfil.json").write_bytes(datos)
        m["perfil"] = {"archivo": "perfil.json", "sha256": hashlib.sha256(datos).hexdigest(),
                       "tamanoBytes": len(datos)}
    m.update(cambios)
    (carpeta / "manifiesto.json").write_text(json.dumps(m), encoding="utf-8")
    return m
