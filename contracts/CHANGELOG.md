# Changelog de contratos

Formato: una entrada por pull request que toque `contracts/`, la más reciente arriba.

## Sin publicar (v1 en preparación)

- Agregados los schemas de Elvis con sus ejemplos válidos e inválidos: `consentimiento.cambiado.v1`, `historial.eliminado.v1`, `recomendacion.disponible.v1`, `recomendacion.expirada.v1` y `politica.ajustada.v1`.
- `sobre.schema.json`: extensión opcional `recibidoen` (hora de Supabase al recibir el evento), según PLAN v1.1 §6.1.
- Agregado `sobre.schema.json`: sobre CloudEvents 1.0 con `correlationid` y `origen`.
