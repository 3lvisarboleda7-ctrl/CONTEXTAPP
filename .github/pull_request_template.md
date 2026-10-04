## Qué cambia

<!-- Una o dos líneas. Enlaza la sección del PLAN o el ADR si aplica. -->

## Checklist (PLAN §13.3)

- [ ] ¿La función nueva que escribe en Supabase confía en algo que mandó el celular? Si sí, se recalcula o valida en el servidor.
- [ ] ¿El evento nuevo tiene su JSON Schema y ejemplos válidos e inválidos en `contracts/`?
- [ ] ¿El consumidor nuevo es idempotente, respeta la marca de borrado (PLAN §10.1) y tiene su cola con DLQ en `infra/rabbitmq/definitions.json`?
- [ ] ¿La regla de negocio nueva en SQL tiene su prueba en `supabase/tests/`?
- [ ] ¿La feature nueva vive en `contextapp_features` y no está duplicada?
- [ ] ¿El cambio puede romper la rama `recoleccion`? Si sí, se probó primero en el flavor `dev`.
- [ ] ¿Se necesitan secretos nuevos en GitHub? Ver la tabla del README.
- [ ] Si toca `contracts/`: lo aprobó al menos otro integrante y se actualizó `contracts/CHANGELOG.md`.
