# CLAUDE.md — backend/

Workspace de `uv` con un paquete por servicio. Ver `backend/README.md` para el detalle completo; esto es lo que hace falta para escribir o tocar código aquí sin releerlo todo.

## Comandos

```powershell
cd backend
uv sync                          # crea .venv con todos los paquetes del workspace
uv run ruff check .
uv run pytest                    # unitarias; las de integración se saltean solas sin AMQP_URL/SUPABASE_DB_URL/SERVICIOS_DB_URL
uv run pytest -k nombre_prueba    # una sola prueba
uv run python -m relay_svc
uv run python lanzador_fase1.py  # todos los consumidores en un proceso (Fase 1)
```

Pruebas de integración reales (correrlas **siempre** antes de un push, no solo `pytest`):
```powershell
bash backend/tests_integracion/levantar.sh           # todas
bash backend/tests_integracion/levantar.sh -k relay  # una
```
Levanta RabbitMQ + Postgres (misma imagen que Supabase) en puertos aparte (5434/5673), corre y destruye todo. No choca con la Fase 1 encendida.

## Arquitectura del módulo

| Paquete | Rol en el pipeline | Estado |
|---|---|---|
| `comun/` (`contextapp_comun`) | Infra compartida: `sobre.py`, `bus.py`, `idempotencia.py`, `observabilidad.py`, `salud.py`, `bucle.py` | escrito |
| `relay/` | Puente outbox de Supabase ↔ RabbitMQ | escrito |
| `ingesta/` | INGESTA: valida, normaliza y persiste cada evento. Histórico en la PC, barrido del outbox, `rellenar.py` | escrito |
| `calidad/` | Cobertura por participante → `calidad.alerta.v1` | escrito |
| `paradas/` | PROCESAMIENTO: paradas y lugares habituales. Vista para vigilar la recolección, no alimenta el modelo | escrito |
| `registro_modelos/` | Publica ONNX + umbrales + métricas → `modelo.publicado.v1` | pendiente (S5) |
| `adaptacion/` | ADAPTACIÓN: "fui yo", cambio de hábitos, recalibración | consumidor escrito (16/11); juicio diario escrito (22/11, `juicio.py`, corre cada hora dentro del consumidor) |

**Ingesta escribe en dos bases (plan 2.2, §8.5).** `a_la_pc()` guarda la copia del sobre (`ingesta.eventos`) y `usos`/`sesiones`/`movimiento` en el Postgres de la PC, **en la misma transacción que la marca de idempotencia**; `a_supabase()` guarda `ubicaciones` y `simulacros`, antes y aparte. `barrido.py` borra del outbox lo publicado hace más de 3 días **solo si tiene copia en `ingesta.eventos`** (o si el participante se retiró): la marca sola no basta, porque lo ingerido antes de la 2.2 tiene marca y no copia hasta correr `python -m ingesta_svc.rellenar`.

**Regla dura: los servicios nunca se importan entre sí.** Solo `comun/` es compartido; todo lo demás se comunica por eventos (RabbitMQ), nunca por import directo.

## Invariantes al escribir o tocar un servicio

- Un servicio solo importa `contextapp_comun` + librerías externas.
- Escribe solo en **su propio esquema** de `postgres-servicios` (`ingesta`, `calidad`, `paradas`, `registro`, `adaptacion`).
- Es **idempotente**: deduplica por `id` del evento (ver `comun/contextapp_comun/idempotencia.py`).
- Atiende `participante.retirado` borrando lo suyo. `consentimiento.cambiado` con revocación no borra nada: la captura se corta desde esa fecha, porque `fn_publicar_evento` rechaza lo nuevo, y lo anterior se conserva (decisión E, 06/11).
- Punto de entrada usa `bucle.ejecutar(main())`, **nunca** `asyncio.run()` — en Windows, `asyncio.run()` usa `ProactorEventLoop` y psycopg async no funciona ahí (`InterfaceError`). Está resuelto en `comun/contextapp_comun/bucle.py`; no reintroducir el bug en un servicio nuevo.
- `bus.py`: **Permanente → DLQ, Transitorio → reencolar**. No inventar una tercera categoría de error sin extender esa distinción.
- Todas las URL de conexión en `infra/.env` van con `127.0.0.1`, nunca `localhost` (en Windows resuelve `::1` primero y Docker solo publica IPv4 — psycopg se cuelga sin error ni timeout).
- Las variables del modelo (`features.py`) **no viven aquí** — viven en `ml/contextapp_ml/features.py` + `mobile/.../inferencia/Features.kt`, con paridad verificada por los 200 vectores de `ml/paridad/`. No recrear un paquete `features/` compartido en `backend/`.

## Puertos de métricas (no reasignar sin mirar `comun/contextapp_comun/salud.py`)

9110 lanzador · 9101 relay · 9102 ingesta · 9103 calidad · 9104 paradas · 9105 registro · 9106 adaptación. **9100 nunca**: es Flutter DevTools (la misma PC desarrolla la app) y el convencional de `node_exporter`.
