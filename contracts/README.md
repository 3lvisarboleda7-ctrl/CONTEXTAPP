# contracts/ — fuente única de los eventos

**Dueño:** compartido. Todo cambio aquí necesita la aprobación de al menos otro integrante en el pull request ([PLAN §6.4](../docs/PLAN.md#64-reglas-de-versionado-de-contratos)).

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

## Convenciones de nombres

| Qué | Formato | Ejemplo |
|---|---|---|
| `type` del evento | `pe.uni.contextapp.<entidad>.<hecho>.v<N>` | `pe.uni.contextapp.contexto.actualizado.v1` |
| Schema del contenido | `eventos/<entidad>.<hecho>.v<N>.json` | `eventos/contexto.actualizado.v1.json` |
| Routing key en RabbitMQ | `<entidad>.<hecho>` | `contexto.actualizado` |
| Ejemplo válido | `ejemplos/validos/<entidad>.<hecho>.v<N>.<caso>.json` | `contexto.actualizado.v1.en_zona.json` |
| Ejemplo inválido | `ejemplos/invalidos/<entidad>.<hecho>.v<N>.<motivo>.json` | `contexto.actualizado.v1.con_coordenadas.json` |

Los ejemplos son **sobres completos** (no solo `data`), para que cada prueba valide las dos capas.

## Schemas de la v1 (hito de la semana 1)

| Schema | Productor | Responsable de redactarlo | Estado |
|---|---|---|---|
| `contexto.actualizado.v1` | App | Steven | Pendiente. Los campos `zonaId`, `velocidad` y `actividad` exigen consentimiento en `fn_publicar_evento` (ver [supabase/README.md](../supabase/README.md#cómo-la-usa-la-app)) |
| `uso.registrado.v1` | App | Steven | Pendiente |
| `contexto.preparado.v1` | contexto | Juan | Pendiente. Define el formato de la franja que usa `politica.ajustada.v1` |
| `categoria.predicha.v1` | prediccion | Juan | Pendiente |
| `recomendacion.disponible.v1` | recomendaciones | Elvis | Listo |
| `recomendacion.mostrada.v1` | App | Steven | Pendiente. Cita el `recomendacionId` de `recomendacion.disponible.v1` |
| `recomendacion.aceptada.v1` | App | Steven | Pendiente. Ídem |
| `recomendacion.descartada.v1` | App | Steven | Pendiente. Ídem |
| `recomendacion.expirada.v1` | recomendaciones | Elvis | Listo |
| `politica.ajustada.v1` | recomendaciones | Elvis | Listo |
| `modelo.actualizado.v1` | pipeline ML | Juan | Pendiente |
| `consentimiento.cambiado.v1` | Supabase | Elvis | Listo |
| `historial.eliminado.v1` | Supabase | Elvis | Listo |

Las categorías (`educacion`, `productividad`, `comunicacion`, `entretenimiento`) y los tipos de consentimiento (`uso_apps`, `ubicacion`, `movimiento`) son los mismos que los dominios de `supabase/`. Cada schema los repite en su `enum` para no depender de referencias entre archivos.

## Reglas de versionado

- Campo opcional nuevo: se mantiene la versión.
- Cambio incompatible: nuevo `type` con sufijo `.v2`; ambos conviven hasta migrar a todos los consumidores.
- Cada cambio se anota en [CHANGELOG.md](CHANGELOG.md).
