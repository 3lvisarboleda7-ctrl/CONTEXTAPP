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

### Diferencias con el PLAN §6.3 (a confirmar por el equipo)

1. **`contexto.q` también recibe `uso.registrado`.** `ContextoPreparado` incluye "última categoría usada" y "minutos desde el último uso" (§9.5); sin el uso, `contexto` no puede calcularlos sin una llamada síncrona a `historial`.
2. **`contexto.q` recibe `consentimiento.cambiado` e `historial.eliminado`**, porque el catálogo (§6.2) dice que los consumen "todos" y `contexto` guardará una proyección por usuario.
3. **`recomendaciones.q` enlaza los tres eventos de interacción por nombre** en lugar de `recomendacion.*`. El comodín también captura `recomendacion.disponible` y `recomendacion.expirada`, que publica el propio servicio, así que se consumiría sus propios eventos.

### Pendiente para la Fase 2

`modelo.actualizado` está enlazado a `prediccion.q`. Con varias réplicas de `prediccion` (§5.5), una cola compartida reparte los mensajes entre réplicas y **solo una recargaría el modelo**. En la Fase 2 cada réplica debe declarar su propia cola exclusiva (*auto-delete*) enlazada a `modelo.actualizado`.
