# infra/ — la PC del equipo

**Dueño:** Elvis.

Todo lo que corre en la PC con Docker Desktop (WSL2). La PC solo hace conexiones **de salida** (a Supabase); ningún puerto se expone fuera de `127.0.0.1`.

```
infra/
├── docker-compose.fase1.yml      # RabbitMQ, Postgres de servicios, Prometheus, Grafana (+ relay y backend con --profile servicios)
├── docker-compose.fase2.yml      # S8: un contenedor y una BD por servicio
├── .env.example                  # copiar a .env (no se versiona)
├── rabbitmq/
│   ├── definitions.json          # exchanges, colas quorum, DLX, políticas de reintento
│   └── enabled_plugins           # management + prometheus
├── postgres/init/                # esquemas por servicio (se ejecuta al crear el volumen)
├── prometheus/prometheus.yml
└── grafana/
    ├── provisioning/             # datasources y proveedor de paneles
    └── dashboards/               # JSON de paneles: salud del bus (Elvis), cobertura por participante (Elvis y Juan)
```

La infraestructura se conserva de la v1 sin cambios: lo único que cambió con la v2 son los **nombres de las colas y de los esquemas**, porque cambiaron los servicios ([PLAN §17](../docs/PLAN.md#17-estructura-del-repositorio)).

## Uso

```powershell
Copy-Item infra/.env.example infra/.env   # y completar
docker compose -f infra/docker-compose.fase1.yml up -d
```

| Servicio | URL local |
|---|---|
| RabbitMQ (consola) | http://localhost:15672 (vhost `contextapp`) |
| Grafana | http://localhost:3000 (usuario `admin`) |
| Prometheus | http://localhost:9090 |
| Postgres de servicios | `localhost:5433`, base `contextapp_servicios` |

El contenedor `rabbitmq-topologia` importa `definitions.json` por la API HTTP y termina. Si cambias la topología, vuelve a ejecutarlo: `docker compose -f infra/docker-compose.fase1.yml up rabbitmq-topologia`. La importación es idempotente, pero **no borra** lo que ya no está en el archivo: las colas de la v1 (`contexto.q`, `prediccion.q`, `recomendaciones.q`, `historial.q` y sus DLQ) siguen ahí hasta que se eliminen a mano desde la consola o con `rabbitmqctl delete_queue`.

> **`postgres/init/` solo se ejecuta al crear el volumen.** Si ya levantaste la Fase 1 con los esquemas de la v1, los nuevos no aparecen solos. Para aplicarlos sin borrar nada:
>
> ```powershell
> docker compose -f infra/docker-compose.fase1.yml exec -T postgres-servicios `
>   psql -U contextapp -d contextapp_servicios -f /docker-entrypoint-initdb.d/01_esquemas.sql
> ```
>
> Los esquemas viejos (`contexto`, `prediccion`, `recomendaciones`, `historial`) quedan vacíos y se pueden borrar con `drop schema … cascade`. No hay datos de participantes todavía, así que también vale recrear el volumen: `docker compose -f infra/docker-compose.fase1.yml down -v`.

## Topología de RabbitMQ

- Exchange `contextapp.eventos` (*topic*). Routing key = `type` sin prefijo ni versión (`uso.registrado`).
- Una *quorum queue* por consumidor. Reintentos y DLQ se configuran por **política** (`reintentos-<servicio>`), no por argumentos de cola: así el código puede declarar la cola solo con `x-queue-type: quorum` sin chocar (`PRECONDITION_FAILED`) y los límites se cambian sin recrear colas.
- Tras 5 entregas el mensaje va a `contextapp.dlx` (*direct*) → `<servicio>.dlq`, con `dead-letter-strategy: at-least-once` (requiere `overflow: reject-publish`) para no perder mensajes al moverlos a la DLQ.

| Cola | Bindings |
|---|---|
| `ingesta.q` | `sesion.iniciada`, `sesion.terminada`, `uso.registrado`, `ubicacion.muestreada`, `movimiento.cambiado`, `simulacro.iniciado`, `simulacro.terminado` |
| `calidad.q` | `uso.registrado`, `sesion.iniciada`, `sesion.terminada` |
| `paradas.q` | `ubicacion.muestreada` |
| `registro.q` | (solo los comunes) |
| `adaptacion.q` | `riesgo.evaluado`, `riesgo.confirmado` |
| `relay.salida.q` | `modelo.publicado`, `calidad.alerta` |

Las cinco colas de servicio reciben además `consentimiento.cambiado` y `participante.retirado`, que en [PLAN §8.3](../docs/PLAN.md#83-catálogo-de-eventos-cloudevents-10-prefijo-peunicontextapp) van a "todos": el primero para dejar de usar un tipo de dato revocado, el segundo como coreografía de borrado.

Dos detalles que no son obvios:

- **`registro.q` no recibe `modelo.publicado`:** es quien lo produce. Suscribirse a su propio evento haría un ciclo. Lo consume el relay, para dejar la fila en la tabla `modelos` que la app lee.
- **Ya no hay una cola con `#`** como la `historial.q` de la v1. En la v2 cada servicio declara los eventos que entiende, y la persistencia completa la hace `ingesta`. Una cola con comodín en un bus donde cualquiera puede publicar acumula mensajes que nadie sabe procesar y termina llenando la DLQ.

### Pendiente para la Fase 2

Con varias réplicas de un consumidor, una cola compartida reparte los mensajes entre réplicas. Para `adaptacion` eso está bien (cada mensaje lo procesa una sola réplica), pero si alguna réplica necesitara recargar el modelo vigente, cada una tendría que declarar su propia cola exclusiva (*auto-delete*) y, al arrancar, leer la versión vigente del registro de modelos.
