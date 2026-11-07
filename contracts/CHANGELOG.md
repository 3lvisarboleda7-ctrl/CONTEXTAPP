# Changelog de contratos

Formato: una entrada por pull request que toque `contracts/`, la más reciente arriba.

## Sin publicar (v2 en preparación)

- `consentimiento.cambiado.v1`: solo cambia la descripción, sin efecto en la validación. Revocar corta la captura desde esa fecha y lo anterior se conserva (decisión E, 06/11).
- `sobre.schema.json`: `origen` pasa de `real | manual | simulado` a **`real | simulacro | prueba`**. En la v2 los eventos de simulacro no se excluyen del análisis: son los conjuntos de prueba A y B ([PLAN §9.4](../docs/PLAN.md#94-etiquetas-y-conjuntos-de-prueba)). `prueba` reemplaza a `manual` para los eventos que genera el equipo al desarrollar.
- `sobre.schema.json`: la descripción de `correlationid` ya no habla de la cadena contexto → recomendación; ahora agrupa los eventos de una misma **sesión** (desbloqueo → bloqueo).
- **Descartados con el giro a la v2:** `recomendacion.disponible.v1`, `recomendacion.expirada.v1` y `politica.ajustada.v1`, del PR `arbol1/contratos-v1`. Eran del recomendador de apps. Se conserva `consentimiento.cambiado.v1`, que la v2 sigue usando igual.
- **Agregados los 13 schemas de la v2**, con 19 ejemplos válidos y 18 inválidos, y `validar.py` + `contratos.yml` que los comprueban en CI.
- `uso.registrado.v1`: `paquete` XOR `paqueteHash` con `oneOf`; `latitud` y `longitud` atadas con `dependentRequired`.
- `consentimiento.cambiado.v1`: suma `perfil` y `simulacros` al enum, y `versionTexto` pasa a ser obligatorio solo cuando `vigente` es `true`.
- Las coordenadas **no** llevan `multipleOf: 0.0001`: falla por punto flotante (`-12.1` no es múltiplo exacto). La regla de los 4 decimales la impone `numeric(_,4)` en Supabase; el schema solo la documenta.

## v1 (reemplazada)

- `sobre.schema.json`: extensión opcional `recibidoen` (hora de Supabase al recibir el evento).
- Agregado `sobre.schema.json`: sobre CloudEvents 1.0 con `correlationid` y `origen`.
