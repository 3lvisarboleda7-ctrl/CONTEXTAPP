# backend/ — servicios Python (workspace de uv)

Cada servicio es un paquete independiente del workspace. Los servicios **nunca se importan entre sí**: solo se comunican por eventos. Lo único compartido es `comun/` (infraestructura) y `features/` (cálculo de features, también usado por `ml/`).

| Carpeta | Paquete | Etapa del pipeline | Dueño |
|---|---|---|---|
| `comun/` | `contextapp_comun` | — (sobre, bus, idempotencia, observabilidad, salud) | Elvis |
| `features/` | `contextapp_features` | — (compartido con `ml/`, evita *training-serving skew*) | Juan |
| `relay/` | `relay_svc` | Puente outbox de Supabase ↔ RabbitMQ | Elvis |
| `contexto/` | `contexto_svc` | PROCESAMIENTO → `ContextoPreparado` | Juan |
| `prediccion/` | `prediccion_svc` | DECISIÓN (1/2) → `CategoriaPredicha` | Juan |
| `recomendaciones/` | `recomendaciones_svc` | DECISIÓN (2/2) + ADAPTACIÓN → `RecomendacionDisponible`, `PoliticaAjustada` | Elvis |
| `historial/` | `historial_svc` | Event store + métricas | Juan |
| `lanzador_fase1.py` | — | Fase 1: los 4 consumidores en un proceso | Elvis |
| `tests_integracion/` | — | Flujo completo y resiliencia contra RabbitMQ y Postgres reales | Todos |

La hoja de ruta de `features/`, `contexto/`, `prediccion/` e `historial/` está en [ml/README.md](../ml/README.md#hoja-de-ruta-juan), junto con la de `ml/`.

## Reglas

- Un servicio solo importa `contextapp_comun`, `contextapp_features` y librerías externas.
- Cada servicio escribe solo en **su esquema** de `postgres-servicios` (`contexto`, `prediccion`, `recomendaciones`, `historial`).
- Todo consumidor es idempotente (deduplica por `id` del evento) y su cola con DLQ está en `infra/rabbitmq/definitions.json`.
- Cada servicio tiene su carpeta `tests/`. En la Fase 2 cada uno tendrá su `Dockerfile`.

## Uso

```powershell
cd backend
uv sync                          # crea .venv con todos los paquetes del workspace
uv run pytest                    # pruebas
uv run ruff check .              # lint
uv run python lanzador_fase1.py  # Fase 1 (requiere infra/.env y la infraestructura levantada)
```
