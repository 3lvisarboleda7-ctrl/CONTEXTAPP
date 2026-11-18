# CLAUDE.md — mobile/

Dueño: Steven. Flutter + captura nativa Kotlin. Solo Android 10+ (`ACTIVITY_RESUMED` no existe antes). Paquete `pe.uni.contextapp`. Ver `mobile/README.md` para detalle y hoja de ruta S1–S10.

## Comandos

```powershell
cd mobile
flutter pub get
flutter run --flavor dev -t lib/main_dev.dart       # desarrollo
flutter run --flavor recoleccion -t lib/main.dart   # app real de recolección
flutter test
```
**`-t` es obligatorio junto con `--flavor` en Windows**: sin `-t`, Flutter pasa a Gradle `lib\main.dart` y el build falla con `Error when reading '/main.dart'`.

Para hablar con Supabase hace falta `mobile/env.json` (ignorado por git):
```json
{"SUPABASE_URL": "https://lkuetwpkobgjukeekkyq.supabase.co", "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_…", "BUILD_SHA": "", "BUILD_RAMA": ""}
```
y `--dart-define-from-file=env.json` en `flutter run`. Con `BUILD_SHA` vacío la app no busca actualizaciones — es lo esperado en local.

## Flavors

| Flavor | Paquete | Entrada | Captura por defecto |
|---|---|---|---|
| `recoleccion` | `pe.uni.contextapp` | `lib/main.dart` | Encendida |
| `dev` | `pe.uni.contextapp.dev` | `lib/main_dev.dart` | Apagada |

Conviven en el mismo celular. El entorno llega a Dart como `Entorno` (`lib/core/entorno.dart`).

## Estructura

```
android/app/src/main/kotlin/pe/uni/contextapp/
├── canal/       CapturaChannel.kt — MethodChannel hacia Dart; PermisosChannel; AppsLanzables
├── captura/     UsoAppsCollector, ProcesadorUso, UbicacionCollector, MovimientoCollector (CONTEXTO)
├── receptores/  ArranqueReceiver (BOOT_COMPLETED), TransicionReceiver
├── trabajo/     CapturaPeriodicaWorker (WorkManager, 15 min), SincronizacionDart
├── buffer/      BufferNativo — SQLite nativo, Dart lo drena
├── inferencia/  Features.kt, EvaluadorRiesgo.kt (ONNX Runtime) — v2
└── launcher/    PoliticaProteccion.kt, LauncherActivity.kt — v2
lib/
├── dominio/     modelos/, eventos/ — validados contra contracts/
├── datos/       local/ (drift: outbox, buffer), nativo/, remoto/
├── servicios/   sincronizador, ciclo de vida
└── ui/          onboarding, consentimiento, perfil, estado, simulacro, privacidad, launcher
```

## Invariantes

