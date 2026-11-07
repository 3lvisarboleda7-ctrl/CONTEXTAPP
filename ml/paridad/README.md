# Referencia de paridad Python–ONNX

Este directorio contiene **200 entradas sintéticas**, sus puntajes Python y
siete modelos ONNX de demostración. No contiene registros, perfiles ni
coordenadas de los desarrolladores o participantes.

## Cálculo de variables desde eventos (#95)

La referencia [features_demo.json](features_demo.json) añade 100 secuencias
sintéticas y 128 vectores de 49 variables esperadas, con perfiles y parámetros.
Sirve para implementar `Features.kt` y comparar el cálculo desde los eventos.
[Formato, bordes y comandos para Steven](FEATURES.md). La validación de esta
nueva etapa en Kotlin/Android sigue pendiente; los resultados de inferencia
sobre vectores ya calculados se conservan abajo.

## Contrato para Steven / Android

- Entrada: `entrada`, tensor **float32 [N, 49]**, grupo LTM.
- Orden: lista `nombres` en `vectores_demo.json`.
- Salida: `puntaje`, tensor **float64 [N]**. Mayor puntaje = mayor anomalía.
- Comparación: error absoluto **menor que 1e-4** en cada fila.
- Comprobar el SHA-256 del archivo ONNX contra el manifiesto antes de ejecutarlo.
- Empezar con ONNX Runtime CPU; latencia y consumo en el celular siguen pendientes.

La salida es double para conservar la precisión de kNN cuando hay pocas filas
del dueño y las distancias son grandes. En Kotlin se lee como DoubleArray o con
`OnnxTensor.getDoubleBuffer()`; no se debe convertir a Float antes de comparar.

Ejemplo orientativo, todavía pendiente de ejecución en el proyecto Android:

```kotlin
OnnxTensor.createTensor(env, FloatBuffer.wrap(vector), longArrayOf(1L, 49L)).use { entrada ->
    session.run(mapOf("entrada" to entrada)).use { resultados ->
        val tensor = resultados.get("puntaje").orElseThrow() as OnnxTensor
        val obtenido = tensor.doubleBuffer.get(0)
        check(kotlin.math.abs(obtenido - esperado) < 1e-4)
    }
}
```

## Archivos

`vectores_demo.json` contiene las 200 filas, los puntajes esperados por
algoritmo, tipos, dimensiones, tolerancia y SHA-256 de cada modelo.
Los siete `*_demo.onnx` son exclusivamente demostraciones numéricas.
Los bosques de la demostración tienen siete árboles y el autoencoder diez
épocas para que la generación sea rápida; no sirven para elegir un algoritmo.

Las pruebas Python comprueban el exportador en T, LT y LTM y ejecutan los
archivos congelados de este directorio con ONNX Runtime CPU.
**Paridad Kotlin/Android aprobada en emulador x86_64, API 37, ONNX Runtime 1.24.3 (02/11/2026).**
Siete pruebas, 200 filas por modelo y lotes 1 y 7; error máximo 1.789e-7.
Evidencia: [resultado_android_emulador.json](resultado_android_emulador.json).
[Proyecto de prueba y comandos](android/README.md). La verificación en celulares físicos sigue pendiente.
El campo pendiente del manifiesto original describe el estado al generar la referencia; la evidencia posterior está separada.
Este lote comprueba puntajes sobre vectores ya calculados; comprobar el
cálculo de las variables en Kotlin es una tarea adicional.

## Regeneración y uso del exportador

Desde `ml/`:

```console
uv run --locked python -m contextapp_ml.paridad --salida ./paridad/demo
```

La carpeta generada está excluida de Git. Una actualización deliberada de esta
referencia debe mover juntos modelos y manifiesto y volver a comprobarlos.

Para un modelo propio ya ajustado:

```python
from contextapp_ml.exportar_onnx import exportar

control = exportar(modelo, ruta_privada, vectores_de_control, grupo="LTM")
```

El exportador incluye el escalado, verifica el grafo y sus puntajes contra
Python antes de escribir, y rechaza modelos de 5 MiB o más. No selecciona el
modelo ganador ni fija umbrales. kNN usa distancias a sus propios ejemplos;
el autoencoder exporta la red Linear/ReLU y el error de reconstrucción.
Los modelos y vectores derivados de personas deben guardarse fuera del repositorio.

Referencias: [skl2onnx y probabilidades](https://onnx.ai/sklearn-onnx/auto_examples/plot_convert_zipmap.html),
[TopK](https://onnx.ai/onnx/operators/onnx__TopK.html),
[OnnxTensor Java](https://onnxruntime.ai/docs/api/java/ai/onnxruntime/OnnxTensor.html).
