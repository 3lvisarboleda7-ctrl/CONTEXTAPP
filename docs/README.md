# docs/

| Documento | Estado | Dueño | Para cuándo |
|---|---|---|---|
| [PLAN.md](PLAN.md) | **v2.0** (11/10/2026) | Todos | — |
| [adr/](adr/) | 0001–0005 | Quien toma la decisión | Una por decisión relevante |
| [ALCANCE.md](ALCANCE.md) | Redactado: objetivos, beneficios, límites y metas; PDF verificado de una página | Juan | **13/10** |
| [CONSENTIMIENTO.md](CONSENTIMIENTO.md) | **Redactado**, versión `2026-10`. Falta reemplazar el correo de contacto y el responsable del tratamiento, y pasarlo a PDF | Elvis | **13/10** |
| [GUIA_INSTALACION.md](GUIA_INSTALACION.md) | Borrador con pasos por marca; PDF A5 (media hoja A4). Faltan capturas y prueba en los tres celulares | Juan | **13/10** |
| [BIBLIOGRAFIA.md](BIBLIOGRAFIA.md) | 24 referencias académicas cotejadas en arXiv/Crossref; fuentes oficiales y correcciones de metadatos | Juan | **13/10** |
| [CATALOGO_APPS_CRITICAS.md](CATALOGO_APPS_CRITICAS.md) | SQL y evidencia pública de nueve apps; pendiente ADB y revisión/aplicación de Elvis | Juan + Elvis | **13/10** |
| [ENTREGA_JUAN.md](ENTREGA_JUAN.md) | Estado y verificaciones de J1-J5 | Juan | **13/10** |
| `PRIVACIDAD.md` | Pendiente: Ley 29733, bases de tratamiento, derechos ARCO, retención, incidentes en 48 h | Elvis | S2 (26/10) |
| `PROTOCOLO_SIMULACROS.md` | Pendiente: el detalle operativo de PLAN §6.5 | Todos | S4 (09/11) |
| `ARQUITECTURA.md` | Pendiente | Elvis | S10 |
| Buenas prácticas | No va en un documento aparte: está en [PLAN §18](PLAN.md#18-buenas-prácticas), [README → Ramas](../README.md#ramas-y-flujo-de-trabajo), [supabase/README.md](../supabase/README.md) (permisos, migraciones y pruebas SQL) y [contracts/README.md](../contracts/README.md) (nombres y versionado) | Elvis | Hecho |
| `EVENTOS.md` | No va: el catálogo está en [PLAN §8.3](PLAN.md#83-catálogo-de-eventos-cloudevents-10-prefijo-peunicontextapp) y los schemas en [contracts/](../contracts/) | — | — |

Lo que hay que tener listo para el martes 13/10, con responsable y criterio de "listo", está en [PLAN §14](PLAN.md#14-entregables-para-el-martes-13-de-octubre).

## ADRs

Una decisión por archivo, numerada (`NNNN-titulo-corto.md`), con su fuente. Copiar [adr/0000-plantilla.md](adr/0000-plantilla.md). Una decisión aceptada no se edita: se reemplaza con un ADR nuevo que la marque como *Reemplazada por NNNN*.

| ADR | Decisión | Estado |
|---|---|---|
| [0001](adr/0001-supabase-entrada-rabbitmq-bus.md) | Supabase como entrada del celular y RabbitMQ como bus entre servicios | Aceptada, sin cambios en la v2 |
| [0002](adr/0002-cloudevents.md) | CloudEvents 1.0 con `correlationid` y `origen` | Aceptada; en la v2 `origen` pasa a `real \| simulacro \| prueba` |
| [0003](adr/0003-ubicacion-como-hipotesis.md) | La ubicación es una hipótesis y se mide por ablación | Aceptada; su principio es ahora H1, y su regla de minimización la reemplaza 0004 |
| [0004](adr/0004-coordenadas-en-el-servidor.md) | Enviar coordenadas al servidor, a 4 decimales y en tabla restringida | Aceptada (v2) |
| [0005](adr/0005-identificador-sin-imei.md) | UUID aleatorio + código de participante, no el IMEI | Aceptada (v2) |

Las dos decisiones de la v2 son las que hay que poder defender ante el profesor: 0005 porque contradice su sugerencia del IMEI, y 0004 porque invierte lo que el propio equipo había decidido en la v1. Las respuestas cortas están en [PLAN §14.2](PLAN.md#142-qué-responder-en-los-dos-puntos-sensibles).
