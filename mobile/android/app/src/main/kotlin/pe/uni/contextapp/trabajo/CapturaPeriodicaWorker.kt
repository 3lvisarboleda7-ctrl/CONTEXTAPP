package pe.uni.contextapp.trabajo

import android.content.Context
import android.util.Log
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.captura.EstadoCelularCollector
import pe.uni.contextapp.captura.MovimientoCollector
import pe.uni.contextapp.captura.UbicacionCollector
import pe.uni.contextapp.captura.UsoAppsCollector
import java.util.concurrent.TimeUnit

/**
 * Cada 15 min, el mínimo que permite Android (PLAN §11.1): sin servicio en
 * primer plano ni notificación permanente. Android puede atrasarlo en Doze; no
 * se pierde nada, porque el siguiente lote consulta desde donde quedó este.
 *
 * Primero captura (Kotlin) y después envía (Dart, [SincronizacionDart]). Si el
 * envío falla, lo capturado queda en el buffer para el próximo intento.
 */
class CapturaPeriodicaWorker(context: Context, params: WorkerParameters) : Worker(context, params) {

    override fun doWork(): Result = try {
        UsoAppsCollector(applicationContext).capturar()
        UbicacionCollector(applicationContext).muestrear()
        EstadoCelularCollector(applicationContext).muestrear()
        // El registro de movimiento no sobrevive a reinicios ni actualizaciones.
        MovimientoCollector(applicationContext).registrar()
        SincronizacionDart(applicationContext).ejecutar()
        Result.success()
    } catch (e: Exception) {
        Log.e("ContextApp.Captura", "Falló un lote de captura", e)
        Result.retry()
    }

    companion object {
        private const val NOMBRE = "captura-periodica"

        /**
         * Programa el worker si la captura está activa. `KEEP`: si ya estaba
         * programado no lo reinicia, así que llamarlo de más no atrasa nada.
         */
        fun programar(context: Context) {
            if (!BufferNativo.obtener(context).capturaActiva) return
            val pedido = PeriodicWorkRequestBuilder<CapturaPeriodicaWorker>(15, TimeUnit.MINUTES).build()
            WorkManager.getInstance(context)
                .enqueueUniquePeriodicWork(NOMBRE, ExistingPeriodicWorkPolicy.KEEP, pedido)
        }

        fun cancelar(context: Context) {
            WorkManager.getInstance(context).cancelUniqueWork(NOMBRE)
        }
    }
}
