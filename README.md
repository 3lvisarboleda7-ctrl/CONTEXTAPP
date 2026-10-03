# ContextApp

Asistente de recomendaciones digitales basado en ubicación y hábitos de uso.
Curso *Desarrollo Adaptativo e Integración con Software* — Universidad Nacional de Ingeniería, FIIS.

Predice qué categoría de aplicación (educación, productividad, comunicación o entretenimiento) usará el estudiante en los próximos 15 minutos y le muestra hasta tres accesos pertinentes. Aprende de la retroalimentación del usuario. El plan completo está en [docs/PLAN.md](docs/PLAN.md).

**Equipo:** Elvis Arboleda · Steven Cadillo · Juan Medina

## Arquitectura

```
Celular (Flutter + Kotlin) ──RPC──▶ Supabase (fuente de verdad, outbox)
                                        │ LISTEN/NOTIFY
                                        ▼
                     PC del equipo: relay ──▶ RabbitMQ ──▶ contexto → prediccion → recomendaciones
                                        │                  └──▶ historial ──▶ Postgres ──▶ Grafana
                                        ▼
Celular ◀──Realtime── Supabase (recomendaciones)
```

Pipeline del curso: **CONTEXTO → PROCESAMIENTO → DECISIÓN → ADAPTACIÓN**, cada etapa conectada por eventos CloudEvents. Detalle en [PLAN §5](docs/PLAN.md#5-arquitectura-integrada).

## Estructura del repositorio

| Carpeta | Contenido | Dueño |
|---|---|---|
| [contracts/](contracts/) | JSON Schema de los eventos: la fuente única | Compartido |
| [mobile/](mobile/) | App Flutter y captura nativa en Kotlin | Steven |
| [backend/](backend/) | Workspace de uv: `comun`, `features`, `relay`, `contexto`, `prediccion`, `recomendaciones`, `historial` | Elvis y Juan |
| [ml/](ml/) | Extracción, etiquetado, entrenamiento y evaluación | Juan |
| [supabase/](supabase/) | Migraciones, RLS y pruebas SQL con `ROLLBACK` | Elvis |
| [infra/](infra/) | Docker Compose, RabbitMQ, Postgres de servicios, Prometheus y Grafana | Elvis |
| [docs/](docs/) | Plan, ADRs, privacidad y protocolo de recolección | Todos |
| [.github/](.github/) | CI/CD y plantilla de pull request | Elvis |

Cada carpeta tiene su propio README.

## Requisitos (Windows)

| Herramienta | Para qué |
|---|---|
| Flutter SDK (estable) | App móvil |
| JDK 17 + Android SDK *command-line tools* | Compilar el APK (no hace falta el IDE Android Studio) |
| Docker Desktop con WSL2 | RabbitMQ, Postgres, Prometheus y Grafana |
| [uv](https://docs.astral.sh/uv/) | Python del backend y de `ml/` (instala Python 3.12 solo) |
| Supabase CLI | Migraciones y pruebas SQL |
| Git | Control de versiones |

## Puesta en marcha

1. Abrir `contextapp.code-workspace` en VS Code e instalar las extensiones recomendadas.
2. Copiar `infra/.env.example` a `infra/.env` y completar los valores.
3. Ejecutar la tarea **Fase 1: levantar** (o `docker compose -f infra/docker-compose.fase1.yml up -d`).
4. Backend: `cd backend; uv sync`.
5. ML: `cd ml; uv sync`.
6. Móvil: `cd mobile; flutter pub get; flutter run`.

## Ramas

| Rama | Uso |
|---|---|
| `main` | Integración. Todo entra por pull request. |
| `recoleccion` | Desde la semana 2. Solo *merges* revisados; de aquí sale la APK que captura el dataset. |
| `<nombre>/<tema>` | Trabajo diario (p. ej. `steven/captura-uso`). |

## Secretos de GitHub Actions

Nombres propuestos; si los workflows heredados usan otros, mandan los del workflow.

| Secreto | Lo usa | Para qué |
|---|---|---|
| `SUPABASE_URL` | `apk.yml` | URL del proyecto, inyectada con `--dart-define` |
| `SUPABASE_ANON_KEY` | `apk.yml` | Clave pública de la app |
| `SUPABASE_SERVICE_ROLE_KEY` | `apk.yml` | Publicar la nueva versión en `app_config` |
| `SUPABASE_DB_URL` | `supabase-sql.yml` | Ejecutar las pruebas SQL |
| `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD` | `apk.yml` | Firma fija de las APK |

La `service_role` solo existe en los secretos del CI y en `infra/.env` de la PC.

## Licencia

[MIT](LICENSE)
