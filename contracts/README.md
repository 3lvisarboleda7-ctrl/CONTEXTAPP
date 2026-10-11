# contracts/ — fuente única de los eventos

**Dueño:** compartido. Un cambio aquí rompe la app y el backend a la vez, así que lleva su línea en [CHANGELOG.md](CHANGELOG.md) y se avisa al grupo antes de integrarlo ([PLAN §18](../docs/PLAN.md#18-buenas-prácticas)). No espera aprobación de nadie.

La app (Dart) y el backend (Python) validan contra estos JSON Schema. Ningún productor ni consumidor se implementa sin su schema y sus ejemplos.

## Estructura

```
contracts/
├── sobre.schema.json        # CloudEvents 1.0 + correlationid + origen + recibidoen
├── eventos/                 # un schema por type, solo el contenido de "data"
├── ejemplos/
│   ├── validos/             # fixtures que ambos lados usan en sus pruebas
│   └── invalidos/           # casos que DEBEN ser rechazados
└── CHANGELOG.md
```

**El sobre se conserva de la v1 sin cambios estructurales** ([ADR 0002](../docs/adr/0002-cloudevents.md)): mismos campos, misma idempotencia por `id`, mismo `correlationid`. Lo único que cambia es el vocabulario de `origen`, que pasa de `real | manual | simulado` a `real | simulacro | prueba`, porque en la v2 un simulacro es un **dato de evaluación de primera clase** (los eventos de escenario A y B son la prueba que valida el sistema), no algo que se excluya del análisis.

## Convenciones de nombres

| Qué | Formato | Ejemplo |
|---|---|---|
| `type` del evento | `pe.uni.contextapp.<entidad>.<hecho>.v<N>` | `pe.uni.contextapp.uso.registrado.v1` |
| Schema del contenido | `eventos/<entidad>.<hecho>.v<N>.json` | `eventos/uso.registrado.v1.json` |
| Routing key en RabbitMQ | `<entidad>.<hecho>` | `uso.registrado` |
| Ejemplo válido | `ejemplos/validos/<entidad>.<hecho>.v<N>.<caso>.json` | `uso.registrado.v1.app_critica.json` |
| Ejemplo inválido | `ejemplos/invalidos/<entidad>.<hecho>.v<N>.<motivo>.json` | `uso.registrado.v1.con_paquete_fuera_del_catalogo.json` |

Los ejemplos son **sobres completos** (no solo `data`), para que cada prueba valide las dos capas.

## Schemas de la v2 ([PLAN §8.3](../docs/PLAN.md#83-catálogo-de-eventos-cloudevents-10-prefijo-peunicontextapp))

| Schema | Productor | Responsable | Estado |
|---|---|---|---|
| `sesion.iniciada.v1` / `sesion.terminada.v1` | App | Steven | Pendiente |
| `uso.registrado.v1` | App | Steven | Pendiente |
| `ubicacion.muestreada.v1` | App | Steven | Pendiente |
| `movimiento.cambiado.v1` | App | Steven | Pendiente |
| `simulacro.iniciado.v1` / `.terminado.v1` | App | Steven | Pendiente |
| `consentimiento.cambiado.v1` | Supabase | Elvis | **Rescatado** del PR `arbol1/contratos-v1` |
| `participante.retirado.v1` | Supabase | Elvis | Pendiente |
| `calidad.alerta.v1` | calidad | Elvis | Pendiente |
| `modelo.publicado.v1` | registro | Elvis + Juan | Pendiente |
| `riesgo.evaluado.v1` | Launcher | Steven + Elvis | Pendiente |
| `riesgo.confirmado.v1` | Launcher | Steven + Elvis | Pendiente |

### Reglas propias de la v2

- **Ningún campo lleva la identidad de la app en claro si no está en el catálogo público.** Fuera del catálogo va un *hash* con sal por participante ([PLAN §7.2](../docs/PLAN.md#72-qué-se-envía-al-servidor-minimización)).
- Los nombres de los campos que exigen consentimiento (`latitud`, `longitud`, `actividad`…) tienen que coincidir **exactamente** con las filas de `campos_con_consentimiento` en Supabase: `fn_publicar_evento` los busca por nombre y rechaza el evento si falta ese consentimiento. Si el schema cambia un nombre, hay que cambiar la tabla con una migración.
- `riesgo.evaluado.v1` lleva la **versión del modelo** que produjo el puntaje. Sin ella, un resultado no se puede reproducir.

## Reglas de versionado

- Campo opcional nuevo: se mantiene la versión.
- Cambio incompatible: nuevo `type` con sufijo `.v2`; ambos conviven hasta migrar a todos los consumidores.
- Cada cambio se anota en [CHANGELOG.md](CHANGELOG.md).
