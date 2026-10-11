## Qué cambia

<!-- Una o dos líneas. Enlaza la sección del PLAN o el ADR si aplica. -->

## Checklist ([PLAN §18](../docs/PLAN.md#18-buenas-prácticas))

- [ ] ¿La función nueva que escribe en Supabase confía en algo que mandó el celular? Si sí, se recalcula o valida en el servidor.
- [ ] ¿El evento nuevo tiene su JSON Schema y ejemplos válidos e inválidos en `contracts/`?
- [ ] ¿El consumidor nuevo es idempotente, atiende `participante.retirado` y `consentimiento.cambiado`, y tiene su cola con DLQ en `infra/rabbitmq/definitions.json`?
- [ ] ¿La regla de negocio nueva en SQL tiene su prueba en `supabase/tests/`?
- [ ] ¿Se verificó que la prueba nueva **falla** si se rompe a propósito la regla que cubre?
- [ ] ¿Alguna variable del modelo usa la identidad de la app (paquete o *hash*)? No debe ([PLAN §9.2](../docs/PLAN.md#92-variables)).
- [ ] Si toca `features.py` o `Features.kt`: ¿siguen dando lo mismo en los 200 vectores de `ml/paridad/`?
- [ ] ¿Entra algún dato real al repo (parquet, exportación, captura con coordenadas)? No debe: va en `ml/datos/`.
- [ ] ¿El cambio puede romper la rama `recoleccion`? Si sí, se probó primero en el flavor `dev` y se avisó al grupo de participantes.
- [ ] Si cambia un permiso del manifiesto: ¿se actualizó también el texto del consentimiento con una versión nueva, en este mismo PR?
- [ ] ¿Se necesitan secretos nuevos en GitHub? Ver la tabla del README.
- [ ] Si toca `contracts/`: lo aprobó al menos otro integrante y se actualizó `contracts/CHANGELOG.md`.
