# Changelog de contratos

Formato: una entrada por pull request que toque `contracts/`, la más reciente arriba.

## Sin publicar (v2 en preparación)

- `manifiesto_modelo.v1` y `modelo.publicado.v1`: la descripción de `umbralAlto` pasa a decir percentil 95 de las críticas (01/12, M19), sin efecto en la validación. Con un modelo que satura en 1,0, el P98 quedaba en 1,0 y el launcher nunca ocultaba. El medio sigue en P92, y el respaldo con menos de 50 críticas sigue en P95/P99 de todas.

- `manifiesto_modelo.v1` y `modelo.publicado.v1`: solo cambian las descripciones de `umbralMedio` y `umbralAlto` (01/12), sin efecto en la validación. Desde #211 y #212, los umbrales son P92/P98 de las aperturas críticas del dueño en validación, o P95/P99 de todas sus aperturas si tiene menos de 50 críticas. La política usada viaja en `metricas.calibracion` del manifiesto, un campo libre, así que no hace falta otro campo.
- **El perfil del dueño viaja con su modelo** (23/11, #172). Steven encontró que el paquete del modelo no traía el `PerfilDueno` (lugares habituales e historial de ubicaciones de entrenamiento) que `Features.kt` necesita para las cinco variables de ubicación: sin él, el dueño estaría siempre «lejos de sus lugares» y el launcher pediría el PIN de más. **Se cambian en la v1, sin v2,** por la misma excepción del 08/11: al 23/11 hay 0 modelos publicados en dev y en real.
  - Nuevo archivo `perfil_dueno.v1.json`: `lugares` (centro y `frecuencia_franja` de 4 valores en 0–1) e `historial` (hasta 500 pares `[latitud, longitud]`), con el formato de los perfiles de `ml/paridad/features_demo.json` que el celular ya lee. Los 4 decimales de las coordenadas los comprueba `registro_svc`, no el schema.
  - `manifiesto_modelo.v1`: campo `perfil` (`archivo: "perfil.json"`, `sha256`, `tamanoBytes` < 256 KiB), obligatorio en LT y LTM (`if`/`then`); un modelo T no usa la ubicación.
  - `modelo.publicado.v1`: `rutaPerfil` (`<participante_id>/<archivo>.perfil.json`) y `sha256Perfil`, juntos (`dependentRequired`) y obligatorios en LT y LTM.
  - Ejemplos: 4 válidos y 23 inválidos nuevos, y el perfil agregado a los ejemplos LTM que ya existían (también a los inválidos, para que cada uno siga fallando solo por su regla).
- `riesgo.evaluado.v1`: solo cambia la descripción de `actividad`, sin efecto en la validación. Ya no dice que hay umbrales distintos quieto y en movimiento: el movimiento es una variable del modelo LTM y cada modelo trae un solo par (decisión H; lo señaló Juan en #125, 21/11). Los ejemplos válidos usan ahora los cuatro valores de `actividad`, y uno inválido nuevo (`actividad_inventada`) rechaza un valor fuera de la lista, que tiene que seguir igual al `check` de `0009_riesgo.sql`.
- **Nuevo tipo de contrato: archivos** (`contracts/archivos/`, 08/11). `manifiesto_modelo.v1.json` es el archivo que `ml/` deja junto a `modelo.onnx` y que `registro_svc.publicar` valida antes de subir el modelo (decisión H). No es un evento. Exige la prueba de paridad (error máximo ≤ 1e-4), la trazabilidad (corte y commit), el `sha256`, menos de 5 MiB y una `version` que no pueda salirse de la carpeta del participante. `validar.py` comprueba sus ejemplos en `ejemplos/archivos/` (1 válido y 7 inválidos).
- `riesgo.evaluado.v1` y `modelo.publicado.v1` (08/11, #96, #66 y decisión H). **Se cambian en la v1, sin crear una v2,** como excepción a la regla de versionado: al 08/11 hay 0 eventos de los dos tipos en dev y en real, y ningún consumidor que los lea. Hay que volver a comprobarlo antes de aplicar cualquier cambio futuro de este tipo.
  - `puntaje` sin `maximum: 1`: va en la escala de cada modelo (mayor = más anómalo); kNN da distancias y el autoencoder errores de reconstrucción. Puede ser `null` si el modelo no dio un número finito, porque JSON no admite `NaN`.
  - `modo` obligatorio (`activo`, `sombra` o `pausado`), para la prueba de campo de #66. Fuera de `activo`, `accion` tiene que ser `permitio` (`if`/`then`).
  - `umbralMedio` y `umbralAlto` sin `maximum: 1`: en la misma escala que el puntaje.
  - `sha256` obligatorio: el launcher comprueba el ONNX antes de cargarlo.
  - `rutaOnnx` con `pattern`: `<participante_id>/<archivo>.onnx`, dentro del bucket privado `modelos`. Supabase además exige que la carpeta sea la del propio participante.
  - Ejemplos: 3 válidos y 5 inválidos nuevos (kNN fuera de 0–1, puntaje nulo, sombra; puntaje negativo, sin modo, sombra que actúa, sin sha256, ruta fuera de su carpeta).
- `consentimiento.cambiado.v1`: solo cambia la descripción, sin efecto en la validación. Revocar corta la captura desde esa fecha y lo anterior se conserva (decisión E, 06/11).
- `sobre.schema.json`: `origen` pasa de `real | manual | simulado` a **`real | simulacro | prueba`**. En la v2 los eventos de simulacro no se excluyen del análisis: son los conjuntos de prueba A y B ([PLAN §9.4](../docs/PLAN.md#94-etiquetas-y-conjuntos-de-prueba)). `prueba` reemplaza a `manual` para los eventos que genera el equipo al desarrollar.
- `sobre.schema.json`: la descripción de `correlationid` ya no habla de la cadena contexto → recomendación; ahora agrupa los eventos de una misma **sesión** (desbloqueo → bloqueo).
- **Descartados con el giro a la v2:** `recomendacion.disponible.v1`, `recomendacion.expirada.v1` y `politica.ajustada.v1`, del PR `arbol1/contratos-v1`. Eran del recomendador de apps. Se conserva `consentimiento.cambiado.v1`, que la v2 sigue usando igual.
- **Agregados los 13 schemas de la v2**, con 19 ejemplos válidos y 18 inválidos, y `validar.py` + `contratos.yml` que los comprueban en CI.
- `uso.registrado.v1`: `paquete` XOR `paqueteHash` con `oneOf`; `latitud` y `longitud` atadas con `dependentRequired`.
- `consentimiento.cambiado.v1`: suma `perfil` y `simulacros` al enum, y `versionTexto` pasa a ser obligatorio solo cuando `vigente` es `true`.
- Las coordenadas **no** llevan `multipleOf: 0.0001`: falla por punto flotante (`-12.1` no es múltiplo exacto). La regla de los 4 decimales la impone `numeric(_,4)` en Supabase; el schema solo la documenta.

## v1 (reemplazada)

- `sobre.schema.json`: extensión opcional `recibidoen` (hora de Supabase al recibir el evento).
- Agregado `sobre.schema.json`: sobre CloudEvents 1.0 con `correlationid` y `origen`.
