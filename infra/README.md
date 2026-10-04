# infra/ — la PC del equipo

**Dueño:** Elvis.

Todo lo que corre en la PC con Docker Desktop (WSL2). La PC solo hace conexiones **de salida** (a Supabase); ningún puerto se expone fuera de `127.0.0.1`.

```
infra/
├── docker-compose.fase1.yml      # RabbitMQ, Postgres de servicios, Prometheus, Grafana (+ relay y backend con --profile servicios)
├── docker-compose.fase2.yml      # semana 7: un contenedor y una BD por servicio
├── .env.example                  # copiar a .env (no se versiona)
├── rabbitmq/
│   ├── definitions.json          # exchanges, colas quorum, DLX, políticas de reintento
│   └── enabled_plugins           # management + prometheus
├── postgres/init/                # esquemas por servicio (se ejecuta al crear el volumen)
├── prometheus/prometheus.yml
└── grafana/
    ├── provisioning/             # datasources y proveedor de paneles
    └── dashboards/               # JSON de paneles: operativo (Elvis), predictivo y cobertura (Juan)
```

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

El contenedor `rabbitmq-topologia` importa `definitions.json` por la API HTTP y termina. Si cambias la topología, vuelve a ejecutarlo: `docker compose -f infra/docker-compose.fase1.yml up rabbitmq-topologia`.

## Topología de RabbitMQ

- Exchange `contextapp.eventos` (*topic*). Routing key = `type` sin prefijo ni versión (`contexto.actualizado`).
- Una *quorum queue* por consumidor. Reintentos y DLQ se configuran por **política** (`reintentos-<servicio>`), no por argumentos de cola: así el código puede declarar la cola solo con `x-queue-type: quorum` sin chocar (`PRECONDITION_FAILED`) y los límites se cambian sin recrear colas.
- Tras 5 entregas el mensaje va a `contextapp.dlx` (*direct*) → `<servicio>.dlq`, con `dead-letter-strategy: at-least-once` (requiere `overflow: reject-publish`) para no perder mensajes al moverlos a la DLQ.

| Cola | Bindings |
|---|---|
| `contexto.q` | `contexto.actualizado`, `uso.registrado`, `consentimiento.cambiado`, `historial.eliminado` |
| `prediccion.q` | `contexto.preparado`, `modelo.actualizado` |
| `recomendaciones.q` | `categoria.predicha`, `recomendacion.mostrada`, `recomendacion.aceptada`, `recomendacion.descartada`, `consentimiento.cambiado`, `historial.eliminado` |
| `historial.q` | `#` |
| `relay.salida.q` | `recomendacion.disponible`, `politica.ajustada` |

Coincide con [PLAN v1.1 §6.3](../docs/PLAN.md#63-topología-en-rabbitmq), donde se explica por qué `contexto.q` recibe `uso.registrado` y por qué `recomendaciones.q` no usa el comodín `recomendacion.*`.

### Pendiente para la Fase 2

`modelo.actualizado` está enlazado a `prediccion.q`. Con varias réplicas de `prediccion`, una cola compartida reparte los mensajes entre réplicas y **solo una recargaría el modelo**. En la Fase 2 cada réplica declara su propia cola exclusiva (*auto-delete*) enlazada a `modelo.actualizado` y, al arrancar, carga la versión vigente desde el registro de modelos (PLAN §6.3).
