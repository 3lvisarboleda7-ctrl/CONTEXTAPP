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
├── respaldos/respaldar.sh        # respaldo diario del histórico (Postgres de servicios)
├── prometheus/prometheus.yml
└── grafana/
    ├── provisioning/             # datasources y proveedor de paneles
    └── dashboards/
        ├── cobertura.json        # el panel que hay que mirar todos los días
        ├── verificar.py          # corre las consultas de los paneles de verdad
        └── verificar.sh
```

La infraestructura se conserva de la v1 sin cambios: lo único que cambió con la v2 son los **nombres de las colas y de los esquemas**, porque cambiaron los servicios ([PLAN §17](../docs/PLAN.md#17-estructura-del-repositorio)).

## Arrancar y parar

**La primera vez**, o después de cambiar `infra/.env`:

```powershell
Copy-Item infra/.env.example infra/.env   # solo la primera vez, y completar
docker compose -f infra/docker-compose.fase1.yml up -d
```

**El día a día**, para retomar y dejar:

```powershell
docker compose -f infra/docker-compose.fase1.yml start   # volver
docker compose -f infra/docker-compose.fase1.yml stop    # dejar
```

| Comando | Qué hace |
|---|---|
| `stop` / `start` | Para y arranca los contenedores conservándolo todo. Es lo normal |
| `up -d` | Los **crea** si no existen, o los **recrea** si cambió el compose o `.env` |
| `down` | Borra los contenedores. **Conserva los volúmenes**: no se pierden datos |
| `down -v` | Borra también los volúmenes. **Esto sí borra todo** |

> **Si cambias una variable de `infra/.env`, `start` no basta.** Las variables se fijan al crear el contenedor, así que hay que recrearlo con `up -d`. Con `start` arrancaría con el valor viejo y parecería que el servicio está roto.

**Apagar la PC no pierde nada.** Los eventos se acumulan en el outbox de Supabase con `publicado_en` nulo, y al volver el relay hace un barrido por `seq` y recupera todo en orden. Es el motivo de que el relay esté diseñado así ([ADR 0001](../docs/adr/0001-supabase-entrada-rabbitmq-bus.md)). Con 80 participantes, el margen es de **unos 7 días** apagada antes de que el outbox se acerque a los 500 MB del plan gratuito ([PLAN §8.5](../docs/PLAN.md#85-capacidad-hasta-80-participantes-en-el-plan-gratuito)).

## El histórico vive aquí: respaldo diario

Desde la versión 2.2 del plan, `usos`, `sesiones`, `movimiento` y una copia de cada evento (`ingesta.eventos`) están **solo** en el Postgres de los servicios: la ingesta borra del outbox de Supabase lo que ya está aquí y tiene más de 3 días. Si este disco falla sin respaldo, se pierde el dataset.

```bash
bash infra/respaldos/respaldar.sh
```

Hace un `pg_dump` de `contextapp_servicios` a `D:\respaldos\contextapp\servicios_AAAAMMDD_HHMM.dump`, comprueba que se pueda leer y guarda los 14 más recientes (`RESPALDOS_DIR` y `RESPALDOS_CONSERVAR` los cambian). Necesita la Fase 1 corriendo.

Para que corra solo cada día, crear una tarea en el **Programador de tareas** de Windows:

1. Abrir **Programador de tareas** → **Crear tarea básica**.
2. Nombre: `ContextApp respaldo`. Desencadenador: **Diariamente**, a una hora en que la PC suela estar prendida.
3. Acción: **Iniciar un programa**. Programa: `C:\Program Files\Git\bin\bash.exe`. Argumentos: `-lc "bash /d/3lvix/CONTEXTAPP/infra/respaldos/respaldar.sh >> /d/respaldos/contextapp/respaldo.log 2>&1"`.
4. Al terminar, en sus propiedades marcar **Ejecutar tanto si el usuario inició sesión como si no** solo si Docker Desktop arranca sin sesión; si no, dejarlo como está.

**Restaurar** en una base vacía: `docker compose -f infra/docker-compose.fase1.yml exec -T postgres-servicios pg_restore -U contextapp -d contextapp_servicios --clean --if-exists < servicios_AAAAMMDD_HHMM.dump`.

El respaldo lleva coordenadas a 4 decimales: no copiarlo a una nube ni a un pendrive sin cifrarlo antes.

**Al pasar a la versión 2.2 por primera vez**, antes de que corra el primer barrido, copiar a la PC lo que ya se había ingerido en Supabase (es idempotente):

```bash
cd backend
uv run --env-file ../infra/.env python -m ingesta_svc.rellenar
```

## Levantar todo, de cero

1. Abrir **Docker Desktop** y esperar a que diga *Engine running*.
2. La infraestructura:
   ```powershell
   docker compose -f infra/docker-compose.fase1.yml up -d
   ```
3. Los servicios propios (relay, ingesta, calidad):
   ```powershell
   docker compose -f infra/docker-compose.fase1.yml --profile servicios up -d --build
   ```
4. Comprobar que están los seis arriba:
   ```powershell
   docker compose -f infra/docker-compose.fase1.yml --profile servicios ps
   ```
5. Abrir el panel: http://localhost:3000 → usuario `admin`, contraseña de `GRAFANA_ADMIN_PASSWORD` en `infra/.env` → carpeta *ContextApp* → **Cobertura de captura**.
6. Si el panel sale vacío, mirar el log del relay: es quien saca los eventos del outbox.
   ```powershell
   docker compose -f infra/docker-compose.fase1.yml logs -f relay
   ```

**El paso 3 necesita que `SUPABASE_DB_URL` apunte al proyecto correcto.** Es la única pieza con la clave de Supabase: si apunta al proyecto real y los datos están en dev, el relay no encuentra nada que publicar y el panel se queda vacío sin dar error.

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

## El panel de cobertura

Es **el** panel del proyecto: dice si los participantes están capturando o no. Entre el 27/10 y el 01/12 hay que abrirlo todos los días, porque un participante cuya captura se rompió no avisa, y enterarse el 02/12 ya es tarde ([PLAN §6.1](../docs/PLAN.md#61-muestra)).

Se abre en http://localhost:3000 → carpeta *ContextApp* → **Cobertura de captura**.

| Fila | Qué mirar |
|---|---|
| De un vistazo | Participantes con datos hoy, válidos (≥ 28 días y ≥ 70 %), cobertura media de 7 días, alertas de ayer |
| A quién llamar | Tabla ordenada de **peor a mejor**: a quien hay que llamar está arriba. «Sin datos (días)» en 2 o más casi siempre es la optimización de batería de su marca |
| Tendencia | Una línea por participante. Lo que se busca a ojo es una línea que cae a cero **y se queda** |
| Salud del backend | Outbox pendiente, descartados a la DLQ, y los mensajes de cada cola |

Dos umbrales están puestos a propósito en el número de [PLAN §6.1](../docs/PLAN.md#61-muestra) y no en uno «de aviso temprano»: 70 % de cobertura y 28 días. Avisar antes llena el panel de rojo por un día flojo y la gente deja de mirarlo.

### Verificar los paneles

```powershell
bash infra/grafana/dashboards/verificar.sh
```

Un panel con un error de SQL **no falla al provisionarse**: aparece en el tablero con un aspa roja y, si nadie lo abre ese día, nadie se entera. Esto levanta un Postgres desechable, crea el esquema `calidad` con tres participantes sintéticos —uno sano, uno cuya captura se rompió y uno al límite— y ejecuta cada consulta.

También comprueba que cada métrica que citan los paneles de Prometheus **exista con ese nombre exacto**. `prometheus_client` le agrega `_total` al nombre de todo `Counter`, así que una consulta a `contextapp_eventos_procesados` no encuentra nada: la serie se llama `contextapp_eventos_procesados_total`. Un panel así sale vacío y parece «todavía no hay datos». Tres paneles tenían ese error cuando se escribieron.

## Los servicios en Docker

```powershell
docker compose -f infra/docker-compose.fase1.yml --profile servicios up -d --build
```

Una sola imagen ([backend/Dockerfile](../backend/Dockerfile)) para el relay y el lanzador: cambia el `command`, no la imagen. Tres cosas que no son obvias:

- **El contexto de build es la raíz del repo**, no `backend/`. La imagen necesita también `contracts/`, porque `sobre.py` valida cada evento contra esos JSON Schema y sin ellos el servicio arranca y se cae al primer mensaje. Se copian **dentro** de la imagen y no se montan: montados, el contenedor podría estar validando contra una versión distinta de la que se probó.
- **`HOST_METRICAS=0.0.0.0` solo en el compose.** Por defecto los servicios escuchan en `127.0.0.1`, porque la PC no debe ser alcanzable desde la red. Dentro de Docker eso no sirve —Prometheus corre en otro contenedor— y ahí es seguro porque esos puertos no se publican al host.
- **No se hace `chown -R` del venv.** Costaba 394 segundos en Docker Desktop sobre Windows y duplicaba el venv en otra capa. El servicio solo necesita leer, y que los archivos sean de `root` y el proceso no es además mejor: no puede modificar su propio código. Un build limpio tarda ~50 s y la imagen pesa 385 MB.

### Puertos de métricas

| Puerto | Quién |
|---|---|
| 9110 | `lanzador_fase1` — los consumidores comparten proceso y registro, así que un solo endpoint los expone a todos |
| 9101 | relay |
| 9102–9106 | ingesta, calidad, paradas, registro_modelos, adaptacion (solo en la Fase 2) |

**9100 no se usa a propósito.** Es el puerto por defecto de **Flutter DevTools**, y la PC del equipo es también donde se desarrolla la app: chocaban cada vez que alguien tenía la app corriendo en VS Code. Es además el puerto convencional de `node_exporter` de Prometheus. El mapa vive en [comun/salud.py](../backend/comun/contextapp_comun/salud.py); al agregar un servicio, mirarlo antes.

Si un puerto está ocupado, el servicio **no arranca** y dice por qué. Es a propósito: antes el servidor de métricas moría solo y el servicio seguía corriendo sin exponer nada, así que el panel salía a medias y nada lo explicaba.

### Fase 2

```powershell
docker compose -f infra/docker-compose.fase2.yml up -d
```

[docker-compose.fase2.yml](docker-compose.fase2.yml) pasa cada consumidor a su propio contenedor. **No cambia una línea de código**: cada servicio tiene su `correr(parar)` y no sabe nada de los demás, así que la Fase 2 es un cambio de despliegue y nada más — que es justo lo que el diseño buscaba demostrar ([PLAN §8.4](../docs/PLAN.md#84-de-eventos-a-microservicios)).

Reutiliza la red y la infraestructura de la Fase 1, así que esa tiene que estar levantada. Lo que se puede demostrar ahí y no en la Fase 1: reiniciar un consumidor sin tocar los demás, ver su cola acumularse mientras está caído, y escalar uno solo con `--scale`.

## Topología de RabbitMQ

- Exchange `contextapp.eventos` (*topic*). Routing key = `type` sin prefijo ni versión (`uso.registrado`).
- Una *quorum queue* por consumidor. Reintentos y DLQ se configuran por **política** (`reintentos-<servicio>`), no por argumentos de cola: así el código puede declarar la cola solo con `x-queue-type: quorum` sin chocar (`PRECONDITION_FAILED`) y los límites se cambian sin recrear colas.
- Tras 5 entregas el mensaje va a `contextapp.dlx` (*direct*) → `<servicio>.dlq`, con `dead-letter-strategy: at-least-once` (requiere `overflow: reject-publish`) para no perder mensajes al moverlos a la DLQ.

| Cola | Bindings |
|---|---|
| `ingesta.q` | `sesion.iniciada`, `sesion.terminada`, `uso.registrado`, `ubicacion.muestreada`, `movimiento.cambiado`, `celular.muestreado`, `simulacro.iniciado`, `simulacro.terminado` |
| `calidad.q` | `uso.registrado`, `sesion.iniciada`, `sesion.terminada`, `celular.muestreado` (llega cada 15 min aunque no se use el celular: es la mejor señal de que la captura sigue viva) |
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
