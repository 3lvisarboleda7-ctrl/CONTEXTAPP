# ml/ — datos, modelo y evaluación

**Dueño:** Juan. Detalle en [PLAN §9](../docs/PLAN.md#9-modelo-predictivo-y-evaluación).

```
ml/
├── contextapp_ml/
│   ├── extraccion.py      # Supabase → parquet (un archivo por participante)
│   ├── limpieza.py        # puntos atípicos del GPS, saneamiento de sesiones
│   ├── paradas.py         # paradas (65 m, ≥ 5 min), DBSCAN, casa y trabajo
│   ├── features.py        # variables T, L, M — NUNCA la identidad de la app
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

Para la primera entrega, `tests/` sigue vacío: pytest inicia y recoge 0 pruebas (salida 5). `python -m pytest` usa el pytest del entorno y sirve si Windows no resuelve el ejecutable de `uv run pytest`. Los módulos de ML siguen siendo descripciones pendientes de implementación.

Comprobar también las dependencias del pipeline:

```powershell
uv run python -c "import sklearn, pandas, scipy, psycopg, skl2onnx, onnxruntime, torch; print('Imports de ML OK')"
```

Estado y limitaciones locales: [ENTREGA_JUAN.md](../docs/apoyo/ENTREGA_JUAN.md#entorno-de-python-j4).

## Reglas

- **Los datos reales nunca entran a git.** Van en `ml/datos/`. Con 20+ participantes y coordenadas, un parquet subido por error es una brecha de datos personales (Ley 29733), no un descuido.
- **Ninguna variable usa la identidad de la app** (paquete ni *hash*). Si se usara, un impostor cruzado se delataría solo por tener apps distintas y el modelo aprendería a reconocer *otro celular*, no *otra persona* ([PLAN §9.2](../docs/PLAN.md#92-variables)).
- **División temporal, nunca aleatoria:** semanas 1–3 entrenar, semana 4 validar y fijar umbrales, semana 5 probar. La escala de variables y el remuestreo se ajustan **solo** con los datos de entrenamiento.
- Los eventos con `origen: prueba` se excluyen. Los de `origen: simulacro` **no**: son los conjuntos de prueba A y B.
- Todo resultado se reporta **por participante y por escenario**, con media ± desviación entre participantes. Nunca solo el promedio.
- La *accuracy* se reporta porque la pide el profesor, pero **no elige el modelo** ([PLAN §9.6](../docs/PLAN.md#96-métricas)).

---

## Hoja de ruta (Juan)

Sigue el cronograma del [PLAN §13.2](../docs/PLAN.md#132-detalle-semanal). Además de `ml/`, incluye `backend/paradas/` y los documentos que te tocan, para que tengas todo en un lugar.

**Cómo trabajar.** Una rama por tema (`juan/<tema>`) y *pull request* a `main` ([README → Ramas](../README.md#ramas-y-flujo-de-trabajo)). Para preparar el entorno: `uv sync` en `ml/` y en `backend/`. Hoy los archivos de `contextapp_ml/` solo tienen su descripción: el código empieza contigo.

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
2. **`extraccion.py`**: Supabase → parquet en `ml/datos/`, un archivo por participante y tipo de dato. Nada de esto entra a git.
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

### S3–S4 (27/10–09/11): los 6 algoritmos

| Semana | Qué | Dónde |
|---|---|---|
| S3 | Con 1 semana de datos: regresión logística, árbol de decisión y *k* vecinos. Primeras métricas, aunque sean malas | `modelos.py`, `evaluar.py` |
| S4 | Los 6 completos con 2 semanas (preliminar): + Random Forest, MLP, Isolation Forest y autoencoder. Reportar la **brecha entre supervisados y de una clase**: es un hallazgo en sí | `modelos.py` |
| S4 | Revisar con el equipo el protocolo de simulacros antes de que empiecen el 09/11 | `docs/PROTOCOLO_SIMULACROS.md` |

**`evaluar.py` desde el primer día** calcula FAR, FRR, EER, AUC-ROC, AUC-PR y *accuracy*, por participante y por escenario, y guarda en `ml/reportes/`. No dejes las métricas para el final: si eliges mal la métrica, eliges mal el modelo.

### S5–S6 (10–23/11): ONNX y paridad

1. **`exportar_onnx.py`**: `skl2onnx` para los de scikit-learn, `torch.onnx` para el autoencoder.
2. **Los 200 vectores de paridad** en `ml/paridad/`: entrada y puntaje esperado, en un formato que Kotlin pueda leer (JSON o CSV). Es el contrato con Steven ([PLAN §12.1](../docs/PLAN.md#121-interfaces-entre-integrantes)) y una prueba de `ml.yml`. Tolerancia < 1e-4.
3. Pipeline final cerrado antes del **23/11**, para que la evaluación final no sea también depuración.

### S7 (24–30/11): evaluación final

Es tu semana más importante. El dataset se congela el 23/11.

1. Los tres conjuntos de prueba, reportados **por separado**.
2. **Ablación H1**: T vs. LT vs. LTM por participante, con la diferencia de AUC y su intervalo de confianza del 95 % por *bootstrap*. **Se reporta sea positiva o no**: un resultado negativo es un hallazgo válido ([ADR 0003](../docs/adr/0003-ubicacion-como-hipotesis.md)).
3. **Análisis H2**: métricas por rango de edad, estado civil e ingresos. Solo descriptivo, sin afirmaciones causales: con n ≈ 20 no alcanza.
4. Esperable: AUC de 0,58–0,66 en condiciones reales según MobileB2C; ≥ 0,75 en impostores cruzados sería buen resultado. Y detección baja en el escenario B, que se **declara como limitación**.

### S8–S10 (01–21/12)

| Semana | Qué | Dónde |
|---|---|---|
| S8 | Selección del modelo (por FAR, FRR y AUC, no por *accuracy*), interpretabilidad (importancia de variables del Random Forest) y figuras | `reportes/`, `paper/` |
| S9 | Redacción de métodos y resultados del artículo | `paper/` |
| S10 | Discusión y limitaciones: muestreo por conveniencia, n pequeño, escenario B, impostores cruzados como aproximación | `paper/` |
