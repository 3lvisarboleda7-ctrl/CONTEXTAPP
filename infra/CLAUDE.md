# CLAUDE.md — infra/

Dueño: Elvis. Todo lo que corre en la PC del equipo con Docker Desktop (WSL2). Solo conexiones de salida (a Supabase); ningún puerto expuesto fuera de `127.0.0.1`. Ver `infra/README.md` para el detalle completo de topología RabbitMQ y el panel de cobertura.

## Comandos

```powershell
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 prender   # «prender proyecto»: Docker, start, vaciado, conteos, respaldo
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 apagar    # «apagar proyecto»: respaldo si hace falta y stop
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 estado    # chequeo sin cambiar nada
docker compose -f infra/docker-compose.fase1.yml up -d        # primera vez, o tras cambiar infra/.env
docker compose -f infra/docker-compose.fase1.yml start         # día a día: volver
docker compose -f infra/docker-compose.fase1.yml stop          # día a día: dejar (conserva todo)
docker build -t contextapp-backend -f backend/Dockerfile .                    # relay/ingesta/calidad: imagen nueva
docker compose -f infra/docker-compose.fase1.yml --profile servicios up -d    # y recrearlos (no `--build`: Compose v5 falla con bake)
docker compose -f infra/docker-compose.fase1.yml --profile servicios ps
docker compose -f infra/docker-compose.fase1.yml logs -f relay
bash infra/grafana/dashboards/verificar.sh      # paneles con SQL roto no fallan al provisionarse — esto los detecta
bash infra/reporte/generar.sh                   # reporte (PDF, APA) + cuaderno por participante (.ipynb y .html), con fecha → infra/reporte/salida/, fuera de git
```

**Reporte visual (`infra/reporte/`):** la cobertura se cuenta en días completos (sin el día 1 ni hoy ni ayer), como las alertas; contar los días incompletos la baja de 66 % a 56 % (10/11). `ingesta.usos.latitud` está vacía (la app no la manda con el uso): la ubicación de una apertura se cruza con `paradas.puntos` en los 15 min previos. El avance lo lee de `docs/PENDIENTES.md`, así que se actualiza esa lista antes de generarlo. Las métricas por participante viven en `participantes.py`, que usan el PDF y `participantes.ipynb`: no calcular nada en el cuaderno ni en `reporte.py` que el otro no vea. El `.ipynb` del repo va **sin resultados** (lo vigila `reporte.yml`); editarlo en Jupyter y limpiar las salidas antes del commit. Los umbrales (`REPORTE_*` de `infra/.env`) los valida `participantes.parametros()` y viajan en `datos.json["parametros"]`: el cálculo los toma de ahí, nunca de una constante ni del `.env` directamente, para que el PDF y el cuaderno de un mismo `datos` coincidan. Agregar uno nuevo = `PARAMETROS` + `.env.example` + prueba. **Una consulta nueva en `extraer.py` exige agregar su nombre y sus columnas a `participantes.ESQUEMA`**: si no, la extracción se detiene (es la lista blanca de privacidad; `test_las_columnas_de_cada_consulta_son_las_del_esquema` lo vigila). Una columna de texto nueva necesita además su forma en `FORMATOS` (o en `FORMATOS_POR_TABLA` si el nombre significa otra cosa en esa tabla, como `codigo` en `alertas`). El último día de cada participante sale de `participantes.fin_de()` (día 30 o el 15/12, como `fn_fin_recoleccion` de la 0019): todo conteo por días tiene que cortar ahí, o quien termina aparece «sin enviar» con días vacíos falsos. **Movilidad (`extraer.GEOMETRICAS`): las coordenadas se usan solo dentro de la base.** El select principal solo puede tocarlas dentro de `_metros()` (lo vigila `test_movilidad_no_saca_coordenadas`), y una tabla nueva calculada con coordenadas va también en `participantes.SIN_NEGATIVOS`. En SQL, `least(1, NULL)` es 1, no NULL: por eso el tope del haversine es aritmético; con `least()` el primer punto de cada día sumaba 20 015 km. El SQL de movilidad lo prueba `test_movilidad_sql.py` contra un Postgres desechable (`REPORTE_PRUEBA_DB_URL`; sin ella se salta en la PC, en el CI no). `reporte.py` se ejecuta en el CI con siete escenarios de `test_participantes.escenario()` y `revisar_pdf.py` revisa su texto; un texto nuevo del PDF que use `min()`, `max()` o `[0]` sobre una lista tiene que funcionar con la lista vacía.

