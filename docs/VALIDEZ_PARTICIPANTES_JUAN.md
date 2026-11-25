# Participantes válidos en la evaluación (M3)

Juan Medina — 07/11/2026. Implementa el criterio de PLAN §6.1 para los dueños
que entran al informe y a la media entre participantes.

## Regla vigente desde el 25/11 (#169)

- Al menos **20 días con datos**, en vez de 28.
- Al menos **70 % de las ventanas entre el inicio oficial y el último día autorizado** de cada
  persona: su día 30 o el 02/12, lo que llegue primero. En un corte preliminar, hasta el día
  anterior al corte, para no contar como perdidos los días que todavía no llegan.
- El informe agrega `cumple_original`: quién cumple la regla de abajo, sin cambiarla.

Lo demás sigue igual. Con el tope del 02/12, la regla original solo la puede cumplir quien
empezó hasta el 05/11.

## Criterio original (07/11)

- Al menos **28 fechas locales con datos** en los 30 días oficiales.
- Al menos **70 % de las 2.880 ventanas esperadas** (30 × 96 ventanas de 15 min).
  **Desde el 08/11, `calidad.cobertura_diaria` cuenta cada ventana por la hora del evento** (S14): antes la contaba por la hora de llegada, y Android manda los eventos en tandas (M15), así que con el 70 % habrían quedado fuera P04, P01 y P22 sin que les faltaran datos. El cálculo de `validez.py` no cambia: lee la misma tabla, que se recalculó desde la copia cruda con `calidad_svc.recalcular`.
  El límite es inclusivo: 2.016 ventanas pasan; 2.015 no.
- Los días sin datos permanecen en el denominador. No se calcula el porcentaje
  solo sobre los días observados, porque ocultaría los días perdidos.
- El día inicial es `participantes.inicio_recoleccion` convertido al día de Lima.
  Se cuentan fechas en `[inicio, inicio + 30 días)`; se excluyen las anteriores
  y las posteriores. Cada persona tiene su propio periodo.
- Una fecha cuenta como día con datos si su número de ventanas es mayor que cero.
- Una persona retirada no entra como dueño, aunque conserve una copia vieja
  del dataset. La extracción sigue eliminando los archivos del retirado.

La cobertura procede de **`calidad.cobertura_diaria`**, en el Postgres de la PC.
Ese servicio cuenta cualquier evento recibido, descarta `origen: prueba` y
usa el instante de recepción del servidor. No se estima la cobertura con usos
de apps, GPS o el número de aperturas. El modo de contar es el del servicio
existente; este cambio no altera el consumidor ni sus tablas.

## Cambios

- `extraccion.py` añade esa consulta a la PC, conserva la fecha local `dia`
  y guarda `cobertura.parquet` por código junto con las otras tablas.
- `validez.participantes()` produce un informe de evidencia y motivos.
- `evaluar_todos()` evalúa solo dueños válidos por defecto. Las cuentas con
  usos de prueba únicamente no se convierten en dueños del estudio.
- Se mantienen los otros participantes como **impostores cruzados**, en los
  días que se solapan, como establece PLAN §6.2. M3 limita los dueños cuyos
  resultados se promedian; no cambia ese protocolo de impostores.
- La línea de comandos escribe `validez_<grupo>.csv` con códigos y motivos,
  sin UUID. Si nadie cumple, produce informes vacíos con cabeceras y no inventa métricas.

Sin inicio oficial o sin cobertura exportada no se certifica validez: el
informe indica `sin_inicio_oficial` o `sin_cobertura_exportada`, con cantidades
desconocidas vacías. Una tabla exportada pero vacía sí acredita cero ventanas.
Las fechas duplicadas y los conteos diarios inválidos se rechazan como error
del dataset, en vez de inflar los días o corregirlos silenciosamente.

## Usar con el dataset real

Hay que **volver a extraer**, porque las extracciones anteriores no incluían
`cobertura.parquet`. El servicio de calidad debe haber preparado su esquema
en la PC. La consulta añadida es de solo lectura; no hay migración ni cambios
en las bases con esta entrega.

Desde `ml/`:

```console
uv run --locked --env-file ../infra/.env python -m contextapp_ml.extraccion
uv run --locked python -m contextapp_ml.evaluar --grupo LTM
```

Para ensayos técnicos con datos cortos o sin cobertura:

```console
uv run --locked python -m contextapp_ml.evaluar --grupo LTM --exploratorio
```

Ese modo marca las filas como `exploratorio`, lo avisa en pantalla y utiliza
archivos `exploratorio_validez_*`, `exploratorio_metricas_*` y
`exploratorio_resumen_*`. No reemplaza los archivos de la evaluación por
validez. `evaluar_dueno()` se mantiene como función de bajo nivel para ensayos
y pruebas: la selección de la muestra se aplica en `evaluar_todos()`.

Cumplir 28 días/70 % es un criterio de completitud, no la certificación de que
ya acabaron los treinta días, de que el dataset está congelado o de que el
modelo cumple las metas. Eso se comprueba con el
[procedimiento de congelamiento](PROTOCOLO_CONGELAMIENTO_JUAN.md).
`--codigos P02 P04 P11` permite elegir explícitamente los dueños del grupo
que ya terminó, sin eliminar los demás como impostores. Se rechazan códigos
desconocidos y listas vacías; la selección no se deduce del reloj de la máquina.

## Evidencia técnica

Las pruebas cubren el límite exacto del 70 %, los 27 frente a 28 días, el día
local frente a UTC, los extremos del periodo, evidencia ausente, días vacíos,
retirados, duplicados, conteos inválidos y la conservación de los impostores.
También ejecutan la consulta SELECT en tablas sintéticas locales y pasan por
normalización, parquet y selección del evaluador; no consultan proyectos ni
la PC del equipo.

Se comprobaron los **25 casos nuevos rompiendo deliberadamente 17 reglas**:
todos fallaron ante al menos un defecto. El código alterado se ejecutó en una
copia separada y se restauró tras cada ensayo.
[Evidencia de las mutaciones](evidencia/mutaciones_m3_juan.json).

El arreglo del inicio del reparto y del perfil (#97) sigue siendo una entrega
independiente. M3 no lo incorpora ni modifica el cálculo de variables, ONNX,
umbrales o el contrato del #96.
