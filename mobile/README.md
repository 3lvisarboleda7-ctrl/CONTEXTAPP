# mobile/ — app recolectora Flutter + captura nativa en Kotlin

**Dueño:** Steven. Solo Android 10+ (el evento `ACTIVITY_RESUMED` no existe antes). Paquete: `pe.uni.contextapp`.

![Arquitectura de ContextApp](../docs/arquitectura/diagrama.png)

```
mobile/
├── android/app/src/main/kotlin/pe/uni/contextapp/
│   ├── MainActivity.kt
│   ├── canal/          # CapturaChannel.kt: MethodChannel hacia Dart
│   ├── captura/        # CONTEXTO: UsoAppsCollector, UbicacionCollector, MovimientoCollector
│   ├── receptores/     # ArranqueReceiver (BOOT_COMPLETED), TransicionReceiver, PantallaReceiver
│   ├── trabajo/        # CapturaPeriodicaWorker (WorkManager, 15 min)
│   ├── buffer/         # BufferNativo: SQLite nativo que Dart drena
│   ├── inferencia/     # v2: Features.kt, EvaluadorRiesgo.kt (ONNX Runtime)
│   └── launcher/       # v2: PoliticaProteccion.kt, LauncherActivity.kt
├── lib/
│   ├── main.dart / main_dev.dart   # entrada por flavor
│   ├── app/            # router, tema, inyección de dependencias
│   ├── core/           # config, reloj, errores, BUILD_SHA
│   ├── dominio/        # modelos/, eventos/ (validados contra contracts/)
│   ├── datos/          # local/ (drift: outbox, buffer), nativo/, remoto/
│   ├── servicios/      # sincronizador, ciclo de vida
│   └── ui/             # onboarding, consentimiento, perfil, estado, simulacro, privacidad, launcher
└── test/               # unidad/, contratos/ y pruebas de widget
```

## Flavors

| Flavor | Paquete | Nombre en el celular | Entrada | Captura |
|---|---|---|---|---|
| `recoleccion` | `pe.uni.contextapp` | ContextApp | `lib/main.dart` | Encendida |
| `dev` | `pe.uni.contextapp.dev` | ContextApp Dev (con cinta DEV) | `lib/main_dev.dart` | Apagada por defecto |

Las dos apps conviven en el mismo celular. El entorno llega a Dart como `Entorno` ([lib/core/entorno.dart](lib/core/entorno.dart)). Siempre hay que indicar `--flavor` y también `-t`: en Windows, sin `-t` Flutter pasa a Gradle `lib\main.dart` y la compilación falla con `Error when reading '/main.dart'`.

## Firma y actualizaciones

En la pantalla de estado, debajo del panel del participante, aparecen el canal (Dev o
Recolección), la versión y el número de compilación de la APK instalada. Se pueden leer sin
conexión. Para comprobar una actualización, compara el canal y la compilación entre celulares.

En Dev, las hojas de oferta y descarga se pueden desplazar con letra grande. Durante la
descarga, Atrás y deslizar conservan el progreso. «Cancelar» detiene la descarga.

Las pruebas del arranque de pantalla comprueban el registro de sesión y el instalador por
flavor. También cubren la respuesta original del cliente HTTP con el registro desactivado
y la comprobación de actualización que termina con una descarga en curso.

