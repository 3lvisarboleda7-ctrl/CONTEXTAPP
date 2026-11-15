package pe.uni.contextapp.canal

import android.app.Activity
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodChannel

/**
 * En la APK de los participantes no se instala nada desde la app: hace falta
 * REQUEST_INSTALL_PACKAGES, que no está en la lista congelada
 * (`.github/workflows/permisos.yml`). Existe solo porque `MainActivity` (en
 * `src/main/`) registra el canal en los dos flavors; aquí no responde a nada,
 * y la app abre la APK en el navegador como siempre. La que instala está en
 * `src/dev/`.
 */
class InstaladorChannel(@Suppress("UNUSED_PARAMETER") actividad: Activity, messenger: BinaryMessenger) {

    init {
        MethodChannel(messenger, NOMBRE).setMethodCallHandler { _, resultado -> resultado.notImplemented() }
    }

    companion object {
        const val NOMBRE = "pe.uni.contextapp/instalador"
    }
}
