# ml/ — datos, modelo y evaluación

**Dueño:** Juan. Detalle en [PLAN §9](../docs/PLAN.md#9-datos-modelo-y-evaluación).

```
ml/
├── contextapp_ml/
│   ├── extraccion.py    # event store de historial/ → parquet
│   ├── etiquetado.py    # categoría dominante en [t, t+15)
│   ├── referencias.py   # MFU, MRU, MFU zona × franja
│   ├── entrenar.py      # HGB + calibración → publica ModeloActualizado
│   ├── evaluar.py       # F1 macro, por clase, top-2, leave-one-user-out
│   └── ablacion.py      # Modelo A vs. B por usuario
├── lsapp/               # validación del pipeline con el dataset público LSApp
├── notebooks/           # exploración (no producción)
├── reportes/            # métricas y figuras versionadas
├── tests/
├── datos/               # parquet y datasets — IGNORADO por git (datos personales)
└── modelos/             # artefactos entrenados — IGNORADO por git
```

Las features **no** se calculan aquí: se importan de `contextapp_features` (`backend/features/`), el mismo paquete que usa el servicio `contexto` en producción.

## Uso

```powershell
cd ml
uv sync
uv run python -m contextapp_ml.entrenar
```

## Reglas

- Los datos reales (parquet, exportaciones) nunca entran a git: van en `ml/datos/`.
- Eventos con `origen: simulado` se excluyen de la evaluación.
- División temporal por usuario (70 % / 30 % de días); la calibración también debe usar un tramo temporal, no *k-fold* aleatorio.
