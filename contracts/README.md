# contracts/ — fuente única de los eventos

**Dueño:** compartido. Un cambio aquí rompe la app y el backend a la vez, así que lleva su línea en [CHANGELOG.md](CHANGELOG.md) y se avisa al grupo antes de integrarlo ([PLAN §18](../docs/PLAN.md#18-buenas-prácticas)). No espera aprobación de nadie.

La app (Dart) y el backend (Python) validan contra estos JSON Schema. Ningún productor ni consumidor se implementa sin su schema y sus ejemplos.

## Estructura

```
contracts/
├── sobre.schema.json        # CloudEvents 1.0 + correlationid + origen + recibidoen
├── eventos/                 # un schema por type, solo el contenido de "data"
├── ejemplos/
│   ├── validos/             # fixtures que ambos lados usan en sus pruebas
│   └── invalidos/           # casos que DEBEN ser rechazados
└── CHANGELOG.md
```

**El sobre se conserva de la v1 sin cambios estructurales** ([ADR 0002](../docs/adr/0002-cloudevents.md)): mismos campos, misma idempotencia por `id`, mismo `correlationid`. Lo único que cambia es el vocabulario de `origen`, que pasa de `real | manual | simulado` a `real | simulacro | prueba`, porque en la v2 un simulacro es un **dato de evaluación de primera clase** (los eventos de escenario A y B son la prueba que valida el sistema), no algo que se excluya del análisis.

## Convenciones de nombres

| Qué | Formato | Ejemplo |
|---|---|---|
| `type` del evento | `pe.uni.contextapp.<entidad>.<hecho>.v<N>` | `pe.uni.contextapp.uso.registrado.v1` |
| Schema del contenido | `eventos/<entidad>.<hecho>.v<N>.json` | `eventos/uso.registrado.v1.json` |
| Routing key en RabbitMQ | `<entidad>.<hecho>` | `uso.registrado` |
| Ejemplo válido | `ejemplos/validos/<entidad>.<hecho>.v<N>.<caso>.json` | `uso.registrado.v1.app_critica.json` |
| Ejemplo inválido | `ejemplos/invalidos/<entidad>.<hecho>.v<N>.<motivo>.json` | `uso.registrado.v1.con_paquete_fuera_del_catalogo.json` |

Los ejemplos son **sobres completos** (no solo `data`), para que cada prueba valide las dos capas.

## Schemas de la v2 ([PLAN §8.3](../docs/PLAN.md#83-catálogo-de-eventos-cloudevents-10-prefijo-peunicontextapp))

Los 14 están escritos, con 23 ejemplos válidos y 25 inválidos.

| Schema | Productor | `source` | Pasa por `fn_publicar_evento` |
|---|---|---|---|
| `sesion.iniciada.v1` / `sesion.terminada.v1` | APK | `/contextapp/mobile` | Sí |
| `uso.registrado.v1` | APK | `/contextapp/mobile` | Sí |
| `ubicacion.muestreada.v1` | APK | `/contextapp/mobile` | Sí |
| `movimiento.cambiado.v1` | APK | `/contextapp/mobile` | Sí |
| `celular.muestreado.v1` | APK | `/contextapp/mobile` | Sí. Batería y tipo de conexión cada 15 min: el «Estado del celular» del consentimiento. No es variable del modelo |
| `simulacro.iniciado.v1` / `.terminado.v1` | APK | `/contextapp/mobile` | Sí |
| `riesgo.evaluado.v1` / `riesgo.confirmado.v1` | Launcher | `/contextapp/mobile` | Sí |
| `consentimiento.cambiado.v1` | Supabase | `/contextapp/supabase` | No: lo emite `fn_emitir_evento_servidor` |
| `participante.retirado.v1` | Supabase | `/contextapp/supabase` | No: ídem |
| `calidad.alerta.v1` | calidad | `/contextapp/calidad` | No: va directo al bus |
| `modelo.publicado.v1` | registro | `/contextapp/registro` | No: ídem |

Los dos últimos no están en `tipos_evento`: nacen en la PC y el relay los devuelve a Supabase.

## Cómo se validan

```powershell
uv run --with jsonschema --with rfc3339-validator contracts/validar.py
```

Cada ejemplo es un sobre completo, así que se valida en las dos capas: el sobre contra `sobre.schema.json` y su `data` contra el schema que cita su propio `dataschema`. Lo corre `contratos.yml` en cada *pull request* que toque esta carpeta.

Tres cosas que el validador hace a propósito y conviene no deshacer:

- **Un ejemplo inválido que pasa es un fallo.** Si deja de ser rechazado, el schema dejó de cubrir la regla que ese archivo dice romper. Es la parte que de verdad prueba los contratos.
- **Un schema sin ejemplos es un fallo.** Si nadie lo ejercita, nadie se daría cuenta cuando cambie.
- **`rfc3339-validator` no es opcional.** Sin él, `jsonschema` trata `format` como documentación y un `time` sin zona horaria pasaría como válido — exactamente el error que corre la hora del día cinco horas y arruina la variable principal del modelo. `validar.py` se niega a arrancar si falta, para no pasar en verde comprobando menos de lo que dice.

### Por qué los 4 decimales no se exigen aquí

[ADR 0004](../docs/adr/0004-coordenadas-en-el-servidor.md) fija las coordenadas en 4 decimales. El intento natural es `"multipleOf": 0.0001` en el schema, y **no funciona**: con aritmética de punto flotante, `-12.1` no es múltiplo exacto de `0.0001` y el validador rechaza una coordenada perfectamente válida. JSON Schema no tiene forma fiable de limitar decimales.

Así que la regla vive donde se puede hacer cumplir: el tipo `numeric(6,4)` / `numeric(7,4)` de [`0004_ubicaciones.sql`](../supabase/migrations/0004_ubicaciones.sql), y la prueba está en [`04_ubicaciones.sql`](../supabase/tests/04_ubicaciones.sql) («guardar 8 decimales deja 4»). Los schemas solo lo documentan en la descripción del campo, avisando de que el servidor redondea sin decir nada.

### Reglas propias de la v2

- **`uso.registrado.v1` lleva `paquete` o `paqueteHash`, nunca los dos ni ninguno** (`oneOf`). El nombre en claro solo si la app está en `catalogo_apps`; fuera del catálogo va el *hash* con sal por participante, para no revelar apps de salud, religión o citas ([PLAN §7.2](../docs/PLAN.md#72-qué-se-envía-al-servidor-minimización)).
- **`latitud` y `longitud` van juntas o no van** (`dependentRequired`). Una sola no sirve para nada y delataría una app con un error.
- Los nombres de los campos que exigen consentimiento (`latitud`, `longitud`, `actividad`) tienen que coincidir **exactamente** con las filas de `campos_con_consentimiento` en Supabase: `fn_publicar_evento` los busca por nombre. Si el schema cambia un nombre, hay que cambiar la tabla con una migración.
- `riesgo.evaluado.v1` lleva la **versión del modelo**. Sin ella, un puntaje no se puede reproducir.
- **El puntaje y los umbrales van en la escala de cada modelo** (#96): mayor = más anómalo, sin tope. Un puntaje solo se compara con los umbrales del mismo `modeloVersion`; para comparar participantes o modelos, usar `nivel` o `puntaje / umbralAlto`. Un puntaje no finito viaja como `null`.
- `riesgo.evaluado.v1` lleva el **`modo`** de la prueba de campo (#66). En `sombra` o `pausado`, `accion` es siempre `permitio` y `nivel` dice lo que habría hecho el launcher.
- `modelo.publicado.v1` lleva el **`sha256`** del ONNX y su **`rutaOnnx`** dentro de la carpeta del participante (`<participante_id>/<archivo>.onnx`).
- `consentimiento.cambiado.v1` exige `versionTexto` solo cuando `vigente` es `true` (`if`/`then`): al revocar no aplica.
- Los valores de `actividad` son los del modelo, no los de Android: `STILL` → `quieto`, `WALKING` y `RUNNING` → `a_pie`, `ON_BICYCLE` e `IN_VEHICLE` → `en_vehiculo`. El mapeo lo hace la app.

## Archivos entre módulos (`archivos/`)

Además de los eventos, `contracts/` define los archivos que cruzan de un módulo a otro sin pasar por el bus. Hoy hay dos. [`perfil_dueno.v1.json`](archivos/perfil_dueno.v1.json) es el perfil del dueño (lugares habituales e historial) que va junto al ONNX de un modelo LT o LTM, para que `Features.kt` calcule las variables de ubicación con el mismo perfil del entrenamiento (#172); el manifiesto declara su `sha256`. El otro es [`manifiesto_modelo.v1.json`](archivos/manifiesto_modelo.v1.json), que `ml/` deja junto a `modelo.onnx` en la carpeta de cada modelo y que `registro_svc.publicar` valida antes de subirlo (decisión H). Lo que el esquema no puede comprobar lo comprueba el registro: que el `sha256` y el tamaño sean los del archivo real, que `umbralAlto ≥ umbralMedio`, y que las coordenadas del perfil no tengan más de 4 decimales. Sus ejemplos están en `ejemplos/archivos/`, con el nombre `<schema>.<caso>.json`, y `validar.py` los prueba igual que a los eventos.

## Reglas de versionado

- Campo opcional nuevo: se mantiene la versión.
- Cambio incompatible: nuevo `type` con sufijo `.v2`; ambos conviven hasta migrar a todos los consumidores.
- Cada cambio se anota en [CHANGELOG.md](CHANGELOG.md).
