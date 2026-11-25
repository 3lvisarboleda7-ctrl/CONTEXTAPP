# CLAUDE.md — ml/

Dueño: Juan. Elvis realizó avances anteriores; Juan retoma la revisión del piloto, exportación y análisis en este avance. Se conserva la autoría histórica de cada integrante. Ver `ml/README.md` para el detalle y la hoja de ruta (fechas de PLAN 2.3: 30 días por participante desde su primer envío, congelamiento 03/12 del grupo principal y 16/12 de todos).

**Estado:** `geo`, `extraccion`, `limpieza`, `paradas`, `features`, `conjuntos`, `modelos` y `evaluar` implementados y probados con datos inventados (`tests/conftest.py`), validados adicionalmente con capturas de desarrolladores en un piloto interno, sin resultados oficiales del estudio. `ablacion_h1`, `analisis_h2`, `exportar_onnx` y `paridad/` están implementados. La inferencia Kotlin/Android pasó en emulador; faltan celulares físicos y variables Kotlin desde eventos. CI: `ml.yml` y `paridad-android.yml`. H1/H2 todavía requieren datos oficiales y perfiles autorizados. Las decisiones de diseño de las variables están en `ml/README.md → Decisiones de las variables`.

## Comandos

```powershell
cd ml
uv sync --locked
uv run python -m pytest tests     # `python -m pytest` si Windows no resuelve `uv run pytest`
uv run python -c "import sklearn, pandas, scipy, psycopg, skl2onnx, onnxruntime, torch; print('OK')"
uv run --env-file ../infra/.env python -m contextapp_ml.extraccion   # necesita SUPABASE_DB_URL y SERVICIOS_DB_URL
```
`extraccion.py` lee `usos`, `sesiones` y `movimiento` del esquema `ingesta` de la PC, y `participantes`, `ubicaciones` y `simulacros` de Supabase (plan 2.2, §8.5).
pandas es 3.x: las horas pueden venir en microsegundos, así que nunca `astype("int64") / 1e9`; usar `.dt.total_seconds()` sobre diferencias. Las horas del dataset ya vienen en America/Lima desde `extraccion.py`; las tablas que lee (`usos`, `ubicaciones`…) solo crecen si ingesta corre en la PC.

## Pipeline (orden de datos)

```
extraccion.py (Supabase + PC → parquet)
  → limpieza.py (outliers GPS, saneamiento de sesiones)
  → paradas.py (DBSCAN, 65 m / ≥5 min, casa y trabajo)
  → features.py (variables T, L, M)
  → conjuntos.py (impostores cruzados, simulacros A/B)
  → modelos.py (LR, árbol/RF, MLP, kNN, IForest, autoencoder)
  → evaluar.py (FAR, FRR, EER, AUC-ROC, AUC-PR, accuracy)
  → exportar_onnx.py (ONNX + 200 vectores de paridad)
```
`ablacion_h1.py` y `analisis_h2.py` corren después de `evaluar.py`, no en el pipeline de entrenamiento.

## Invariantes (todas verificadas por lectura del plan, no opcionales)

- **`ml/datos/` y `ml/modelos/` nunca entran a git** (ignorados). Con 20+ participantes y coordenadas, un parquet subido por error es una brecha de datos personales (Ley 29733), no un descuido.
- **Ninguna variable usa la identidad de la app** (paquete ni hash). Si se usara, un impostor cruzado se delataría por tener apps distintas y el modelo aprendería a reconocer *otro celular*, no *otra persona*.
- **División temporal, nunca aleatoria**: por fechas de Lima, iguales para todos (#169, 25/11): entrena hasta el 16/11, valida y fija umbrales del 17 al 23/11, y prueba del 24/11 al último día de cada uno (el 30 o el 02/12). Escalado y remuestreo se ajustan **solo** con datos de entrenamiento.
- Eventos con `origen: prueba` se excluyen; `origen: simulacro` **no** se excluye — son los conjuntos de prueba A y B, nunca se promedian entre sí.
- Resultados siempre **por participante y por escenario** (media ± desviación entre participantes), nunca solo el promedio global.
- `evaluar.py` reporta accuracy porque lo pide el profesor, pero **no elige el modelo** — la selección va por FAR/FRR/AUC.
- **Un modelo por participante** (~18 modelos), no un modelo global. Es detección de anomalías por persona, no clasificación multiclase (eso era la v1).
- `features.py` debe ser funciones puras, sin pandas en el cálculo por fila, porque **Steven lo reimplementa en Kotlin** (`mobile/.../inferencia/Features.kt`) y la paridad se verifica con 200 vectores (`ml/paridad/`, tolerancia < 1e-4) en CI (`ml.yml`).
- **Prueba de no-fuga obligatoria en `features.py`** (existe: `tests/test_features.py`): agregar eventos posteriores a *t* no debe cambiar las variables calculadas en *t*. Por eso la duración de la apertura evaluada NO es variable (se usa la de la app anterior), y las funciones filtran lo posterior ellas mismas.
- Etiqueta en `conjuntos.py`: 0 = dueño, 1 = otra persona. El perfil del dueño (`construir_perfil`) se arma solo con su entrenamiento; los impostores se miden contra los lugares del dueño.
- `ml/lsapp/` fue eliminado a propósito: LSApp no tiene identidad de usuario atacante, no sirve para validar un pipeline de detección de impostores.

## Qué cambió de la v1 (no asumir nada de la versión anterior)

Predicción de categoría (multiclase) → detección de anomalía por persona. Un modelo para 3 personas → ~18 modelos. F1 macro → FAR/FRR/EER/AUC. Zonas declaradas por el usuario → coordenadas en servidor + DBSCAN (ADR 0004). Gradient boosting único → 3 supervisados + 3 de una clase. Modelo en servidor → exportado a ONNX, corre en el celular.

## Validez de la muestra (M3)

La extracción también lee `calidad.cobertura_diaria` de la PC y guarda `cobertura.parquet`.
`evaluar_todos` aplica por defecto 20 días con datos y el 70 % de las ventanas entre el
inicio oficial y el último día autorizado (o el corte, si es preliminar), y `cumple_original`
dice quién cumple 28 días y 70 % de 30 (#169). Los datasets anteriores deben volver a extraerse;
no se infiere la cobertura a partir de los usos. `--exploratorio` permite los ensayos
cortos y separa sus archivos; `--codigos` elige los dueños del corte conservando a los
otros como impostores. Ver `docs/VALIDEZ_PARTICIPANTES_JUAN.md` y el protocolo de congelamiento.
