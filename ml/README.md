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

## Hoja de ruta (Juan)

Sigue el cronograma del [PLAN §15](../docs/PLAN.md#15-cronograma). Además de `ml/`, incluye tus servicios de `backend/` (`features/`, `contexto/`, `prediccion/`, `historial/`), el catálogo de apps y `docs/PRIVACIDAD.md`, para que tengas todo en un solo lugar. Cada semana dice qué hacer, en qué carpeta y cómo saber que está listo.

**Cómo trabajar.** Una rama por tema (`juan/<tema>`) y *pull request* a `main` ([README → Ramas](../README.md#ramas-y-flujo-de-trabajo)).

Para preparar el entorno, en `ml/` y en `backend/`: `uv sync`. Hoy los archivos de `contextapp_ml/` y de tus servicios solo tienen su descripción: el código empieza contigo.

**Lo que ya existe:**
- En RabbitMQ (`infra/rabbitmq/definitions.json`) ya están tus colas, cada una con su DLQ: `contexto.q` (recibe `contexto.actualizado`, `uso.registrado`, `consentimiento.cambiado` e `historial.eliminado`), `prediccion.q` (recibe `contexto.preparado` y `modelo.actualizado`) e `historial.q` (recibe todos los eventos).
- En Postgres de servicios (`infra/postgres/init/01_esquemas.sql`) ya están creados, vacíos, los esquemas `contexto`, `prediccion` e `historial`.
- Elvis ya escribió `consentimiento.cambiado.v1` e `historial.eliminado.v1`, que tus servicios consumen. Están en su PR de contratos, que te toca revisar; después del merge quedan en `contracts/eventos/`.

### Semana 1: pipeline con LSApp, categorías y contratos

**Hito:** contratos v1. **Actividades de la propuesta:** 2 (definir las categorías), 4 (diseñar las etiquetas) y 6 (crear la referencia básica).

1. Crea la rama `juan/lsapp`.
2. Descarga [LSApp](https://github.com/aliannejadi/LSApp) en `ml/datos/`, que git ignora.
3. En `ml/lsapp/`, convierte LSApp al formato del proyecto: ventanas de 15 min por usuario, con la categoría de cada app. Así el resto del pipeline no depende de LSApp.
4. **Etiquetado** (`contextapp_ml/etiquetado.py`, PLAN §9.4):
   - La etiqueta de cada ventana es la categoría con más segundos en [*t*, *t* + 15 min).
   - Si la misma app se repite con menos de 1 min de diferencia, cuenta como un solo uso.
   - Si hay empate, gana la categoría que se abrió primero.
   - Las ventanas sin uso se excluyen.
   - Escribe pruebas en `ml/tests/` con casos hechos a mano: un empate, una ventana vacía y repeticiones de menos de 1 min.
5. **Referencias** (`contextapp_ml/referencias.py`): la categoría más usada en general, la última usada y la más usada en cada zona y franja.
6. **Evaluación de las referencias**: divide los datos de cada usuario por tiempo, con el 70 % de los días para entrenar y el 30 % final para probar. Calcula F1 macro y acierto top-2, y guarda los resultados en `ml/reportes/`.
7. **Categorías** (actividad 2): llena `catalogo_apps` con las apps que usan los tres.
   - Para listar las apps de un celular conectado por USB: `adb shell pm list packages -3`. Esa lista personal no se sube al repo; solo sirve para armar el catálogo.
   - Los datos van como una migración, `supabase/migrations/NNNN_catalogo_inicial.sql`, con `insert … on conflict (paquete) do update`. Así dev y el proyecto real quedan con el mismo catálogo. El número es el siguiente libre. Elvis la revisa y la aplica.
   - Marca `doble_uso = true` en las apps ambiguas y documenta la regla. Por ejemplo, YouTube es entretenimiento por defecto, y cada usuario lo corrige en `preferencias_app`.
8. **Contratos** (rama `juan/contratos-v1`): toma como modelo los contratos de Elvis (por ejemplo, `recomendacion.disponible.v1.json`), con ejemplos válidos e inválidos y una línea en `contracts/CHANGELOG.md`. Necesita la aprobación de otro integrante.
   - `contexto.preparado.v1`: franja, día, fin de semana, movimiento, tiempo en zona, última categoría y `usoConocidoHasta` (PLAN §9.5). **Aquí se define el formato de la franja**, que también usa `politica.ajustada.v1`.
   - `categoria.predicha.v1`: las probabilidades por categoría del modelo **y** de las referencias (modo sombra), más la versión del modelo.
   - `modelo.actualizado.v1`: la versión y las métricas.
9. Revisa con Steven `uso.registrado.v1`, porque tu etiquetado depende de él. Su propuesta está en la hoja de ruta de [mobile/README.md](../mobile/README.md#hoja-de-ruta-steven).

**Listo cuando:** el pipeline corre sobre LSApp de punta a punta y deja las métricas de las referencias en `ml/reportes/`, y el catálogo y los contratos están en sus PR.

### Semana 2: features sin fuga, esquema de `historial/` y privacidad

**Hito:** arranca la recolección. Tus partes no la bloquean, pero el catálogo de la semana 1 sí: sin él, la app no sabe la categoría de cada app.

1. **Features** (`backend/features/contextapp_features/`): funciones que reciben los eventos de un usuario y un instante *t*, y devuelven las features del PLAN §9.5. Solo pueden usar eventos anteriores a *t*.
2. **Prueba "sin fuga"** (`backend/features/tests/`): agregar eventos posteriores a *t* no cambia las features calculadas en *t*.
3. `ml/` importa `contextapp_features`; nunca copia ese código (PLAN §9.5).
4. **Esquema de `historial`**: en el esquema `historial` de Postgres de servicios van dos tablas.
   - La de eventos: `id` como clave primaria (para la idempotencia), `type`, `subject`, `time`, `recibidoen`, `correlationid`, `origen` y `data`.
   - La de marcas de borrado: `subject` y `borrado_en`.
   - Acuerda con Elvis cómo se aplica. Lo más simple es que el servicio lo cree al arrancar, con `create table if not exists`.
5. **`docs/PRIVACIDAD.md`**: la Ley 29733 aplicada al proyecto (bases de tratamiento, derechos de acceso, rectificación, cancelación y oposición, retención) y el procedimiento ante incidentes (Reglamento, art. 34). La tabla del PLAN §10 es el punto de partida.

**Listo cuando:** las features tienen sus pruebas sin fuga, el esquema existe en tu Postgres local y `PRIVACIDAD.md` está en su PR.

### Semana 3: `contexto/` con `usoConocidoHasta`

**Hito:** primera revisión de cobertura. **Actividad 5 de la propuesta:** recoger un piloto (semanas 2 y 3).

- `backend/contexto/contexto_svc/`: consume `contexto.q` y publica `contexto.preparado.v1` usando `contextapp_features`. Las franjas van en `franjas.py`.
- Requisitos del consumidor:
  - Es **idempotente**: descarta un `id` ya procesado.
  - Respeta la **marca de borrado**: descarta los eventos con `recibidoen` ≤ `borradoEn` (PLAN §10.1).
  - Deja de usar un tipo de dato cuando llega `consentimiento.cambiado` con `vigente: false`.
- **Panel de cobertura** en Grafana (`infra/grafana/dashboards/`, compartido con Elvis): ventanas por usuario y día, y los huecos. Meta: 80 % o más (PLAN §16).

### Semana 4: `prediccion/` en modo sombra y `historial/`

**Hito:** flujo completo con referencias.

- `backend/prediccion/prediccion_svc/`: consume `contexto.preparado` y publica `categoria.predicha` con las probabilidades de las referencias. Las del modelo se suman cuando exista.
- `backend/historial/historial_svc/`: consume todos los eventos y los guarda en su esquema. De ahí sale lo que `extraccion.py` convierte a parquet.

### Semanas 5 a 10

| Semana | Qué | Dónde |
|---|---|---|
| 5 | Modelo v1: `HistGradientBoostingClassifier`, calibrado con el último ≈ 20 % de los días de entrenamiento (`FrozenEstimator`, nunca *k-fold*). El umbral inicial se elige en ese mismo tramo. Primer informe de métricas | `entrenar.py`, `evaluar.py`, `ml/reportes/` |
| 6 | Ablación A vs. B por usuario (PLAN §9.7). **Entrega de la Fase 1** | `ablacion.py` |
| 7 | Migración de `contexto/`, `prediccion/` e `historial/` a la Fase 2, sobre la plantilla de Elvis | `backend/` |
| 8 | Evaluación *leave-one-user-out*; recarga del modelo en caliente con `modelo.actualizado`. **Entrega de la Fase 2** | `evaluar.py`, `prediccion/` |
| 9 | Reentrenamiento final y métricas de uso real | `ml/` |
| 10 | Informe final de métricas | `ml/reportes/` |
