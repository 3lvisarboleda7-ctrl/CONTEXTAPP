# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Qué es ContextApp

Modelo predictivo de seguridad móvil: detecta si el uso del celular (ubicación, tiempo, aplicación) es del dueño o de otra persona, y pide PIN u oculta apps críticas en un launcher. **El modelo es el núcleo; la APK es el instrumento de recolección.** Proyecto académico (UNI, FIIS), equipo de 3: Elvis (backend/infra/supabase), Steven (mobile), Juan (ml).

Versión 2 desde el 2026-10-11 (giro de "recomendador de apps" a "seguridad"); plan 2.3 desde el 06/11 (capacidad para 80 participantes con el histórico en la PC, 30 días por participante desde su primer envío, instalación hasta el 16/11, tope 15/12). El plan completo, con cronograma semana a semana, está en `docs/PLAN.md` (21 secciones) — léelo antes de tocar algo que no esté resumido aquí. Cada carpeta tiene su propio README con detalle y hoja de ruta de su dueño; este archivo es el resumen de alto nivel para no tener que releerlos todos.

## Arquitectura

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

**Dónde vive cada dato (plan 2.2, §8.5):** `usos`, `sesiones`, `movimiento` y una copia de cada sobre van al esquema `ingesta` del Postgres de la PC; en Supabase quedan identidad, consentimientos, `ubicaciones`, `simulacros`, modelos y un outbox de 3 días (la ingesta barre lo publicado que ya tiene copia en la PC). La PC tiene la única copia del histórico: respaldo diario con `infra/respaldos/respaldar.sh`.

Pipeline del curso: **CONTEXTO → PROCESAMIENTO → DECISIÓN → ADAPTACIÓN**. Captura e ingesta van por eventos CloudEvents (contrato único en `contracts/`); el entrenamiento es por lotes; **la inferencia corre en el celular** (ONNX Runtime), nunca en el servidor.

Reglas de fondo que explican casi todas las decisiones del repo:
- **El celular nunca es autoridad** sobre nada que afecte el modelo, la privacidad o la identidad (Supabase lo es).
- **Ninguna variable del modelo usa la identidad de la app** (ni el paquete ni su hash): un impostor cruzado se delataría por tener apps distintas, y el modelo aprendería a reconocer *otro celular*, no *otra persona*.
- **Los datos de participantes nunca entran a git** (parquet, exportaciones, capturas con coordenadas). Van en `ml/datos/`, ignorado.
- `contracts/` es la fuente única: ningún productor/consumidor (Dart o Python) se implementa sin su schema.

## Estructura del repositorio

| Carpeta | Contenido | Dueño | Detalle |
|---|---|---|---|
| `contracts/` | JSON Schema de los 13 eventos (CloudEvents 1.0) | Compartido | `contracts/README.md` |
| `mobile/` | App Flutter + captura nativa Kotlin + launcher ONNX | Steven | `mobile/README.md` |
| `backend/` | Workspace uv: `comun`, `relay`, `ingesta`, `calidad`, `paradas`, `registro_modelos`, `adaptacion` | Elvis/Juan | `backend/README.md` |
| `ml/` | Limpieza, paradas, variables, 6 algoritmos, evaluación, exportación ONNX | Juan | `ml/README.md` |
| `supabase/` | Migraciones, RLS, pruebas SQL | Elvis | `supabase/README.md` |
| `infra/` | Docker Compose: RabbitMQ, Postgres, Prometheus, Grafana | Elvis | `infra/README.md` |
| `paper/` | Borrador del artículo científico | Todos | — |
| `docs/` | Plan, ADRs, consentimiento, privacidad | Todos | `docs/README.md` |

Cada módulo grande tiene su propio `CLAUDE.md` con comandos y gotchas específicos — se carga solo al trabajar ahí.

## Comandos más usados

