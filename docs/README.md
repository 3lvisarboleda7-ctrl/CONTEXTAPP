# Documentación de ContextApp

## Primera entrega de Juan

Empieza por [los dos PDF de entrega](entrega/): **alcance** y **guía de instalación**. La guía reúne las 15 capturas de Juan y los pasos en un único archivo.

| Documento | Dónde abrirlo | Estado |
|---|---|---|
| Alcance del proyecto | [PDF de una página](entrega/ALCANCE.pdf) | Objetivos, beneficios, límites y metas |
| Sustento de las decisiones del modelo | [PDF de 13 páginas, APA 7](entrega/SUSTENTO_DECISIONES.pdf) | Qué dice la literatura de cada decisión, con respuestas breves para sustentar; se regenera con `bash paper/sustento/generar.sh` |
| Guía de instalación y uso inicial | [PDF de ocho páginas](entrega/GUIA_INSTALACION_PILOTO.pdf) | Prueba manual de Juan en TECNO KJ5 / Android 13; otros dos celulares y segundo plano pendientes |
| Bibliografía | [Referencias académicas](BIBLIOGRAFIA.md) | 24 referencias cotejadas, con DOI/arXiv y fuentes oficiales |
| Catálogo de apps críticas | [Nueve aplicaciones](CATALOGO_APPS_CRITICAS.md) | Carga manual en dev comprobada el 13/10; ADB y registro de la migración pendientes |

Los textos editables de los PDF están en [ALCANCE.md](ALCANCE.md) y [GUIA_INSTALACION.md](GUIA_INSTALACION.md). Son las fuentes de esos mismos documentos.

El estado de las cinco tareas de Juan, incluida la preparación de Python, está en [el seguimiento de J1-J5](apoyo/ENTREGA_JUAN.md).

## Apoyo para completar el piloto

En [apoyo/](apoyo/) se conservan las comprobaciones y pendientes del equipo:

- [Estado de J1-J5](apoyo/ENTREGA_JUAN.md).
- [Ficha de los tres celulares](apoyo/VERIFICACION_PILOTO.md), con [versión imprimible](apoyo/VERIFICACION_PILOTO.pdf).
- [Informe de la prueba de Juan](apoyo/EVIDENCIA_PILOTO_JUAN.md). Las capturas están incorporadas en la guía de instalación.

## Documentos del equipo

| Documento | Responsable | Estado |
|---|---|---|
| [material_exposicion/](material_exposicion/) | Steven | 08/12: la [presentación de la exposición por turnos](material_exposicion/Presentacion_exposicion_por_turnos.pptx) (24 diapositivas: Steven, Elvis y Juan, un turno cada uno) y su [guion](material_exposicion/Guion_exposicion_por_turnos.pdf) con lo que se dice en cada diapositiva, tiempos y preguntas probables ([editable](material_exposicion/Guion_exposicion_por_turnos.md)) |
| [PENDIENTES.md](PENDIENTES.md) | Todos | La lista viva de lo que falta, con casillas |
| [HALLAZGOS.md](HALLAZGOS.md) | Todos | Pruebas, hallazgos y soluciones, incluido lo que se descartó |
| [PLAN.md](PLAN.md) | Todos | v2.0, 11/10/2026; [tareas de primera entrega](PLAN.md#14-entregables-para-el-martes-13-de-octubre) |
| [CONSENTIMIENTO.md](CONSENTIMIENTO.md) | Elvis | Redactado, versión 2026-10; responsable y correo de contacto pendientes, además del PDF |
| [adr/](adr/) | Quien toma la decisión | Decisiones 0001-0005 |
| `PRIVACIDAD.md` | Elvis | Pendiente para S2, 26/10: tratamiento, derechos ARCO, retención e incidentes |
| `PROTOCOLO_SIMULACROS.md` | Todos | Pendiente para S4, 09/11; detalle operativo en PLAN §6.5 |
| [Diagrama de arquitectura](arquitectura/diagrama.png) | Steven | 05/11: celular, Supabase, PC del equipo, `ml/` y publicación; también [oscuro](arquitectura/diagrama-oscuro.png) y [HTML](arquitectura/diagrama.html) |
| [INFORME_TECNICO.md](INFORME_TECNICO.md) | Elvis | **Borrador editable** (08/11): arquitectura, datos, seguridad, calidad, operación, pruebas y decisiones. Reemplaza al `ARQUITECTURA.md` pendiente |
| [CONSENTIMIENTO_LAUNCHER.md](CONSENTIMIENTO_LAUNCHER.md) | Elvis | **Borrador editable** (08/11) del consentimiento de los voluntarios de la prueba de campo (decisión C). Faltan las fechas, el plazo de borrado y cómo se recupera el PIN, y validarlo con el profesor |
| [paper/articulo.md](../paper/articulo.md) | Todos | **Borrador editable** (08/11): introducción, trabajos relacionados y métodos; resultados pendientes de los datos congelados |

Las buenas prácticas están en [PLAN §18](PLAN.md#18-buenas-prácticas), [ramas y flujo de trabajo](../README.md#ramas-y-flujo-de-trabajo), [supabase/README.md](../supabase/README.md) y [contracts/README.md](../contracts/README.md). El catálogo de eventos está en [PLAN §8.3](PLAN.md#83-catálogo-de-eventos-cloudevents-10-prefijo-peunicontextapp) y los schemas en [contracts/](../contracts/).

Para desarrollo se usa [contextapp dev](https://supabase.com/dashboard/project/lkuetwpkobgjukeekkyq). Elvis revisa y aplica las migraciones primero allí y después en `contextapp`, el proyecto de recolección.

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
