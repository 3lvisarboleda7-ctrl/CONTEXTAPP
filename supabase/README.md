# supabase/ — la autoridad del sistema

**Dueño:** Elvis. Regla: **el celular nunca es autoridad** sobre nada que afecte el modelo, la privacidad o la identidad ([PLAN §7](../docs/PLAN.md#7-supabase-la-autoridad-del-sistema)).

```
supabase/
├── migrations/      # 0001…0009, en orden
└── tests/           # 01…05_*.sql + ejecutar.sh (heredado: cada suite corre dentro de ROLLBACK)
```

`config.toml` se genera con `supabase init` y se enlaza al proyecto remoto con `supabase link --project-ref <ref>`.

## Migraciones planificadas

| Archivo | Contenido |
|---|---|
| `0001_perfiles.sql` | `perfiles`, `consentimientos` granulares con versión, fecha y `revocado_en` |
| `0002_zonas.sql` | `zonas` sin coordenadas |
| `0003_catalogo_apps.sql` | `catalogo_apps`, `preferencias_app` |
| `0004_recursos.sql` | `recursos_usuario` |
| `0005_outbox.sql` | `eventos_entrada` (PK = `id` del evento) y `fn_publicar_evento` |
| `0006_recomendaciones.sql` | `recomendaciones` con Realtime filtrado por RLS; solo escribe el relay |
| `0007_politica.sql` | `politica_usuario` |
| `0008_privacidad.sql` | `fn_eliminar_historial`, `fn_exportar_datos` |
| `0009_actualizaciones.sql` | `app_config` (heredado) |

### Notas para `0005_outbox.sql`

- Guardar `recibido_en timestamptz default now()` (reloj del servidor) además del `time` del celular: sirve para descartar contextos viejos y medir latencia sin depender del reloj del teléfono.
- Columna `publicado_en` nula hasta que el relay confirme la publicación en RabbitMQ. `NOTIFY` solo **despierta** al relay: si la PC estaba apagada, las notificaciones se pierden, así que al arrancar (y periódicamente) el relay debe leer las filas con `publicado_en IS NULL`.

## Suite de seguridad (`tests/05_seguridad.sql`)

Debe fallar si la clave pública puede escribir en `recomendaciones`, `politica_usuario` o `catalogo_apps`; si un usuario puede publicar eventos a nombre de otro; o si se acepta un evento cuyo consentimiento fue revocado.