```powershell
# Backend (Python, uv workspace)
cd backend; uv sync
uv run ruff check .
uv run pytest                              # unitarias; las de integración se saltean sin AMQP_URL/SUPABASE_DB_URL/SERVICIOS_DB_URL
bash backend/tests_integracion/levantar.sh # integración real — SIEMPRE antes de un push, pytest solo no basta

# ML (Python, uv)
cd ml; uv sync --locked
uv run python -m pytest tests
uv run --env-file ../infra/.env python -m contextapp_ml.extraccion   # dataset: Supabase + PC → ml/datos/

# Leer una base de Supabase sin psql (no está en el PATH); solo lectura
supabase db query --linked "select ..."                                  # dev (enlazado)
supabase db query --linked --project-ref yjzbktkovfjwdsxdmhst "select ..."  # real

# Mobile (Flutter)
cd mobile; flutter pub get
flutter run --flavor dev -t lib/main_dev.dart   # -t es obligatorio en Windows o falla el build
flutter test

# Contratos (valida los 13 JSON Schema + ejemplos)
uv run --with jsonschema --with rfc3339-validator contracts/validar.py

# Supabase (pruebas SQL, necesita Docker)
bash supabase/tests/ejecutar.sh

# Infra / Fase 1 (RabbitMQ, Postgres, Prometheus, Grafana)
# «Prender proyecto» / «apagar proyecto» = estos dos (día a día; detalle en infra/README.md)
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 prender   # Docker, start, vaciado, conteos, respaldo
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 apagar    # respaldo si hace falta y stop
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 estado    # chequeo sin cambiar nada
docker compose -f infra/docker-compose.fase1.yml up -d        # primera vez o tras cambiar .env
bash infra/grafana/dashboards/verificar.sh                     # paneles de Grafana sin SQL roto
bash infra/respaldos/respaldar.sh                              # respaldo del histórico de la PC
bash infra/reporte/generar.sh                                  # reporte en PDF (APA) + cuaderno Jupyter por participante, con fecha; con la Fase 1 prendida
bash paper/sustento/generar.sh                                 # sustento de las decisiones del modelo (APA) → docs/entrega/; sin datos, sin Fase 1
```

CI (`.github/workflows/`): `backend.yml`, `ml.yml`, `contratos.yml`, `permisos.yml` (congela el manifiesto Android), `supabase-sql.yml`, `supabase-keepalive.yml`, `infra.yml` (el aviso de sesiones caídas de `proyecto.ps1`), `reporte.yml` (ningún `.ipynb` con resultados; métricas y cuaderno del reporte con datos sintéticos), `apk.yml` (prueba los PR de app y contratos, y publica al integrar cambios publicables de app, contratos o del script de publicación).

## Gotchas transversales (ya costaron tiempo real)

