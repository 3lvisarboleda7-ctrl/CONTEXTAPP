# backend/ — servicios Python (workspace de uv)

Cada servicio es un paquete independiente del workspace. Los servicios **nunca se importan entre sí**: solo se comunican por eventos. Lo único compartido es `comun/` (infraestructura).

![Arquitectura de ContextApp](../docs/arquitectura/diagrama.png)

| Carpeta | Paquete | Etapa del pipeline | Dueño | Estado |
|---|---|---|---|---|
| `comun/` | `contextapp_comun` | — (sobre, bus, idempotencia, observabilidad, salud, bucle) | Elvis | **escrito** |
| `relay/` | `relay_svc` | Puente outbox de Supabase ↔ RabbitMQ | Elvis | **escrito** |
| `ingesta/` | `ingesta_svc` | INGESTA: valida, normaliza y persiste cada evento. Desde el plan 2.2, el histórico (`usos`, `sesiones`, `movimiento` y la copia de cada sobre) va al esquema `ingesta` de la PC y a Supabase solo `ubicaciones` y `simulacros`; una vez por hora barre del outbox lo que ya está en la PC y tiene más de 3 días (`barrido.py`). `python -m ingesta_svc.rellenar` copia a la PC lo ingerido antes del cambio | Elvis | **escrito** |
| `calidad/` | `calidad_svc` | Cobertura por participante → `calidad.alerta.v1`. Cuenta cada ventana por la hora del evento, acotada por la de llegada (S14), y alerta sobre anteayer, porque los eventos llegan tarde. `python -m calidad_svc.recalcular` reconstruye el historial desde la copia cruda | Elvis | **escrito** |
| `paradas/` | `paradas_svc` | PROCESAMIENTO: paradas y lugares habituales diarios, en el esquema `paradas` de la PC. Es una vista para vigilar la recolección: `ml/` calcula los suyos solo con los días de entrenamiento | Elvis | **escrito** |
| `registro_modelos/` | `registro_svc` | `python -m registro_svc.publicar <carpeta>`: valida la carpeta de `ml/` contra [`manifiesto_modelo.v1`](../contracts/archivos/manifiesto_modelo.v1.json), sube el ONNX al bucket privado `modelos/<participante>/` y, en LT y LTM, el perfil del dueño (`perfil.json`, contrato `perfil_dueno.v1`, con coordenadas de 4 decimales como máximo; #172), vuelve a bajar cada uno y compara el `sha256`, emite `modelo.publicado.v1` y espera a ver la fila vigente. Sin `--aplicar` solo valida; `--directo` es para dev. El consumidor de `registro.q` borra del bucket los modelos de quien se retira | Elvis | **escrito** (08/11) |
| `adaptacion/` | `adaptacion_svc` | ADAPTACIÓN. **El motor de política está escrito** (08/11): nivel y acción según el modo (`umbrales.py`), la sombra del día 1 (`modo.py`), la tasa de PIN y el cambio de hábitos (`cambio_habitos.py`) y la recalibración (`recalibracion.py`). Es la especificación de `PoliticaProteccion.kt`, con 42 casos compartidos en `politica_vectores.json` (`python -m adaptacion_svc.vectores` los regenera). **Consumidor de `adaptacion.q`** (16/11): `riesgo.evaluado` → `eventos_riesgo` en Supabase (solo si el participante sigue activo) y «fui yo» de `riesgo.confirmado` (la primera respuesta manda; si llega antes que su evaluación, queda pendiente en la PC y se aplica cuando la evaluación llega); en la PC, cada evaluación real de un participante activo con su día de Lima, de donde sale la tasa de PIN por día (`tasas_por_dia`), con su modo y su puntaje. **Juicio diario** (22/11, `juicio.py`): en el mismo proceso, cada hora, juzga a quien no tiene juicio de anteayer (en Lima; ayer todavía recibe datos tardíos, como en `calidad`) y lo guarda en `adaptacion.juicios`; si la PC estuvo apagada, juzga cada día que faltó, en orden y hasta 30 días atrás, así que avisa lo mismo que prendida, con los umbrales propuestos si hay 100 puntajes de los últimos 30 días (lo que pidió el PIN, solo con «Fui yo»; `sin_confirmar` dice cuántos quedaron fuera, M17); avisa solo al pasar de «no» a «sí» (`contextapp_adaptacion_cambios_de_habito_total`). Lo de la pausa cuenta en la tasa y nunca en la recalibración; «no fui yo», en nada, leído de Supabase (decisión L). `python -m adaptacion_svc.juicio` lo corre a mano; con `--outbox [--hoy AAAA-MM-DD]`, sobre el outbox de dev, sin escribir nada (la prueba de campo; `--hoy` es el día en que se corre, y llega hasta dos días antes). `python -m adaptacion_svc.resultados --desde … --hasta … --codigo P05=P02` da los resultados de la prueba de campo desde el outbox de dev, sin escribir nada: FRR por persona con su intervalo de Wilson, por modo y por día, latencia, «fui yo» y lo detectado en simulacros (25/11). `python -m adaptacion_svc.simulacion_pausa` repite la simulación de la decisión L con los días completos de cada participante (los mismos que el reporte: del día 2 al 30 y antes de hoy). `evento_id` guarda el `eventoRiesgoId` del dato, no el id del sobre: es el que cita la confirmación | Elvis | motor, consumidor y juicio diario **escritos**; el juicio, sin desplegar |
| `lanzador_fase1.py` | — | Fase 1: los consumidores en un proceso; saltea los que no existen | Elvis | **escrito** |
| `tests_integracion/` | — | Flujo completo contra RabbitMQ y Postgres reales | Todos | **139 pruebas** (23/11) |

La hoja de ruta de `paradas/` está en [ml/README.md](../ml/README.md#hoja-de-ruta-juan), junto con la de `ml/`.

> **Las variables del modelo no viven aquí.** En la v1 había un paquete `features/` compartido entre `backend/` y `ml/`. En la v2 el cálculo de variables tiene que ser idéntico en Python (entrenamiento) y en **Kotlin** (inferencia en el celular), así que un paquete de Python compartido ya no resuelve el problema: vive en [ml/contextapp_ml/features.py](../ml/contextapp_ml/features.py) y en `inferencia/Features.kt`, y la equivalencia se verifica con los 200 vectores de [ml/paridad/](../ml/paridad/) en CI ([PLAN §9.8](../docs/PLAN.md#98-inferencia-en-el-celular)).

## Reglas

- Un servicio solo importa `contextapp_comun` y librerías externas. Cuando dos piezas tienen que escribir lo mismo, la función va a `comun`: `contextapp_comun.modelos.publicar_modelo` es la única forma de escribir `modelos`, y la usan el relay y `registro_svc.publicar --directo`.
- Cada servicio escribe solo en **su esquema** de `postgres-servicios` (`ingesta`, `calidad`, `paradas`, `registro`, `adaptacion`).
- Todo consumidor es idempotente (deduplica por `id` del evento) y su cola con DLQ está en [infra/rabbitmq/definitions.json](../infra/rabbitmq/definitions.json).
- Todo consumidor atiende `participante.retirado` borrando lo suyo (coreografía, [PLAN §8.3](../docs/PLAN.md#83-catálogo-de-eventos-cloudevents-10-prefijo-peunicontextapp)) y deja de usar un tipo de dato cuando llega `consentimiento.cambiado` con el consentimiento revocado.
- `ingesta` borra además las tablas del participante en Supabase. Si una migración agrega una tabla con `participante_id`, hay que decidir su destino en `TABLAS_SUPABASE_DEL_PARTICIPANTE`: `test_derechos.py` falla hasta entonces.
- Toda tabla nueva de un servicio con `participante_id` o `participante` entra sola en la copia completa (`ingesta_svc/copia.py`, [infra/README](../infra/README.md#si-un-participante-pide-sus-datos-o-se-retira)).
- Cada servicio tiene su carpeta `tests/`. En la Fase 2 cada uno tendrá su `Dockerfile`.

## Uso

```powershell
cd backend
uv sync                          # crea .venv con todos los paquetes del workspace
uv run ruff check .              # lint
uv run pytest                    # unitarias (las de integración se saltean solas)
uv run python -m relay_svc       # el relay, aparte
uv run python lanzador_fase1.py  # los consumidores, en un proceso
```

Los dos últimos necesitan `infra/.env` y la Fase 1 levantada (`docker compose -f infra/docker-compose.fase1.yml up -d`).

### Publicar modelos (después de cada corrida del pipeline)

Los modelos salen de la corrida (`ml/datos/corridas/<corrida>/modelos/`), no del corte.

```powershell
cd backend
uv run --env-file ../infra/.env python -m registro_svc.publicar ..\ml\datos\corridas\oficial_2026-12-06\modelos\*          # solo valida
uv run --env-file ../infra/.env python -m registro_svc.publicar ..\ml\datos\corridas\oficial_2026-12-06\modelos\* --aplicar
```

Cada carpeta tiene `modelo.onnx` y `manifiesto.json` ([contrato](../contracts/archivos/manifiesto_modelo.v1.json)). Se validan todas antes de subir la primera, así que un lote con un modelo roto no se publica a medias. Con `--aplicar`, por cada modelo: sube el ONNX, lo vuelve a bajar y compara el `sha256`, emite `modelo.publicado` y espera hasta 60 s a ver la fila vigente en Supabase. Si el relay no la escribe, el comando falla: «publicado en el bus» no prueba que haya llegado.

**En dev** no hay un relay escuchando: el de la PC escribe en el proyecto real. Para el ensayo, un archivo de entorno con la URL, la clave de servicio y `SUPABASE_DB_URL` de dev, y `--directo --origen prueba`, que escribe la fila con la misma función del relay.

### Pruebas de integración

```powershell
bash backend/tests_integracion/levantar.sh           # todas
bash backend/tests_integracion/levantar.sh -k relay  # una
```

Levanta RabbitMQ y una base con la **misma imagen que los proyectos de Supabase** y las migraciones aplicadas, corre las pruebas y lo borra todo. No toca ningún proyecto de Supabase y puede correr con la Fase 1 encendida en paralelo: usa otros puertos (5434 y 5673). Lo mismo corre en CI (`backend.yml`), con servicios del runner en vez del script.

## Dos trampas de Windows que ya costaron un rato

**1. `127.0.0.1`, nunca `localhost`.** En Windows, `localhost` resuelve `::1` antes que `127.0.0.1`, Docker publica los puertos solo en IPv4, y psycopg en modo asíncrono se queda **colgado esperando**: sin error, sin timeout y sin un log que lo explique. Las URL de `infra/.env` van con la IP.

**2. El bucle de asyncio.** `asyncio.run()` usa `ProactorEventLoop`, y psycopg asíncrono no funciona con ese bucle (`InterfaceError`). La PC del equipo es Windows, así que esto rompe el backend entero, no solo las pruebas. Está resuelto en un solo lugar, [comun/contextapp_comun/bucle.py](comun/contextapp_comun/bucle.py): **los puntos de entrada usan `bucle.ejecutar(main())`, no `asyncio.run(main())`.**
