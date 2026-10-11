# 0002. Formato de eventos CloudEvents 1.0 con correlationid y origen

- **Estado:** Aceptada. El sobre no cambia en la v2; solo el vocabulario de `origen`
- **Fecha:** 2026-10-03 · revisada el 2026-10-11
- **Autor:** Elvis Arboleda

## Contexto

Productores y consumidores están escritos en Dart y Python por personas distintas. Se necesita un sobre común para idempotencia, trazabilidad y separación de datos reales, de simulacro y de prueba.

## Decisión

Todos los eventos usan CloudEvents 1.0 con dos extensiones: `correlationid` (agrupa los eventos de una misma sesión) y `origen`. El sobre está en `contracts/sobre.schema.json`; el contenido de cada `type`, en `contracts/eventos/`.

## Alternativas consideradas

- Formato propio: obliga a reinventar campos que CloudEvents ya estandariza.
- Avro/Protobuf con registro de esquemas: demasiada infraestructura para el alcance del curso.

## Consecuencias

- El `id` es la clave de idempotencia.
- Los eventos de una misma sesión se agrupan por `correlationid`, que es la unidad de decisión del modelo (PLAN §9.1).
- Los eventos `prueba` se excluyen de la evaluación.
- `dataschema` usa una ruta relativa (`contracts/eventos/...`); la especificación pide un URI absoluto. Se acepta por simplicidad mientras ningún SDK de CloudEvents lo exija.

## Fuentes

- CNCF, *CloudEvents Specification* v1.0.
- Hohpe y Woolf (2003), *Enterprise Integration Patterns*.

## Qué cambió con la v2 (2026-10-11)

El sobre se conserva entero. Lo único que cambia es el vocabulario de `origen`:

| v1 | v2 | Por qué |
|---|---|---|
| `real` | `real` | Igual |
| `manual` | `prueba` | Lo que genera el equipo al desarrollar; se excluye del análisis |
| `simulado` (se excluía) | `simulacro` (**se analiza**) | En la v2 los simulacros son los conjuntos de prueba A y B: son la evaluación, no ruido (PLAN §9.4) |

Ese cambio de significado es el motivo del rename: dejar `simulado` habría invitado a filtrarlo, que es justo lo contrario de lo que hay que hacer.
