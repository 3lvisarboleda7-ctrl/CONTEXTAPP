package pe.uni.contextapp.canal

import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.captura.UsoAppsCollector
import pe.uni.contextapp.trabajo.CapturaPeriodicaWorker
import java.util.concurrent.Executors

/**
 * Lo que Dart puede pedirle a la captura nativa. El otro lado es
 * `lib/datos/nativo/captura_nativa.dart`; los nombres de los métodos tienen que
 * coincidir en los dos archivos.
 *
 * SQLite y `queryEvents` no corren en el hilo principal: cada llamada va a un
 * hilo aparte y responde en el principal, como exige Flutter.
 */
class CapturaChannel(private val context: Context, messenger: BinaryMessenger) {

    private val canal = MethodChannel(messenger, NOMBRE)
    private val buffer = BufferNativo.obtener(context)
    private val colector = UsoAppsCollector(context)

    init {
        canal.setMethodCallHandler(::atender)
    }

    private fun atender(llamada: MethodCall, resultado: MethodChannel.Result) {
        if (llamada.method == "abrirAjustesUso") {
            context.startActivity(
                Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            )
            resultado.success(null)
            return
        }
        hilo.execute {
            try {
                val valor: Any? = when (llamada.method) {
                    "tienePermisoUso" -> colector.tienePermiso()
                    // Para participantes.modelo_celular y version_android: el
                    // fabricante y el modelo, nunca un identificador del aparato.
                    "infoCelular" -> mapOf(
                        "modelo" to "${Build.MANUFACTURER} ${Build.MODEL}",
                        "versionAndroid" to Build.VERSION.SDK_INT,
                        "flavor" to if (context.packageName.endsWith(".dev")) "dev" else "recoleccion",
                    )
                    "activar" -> {
                        colector.activar()
                        CapturaPeriodicaWorker.programar(context)
                        null
                    }
                    "pausar" -> {
                        CapturaPeriodicaWorker.cancelar(context)
                        colector.detener()
                        null
                    }
                    "capturarAhora" -> colector.capturar()
                    "estado" -> mapOf(
                        "activa" to buffer.capturaActiva,
                        "pendientes" to buffer.contarPendientes(),
                        "consultadoHastaMs" to buffer.consultadoHastaMs,
                    )
                    "leerPendientes" -> buffer.pendientes(llamada.argument<Int>("limite") ?: 200)
                    "confirmar" -> {
                        buffer.confirmar(llamada.argument<Number>("hastaId")!!.toLong())
                        null
                    }
                    "vaciar" -> {
                        CapturaPeriodicaWorker.cancelar(context)
                        buffer.vaciar()
                        null
                    }
                    else -> {
                        principal.post { resultado.notImplemented() }
                        return@execute
                    }
                }
                principal.post { resultado.success(valor) }
            } catch (e: Exception) {
                principal.post { resultado.error("captura", e.message, null) }
            }
        }
    }

    companion object {
        const val NOMBRE = "pe.uni.contextapp/captura"
        private val hilo = Executors.newSingleThreadExecutor()
        private val principal = Handler(Looper.getMainLooper())
    }
}
