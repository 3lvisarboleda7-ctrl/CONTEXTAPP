# backend/ — servicios Python (workspace de uv)

Cada servicio es un paquete independiente del workspace. Los servicios **nunca se importan entre sí**: solo se comunican por eventos. Lo único compartido es `comun/` (infraestructura).

| Carpeta | Paquete | Etapa del pipeline | Dueño |
|---|---|---|---|
| `comun/` | `contextapp_comun` | — (sobre, bus, idempotencia, observabilidad, salud) | Elvis |
| `relay/` | `relay_svc` | Puente outbox de Supabase ↔ RabbitMQ | Elvis |
| `ingesta/` | `ingesta_svc` | INGESTA: valida, normaliza y persiste cada evento | Elvis |
| `calidad/` | `calidad_svc` | Cobertura por participante → `calidad.alerta.v1` | Elvis |
| `paradas/` | `paradas_svc` | PROCESAMIENTO: paradas y lugares habituales diarios | Juan |
| `registro_modelos/` | `registro_svc` | Publica el ONNX, los umbrales y las métricas → `modelo.publicado.v1` | Elvis |
| `adaptacion/` | `adaptacion_svc` | ADAPTACIÓN: "fui yo", recalibración, cambio de hábitos | Elvis |
| `lanzador_fase1.py` | — | Fase 1: los 5 consumidores en un proceso | Elvis |
| `tests_integracion/` | — | Flujo completo y resiliencia contra RabbitMQ y Postgres reales | Todos |

La hoja de ruta de `paradas/` está en [ml/README.md](../ml/README.md#hoja-de-ruta-juan), junto con la de `ml/`.

> **Las variables del modelo no viven aquí.** En la v1 había un paquete `features/` compartido entre `backend/` y `ml/`. En la v2 el cálculo de variables tiene que ser idéntico en Python (entrenamiento) y en **Kotlin** (inferencia en el celular), así que un paquete de Python compartido ya no resuelve el problema: vive en [ml/contextapp_ml/features.py](../ml/contextapp_ml/features.py) y en `inferencia/Features.kt`, y la equivalencia se verifica con los 200 vectores de [ml/paridad/](../ml/paridad/) en CI ([PLAN §9.8](../docs/PLAN.md#98-inferencia-en-el-celular)).

## Reglas

- Un servicio solo importa `contextapp_comun` y librerías externas.
- Cada servicio escribe solo en **su esquema** de `postgres-servicios` (`ingesta`, `calidad`, `paradas`, `registro`, `adaptacion`).
- Todo consumidor es idempotente (deduplica por `id` del evento) y su cola con DLQ está en [infra/rabbitmq/definitions.json](../infra/rabbitmq/definitions.json).
- Todo consumidor atiende `participante.retirado` borrando lo suyo (coreografía, [PLAN §8.3](../docs/PLAN.md#83-catálogo-de-eventos-cloudevents-10-prefijo-peunicontextapp)) y deja de usar un tipo de dato cuando llega `consentimiento.cambiado` con el consentimiento revocado.
- Cada servicio tiene su carpeta `tests/`. En la Fase 2 cada uno tendrá su `Dockerfile`.

## Uso

```powershell
cd backend
uv sync                          # crea .venv con todos los paquetes del workspace
uv run pytest                    # pruebas
uv run ruff check .              # lint
uv run python lanzador_fase1.py  # Fase 1 (requiere infra/.env y la infraestructura levantada)
```

Los archivos de cada servicio hoy solo tienen su descripción: el código empieza con la S1 (13–19/10).
