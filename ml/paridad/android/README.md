# Prueba Kotlin/Android de la referencia ONNX

Proyecto independiente de la APK de recolección. No necesita Flutter, cuentas, credenciales ni conexión durante la inferencia. No activa captura, launcher ni una política de bloqueo. Empaqueta exclusivamente los siete modelos y el manifiesto sintéticos del directorio superior.

## Ejecutar

Requisitos: JDK 17 o posterior, Gradle 9.3.1, Android SDK 36 y un celular/emulador API 29 o posterior con depuración USB autorizada. Definir ANDROID_HOME o una ruta sdk.dir en local.properties (no se versiona).

Desde la raíz del repositorio:

```console
gradle --no-daemon -p ml/paridad/android connectedDebugAndroidTest
```

El comando compila, instala las APK independientes de prueba, ejecuta siete pruebas y genera informes en `ml/paridad/android/build/outputs/androidTest-results/`. No modifica la aplicación ContextApp instalada. Gradle puede retirar las APK de prueba al terminar.

En Windows, si Java falla con `Unable to establish loopback connection` y la carpeta temporal tiene una ruta larga, configurar `JAVA_TOOL_OPTIONS=-Djdk.net.unixdomain.tmpdir=C:/Windows/Temp` para esa ejecución. El problema corresponde a la conexión local de Java, no a los modelos.

## Qué comprueba

Por cada algoritmo: SHA-256 del ONNX, 200 entradas float32, salida float64 con dimensión correcta, valores finitos y error absoluto menor a 1e-4 frente a Python. Repite la inferencia con lotes de 1 y 7 para comprobar que el tamaño de lote no está fijado. Los tensores, resultados, sesiones y opciones se cierran al terminar; el entorno global se reutiliza.

La biblioteca nativa ONNX Runtime 1.24.3 va en `implementation` de esta app aislada. Colocarla solo en `androidTestImplementation` hizo que el proceso de instrumentación no encontrara JNI en el emulador; la configuración actual fue ejecutada correctamente.

## Resultado del 02/11/2026

Pixel 6 emulado, x86_64, API 37, ONNX Runtime CPU 1.24.3: **7 pruebas aprobadas**, error máximo **1.789e-7**. Evidencia de modelos, hashes y errores en [resultado_android_emulador.json](../resultado_android_emulador.json).

La CI [Paridad Android](../../../.github/workflows/paridad-android.yml) repite la prueba en API 35 x86_64. Cada ejecución debe revisarse: el resultado local no acredita por adelantado el de GitHub.

## Pendientes

Repetir en Motorola, Xiaomi y TECNO físicos (ARM64); integrar las clases de inferencia en el launcher de Steven; comprobar el cálculo de variables desde eventos, y medir latencia y batería bajo carga real. Esta prueba valida puntajes a partir de vectores ya calculados y no demuestra que el modelo detecte bien a otra persona.
