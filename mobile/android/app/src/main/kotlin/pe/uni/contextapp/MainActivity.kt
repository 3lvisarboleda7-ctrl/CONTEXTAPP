package pe.uni.contextapp

import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import pe.uni.contextapp.canal.CapturaChannel

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        CapturaChannel(applicationContext, flutterEngine.dartExecutor.binaryMessenger)
    }
}