- **Windows: `127.0.0.1`, nunca `localhost`.** `localhost` resuelve `::1` antes que `127.0.0.1`; Docker publica solo IPv4; psycopg async se cuelga **sin error ni timeout**. Todas las URL de `infra/.env` van con IP literal.
- **Windows: `asyncio.run()` rompe psycopg async** (usa `ProactorEventLoop`). Resuelto una sola vez en `backend/comun/contextapp_comun/bucle.py`; todo punto de entrada usa `bucle.ejecutar(main())`, nunca `asyncio.run()`.
- **Puertos de métricas:** 9110 lanzador, 9101 relay, 9102–9106 ingesta/calidad/paradas/registro/adaptación. **9100 NO se usa** (es Flutter DevTools + node_exporter). Mapa en `backend/comun/contextapp_comun/salud.py`.
- **`prometheus_client` agrega `_total` a todo `Counter`** — una consulta a `contextapp_eventos_procesados` no encuentra nada; la serie real es `contextapp_eventos_procesados_total`.
- **Supabase: cada migración debe dar sus propios `grant`** (incluido a `service_role`) y activar RLS. Nada nace con permisos, ni siquiera para `service_role`.
- **Coordenadas: 4 decimales se imponen en `numeric(6,4)`/`numeric(7,4)` de la migración, no en el JSON Schema** (`multipleOf: 0.0001` falla por punto flotante y rechaza coordenadas válidas).
- **Toda fecha/hora del backend lleva zona horaria y se convierte a `America/Lima` antes de contar días/ventanas.** `recibido_en` viene en UTC; en UTC el día de un limeño se corta a las 19:00. En SQL: `(now() at time zone 'America/Lima')::date`.
- **`ml/` y los datos de participantes nunca entran a git.** Con 20+ personas y coordenadas, un parquet subido por error es una brecha de datos (Ley 29733), no un descuido.
- **No usar el IMEI** (Android 10+ no lo deja leer; tampoco es anónimo) — identificador es UUID + código `P01…` (ver ADR 0005). Las coordenadas sí viajan al servidor, a propósito (ADR 0004) — ambas decisiones hay que poder defenderlas ante el profesor, está en `docs/PLAN.md §14.2`.
- **Nunca `git reset --hard` con trabajo sin commitear.** Ya costó perder 14 archivos escritos. Commitear antes de sincronizar con el remoto.
- **Ante cualquier falla de la PC (Docker, Postgres, colas, DLQ), mirar primero `infra/README.md` → «Fallas conocidas y qué hacer»**: síntoma, detección, contingencia y el registro de incidentes. Una falla nueva se agrega ahí.
- **Docker Desktop puede estar abierto sin responder.** `docker ps` se cuelga sin error: probar `docker info` con un tiempo límite antes de asumir que la Fase 1 corre. Sin ella, nada sale del outbox de Supabase.
- **_Healthy_ no significa que los datos lleguen.** El 03/11 la ingesta llevaba horas sin poder escribir y el contenedor seguía *healthy*. Para comprobar la cadena, seguir un evento real: `publicado_en` en el outbox → `ingesta.q` en 0 → `ingesta.eventos`, y comparar conteos.
- **Los logs de Docker están en UTC:** restar 5 h, y comparar con la hora del último reinicio antes de creer que un error es de ahora.
- **El `delivery-limit: 5` no frena los reintentos:** en RabbitMQ 4 un `nack` con `requeue` no cuenta. Los fallos pasajeros se quedan en la cola reintentando cada 5 s; a la DLQ solo llega lo rechazado sin reencolar.
- **Antes de informar el estado o de tocar un archivo, `git fetch` y mirar `origin/main`.** El 02/11 un PDF se regeneró en paralelo por dos personas, y el estado de ML se informó mal por leer un `main` local atrasado.
- **Toda prueba nueva se comprueba rompiendo el código:** tiene que fallar. El 03/11 una prueba de pausa pasaba también sin la pausa. Lo hace el agente `probador` (`.claude/agents/probador.md`), un revisor independiente del autor: rompe el código, busca fallos con entradas difíciles, restaura el árbol y da un veredicto. **Es automático:** ante un `git commit`, `git push` o `gh pr create/merge` de Claude con código cambiado (todo lo que no es `.md` ni imagen, respecto a `origin/main`) sin un veredicto limpio, los hooks de `.claude/settings.json` **le preguntan a la persona** con el motivo, y solo ella puede aprobarlo; el veredicto lo escribe el hook a partir del informe, no el agente principal (nada impide escribir uno falso en `.git/probador/`: el control frena olvidos, no a quien quiera saltárselo). Cambiar una línea de código después obliga a pasarlo de nuevo. Al lanzarlo, pasarle solo el alcance, nunca por qué el código está bien. **El rigor depende de lo que se toca:** en rutas críticas (`supabase/`, `mobile/`, `contracts/`, `backend/`, `ml/paridad/`, `extraer.py`…) el veredicto exige 0 fallos y ≥ 90 % de mutaciones detectadas, y cada corrección vuelve a pasar por el probador; en lo demás (reporte, scripts, documentación, los hooks) basta con una pasada y 0 fallos, y los fallos que encuentre se corrigen con una prueba que los reproduzca, sin otra pasada. Las personas del equipo commitean a mano sin este control.
- **Una cuenta, un celular.** Iniciar sesión con la misma cuenta en dos celulares mezcla dos aparatos en un solo "dueño" (pasó con P05 en dev). En dev, una cuenta por celular de prueba.
- **La APK dev envía `origen: prueba`, y el corte de 30 días solo actúa sobre `real`.** En dev no se fija el día 1 ni llega el rechazo. Cómo probarlo: `docs/HALLAZGOS.md` → «Cómo repetirlo».
- **Los documentos se actualizan con cada cambio,** en el mismo PR: `docs/PENDIENTES.md`, `docs/HALLAZGOS.md` y el README de lo que se tocó. El 07/11 quedaron fechas viejas de simulacros en el plan y en `ml/README.md`, y se repitieron como si valieran.

## Flujo de ramas

`<nombre>/<tema>` → PR a `main` (squash, CI en verde, CODEOWNERS avisa pero no bloquea) → `recoleccion` es la rama de producción (merge commit, no squash) que actualiza la APK de los 20+ participantes reales — **nunca se le hace push directo** y no se publica sin avisar antes al grupo. Detalle completo, incluido el diagrama de ramas, en `README.md → Ramas y flujo de trabajo`.

## Dónde mirar según la tarea

- **Nuevo tipo de evento / cambiar un schema** → `contracts/README.md` primero (convenciones de nombres, versionado); un cambio aquí rompe app y backend a la vez.
- **Tocar RLS, una tabla o una función de Supabase** → `supabase/README.md` (sección "Permisos: cada migración da los suyos" y la suite `tests/05_seguridad.sql`).
- **Variables del modelo (`features.py`)** → tienen que coincidir con el Kotlin de `mobile/.../inferencia/Features.kt`, verificado por los 200 vectores de `ml/paridad/` (tolerancia < 1e-4). No hay paquete Python compartido entre `backend/` y `ml/` a propósito.
- **Arrancar/parar la infraestructura local** → `infra/README.md → Arrancar y parar`.
- **Entender qué cambió de la v1 a la v2** → `README.md` (encabezado) y `docs/PLAN.md §1`.
- **Saber qué falta** → `docs/PENDIENTES.md`, la lista con casillas: marcar lo que se termine y agregar lo nuevo.
- **Pruebas, hallazgos y soluciones** → `docs/HALLAZGOS.md`, antes de investigar algo que quizá ya se descartó. Lo nuevo se anota ahí, con su evidencia, y solo si resistió las pruebas.
