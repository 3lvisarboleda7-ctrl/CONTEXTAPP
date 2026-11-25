package pe.uni.contextapp.launcher

import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.android.FlutterActivityLaunchConfigs.BackgroundMode
import io.flutter.embedding.engine.FlutterEngine
import pe.uni.contextapp.canal.CapturaChannel

/**
 * La pantalla de inicio del launcher v2 (PLAN §10). Solo existe en el flavor
 * dev: ver `src/dev/AndroidManifest.xml`.
 *
 * Corre en su propio motor de Flutter, con la entrada `principalLauncher` de
 * `lib/main_dev.dart` en vez de `main`: así no arrastra el onboarding ni la
 * pantalla de estado, y la captura sigue igual con o sin launcher.
 */
class LauncherActivity : FlutterActivity() {

    override fun getDartEntrypointFunctionName(): String = "principalLauncher"

    /** Flutter no pinta su fondo: detrás se ve el del usuario (`LauncherTheme`). */
    override fun getBackgroundMode(): BackgroundMode = BackgroundMode.transparent

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        LauncherChannel(this, flutterEngine.dartExecutor.binaryMessenger)
        // «Voy a prestar el celular» detiene la captura, y al terminar la devuelve.
        CapturaChannel(applicationContext, flutterEngine.dartExecutor.binaryMessenger)
    }
}
