"""Ayudas de las pruebas del registro: una carpeta de modelo como la deja ml/."""

from __future__ import annotations

import hashlib
import json
import os

P = "11111111-1111-1111-1111-111111111111"


def escribir(carpeta, contenido: bytes | None = None, **cambios):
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
    m.update(cambios)
    (carpeta / "manifiesto.json").write_text(json.dumps(m), encoding="utf-8")
    return m
