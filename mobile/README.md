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

## Pendiente de configurar (semana 1)

- **Flavors** en `android/app/build.gradle.kts`: `recoleccion` (`pe.uni.contextapp`) y `dev` (`applicationIdSuffix = ".dev"`), más `lib/main_dev.dart`.
- **Firma fija** con keystore fuera de git (`key.properties` está en `.gitignore`).
- **Permisos** en `AndroidManifest.xml`: `PACKAGE_USAGE_STATS`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `ACTIVITY_RECOGNITION`, `RECEIVE_BOOT_COMPLETED`, `REQUEST_INSTALL_PACKAGES` (auto-actualización) y `<queries>` con el intent `LAUNCHER` (sin `QUERY_ALL_PACKAGES`).

## Uso

```powershell
cd mobile
flutter pub get
flutter run                                         # hasta que existan los flavors
flutter run --flavor dev -t lib/main_dev.dart       # después
flutter test
```
