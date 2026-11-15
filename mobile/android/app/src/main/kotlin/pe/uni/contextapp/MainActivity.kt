package pe.uni.contextapp

import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import pe.uni.contextapp.canal.CapturaChannel
import pe.uni.contextapp.canal.InstaladorChannel
import pe.uni.contextapp.canal.PermisosChannel

class MainActivity : FlutterActivity() {
    private var permisos: PermisosChannel? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        CapturaChannel(applicationContext, flutterEngine.dartExecutor.binaryMessenger)
        permisos = PermisosChannel(this, flutterEngine.dartExecutor.binaryMessenger)
        // Una clase por flavor: la de src/dev instala; la de src/recoleccion
        // no hace nada (ahí «Actualizar» abre el navegador).
        InstaladorChannel(this, flutterEngine.dartExecutor.binaryMessenger)
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray,
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        permisos?.alResponder(requestCode, permissions, grantResults)
    }
}
