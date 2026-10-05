# ContextApp

Asistente de recomendaciones digitales basado en ubicación y hábitos de uso.
Curso *Desarrollo Adaptativo e Integración con Software* — Universidad Nacional de Ingeniería, FIIS.

Predice qué categoría de aplicación (educación, productividad, comunicación o entretenimiento) usará el estudiante en los próximos 15 minutos y le muestra hasta tres accesos pertinentes. Aprende de la retroalimentación del usuario. El plan completo está en [docs/PLAN.md](docs/PLAN.md).

**Equipo:** Elvis Arboleda · Steven Cadillo · Juan Medina

## Arquitectura

```
Celular (Flutter + Kotlin) ──RPC──▶ Supabase (fuente de verdad, outbox)
                                        │ LISTEN/NOTIFY + barrido del outbox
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

Cada carpeta tiene su propio README. Las hojas de ruta semana a semana están en el de cada dueño: [Steven en mobile/README.md](mobile/README.md#hoja-de-ruta-steven) y [Juan en ml/README.md](ml/README.md#hoja-de-ruta-juan), que también cubre sus servicios de `backend/`. Las actividades de todos, como las entrevistas de la semana 1, están en [PLAN §15](docs/PLAN.md#15-cronograma).

## Requisitos (Windows)

| Herramienta | Para qué |
|---|---|
| Flutter SDK (estable) | App móvil |
| JDK 17 + Android SDK *command-line tools* | Compilar el APK (no hace falta el IDE Android Studio) |
| Docker Desktop con WSL2 | RabbitMQ, Postgres, Prometheus y Grafana |
| [uv](https://docs.astral.sh/uv/) | Python del backend y de `ml/` (instala Python 3.12 solo). `winget install --id astral-sh.uv -e` |
| Supabase CLI | Migraciones y pruebas SQL. No está en winget: ver [supabase/README.md](supabase/README.md#4-supabase-cli-solo-para-sql) |
| Git | Control de versiones |

## Puesta en marcha

1. Abrir `contextapp.code-workspace` en VS Code e instalar las extensiones recomendadas.
2. Supabase: pedir a Elvis la invitación a la organización y seguir [Acceso para el equipo](supabase/README.md#acceso-para-el-equipo). Cada uno entra con su propia cuenta; ninguna clave secreta se comparte.
3. Solo en la PC del equipo: copiar `infra/.env.example` a `infra/.env` y completar los valores.
4. Ejecutar la tarea **Fase 1: levantar** (o `docker compose -f infra/docker-compose.fase1.yml up -d`).
5. Backend: `cd backend; uv sync`.
6. ML: `cd ml; uv sync`.
7. Móvil: `cd mobile; flutter pub get; flutter run --flavor dev -t lib/main_dev.dart` (o la tarea **Flutter: run dev**).

## Ramas y flujo de trabajo

| Rama | Para qué | Cómo entra el código | Qué pasa con cada merge |
|---|---|---|---|
| `<nombre>/<tema>` | Trabajo diario, una rama por tema (p. ej. `steven/captura-uso`, `juan/etiquetado`) | Commits de su autor | Nada: en el PR, el CI analiza y prueba |
| `main` | Integración | Solo por *pull request* aprobado | Si el cambio toca `mobile/` o `contracts/`: se publica la APK **dev** y "ContextApp Dev" muestra "Actualizar" en los celulares |
| `recoleccion` | La app que captura el dataset (desde la semana 2) | Solo por *pull request* desde `main` (o un arreglo urgente) | Si el cambio toca `mobile/` o `contracts/`: se publica la APK **recoleccion** y "ContextApp" muestra "Actualizar" en los tres celulares |
| `fix/<tema>` | Arreglo urgente de la app de recolección | Sale de `recoleccion` | Nada: en el PR, el CI analiza y prueba |

El merge de un *pull request* **es un push** a la rama de destino, así que dispara el workflow igual que un push directo. En el proyecto anterior `apk.yml` solo escuchaba `steven1.1` y `arbol5-modelo-ofertas`: un merge a `main` no generaba APK porque `main` no estaba en la lista. Aquí sí están `main` y `recoleccion` ([.github/workflows/README.md](.github/workflows/README.md)). Para ahorrar minutos de Actions, la APK solo se compila si el cambio toca `mobile/`, `contracts/` o el propio `apk.yml`: un *pull request* que solo cambia `backend/` no publica APK, y eso es lo esperado.

```mermaid
gitGraph
  commit id: "inicio"
  branch steven/captura-uso
  commit id: "captura"
  checkout main
  merge steven/captura-uso id: "PR 1: APK dev"
  branch recoleccion
  checkout main
  branch juan/etiquetado
  commit id: "etiquetado"
  checkout main
  merge juan/etiquetado id: "PR 2: APK dev"
  checkout recoleccion
  merge main id: "PR 3: APK recolección"
  branch fix/permiso-uso
  commit id: "arreglo"
  checkout recoleccion
  merge fix/permiso-uso id: "PR 4: APK recolección"
  checkout main
  merge recoleccion id: "PR 5: el arreglo vuelve a main"