- **No hay zonas declaradas por el usuario.** Se envían muestras de ubicación (`ubicacion.muestreada.v1`); los lugares habituales los infiere `ml/` en el servidor con DBSCAN (ADR 0004). No reintroducir `GeofencingClient` ni pantalla de zonas.
- **Sesiones son la unidad de decisión del modelo.** `KEYGUARD_HIDDEN` abre sesión, `SCREEN_NON_INTERACTIVE` la cierra; se leen de `UsageStatsManager` en `captura/UsoAppsCollector.kt` y los arma `captura/ProcesadorUso.kt` (no hay un receptor de pantalla). Cada `uso.registrado` lleva `sesionId` y su posición dentro de la sesión.
- Estilo visual minimalista con marca: `lib/ui/comun/tema.dart` (IBM Plex Sans empaquetada en `assets/fonts/`, fondo blanco y tinta/gris; azul `#14213D` como superficie de marca solo en login (`temaMarca()`) y panel de estado, y en el botón principal; naranja `#B4561B` solo en la barra de progreso del registro; verde/ámbar/rojo siempre con texto, con variantes `*SobreAzul`) y `lib/ui/comun/guia_visual.dart` (`PantallaPaso` con la acción fija abajo y la barra de `ProgresoPaso` que pone `FlujoInicio`, `Encabezado`, `PasosNumerados`, `NotaAlPie`). Sin tarjetas ni íconos en círculos. Nada de animaciones en bucle: rompen el `pumpAndSettle` de las pruebas. Única excepción: la barra sin valor de la hoja de descarga (`dialogo_actualizacion.dart`, solo dev), mientras se abre la conexión; sus pruebas usan `pump()` con una duración mientras la hoja está abierta (las hojas suben con una animación: tocar antes de que termine no acierta). Los `TextStyle` del tema derivan de `textTheme` (un `TextStyle` suelto pierde la familia y en las capturas de prueba sale en cajas). No cambiar textos que buscan las pruebas («Participante P01», «Todo en verde», «Ingresar», «Aceptar»…) ni las `Key`.
- Permisos del manifiesto están **congelados desde el 13/10**: `PACKAGE_USAGE_STATS`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `ACTIVITY_RECOGNITION`, `RECEIVE_BOOT_COMPLETED`, `INTERNET` + `<queries>` con intent `LAUNCHER`, **sin** `QUERY_ALL_PACKAGES`. Cambiar uno invalida el consentimiento ya firmado por los participantes y hace fallar `permisos.yml` en CI. **Un plugin trae permisos en su propio manifiesto** y Gradle los fusiona (`ota_update` trae 5): `permisos.yml` compara también el manifiesto fusionado de la APK de recolección con `.github/permisos/recoleccion_fusionado.txt` (desde el 15/11; antes solo leía `src/main`), y corre cuando cambia `pubspec.yaml`. Antes de agregar un plugin, mirar igual su `android/src/main/AndroidManifest.xml`. Lo que sea solo de dev va en `src/dev/` (manifiesto y Kotlin), con una versión que no hace nada en `src/recoleccion/` si `main` la llama (ver `InstaladorChannel.kt`).
- **Sesión (S16):** toda consulta del cliente de Supabase pasa por `getSession()`, que renueva la sesión **de memoria** si venció, sin mirar el disco. Antes de consultar, `SesionCompartida(...).alDia()`; lo que no necesite sesión (como `app_config`), por REST con `http` y la clave publicable. En dev, `registro_sesion.dart` anota cada renovación en `adb logcat -s flutter`.
- Outbox: cada evento se envía con `rpc('fn_publicar_evento', {evento})`, de uno en uno y en orden. El sobre nunca lleva `subject` ni `recibidoen` (los pone Supabase); `id` es UUID v4 minúsculas; `time` con zona horaria (`-05:00`); `origen: real`.
- Si `fn_publicar_evento` rechaza, el `hint` dice qué hacer: `no_autenticado` → renovar sesión y reintentar; `sin_consentimiento` → descartar; `sobre_invalido`/`tipo_no_permitido`/`subject_ajeno`/`id_repetido` → error de la app, descartar y loguear; `limite_excedido` (más de 5000 eventos en 24 h, migración 0014) y cualquier otro → reintentar más tarde sin borrar (`clasificarError` en `publicador_eventos.dart`). No convertir el caso por defecto en "descartar": se perderían datos legítimos de un celular que estuvo días sin red.
- **Consentimiento es por tipo de dato** (uso_apps, ubicación, movimiento, perfil, simulacros), nunca global. `uso.registrado` funciona sin consentimiento de ubicación (degradación elegante, modelo T no depende de L).
- Login con correo/contraseña (Supabase Auth) — **sin registro público**.
- El launcher **no bloquea ni modifica otras apps** (una app normal no puede); solo decide qué íconos muestra y pide su propio PIN.
- Firma: `android/app/build.gradle.kts` usa `android/key.properties` si existe (CI lo escribe desde secretos), si no cae a la clave de depuración.
- **Inferencia local (v2):** `Features.kt` debe dar exactamente lo mismo que `ml/contextapp_ml/features.py` sobre los 200 vectores de `ml/paridad/` (diferencia < 1e-4) antes de confiar en `EvaluadorRiesgo.kt`.
