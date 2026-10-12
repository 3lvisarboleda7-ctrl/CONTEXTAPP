package pe.uni.contextapp.trabajo

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.Log
import io.flutter.FlutterInjector
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.embedding.engine.dart.DartExecutor
import io.flutter.plugin.common.MethodChannel
import pe.uni.contextapp.canal.CapturaChannel
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * Ejecuta `sincronizarEnSegundoPlano()` (lib/servicios/segundo_plano.dart) en
 * un motor de Flutter sin pantalla. El envío vive en Dart porque ahí están la
 * sesión de Supabase, el catálogo y el outbox; duplicarlo en Kotlin
 * significaría mantener dos veces las reglas de qué sale del celular.
 *
 * Bloquea el hilo del worker hasta que Dart avisa que terminó o hasta
 * [limiteS]. El motor se crea y se destruye en el hilo principal, como exige
 * Flutter.
 */
class SincronizacionDart(private val context: Context) {

    fun ejecutar(limiteS: Long = 90): Boolean {
        val listo = CountDownLatch(1)
        val principal = Handler(Looper.getMainLooper())
        var motor: FlutterEngine? = null

        principal.post {
            try {
                val cargador = FlutterInjector.instance().flutterLoader()
                cargador.startInitialization(context)
                cargador.ensureInitializationComplete(context, null)

                // Registra solos los plugins de pub (Supabase, drift, etc.).
                val m = FlutterEngine(context)
                motor = m
                val mensajero = m.dartExecutor.binaryMessenger
                CapturaChannel(context, mensajero)
                MethodChannel(mensajero, CANAL).setMethodCallHandler { llamada, resultado ->
                    if (llamada.method == "terminado") {
                        val detalle = llamada.argument<String>("detalle").orEmpty()
                        Log.i(
                            ETIQUETA,
                            "Sincronización terminada: ${llamada.argument<Int>("enviados")} enviados" +
                                if (detalle.isEmpty()) "" else " ($detalle)",
                        )
                        resultado.success(null)
                        listo.countDown()
                    } else {
                        resultado.notImplemented()
                    }
                }
                m.dartExecutor.executeDartEntrypoint(
                    DartExecutor.DartEntrypoint(
                        cargador.findAppBundlePath(),
                        "package:contextapp/servicios/segundo_plano.dart",
                        "sincronizarEnSegundoPlano",
                    )
                )
            } catch (e: Exception) {
                Log.e(ETIQUETA, "No se pudo arrancar Dart en segundo plano", e)
                listo.countDown()
            }
        }

        val termino = listo.await(limiteS, TimeUnit.SECONDS)
        if (!termino) Log.w(ETIQUETA, "La sincronización pasó de ${limiteS}s; se corta")
        principal.post { motor?.destroy() }
        return termino
    }

    companion object {
        private const val ETIQUETA = "ContextApp.Sincronizacion"
        const val CANAL = "pe.uni.contextapp/segundo_plano"
    }
}
