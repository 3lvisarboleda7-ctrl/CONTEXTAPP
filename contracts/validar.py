#!/usr/bin/env python3
"""Valida los ejemplos de contracts/ejemplos/ contra los JSON Schema.

Cada ejemplo es un sobre COMPLETO, así que se validan las dos capas:
  1. el sobre contra sobre.schema.json;
  2. su "data" contra el schema que indica su propio "dataschema".

Los de validos/ tienen que pasar las dos. Los de invalidos/ tienen que fallar
al menos una: un ejemplo inválido que pasa significa que el schema no está
cubriendo la regla que ese archivo dice romper, y eso es un fallo.

    python contracts/validar.py            # desde la raíz del repo
    uv run --with jsonschema --with rfc3339-validator contracts/validar.py

Lo corre contratos.yml en cada pull request que toque contracts/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:
    sys.exit("Faltan dependencias. Correr con:\n"
             "  uv run --with jsonschema --with rfc3339-validator contracts/validar.py")

# Sin esto, "format" es solo documentacion: jsonschema NO lo comprueba, y un
# time sin zona horaria pasaria como valido. Con el, date-time se valida de
# verdad (necesita rfc3339-validator instalado).
FORMATOS = FormatChecker()
if "date-time" not in FORMATOS.checkers:
    sys.exit("Falta rfc3339-validator: sin el, los campos date-time no se "
             "comprueban y un time sin zona horaria pasaria. Correr con:\n"
             "  uv run --with jsonschema --with rfc3339-validator contracts/validar.py")

RAIZ = Path(__file__).resolve().parent
VERDE, ROJO, GRIS, FIN = "\033[32m", "\033[31m", "\033[90m", "\033[0m"


def cargar(ruta: Path) -> dict:
    with ruta.open(encoding="utf-8") as f:
        return json.load(f)


def errores(validador: Draft202012Validator, doc) -> list[str]:
    return [
        f"{'/'.join(str(p) for p in e.absolute_path) or '(raíz)'}: {e.message}"
        for e in sorted(validador.iter_errors(doc), key=lambda e: list(e.absolute_path))
    ]


def main() -> int:
    sobre_schema = cargar(RAIZ / "sobre.schema.json")
    Draft202012Validator.check_schema(sobre_schema)
    val_sobre = Draft202012Validator(sobre_schema, format_checker=FORMATOS)

    # Los schemas de data, indexados por su ruta tal como la cita "dataschema".
    val_data: dict[str, Draft202012Validator] = {}
    for ruta in sorted((RAIZ / "eventos").glob("*.json")):
        schema = cargar(ruta)
        Draft202012Validator.check_schema(schema)
        val_data[f"contracts/eventos/{ruta.name}"] = Draft202012Validator(
            schema, format_checker=FORMATOS)
    print(f"{len(val_data)} schemas de evento, todos válidos como JSON Schema 2020-12")

    fallos: list[str] = []
    sin_ejemplo = set(val_data)

    for carpeta, debe_pasar in (("validos", True), ("invalidos", False)):
        ejemplos = sorted((RAIZ / "ejemplos" / carpeta).glob("*.json"))
        if not ejemplos:
            fallos.append(f"{carpeta}/ está vacía")
            continue
        print(f"\n{carpeta}/ ({len(ejemplos)})")

        for ruta in ejemplos:
            doc = cargar(ruta)
            problemas = errores(val_sobre, doc)

            ds = doc.get("dataschema")
            if ds in val_data:
                sin_ejemplo.discard(ds)
                problemas += errores(val_data[ds], doc.get("data"))
            elif not problemas:
                # Un dataschema que no existe ya es motivo de rechazo; si el
                # sobre tampoco valida, el error del sobre ya lo explica.
                problemas.append(f"(raíz): dataschema desconocido: {ds!r}")

            paso = not problemas
            if paso == debe_pasar:
                print(f"  {VERDE}OK{FIN}    {ruta.name}")
                if not debe_pasar:
                    print(f"        {GRIS}rechazado por: {problemas[0]}{FIN}")
            else:
                print(f"  {ROJO}FALLA{FIN} {ruta.name}")
                if debe_pasar:
                    for p in problemas:
                        print(f"        {ROJO}{p}{FIN}")
                    fallos.append(f"{carpeta}/{ruta.name}: debería validar y no valida")
                else:
                    print(f"        {ROJO}debería ser rechazado y pasó: el schema no "
                          f"cubre la regla que este archivo rompe{FIN}")
                    fallos.append(f"{carpeta}/{ruta.name}: debería fallar y pasó")

    # Los archivos que cruzan entre módulos (contracts/archivos/), como el
    # manifiesto del modelo que ml/ le entrega al registro. No llevan sobre:
    # cada ejemplo se valida directo contra el schema que nombra su archivo,
    # <schema>.<caso>.json.
    for ruta in sorted((RAIZ / "archivos").glob("*.json")):
        schema = cargar(ruta)
        Draft202012Validator.check_schema(schema)
        val = Draft202012Validator(schema, format_checker=FORMATOS)
        base = ruta.stem
        sin_ejemplo.add(f"contracts/archivos/{ruta.name}")
        for carpeta, debe_pasar in (("validos", True), ("invalidos", False)):
            ejemplos = sorted((RAIZ / "ejemplos" / "archivos" / carpeta).glob(f"{base}.*.json"))
            if not ejemplos:
                fallos.append(f"archivos/{base}: sin ejemplos {carpeta}")
                continue
            sin_ejemplo.discard(f"contracts/archivos/{ruta.name}")
            print(f"\narchivos/{carpeta}/ ({len(ejemplos)})")
            for ej in ejemplos:
                problemas = errores(val, cargar(ej))
                paso = not problemas
                if paso == debe_pasar:
                    print(f"  {VERDE}OK{FIN}    {ej.name}")
                    if not debe_pasar:
                        print(f"        {GRIS}rechazado por: {problemas[0]}{FIN}")
                else:
                    print(f"  {ROJO}FALLA{FIN} {ej.name}")
                    for pr in problemas:
                        print(f"        {ROJO}{pr}{FIN}")
                    fallos.append(f"archivos/{carpeta}/{ej.name}: "
                                  + ("debería validar y no valida" if debe_pasar else "debería fallar y pasó"))

    # Un schema sin ejemplos no está probado: nadie se daría cuenta si cambia.
    if sin_ejemplo:
        print()
        for ds in sorted(sin_ejemplo):
            print(f"  {ROJO}FALLA{FIN} {ds} no tiene ningún ejemplo")
            fallos.append(f"{ds}: sin ejemplos")

    print()
    if fallos:
        print(f"{ROJO}{len(fallos)} problema(s):{FIN}")
        for f in fallos:
            print(f"  - {f}")
        return 1
    print(f"{VERDE}Todos los contratos y sus ejemplos están en orden.{FIN}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
