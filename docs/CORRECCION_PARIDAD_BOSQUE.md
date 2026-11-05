# Corrección de paridad del bosque — Juan Medina — 04/11/2026

Base: PR #77, commit `92c8652d6053473767acb1ab11078bac82a17602`.

## Problema y corrección

El bosque real podía caber en 5 MiB y aun así fallar al comparar sus puntajes con Python. El convertidor habitual usa el operador ONNX Scaler, que multiplica por el inverso de la desviación. En scikit-learn 1.9.1, fijado por uv.lock, StandardScaler convierte media y escala al tipo de entrada y ejecuta resta y división. Un pequeño redondeo puede cambiar la hoja visitada por un árbol.

Para el bosque, el exportador convierte directamente el clasificador ya ajustado y antepone Sub y Div float32, con la media y la escala ajustadas. Conserva la entrada float32 y la salida float64 del contrato. La función puntaje de Python y los árboles aprendidos no cambian; tampoco se modifica la configuración de 100 árboles, profundidad 12 y mínimo 5 muestras por hoja.

La tolerancia sigue siendo menor que 1e-4 y el límite sigue siendo menor que 5 MiB.

## Regresión reproducible

Desde ml/:

```console
uv run --locked python -m pytest tests/test_paridad_bosque.py -q
```

La prueba usa las configuraciones reales del bosque en T, LT y LTM: 18.900 filas sintéticas, 3.150 clase dueño y 15.750 clase otros. Genera 1.200 entradas float32 próximas a cortes de árboles en cada grupo; comprueba exportación, tamaño, puntajes y familia random_forest. Solo se limita el paralelismo al convertir para no abrir pools por cada núcleo.

La regresión LTM falla sobre el exportador del PR #77. Con el nuevo exportador pasa. Es una prueba técnica deliberadamente adversarial: su frecuencia de fallos no estima la frecuencia del problema en participantes reales.

| Comprobación LTM, mismos modelo y datos | Antes | Después |
|---|---:|---:|
| Error absoluto máximo en 1.200 entradas | 0,0100000075 | 2,400e-7 |
| Filas fuera de tolerancia | 105 | 0 |
| Tamaño ONNX | 2.467.431 bytes | 2.467.443 bytes |

El tamaño aumenta 12 bytes en este caso sintético. Las nuevas pruebas también comprueban T y LT.

## Uso y límites

Para regenerar un artefacto, volver a llamar `exportar` con el modelo ajustado y vectores de control representativos. Esta corrección de conversión no exige modificar los pesos ni elegir hiperparámetros nuevos. Hay que volver a comprobar cada archivo exportado antes de publicarlo. Usar las dependencias fijadas por uv.lock: la regresión detectará cambios de precisión al actualizar scikit-learn o el convertidor.

La prueba de Kotlin/Android utiliza una selección de 200 entradas difíciles del mismo ensayo, en emulador y ONNX Runtime CPU. No sustituye una prueba en celulares físicos ni la comprobación de variables desde eventos. El reporte de la entrega conserva la evidencia de esa ejecución.

No se publican datos ni modelos de participantes. El experimento utiliza material sintético. La corrección numérica no evalúa AUC, FAR o FRR del estudio ni resuelve los demás pendientes del PR #77.

Referencia primaria sobre escalado y decisiones de árboles: [skl2onnx y StandardScaler](https://onnx.ai/sklearn-onnx/auto_examples/plot_cast_transformer.html).

## Verificación de esta entrega

- 147 pruebas Python aprobadas; Ruff aprobado.
- La nueva regresión LTM se ejecutó también contra el exportador anterior y falló por paridad, antes de aplicar la corrección.
- Android emulado x86_64, API 37, ONNX Runtime CPU 1.24.3: 200 entradas difíciles y lotes de 1 y 7 aprobados; error máximo 2,400e-7. Se seleccionaron 200 casos del mismo ensayo, incluyendo las 105 filas que fallaban antes.
- El bosque de esta comprobación pesa 2.467.443 bytes, menos de 5 MiB.

Sigue pendiente repetir en los celulares físicos y reexportar/comprobar cada modelo personal antes de publicarlo. Los artefactos congelados de demostración anteriores se conservan; esta comprobación adicional utilizó un bosque sintético de 100 árboles.
