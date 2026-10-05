# ContextApp — Plan y guía del proyecto

**Asistente de recomendaciones digitales basado en ubicación y hábitos de uso**

| | |
|---|---|
| **Curso** | Desarrollo Adaptativo e Integración con Software |
| **Universidad** | Universidad Nacional de Ingeniería — FIIS |
| **Equipo** | Elvis Arboleda · Steven Cadillo · Juan Medina |
| **Plataforma** | Android (Flutter + Kotlin nativo), desarrollado en VS Code |
| **Arquitectura** | Fase 1: orientada a eventos (EDA) → Fase 2: microservicios |
| **Versión del documento** | 1.1 — fase de planeación, revisada en la semana 1 |

> Los cambios respecto de la v1.0 están en la [sección 20](#20-historial-de-cambios). Los diagramas usan Mermaid, que GitHub renderiza de forma nativa.

---

## Índice

1. [Resumen ejecutivo](#1-resumen-ejecutivo)
2. [Objetivo y alcance](#2-objetivo-y-alcance)
3. [Alineación con el curso](#3-alineación-con-el-curso)
4. [Decisiones técnicas y su respaldo](#4-decisiones-técnicas-y-su-respaldo)
5. [Arquitectura integrada](#5-arquitectura-integrada)
6. [Diseño de eventos](#6-diseño-de-eventos)
7. [Supabase: la autoridad del sistema](#7-supabase-la-autoridad-del-sistema)
8. [Lógica adaptativa](#8-lógica-adaptativa)
9. [Datos, modelo y evaluación](#9-datos-modelo-y-evaluación)
10. [Privacidad y cumplimiento legal](#10-privacidad-y-cumplimiento-legal)
11. [Estructura del monorepo](#11-estructura-del-monorepo)
12. [Entorno de desarrollo en VS Code](#12-entorno-de-desarrollo-en-vs-code)
13. [Buenas prácticas heredadas y nuevas](#13-buenas-prácticas-heredadas-y-nuevas)
14. [Equipo, responsabilidades e interfaces](#14-equipo-responsabilidades-e-interfaces)
15. [Cronograma](#15-cronograma)
16. [Criterios de éxito](#16-criterios-de-éxito)
17. [Riesgos y mitigaciones](#17-riesgos-y-mitigaciones)
18. [Trazabilidad: decisión → fuente](#18-trazabilidad-decisión--fuente)
19. [Referencias](#19-referencias)
20. [Historial de cambios](#20-historial-de-cambios)

---

## 1. Resumen ejecutivo

ContextApp predice qué **categoría de aplicación** (educación, productividad, comunicación o entretenimiento) usará el estudiante en los **próximos 15 minutos**, a partir de su zona, horario, estado de movimiento e historial de uso, y le muestra **hasta tres accesos** pertinentes. El sistema aprende de la retroalimentación del usuario (aceptar, ignorar o marcar como poco útil) y ajusta qué recomienda, cuándo y con qué confianza.

Tres ideas ordenan todo el plan:

1. **El camino crítico son los datos, no el código.** La evaluación exige observaciones reales, y estas tardan semanas en acumularse. Por eso la app recolectora debe estar instalada en los tres celulares del equipo desde la **semana 2**, mientras el resto de la arquitectura se construye en paralelo.
2. **Se reutiliza lo que ya funcionó** en el proyecto anterior: Supabase como autoridad, CI/CD con auto-actualización de la APK en cada push, Realtime y pruebas SQL con `ROLLBACK`. A eso se le añade **RabbitMQ** como bus de eventos entre servicios, que es lo que exige el curso.
3. **La ubicación es una hipótesis, no una certeza.** La literatura muestra que el historial y la hora explican la mayor parte del comportamiento; la ubicación suele aportar poco en promedio. La ablación del proyecto se diseña para medir esa diferencia con honestidad, usuario por usuario.

---

## 2. Objetivo y alcance

### 2.1 Objetivo

Reducir el tiempo que el usuario dedica a buscar aplicaciones o recursos, anticipando su necesidad digital según el contexto y adaptando las recomendaciones a medida que cambian sus hábitos.

### 2.2 Alcance mínimo (versión del trabajo final)

| Elemento | Definición |
|---|---|
| Categorías | Educación, productividad, comunicación, entretenimiento |
| Zonas frecuentes | 3 o 4 por usuario (p. ej. casa, UNI, trabajo) |
| Ventana de predicción | Fija, 15 minutos |
| Superficie | Recomendaciones dentro de la aplicación (las notificaciones son opcionales) |
| Historial | Recomendaciones mostradas y respuesta del usuario |
| Modelo | Clasificador básico comparado contra reglas de referencia |
| Panel | Precisión, recomendaciones aceptadas y eventos procesados |
| Usuarios | Los tres integrantes del equipo (no existen datasets de Lima para este problema) |

La apertura de una aplicación recomendada **siempre depende de una acción del usuario**. El sistema no controla otras aplicaciones.

### 2.3 Fuera de alcance

- Soporte para iOS (la plataforma no permite leer el uso de otras apps).
- Publicación en Google Play.
- Predicción de apps individuales (se predice la categoría; los accesos concretos los configura el usuario).

---

## 3. Alineación con el curso

### 3.1 Pipeline adaptativo obligatorio

El proyecto implementa el pipeline **CONTEXTO → PROCESAMIENTO → DECISIÓN → ADAPTACIÓN**, y cada etapa se comunica con la siguiente mediante eventos.

| Etapa | Componente | Eventos que produce | Archivo / clase principal |
|---|---|---|---|
| **Contexto** | Capa nativa Kotlin del celular | `ContextoActualizado`, `UsoRegistrado` | `UsoAppsCollector.kt`, `UbicacionCollector.kt`, `MovimientoCollector.kt` |
| **Procesamiento** | Servicio de contexto | `ContextoPreparado` | `backend/contexto/contexto_svc/preparador.py` |
| **Decisión** | Servicios de predicción y recomendaciones | `CategoriaPredicha`, `RecomendacionDisponible` | `prediccion_svc/predictor.py`, `recomendaciones_svc/selector.py` |
| **Adaptación** | Motor de reglas adaptativo + interfaz | `PoliticaAjustada` (a partir de `RecomendacionAceptada/Descartada`) | `recomendaciones_svc/politica_adaptativa.py`, `mobile/lib/ui/inicio/` |

### 3.2 Tipo de software adaptativo (Sesión 1)

ContextApp es a la vez:

- **Contextual**: adapta su comportamiento según ubicación, hora y conducta del usuario.
- **Proactivo**: usa un modelo predictivo para anticipar la necesidad de los próximos 15 minutos.

### 3.3 Etapas de desarrollo con EDA (Sesión 3.1)

| Etapa del curso | Cómo se cubre en ContextApp |
|---|---|
| 1. Identificación de eventos y componentes | Catálogo de eventos (sección 6) |
| 2. Diseño del bus de eventos | RabbitMQ, exchange *topic* `contextapp.eventos` |
| 3. Productores y consumidores | Un consumidor por servicio, idempotente |
| 4. Procesamiento de eventos | Servicio de contexto: agregación de ventanas de 15 min |
| 5. Orquestación y coreografía | Coreografía: cada servicio reacciona solo a lo que le interesa (p. ej. `HistorialEliminado`) |
| 6. Estado y persistencia | Event store en `historial/` y outbox en Supabase |
| 7. Errores y resiliencia | Reintentos, *dead letter queues*, vencimiento de contextos, referencia local |
| 8. Monitorización | Prometheus + Grafana |
| 9. Pruebas y calidad | Pruebas unitarias, de contrato, de integración y de resiliencia en CI |

### 3.4 Granularidad de microservicios (Sesión 3.2)

Cada servicio cumple el checklist del curso: describe una capacidad de negocio, puede desplegarse solo, posee su propia base de datos en la Fase 2, publica eventos y no tiene más de una dependencia síncrona. Además, **cada servicio tiene un único dueño de punta a punta** (sección 14).

---

## 4. Decisiones técnicas y su respaldo

| Decisión | Elección | Respaldo |
|---|---|---|
| Plataforma | Solo Android (Flutter + Kotlin nativo) | iOS no expone a terceros el uso por app de otras aplicaciones |
| IDE | VS Code; Android SDK por *command-line tools* | No se requiere el IDE Android Studio; Gradle compila mediante `flutter run` |
| Captura de uso | `UsageStatsManager.queryEvents` en Kotlin (`ACTIVITY_RESUMED/PAUSED`) | Referencia oficial de Android |
| Persistencia de la captura | Buffer nativo propio, extraído cada 15 min y antes de cada recomendación | El sistema conserva pocos días de eventos y devuelve `null` antes del primer desbloqueo tras reiniciar el celular (Android 11+) |
| Zonas | Geofences de radio ≥ 150 m con *dwell*; 3–4 por usuario | Guía oficial de Geofencing (límite de 100; radio mínimo recomendado 100–150 m) |
| Reinicio del celular | Re-registrar geofences en `BOOT_COMPLETED` | Las geofences se pierden al reiniciar el dispositivo |
| Movimiento | Activity Transition API (STILL, WALKING, IN_VEHICLE) | Vía preferida por precisión y consumo de batería |
| Frecuencia | WorkManager cada 15 min **más disparadores por evento** | 15 min es el mínimo oficial de `PeriodicWorkRequest`; Doze puede diferir tareas |
| Visibilidad de apps | `<queries>` con intent `LAUNCHER`, **sin** `QUERY_ALL_PACKAGES` | Package visibility (Android 11+) y política de Google Play |
| Categoría de cada app | Tabla propia en Supabase; `ApplicationInfo.category` solo como respaldo | `ApplicationInfo.category` no tiene categoría "educación" |
| Entrada del celular | Supabase (Auth, RLS, RPC, Realtime) | Patrón probado en el proyecto anterior; hace de API Gateway/BFF |
| Entornos de Supabase | Dos proyectos: uno de recolección (el dataset) y otro de desarrollo para el *flavor* `dev` | El plan gratuito admite 2 proyectos activos; un bug en desarrollo no contamina el dataset |
| Bus entre servicios | RabbitMQ con *quorum queues*, `delivery-limit` y DLX | Documentación de RabbitMQ; Sesión 3.1 |
| Del celular al bus | *Transactional Outbox*: Supabase → relay → RabbitMQ. `NOTIFY` solo despierta al relay; la fuente de verdad son las filas sin publicar | Richardson (microservices.io); documentación de Supabase (*pooler* en modo sesión) |
| Formato de eventos | CloudEvents 1.0 + extensiones `correlationid`, `origen` y `recibidoen` | Especificación CNCF; Hohpe y Woolf |
| Hora de referencia | `recibidoen` (reloj de Supabase) para vigencia, borrados y latencia en el servidor; la latencia de punta a punta se mide en el celular | Los relojes del celular y de la PC no tienen por qué coincidir (Kleppmann, 2017) |
| Consumidores | Idempotentes, deduplicados por `id` | Patrón *Idempotent Consumer* |
| Backend | Python con `uv`; `aio-pika`, `pydantic`, `psycopg`, FastAPI solo para salud y métricas | Mismo lenguaje que el ML |
| Modelo | `HistGradientBoostingClassifier` calibrado con un tramo temporal reservado, global, con el usuario como feature | DeepApp: compartir patrones entre usuarios mitiga la escasez de datos; la calibración por *k-fold* usaría datos del futuro |
| Referencias de comparación | MFU global, MRU (última categoría), MFU por zona y franja | PREPP, STAP, MISApp |
| Observabilidad | Prometheus + Grafana | Etapa 8 de la Sesión 3.1 |
| Migración | Paquetes separados desde el día 1 → *strangler fig* → una BD por servicio | Fowler (2004, 2015); Newman (2019) |
| Infraestructura | Docker Compose en la PC (Docker Desktop + WSL2) | Facilita el paso a la Fase 2 |

---

## 5. Arquitectura integrada

### 5.1 Roles de cada pieza

| Pieza | Rol | Por qué |
|---|---|---|
| **Supabase** | Puerta de entrada del celular y fuente de verdad: Auth, RLS, outbox, recomendaciones, Realtime | El celular nunca es autoridad; reutiliza lo que ya funcionó |
| **RabbitMQ** | Columna vertebral entre servicios: pub/sub, reintentos, DLQ | Desacopla servicios y cumple la arquitectura orientada a eventos |
| **Relay** | Puente bidireccional: outbox de Supabase → RabbitMQ, y resultados → tabla `recomendaciones`. Se conecta por el *pooler* de Supabase en modo sesión | El celular **nunca** conoce RabbitMQ ni sus credenciales |
| **PC del equipo** | Ejecuta RabbitMQ, los servicios y Grafana con Docker Compose | Solo hace conexiones de salida: **no necesita ser alcanzable desde internet** |

Con este diseño los tres celulares pueden capturar datos en cualquier punto de Lima: escriben en Supabase (en la nube), y la PC procesa los eventos cuando está encendida.

### 5.2 Diagrama de la Fase 1 (orientada a eventos)

```mermaid
flowchart LR
  subgraph CEL[Celular - Flutter + Kotlin]
    K[Capa nativa Kotlin<br/>UsageStats, Geofence,<br/>ActivityTransition, Worker]
    BN[(Buffer nativo)]
    D[Dominio Dart<br/>+ outbox drift]
    UI[UI: tarjetas, feedback,<br/>controles de privacidad]
    LB[Referencia local<br/>MFU zona x franja]
  end
  subgraph SB[Supabase - fuente de verdad]
    RPC[fn_publicar_evento<br/>valida identidad y consentimiento]
    OUT[(eventos_entrada<br/>outbox)]
    REC[(recomendaciones)]
    RT[Realtime]
  end
  subgraph PC[PC del equipo - Docker Compose]
    RL[Relay]
    BUS{{RabbitMQ<br/>contextapp.eventos}}
    CTX[contexto]
    PRE[prediccion]
    RCM[recomendaciones<br/>+ motor de reglas]
    HIS[historial]
    PG[(Postgres de servicios)]
    GRA[Prometheus + Grafana]
  end
  K --> BN --> D
  D -->|RPC| RPC --> OUT
  OUT -->|LISTEN/NOTIFY + barrido| RL --> BUS
  BUS --> CTX --> BUS
  BUS --> PRE --> BUS
  BUS --> RCM --> BUS
  BUS --> HIS --> PG
  BUS -->|RecomendacionDisponible| RL --> REC --> RT --> UI
  D -.sin respuesta en 3 s.-> LB --> UI
  PG --> GRA
```

**Cómo el relay no pierde eventos.** `NOTIFY` solo despierta al relay: si la PC está apagada, las notificaciones se pierden. Por eso la fuente de verdad es la columna `publicado_en` del outbox. Al arrancar, y luego cada minuto, el relay publica las filas con `publicado_en IS NULL` en el orden de llegada (`seq`) y las marca solo cuando RabbitMQ confirma la publicación (*publisher confirms*). Si el relay se cae entre publicar y marcar, la fila se publica de nuevo y los consumidores la descartan por su `id`.

La conexión directa a Postgres de Supabase es solo IPv6 en el plan gratuito, así que el relay usa el *pooler* en **modo sesión** (IPv4, puerto 5432), que mantiene una conexión dedicada y admite `LISTEN`. El modo transacción (puerto 6543) no lo admite.

### 5.3 Dos disparadores, dos propósitos

| Disparador | Cuándo | Propósito | Exigencia de latencia |
|---|---|---|---|
| **Captura en segundo plano** | Cada 15 min, al entrar o salir de una zona, al cambiar de actividad | Alimentar el dataset | Ninguna: puede sincronizarse más tarde |
| **Recomendación en vivo** | Al abrir la app o volver a ella | Mostrar los 3 accesos. Antes de pedirla, la app publica el uso pendiente (§9.5) | p95 < 2 s de punta a punta, medido en el celular |

### 5.4 Comportamiento ante fallas

| Situación | Respuesta del sistema |
|---|---|
| Sin conexión o la PC apagada | Pasados 3 s sin respuesta, la app muestra la **referencia local** (MFU por zona y franja), etiquetada como "sugerencia local" |
| La PC vuelve con eventos acumulados | El relay publica todo lo pendiente del outbox y se procesa (entrega al menos una vez); `prediccion` **descarta contextos con más de 120 s desde `recibidoen`** y solo registra la métrica |
| Un servicio cae | Su cola retiene los mensajes; al volver los procesa sin pérdida |
| Un mensaje falla repetidamente | Tras 5 entregas pasa a la DLQ del servicio, visible en Grafana |
| Evento duplicado | El consumidor lo ignora por su `id` |
| Recomendación mostrada sin respuesta | Un barrido periódico en `recomendaciones` publica `RecomendacionExpirada` (§6.3) |
| El usuario borra su historial con eventos aún en las colas | Cada servicio ignora los eventos anteriores a la marca de borrado del usuario (§10.1) |

### 5.5 Evolución a la Fase 2 (microservicios)

| Aspecto | Fase 1 (EDA) | Fase 2 (microservicios) |
|---|---|---|
| Despliegue | Los 4 servicios en un proceso (`lanzador_fase1.py`) | Un contenedor por servicio |
| Base de datos de servicios | Compartida | **Una por servicio** |
| Contratos | Eventos CloudEvents | Los **mismos** eventos (sin cambios) |
| Entrada del celular | Supabase | Supabase (sin cambios) |
| Resiliencia | Reintentos, DLQ, idempotencia | Lo anterior + health checks y varias réplicas de `prediccion`, cada una con su propia cola para `modelo.actualizado` (§6.3) |
| Migración | — | Cada dueño migra sus servicios sobre la plantilla que entrega Elvis |

Como los servicios **nunca se importan entre sí** y se comunican solo por eventos, la Fase 2 consiste en separar despliegues y bases de datos; el código de dominio no cambia. Es el patrón *strangler fig* aplicado en la práctica.

---

## 6. Diseño de eventos

### 6.1 Sobre estándar (CloudEvents 1.0)

```json
{
  "specversion": "1.0",
  "id": "8d3f1c2a-...-uuid",
  "source": "/contextapp/mobile",
  "type": "pe.uni.contextapp.contexto.actualizado.v1",
  "time": "2026-10-05T08:00:00-05:00",
  "subject": "auth-uid-seudonimo",
  "datacontenttype": "application/json",
  "dataschema": "contracts/eventos/contexto.actualizado.v1.json",
  "correlationid": "uuid-de-la-cadena",
  "origen": "real",
  "recibidoen": "2026-10-05T08:00:01-05:00",
  "data": { }
}
```

| Campo | Uso |
|---|---|
| `id` | Idempotencia: un consumidor ignora un `id` ya procesado |
| `time` | Instante del hecho según el reloj de quien lo produce (el celular, en los eventos de la app). Sirve para las features, no para comparar con el reloj de la PC |
| `subject` | Usuario seudónimo (`auth.uid`); nunca nombres |
| `correlationid` | Nace en `ContextoActualizado` y viaja por toda la cadena; enlaza los tramos de la latencia contexto → recomendación |
| `origen` | `real`, `manual` o `simulado`. Los eventos simulados **se excluyen de la evaluación** |
| `recibidoen` | Hora de Supabase al recibir el evento. La fija `fn_publicar_evento` (el celular nunca la envía) y los eventos derivados la heredan, igual que `correlationid`. Se usa para el corte de 120 s, la marca de borrado y la latencia en el servidor |

### 6.2 Catálogo

Todos los `type` llevan el prefijo `pe.uni.contextapp.`

| `type` | Productor | Consumidores | Contenido / nota |
|---|---|---|---|
| `contexto.actualizado.v1` | App | contexto, historial | `zonaId`, velocidad, actividad; **nunca coordenadas crudas** |
| `uso.registrado.v1` | App | contexto, historial | Categoría y segundos en primer plano por ventana. `contexto` lo necesita para la última categoría y los minutos desde el último uso |
| `contexto.preparado.v1` | contexto | prediccion, historial | Franja, día, movimiento, tiempo en zona, última categoría |
| `categoria.predicha.v1` | prediccion | recomendaciones, historial | Probabilidades del modelo **y** de las referencias (modo sombra), versión del modelo |
| `recomendacion.disponible.v1` | recomendaciones | relay, historial | Hasta 3 recursos, explicación, `expiraEn`, o `abstencion: true` |
| `recomendacion.mostrada.v1` | App | recomendaciones, historial | Exposición: denominador de la tasa de aceptación y del bandit. Lleva `latenciaMs`, medida con el reloj del celular (§9.7) |
| `recomendacion.aceptada.v1` | App | recomendaciones, historial | Recurso elegido |
| `recomendacion.descartada.v1` | App | recomendaciones, historial | Motivo: `poco_util` o `cerrada` |
| `recomendacion.expirada.v1` | recomendaciones | historial | Mostrada sin acción al vencer `expiraEn`: se cuenta como ignorada. La publica un barrido periódico (§6.3) |
| `politica.ajustada.v1` | recomendaciones | relay, historial | Umbral y enfriamientos; visible para el usuario |
| `modelo.actualizado.v1` | pipeline ML | prediccion | Versión y métricas; recarga en caliente |
| `consentimiento.cambiado.v1` | Supabase | todos | Revocación granular |
| `historial.eliminado.v1` | Supabase | todos | Coreografía: cada servicio borra sus propios datos y guarda la marca de borrado (§10.1) |

### 6.3 Topología en RabbitMQ

| Elemento | Configuración |
|---|---|
| Exchange principal | `contextapp.eventos`, tipo *topic*. La *routing key* es el `type` sin prefijo (p. ej. `contexto.actualizado`) |
| Colas | Una *quorum queue* por consumidor |
| Reintentos | `delivery-limit: 5` y DLX definidos por **política** (`reintentos-<servicio>`), no por argumentos de cola: se cambian sin recrear colas |
| Mensajes fallidos | Exchange `contextapp.dlx` → cola `<servicio>.dlq` |
| Definición | Declarativa en `infra/rabbitmq/definitions.json` (versionada en git) |

| Cola | Enlaces (*bindings*) |
|---|---|
| `contexto.q` | `contexto.actualizado`, `uso.registrado`, `consentimiento.cambiado`, `historial.eliminado` |
| `prediccion.q` | `contexto.preparado`, `modelo.actualizado` (Fase 1) |
| `recomendaciones.q` | `categoria.predicha`, `recomendacion.mostrada`, `recomendacion.aceptada`, `recomendacion.descartada`, `consentimiento.cambiado`, `historial.eliminado` |
| `historial.q` | `#` (todos los eventos) |
| `relay.salida.q` | `recomendacion.disponible`, `politica.ajustada` |

- **`recomendaciones.q` enlaza las tres interacciones por nombre.** El comodín `recomendacion.*` también capturaría `recomendacion.disponible` y `recomendacion.expirada`, que publica el propio servicio, y este consumiría sus propios eventos.
- **`contexto.q` recibe `uso.registrado`.** Sin el uso, `contexto` no puede calcular la última categoría ni los minutos desde el último uso sin una llamada síncrona a `historial`.
- **Expiración por barrido.** RabbitMQ no tiene mensajes diferidos de forma nativa (solo con un *plugin* aparte), así que `recomendacion.expirada` no se dispara sola. `recomendaciones` revisa cada minuto su tabla y expira las recomendaciones mostradas, sin respuesta y vencidas hace más de un margen (p. ej. 5 min). Al arrancar, hace el primer barrido después de vaciar el atraso de su cola, para no expirar algo cuya aceptación todavía estaba en camino.
- **Fase 2: una cola por réplica para `modelo.actualizado`.** Con varias réplicas de `prediccion`, una cola compartida reparte los mensajes y solo una réplica recargaría el modelo. Cada réplica declara su propia cola exclusiva (*auto-delete*) enlazada a `modelo.actualizado`; `contexto.preparado` sigue en la cola compartida. Como esa cola no guarda mensajes mientras la réplica está apagada, al arrancar cada réplica carga la versión vigente desde el registro de modelos.

### 6.4 Reglas de versionado de contratos

- Los JSON Schema en `contracts/` son la **fuente única**. La app y el backend validan contra ellos.
- Cambio compatible (campo opcional nuevo): se mantiene la versión.
- Cambio incompatible: nuevo `type` con sufijo `.v2`; ambos conviven hasta migrar a todos los consumidores.
- Todo cambio en `contracts/` requiere la aprobación de al menos otro integrante en el *pull request*.

---

## 7. Supabase: la autoridad del sistema

Regla heredada del proyecto anterior, ampliada: **el celular nunca es autoridad sobre nada que afecte el modelo, la privacidad o la identidad.**

| Migración | Contenido | Regla de autoridad |
|---|---|---|
| `0001_perfiles.sql` | `perfiles`, `consentimientos` (granular por tipo de dato, versión, fecha, `revocado_en`) | Solo el propio usuario lee y revoca lo suyo |
| `0002_zonas.sql` | `zonas` (id, tipo, nombre), **sin coordenadas** | Las coordenadas viven solo en el celular (minimización) |
| `0003_catalogo_apps.sql` | `catalogo_apps` (paquete → categoría), `preferencias_app` (correcciones del usuario) | La app solo lee; Realtime con agrupado de ráfagas de 300 ms |
| `0004_recursos.sql` | `recursos_usuario` (accesos configurados por categoría) | Cada usuario gestiona solo los suyos |
| `0005_outbox.sql` | `eventos_entrada` (PK = `id` del evento; `seq` para el orden; `recibido_en` con la hora del servidor; `publicado_en` nula hasta que el relay confirma) y `fn_publicar_evento` | Toma el `subject` de `auth.uid()`, fija `recibidoen` con `now()`, valida el `type` contra una lista blanca y **rechaza el evento si el consentimiento de ese tipo de dato está revocado** |
| `0006_actualizaciones.sql` | `app_config` | **Heredado**; solo agrega el `grant` a `service_role` y renueva `actualizado_en` en cada aviso. La clave pública solo lee |
| `0007_recomendaciones.sql` | `recomendaciones` con Realtime filtrado por RLS | Solo el relay (con la `service_role`) escribe |
| `0008_politica.sql` | `politica_usuario` | El usuario la lee (transparencia); solo los servicios escriben |
| `0009_privacidad.sql` | `fn_eliminar_historial` (registra la marca de borrado, §10.1), `fn_exportar_datos` | Derechos ARCO y portabilidad |

**Dos proyectos, las mismas migraciones.** `contextapp` guarda el dataset y lo usa el *flavor* de recolección; `contextapp-dev` lo usa el *flavor* `dev`. Las migraciones se aplican a ambos (`supabase link` + `supabase db push` en cada uno) y `supabase-keepalive.yml` mantiene activos los dos, porque el plan gratuito pausa los proyectos inactivos.

La suite `supabase/tests/05_seguridad.sql` debe **fallar** si:

- la clave pública puede escribir en `recomendaciones`, `politica_usuario`, `catalogo_apps` o `app_config`;
- un usuario puede publicar eventos a nombre de otro;
- se acepta un evento de un tipo cuyo consentimiento fue revocado.

---

## 8. Lógica adaptativa

Vive en `backend/recomendaciones/` y funciona como un **motor de reglas alimentado por eventos**.

| # | Regla | Comportamiento | Respaldo |
|---|---|---|---|
| 1 | **Abstención calibrada** | Se recomienda solo si la probabilidad calibrada supera τ. τ es por usuario y se ajusta según la tasa de aceptación, dentro de [0,40; 0,80]. Por debajo, se muestra un menú general o nada | Chow (1970); Geifman y El-Yaniv (2017); Amershi G10 |
| 2 | **Enfriamiento** | 2 descartes o 1 "poco útil" en la misma (categoría, zona, franja) pausan esa combinación 2 h; si se repite en días distintos, la pausa se duplica | Pielot (2014); Mehrotra (2016); Amershi G12 |
| 3 | **Thompson sampling** | Una distribución Beta por (usuario, recurso) decide el **orden** de los 3 accesos de la categoría predicha. Se pasa a (usuario, franja, recurso), y luego a la zona, solo cuando esa combinación acumula suficientes exposiciones (p. ej. ≥ 20); mientras tanto se usa la Beta del nivel anterior. Recompensas: aceptar = 1; expirar = 0; "poco útil" = 2 fallos | Li et al. (2010); Chapelle y Li (2011) |
| 4 | **Explicación** | Una línea por sugerencia: "Sueles usar Educación los lunes a esta hora en UNI" | Frappe (2015); Amershi G11 |
| 5 | **Controles del usuario** | "No sugerir esta categoría", "Pausar sugerencias", "Borrar mi historial" | Pixel Launcher; Amershi G8; Reglamento de la Ley 29733 |
| 6 | **Recarga del modelo en caliente** | Al recibir `ModeloActualizado`, `prediccion` carga la nueva versión sin reiniciar | Diseño adaptativo |
| 7 | **Degradación elegante** | Sin respuesta del backend, la app usa la referencia local | Sesión 3.1, etapa 7 |
| 8 | **Momento oportuno** | Por defecto, recomendaciones al abrir la app; notificaciones solo con *opt-in* y al desbloquear | Fischer et al. (2011); Parate et al. (2013) |

Cada ajuste publica `PoliticaAjustada`, de modo que la adaptación es **visible en Grafana** durante la exposición.

> **Por qué el bandit empieza grueso:** el bandit solo aprende de las recomendaciones mostradas, que serán muchas menos que las ≈ 10 700 ventanas de la recolección (§9.2), porque solo ocurren al abrir la app. Repartidas entre 3 usuarios, 3–4 zonas, varias franjas y varios recursos por categoría, una Beta por cada (usuario, zona, franja, recurso) tendría casi siempre 0–2 observaciones y ordenaría al azar. Empezar por (usuario, recurso) aprende rápido; el contexto ya entra por la categoría que eligió el modelo.

---

## 9. Datos, modelo y evaluación

### 9.1 Fuente de datos

No existen datasets públicos de uso de apps en Lima, así que **los datos provienen de los tres integrantes del equipo** (Elvis, Steven y Juan). Los datasets públicos se usan solo como apoyo:

| Dataset | Uso en el proyecto | Uso en la evaluación final |
|---|---|---|
| **LSApp** (Aliannejadi et al., 2021) | Construir y depurar el pipeline de etiquetado, división temporal y referencias antes de tener datos propios | **No** |
| **Tsinghua App Usage** (Yu et al., 2018) | Opcional: única fuente grande con ubicación, para practicar la ablación | **No** |
| **Datos propios** | Entrenamiento y evaluación | **Sí** (la propuesta exige observaciones reales) |

### 9.2 Volumen esperado

Unas 16 horas despiertas al día dan **64 ventanas** de 15 minutos por persona y día. Con 3 personas durante las 8 semanas de recolección (semanas 2 a 9) resultan **≈ 10 700 ventanas**, de las cuales quizás la mitad tenga uso (≈ 5 400 con etiqueta). Para el modelo v1 de la semana 5 habrá unas 4 000 ventanas (semanas 2 a 4). Es suficiente para un modelo tabular **siempre que la recolección empiece en la semana 2**.

### 9.3 Protocolo de recolección

| Regla | Detalle |
|---|---|
| **Dos apps en el mismo celular** | *Flavors* de Android con `applicationIdSuffix`: `pe.uni.contextapp` (rama `recoleccion`, estable, captura datos) y `pe.uni.contextapp.dev` (desarrollo, captura apagada por defecto). Un bug en desarrollo **nunca rompe el dataset** |
| **Dos proyectos de Supabase** | El *flavor* `dev` escribe en `contextapp-dev`, nunca en el proyecto del dataset (§7). Para probar el flujo completo contra dev, la PC levanta el backend con un `.env` aparte, con su propio vhost de RabbitMQ y su propia base de servicios |
| **Batería** | Optimización de batería desactivada en los tres celulares; guía por marca en `docs/RECOLECCION.md` |
| **Consentimiento** | Firmado en el onboarding, aunque los usuarios sean el propio equipo |
| **Calidad visible** | Panel "Cobertura de captura" en Grafana: ventanas por usuario y día, huecos. Se revisa en cada reunión |
| **Categorías ambiguas** | Tabla `paquete → categoría` con corrección por usuario (p. ej. YouTube: educación o entretenimiento). La regla queda documentada |
| **Datos simulados** | Solo desde el modo demo, marcados `origen: simulado` y excluidos de la evaluación |

### 9.4 Definición de la etiqueta

Para cada instante *t*, la etiqueta es **la categoría con mayor tiempo en primer plano** dentro de [*t*, *t* + 15 min).

- Las ventanas sin uso de ninguna categoría se **excluyen del entrenamiento**; esos casos se resuelven mediante la abstención.
- Los registros repetidos de la misma app con menos de 1 min de diferencia se agrupan (criterio de LSApp).
- Desempate: la categoría abierta primero dentro de la ventana.

### 9.5 Features

Todas se calculan en el paquete compartido `backend/features/contextapp_features/`, importado **tanto por `ml/` como por `contexto/`**, para que el entrenamiento y la producción usen exactamente la misma lógica (evita el *training-serving skew*).

**La misma lógica no basta: también deben ver los mismos datos.** El uso se sincroniza cada 15 min, así que en vivo `contexto` podría conocer la "última categoría" con más de 15 min de atraso, mientras que al entrenar se conoce exacta. Para que coincidan:

1. Antes de pedir una recomendación (al abrir la app o volver a ella), la app drena el buffer nativo y publica el `UsoRegistrado` pendiente **antes** del `ContextoActualizado`. El relay publica en el orden del outbox (`seq`) y `contexto` procesa su cola en orden, así que el uso llega primero.
2. `ContextoPreparado` indica hasta qué instante se conocía el uso (`usoConocidoHasta`) y Grafana muestra el desfase respecto de *t*. Si en la práctica supera unos pocos minutos, el entrenamiento pasa a calcular las features solo con lo que el servidor conocía en cada instante (según `recibidoen`), en lugar del valor exacto.

| Grupo | Features | Modelo |
|---|---|---|
| Tiempo | Franja horaria, día de la semana, fin de semana | A y B |
| Historial | Última categoría usada (**antes** de *t*), minutos desde el último uso por categoría, frecuencia histórica por franja | A y B |
| Usuario | Identificador seudónimo | A y B |
| Contexto físico | Zona, tiempo en la zona, estado de movimiento | Solo B |

### 9.6 Modelos y referencias

| Tipo | Nombre | Descripción |
|---|---|---|
| Referencia | MFU global | Categoría más usada por el usuario |
| Referencia | MRU | Última categoría usada |
| Referencia | MFU zona × franja | La referencia básica que pide la propuesta |
| Modelo A | Hora + historial + secuencia | `HistGradientBoostingClassifier` + calibración sigmoide con un tramo temporal reservado |
| Modelo B | A + zona + movimiento | Mismo algoritmo |
| Control | Regresión logística | Línea base lineal para contrastar |

Todas las referencias se calculan en **modo sombra**: `prediccion` publica sus probabilidades junto a las del modelo en cada `CategoriaPredicha`, así que la comparación también existe con datos de uso real.

**Calibración sin datos del futuro.** `CalibratedClassifierCV` con su `cv` por defecto (*k-fold* estratificado) calibra cada fold con un modelo entrenado con días posteriores, así que la calibración sale optimista. En su lugar, dentro del 70 % de entrenamiento de cada usuario, los últimos días (≈ 20 %) se reservan para calibrar: se entrena con los primeros, se congela el modelo con `FrozenEstimator` (scikit-learn ≥ 1.6) y se calibra con ese tramo. El valor inicial de τ (§8) se elige en el mismo tramo, nunca en el de prueba. La parada temprana de `HistGradientBoostingClassifier` también separa su validación al azar, así que se deja apagada (es el valor por defecto con menos de 10 000 muestras).

### 9.7 Protocolo de evaluación

| Pregunta | Método | Métricas |
|---|---|---|
| ¿El modelo supera a las referencias? | Por usuario: primer 70 % de días para entrenar, 30 % final para probar | F1 macro, F1 por clase, matriz de confusión, **acierto top-2** |
| ¿Funciona con un usuario nuevo? | *Leave-one-user-out*: entrenar con 2, probar con el tercero | Las mismas |
| ¿El GPS aporta? | Modelo A vs. Modelo B, **por persona**, relacionado con su movilidad | Diferencia de F1 macro |
| ¿Las recomendaciones sirven? | Datos de uso real | Tasa de aceptación, HR@3 a nivel de recurso, curva cobertura–acierto, encuesta final |
| ¿El sistema responde a tiempo? | De punta a punta, con el reloj del celular: desde que publica `ContextoActualizado` hasta que la recomendación llega por Realtime (`latenciaMs` en `RecomendacionMostrada`; si vence el plazo de 3 s, se reporta igual para no sesgar el p95). En el servidor, por tramos con `correlationid` y `recibidoen` | Latencia p50 y p95 de punta a punta; tiempo de cada tramo en el servidor |

> **Por qué top-2 y no top-3 en categorías:** con solo 4 categorías, el top-3 acertaría el 75 % de las veces por azar. HR@3 solo tiene sentido a nivel de recurso (¿la app usada estaba entre los 3 accesos mostrados?).

> **Limitación declarada:** con n = 3 usuarios no se pueden hacer afirmaciones generales sobre la población. Los resultados se reportan por persona.

### 9.8 Ciclo de reentrenamiento

1. `ml/contextapp_ml/extraccion.py` lee el event store de `historial/` y genera *parquet* (fuera de git).
2. `entrenar.py` entrena, calibra y evalúa; guarda el artefacto versionado.
3. Si el nuevo modelo supera al vigente en el conjunto de validación temporal, se publica `ModeloActualizado`.
4. `prediccion` recarga el modelo en caliente.

Frecuencia sugerida: semanal durante la recolección.

---

## 10. Privacidad y cumplimiento legal

Aunque los usuarios sean el propio equipo, el piloto trata datos personales en Perú y está sujeto a la **Ley N.° 29733** y su **Reglamento (D.S. N.° 016-2024-JUS)**. Además, el proyecto hace exactamente lo que la norma define como elaboración de perfiles: predecir hábitos a partir de ubicación y movimientos.

| Obligación | Fuente | Implementación en ContextApp |
|---|---|---|
| Consentimiento previo, informado, expreso e inequívoco | Ley, arts. 5 y 13.5; Reglamento, art. 2 | Onboarding con consentimiento **granular** (uso de apps, ubicación, movimiento), registrado con versión y fecha |
| Informar sobre elaboración de perfiles y decisiones automatizadas | Reglamento, arts. III.11 y 6.1 | Texto explícito en el onboarding |
| Revocación en cualquier momento, sencilla y gratuita | Reglamento, art. 10 | Botón en `ui/privacidad/`; `fn_publicar_evento` rechaza eventos sin consentimiento vigente |
| Derechos de acceso, cancelación y portabilidad | Reglamento, arts. 69, 76 y 82 | `fn_exportar_datos`, `fn_eliminar_historial` → `HistorialEliminado` |
| Oposición a perfiles y decisiones automatizadas | Reglamento, arts. 86.4 y 87 | "Pausar sugerencias" y desactivar personalización |
| Proporcionalidad y calidad (minimización) | Ley, arts. 7 y 8 | Coordenadas solo en el celular; al servidor viaja `zonaId` y categoría, no nombres de paquete |
| Disociación (seudonimización) | Ley, art. 2.15; Reglamento, art. 41 | Los servicios solo ven `auth.uid` |
| Notificación de incidentes | Reglamento, art. 34 | Procedimiento documentado en `docs/PRIVACIDAD.md` |

Referencia complementaria: RGPD (arts. 4(5), 5(1)(c), 7, 17, 22 y 25).

### 10.1 Borrado del historial con eventos en tránsito

`fn_eliminar_historial` borra los datos del usuario en Supabase (incluidas las filas del outbox aún sin publicar), registra `borrado_en = now()` y publica `HistorialEliminado` con ese instante. Pero puede haber eventos de ese usuario todavía en las colas o en reintento, y al procesarse volverían a crear sus datos. Por eso:

- Cada servicio guarda la **marca de borrado** por usuario y descarta (confirma sin procesar) todo evento con `recibidoen` ≤ `borrado_en`. Las dos horas vienen del mismo reloj, el de Supabase.
- La app, al pedir el borrado, vacía también su buffer nativo y su outbox local.
- Los *parquet* de `ml/datos/` se regeneran después de cada borrado.

---

## 11. Estructura del monorepo

```
contextapp/
├── contextapp.code-workspace          # VS Code multi-root
├── README.md                          # puesta en marcha e instalación
├── .vscode/
│   ├── extensions.json                # extensiones recomendadas al equipo
│   ├── settings.json                  # formateo al guardar, ruff, longitud de línea de Dart
│   ├── tasks.json                     # "Fase 1: levantar", "Pruebas: todo", "Flutter: run dev", "ML: entrenar"
│   └── launch.json                    # depurar Flutter y cada servicio Python
├── .github/
│   ├── CODEOWNERS                     # revisor por carpeta según la sección 14.2
│   └── workflows/
│       ├── apk.yml                    # HEREDADO: analyze + test → APK por flavor → release → app_config
│       ├── backend.yml                # ruff + pytest + integración con RabbitMQ y Postgres reales
│       ├── contratos.yml              # valida los ejemplos contra los JSON Schema (Dart y Python)
│       ├── supabase-sql.yml           # HEREDADO: suites SQL con ROLLBACK
│       └── supabase-keepalive.yml     # HEREDADO; mantiene activos los dos proyectos
│
├── contracts/                         # FUENTE ÚNICA de los eventos
│   ├── sobre.schema.json              # CloudEvents + correlationid + origen + recibidoen
│   ├── eventos/                       # un schema por type (contexto.actualizado.v1.json, …)
│   ├── ejemplos/
│   │   ├── validos/                   # fixtures que usan ambos lados en sus pruebas
│   │   └── invalidos/
│   └── CHANGELOG.md
│
├── mobile/                            # Flutter
│   ├── pubspec.yaml
│   ├── android/app/
│   │   ├── build.gradle.kts           # flavors: recoleccion / dev
│   │   └── src/main/
│   │       ├── AndroidManifest.xml    # permisos, <queries>, receivers
│   │       └── kotlin/pe/uni/contextapp/
│   │           ├── MainActivity.kt
│   │           ├── canal/CapturaChannel.kt          # MethodChannel hacia Dart
│   │           ├── captura/UsoAppsCollector.kt      # CONTEXTO: UsageStats
│   │           ├── captura/UbicacionCollector.kt    # CONTEXTO: ubicación → zonaId
│   │           ├── captura/MovimientoCollector.kt   # CONTEXTO: Activity Transition
│   │           ├── receptores/GeofenceReceiver.kt
│   │           ├── receptores/TransicionReceiver.kt
│   │           ├── receptores/ArranqueReceiver.kt   # re-registra geofences tras reiniciar
│   │           ├── trabajo/CapturaPeriodicaWorker.kt
│   │           └── buffer/BufferNativo.kt           # SQLite nativo; Dart lo drena
│   ├── lib/
│   │   ├── main.dart / main_dev.dart  # entrada por flavor
│   │   ├── app/                       # router, tema, inyección de dependencias
│   │   ├── core/                      # config, reloj, errores, BUILD_SHA
│   │   ├── dominio/
│   │   │   ├── modelos/               # Zona, Categoria, Recurso, Recomendacion
│   │   │   ├── eventos/               # sobre + payloads (validados contra contracts/)
│   │   │   └── referencia_local.dart  # MFU zona × franja sin conexión
│   │   ├── datos/
│   │   │   ├── local/                 # drift: outbox, historial, caché
│   │   │   ├── nativo/captura_channel.dart
│   │   │   └── remoto/
│   │   │       ├── publicador_eventos.dart          # outbox → fn_publicar_evento
│   │   │       ├── recomendaciones_stream.dart      # Realtime filtrado por usuario
│   │   │       ├── catalogo_apps_repository.dart    # Realtime + agrupado de ráfagas de 300 ms
│   │   │       ├── actualizacion_service.dart       # HEREDADO
│   │   │       └── descarga_apk.dart                # HEREDADO
│   │   ├── servicios/                 # sincronizador, ciclo de vida, referencia local
│   │   └── ui/
│   │       ├── onboarding/            # consentimiento granular, permisos guiados
│   │       ├── zonas/                 # "guardar zona aquí" + radio
│   │       ├── inicio/                # ADAPTACIÓN visible: 3 tarjetas, explicación, feedback
│   │       ├── historial/
│   │       ├── privacidad/            # pausar, revocar, borrar, exportar
│   │       └── demo/                  # inyector de contexto (origen: simulado)
│   └── test/                          # unidad, widget, contratos
│
├── backend/                           # Python, workspace de uv
│   ├── pyproject.toml
│   ├── comun/contextapp_comun/        # compartido (no es un servicio)
│   │   ├── sobre.py                   # CloudEvents + validación contra contracts/
│   │   ├── bus.py                     # aio-pika: publicar/consumir, reintentos, DLQ
│   │   ├── idempotencia.py            # registro de ids ya procesados
│   │   ├── observabilidad.py          # logs con correlationid + métricas Prometheus
│   │   └── salud.py                   # /salud y /metricas
│   ├── features/contextapp_features/  # COMPARTIDO por ml/ y contexto/ (evita training-serving skew)
│   ├── relay/                         # outbox de Supabase ↔ RabbitMQ (bidireccional)
│   ├── contexto/                      # PROCESAMIENTO
│   │   ├── contexto_svc/{consumidor.py, preparador.py, franjas.py}
│   │   ├── tests/
│   │   └── Dockerfile
│   ├── prediccion/                    # DECISIÓN (1/2)
│   │   └── prediccion_svc/{consumidor.py, predictor.py, referencias.py, registro_modelos.py}
│   ├── recomendaciones/               # DECISIÓN (2/2) + ADAPTACIÓN
│   │   └── recomendaciones_svc/{consumidor.py, selector.py, politica_adaptativa.py,
│   │                            bandit.py, enfriamiento.py, explicador.py}
│   ├── historial/                     # event store + métricas operativas y predictivas
│   ├── lanzador_fase1.py              # Fase 1: los 4 consumidores en un proceso
│   └── tests_integracion/             # flujo completo + resiliencia (apagar un servicio)
│
├── ml/
│   ├── contextapp_ml/
│   │   ├── extraccion.py              # event store → parquet (datos fuera de git)
│   │   ├── etiquetado.py              # categoría dominante en [t, t+15)
│   │   ├── referencias.py             # MFU, MRU, MFU zona × franja
│   │   ├── entrenar.py                # HGB + calibración → publica ModeloActualizado
│   │   ├── evaluar.py                 # F1 macro, por clase, top-2, leave-one-user-out
│   │   └── ablacion.py                # A vs B por usuario
│   ├── lsapp/                         # validación del pipeline con datos públicos
│   ├── notebooks/                     # exploración (no producción)
│   └── reportes/                      # métricas y figuras versionadas
│
├── supabase/
│   ├── migrations/0001…0009_*.sql
│   ├── tests/01…05_*.sql + ejecutar.sh   # HEREDADO: ROLLBACK
│   └── README.md
│
├── infra/
│   ├── docker-compose.fase1.yml       # rabbitmq, postgres-servicios, relay, backend, prometheus, grafana
│   ├── docker-compose.fase2.yml       # un contenedor + una BD por servicio
│   ├── rabbitmq/definitions.json      # exchange, colas quorum, DLX
│   ├── prometheus/prometheus.yml
│   └── grafana/provisioning/          # paneles: operativo, predictivo, captura
│
└── docs/
    ├── PLAN.md                        # este documento
    ├── ARQUITECTURA.md
    ├── BUENAS_PRACTICAS.md            # HEREDADO + secciones nuevas
    ├── EVENTOS.md                     # catálogo generado desde contracts/
    ├── PRIVACIDAD.md                  # Ley 29733: bases, derechos, retención, incidentes
    ├── RECOLECCION.md                 # protocolo y guía de batería por marca
    └── adr/                           # una decisión por archivo, con su fuente
        ├── 0001-supabase-entrada-rabbitmq-bus.md
        ├── 0002-cloudevents.md
        ├── 0003-ubicacion-como-hipotesis.md
        └── …
```

---

## 12. Entorno de desarrollo en VS Code

### 12.1 Instalación en Windows

| Componente | Detalle |
|---|---|
| Flutter | Flutter SDK (canal estable) |
| Android | JDK 17 + Android SDK *command-line tools* (sin el IDE Android Studio); `adb` por USB o Wi-Fi |
| Contenedores | Docker Desktop con WSL2 |
| Python | `uv` (gestiona versiones de Python y el workspace) |
| Base de datos | Supabase CLI |
| Control de versiones | Git + GitHub CLI (opcional) |
| Espacio en disco | La caché de Gradle supera los 4 GB. Si `C:` tiene poco espacio, llevar las cachés a otro disco con las variables de usuario `GRADLE_USER_HOME`, `PUB_CACHE`, `UV_CACHE_DIR` y `UV_PYTHON_INSTALL_DIR`, y la imagen de Docker Desktop con *Settings → Resources → Advanced → Disk image location* |

### 12.2 Extensiones recomendadas (`.vscode/extensions.json`)

Dart · Flutter · Kotlin (fwcd) · Python · Pylance · Ruff · Docker · YAML · GitHub Actions · PostgreSQL (Microsoft) · Markdown Preview Mermaid Support · REST Client

> **Limitación conocida:** el soporte de Kotlin en VS Code es básico (autocompletado limitado). Se compensa manteniendo la capa nativa pequeña y con responsabilidades claras; la compilación la hace Gradle a través de `flutter run`.

### 12.3 Workspace multi-root

`contextapp.code-workspace` declara como carpetas raíz `mobile`, `backend`, `ml`, `supabase`, `infra`, `contracts` y `docs`, de modo que cada una use su propio SDK o intérprete sin conflictos.

### 12.4 Tareas (`.vscode/tasks.json`)

| Tarea | Acción |
|---|---|
| `Fase 1: levantar` | `docker compose -f infra/docker-compose.fase1.yml up -d` |
| `Fase 2: levantar` | `docker compose -f infra/docker-compose.fase2.yml up -d` |
| `Flutter: run dev` | `flutter run --flavor dev -t lib/main_dev.dart` |
| `Pruebas: todo` | `flutter test` + `uv run pytest` + `supabase/tests/ejecutar.sh` |
| `ML: entrenar` | `uv run python -m contextapp_ml.entrenar` |

---

## 13. Buenas prácticas heredadas y nuevas

### 13.1 Heredadas del proyecto anterior

| Práctica | Aplicación en ContextApp |
|---|---|
| **Cada push es una actualización** | `apk.yml` compila por rama y *flavor*, publica la *release* y avisa en `app_config`; los celulares muestran "Actualizar" al abrir o volver de segundo plano |
| **Firma fija** | Keystore fuera de git; todas las APK de una rama comparten firma |
| **Supabase es la fuente de verdad** | Catálogo de apps, recomendaciones, política y consentimientos viven en Supabase |
| **Realtime con agrupado de ráfagas** | `catalogo_apps` y `recomendaciones`; ventana de 300 ms antes de releer |
| **El celular nunca es autoridad** | La identidad sale de `auth.uid()`; la `service_role` solo existe en el runner de CI y en el `.env` de la PC |
| **Pruebas SQL con ROLLBACK** | Cada regla de negocio en SQL entra con su prueba en `supabase/tests/` |
| **Keepalive** | `supabase-keepalive.yml` se mantiene aunque la recolección genere tráfico diario |

### 13.2 Nuevas

| Práctica | Por qué |
|---|---|
| **Contratos primero** | Ningún productor o consumidor se implementa sin su JSON Schema y sus ejemplos en `contracts/` |
| **Servicios que no se importan entre sí** | Solo se comunican por eventos; es lo que hace barata la Fase 2 |
| **Consumidores idempotentes** | RabbitMQ entrega al menos una vez |
| **Features en un solo paquete** | Entrenamiento y producción calculan lo mismo |
| **Pruebas contra infraestructura real** | La integración en CI levanta RabbitMQ y Postgres reales, no *mocks* |
| **Prueba de resiliencia** | Apagar `prediccion`, publicar eventos, reiniciarlo y verificar que no se perdió ninguno |
| **Rama `recoleccion` intocable** | Solo recibe *merges* revisados; protege el dataset |
| **ADR por decisión** | Cada decisión relevante queda documentada con su fuente |

### 13.3 Checklist antes de cada *pull request*

- [ ] ¿La función nueva que escribe en Supabase confía en algo que mandó el celular? Si sí, recalcularlo o validarlo en el servidor.
- [ ] ¿El evento nuevo tiene su JSON Schema y ejemplos válidos e inválidos en `contracts/`?
- [ ] ¿El consumidor nuevo es idempotente, respeta la marca de borrado (§10.1) y tiene su cola con DLQ en `definitions.json`?
- [ ] ¿La regla de negocio nueva en SQL tiene su prueba en `supabase/tests/`?
- [ ] ¿La feature nueva vive en `contextapp_features` y no duplicada en dos lugares?
- [ ] ¿El cambio puede romper la rama `recoleccion`? Si sí, probarlo primero en el *flavor* `dev`.
- [ ] ¿Faltan secretos en GitHub? Ver la tabla del README.

---

## 14. Equipo, responsabilidades e interfaces

### 14.1 Correspondencia con el entregable anterior

| Integrante | Rol en el entregable anterior | Rol en ContextApp |
|---|---|---|
| **Elvis Arboleda** | Base de datos, motor de reglas, autenticación; backend, Supabase, keepalive, CI/CD de APK | Plataforma, eventos y DevOps + **motor de reglas adaptativo** |
| **Steven Cadillo** | Frontend e integración con la cámara | App Flutter y **captura nativa en Kotlin** (permisos sensibles, APIs de Android) |
| **Juan Medina** | Modelo de emociones | Modelo de predicción, features compartidas, contexto y evaluación |

### 14.2 Responsabilidades (un dueño de punta a punta por servicio)

| Integrante | Carpetas y servicios a cargo | Entregables clave |
|---|---|---|
| **Elvis** | `supabase/` (Auth, RLS, migraciones, pruebas SQL), `relay/`, `recomendaciones/` (política adaptativa, bandit, enfriamiento, explicador), `backend/comun/`, `infra/`, `.github/workflows/` | Outbox → RabbitMQ funcionando; CI con *flavors*; motor de reglas; plantilla de la Fase 2 |
| **Steven** | `mobile/` completo: Kotlin (`captura/`, `receptores/`, `trabajo/`, `buffer/`) y Dart (dominio, outbox local, Realtime, UI, onboarding, privacidad, modo demo) | App recolectora estable en la semana 2; tarjetas con retroalimentación; controles de privacidad |
| **Juan** | `ml/`, `backend/features/`, `contexto/`, `prediccion/`, `historial/`, paneles predictivos y de cobertura en Grafana, `docs/PRIVACIDAD.md` | Pipeline validado con LSApp; modelos A y B; informe de evaluación y ablación |
| **Compartido** | `contracts/` (cambios con aprobación de otro integrante), `docs/adr/` | Contratos v1 en la semana 1 |

**Razones de la asignación:**

- `recomendaciones/` es en esencia un motor de reglas alimentado por eventos, el mismo tipo de trabajo que Elvis hizo antes.
- `contexto/` y `historial/` van con Juan porque calculan y guardan lo que el modelo usa: las features de producción y el event store del que salen los datos de entrenamiento.
- Steven queda dedicado al móvil, que es el **camino crítico** del proyecto.
- En la Fase 2, **cada dueño migra sus propios servicios** sobre la plantilla de Elvis, para que la migración no recaiga en una sola persona.

### 14.3 Interfaces entre integrantes

| De → A | Qué se entrega | Contrato |
|---|---|---|
| Steven → Juan | Contexto y uso capturados | `contexto.actualizado.v1`, `uso.registrado.v1` |
| Juan → Elvis | Categoría con probabilidades calibradas y referencias en modo sombra | `categoria.predicha.v1` |
| Elvis → Steven | Hasta 3 recursos, explicación y vencimiento | `recomendacion.disponible.v1` (tabla `recomendaciones` + Realtime) |
| Steven → Elvis | Interacción del usuario | `recomendacion.mostrada/aceptada/descartada.v1` |
| Elvis → todos | Identidad, consentimiento y revocación | `fn_publicar_evento`, `consentimiento.cambiado.v1` |

Con los contratos acordados, cada uno avanza en paralelo usando los *fixtures* de `contracts/ejemplos/`, sin esperar a que el otro termine.

### 14.4 Dependencias críticas

1. **La recolección de la semana 2 depende de Elvis y Steven a la vez.** Steven entrega la captura; Elvis, los *flavors* en el CI y `fn_publicar_evento`. Para no bloquearse, el buffer nativo y el outbox local guardan todo aunque Supabase no esté listo, y se sincroniza en cuanto lo esté. Lo único que no puede retrasarse es que la app esté instalada y capturando en los tres celulares.
2. **Concentración de conocimiento en la plataforma.** Mitigación: un ADR por decisión, la tarea `Fase 1: levantar` para arrancar el backend con un clic, y una sesión en la semana 6 en la que Steven o Juan levantan todo el entorno desde cero siguiendo solo el README.

---

## 15. Cronograma

Supuesto: 10 semanas hasta la presentación final. La **recolección de datos corre de forma continua desde la semana 2 hasta la 9**.

| Semana | Elvis | Steven | Juan | Hito |
|---|---|---|---|---|
| 1 | Repo, workspace, CODEOWNERS, CI heredado con *flavors*, proyecto `contextapp-dev`, migraciones 0001–0005 | Spike de captura en los 3 celulares (UsageStats, geofence, transición, batería por marca) | Pipeline con LSApp: etiquetado y referencias | Contratos v1; informe de factibilidad |
| 2 | `fn_publicar_evento` con consentimiento y `recibidoen`, `app_config`, keepalive de ambos proyectos | **App recolectora en la rama `recoleccion`** | `contextapp_features` sin fuga; esquema de `historial/` | **Arranca la recolección** |
| 3 | Relay bidireccional (*pooler* en modo sesión, barrido del outbox); RabbitMQ con DLQ | Outbox local, sincronizador; uso publicado antes de pedir recomendación | `contexto/` con `usoConocidoHasta` | Primera revisión de cobertura |
| 4 | Esqueleto de `recomendaciones/` | UI de tarjetas, Realtime, referencia local; `latenciaMs` | `prediccion/` en modo sombra; `historial/` | **Flujo completo con referencias** |
| 5 | Motor de reglas: abstención y enfriamiento; barrido de expiración | Retroalimentación y controles al estilo Pixel | Modelo v1 con calibración temporal, evaluación temporal | Primer informe de métricas |
| 6 | Bandit por (usuario, recurso), explicador; prueba de resiliencia; Grafana operativo | Pulido de UX; sesión de levantamiento desde cero | Ablación A vs. B por usuario | **Entrega de la Fase 1 (EDA)** |
| 7 | Plantilla de la Fase 2; migración de `relay/` y `recomendaciones/`; marca de borrado en los servicios | Privacidad: revocar, borrar, exportar | Migración de `contexto/`, `prediccion/`, `historial/` | — |
| 8 | Health checks, réplicas de `prediccion` con cola propia para `modelo.actualizado`; pruebas de integración | Modo demo (`origen: simulado`) | *Leave-one-user-out*; recarga en caliente | **Entrega de la Fase 2** |
| 9 | Pruebas de carga | Encuesta de utilidad a los tres usuarios | Reentrenamiento final; métricas de uso real | Fin de la recolección |
| 10 | Documentación de arquitectura | Ensayo de la demo y del reto en vivo | Informe final de métricas | **Presentación final** |

### Actividades previas exigidas por la propuesta

| Actividad de la propuesta | Cuándo | Responsable | Evidencia |
|---|---|---|---|
| 1. Entrevistar a los usuarios | Semana 1 | Todos | Notas en `docs/` sobre qué recomendaciones son útiles y cuándo molestan |
| 2. Definir las categorías | Semana 1 | Juan | Tabla `catalogo_apps` + regla para apps de doble uso |
| 3. Verificar la captura | Semana 1 | Steven | Informe de factibilidad por marca de celular |
| 4. Diseñar las etiquetas | Semana 1–2 | Juan | `etiquetado.py` + sección 9.4 |
| 5. Recoger un piloto | Semana 2–3 | Todos | Panel de cobertura de captura |
| 6. Crear la referencia básica | Semana 1–4 | Juan | `referencias.py` (MFU, MRU, MFU zona × franja) |
| 7. Prototipos de interfaz | Semana 3–4 | Steven | Tarjetas fáciles de entender y de rechazar |

---

## 16. Criterios de éxito

| Métrica | Meta |
|---|---|
| F1 macro del modelo | Superar a las tres referencias (idealmente por 5 puntos o más), con resultado por categoría |
| Ablación del GPS | Reportar la diferencia A vs. B por usuario, sea positiva o no |
| Tasa de aceptación | ≥ 30 % |
| Utilidad percibida | ≥ 3,5 / 5 en la encuesta final |
| Latencia contexto → recomendación | p95 < 2 s medido en el celular (referencia de la Sesión 2) |
| Eventos perdidos al caer un servicio | 0 |
| Cobertura de captura | ≥ 80 % de ventanas esperadas por usuario y día |

---

## 17. Riesgos y mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Pocos datos reales | Media | Alto | Recolección desde la semana 2; rama `recoleccion` protegida; panel de cobertura |
| El fabricante del celular mata procesos en segundo plano | Alta | Alto | Guía por marca; geofence y transición como disparadores; buffer nativo |
| Un bug de desarrollo rompe la captura o ensucia el dataset | Media | Alto | *Flavors* `recoleccion`/`dev` con apps separadas y proyectos de Supabase separados |
| Desbalance de clases (mucha "comunicación") | Alta | Medio | F1 macro, `class_weight="balanced"`, reporte por clase |
| La ubicación no aporta | Alta | Bajo | Se plantea como hipótesis; el resultado negativo también es un hallazgo |
| Arranque en frío | Media | Medio | Referencias hasta tener N días; modelo global con el usuario como feature |
| La PC no está encendida | Media | Medio | Referencia local en el celular; el relay publica lo pendiente del outbox al volver; vencimiento de contextos al procesar el atraso |
| Divergencia entre features de entrenamiento y producción | Media | Alto | Paquete único `contextapp_features`; uso publicado antes de cada recomendación; desfase visible en Grafana |
| Relojes del celular y de la PC desfasados | Media | Medio | Cortes y borrados con `recibidoen`; latencia de punta a punta medida en el celular |
| Eventos en tránsito recrean datos borrados | Baja | Alto | Marca de borrado por usuario en cada servicio (§10.1) |
| Reto técnico del profesor en la presentación | Alta | Medio | Ventana, categorías, umbral y enfriamiento **parametrizados** en configuración |
| La demo en el aula no tiene contexto variado | Alta | Medio | Modo demo que inyecta contextos marcados `origen: simulado` |
| Ausencia del dueño de la plataforma | Baja | Alto | ADRs, tarea de un clic, sesión de levantamiento desde cero |

---

## 18. Trazabilidad: decisión → fuente

| # | Regla de negocio / decisión | Fuente principal | Tipo |
|---|---|---|---|
| 1 | Capturar uso con UsageStatsManager y `ACTIVITY_RESUMED/PAUSED`, con permiso concedido en Ajustes | Android: `UsageStatsManager`, `UsageEvents.Event` | Oficial |
| 2 | Persistir eventos propios (el sistema guarda poco historial y devuelve `null` antes del primer desbloqueo tras reiniciar) | Referencia de `UsageStatsManager.queryEvents` | Oficial |
| 3 | No pedir `QUERY_ALL_PACKAGES`; usar `<queries>` | Android *Package visibility filtering*; Play Console Help 10158779 | Oficial y política |
| 4 | Tabla propia paquete → categoría | Android: `ApplicationInfo`, `android:appCategory` | Oficial |
| 5 | Pocas zonas, radio ≥ 100–150 m, *dwell*; latencia de minutos | Android *Create and monitor geofences* | Oficial |
| 6 | `ACCESS_BACKGROUND_LOCATION` con divulgación destacada | Guía de geofencing; política de ubicación de Google Play | Oficial y política |
| 7 | Movimiento con Activity Transition API | Android *Detect when users start or end an activity* | Oficial |
| 8 | Disparar por eventos y no por *polling* < 15 min | `PeriodicWorkRequest.MIN_PERIODIC_INTERVAL_MILLIS`; Doze/App Standby | Oficial |
| 9 | Solo Android | Documentación del plugin `usage_stats`; Screen Time de Apple | Oficial / técnica |
| 10 | Etiqueta: categoría dominante en 15 min; agrupar eventos < 1 min | Aliannejadi et al. (2021); arXiv 2303.04744 | Precedente (decisión de diseño) |
| 11 | División temporal por usuario; evitar fuga de datos | TGT (arXiv 2502.16957); Kaufman et al. (2012); Bergmeir y Benítez (2012) | Académico |
| 12 | F1 macro y por clase | Sokolova y Lapalme (2009); Zhang et al. (2024) | Académico |
| 13 | Referencias MFU, MRU, MFU zona × franja | Parate et al. (2013); STAP (2026); MISApp (2026) | Académico |
| 14 | Ubicación como hipótesis de ganancia pequeña | Parate et al. (2013); Liao et al. (2013); Huang et al. (2012) | Académico |
| 15 | Modelo global con el usuario como feature | Xia et al., DeepApp (2020) | Académico |
| 16 | Abstención bajo un umbral de confianza | Chow (1970); Geifman y El-Yaniv (2017); Amershi et al. (2019) G10 | Académico / HCI |
| 17 | Enfriamiento y límite de frecuencia | Pielot et al. (2014); Mehrotra et al. (2016); Amershi G12 | HCI |
| 18 | Momento oportuno (apertura, desbloqueo) | Fischer et al. (2011); Parate et al. (2013) | HCI |
| 19 | Máximo 3 sugerencias, rechazo fácil, "no sugerir" | Pixel Launcher; Amershi G8 | Industria / HCI (decisión de diseño) |
| 20 | Explicación breve por sugerencia | Baltrunas et al., Frappe (2015); Amershi G11 | Académico / HCI |
| 21 | Thompson sampling para ordenar recursos | Li et al. (2010); literatura de *bandits* contextuales | Académico |
| 22 | Consentimiento granular, registrado y revocable | Ley 29733, arts. 5 y 13.5; D.S. 016-2024-JUS, arts. 2–10 | Normativo |
| 23 | Informar sobre perfiles y decisiones automatizadas | D.S. 016-2024-JUS, arts. III.11, 6.1, 86.4 y 87 | Normativo |
| 24 | Borrar historial, exportar, desactivar personalización | D.S. 016-2024-JUS, arts. 69, 76 y 82; RGPD arts. 17 y 22 | Normativo |
| 25 | Seudonimización y minimización | Ley 29733, arts. 2.15, 7 y 8; Reglamento art. 41; RGPD arts. 4(5), 5(1)(c), 25 | Normativo |
| 26 | Procedimiento de incidentes | D.S. 016-2024-JUS, art. 34 | Normativo |
| 27 | Eventos CloudEvents con `correlationid` | CloudEvents 1.0 (CNCF); Hohpe y Woolf (2003) | Estándar |
| 28 | Outbox y consumidores idempotentes | Richardson, microservices.io | Patrón |
| 29 | DLQ en RabbitMQ | Documentación de RabbitMQ, *Dead Letter Exchanges* | Oficial |
| 30 | Event store como fuente de verdad del historial | Fowler, *Event Sourcing* (2005) | Patrón |
| 31 | Monolito modular → *strangler fig* → BD por servicio | Fowler (2004, 2015); Newman (2019); Richardson | Patrón |
| 32 | Pipeline, tipos de adaptación, etapas EDA, granularidad | Material del curso: Sesiones 1, 2, 3.1 y 3.2 | Curso |
| 33 | Relay con barrido del outbox; *pooler* en modo sesión (IPv4, admite `LISTEN`) | Supabase: *Connect to your database* (Supavisor); PostgreSQL: `LISTEN`/`NOTIFY` | Oficial |
| 34 | Dos proyectos de Supabase (recolección y desarrollo) | Supabase: límites del plan gratuito | Oficial (decisión de diseño) |
| 35 | Hora del servidor (`recibidoen`) en lugar del reloj del celular | Kleppmann (2017), cap. 8: relojes no confiables | Académico |
| 36 | Uso publicado antes de pedir la recomendación; desfase medido | Zinkevich, *Rules of Machine Learning*, reglas 32 y 37 | Industria |
| 37 | Calibración con un tramo temporal reservado | scikit-learn: `CalibratedClassifierCV`, `FrozenEstimator`; Bergmeir y Benítez (2012) | Oficial / Académico |
| 38 | Bandit que empieza por (usuario, recurso) | Chapelle y Li (2011); Li et al. (2010) | Académico (decisión de diseño) |
| 39 | Expiración por barrido periódico | RabbitMQ: *Time-To-Live* y mensajes diferidos (solo con *plugin*) | Oficial |
| 40 | Cola exclusiva por réplica para `modelo.actualizado` | RabbitMQ: *Queues* (exclusivas, *auto-delete*); Hohpe y Woolf: *Publish-Subscribe Channel* | Oficial / Patrón |
| 41 | Marca de borrado contra eventos en tránsito | D.S. 016-2024-JUS, arts. 69 y 76; RGPD art. 17 | Normativo (decisión de diseño) |

---

## 19. Referencias

### Predicción de uso de apps y recomendación contextual

- Aliannejadi, M., Zamani, H., Crestani, F. y Croft, W. B. (2021). Context-aware target apps selection and recommendation for enhancing personal mobile assistants. *ACM Transactions on Information Systems*. (Dataset LSApp.)
- Baltrunas, L., Church, K., Karatzoglou, A. y Oliver, N. (2015). Frappe: Understanding the usage and perception of mobile app recommendations in-the-wild. arXiv:1505.03014.
- Huang, K., Zhang, C., Ma, X. y Chen, G. (2012). Predicting mobile application usage using contextual information. *UbiComp '12*, 1059–1065. doi:10.1145/2370216.2370442
- Keshet, J. et al. (2015). Context-based prediction of app usage. arXiv:1512.07851.
- Liao, Z.-X., Li, S.-C., Peng, W.-C. y Yu, P. S. (2013). On the feature discovery for app usage prediction in smartphones. *IEEE ICDM*.
- Parate, A., Böhmer, M., Chu, D., Ganesan, D. y Marlin, B. M. (2013). Practical prediction and prefetch for faster access to applications on mobile phones. *UbiComp '13*, 275–284. doi:10.1145/2493432.2493490
- Shin, C., Hong, J.-H. y Dey, A. K. (2012). Understanding and prediction of mobile application usage for smart phones. *UbiComp '12*, 173–182.
- Xia, T. et al. (2020). DeepApp: Predicting personalized smartphone app usage via context-aware multi-task learning. *ACM TIST*, 11(6). doi:10.1145/3408325
- Yan, T., Chu, D., Ganesan, D., Kansal, A. y Liu, J. (2012). Fast app launching for mobile devices using predictive user context (FALCON). *MobiSys '12*, 113–126.
- Yu, D., Li, Y., Xu, F., Zhang, P. y Kostakos, V. (2018). Smartphone app usage prediction using points of interest. *Proc. ACM IMWUT*, 1(4), art. 174.
- Zhang, Y. et al. (2024). Optimizing smartphone app usage prediction: A click-through rate ranking approach. *KDD '24*, 6281–6290. doi:10.1145/3637528.3671567
- Zhao, S. et al. (2019). AppUsage2Vec: Modeling smartphone app usage for prediction. *IEEE ICDE*, 1322–1333.
- STAP: A shuffle-tokenized app predictor with ultra-long context for mobile app prediction (2026). *Expert Systems with Applications*.
- MISApp: Multi-hop intent-aware session graph learning for next app prediction (2026). arXiv:2603.21653.
- Atten-Transformer / TGT (2025). arXiv:2502.16957.

### Evaluación y aprendizaje automático

- Bergmeir, C. y Benítez, J. M. (2012). On the use of cross-validation for time series predictor evaluation. *Information Sciences*.
- Chapelle, O. y Li, L. (2011). An empirical evaluation of Thompson sampling. *NeurIPS*.
- Chow, C. K. (1970). On optimum recognition error and reject tradeoff. *IEEE Transactions on Information Theory*.
- Geifman, Y. y El-Yaniv, R. (2017). Selective classification for deep neural networks. *NeurIPS*.
- Kaufman, S., Rosset, S., Perlich, C. y Stitelman, O. (2012). Leakage in data mining: Formulation, detection, and avoidance. *ACM TKDD*.
- Li, L., Chu, W., Langford, J. y Schapire, R. E. (2010). A contextual-bandit approach to personalized news article recommendation. *WWW '10*.
- Sokolova, M. y Lapalme, G. (2009). A systematic analysis of performance measures for classification tasks. *Information Processing & Management*.
- scikit-learn. *Probability calibration* (`CalibratedClassifierCV`) y `sklearn.frozen.FrozenEstimator`.
- Zinkevich, M. *Rules of Machine Learning: Best Practices for ML Engineering*. Google.

### Interacción humano–computadora y notificaciones

- Amershi, S. et al. (2019). Guidelines for human-AI interaction. *CHI '19*.
- Fischer, J. E. et al. (2011). Investigating episodes of mobile phone activity as indicators of opportune moments to deliver notifications. *MobileHCI '11*.
- Horvitz, E. (1999). Principles of mixed-initiative user interfaces. *CHI '99*.
- Mehrotra, A., Pejovic, V., Vermeulen, J., Hendley, R. y Musolesi, M. (2016). My phone and me: Understanding people's receptivity to mobile notifications. *CHI '16*. doi:10.1145/2858036.2858566
- Pielot, M., Church, K. y de Oliveira, R. (2014). An in-situ study of mobile phone notifications. *MobileHCI '14*.
- Pielot, M., Vradi, A. y Park, S. (2018). Dismissed! A detailed exploration of how mobile phone users handle push notifications. *MobileHCI '18*. doi:10.1145/3229434.3229445

### Documentación oficial de Android y Google Play

- Android Developers. `UsageStatsManager` y `UsageEvents.Event`.
- Android Developers. *Package visibility filtering on Android*.
- Android Developers. `ApplicationInfo` y elemento `<application>` (`android:appCategory`).
- Android Developers. *Create and monitor geofences*.
- Android Developers. *Detect when users start or end an activity* (Activity Recognition Transition API).
- Android Developers. WorkManager: `PeriodicWorkRequest`.
- Google Play Console Help. *Use of the broad package (App) visibility (QUERY_ALL_PACKAGES) permission* (respuesta 10158779).

### Normativa

- Congreso de la República del Perú. Ley N.° 29733, Ley de Protección de Datos Personales.
- Ministerio de Justicia y Derechos Humanos. Decreto Supremo N.° 016-2024-JUS, Reglamento de la Ley N.° 29733 (publicado el 30/11/2024; vigente desde el 30/03/2025).
- Unión Europea. Reglamento (UE) 2016/679, Reglamento General de Protección de Datos.

### Arquitectura

- CNCF. *CloudEvents Specification* v1.0.
- Fowler, M. (2004). *StranglerFigApplication*.
- Fowler, M. (2005). *Event Sourcing*.
- Fowler, M. (2015). *MonolithFirst*.
- Hohpe, G. y Woolf, B. (2003). *Enterprise Integration Patterns*. Addison-Wesley.
- Kleppmann, M. (2017). *Designing Data-Intensive Applications*. O'Reilly.
- Newman, S. (2019). *Monolith to Microservices*. O'Reilly.
- RabbitMQ. *Dead Letter Exchanges*, *Quorum Queues*, *Queues* y *Time-To-Live and Expiration*.
- Richardson, C. *microservices.io*: Transactional Outbox, Idempotent Consumer, Database per Service.
- Supabase. *Connect to your database* (Supavisor: modos sesión y transacción) y *Pricing* (plan gratuito).

### Material del curso

- Sesión 1: Sistemas y software adaptativo.
- Sesión 2: Arquitectura de software y sistemas integrados.
- Sesión 3.1: Arquitectura orientada a eventos.
- Sesión 3.2: Arquitectura orientada a servicios y microservicios.
- Taller 0001: Pipeline adaptativo obligatorio.

---

## 20. Historial de cambios

### v1.1 — revisión de la semana 1 (2026-10-03)

Propuesta por Elvis tras armar la estructura del repositorio. Los cambios que tocan las áreas de Steven y Juan requieren su visto bueno en el *pull request*.

| # | Problema en la v1.0 | Cambio | Secciones | Afecta a |
|---|---|---|---|---|
| 1 | El relay dependía solo de `LISTEN/NOTIFY`; con la PC apagada, las notificaciones se pierden. La conexión directa a Supabase es solo IPv6 en el plan gratuito | Barrido de `publicado_en IS NULL` al arrancar y cada minuto; conexión por el *pooler* en modo sesión | 4, 5.1, 5.2, 7 | Elvis |
| 2 | `contexto.q` no recibía `uso.registrado`, necesario para la última categoría y los minutos desde el último uso | Agregado a sus *bindings* | 6.2, 6.3 | Juan |
| 3 | `recomendacion.*` hacía que `recomendaciones` consumiera sus propios eventos | Las tres interacciones enlazadas por nombre | 6.3 | Elvis |
| 4 | Desfase de datos entre entrenamiento y producción: en vivo, el uso puede llegar con más de 15 min de atraso | La app publica el uso pendiente antes de pedir la recomendación; `usoConocidoHasta` y desfase en Grafana; plan B: features según `recibidoen` | 5.3, 9.5 | Steven, Juan |
| 5 | El *flavor* `dev` escribía en el mismo Supabase que el dataset | Segundo proyecto `contextapp-dev` | 4, 7, 9.3 | Elvis, Steven |
| 6 | El corte de 120 s y la latencia comparaban el reloj del celular con el de la PC | Extensión `recibidoen` (hora de Supabase); latencia de punta a punta medida en el celular (`latenciaMs`) | 4, 5.4, 6.1, 9.7, 16 | Todos |
| 7 | En la Fase 2, con varias réplicas, solo una recibiría `modelo.actualizado` | Cola exclusiva por réplica y carga del modelo vigente al arrancar | 5.5, 6.3 | Juan |
| 8 | Una Beta por (usuario, zona, franja, recurso) tendría muy pocos datos | Empezar por (usuario, recurso) y refinar con un mínimo de exposiciones | 8 | Elvis |
| 9 | `CalibratedClassifierCV` por defecto no respeta el orden temporal | Calibrar con un tramo temporal reservado (`FrozenEstimator`) | 4, 9.6 | Juan |
| 10 | RabbitMQ no tiene mensajes diferidos nativos: `recomendacion.expirada` no se dispara sola | Barrido periódico en `recomendaciones` | 5.4, 6.2, 6.3 | Elvis |
| 11 | Tras borrar el historial, los eventos aún en las colas podían recrear los datos | Marca de borrado por usuario en cada servicio | 6.2, 7, 10.1 | Todos |
| 12 | Decía que UsageStats devuelve `null` con cada bloqueo de pantalla | Solo antes del primer desbloqueo tras reiniciar | 4, 18 | Steven |
| 13 | El volumen se calculaba con 4 semanas, pero la recolección dura 8 | ≈ 10 700 ventanas (≈ 5 400 con etiqueta) | 9.2 | Juan |

También se agregaron `.github/CODEOWNERS` (§11), la nota sobre espacio en disco (§12.1), los riesgos nuevos (§17) y las fuentes 33–41 (§18).

### v1.0

Versión inicial de planeación.
