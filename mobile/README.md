# mobile/ — app Flutter + captura nativa en Kotlin

**Dueño:** Steven. Solo Android. Paquete: `pe.uni.contextapp`.

```
mobile/
├── android/app/src/main/kotlin/pe/uni/contextapp/
│   ├── MainActivity.kt
│   ├── canal/          # CapturaChannel.kt: MethodChannel hacia Dart
│   ├── captura/        # CONTEXTO: UsoAppsCollector, UbicacionCollector, MovimientoCollector
│   ├── receptores/     # GeofenceReceiver, TransicionReceiver, ArranqueReceiver (BOOT_COMPLETED)
│   ├── trabajo/        # CapturaPeriodicaWorker (WorkManager, 15 min)
│   └── buffer/         # BufferNativo: SQLite nativo que Dart drena
├── lib/
│   ├── main.dart / main_dev.dart   # entrada por flavor
│   ├── app/            # router, tema, inyección de dependencias
│   ├── core/           # config, reloj, errores, BUILD_SHA
│   ├── dominio/        # modelos/, eventos/ (validados contra contracts/), referencia_local.dart
│   ├── datos/          # local/ (drift: outbox, historial, caché), nativo/, remoto/
│   ├── servicios/      # sincronizador, ciclo de vida, referencia local
│   └── ui/             # onboarding, zonas, inicio, historial, privacidad, demo
└── test/               # unidad/, contratos/ y pruebas de widget
```

## Flavors

| Flavor | Paquete | Nombre en el celular | Entrada | Captura |
|---|---|---|---|---|
| `recoleccion` | `pe.uni.contextapp` | ContextApp | `lib/main.dart` | Encendida |
| `dev` | `pe.uni.contextapp.dev` | ContextApp Dev (con cinta DEV) | `lib/main_dev.dart` | Apagada por defecto |

Las dos apps conviven en el mismo celular. El entorno llega a Dart como `Entorno` (`lib/core/entorno.dart`). Siempre hay que indicar `--flavor` y también `-t`: en Windows, sin `-t` Flutter pasa a Gradle `lib\main.dart` y la compilación falla con `Error when reading '/main.dart'`.

## Firma y actualizaciones

