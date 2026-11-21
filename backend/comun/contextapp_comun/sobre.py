"""Sobre CloudEvents 1.0 + correlationid, origen y recibidoen (PLAN §8.3).

Los JSON Schema de `contracts/` son la fuente única: aquí no se vuelve a
declarar la forma del sobre ni de cada `data`, se validan contra esos archivos.
Duplicarlos en pydantic sería tener dos verdades que se separan con el tiempo.

El `type` completo (`pe.uni.contextapp.uso.registrado.v1`) no es la routing key
del bus: esa es `uso.registrado`, sin prefijo ni versión, para que un consumidor
suscrito a `uso.registrado` siga recibiendo cuando aparezca una `.v2`.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

PREFIJO = "pe.uni.contextapp."

# Sin FormatChecker, "format" es solo documentación y un `time` sin zona
# horaria pasaría como válido: la hora del día saldría corrida cinco horas y es
# la variable principal del modelo (contracts/README.md).
#
# Y el FormatChecker solo sabe comprobar date-time si rfc3339-validator está
# instalado. Si falta, jsonschema no avisa: acepta todo y sigue. Eso haría que
# el backend pasara en verde validando MENOS de lo que dice validar, así que se
# comprueba al importar y se cae acá, no seis semanas después con el dataset
# lleno de horas corridas.
_FORMATOS = FormatChecker()
if "date-time" not in _FORMATOS.checkers:  # pragma: no cover
    raise RuntimeError(
        "Falta rfc3339-validator: sin el, los campos date-time no se comprueban "
        "y un `time` sin zona horaria pasaria como valido. "
        "Esta declarado en backend/comun/pyproject.toml; correr `uv sync`."
    )


class SobreInvalido(ValueError):
    """El sobre no cumple contracts/. Es un fallo permanente: no se reintenta."""


@lru_cache(maxsize=1)
def dir_contratos() -> Path:
    """Dónde está `contracts/`.

    En Docker llega por CONTRACTS_DIR; en local se busca subiendo desde este
    archivo, para que `uv run` funcione sin configurar nada.
    """
    if ruta := os.getenv("CONTRACTS_DIR"):
        d = Path(ruta)
        if not (d / "sobre.schema.json").is_file():
            raise RuntimeError(f"CONTRACTS_DIR={ruta} no tiene sobre.schema.json")
        return d

    for padre in Path(__file__).resolve().parents:
        if (padre / "contracts" / "sobre.schema.json").is_file():
            return padre / "contracts"
    raise RuntimeError(
        "No se encontró contracts/. Definir CONTRACTS_DIR o correr dentro del repo."
    )


@lru_cache(maxsize=1)
def _validador_sobre() -> Draft202012Validator:
    schema = json.loads((dir_contratos() / "sobre.schema.json").read_text("utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=_FORMATOS)


@lru_cache(maxsize=64)
def _validador_data(dataschema: str) -> Draft202012Validator:
    # El dataschema del sobre es una ruta relativa fijada por el contrato
    # ("contracts/eventos/<entidad>.<hecho>.vN.json"). Se toma solo el nombre
    # del archivo: así un sobre no puede hacernos leer fuera de contracts/.
    nombre = Path(dataschema).name
    if not nombre.endswith(".json") or "/" in nombre or "\\" in nombre:
        raise SobreInvalido(f"dataschema con forma inesperada: {dataschema!r}")
    archivo = dir_contratos() / "eventos" / nombre
    if not archivo.is_file():
        raise SobreInvalido(f"no existe el schema {dataschema!r}")
    schema = json.loads(archivo.read_text("utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=_FORMATOS)


# Reglas cuyo valor en el schema es corto y no sale del sobre: se pueden
# mostrar. `required` y `dependentRequired` dicen qué campo falta (el nombre
# sale del schema). El resto (oneOf, anyOf, if, additionalProperties), solo
# por nombre.
_REGLAS_CON_VALOR = frozenset({
    "type", "enum", "const", "format", "pattern",
    "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
    "minLength", "maxLength", "minItems", "maxItems", "multipleOf",
})


def _errores(validador: Draft202012Validator, doc: Any) -> list[str]:
    """Dónde falla y qué regla, **sin el valor que mandó el celular**.

    El mensaje de jsonschema copia el valor rechazado, y con `oneOf` o `anyOf`
    copia el `data` entero: un `uso.registrado` sin `paquete` dejaba en el log
    de Docker la latitud y la longitud del participante (21/11). Estos mensajes
    van a los logs del relay, de la ingesta y de `rellenar`, así que solo dicen
    el campo, la regla y lo que pide el schema.
    """
    errores = []
    for e in sorted(validador.iter_errors(doc), key=lambda e: list(e.absolute_path)):
        donde = "/".join(str(p) for p in e.absolute_path) or "(raíz)"
        regla = str(e.validator)
        if regla in _REGLAS_CON_VALOR:
            regla += f" {e.validator_value!r}"
        elif regla in ("required", "dependentRequired"):
            regla += f": falta {_que_falta(e)}"
        errores.append(f"{donde}: no cumple {regla}")
    # jsonschema da un error por campo que falta, y cada uno ya los nombra a
    # todos: sin quitar los repetidos, el log crecía con el cuadrado.
    return list(dict.fromkeys(errores))


def _que_falta(e: Any) -> str:
    """Los campos que faltan, con nombres del schema y no del sobre: de las
    claves que trajo el celular solo se mira si están."""
    trajo = e.instance if isinstance(e.instance, dict) else {}
    if e.validator == "required":
        faltan = [repr(k) for k in e.validator_value if k not in trajo]
    else:  # dependentRequired: {"latitud": ["longitud"], ...}
        faltan = [
            f"{d!r} (lo exige {campo!r})"
            for campo, exige in e.validator_value.items()
            if campo in trajo
            for d in exige
            if d not in trajo
        ]
    return ", ".join(dict.fromkeys(faltan)) or "?"


@dataclass(frozen=True, slots=True)
class Sobre:
    """Un evento ya validado contra `contracts/`."""

    crudo: dict[str, Any]

    # --- Identidad y enrutado ------------------------------------------------

    @property
    def id(self) -> str:
        """Clave de idempotencia: un consumidor ignora un id ya procesado."""
        return self.crudo["id"]

    @property
    def tipo(self) -> str:
        return self.crudo["type"]

    @property
    def routing_key(self) -> str:
        """`type` sin prefijo ni versión: `uso.registrado`."""
        sin_prefijo = self.tipo.removeprefix(PREFIJO)
        entidad, hecho, _version = sin_prefijo.rsplit(".", 2)
        return f"{entidad}.{hecho}"

    @property
    def participante(self) -> str:
        """El `subject`. Lo fija Supabase desde auth.uid(), nunca el celular."""
        return self.crudo["subject"]

    @property
    def source(self) -> str:
        return self.crudo["source"]

    @property
    def correlacion(self) -> str:
        """Agrupa los eventos de una misma sesión (desbloqueo → bloqueo)."""
        return self.crudo["correlationid"]

    # --- Tiempos y procedencia -----------------------------------------------

    @property
    def ocurrido_en(self) -> datetime:
        """Cuándo pasó, según el reloj del celular. Siempre con zona horaria."""
        return datetime.fromisoformat(self.crudo["time"])

    @property
    def recibido_en(self) -> datetime | None:
        """Cuándo lo recibió Supabase. Es el único reloj en el que confiamos
        para ordenar: el del celular puede estar mal puesto."""
        if (v := self.crudo.get("recibidoen")) is None:
            return None
        return datetime.fromisoformat(v.replace("Z", "+00:00"))

    @property
    def origen(self) -> str:
        return self.crudo["origen"]

    @property
    def es_simulacro(self) -> bool:
        """Los de simulacro SÍ entran al análisis: son los conjuntos A y B."""
        return self.origen == "simulacro"

    @property
    def es_prueba(self) -> bool:
        """Lo que genera el equipo al desarrollar. Esto sí se excluye."""
        return self.origen == "prueba"

    @property
    def data(self) -> dict[str, Any]:
        return self.crudo["data"]

    def campo(self, nombre: str, defecto: Any = None) -> Any:
        """Un campo de `data`, o el valor por defecto.

        Los campos con consentimiento propio (latitud, longitud, actividad)
        pueden no venir: el participante los revocó, o nunca los otorgó. El
        modelo T funciona sin ellos (PLAN §10).
        """
        return self.crudo["data"].get(nombre, defecto)

    def __str__(self) -> str:
        return f"{self.routing_key}[{self.id[:8]}] de {self.participante[:8]}"


def leer(crudo: dict[str, Any] | str | bytes) -> Sobre:
    """Valida un sobre y su `data`. Lanza SobreInvalido si algo no cuadra.

    Se validan las dos capas, igual que contracts/validar.py: el sobre y el
    contenido de `data` contra el schema que cita su propio `dataschema`.

    Cualquier texto que no se pueda leer es un sobre inválido, no otro error:
    quien llama (el relay, `bus._atender`) solo aparta lo que da SobreInvalido.
    `fn_publicar_evento` deja entrar dos cosas que Python no lee y que caben en
    sus 16 KB: un `1e5000`, que jsonb guarda como un entero de 5001 cifras
    (`ValueError`: Python no convierte más de 4300), y, en Windows, un JSON
    anidado unos 3000 niveles (`RecursionError`; en Linux, el de los
    contenedores, el límite pasa los 16 KB). Antes del 21/11, una fila así
    frenaba el relay para todos.
    """
    if isinstance(crudo, (str, bytes)):
        try:
            crudo = json.loads(crudo)
        except (ValueError, RecursionError) as e:  # JSONDecodeError es un ValueError
            raise SobreInvalido(f"no es JSON: {e}") from e

    if not isinstance(crudo, dict):
        raise SobreInvalido("el sobre debe ser un objeto JSON")

    # Lo mismo puede pasar con un dict ya leído: el mensaje de error de
    # jsonschema lleva el `repr` del valor, y el `repr` de un entero de más de
    # 4300 cifras o de una lista muy anidada también falla.
    try:
        if problemas := _errores(_validador_sobre(), crudo):
            raise SobreInvalido("sobre: " + "; ".join(problemas))
        if problemas := _errores(_validador_data(crudo["dataschema"]), crudo["data"]):
            raise SobreInvalido(f"data de {crudo['type']}: " + "; ".join(problemas))
    except SobreInvalido:
        raise  # también es un ValueError: que no lo tape el de abajo
    except RecursionError as e:
        raise SobreInvalido("el sobre está anidado más de lo que se puede validar") from e
    except ValueError as e:
        raise SobreInvalido(f"el sobre tiene un valor que no se puede validar: {e}") from e

    return Sobre(crudo)


def tipos_conocidos() -> set[str]:
    """Los `type` para los que existe un schema en contracts/eventos/."""
    return {
        PREFIJO + p.name.removesuffix(".json")
        for p in (dir_contratos() / "eventos").glob("*.json")
    }
