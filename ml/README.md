# ml/ — datos, modelo y evaluación

**Dueño:** Juan. Detalle en [PLAN §9](../docs/PLAN.md#9-modelo-predictivo-y-evaluación).

Pipeline S6 y preparación S7 (17/11): [comandos, criterio de selección y pendientes](../docs/PIPELINE_JUAN.md).
`contextapp_ml.pipeline` conecta entrenamiento, validación, medida y entrega
ONNX/manifiesto por persona; `interpretabilidad` y `analisis_s7` generan
permutación, SHAP opcional, H1/H2, figuras y diagnósticos M14/M15.
`experimento_movimiento` compara M13 sin cambiar las variables del launcher.
Los siete cuadernos de `notebooks/` importan `cuadernos.evaluar_algoritmo` (tabla) y
`cuadernos.graficar` (barras T/LT/LTM por escenario de prueba), y
se versionan sin salidas. Leen `CONTEXTAPP_DATOS` o, si no está definida, el corte
más reciente de `ml/datos/corte_*` (en uno preliminar, hasta su fecha). Todo está probado con datos sintéticos; falta la
corrida con el histórico real y el ensayo completo con Elvis y Steven.

```
ml/
├── contextapp_ml/
│   ├── geo.py             # distancia haversine (Python puro, Kotlin la replica)
│   ├── extraccion.py      # Supabase + PC → parquet (un archivo por participante)
│   ├── limpieza.py        # puntos atípicos del GPS, saneamiento de sesiones
│   ├── exclusiones.py     # uso inducido y simulacros técnicos, con su motivo (25/11)
│   ├── paridad_features.py # eventos sintéticos → variables para Features.kt (#95)
│   ├── paradas.py         # paradas (65 m, ≥ 5 min), DBSCAN, casa y trabajo
│   ├── features.py        # variables T, L, M — NUNCA la identidad de la app
│   ├── validez.py         # dueños válidos: 20 días y 70 % de cobertura (M3, #169)
│   ├── conjuntos.py       # impostores cruzados filtrados, simulacros A y B
│   ├── modelos.py         # LR, árbol/RF, MLP, kNN, IForest, autoencoder
│   ├── evaluar.py         # FAR, FRR, EER, AUC-ROC, AUC-PR, accuracy
│   ├── ablacion_h1.py     # T vs. LT vs. LTM con bootstrap
│   ├── analisis_h2.py     # descriptivo por perfil
│   └── exportar_onnx.py   # ONNX + los 200 vectores de paridad
├── paridad/               # vectores de prueba compartidos con Kotlin
├── notebooks/             # exploración (no producción)
├── reportes/              # métricas y figuras versionadas
├── tests/
├── datos/                 # parquet y exportaciones — IGNORADO por git (datos personales)
└── modelos/               # artefactos entrenados — IGNORADO por git
```

## Uso

```powershell
cd ml
uv sync --locked
uv run python -m pytest tests
```

GitHub Actions ejecuta `ruff` y estas pruebas en cada PR que cambie `ml/` ([workflow ML](../.github/workflows/ml.yml)). No necesita credenciales de Supabase. La paridad Python–ONNX CPU se comprueba con 200 vectores sintéticos. La prueba Kotlin/Android también pasó en emulador; el workflow separado [Paridad Android](../.github/workflows/paridad-android.yml) permite repetirla. Falta probar los celulares físicos.

Las pruebas usan solo datos inventados (`tests/conftest.py`). `python -m pytest` usa el pytest del entorno y sirve si Windows no resuelve el ejecutable de `uv run pytest`.

`exportar_carpeta` acepta umbrales en cero y convierte los umbrales de NumPy a
`float`. Las métricas admiten `None` y tuplas (listas en JSON). Una fecha de
corte de tipo incorrecto, como `None`, da un `TypeError` descriptivo antes de
crear archivos; las fechas de texto mal formadas dan `ValueError`.

Implementados: `extraccion`, `limpieza`, `paradas`, `features`, `conjuntos`, `modelos`, `evaluar`, `exportar_onnx` y la referencia sintética `paridad`. También están implementados `ablacion_h1` y `analisis_h2` ([uso y límites](../docs/HIPOTESIS_JUAN.md)); sus resultados del estudio y la comprobación en celulares físicos siguen pendientes.

### Muestra válida (M3)

Por defecto, `evaluar_todos` solo reporta dueños con 20 días con datos y al
menos 70 % de las ventanas entre su inicio oficial y su último día autorizado (el 30,
o el 02/12 si llega antes; en un corte preliminar, hasta el día anterior al corte). El
informe dice también quién cumple la regla original, 28 días y 70 % de 30 días
(`cumple_original`, #169). La extracción añade
`calidad.cobertura_diaria` de la PC y guarda `cobertura.parquet`. Hace falta
volver a extraer para incluirla; sin evidencia no se declara validez.
`--exploratorio` conserva los ensayos técnicos y los identifica en archivos
separados. `--codigos` selecciona los dueños de un corte, manteniendo al resto
como impostores. [Criterios y límites](../docs/VALIDEZ_PARTICIPANTES_JUAN.md).
[Preparación de los cortes del 25/11, 27/11 y 06/12](../docs/PROTOCOLO_CONGELAMIENTO_JUAN.md).

### Entrenar y medir

```powershell
uv run python -m contextapp_ml.evaluar --grupo LTM   # también T y LT, para la ablación H1; en un corte preliminar, --corte AAAA-MM-DD (cuadernos: CONTEXTAPP_CORTE)
```

Por participante: entrena los 7 modelos (regresión logística, árbol, bosque, MLP, *k* vecinos, Isolation Forest, autoencoder), fija los umbrales con sus días de validación (percentiles 92 y 95 de sus aperturas críticas, o 95 y 99 de todas si tiene menos de 50 críticas; `evaluar.calibrar`) y mide cada conjunto de prueba por separado. Escribe `ml/reportes/metricas_<grupo>.csv` (una fila por participante, algoritmo y conjunto, identificado por su código `Pxx`, nunca por su UUID) y `resumen_<grupo>.csv` (media ± desviación entre participantes). Un conjunto sin eventos de otra persona (por ejemplo, nadie hizo un simulacro B) no se reporta.

Todos los modelos devuelven un puntaje que crece con la probabilidad de que **no** sea el dueño. Los de una clase entrenan solo con las filas del dueño. Con datos inventados ya se ve la brecha que el plan pide reportar: los supervisados pueden fallar con un impostor distinto de los que vieron (un simulacro de madrugada), mientras que los de una clase lo detectan.

### Sacar el dataset

```powershell
cd ml
uv run --env-file ../infra/.env python -m contextapp_ml.extraccion   # → ml/datos/<código>/<tabla>.parquet
```

Necesita dos cadenas de conexión, las de `infra/.env`, que nunca se versiona: `SUPABASE_DB_URL` (participantes, `ubicaciones` y `simulacros`) y `SERVICIOS_DB_URL`, el Postgres de la PC, donde viven `usos`, `sesiones` y `movimiento` desde la versión 2.2 del plan ([§8.5](../docs/PLAN.md#85-capacidad-hasta-80-participantes-en-el-plan-gratuito)). **Esas tablas las llena el consumidor de ingesta**: si la Fase 1 está parada en la PC, los eventos esperan en el outbox y las tablas no crecen. Sin el paquete ni el *hash* de la app, sin los eventos de `origen: prueba`, con todas las horas en America/Lima y con `recibido_en` aparte, para detectar relojes mal puestos (#17). **Cada extracción borra de `ml/datos/` la carpeta de quien se retiró:** quien tenga el dataset en otra máquina tiene que volver a correrla para cumplir con ese retiro.

### Referencia de eventos a variables (#95)

[paridad/FEATURES.md](paridad/FEATURES.md) documenta 100 casos sintéticos, sus
128 vectores de 49 variables, perfiles y parámetros para Steven. Se generan y
comprueban con `python -m contextapp_ml.paridad_features`; no requieren bases.
La comprobación desde eventos en Kotlin/Android sigue pendiente.

### Comparación contra una regla de solo ubicación

`python -m contextapp_ml.regla_ubicacion` compara el modelo elegido de cada dueño con la regla
«fuera de un lugar habitual → PIN» sobre las mismas aperturas de una corrida ya hecha, también a
igual FRR y solo en las críticas. [Comando y lectura](../docs/PIPELINE_JUAN.md#comparación-con-la-regla-de-solo-ubicación).

### Correlación entre las variables

`python -m contextapp_ml.correlaciones` mide la correlación de Spearman entre cada par de variables con
las aperturas de entrenamiento de los dueños de una corrida y la resume entre ellos. Explica por qué la
importancia por permutación se reparte entre variables parecidas. [Comando y lectura](../docs/PIPELINE_JUAN.md#correlación-entre-las-variables).

### Decisiones de las variables (`features.py`)

Criterio de selección (Juan, 03/12, #224). Se conservan señales disponibles al abrir la app: tiempo y uso (T), ubicación (L) y
movimiento (M). Los bloques se comparan con T, LT y LTM, sin usar prueba para elegir.
Se usa la categoría general, no el paquete ni su hash (reconocerían un dispositivo).
La categoría anterior se revisa como señal residual (M6). El GPS sin muestra limpia
previa queda ausente; no se usa una futura. El movimiento sin estado vigente queda
como desconocido (M13), sin cambiar la paridad con el launcher Android. El estudio
usa todas las aperturas elegibles; la app solo interviene en las críticas (M14).

- **GPS separado:** si el uso no trae coordenadas, `asociar_ubicaciones` usa la última muestra limpia disponible del mismo participante y origen, con antigüedad máxima de 15 min. Conserva las coordenadas presentes y nunca enlaza una muestra futura. El evaluador lo aplica antes de calcular los conjuntos y sus variables.
- **La duración de la apertura que se evalúa no es variable:** el launcher decide al abrir la app, cuando esa duración todavía no existe. Se usa la de la app anterior de la sesión (`log_duracion_anterior`). Igual con las críticas de la sesión: se cuentan solo hasta este evento.
- Franjas de 6 h para la frecuencia de un lugar; *k* = 5 vecinos; distancias en escala `log1p` con tope de 50 km. Sin ubicación: `tiene_ubicacion = 0` y distancias en el tope.
- El estado de movimiento es el que trae el evento; si no trae, la última entrada a un estado en los 30 min previos.
- El perfil del dueño (lugares y su historial) se arma **solo con sus días de entrenamiento**. Los eventos de un impostor cruzado se miden contra los lugares del dueño, con la sesión y el movimiento propios del impostor.

Comprobar también las dependencias del pipeline:

```powershell
uv run python -c "import sklearn, pandas, scipy, psycopg, skl2onnx, onnxruntime, torch; print('Imports de ML OK')"
```

Estado y limitaciones locales: [ENTREGA_JUAN.md](../docs/apoyo/ENTREGA_JUAN.md#entorno-de-python-j4).

## Reglas

- **Si dueño e impostor se comportan igual, el AUC tiene que rondar 0,5.** Lo comprueba `tests/test_controles.py` con el pipeline completo: fuera de ahí hay una fuga, no un buen modelo. Tiene que seguir pasando después de tocar `conjuntos.py`, `features.py` o `evaluar.py`. Los hallazgos de estas pruebas están en [docs/HALLAZGOS.md](../docs/HALLAZGOS.md).
- **Los datos reales nunca entran a git.** Van en `ml/datos/`. Con 20+ participantes y coordenadas, un parquet subido por error es una brecha de datos personales (Ley 29733), no un descuido.
- **Ninguna variable usa la identidad de la app** (paquete ni *hash*). Si se usara, un impostor cruzado se delataría solo por tener apps distintas y el modelo aprendería a reconocer *otro celular*, no *otra persona* ([PLAN §9.2](../docs/PLAN.md#92-variables)).
- **División temporal, nunca aleatoria:** por fechas de Lima, iguales para todos (#169, 25/11): entrena hasta el 16/11, valida y fija umbrales del 17 al 23/11, y prueba del 24/11 al último día de cada uno (el 30 o el 02/12). Lo anterior al día 1 de cada participante se quita al limpiar (`recortar_al_inicio`). La escala de variables y el remuestreo se ajustan **solo** con los datos de entrenamiento.
- Los eventos con `origen: prueba` se excluyen. Los de `origen: simulacro` **no**: son los conjuntos de prueba A y B, pero solo los de un simulacro válido (`simulacros_validos` en `conjuntos.py`): cerrado, de hasta 60 min (el tope de la app) y empezado dentro de la ventana habilitada. La `0021` exigía los días 24 a 30 del dueño. Con la `0024`, los simulacros se abren para todos desde el 24/11 hasta el fin de su recolección (tope 02/12). El servidor usa su propio reloj y `ml/` la de `iniciado_en`, que es la del celular (el servidor le tolera hasta 1 h de diferencia). Un reloj atrasado cerca de la medianoche puede dejar fuera un simulacro bueno, nunca meter uno inválido. Los que se abrieron antes, probando la app (S13), quedan fuera.
- Todo resultado se reporta **por participante y por escenario**, con media ± desviación entre participantes. Nunca solo el promedio.
- La *accuracy* se reporta porque la pide el profesor, pero **no elige el modelo** ([PLAN §9.6](../docs/PLAN.md#96-métricas)).

---

## Hoja de ruta (Juan)

Sigue el cronograma del [PLAN §13.2](../docs/PLAN.md#132-detalle-semanal) y, desde el 22/11, el [PLAN §13.4](../docs/PLAN.md#134-cronograma-desde-el-2211-presentación-final-el-0812). Además de `ml/`, incluye `backend/paradas/` y los documentos que te tocan, para que tengas todo en un lugar.

**Cómo trabajar.** Una rama por tema (`juan/<tema>`) y *pull request* a `main` ([README → Ramas](../README.md#ramas-y-flujo-de-trabajo)). Para preparar el entorno: `uv sync` en `ml/` y en `backend/`.

### Ramas de Juan y CI del repositorio del equipo

Publicar las ramas en `3lvisarboleda7-ctrl/CONTEXTAPP`. El origen y el destino
del PR deben ser ese repositorio: rama `juan/<tema>` → `main`. Así las
comprobaciones se ejecutan y se revisan en el repositorio del equipo.

Una sola vez, desde la carpeta local del proyecto, añadir el remoto si todavía
no existe y comprobar su dirección:

```console
git remote add equipo https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP.git
git remote get-url equipo
```

Para cada tema, con los cambios anteriores guardados:

```console
git fetch equipo
git switch -c juan/<tema> equipo/main
```

Después de hacer los cambios, comprobarlos y crear los commits:

```console
git push -u equipo juan/<tema>
```

Abrir el enlace para crear el PR que muestra Git al publicar la rama y elegir
`main` como destino en el repo del equipo. Si está instalada y autenticada la
CLI de GitHub, también se puede usar:

```console
gh pr create --repo 3lvisarboleda7-ctrl/CONTEXTAPP --base main --head juan/<tema>
```

Un PR que modifica `ml/**` o `.github/workflows/ml.yml` dispara el workflow
`ML` automáticamente, incluso en borrador. Comprobar en el PR que la ejecución
pertenece al repositorio del equipo, que su evento es `pull_request` y que
termina en verde antes de fusionar. Los workflows se filtran por las rutas
cambiadas: no se espera que todos corran en un PR solo de documentación.

> **Entrega de modelos (decisión H, 08/11):** cada modelo va en su carpeta, con `modelo.onnx` y `manifiesto.json` según [`contracts/archivos/manifiesto_modelo.v1.json`](../contracts/archivos/manifiesto_modelo.v1.json). El manifiesto lleva el `sha256`, el tamaño, un solo par de umbrales en la escala del modelo, la paridad (error máximo ≤ 1e-4 en los vectores) y la trazabilidad (corte y commit). Elvis lo publica con `python -m registro_svc.publicar <carpeta>` (backend/README.md), que rechaza la carpeta si algo no cuadra.

> **Plan 2.4 (22/11):** la migración `0024` fija el 02/12 como tope de recolección para todos y abre los simulacros desde el 24/11. Los cortes preliminares son el 25/11 (tanda 1) y el 27/11 (tanda 2). El corte definitivo de todos es el 06/12, cuando termina la gracia de 3 días de la `0019`, con un ensayo el 03/12 (decidido el 02/12). Como antecedente, el plan 2.3 (06/11, ajustado el 08/11) fijaba el tope en el 15/12, las tandas en el 03/12 y el 07/12 y el corte de todos en el 16/12. El histórico de uso vive en la PC: `extraccion.py` lee de las dos bases. Desde el 27/10, Elvis lleva esta hoja de ruta; S1 y S2 (limpieza, paradas, variables y conjuntos) quedaron hechas el 27/10 con datos inventados y falta validarlas con datos reales.

**Lo que ya existe:**
- En RabbitMQ ([infra/rabbitmq/definitions.json](../infra/rabbitmq/definitions.json)) está tu cola `paradas.q` con su DLQ, suscrita a `ubicacion.muestreada` (más `consentimiento.cambiado` y `participante.retirado`).
- En Postgres de servicios ([infra/postgres/init/01_esquemas.sql](../infra/postgres/init/01_esquemas.sql)) está creado, vacío, el esquema `paradas`.
- El arnés de pruebas SQL de Elvis y `fn_publicar_evento`, que garantiza que ningún evento entra sin consentimiento vigente.

> **Lo que cambió para ti con la v2.** Tu trabajo es el que cambió más, porque el problema es otro.
>
> | v1 | v2 |
> |---|---|
> | Predecir **qué categoría** usará en 15 min (clasificación multiclase) | Decidir si el uso **es del dueño o no** (detección de anomalías por persona) |
> | Un modelo para los 3 integrantes | **Un modelo por participante**, ~18 modelos |
> | Etiqueta: la categoría dominante en la ventana siguiente | Etiqueta: impostores cruzados y simulacros. **No hay robos reales** |
> | F1 macro, top-2 | FAR, FRR, EER, AUC-ROC, AUC-PR |
> | Zonas declaradas por el usuario, solo el `zonaId` en el servidor | **Coordenadas en el servidor**: tú detectas paradas y lugares habituales con DBSCAN ([ADR 0004](../docs/adr/0004-coordenadas-en-el-servidor.md)) |
> | Gradient boosting | 3 supervisados exigidos + 3 de una clase |
> | El modelo corre en el servidor | **Exportas a ONNX** y tu `features.py` debe coincidir con el Kotlin de Steven |
>
> `ml/lsapp/` se eliminó: LSApp es un dataset de uso de apps sin identidad de usuario atacante, así que no sirve para validar un pipeline de detección de impostores.

### Para el martes 13/10 (domingo 11 y lunes 12)

No estás en el camino crítico, pero sí tienes tres entregables ([PLAN §14.1](../docs/PLAN.md#141-orden-de-ejecución-domingo-11-y-lunes-12)):

1. **`docs/ALCANCE.md`** — una página para el profesor: objetivos, beneficios, qué está dentro y fuera del alcance, y los criterios medibles ([PLAN §2](../docs/PLAN.md#2-problema-objetivos-y-beneficios), [§4](../docs/PLAN.md#4-alcance-supuestos-y-límites), [§15](../docs/PLAN.md#15-criterios-de-éxito-medibles)). Que lo entienda alguien ajeno al proyecto.
2. **`docs/GUIA_INSTALACION.md`** — media página, los 7 pasos de [PLAN §11.3](../docs/PLAN.md#113-guía-de-instalación-media-página) con capturas y los pasos de batería por marca (Xiaomi, Samsung, Motorola, Huawei) que Steven anote. Se reparte impresa y por QR el 13/10: es lo que decide si las 20 instalaciones capturan datos o no.
3. **Catálogo inicial de apps críticas** — una migración con los bancos y billeteras peruanas, su paquete real y `es_critica = true`. Para confirmar cada paquete: `adb shell pm list packages -3` en un celular con esas apps. Esa lista personal no se sube al repo; solo sirve para armar el catálogo. Elvis revisa y aplica la migración.
4. **`docs/BIBLIOGRAFIA.md`** con las fuentes de [PLAN §20](../docs/PLAN.md#20-bibliografía-verificada), cada una con DOI o arXiv comprobable.
5. **Entorno:** `uv sync` en `ml/`. Ojo: ahora instala `torch` y `onnxruntime`, así que la primera vez descarga bastante.

### S1 (13–19/10): limpieza y paradas con los datos del piloto

1. Rama `juan/paradas`.
2. **`extraccion.py`**: Supabase y el Postgres de la PC → parquet en `ml/datos/`, un archivo por participante y tipo de dato. Nada de esto entra a git.
3. **`limpieza.py`** (Pereira y Sofia 2023): descartar muestras con precisión mala, saltos imposibles (velocidad implícita absurda entre dos puntos) y duplicados. Pruebas con casos hechos a mano en `ml/tests/`.
4. **`paradas.py`**: paradas con radio de 65 m y permanencia mínima de 5 min, descartando las de menos de 120 s; agrupamiento con DBSCAN. Casa = lugar con más tiempo entre 20:00 y 04:00 en días hábiles; trabajo o estudio = más tiempo entre 09:00 y 17:00.
5. Validarlo con **tus propios datos del piloto**, donde sabes dónde estuviste: si el algoritmo no encuentra tu casa, está mal.

**Listo cuando:** sobre los datos de los 3 celulares, las paradas detectadas coinciden con los lugares que los tres reconocen, y las pruebas pasan.

### S2 (20–26/10): variables y conjuntos de prueba

1. **`features.py`** — las cuatro familias de [PLAN §9.2](../docs/PLAN.md#92-variables): T (hora en seno y coseno, día de la semana, hábil o fin de semana), app (categoría, `es_critica`, posición en la sesión, segundos desde el desbloqueo, categoría anterior, críticas abiertas en la sesión, duración), L (en lugar habitual, distancia al más cercano, frecuencia en esa franja, distancia a los *k* vecinos) y M (estado, velocidad aproximada).
   - **Prueba de no-fuga:** agregar eventos posteriores a *t* no cambia las variables calculadas en *t*. Escríbela antes del resto.
   - Escribe `features.py` pensando en que Steven tiene que reimplementarlo en Kotlin: funciones puras, sin dependencias raras, sin pandas en el cálculo por fila.
2. **`conjuntos.py`** — los tres conjuntos, separados:
   - *Impostores cruzados*: eventos de otros participantes en los mismos días, **descartando las categorías que el dueño nunca usa**. Sin ese filtro el resultado sale inflado.
   - *Simulacros A* y *Simulacros B*, por separado. Nunca se promedian.

### S4–S5 (03–16/11): los 6 algoritmos

| Semana | Qué | Dónde |
|---|---|---|
| S4 | Con 1 semana de datos: regresión logística, árbol de decisión y *k* vecinos. Primeras métricas, aunque sean malas | `modelos.py`, `evaluar.py` |
| S5 | Los 6 completos con 2 semanas (preliminar): + Random Forest, MLP, Isolation Forest y autoencoder. Reportar la **brecha entre supervisados y de una clase**: es un hallazgo en sí | `modelos.py` |
| S5 | Revisar con el equipo el protocolo de simulacros antes de que empiecen el 24/11 | `docs/PROTOCOLO_SIMULACROS.md` |

**`evaluar.py` desde el primer día** calcula FAR, FRR, EER, AUC-ROC, AUC-PR y *accuracy*, por participante y por escenario, y guarda en `ml/reportes/`. No dejes las métricas para el final: si eliges mal la métrica, eliges mal el modelo.

### S6–S7 (17–30/11): ONNX y paridad

1. **`exportar_onnx.py`**: implementado con `skl2onnx` para clasificadores e Isolation Forest y grafos ONNX equivalentes para kNN y la red Linear/ReLU/MSE del autoencoder, comprobados numéricamente contra Python.
2. **Los 200 vectores de paridad** en `ml/paridad/`: entrada y puntaje esperado, en un formato que Kotlin pueda leer (JSON o CSV). Es el contrato con Steven ([PLAN §12.1](../docs/PLAN.md#121-interfaces-entre-integrantes)) y una prueba de `ml.yml`. Tolerancia < 1e-4.
3. El 23–24/11 se ensaya el pipeline con la extracción disponible y se definen el reparto de días y la regla de dueño válido. El pipeline se ensaya el 03/12 y el final se corre el 06/12 con el corte oficial de todos.

### S8 (01–07/12): evaluación final

El 25/11 se congela la tanda 1 y se publican sus modelos. El 26/11 se entregan al profesor la evaluación preliminar y H1. El 27/11 se congela la tanda 2. La segunda entrega preliminar al profesor es el 01/12. Tras el fin de la recolección el 02/12, se ensaya el corte el 03/12 y se congela a todos el 06/12, cuando termina la gracia de 3 días de la `0019`. La evaluación definitiva de H1 y H2 es el 06/12; los modelos finales se publican en dev el 07/12, para llegar con ellos a la presentación del 08/12.

1. Los tres conjuntos de prueba, reportados **por separado**.
2. **Ablación H1**: T vs. LT vs. LTM por participante, con la diferencia de AUC y su intervalo de confianza del 95 % por *bootstrap*. **Se reporta sea positiva o no**: un resultado negativo es un hallazgo válido ([ADR 0003](../docs/adr/0003-ubicacion-como-hipotesis.md)).
3. **Análisis H2**: métricas por rango de edad, estado civil e ingresos. Solo descriptivo, sin afirmaciones causales: con n ≈ 20 no alcanza.
4. Esperable: AUC de 0,58–0,66 en condiciones reales según MobileB2C; ≥ 0,75 en impostores cruzados sería buen resultado. Y detección baja en el escenario B, que se **declara como limitación**.

### Selección, artículo y presentación (28/11–08/12)

| Fecha | Qué | Dónde |
|---|---|---|
| 28/11 | Selección del modelo (por FAR, FRR y AUC, no por *accuracy*) y figuras | `reportes/`, `paper/` |
| 06/12 | Borrador del artículo con métodos y resultados | `paper/` |
| 06/12 | H2 y discusión y limitaciones: muestreo por conveniencia, n pequeño, escenario B, impostores cruzados como aproximación | `paper/` |

La interpretabilidad (importancia de variables del Random Forest) sigue en la hoja de ruta; el §13.4 no le asigna un día propio. Ensayo general el 07/12 y presentación final el 08/12.

## Exportación ONNX y referencia para Android

`contextapp_ml.exportar_onnx.exportar` exporta un modelo ya ajustado con
su escalado y comprueba sus puntajes contra ONNX Runtime CPU antes de escribirlo.
Soporta las siete variantes de `modelos.py`, incluyendo kNN y autoencoder.
La entrada es float32; el puntaje de salida usa float64 para preservar la
precisión de kNN en casos con pocos ejemplos y distancias grandes.

Antes, cada corte se congela con `contextapp_ml.congelar` (`--corte` y
`--codigos` del grupo): extracción en `datos/corte_<fecha>/`, huellas `sha256` y
registro, y `--verificar` para comprobar que nadie la tocó. Con `--preliminar` (las tandas del 25 y el 27/11, PLAN §13.4) acepta a quien sigue recolectando y deja solo lo de antes de las 00:00 de Lima del día del corte, por la hora del celular. El tope (02/12) y la apertura de los simulacros (24/11) de la `0024` están en `conjuntos.py`. Detalle en el
[protocolo de congelamiento](../docs/PROTOCOLO_CONGELAMIENTO_JUAN.md#extracción-y-trazabilidad).

Para publicarlo, `exportar_carpeta` deja en una carpeta `modelo.onnx`,
`manifiesto.json` y, en LT y LTM, `perfil.json`: el perfil del dueño con el que
se entrenó (`perfil=`, contrato `perfil_dueno.v1`, #172), que el celular necesita
para las variables de ubicación. `construir_perfil` deja sus coordenadas con 4
decimales, como el servidor. El resto va en `manifiesto.json` según [`manifiesto_modelo.v1`](../contracts/archivos/manifiesto_modelo.v1.json)
(decisión H), que es lo que lee `registro_svc.publicar`:

```python
exportar_carpeta(modelo, "ml/datos/modelos/P02", vectores,
                 participante_id=uuid, version="2026-12-03-ltm", grupo="LTM",
                 umbral_medio=p95, umbral_alto=p99, metricas=metricas,
                 corte="2026-12-03", commit="<commit del código>",
                 perfil=evaluar.perfil_de(tablas, uuid))  # LT y LTM (#172)
```

Valida todo antes de escribir (uuid, versión, umbrales finitos con el alto ≥
el medio, corte como fecha, commit), así que con un dato inválido no queda
ningún archivo nuevo; escribe el manifiesto al final. Una métrica que no se
pudo calcular (NaN) queda como `null`, porque NaN no es JSON. La carpeta va
dentro de `ml/datos/`: no entra a git.

Al volver a exportar un modelo T en una carpeta usada por un LT o un LTM,
el exportador elimina el `perfil.json` anterior después de guardar el
manifiesto de T.

En [paridad/README.md](paridad/README.md) están el contrato, 200 vectores
sintéticos y siete modelos de demostración. La comprobación Python–ONNX forma
parte de las pruebas de ML. Kotlin/Android CPU pasó en un emulador; latencia y batería en celulares físicos siguen pendientes.

Los registros de `origen=prueba` pueden usarse para un ensayo interno explícito.
No se convierten en `real` ni entran al evaluador oficial.
El [informe del piloto del 02/11](../docs/PILOTO_INTERNO_2026-11-02.md)
describe un ensayo temporal reducido de 3/2/2 días y sus límites.