`android/app/build.gradle.kts` firma las APK de release con `android/key.properties` si existe (en CI lo escribe `apk.yml` a partir de los secretos) y, si no, con la clave de depuración. Para recibir el aviso de "Actualizar", la app necesita `BUILD_SHA` y `BUILD_RAMA`, que el CI inyecta con `--dart-define-from-file`, y el servicio heredado del proyecto anterior (`lib/data/remote/actualizacion_service.dart`, `descarga_apk.dart` y `build_info.dart` en [Sistema-Inteligente-Ventas](https://github.com/StevenCadilloS/Sistema-Inteligente-Ventas/tree/arbol5-modelo-ofertas)), que va en `lib/datos/remoto/`.

## Uso

```powershell
cd mobile
flutter pub get
flutter run --flavor dev -t lib/main_dev.dart       # desarrollo (también: tarea "Flutter: run dev")
flutter run --flavor recoleccion -t lib/main.dart   # la app que captura el dataset
flutter test
```

Cuando la app empiece a hablar con Supabase (semana 2), necesita la URL y la clave *publishable* de `contextapp-dev`. En local van en `mobile/env.json`, que git ignora, con el mismo formato que arma el CI:

```json
{
  "SUPABASE_URL": "https://lkuetwpkobgjukeekkyq.supabase.co",
  "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_…",
  "BUILD_SHA": "",
  "BUILD_RAMA": ""
}
```

La clave se copia del dashboard ([supabase/README.md](../supabase/README.md#3-clave-publishable-para-la-app)). Desde entonces, se agrega `--dart-define-from-file=env.json` a `flutter run`, también en la tarea "Flutter: run dev" de `.vscode/tasks.json`. Con `BUILD_SHA` vacío, la app no busca actualizaciones: es lo esperado en local.

## Hoja de ruta (Steven)

Sigue el cronograma del [PLAN §15](../docs/PLAN.md#15-cronograma). Cada semana dice qué hacer, en qué carpeta y cómo saber que está listo.

**Cómo trabajar.** Una rama por tema (`steven/<tema>`) y *pull request* a `main` ([README → Ramas](../README.md#ramas-y-flujo-de-trabajo)). Cada merge que toca `mobile/` publica la APK de **ContextApp Dev**. Para probar una APK antes del merge: *Actions → APK → Run workflow* con tu rama.

**Lo que ya tienes en Supabase dev** ([supabase/README.md → Cómo la usa la app](../supabase/README.md#cómo-la-usa-la-app)):
- `fn_otorgar_consentimiento` y `fn_revocar_consentimiento`.
- `fn_publicar_evento`: recibe el sobre de cada evento. Si lo rechaza, el `hint` del error te dice si reintentar o descartar.
- Las tablas `zonas`, `catalogo_apps` (con Realtime), `preferencias_app`, `recursos_usuario` y `app_config`.

Del lado de los eventos, Elvis ya escribió `recomendacion.disponible.v1`, que es lo que la app recibirá en la semana 4. Está en su PR de contratos, que te toca revisar; después del merge queda en `contracts/eventos/`.

### Semana 1: spike de captura y contratos

**Hito:** contratos v1 e informe de factibilidad. **Actividad 3 de la propuesta:** verificar la captura.

Es un prototipo para comprobar, en los 3 celulares, que Android entrega los datos antes de construir la app. El código puede ser descartable.

1. Crea la rama `steven/spike-captura`.
2. **Permisos** en `android/app/src/main/AndroidManifest.xml`:
   - `PACKAGE_USAGE_STATS`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `ACTIVITY_RECOGNITION`, `RECEIVE_BOOT_COMPLETED`, `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` y `REQUEST_INSTALL_PACKAGES` (para la auto-actualización).
   - `<queries>` con el intent `LAUNCHER`, sin `QUERY_ALL_PACKAGES`.
3. **Uso de apps** (`captura/UsoAppsCollector.kt`): `UsageStatsManager.queryEvents(inicio, fin)`. Suma los segundos en primer plano de cada paquete, entre `ACTIVITY_RESUMED` y `ACTIVITY_PAUSED`.
   - Es un acceso especial: se abre con `Settings.ACTION_USAGE_ACCESS_SETTINGS` y el usuario lo activa a mano.
   - Antes del primer desbloqueo tras reiniciar, el sistema no devuelve datos (PLAN §4).
4. **Zonas** (`captura/UbicacionCollector.kt`, `receptores/GeofenceReceiver.kt`): `GeofencingClient` de `play-services-location`, con radio de 150 m o más y transición `DWELL`.
   - Primero se pide `ACCESS_FINE_LOCATION`. `ACCESS_BACKGROUND_LOCATION` se pide aparte, y el usuario tiene que elegir "Permitir todo el tiempo" en los ajustes.
   - Las geofences se borran al reiniciar el celular: `receptores/ArranqueReceiver.kt` las vuelve a registrar.
5. **Movimiento** (`captura/MovimientoCollector.kt`, `receptores/TransicionReceiver.kt`): `ActivityRecognitionClient.requestActivityTransitionUpdates` con `STILL`, `WALKING`, `RUNNING`, `ON_BICYCLE` e `IN_VEHICLE`.
6. **Segundo plano** (`trabajo/CapturaPeriodicaWorker.kt`): WorkManager cada 15 min, que es el mínimo de Android. Déjalo 24 h en cada celular y anota los huecos.
7. **Batería**: anota qué hubo que desactivar en cada marca (optimización de batería, inicio automático en Xiaomi, etc.).
8. **Informe de factibilidad** en `docs/RECOLECCION.md`: por celular, la marca, la versión de Android, qué funcionó y qué huecos hubo en 24 h.
9. **Contratos**, en paralelo y en la rama `steven/contratos-v1`. Toma como modelo los contratos de Elvis (por ejemplo, `recomendacion.disponible.v1.json`), con ejemplos válidos e inválidos y una línea en `contracts/CHANGELOG.md`. Necesita la aprobación de otro integrante.
   - `contexto.actualizado.v1`: los campos se llaman exactamente `zonaId`, `velocidad` y `actividad`, porque `fn_publicar_evento` exige el consentimiento de cada uno por su nombre. Nunca coordenadas.
   - `uso.registrado.v1`, a acordar con Juan porque lo usa `etiquetado.py`. Propuesta:
     - Un evento por ventana de 15 min, **aunque no haya uso** (`usos: []`). Así se mide la cobertura de captura.
     - Por categoría, los segundos en primer plano y cuándo se abrió por primera vez. Eso sirve para el desempate del PLAN §9.4.
     - Sin nombres de paquete (PLAN §10).
   - `recomendacion.mostrada/aceptada/descartada.v1` citan el `recomendacionId` de `recomendacion.disponible.v1`. `mostrada` lleva `latenciaMs`; `aceptada`, el `recursoId`; `descartada`, el `motivo` (`poco_util` o `cerrada`).

**Listo cuando:** hay 24 h de captura en los 3 celulares sin huecos grandes, el informe está escrito y el PR de contratos está aprobado.

### Semana 2: app recolectora en la rama `recoleccion`

**Hito:** arranca la recolección. Es el camino crítico del proyecto.

1. **Dependencias** en `pubspec.yaml`: `supabase_flutter`, `drift` con `sqlite3_flutter_libs` (y `drift_dev` y `build_runner` como `dev_dependencies`), y `uuid`.
2. **Login** (`ui/onboarding/`): correo y contraseña con Supabase Auth. Elvis crea las 3 cuentas; la app no tiene registro.
3. **Consentimiento** (`ui/onboarding/`): una pantalla con los 3 tipos. El texto informa que se elaboran perfiles (PLAN §10) y tiene una versión, por ejemplo `2026-10`. Por cada tipo aceptado: `rpc('fn_otorgar_consentimiento', {tipo, version_texto})`.
4. **Permisos guiados**: un botón para cada ajuste del paso 2 de la semana 1, más quitar la optimización de batería (`ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`).
5. **Buffer nativo** (`buffer/BufferNativo.kt`): SQLite donde escriben el worker y los receptores. `canal/CapturaChannel.kt` (MethodChannel) le permite a Dart vaciarlo.
6. **Catálogo** (`datos/remoto/catalogo_apps_repository.dart`): lee `catalogo_apps` y `preferencias_app`, y escucha los cambios por Realtime agrupando ráfagas de 300 ms. Con eso, Dart convierte cada paquete en su categoría antes de armar `uso.registrado`.
7. **Outbox local y envío**:
   - El outbox es una tabla de drift en `datos/local/`. `datos/remoto/publicador_eventos.dart` envía cada evento con `rpc('fn_publicar_evento', {evento})`, de a uno y en orden.
   - El sobre lleva el `id` en UUID v4 y en minúsculas, `time` con zona horaria (`-05:00`) y `source` igual a `/contextapp/mobile`. Nunca lleva `subject` ni `recibidoen`: los pone Supabase.
8. **Zonas** (`ui/zonas/`): "Guardar zona aquí".
   - Las coordenadas y el radio se guardan **solo** en drift.
   - En Supabase se inserta la fila en `zonas`: el `id` lo genera la app, más el `tipo` (`casa`, `universidad`, `trabajo` u `otro`) y el `nombre`.
   - Luego se registra la geofence.
9. **`contexto.actualizado`**: se publica cada 15 min, al entrar o salir de una zona y al cambiar de actividad.
10. **Actualización**: copia del proyecto anterior `actualizacion_service.dart`, `descarga_apk.dart` y `build_info.dart` a `datos/remoto/` (ver "Firma y actualizaciones"), y muestra un aviso "Actualizar" en la app.
11. **Pantalla de estado**: "Capturando · último envío hace 3 min · 128 eventos hoy". Así cada uno ve que funciona sin preguntar.
12. **Probar en dev**: en ContextApp Dev la captura viene apagada (`Entorno.capturaPorDefecto`), así que se enciende a mano. Cuando funcione, avisa a Elvis. Él aplica las migraciones al proyecto real y crea la rama `recoleccion`. Después se instala `recoleccion-latest` en los 3 celulares.
13. **`docs/RECOLECCION.md`**: el protocolo de recolección y la guía de batería por marca.

**Si no alcanza el tiempo:** primero los pasos 1 a 7 y 10 a 12, solo con uso de apps. Eso ya junta la etiqueta. Zonas y movimiento (pasos 8 y 9) llegan unos días después como actualización.

**Listo cuando:** los 3 celulares envían `uso.registrado` cada 15 min al proyecto real. Se comprueba en el SQL Editor de `contextapp`:

```sql
select usuario_id, date_trunc('day', recibido_en) as dia, count(*) as ventanas
from eventos_entrada
where tipo = 'pe.uni.contextapp.uso.registrado.v1'
group by 1, 2 order by 2 desc;
```

### Semana 3: outbox local y sincronizador

**Hito:** primera revisión de cobertura, con la meta de 80 % o más de las ventanas por usuario y día (PLAN §16).

- `servicios/`: el sincronizador reintenta con espera creciente y acumula mientras no hay conexión.
- Al abrir la app o volver a ella, vacía el buffer y publica el `uso.registrado` pendiente **antes** del `contexto.actualizado` que pide la recomendación (PLAN §9.5).

### Semana 4: tarjetas, Realtime y referencia local

**Hito:** flujo completo con referencias. **Actividad 7 de la propuesta:** prototipos de interfaz (semanas 3 y 4).

- `ui/inicio/`: 3 tarjetas con su explicación. Llegan por Realtime desde la tabla `recomendaciones` (`datos/remoto/recomendaciones_stream.dart`), con el formato de `recomendacion.disponible.v1`. Si `abstencion` es `true`, se muestra un menú general o nada.
- `dominio/referencia_local.dart`: si no hay respuesta en 3 s, la app muestra la categoría más usada en esa zona y franja, etiquetada como "sugerencia local".
- `recomendacion.mostrada` con `latenciaMs`, medida con el reloj del celular. Se envía también cuando vence el plazo de 3 s.

### Semanas 5 a 10

| Semana | Qué | Dónde |
|---|---|---|
| 5 | Retroalimentación: `aceptada` (con `recursoId`) y `descartada` (`poco_util` o `cerrada`). Controles al estilo Pixel: "No sugerir esta categoría" y "Pausar sugerencias" | `ui/inicio/`, `ui/privacidad/` |
| 6 | Pulido de la experiencia de uso; sesión de levantamiento desde cero: levantar todo el entorno siguiendo solo los README (PLAN §14.4). **Entrega de la Fase 1** | — |
| 7 | Privacidad: revocar (`fn_revocar_consentimiento`), borrar (`fn_eliminar_historial`, de Elvis) y exportar (`fn_exportar_datos`). Al borrar, vaciar también el buffer nativo y el outbox local (PLAN §10.1) | `ui/privacidad/` |
| 8 | Modo demo: inyector de contexto con `origen: simulado`. **Entrega de la Fase 2** | `ui/demo/` |
| 9 | Encuesta de utilidad a los 3 usuarios (meta: 3,5 / 5 o más) | — |
| 10 | Ensayo de la demo y del reto en vivo | — |