| `down` | Borra contenedores, **conserva volúmenes** (no se pierden datos) |
| `down -v` | Borra también volúmenes — **esto sí borra todo**, pedir confirmación antes de sugerirlo |

## Invariantes

- **`postgres-servicios` tiene la ÚNICA copia del histórico** desde el plan 2.2 (`usos`, `sesiones`, `movimiento` y la copia cruda de cada evento, esquema `ingesta`): la ingesta borra del outbox de Supabase lo que ya está aquí. Respaldo diario con `bash infra/respaldos/respaldar.sh` (pasos para programarlo en `infra/README.md`). Nunca `down -v` sin un respaldo verificado.
- `SUPABASE_DB_URL` lleva `?sslmode=require`: sin él psycopg acepta caer a una conexión sin cifrar.
- **Cambiar una variable de `infra/.env` exige `up -d`, no `start`.** Las variables se fijan al crear el contenedor; `start` deja el valor viejo y el servicio parece roto sin estarlo.
- **`SUPABASE_DB_URL` es la única pieza con la clave de Supabase para el relay.** Si apunta al proyecto real mientras los datos están en dev (o viceversa), el relay no encuentra nada que publicar y el panel de Grafana queda vacío **sin dar error**.
- **`postgres/init/` solo corre al crear el volumen.** Si ya existe el volumen con esquemas viejos, los nuevos no aparecen solos — aplicar a mano con `exec -T postgres-servicios psql -f /docker-entrypoint-initdb.d/01_esquemas.sql`, o recrear el volumen solo si no hay datos de participantes.
- **9100 nunca se usa** (Flutter DevTools + node_exporter conviven en esta misma PC). Mapa completo de puertos de métricas en `backend/comun/contextapp_comun/salud.py`; mirarlo antes de asignar uno nuevo.
- `prometheus_client` agrega `_total` a todo `Counter` — una consulta de panel a `contextapp_eventos_procesados` no encuentra nada; la serie real es `contextapp_eventos_procesados_total`. `Gauge` no lleva sufijo.
- El contexto de build del `Dockerfile` de backend es la **raíz del repo**, no `backend/` — necesita `contracts/` copiado dentro de la imagen (no montado, para no validar contra una versión distinta de la probada).
- **No hacer `chown -R` del venv en el Dockerfile** — costaba 394s en Docker Desktop/Windows; sin él, build limpio en ~50s.
- Una *quorum queue* por consumidor; reintentos/DLQ se configuran por **política** (`reintentos-<servicio>`), no por argumentos de cola. A `contextapp.dlx` → `<servicio>.dlq` solo llega lo rechazado sin reencolar (sobre inválido, `Permanente`). **El `delivery-limit: 5` no frena los transitorios:** en RabbitMQ 4 un `nack` con `requeue` no cuenta para ese límite (medido el 03/11), así que se quedan reintentando en la cola, con 5 s de pausa.
- `registro.q` **no** recibe `modelo.publicado` (lo produce, suscribirse causaría un ciclo). No hay cola con wildcard `#` a propósito — acumularía mensajes que nadie procesa.
- El panel de cobertura (`grafana/dashboards/cobertura.json`) usa umbrales fijos de 70% y 28 días (los del plan, no "aviso temprano") — no bajarlos para silenciar ruido, el equipo depende de ver rojo solo cuando realmente importa.
