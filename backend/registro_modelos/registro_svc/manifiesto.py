"""Lee y valida la carpeta de un modelo que deja `ml/` (decisión H).

La carpeta tiene `modelo.onnx` y `manifiesto.json` y, en un modelo LT o LTM,
`perfil.json`: el perfil del dueño con el que se entrenó, que el celular
necesita para las variables de ubicación (#172). El manifiesto se valida contra
`contracts/archivos/manifiesto_modelo.v1.json` y el perfil contra
`perfil_dueno.v1.json`; aquí se comprueba lo que un JSON Schema no puede: que
los archivos existan, que su `sha256` y su tamaño sean los declarados, que el
umbral alto no quede por debajo del medio y que las coordenadas del perfil no
tengan más de 4 decimales, como en el resto del servidor.

Un modelo que no pasa todo esto no se sube: el launcher lo cargaría y pediría
el PIN, u ocultaría las apps, con un archivo que nadie comprobó.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any

from contextapp_comun.sobre import dir_contratos
from jsonschema import Draft202012Validator, FormatChecker

ESQUEMA = "archivos/manifiesto_modelo.v1.json"
ESQUEMA_PERFIL = "archivos/perfil_dueno.v1.json"
NOMBRE_MANIFIESTO = "manifiesto.json"
# Como numeric(6,4)/(7,4) en el servidor (CLAUDE.md, «Coordenadas»).
DECIMALES_COORDENADAS = 4


class ManifiestoInvalido(ValueError):
    """La carpeta no se puede publicar. El mensaje dice por qué."""


@dataclass(frozen=True)
class Modelo:
    """Un modelo validado, listo para subir."""

    carpeta: Path
    manifiesto: dict[str, Any]
    contenido: bytes
    # El perfil del dueño, tal como está en perfil.json; None en un modelo T.
    perfil: bytes | None = None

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

    @property
    def sha256_perfil(self) -> str | None:
        return None if self.perfil is None else self.manifiesto["perfil"]["sha256"]

    @property
    def ruta_perfil_en_bucket(self) -> str:
        """Junto al ONNX, en la misma carpeta: la misma política de Storage lo protege."""
        return f"{self.participante}/{self.version}.perfil.json"


def _sin_constantes(nombre: str) -> None:
    """`json` acepta NaN e Infinity, y NaN pasa cualquier `minimum`/`maximum`."""
    raise ValueError(f"{nombre} no es un número válido en JSON")


def _sin_claves_repetidas(pares: list[tuple[str, Any]]) -> dict[str, Any]:
    """`json` se queda con la última clave repetida: lo validado no sería lo que se sube."""
    claves = [k for k, _ in pares]
    if len(set(claves)) != len(claves):
        raise ValueError("una clave está repetida en el mismo objeto")
    return dict(pares)


@cache
def _validador(contrato: str = ESQUEMA) -> Draft202012Validator:
    esquema = json.loads((dir_contratos() / contrato).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(esquema)
    return Draft202012Validator(esquema, format_checker=FormatChecker())


def _errores(contrato: str, documento: Any, sin_valores: bool = False) -> str:
    """Los errores del contrato, uno por campo.

    `sin_valores`: solo dónde y qué regla, nunca el valor. Para el perfil, que son
    coordenadas del dueño: un mensaje de error termina en la terminal y en logs
    (como `sobre._errores` desde el 21/11).
    """
    errores = sorted(
        _validador(contrato).iter_errors(documento), key=lambda e: list(e.absolute_path)
    )
    return "; ".join(
        f"{'/'.join(str(p) for p in e.absolute_path) or '(raíz)'}: "
        + (f"no cumple {e.validator}" if sin_valores else e.message[:200])
        for e in errores
    )


def leer_carpeta(carpeta: Path | str) -> Modelo:
    carpeta = Path(carpeta)
    ruta_manifiesto = carpeta / NOMBRE_MANIFIESTO
    if not ruta_manifiesto.is_file():
        raise ManifiestoInvalido(f"no hay {NOMBRE_MANIFIESTO} en {carpeta}")
    try:
        manifiesto = json.loads(ruta_manifiesto.read_text(encoding="utf-8"),
                                parse_constant=_sin_constantes,
                                object_pairs_hook=_sin_claves_repetidas)
    except RecursionError as e:
        raise ManifiestoInvalido(f"{NOMBRE_MANIFIESTO} anida demasiados niveles") from e
    except ValueError as e:  # también JSONDecodeError y UnicodeDecodeError
        raise ManifiestoInvalido(f"{NOMBRE_MANIFIESTO} no es JSON: {e}") from e

    if detalle := _errores(ESQUEMA, manifiesto):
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
    perfil = _leer_perfil(carpeta, manifiesto["perfil"]) if "perfil" in manifiesto else None
    return Modelo(carpeta=carpeta, manifiesto=manifiesto, contenido=contenido, perfil=perfil)


def _leer_perfil(carpeta: Path, declarado: dict[str, Any]) -> bytes:
    """El perfil.json comprobado: archivo, tamaño, sha256, contrato y 4 decimales."""
    ruta = carpeta / declarado["archivo"]
    if not ruta.is_file():
        raise ManifiestoInvalido(f"falta {declarado['archivo']} en {carpeta}")
    contenido = ruta.read_bytes()
    if len(contenido) != declarado["tamanoBytes"]:
        raise ManifiestoInvalido(
            f"el perfil pesa {len(contenido)} bytes y el manifiesto dice {declarado['tamanoBytes']}"
        )
    calculado = hashlib.sha256(contenido).hexdigest()
    if calculado != declarado["sha256"]:
        raise ManifiestoInvalido(
            f"el sha256 del perfil ({calculado[:12]}…) no es el del manifiesto "
            f"({declarado['sha256'][:12]}…): el archivo cambió después de exportarlo"
        )
    try:
        texto = contenido.decode("utf-8")
        perfil = json.loads(texto, parse_constant=_sin_constantes,
                            object_pairs_hook=_sin_claves_repetidas)
        # Con Decimal, para ver los decimales que trae el archivo, no los del float.
        exacto = json.loads(texto, parse_float=Decimal, parse_constant=_sin_constantes,
                            object_pairs_hook=_sin_claves_repetidas)
    except RecursionError as e:
        raise ManifiestoInvalido(f"{declarado['archivo']} anida demasiados niveles") from e
    except ValueError as e:  # también JSONDecodeError y UnicodeDecodeError
        # Sin el texto del error: el de JSON no copia valores, pero el nuestro de
        # NaN tampoco lo necesita, y así ningún mensaje lleva una coordenada.
        raise ManifiestoInvalido(f"{declarado['archivo']} no es JSON válido") from e
    if detalle := _errores(ESQUEMA_PERFIL, perfil, sin_valores=True):
        raise ManifiestoInvalido(f"el perfil no cumple el contrato: {detalle}")
    coordenadas = [(f"lugares/{i}/{campo}", lugar[campo])
                   for i, lugar in enumerate(exacto["lugares"])
                   for campo in ("latitud", "longitud")]
    coordenadas += [(f"historial/{i}/{j}", c)
                    for i, punto in enumerate(exacto["historial"]) for j, c in enumerate(punto)]
    for donde, c in coordenadas:
        if isinstance(c, Decimal) and c.normalize().as_tuple().exponent < -DECIMALES_COORDENADAS:
            raise ManifiestoInvalido(
                f"el perfil tiene una coordenada con más de {DECIMALES_COORDENADAS} decimales"
                f" en {donde}: el servidor no guarda más precisión que esa, y el modelo"
                " tampoco debería entrenarse con ella"
            )
    return contenido
