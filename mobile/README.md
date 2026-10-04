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

## Pendiente de configurar (semana 1)

- **Servicio de actualización** heredado (ver arriba).
- **Permisos** en `AndroidManifest.xml`: `PACKAGE_USAGE_STATS`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `ACTIVITY_RECOGNITION`, `RECEIVE_BOOT_COMPLETED`, `REQUEST_INSTALL_PACKAGES` (auto-actualización) y `<queries>` con el intent `LAUNCHER` (sin `QUERY_ALL_PACKAGES`).

## Uso

```powershell
cd mobile
flutter pub get
flutter run --flavor dev -t lib/main_dev.dart       # desarrollo (también: tarea "Flutter: run dev")
flutter run --flavor recoleccion -t lib/main.dart   # la app que captura el dataset
flutter test
```
