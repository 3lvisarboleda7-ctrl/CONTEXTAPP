package pe.uni.contextapp.canal

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.PowerManager
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.captura.MovimientoCollector
import pe.uni.contextapp.captura.UbicacionCollector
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
    private val ubicacion = UbicacionCollector(context)
    private val movimiento = MovimientoCollector(context)

    init {
        canal.setMethodCallHandler(::atender)
    }

    private fun atender(llamada: MethodCall, resultado: MethodChannel.Result) {
        if (llamada.method == "abrirEnlace") {
            // El navegador descarga la APK y ofrece instalarla: así no hace
            // falta REQUEST_INSTALL_PACKAGES, que no está en la lista congelada.
            val url = Uri.parse(llamada.argument<String>("url"))
            context.startActivity(Intent(Intent.ACTION_VIEW, url).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            resultado.success(null)
            return
        }
        if (llamada.method == "abrirAjustesUso" || llamada.method == "abrirAjustes") {
            val destino = if (llamada.method == "abrirAjustesUso") "uso" else llamada.argument<String>("destino")
            context.startActivity(intentAjustes(destino).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            resultado.success(null)
            return
        }
        hilo.execute {
            try {
                val valor: Any? = when (llamada.method) {
                    "tienePermisoUso" -> colector.tienePermiso()
                    // Lo que la pantalla de estado revisa (PLAN §11.3, pasos 3, 5 y 6).
                    "estadoSistema" -> mapOf(
                        "permisoUso" to colector.tienePermiso(),
                        "sinOptimizacionBateria" to context.getSystemService(PowerManager::class.java)
                            .isIgnoringBatteryOptimizations(context.packageName),
                        // "Pausar actividad si no se usa" existe desde Android 11.
                        "exentaDePausa" to if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                            context.packageManager.isAutoRevokeWhitelisted
                        } else {
                            null
                        },
                        "permisoUbicacion" to ubicacion.tienePermiso(),
                        "ubicacionSiempre" to ubicacion.tienePermisoSiempre(),
                        "permisoActividad" to movimiento.tienePermiso(),
                        "ubicacionActiva" to buffer.tipoActivo(UbicacionCollector.TIPO),
                        "movimientoActivo" to buffer.tipoActivo(MovimientoCollector.TIPO),
                    )
                    // Qué tipos de dato aceptó el participante: sin consentimiento
                    // no se captura nada de ese tipo.
                    "configurarTipos" -> {
                        buffer.configurarTipos(
                            mapOf(
                                UbicacionCollector.TIPO to (llamada.argument<Boolean>("ubicacion") ?: false),
                                MovimientoCollector.TIPO to (llamada.argument<Boolean>("movimiento") ?: false),
                            )
                        )
                        movimiento.registrar()
                        null
                    }
                    "muestrearUbicacion" -> ubicacion.muestrear()
                    "appsLanzables" -> AppsLanzables.listar(context)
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
                        movimiento.registrar()
                        null
                    }
                    "pausar" -> {
                        CapturaPeriodicaWorker.cancelar(context)
                        colector.detener()
                        movimiento.cancelar()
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
                        movimiento.cancelar()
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

    /**
     * Las pantallas de Ajustes que el participante tiene que tocar. La de batería
     * es la lista general: pedir la exención directamente exige el permiso
     * REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, que no está en la lista congelada.
     */
    private fun intentAjustes(destino: String?): Intent {
        val paquete = Uri.parse("package:${context.packageName}")
        return when (destino) {
            "uso" -> Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)
            "bateria" -> Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)
            "pausa" -> if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                Intent(Intent.ACTION_AUTO_REVOKE_PERMISSIONS, paquete)
            } else {
                Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, paquete)
            }
            else -> Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, paquete)
        }
    }

    companion object {
        const val NOMBRE = "pe.uni.contextapp/captura"
        private val hilo = Executors.newSingleThreadExecutor()
        private val principal = Handler(Looper.getMainLooper())
    }
}
