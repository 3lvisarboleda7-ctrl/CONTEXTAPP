# 0002. Formato de eventos CloudEvents 1.0 con correlationid y origen

- **Estado:** Aceptada
- **Fecha:** 2026-10-03
- **Autor:** Elvis Arboleda

## Contexto

Productores y consumidores están escritos en Dart y Python por personas distintas. Se necesita un sobre común para idempotencia, trazabilidad de la cadena contexto → recomendación y separación de datos reales y simulados.

## Decisión

Todos los eventos usan CloudEvents 1.0 con dos extensiones: `correlationid` (nace en `ContextoActualizado` y recorre la cadena) y `origen` (`real`, `manual`, `simulado`). El sobre está en `contracts/sobre.schema.json`; el contenido de cada `type`, en `contracts/eventos/`.

## Alternativas consideradas

- Formato propio: obliga a reinventar campos que CloudEvents ya estandariza.
- Avro/Protobuf con registro de esquemas: demasiada infraestructura para el alcance del curso.

## Consecuencias

- El `id` es la clave de idempotencia.
- La latencia contexto → recomendación se mide por `correlationid`.
- Los eventos `simulado` se excluyen de la evaluación.
- `dataschema` usa una ruta relativa (`contracts/eventos/...`); la especificación pide un URI absoluto. Se acepta por simplicidad mientras ningún SDK de CloudEvents lo exija.

## Fuentes

- CNCF, *CloudEvents Specification* v1.0.
- Hohpe y Woolf (2003), *Enterprise Integration Patterns*.