`android/app/build.gradle.kts` firma las APK de release con `android/key.properties` si existe (en CI lo escribe `apk.yml` a partir de los secretos) y, si no, con la clave de depuración. Para recibir el aviso de "Actualizar", la app necesita `BUILD_SHA` y `BUILD_RAMA`, que el CI inyecta con `--dart-define-from-file`, y el servicio heredado del proyecto anterior (`actualizacion_service.dart`, `descarga_apk.dart` y `build_info.dart` en [Sistema-Inteligente-Ventas](https://github.com/StevenCadilloS/Sistema-Inteligente-Ventas/tree/arbol5-modelo-ofertas)), que va en `lib/datos/remoto/`.

**Esto es más crítico en la v2 que en la v1.** Con 20+ participantes que no están en el proyecto, una APK que no se puede instalar encima de la anterior significa desinstalar, perder lo que el buffer no sincronizó y volver a pedir el consentimiento. La clave de firma y su contraseña van a un gestor de contraseñas, con copia aparte.

**Cómo se avisa y se instala** (desde el 14/11). `lib/datos/remoto/actualizaciones.dart` lee `app_config` por REST con la clave publicable y **sin sesión**, con `http` y no con el cliente de Supabase: el de Supabase renueva la sesión de memoria antes de cada consulta (S16 en [HALLAZGOS](../docs/HALLAZGOS.md)), y esta corre cada vez que la app vuelve al frente. Si el commit publicado es otro, aparece la franja «Hay una versión nueva». Después depende del flavor:

| Flavor | Qué pasa al tocar «Actualizar» | Por qué |
|---|---|---|
| `recoleccion` | Abre la APK en el navegador, que la descarga y ofrece instalarla | Instalar desde la app pide `REQUEST_INSTALL_PACKAGES`, que no está en la lista congelada. `src/recoleccion/…/InstaladorChannel.kt` existe solo para que compile y no responde a nada |
| `dev` | Al detectar la versión se ofrece en una hoja que sube desde abajo (panel azul noche con la fecha de publicación), una vez por apertura; mientras hay una hoja abierta la franja no se muestra; la descarga va dentro de la app con barra de progreso, y al terminar se abre el instalador de Android, que la pone encima y conserva la sesión | El permiso y el `FileProvider` están solo en `src/dev/AndroidManifest.xml`, y el código que instala en `src/dev/…/InstaladorChannel.kt` |

No se usa el plugin `ota_update`: su manifiesto declara `REQUEST_INSTALL_PACKAGES`, `INSTALL_PACKAGES`, `ACCESS_NETWORK_STATE`, `ACCESS_WIFI_STATE` y `WRITE_EXTERNAL_STORAGE`, que se fusionarían también en la APK de recolección. Hasta el 15/11, `permisos.yml` no lo habría visto, porque solo leía `src/main/AndroidManifest.xml`; desde entonces compara también el manifiesto fusionado de la APK de recolección. **Antes de agregar un plugin, mirar su `android/src/main/AndroidManifest.xml`.** La primera vez, Android pide permitir «Instalar apps desconocidas» para ContextApp Dev; el diálogo lleva a ese ajuste y después basta con tocar Reintentar. La versión que trajo esto (`ccc381d`, 14/11) todavía se instala por el navegador, porque la anterior no sabía descargar sola; desde la siguiente, la app dev se actualiza dentro de ella.

**Para probar una actualización en un celular** basta con fusionar en `main` cualquier cambio dentro de `mobile/`, aunque sea un `.md`: `apk.yml` publica otra APK dev, `app_config` cambia de commit y, al volver a abrir ContextApp Dev, aparece la oferta. Una versión nueva se ve con el diseño de la que está **instalada**: el diseño de las hojas de #145 se ve recién al actualizar desde una versión que ya lo trae.

**Registro de la sesión (solo dev).** `lib/datos/remoto/registro_sesion.dart` anota en el registro de Android cada renovación de la sesión: qué motor la hizo, la huella del token usado (8 caracteres de su SHA-256, nunca el token), la respuesta y desde qué código salió. `SesionCompartida` anota si leyó el disco o la memoria, y `AlmacenSesion` cada escritura y borrado del disco. Se lee con `adb logcat -v time -s flutter | grep ContextApp.Sesion` (ver [HALLAZGOS → Cómo repetirlo](../docs/HALLAZGOS.md#cómo-repetirlo)).

**Qué activa cada flavor** está en un solo lugar, `lib/app/arranque.dart` (`Arranque.pantalla` en `app.dart`, `Arranque.segundoPlano` en `segundo_plano.dart`), que además inicia Supabase con las mismas opciones en los dos motores (`iniciarSupabase`); `arranque_test.dart` comprueba que recolección no active ni el registro ni la actualización dentro de la app, y que Supabase reciba el cliente que anota. En Kotlin, la decisión de instalar (`decidirInstalacion`, en el `InstaladorChannel.kt` de dev) y la respuesta que recibe Dart (`respuestaParaDart`) se prueban en la JVM con `DecisionInstalacionTest.kt`: no instala una APK de otra app y pide el permiso antes de abrir el instalador.

## Uso

```powershell
cd mobile
flutter pub get
flutter run --flavor dev -t lib/main_dev.dart       # desarrollo (también: tarea "Flutter: run dev")
flutter run --flavor recoleccion -t lib/main.dart   # la app que captura el dataset
flutter test
```

Para hablar con Supabase hace falta la URL y la clave *publishable* de `contextapp-dev`. En local van en `mobile/env.json`, que git ignora, con el mismo formato que arma el CI:

```json
{
  "SUPABASE_URL": "https://lkuetwpkobgjukeekkyq.supabase.co",
  "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_…",
  "BUILD_SHA": "",
  "BUILD_RAMA": ""
}
```

La clave se copia del dashboard ([supabase/README.md](../supabase/README.md#3-clave-publishable-para-la-app)). Desde entonces, se agrega `--dart-define-from-file=env.json` a `flutter run`, también en la tarea "Flutter: run dev" de `.vscode/tasks.json`. Con `BUILD_SHA` vacío, la app no busca actualizaciones: es lo esperado en local.

---

## Hoja de ruta (Steven)

Sigue el cronograma del [PLAN §13.2](../docs/PLAN.md#132-detalle-semanal). Cada bloque dice qué hacer, en qué carpeta y cómo saber que está listo.

**Cómo trabajar.** Una rama por tema (`steven/<tema>`) y *pull request* a `main` ([README → Ramas](../README.md#ramas-y-flujo-de-trabajo)). Cada merge que toca `mobile/` publica la APK de **ContextApp Dev**. Para probar una APK antes del merge: *Actions → APK → Run workflow* con tu rama.

**Lo que ya tienes en Supabase** ([supabase/README.md → Cómo la usa la app](../supabase/README.md#cómo-la-usa-la-app)): `fn_otorgar_consentimiento`, `fn_revocar_consentimiento` y `fn_publicar_evento`, que recibe el sobre de cada evento y, si lo rechaza, te dice en el `hint` si reintentar o descartar.

> **Lo que cambió para ti con la v2.** La captura es casi la misma, pero hay tres diferencias que importan desde el primer día:
> 1. **No hay zonas que el usuario declare.** Ya no se registran geofences ni se guardan coordenadas solo en el celular: se **envían muestras de ubicación** con `ubicacion.muestreada.v1`, y los lugares habituales los infiere Juan en el servidor ([ADR 0004](../docs/adr/0004-coordenadas-en-el-servidor.md)). Eso te quita trabajo: no hay `GeofencingClient` ni `GeofenceReceiver` ni pantalla de zonas.
> 2. **Aparecen las sesiones.** Hay que capturar desbloqueo y bloqueo (`KEYGUARD_HIDDEN`, `SCREEN_NON_INTERACTIVE`) y emitir `sesion.iniciada` / `sesion.terminada`. La sesión es la unidad de decisión del modelo ([PLAN §9.1](../docs/PLAN.md#91-unidad-de-análisis)), así que sin ella no hay nada que evaluar.
> 3. **Los usuarios no son ustedes tres.** Son 20+ personas que no te van a avisar si algo falla. La pantalla de estado y la guía de batería por marca dejan de ser un detalle y pasan a ser el entregable que decide si el dataset existe.

### Para el martes 13/10 (domingo 11 y lunes 12) — camino crítico

El detalle con criterio de "listo" por tarea está en [PLAN §14.1](../docs/PLAN.md#141-orden-de-ejecución-domingo-11-y-lunes-12). Resumen:

1. **Permisos** en `android/app/src/main/AndroidManifest.xml`: `PACKAGE_USAGE_STATS`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `ACTIVITY_RECOGNITION`, `RECEIVE_BOOT_COMPLETED`, `INTERNET`. Más `<queries>` con el intent `LAUNCHER`, **sin** `QUERY_ALL_PACKAGES`. Se congelan el 13/10: después, cambiarlos hace fallar el CI.
2. **Uso de apps** (`captura/UsoAppsCollector.kt`): `UsageStatsManager.queryEvents(inicio, fin)`, sumando los segundos en primer plano entre `ACTIVITY_RESUMED` y `ACTIVITY_PAUSED`. Es un acceso especial: se abre con `Settings.ACTION_USAGE_ACCESS_SETTINGS` y el usuario lo activa a mano. Antes del primer desbloqueo tras reiniciar, el sistema no devuelve datos.
3. **Sesiones** (`receptores/PantallaReceiver.kt`): `KEYGUARD_HIDDEN` abre la sesión, `SCREEN_NON_INTERACTIVE` la cierra. Cada `uso.registrado` lleva su `sesionId` y su **posición dentro de la sesión**.
4. **Ubicación y movimiento** (`captura/UbicacionCollector.kt`, `MovimientoCollector.kt`): Fused Location con precisión equilibrada cada 15 min y al cambiar de actividad; `ActivityRecognitionClient.requestActivityTransitionUpdates` con `STILL`, `WALKING`, `ON_BICYCLE` e `IN_VEHICLE`. `ACCESS_BACKGROUND_LOCATION` se pide aparte y el usuario tiene que elegir "Permitir todo el tiempo".
5. **Segundo plano y buffer** (`trabajo/CapturaPeriodicaWorker.kt`, `buffer/BufferNativo.kt`): WorkManager cada 15 min, que es el mínimo de Android. El worker y los receptores escriben en SQLite nativo; `canal/CapturaChannel.kt` le permite a Dart vaciarlo. `ArranqueReceiver` reprograma el worker al reiniciar.
6. **Onboarding** (`ui/onboarding/`, `ui/consentimiento/`, `ui/perfil/`):
   - Login con correo y contraseña (Supabase Auth). La app no tiene registro público.
   - Consentimiento **por tipo de dato**: uso de apps, ubicación, movimiento, perfil y simulacros. El texto informa que se elaboran perfiles de comportamiento y tiene versión (`2026-10`). Por cada tipo aceptado: `rpc('fn_otorgar_consentimiento', {tipo, version_texto})`.
   - Perfil de control ([PLAN §6.4](../docs/PLAN.md#64-variables-de-control-perfil-del-participante)): rango de edad, estado civil, rango de ingresos y ocupación, **todos con "prefiero no responder"**. Se escribe una vez.
7. **Outbox local y envío** (`datos/local/`, `datos/remoto/publicador_eventos.dart`): tabla de drift; cada evento se envía con `rpc('fn_publicar_evento', {evento})`, de a uno y en orden. El sobre lleva `id` en UUID v4 minúsculas, `time` con zona horaria (`-05:00`), `source` igual a `/contextapp/mobile` y `origen: real`. **Nunca** lleva `subject` ni `recibidoen`: los pone Supabase.
8. **Pantalla de estado** (`ui/estado/`): "Capturando · último envío hace 3 min · 128 eventos hoy", y en rojo lo que falte: permiso de uso no concedido, ubicación no "todo el tiempo", optimización de batería activa, sin red. Es lo que mira el participante cuando le preguntes si funciona.
9. **Pausar y retirarse** (`ui/privacidad/`): pausar detiene la captura; retirarse dispara `participante.retirado` y vacía el buffer y el outbox local.
10. **Aviso de actualización**: copiar `actualizacion_service.dart`, `descarga_apk.dart` y `build_info.dart` del proyecto anterior a `datos/remoto/`.

**Si no alcanza:** 1, 2, 3, 5, 6, 7, 8 y 10 — solo uso de apps y sesiones. Eso ya captura la señal principal del modelo T. La ubicación y el movimiento (paso 4) pueden llegar el 15/10 como actualización, antes del inicio oficial del 20/10. Lo que **no** puede faltar el 13/10 es el consentimiento y el perfil: sin ellos, los datos que entren no sirven legalmente.

### S1 (13–19/10): sobrevivir al piloto

- **Batería por marca:** dejar la app 24 h en los 3 celulares y anotar qué hubo que desactivar (optimización de batería, inicio automático en Xiaomi, "Pausar actividad si no se usa"). Eso alimenta `docs/GUIA_INSTALACION.md`, que mantiene Juan.
- Medir el consumo real con las estadísticas de batería de Android. Meta: ≤ 3 % diario ([PLAN §11.1](../docs/PLAN.md#111-requisitos-de-apk-ligera)).
- Corregir los huecos de captura que aparezcan en el panel de cobertura de Elvis.

### S2–S4 (20/10–09/11): APK v1

- **Modo simulacro** (`ui/simulacro/`): un interruptor que marca todo lo capturado con `origen: simulacro` y el escenario (A o B), y emite `simulacro.iniciado` / `simulacro.terminado`. Es lo que genera las etiquetas de la evaluación: si falla, no hay conjuntos de prueba A y B.
- **Marcar apps críticas propias:** el participante puede añadir apps a su lista de críticas, además del catálogo.
- **Aviso de cobertura baja:** si `calidad.alerta` llegó para este participante, mostrarlo en la pantalla de estado con qué revisar. **No se hará en esta recolección** (#94, cerrada el 08/11): necesita una APK para todos, la de noviembre ya se usó, y en diciembre llegaría con el grupo principal terminando. Mientras tanto, Elvis revisa la cobertura a diario en Grafana y escribe por WhatsApp. Queda como mejora para una versión futura: una tabla en Supabase que llene `relay_svc/vuelta.py` y una consulta en `EstadoPantalla`.
- **Mensaje del simulacro rechazado:** desde la `0021`, el servidor rechaza abrir un simulacro fuera de los días 24 a 30 con la pista `fuera_de_ventana_simulacros`, pero `seccion_simulacro.dart` muestra cualquier error como «hace falta internet». En una próxima APK, mostrar «Tu semana de simulacros es del … al …» con esa pista.
- **Estado al 08/11:** modo simulacro (#49), apps críticas propias (#50), aviso de autoencendido en Xiaomi (#48) y batería y tipo de conexión (`celular.muestreado`, #58) ya en `main`. El aviso de cobertura baja queda para después (#94).
- Publicar la v1, con el consentimiento `2026-11` y el corte a los 30 días (plan 2.3), por *pull request* a `recoleccion`, avisando antes al grupo.

### S5–S7 (10/11–30/11): launcher e inferencia

| Semana | Qué | Dónde |
|---|---|---|
| S5 | Esqueleto del launcher: `LauncherActivity` que lista las apps con `<queries>` y pregunta a `PoliticaProteccion` antes de abrir (las críticas ya no se agrupan: 26/11) | `launcher/` |
| S6 | ONNX Runtime para Android con un modelo de prueba de Juan. **Primero la paridad:** `Features.kt` tiene que dar lo mismo que `features.py` en los 200 vectores de [ml/paridad/](../ml/paridad/), diferencia < 1e-4 | `inferencia/` |
| S7 | Interfaz de PIN y ocultamiento, con la explicación ("Lugar no habitual a esta hora") y el botón "Fui yo". Cada decisión emite `riesgo.evaluado` con la versión del modelo | `launcher/`, `ui/launcher/` |

El launcher pide **menos de lo que parece**: no bloquea ni modifica otras apps (una app normal no puede). Solo decide qué íconos muestra y pide su propio PIN ([PLAN §4.2](../docs/PLAN.md#42-fuera-del-alcance)).

**Solo en dev.** `LauncherActivity`, `LauncherChannel` y `PoliticaProteccion` viven en `android/app/src/dev/`, y su manifiesto es el único con el filtro `HOME`: la APK de `recoleccion` no los trae aunque el código esté en `main`, así que un arreglo urgente de `main` a `recoleccion` no les lleva el launcher a los participantes. La pantalla (`lib/ui/launcher/`) arranca en su propio motor con `principalLauncher` de `lib/main_dev.dart`, sin Supabase: las críticas salen del catálogo guardado en la base local. Para probarlo: Ajustes → Apps predeterminadas → App de inicio → «ContextApp Dev · Inicio»; para volver, mantener presionado el fondo del launcher (Ajustes, con el PIN) → «Cambiar la pantalla de inicio».

- **Estado al 02/11:** esqueleto hecho (lista, críticas aparte, buscador, `PoliticaProteccion` que siempre responde «normal»). Falta conectar ONNX (S6) y el PIN y el ocultamiento (S7).
- **Estado al 05/11:** inferencia con ONNX Runtime (`inferencia/Inferencia.kt`, solo dev: `devImplementation`) y niveles en `PoliticaProteccion.nivel` (P95 → PIN, P99 → ocultar, `NaN` → ocultar por M4, un solo par de umbrales por modelo: los dos pares, quieto y en movimiento, se quitaron el 21/11 por la decisión H). En un motorola edge 50 los siete modelos de demostración dan lo mismo que Python en los 200 vectores (< 1e-4) y deciden en ≈0,1–0,3 ms (meta del PLAN §15: < 100 ms). Falta `Features.kt` (M7), que necesita vectores desde datos crudos, y conectar `evaluar` cuando haya variables y modelos del dueño (S8).
- **Estado al 06/11:** PIN y ocultamiento (S7), solo en dev.
  - El launcher exige crear un PIN propio la primera vez, sin forma de saltarlo.
  - Se guarda como PBKDF2-HMAC-SHA256 con sal; la prueba incluye el vector del RFC 7914. Después de 5 fallos hay que esperar 30 s, y la cuenta se conserva aunque se cierre el launcher.
  - Nivel medio: pide el PIN con la explicación antes de abrir. Nivel alto: oculta las críticas, también del buscador, hasta ingresar el PIN. Basta con que una sola salga alta para ocultarlas todas (O4, 01/12); el desbloqueo termina al salir del launcher.
  - Mientras `PoliticaProteccion` no tenga modelo, el menú «Pruebas: forzar nivel» (que pide el PIN) fuerza el nivel de las críticas.
  - Pendiente para cuando haya modelo (S8): emitir `riesgo.evaluado` y `riesgo.confirmado` («Fui yo»), porque el contrato exige `modeloVersion` y `puntaje`, y una prueba forzada no debe ensuciar los datos.
- **Estado al 07/11:** `inferencia/Features.kt` (M7, #95), solo en dev. Calcula las 49 variables LTM igual que `features.py` y `geo.py`. `FeaturesTest` (JVM, `./gradlew :app:testDevDebugUnitTest -Ptarget=lib/main_dev.dart`) lo compara con los 128 vectores de [ml/paridad/features_demo.json](../ml/paridad/FEATURES.md): todos los valores con error < 1e-4. Falta conectarlo en S8: armar el `Uso` de la apertura con los eventos del celular y el `PerfilDueno` que llegue con el modelo.
- **Estado al 22/11:** el launcher ya recorre el camino completo al tocar una app crítica (`launcher/MotorLauncher.kt`, solo dev):
  1. Captura al día con `UsoAppsCollector.capturar()`, para que la sesión llegue hasta este instante.
  2. Arma la apertura con `inferencia/ContextoMomento.kt`, con las mismas reglas que la captura:
     - la app que seguía abierta cuenta como anterior y la nueva va en la posición siguiente;
     - sin bloqueo de pantalla, cuenta desde el encendido.
     - La ubicación es el último punto de los 15 min previos (decisión K), sin los de precisión peor que 100 m, como `limpieza.py`.
     - Los picos de GPS son la única diferencia con el entrenamiento: se reconocen con el punto siguiente, que en vivo todavía no existe.
  3. Calcula las 49 variables con `Features.kt`.
  4. Obtiene un puntaje del modelo y lo anota en `adb logcat -s MotorLauncher`, con la latencia.
  - **Los datos del momento** salen de `buffer/ContextoReciente.kt`, una copia corta dentro de la base nativa. Hace falta porque el buffer se vacía en cuanto Dart envía.
    - `BufferNativo` la arma con los mismos registros que guarda para enviar, en la misma transacción. Si algo falla, solo se pierde la copia, nunca el registro.
    - Guarda la ubicación y el movimiento de los últimos 30 min, y las apps ya cerradas de la sesión en curso.
    - Son los mismos datos que la captura ya envía: nunca salen del celular y `BufferNativo.vaciar()` los borra.
    - Pesa unos pocos KB. Se escribe también en la APK de recolección (el código está en `main`), pero allí nadie lo lee.
    - Se poda al escribir y al leer. Con la captura en pausa, lo viejo sigue en la base hasta la próxima escritura, pero nadie lo ve.
  - **Las categorías** de las apps las pasa Dart con la misma regla que la captura: el catálogo, o la que declara la app en Android. Manda también las del catálogo que no están en el cajón, porque una app anterior de la sesión puede no tener ícono.
  - **Todavía no decide:** usa el modelo de demostración (`bosque`) y un perfil vacío, así que el nivel queda en normal. Faltan el modelo del dueño, sus umbrales y su perfil (#172). El «forzar nivel» de pruebas sigue igual.
  - **Pruebas:** `ContextoMomentoTest` comprueba que la apertura armada en el launcher coincide con el `uso.registrado` que la captura emite después para esa misma apertura. `ContextoRecienteTest` cubre la poda y el JSON.
  - **En el motorola edge 50 de Steven** (22/11, captura de dev apagada): de 1,2 a 3,9 ms por evaluación, contando la captura, las variables y el modelo. La app se abre unos 20 ms después del toque.
- **Estado al 23/11 (Paso 2):** `riesgo.evaluado` y «Fui yo» (`servicios/registro_riesgo.dart`).
  - **Qué se envía:** al tocar una app crítica, el motor devuelve todo lo del contrato y Dart lo deja en el outbox.
    - La evaluación trae puntaje, nivel, versión del modelo, categoría y latencia.
    - También la actividad, que es la que vio el modelo (las columnas `mov_*`).
    - La ubicación va solo con el consentimiento de ubicación vigente, y la actividad solo con el de movimiento. Si no, sale `desconocida`, aunque la copia corta todavía tenga movimientos de los 30 min previos.
    - Sale con `origen: prueba`, o `simulacro` si hay uno en curso. La prueba de campo también es en dev (decisión J).
  - **Solo con el modelo del dueño:** sin versión de modelo no se envía nada. Hoy no se envía nada, porque es el de demostración.
    - Tampoco se envía con el nivel forzado de pruebas.
    - Tampoco cuando el launcher evalúa todas las críticas al volver al inicio para decidir qué ocultar: eso no es una apertura.
    - Tampoco lo que el contrato rechazaría (puntaje negativo, versión vacía o de más de 40 caracteres): el servidor lo descartaría y la pantalla preguntaría «¿Fuiste tú?» por un evento que no existe.
    - Si guardar el evento falla, la app se abre igual: se pierde el registro de esa apertura, no la apertura. El error se anota sin el sobre, que lleva coordenadas.
    - Un puntaje por encima de 10¹⁵ (el tope general de la `0023`) va como nulo, que el contrato ya trata como riesgo alto: es un impostor muy raro, y perder el evento sería perder esa señal.
    - `riesgo.confirmado` lleva el origen de la evaluación que cita, aunque el simulacro haya terminado mientras el dueño respondía.
  - **`latenciaMs`** es lo que espera quien tocó la app: captura, variables y modelo.
  - **«¿Fuiste tú?»:** después de un PIN correcto, si se envió la evaluación, la pantalla pregunta antes de abrir la app. «Fui yo» o «No fui yo» dejan un `riesgo.confirmado` con los segundos hasta responder. Si se cierra sin responder, no se envía nada.
  - **El modo** sale siempre `activo` por ahora. `sombra` (día 1) y `pausado` (los dos botones de la decisión L) llegan con el Paso 3.

- **Estado al 25/11 (Paso 3, primera parte):** el modelo del dueño (#172). El launcher pasa a Elvis.
  - **De dónde sale:** cada sincronización de dev (`ModeloDueno.alDia`, al final, después de enviar) lee la fila vigente de `modelos` y baja el ONNX y el perfil de su carpeta del bucket. Comprueba los dos `sha256` y los guarda en `ajustes`, en una transacción.
    - Si algo no cuadra, se queda el anterior y se reintenta en la próxima sincronización.
    - Una recalibración (mismos archivos, otros umbrales) no los vuelve a bajar.
    - `BaseLocal.vaciar` se los lleva al retirarse o cerrar la sesión: el perfil son coordenadas.
    - En la APK de recolección no se baja nada (`Arranque.sincronizador` deja `modeloDueno` nulo).
  - **Cómo decide:** el launcher compara en cada apertura la ficha guardada con la cargada, así que un modelo o unos umbrales nuevos valen sin reiniciarlo. Kotlin (`ModeloDueno.kt`) vuelve a comprobar las huellas; un modelo T recibe las 39 primeras columnas, uno LT las 44 y uno LTM las 49.
  - **Si el modelo no se puede usar** (archivo dañado, ONNX que no carga, recorrido que falla), una crítica **pide el PIN** y dice «No se pudo comprobar si este uso es del dueño». No se envía `riesgo.evaluado`, porque no hay puntaje. Un puntaje que no es número no es una falla: sigue siendo riesgo alto (M4).
  - **Sin modelo publicado** todo sigue igual que antes: el de demostración, nivel normal y nada que enviar.
  - **Falta:** probarlo en un celular con un modelo publicado en dev.
- **Estado al 25/11 (aspecto, S9):** fondo de pantalla, favoritos y reloj.
  - **Fondo del usuario:** lo dibuja el sistema (`LauncherTheme`, `windowShowWallpaper`, y Flutter transparente), sin leerlo ni pedir permisos. Un velo negro al 55 % deja el texto blanco con contraste 4,7 a 1 sobre un fondo blanco.
  - **Favoritos:** hasta 4, con una pulsación larga. Pasan por la misma política que la lista, una crítica oculta tampoco aparece ahí, y se guardan solo en el celular (`BaseLocal.vaciar` se los lleva).
  - **Inicio limpio y cajón:** la pantalla de inicio muestra la hora y los favoritos; deslizar hacia arriba desde cualquier parte (o la flecha) abre todas las apps con el buscador. Atrás, la flecha y volver al inicio lo cierran. Android no deja copiar el orden, las carpetas ni los gestos de la pantalla de inicio del fabricante.
  - **Reloj y fecha:** se actualizan al cambiar el minuto, no cada segundo, por la batería.
  - **Comprobar en el celular:** que se vea el fondo y que el cambio de pantalla de inicio siga funcionando.
- **Estado al 25/11 (Paso 3, segunda parte):** sombra y pausa (`servicios/proteccion.dart`), con la especificación de `backend/adaptacion/adaptacion_svc/modo.py` y sus mismos casos de prueba.
  - **Sombra:** el día 1 es el de la primera evaluación con el modelo del dueño. Se evalúa y se envía con `modo: sombra`, y la app se abre siempre. Se activa al día siguiente del primer día con 5 evaluaciones o más y 10 % o menos de PIN, y queda activa. Los días son de Lima.
  - **Qué cuenta:** las críticas evaluadas con el modelo del dueño, también en pausa. No cuentan las fallas, el nivel forzado, lo de un simulacro ni lo marcado «No fui yo».
  - **«Voy a prestar el celular»:** hasta la medianoche de Lima no se evalúa, no se envía y se detiene la captura **de dev**. La app de recolección es otra y se pausa aparte; el diálogo lo dice. **«Pausar protección»:** sigue evaluando con `modo: pausado`, sin actuar. Las dos, y reanudar, piden el PIN.
  - **El reloj del celular** lo puede cambiar quien lo tenga: que ya se activó queda guardado, y atrasarlo (más de 5 min respecto a lo último que vio el launcher) termina la pausa y no revive una vencida. Un historial ilegible protege.
  - **El nivel forzado** de pruebas actúa también en sombra: es el plan B de la demo. Prestado, no.
  - **Comprobar en el celular** (ninguna prueba lo cubre): que los dos botones no fallen con `MissingPluginException`, es decir, que `LauncherActivity` registre `CapturaChannel`.
  - **Para la prueba de campo hay que activar la captura en ContextApp Dev:** sin ella, la sesión y el contexto que ve el modelo no son los del momento.
- **Estado al 26/11 (diseño confiable):** quien tenga el celular en la mano no puede saber qué apps son críticas ni si la protección está en pausa (lo pidió Elvis).
  - **Sin secciones:** el cajón es una sola cuadrícula por nombre, en el orden de Android, con las críticas mezcladas y con el mismo aspecto. `Launcher.apps()` ya no las pone primero. Las críticas solo se marcan en la pantalla de la app que lo pide, detrás del inicio de sesión.
  - **Recarga del cajón (#193):** Android reutiliza los íconos en caché. Al volver al inicio, el launcher oculta la lista anterior mientras obtiene la nueva, para respetar el nivel de protección vigente. El indicador aparece si la espera llega a 300 ms. Si Android rechaza una apertura desde Ajustes, se muestra «No se pudo abrir.».
  - **Toques rápidos:** el launcher atiende una apertura a la vez, desde que se toca el ícono hasta que acaba el flujo, incluido el PIN. Al regresar al inicio se puede tocar una app de nuevo aunque siga pendiente una evaluación anterior.
  - **Comprobación del PIN:** las pruebas distinguen entre quedar inactivo, cuando se conserva lo escrito, y volver al inicio, cuando se limpia incluso el primer PIN. Mientras se verifica un intento, «Continuar» queda desactivado y el teclado no inicia una segunda verificación.
  - **Fallo al leer el PIN:** al iniciar o volver, «Reintentar» permite volver a consultar el PIN guardado. El cuadro de creación se abre cuando la lectura confirma que todavía falta configurarlo.
  - **Sin avisos a la vista:** «En observación», «Protección pausada» y «Celular prestado» ya no salen en el inicio ni en el cajón: avisaban justo cuando el celular estaba desprotegido.
  - **Ajustes, detrás del PIN:** no hay un botón a la vista (27/11, lo pidió Elvis): se entra manteniendo presionado el fondo del inicio o del cajón, como en las pantallas de inicio de siempre (un ícono, en cambio, abre sus favoritos). Pide el PIN y recién muestra el estado de la protección (día, modo y nivel forzado) y todas las opciones: mostrar las ocultas, prestar, pausar o reanudar, abrir ContextApp, cambiar el PIN, forzar el nivel y cambiar la pantalla de inicio. Prestar y pausar solo piden confirmar, porque el PIN ya se ingresó. Si no se puede leer el estado, Ajustes se abre igual y ofrece todo, también reanudar. **Al volver al launcher se cierra todo lo que quedó abierto** (Ajustes, un cuadro de PIN con el PIN escrito, «¿Fuiste tú?», la hoja de favoritos), y nada de eso se aplica: las opciones de Ajustes ya no piden el PIN, y otra persona podría tocar «Continuar» (lo encontró el probador el 26/11). Tampoco sigue lo que se empezó antes de salir y estaba esperando a la base: Ajustes no se abre, el nivel no se fuerza, un toque viejo no pide el PIN y una app no se abre sola después de «Fui yo». Si se cerró el del primer PIN, se vuelve a pedir, y nunca hay dos. Si la cortina de notificaciones deja el launcher inactivo, los cuadros se cierran cuando Android avisa que volvió al primer plano. Con prestado, Ajustes no menciona el nivel forzado, porque no actúa. ContextApp no está en el cajón, porque muestra la lista de críticas: se abre desde Ajustes. `launcher_ajustes_test.dart` comprueba la orden que llega al canal de Android desde la pantalla real (`pantallaLauncher` en `lib/app/launcher.dart`), también en pausa o prestado, y los gestos: un toque al fondo no abre nada y mantener un ícono abre sus favoritos, también con el cajón filtrado y el teclado abierto (pruebas escritas por Codex el 27/11), y que el tema nativo (`tema_launcher.xml`) deje la barra transparente antes del primer cuadro. Qué paquete abre cada orden lo decide `paqueteParaAbrir` en `LauncherChannel.kt`, probado en la JVM con `AbrirDesdeLauncherTest.kt`: `abrirContextApp` abre la app misma, nunca la que se tocó antes.
  - **Barra de navegación transparente** (27/11): los botones de abajo se ven sobre el fondo del usuario, sin el velo gris que Android pone con la navegación de tres botones (`barrasLauncher` en `tema.dart` y `enforceNavigationBarContrast` en `tema_launcher.xml`).
  - **El PIN de una app no dice si el nivel está forzado.** Los textos le hablan a quien tiene el celular («Confirma que eres tú: el lugar o la hora no se parecen a tu uso habitual»), y al crear el PIN se aclara que se guarda solo en el celular.
  - **Lo que sigue a la vista, a propósito:** que una app pida el PIN al tocarla, y que con nivel alto falten íconos. Es lo mínimo para proteger; con nivel alto, quien no conoce el celular no sabe qué falta.

**Prueba en el celular.** `connectedDevDebugAndroidTest` desinstala la app al terminar y borra la sesión y lo capturado. Para conservarlos, se instala encima (las dos APK firman con la clave de depuración si no hay `key.properties`) y se lanza a mano:

```bash
cd mobile/android && ./gradlew :app:assembleDevDebug :app:assembleDevDebugAndroidTest -Ptarget=lib/main_dev.dart
adb install -r ../build/app/outputs/apk/dev/debug/app-dev-debug.apk
adb install -r ../build/app/outputs/apk/androidTest/dev/debug/app-dev-debug-androidTest.apk
adb shell am instrument -w pe.uni.contextapp.dev.test/androidx.test.runner.AndroidJUnitRunner
adb logcat -d | grep LATENCIA_CONTEXTAPP     # latencia por modelo
adb uninstall pe.uni.contextapp.dev.test      # y reinstalar la APK dev de release
```

### S8–S11 (01–28/12)

| Semana | Qué |
|---|---|
| S8 | Integrar los modelos reales por participante, descargados de Storage (`inferencia/`) |
| S9 | Launcher v2 completo y probado en los 3 celulares. Incluye que se sienta como el celular de siempre, para que el voluntario no lo abandone a mitad de la prueba de campo: **fondo de pantalla del usuario** con `android:windowShowWallpaper="true"` y la actividad transparente, para que lo dibuje el sistema (**no** `WallpaperManager.getDrawable()`, que en Android 13+ pide permiso de almacenamiento y contradice el paso 10 de la guía); **fila de favoritas** abajo, que pasa por `PoliticaProteccion` igual que la lista (una crítica oculta o con PIN no se abre libre desde ahí) y se guarda solo en el celular, sin ir a Supabase ni al modelo; y **reloj y fecha** arriba. El cajón de apps, solo si sobra tiempo; widgets, no (mucho código y no aporta al modelo) |
| S10 | **Prueba de campo (5 días)** con el equipo y voluntarios: FRR real (cuántas veces el launcher pidió PIN al dueño), latencia por evaluación y batería. Son tres de los criterios medibles de [PLAN §15](../docs/PLAN.md#15-criterios-de-éxito-medibles) |
| S11 | Demo para el aula y modo simulacro presentable; ensayo del reto en vivo |
