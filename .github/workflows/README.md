# Workflows de CI/CD

**Dueño:** Elvis. GitHub Actions solo ejecuta los `.yml` de esta carpeta; este README es solo referencia.

| Workflow | Origen | Qué hace |
|---|---|---|
| `apk.yml` | Heredado (adaptar a flavors) | `flutter analyze` + `flutter test` → APK por rama y flavor → release → aviso en `app_config` |
| `backend.yml` | Nuevo | `ruff` + `pytest` + integración con RabbitMQ y Postgres reales (service containers) |
| `contratos.yml` | Nuevo | Valida los ejemplos de `contracts/ejemplos/` contra los JSON Schema, en Dart y en Python |
| `supabase-sql.yml` | Heredado | Ejecuta `supabase/tests/` con `ROLLBACK` |
| `supabase-keepalive.yml` | Heredado | Evita que el proyecto gratuito de Supabase se pause |

Los heredados se copian del proyecto anterior en la semana 1.
