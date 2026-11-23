"""Arma `modelo.publicado.v1` a partir de un modelo validado.

Lo valida con `contextapp_comun.sobre.leer`, igual que cualquier evento que
entra al bus: si el contrato cambia y esto no, falla aquí y no en el relay.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from contextapp_comun.sobre import Sobre, leer

from .manifiesto import Modelo

SOURCE = "/contextapp/registro"
TIPO = "modelo.publicado.v1"


def armar_sobre(modelo: Modelo, origen: str = "real") -> Sobre:
    m = modelo.manifiesto
    ahora = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    evento_id = str(uuid.uuid4())
    crudo = {
        "specversion": "1.0",
        "id": evento_id,
        "source": SOURCE,
        "type": f"pe.uni.contextapp.{TIPO}",
        "time": ahora,
        "subject": modelo.participante,
        "datacontenttype": "application/json",
        "dataschema": f"contracts/eventos/{TIPO}.json",
        "correlationid": evento_id,
        "origen": origen,
        "recibidoen": ahora,
        "data": {
            "modeloId": str(uuid.uuid4()),
            "version": m["version"],
            "familia": m["familia"],
            "grupoVariables": m["grupoVariables"],
            "rutaOnnx": modelo.ruta_en_bucket,
            "sha256": m["sha256"],
            "umbralMedio": m["umbralMedio"],
            "umbralAlto": m["umbralAlto"],
            "metricas": m["metricas"],
        },
    }
    if modelo.perfil is not None:  # LT y LTM (#172): el contrato los exige ahí
        crudo["data"]["rutaPerfil"] = modelo.ruta_perfil_en_bucket
        crudo["data"]["sha256Perfil"] = modelo.sha256_perfil
    return leer(crudo)
