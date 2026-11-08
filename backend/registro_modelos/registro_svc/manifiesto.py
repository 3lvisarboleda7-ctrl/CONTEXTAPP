"""Lee y valida la carpeta de un modelo que deja `ml/` (decisión H).

La carpeta tiene `modelo.onnx` y `manifiesto.json`. El manifiesto se valida
contra `contracts/archivos/manifiesto_modelo.v1.json`, y aquí se comprueba lo
que un JSON Schema no puede: que el archivo exista, que su `sha256` y su tamaño
sean los declarados y que el umbral alto no quede por debajo del medio.

Un modelo que no pasa todo esto no se sube: el launcher lo cargaría y pediría
el PIN, u ocultaría las apps, con un archivo que nadie comprobó.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from contextapp_comun.sobre import dir_contratos
from jsonschema import Draft202012Validator, FormatChecker

ESQUEMA = "archivos/manifiesto_modelo.v1.json"
NOMBRE_MANIFIESTO = "manifiesto.json"


class ManifiestoInvalido(ValueError):
    """La carpeta no se puede publicar. El mensaje dice por qué."""


@dataclass(frozen=True)
class Modelo:
    """Un modelo validado, listo para subir."""

    carpeta: Path
    manifiesto: dict[str, Any]
    contenido: bytes

    @property
    def participante(self) -> str:
        return self.manifiesto["participanteId"]

    @property
    def version(self) -> str:
        return self.manifiesto["version"]

    @property
    def sha256(self) -> str:
        return self.manifiesto["sha256"]

    @property
    def ruta_en_bucket(self) -> str:
        """`<participante>/<version>.onnx`: la política de Storage solo deja leer la propia."""
        return f"{self.participante}/{self.version}.onnx"


@cache
def _validador() -> Draft202012Validator:
    esquema = json.loads((dir_contratos() / ESQUEMA).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(esquema)
    return Draft202012Validator(esquema, format_checker=FormatChecker())


def leer_carpeta(carpeta: Path | str) -> Modelo:
    carpeta = Path(carpeta)
    ruta_manifiesto = carpeta / NOMBRE_MANIFIESTO
    if not ruta_manifiesto.is_file():
        raise ManifiestoInvalido(f"no hay {NOMBRE_MANIFIESTO} en {carpeta}")
    try:
        manifiesto = json.loads(ruta_manifiesto.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ManifiestoInvalido(f"{NOMBRE_MANIFIESTO} no es JSON: {e}") from e

    errores = sorted(
        _validador().iter_errors(manifiesto), key=lambda e: list(e.absolute_path)
    )
    if errores:
        detalle = "; ".join(
            f"{'/'.join(str(p) for p in e.absolute_path) or '(raíz)'}: {e.message}"
            for e in errores
        )
        raise ManifiestoInvalido(f"el manifiesto no cumple el contrato: {detalle}")

    ruta_onnx = carpeta / manifiesto["archivo"]
    if not ruta_onnx.is_file():
        raise ManifiestoInvalido(f"falta {manifiesto['archivo']} en {carpeta}")
    contenido = ruta_onnx.read_bytes()

    if len(contenido) != manifiesto["tamanoBytes"]:
        raise ManifiestoInvalido(
            f"el ONNX pesa {len(contenido)} bytes y el manifiesto dice {manifiesto['tamanoBytes']}"
        )
    calculado = hashlib.sha256(contenido).hexdigest()
    if calculado != manifiesto["sha256"]:
        raise ManifiestoInvalido(
            f"el sha256 del ONNX ({calculado[:12]}…) no es el del manifiesto "
            f"({manifiesto['sha256'][:12]}…): el archivo cambió después de exportarlo"
        )
    if manifiesto["umbralAlto"] < manifiesto["umbralMedio"]:
        raise ManifiestoInvalido(
            f"el umbral alto ({manifiesto['umbralAlto']}) está por debajo del medio "
            f"({manifiesto['umbralMedio']})"
        )
    return Modelo(carpeta=carpeta, manifiesto=manifiesto, contenido=contenido)
