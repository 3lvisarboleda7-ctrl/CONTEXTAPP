# Eventos → variables para Features.kt (#95)

Referencia preparada por Juan Medina. [features_demo.json](features_demo.json)
contiene **100 casos sintéticos y 128 vectores de 49 variables LTM**, sin datos
de participantes ni coordenadas medidas. Las coordenadas se construyen alrededor
de (0, 0) y otros puntos artificiales para ejercitar distancias.

Esta referencia comprueba el cálculo de las variables. La referencia anterior
[vectores_demo.json](vectores_demo.json) sigue comprobando variables → puntaje ONNX.

## Cómo leerlo en Kotlin

1. Leer `nombres` en su orden: es el orden de las 49 columnas. No ordenar sus nombres.
2. Leer `parametros` y los perfiles de `perfiles`. Para cada caso, elegir el perfil
   identificado por `perfil_id`.
3. Convertir `usos[].abierta_en` y `movimientos[].cambiado_en` a instantes con zona.
   Los campos de calendario se calculan en **America/Lima**, aunque el JSON traiga UTC.
4. Calcular una salida para cada elemento de `usos`, conservando el orden de esa
   lista. Al evaluar un uso se entrega la secuencia completa y los movimientos:
   el cálculo debe descartar lo que todavía no podía conocerse en ese instante.
5. Comparar la salida del uso `i` con `variables_esperadas[i]`. Cada fila tiene
   49 valores; **cada valor** debe ser finito y cumplir `abs(obtenido - esperado) < 1e-4`.
   Un error exactamente igual a `1e-4` no pasa. No basta el error promedio.

Los objetos de uso corresponden a las entradas de `features.Uso`, sin sobre de
red, paquete ni hash de la aplicación. Campos:

| Campo | Tipo y significado |
|---|---|
| `sesion_id` | Texto; solo se combinan usos de la misma sesión |
| `abierta_en` | ISO 8601 con zona; instante de apertura |
| `categoria` | Uno de los valores ordenados de `parametros.categorias` |
| `es_critica` | Booleano de esa apertura |
| `posicion_en_sesion` | Entero; también ordena las aperturas del mismo instante |
| `segundos_desde_desbloqueo` | Entero; se transforma con `log1p(max(0, x))` |
| `categoria_anterior` | Categoría o `null`; `null` activa `ant_ninguna` |
| `duracion_s` | Duración del uso; solo puede influir cuando es anterior a otra apertura |
| `latitud`, `longitud` | Número o `null`; coordenadas disponibles en la apertura |
| `actividad` | Estado del uso o `null`; tiene prioridad sobre el historial de movimiento |

Un movimiento lleva `cambiado_en`, `actividad`, `transicion` (`entro` o `salio`)
y `velocidad_ms` (número o `null`). `salio` no establece la actividad, pero una
velocidad reciente sí puede utilizarse. No se debe asumir que la lista viene ordenada.

Cada perfil contiene `lugares` (centro y cuatro frecuencias por franjas de seis
horas) e `historial` (pares latitud/longitud). Son parámetros sintéticos ya
construidos, equivalentes al resultado de las paradas y del historial del
entrenamiento. El celular utiliza ese perfil del dueño; estos casos no le piden
reentrenar las paradas ni calcular DBSCAN. La ubicación del uso ya está adjunta:
el enlace de muestras GPS separadas y la limpieza se prueban en sus suites propias.

`variables_esperadas` contiene el resultado de `features.variables` convertido
**una sola vez a float32 al final**, como la entrada del modelo ONNX. Para
replicarlo, calcular trigonometría, logaritmos y distancias en `Double`, y
convertir el vector final a `FloatArray`. La salida del modelo (puntaje) no se
incluye ni cambia aquí. Los grupos T y LT son los primeros 39 y 44 elementos;
el contrato de esta referencia y la prueba de Steven es LTM completo.

## Bordes incluidos

Cada familia contiene cuatro variantes. Los 25 nombres aparecen en `casos[].borde`.

| Familia de cálculo | Casos |
|---|---|
| Sesiones | Primer uso, dos críticas seguidas, sesiones distintas, misma hora con distinta posición, uso futuro y duración anterior |
| Tiempo | UTC frente a Lima, viernes a sábado en medianoche, domingo a lunes y las cuatro franjas horarias |
| Ubicación | Sin GPS, coordenada parcial, perfil vacío, dentro y fuera de 65 m, distancia al tope de 50 km, historial corto y los cinco vecinos más cercanos |
| Movimiento | Sin datos, límite de 30 min, vencido, futuro, salida de actividad, actividad propia prioritaria, velocidad sin entrada y lista desordenada |

La secuencia `uso_futuro` introduce deliberadamente un uso de posición inferior
fechado después del que se está evaluando: la hora también debe filtrarlo.
Los casos de ubicación usan 64,5–64,65 m y 65,5–65,65 m para no confundir
una diferencia numérica en el límite con la regla de inclusión del radio.

## Reproducir y comprobar

Desde `ml/`, con las dependencias fijadas del proyecto:

```console
uv run --locked python -m contextapp_ml.paridad_features --comprobar paridad/features_demo.json
uv run --locked python -m pytest tests/test_paridad_features.py tests/test_features.py -q
```

Para regenerar deliberadamente la referencia:

```console
uv run --locked python -m contextapp_ml.paridad_features --salida paridad/features_demo.json
```

No usa aleatoriedad, reloj actual ni acceso a bases. El JSON conserva los
parámetros y el SHA-256 de `features.py` y `geo.py` (texto UTF-8 con saltos LF).
El comprobador rechaza una referencia de otra versión de esas funciones,
cambios de orden, resultados incompletos, valores no finitos y errores fuera
de tolerancia. Los tests también contrastan conteos, calendario y distancias
con resultados calculados independientemente.

**Estado:** referencia Python lista; la implementación de `Features.kt`, su
comparación en Android y la conexión del launcher siguen a cargo de Steven.
No se da por cerrado M7 ni el #95 completo con esta entrega.