```

### El día a día

1. Partir de `main` actualizado: `git switch main` y `git pull`.
2. Crear la rama del tema: `git switch -c steven/captura-uso`.
3. Commits pequeños y `git push -u origin steven/captura-uso`.
4. Abrir el *pull request* hacia `main`. CODEOWNERS pide la revisión al dueño de la carpeta. El CI corre `flutter analyze` y `flutter test` si se tocó `mobile/` o `contracts/`, y las pruebas SQL si se tocó `supabase/`.
5. Otro integrante aprueba → **Squash and merge** → borrar la rama.
6. Para probar una APK **antes** del merge: *Actions → APK → Run workflow* y elegir la rama. Publica `<rama>-latest` para instalarla a mano, sin avisar a la app.

### Pasar a recolección (desde la semana 2)

**Crear la rama (una sola vez):** Elvis la crea desde `main` cuando la app recolectora de Steven ya esté en `main` y probada en ContextApp Dev: `git switch main`, `git pull` y `git push origin main:recoleccion`. Es el único push directo a `recoleccion`. Si después no aparece una ejecución de APK en `recoleccion`, lanzarla a mano (*Actions → APK → Run workflow*, rama `recoleccion`): publica `recoleccion-latest`, la primera versión que se instala en los tres celulares.

1. Cuando `main` lleva unos días funcionando bien en ContextApp Dev: *pull request* de `main` → `recoleccion`, titulado "Versión AAAA-MM-DD".
2. Lo aprueba al menos otro integrante y se integra con **Create a merge commit**, no con *squash*. Así las dos ramas comparten historial y el siguiente *pull request* no repite cambios ya pasados. Se elige en la flechita ▾ del botón de merge: GitHub recuerda el último método usado, y en `main` siempre es *squash*.
3. Cada merge actualiza la app de los tres celulares. Hacerlo cuando los tres puedan actualizar ese día.

**Arreglo urgente en recolección:** rama `fix/<tema>` desde `recoleccion` → *pull request* a `recoleccion` → después un *pull request* de `recoleccion` → `main`, para que `main` no pierda el arreglo. Ese último también va con **Create a merge commit**: con *squash*, el siguiente *pull request* de `main` → `recoleccion` vuelve a mostrar el arreglo como cambio nuevo y puede dar conflictos.

### Reglas

- Nadie hace push directo a `main` ni a `recoleccion`.
- Una rama por tema, no por persona. Las ramas largas (`steven1`, `arbol1`…`arbol5` en el proyecto anterior) acumulan conflictos. Si una rama pasa de una semana, dividirla.
- Antes de pedir revisión, traer lo último de `main` a la rama (`git pull origin main`) y resolver los conflictos ahí.
- No se hace merge con el CI en rojo.
- Los cambios en `contracts/` necesitan la aprobación de otro integrante y una línea en `contracts/CHANGELOG.md`.

GitHub solo **obliga** a cumplir estas reglas (protección de ramas) en repos privados con GitHub Pro. Es gratis para estudiantes con el [GitHub Student Developer Pack](https://education.github.com/pack) y el correo de la UNI. Con Pro: *Settings → Rules → Rulesets* para `main` y `recoleccion`, con *pull request* obligatorio (1 aprobación) y sin *force push* ni borrado. No marcar los checks del CI como obligatorios: solo corren cuando el cambio toca su carpeta, y un check que no corre deja el *pull request* bloqueado. Sin Pro, las reglas quedan como acuerdo del equipo.

## Secretos de GitHub Actions

Se cargan en *Settings → Secrets and variables → Actions*. Cómo obtener cada uno: [.github/workflows/README.md](.github/workflows/README.md#secretos).

| Secreto | Proyecto | Lo usa | Para qué |
|---|---|---|---|
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | `contextapp` (real) | `apk.yml`, rama `recoleccion` | URL y clave pública que se compilan en la APK de recolección |
| `SUPABASE_URL_DEV`, `SUPABASE_PUBLISHABLE_KEY_DEV` | `contextapp-dev` | `apk.yml`, rama `main` | Lo mismo para la APK dev |
| `SUPABASE_SERVICE_ROLE_KEY` | `contextapp` (real) | `apk.yml` | Avisar la versión nueva en `app_config` |
| `SUPABASE_SERVICE_ROLE_KEY_DEV` | `contextapp-dev` | `apk.yml` | Lo mismo en dev |
| `SUPABASE_DB_URL` | `contextapp` (real) | `supabase-keepalive.yml` | Consulta diaria para que el proyecto no se pause (URI del Session pooler) |
| `SUPABASE_DB_URL_DEV` | `contextapp-dev` | `supabase-keepalive.yml` | Lo mismo en dev |
| `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD` | — | `apk.yml` | Firma fija de las APK |

Las claves secretas y la contraseña de la base solo existen en estos secretos y en `infra/.env` de la PC del equipo.

## Licencia

[MIT](LICENSE)
