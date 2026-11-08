# ContextApp

Modelo predictivo de seguridad móvil basado en el patrón de uso del dueño: **ubicación, tiempo y aplicación**.
Curso *Desarrollo Adaptativo e Integración con Software* — Universidad Nacional de Ingeniería, FIIS.

Cuando el delincuente obliga a la víctima a desbloquear el celular, el bloqueo de pantalla de Android ya no protege nada: es binario. ContextApp aprende cuándo, dónde y cómo usa cada persona su teléfono, y cuando el uso no se parece al del dueño pide un PIN u oculta las apps críticas. El núcleo del proyecto es **el modelo**; la APK es el instrumento que recolecta los datos. El plan completo está en [docs/PLAN.md](docs/PLAN.md).

**Equipo:** Elvis Arboleda · Steven Cadillo · Juan Medina

> **Versión 2 (11/10/2026).** Hasta el 06/10/2026 el proyecto era un recomendador de apps por categoría. Tras la revisión del profesor pasó a ser un modelo de seguridad. Qué cambió y qué se conservó: [PLAN §1](docs/PLAN.md#1-qué-cambió-respecto-a-la-v1) y [PLAN §17](docs/PLAN.md#17-estructura-del-repositorio).

## Arquitectura

![Arquitectura de ContextApp](docs/arquitectura/diagrama.png)

```
Celular (Flutter + Kotlin) ──RPC──▶ Supabase (fuente de verdad, outbox)
                                        │ LISTEN/NOTIFY + barrido del outbox
                                        ▼
    PC del equipo: relay ──▶ RabbitMQ ──▶ ingesta · calidad · paradas
                                        │             └──▶ Postgres ──▶ Grafana
                                        ▼
                      ml/ (entrenamiento por lotes) ──▶ registro de modelos
                                        │
                                        ▼
Celular ◀── ONNX + umbrales ── Supabase Storage        (launcher: PIN u ocultar)
```

Pipeline del curso: **CONTEXTO → PROCESAMIENTO → DECISIÓN → ADAPTACIÓN**. La captura y la ingesta van por eventos CloudEvents; el entrenamiento es por lotes, porque el modelo necesita reproducibilidad y no tiempo real; **la inferencia corre en el celular**. Detalle en [PLAN §8](docs/PLAN.md#8-arquitectura).

## Estructura del repositorio

| Carpeta | Contenido | Dueño |
|---|---|---|
| [contracts/](contracts/) | JSON Schema de los eventos: la fuente única | Compartido |
| [mobile/](mobile/) | App recolectora Flutter, captura nativa en Kotlin y launcher con ONNX | Steven |
| [backend/](backend/) | Workspace de uv: `comun`, `relay`, `ingesta`, `calidad`, `paradas`, `registro_modelos`, `adaptacion` | Elvis y Juan |
| [ml/](ml/) | Limpieza, paradas, variables, los 6 algoritmos, evaluación y exportación a ONNX | Juan |
| [supabase/](supabase/) | Migraciones, RLS y pruebas SQL con `ROLLBACK` | Elvis |
| [infra/](infra/) | Docker Compose, RabbitMQ, Postgres de servicios, Prometheus y Grafana | Elvis |
| [paper/](paper/) | Borrador del artículo científico | Todos |
| [docs/](docs/) | Plan, ADRs, consentimiento, privacidad y protocolos | Todos |
| [.github/](.github/) | CI/CD y plantilla de pull request | Elvis |

Cada carpeta tiene su propio README. Las hojas de ruta semana a semana están en el de cada dueño: [Steven en mobile/README.md](mobile/README.md#hoja-de-ruta-steven) y [Juan en ml/README.md](ml/README.md#hoja-de-ruta-juan). Lo que hay que tener listo para el martes 13/10, tarea por tarea y por persona, está en [PLAN §14.1](docs/PLAN.md#141-orden-de-ejecución-domingo-11-y-lunes-12).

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
| `<nombre>/<tema>` | Trabajo diario, una rama por tema (p. ej. `steven/captura-uso`, `juan/paradas`) | Commits de su autor | Nada: en el PR, el CI analiza y prueba |
| `main` | Integración | Siempre por *pull request*, aunque lo integre su propio autor | Si el cambio toca `mobile/` o `contracts/`: se publica la APK **dev** y "ContextApp Dev" muestra "Actualizar" en los celulares |
| `recoleccion` | La app que captura el dataset (desde el 13/10) | Solo por *pull request* desde `main` (o un arreglo urgente) | Si el cambio toca `mobile/` o `contracts/`: se publica la APK **recoleccion** y "ContextApp" muestra "Actualizar" en los celulares de **todos los participantes** |
| `fix/<tema>` | Arreglo urgente de la app de recolección | Sale de `recoleccion` | Nada: en el PR, el CI analiza y prueba |

**Con 20+ participantes, `recoleccion` deja de ser una rama del equipo y pasa a ser producción.** Cada merge actualiza el celular de gente que no está en el proyecto, y un error ahí no se nota hasta que falta un día de datos. Por eso el manifiesto se congela el 13/10 ([PLAN §11.2](docs/PLAN.md#112-permisos-congelados-antes-de-reclutar)) y `permisos.yml` falla si alguien cambia un permiso: un permiso nuevo invalidaría el consentimiento que ya firmaron.

El merge de un *pull request* **es un push** a la rama de destino, así que dispara el workflow igual que un push directo. Aquí están `main` y `recoleccion` en la lista ([.github/workflows/README.md](.github/workflows/README.md)). Para ahorrar minutos de Actions, la APK solo se compila si el cambio toca `mobile/`, `contracts/` o el propio `apk.yml`: un *pull request* que solo cambia `backend/` no publica APK, y eso es lo esperado.

```mermaid
gitGraph
  commit id: "inicio"
  branch steven/captura-uso
  commit id: "captura"
  checkout main
  merge steven/captura-uso id: "PR 1: APK dev"
  branch recoleccion
  checkout main
  branch juan/paradas
  commit id: "paradas"
  checkout main
  merge juan/paradas id: "PR 2: APK dev"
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
4. Abrir el *pull request* hacia `main`. CODEOWNERS le pide la revisión al dueño de la carpeta, pero **es un aviso, no un requisito**: nadie queda esperando una aprobación. El CI corre `flutter analyze` y `flutter test` si se tocó `mobile/` o `contracts/`, y las pruebas SQL si se tocó `supabase/`.
5. Con el CI en verde → **Squash and merge** → borrar la rama. Si hay alguien disponible que conozca esa carpeta, mejor que la mire antes; si no, se integra igual.
6. Para probar una APK **antes** del merge: *Actions → APK → Run workflow* y elegir la rama. Publica `<rama>-latest` para instalarla a mano, sin avisar a la app.

### Pasar a recolección

**Crear la rama (una sola vez, antes de la instalación del 27/10):** Elvis la crea desde `main` cuando la app recolectora de Steven ya esté en `main` y probada en ContextApp Dev: `git switch main`, `git pull` y `git push origin main:recoleccion`. Es el único push directo a `recoleccion`. Si después no aparece una ejecución de APK en `recoleccion`, lanzarla a mano (*Actions → APK → Run workflow*, rama `recoleccion`): publica `recoleccion-latest`, la versión que se instala desde el QR en clase.

1. Cuando `main` lleva unos días funcionando bien en ContextApp Dev: *pull request* de `main` → `recoleccion`, titulado "Versión AAAA-MM-DD".
2. Se integra con **Create a merge commit**, no con *squash*. Así las dos ramas comparten historial y el siguiente *pull request* no repite cambios ya pasados. Se elige en la flechita ▾ del botón de merge: GitHub recuerda el último método usado, y en `main` siempre es *squash*.
3. Durante la recolección (27/10 – 15/12), **no se publica una versión nueva sin avisar antes al grupo de participantes**: una actualización que no se instala deja al participante con la versión vieja, y una que falla le corta los datos.

**Arreglo urgente en recolección:** rama `fix/<tema>` desde `recoleccion` → *pull request* a `recoleccion` → después un *pull request* de `recoleccion` → `main`, para que `main` no pierda el arreglo. Ese último también va con **Create a merge commit**: con *squash*, el siguiente *pull request* de `main` → `recoleccion` vuelve a mostrar el arreglo como cambio nuevo y puede dar conflictos.

**En el PR de `recoleccion` → `main`, nunca pulsar *Delete branch*.** Ese botón borra la rama de origen, que ahí es `recoleccion`: pasó el 07/11. Por lo mismo, **no activar** *Automatically delete head branches* en *Settings*. Si aun así se borra, `vigilar-recoleccion.yml` busca el commit que tenía e intenta recrearla sin publicar ninguna APK. Como GitHub casi nunca se lo permite (sus workflows difieren de los de `main`), abre una issue **urgente** con ese commit y los comandos para restaurarla a mano.

### Reglas

- Nadie hace push directo a `main` ni a `recoleccion`.
- Nunca se borra `recoleccion`, tampoco con *Delete branch* al cerrar un PR.
- Una rama por tema, no por persona. Si una rama pasa de una semana, dividirla.
- Antes de pedir revisión, traer lo último de `main` a la rama (`git pull origin main`) y resolver los conflictos ahí.
- No se hace merge con el CI en rojo.
- Los cambios en `contracts/` llevan una línea en `contracts/CHANGELOG.md` y se avisan al grupo, porque rompen a los dos lados a la vez.
- **Los datos de los participantes nunca entran a git.** Ni parquet, ni exportaciones, ni capturas con coordenadas. Van en `ml/datos/`, que git ignora.

GitHub solo **obliga** a cumplir estas reglas (protección de ramas) en repos privados con GitHub Pro. Es gratis para estudiantes con el [GitHub Student Developer Pack](https://education.github.com/pack) y el correo de la UNI. Con Pro: *Settings → Rules → Rulesets* para `main` y `recoleccion`, con *pull request* obligatorio pero **0 aprobaciones requeridas**, y sin *force push* ni borrado. Exigir una aprobación bloquearía el repo: GitHub no deja que el autor apruebe su propio *pull request*, y hoy el repo lo trabaja una sola persona. No marcar los checks del CI como obligatorios: solo corren cuando el cambio toca su carpeta, y un check que no corre deja el *pull request* bloqueado. Sin Pro, las reglas quedan como acuerdo del equipo.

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
