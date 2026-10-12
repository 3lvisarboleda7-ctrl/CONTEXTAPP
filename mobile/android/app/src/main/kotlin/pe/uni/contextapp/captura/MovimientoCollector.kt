package pe.uni.contextapp.captura

import android.Manifest
import android.annotation.SuppressLint
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.util.Log
import com.google.android.gms.location.ActivityRecognition
import com.google.android.gms.location.ActivityTransition
import com.google.android.gms.location.ActivityTransitionRequest
import com.google.android.gms.location.DetectedActivity
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.receptores.TransicionReceiver

/**
 * CONTEXTO (PLAN §7.1): quieto, a pie o en vehículo, con la Activity Transition
 * API. Android avisa solo cuando cambia, así que no gasta batería entre cambios.
 * Cada aviso llega a [TransicionReceiver].
 *
 * El registro no sobrevive a un reinicio ni a una actualización de la app: lo
 * renuevan el worker y `ArranqueReceiver` con [registrar], que es idempotente.
 */
class MovimientoCollector(private val context: Context) {

    fun tienePermiso(): Boolean =
        context.checkSelfPermission(Manifest.permission.ACTIVITY_RECOGNITION) ==
            PackageManager.PERMISSION_GRANTED

    /** Se registra si hay consentimiento y permiso; si no, se da de baja. */
    @SuppressLint("MissingPermission") // comprobado arriba
    fun registrar() {
        if (!BufferNativo.obtener(context).tipoActivo(TIPO) || !tienePermiso()) {
            cancelar()
            return
        }
        val transiciones = ACTIVIDADES.flatMap { actividad ->
            listOf(
                ActivityTransition.ACTIVITY_TRANSITION_ENTER,
                ActivityTransition.ACTIVITY_TRANSITION_EXIT,
            ).map { tipo ->
                ActivityTransition.Builder()
                    .setActivityType(actividad)
                    .setActivityTransition(tipo)
                    .build()
            }
        }
        ActivityRecognition.getClient(context)
            .requestActivityTransitionUpdates(ActivityTransitionRequest(transiciones), intencion())
            .addOnFailureListener { Log.w(ETIQUETA, "No se pudo registrar el movimiento", it) }
    }

    @SuppressLint("MissingPermission")
    fun cancelar() {
        if (!tienePermiso()) return
        ActivityRecognition.getClient(context).removeActivityTransitionUpdates(intencion())
    }

    // Mutable: Google Play Services escribe el resultado dentro del Intent.
    private fun intencion(): PendingIntent = PendingIntent.getBroadcast(
        context,
        0,
        Intent(context, TransicionReceiver::class.java).setAction(TransicionReceiver.ACCION),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE,
    )

    companion object {
        const val TIPO = "movimiento"
        private const val ETIQUETA = "ContextApp.Movimiento"

        private val ACTIVIDADES = listOf(
            DetectedActivity.STILL,
            DetectedActivity.WALKING,
            DetectedActivity.RUNNING,
            DetectedActivity.ON_BICYCLE,
            DetectedActivity.IN_VEHICLE,
        )

        /**
         * Los valores del modelo, no los de Android
         * (`contracts/eventos/movimiento.cambiado.v1.json`).
         */
        fun actividad(tipoAndroid: Int): String = when (tipoAndroid) {
            DetectedActivity.STILL -> "quieto"
            DetectedActivity.WALKING, DetectedActivity.RUNNING, DetectedActivity.ON_FOOT -> "a_pie"
            DetectedActivity.ON_BICYCLE, DetectedActivity.IN_VEHICLE -> "en_vehiculo"
            else -> "desconocida"
        }

        fun transicion(tipoAndroid: Int): String =
            if (tipoAndroid == ActivityTransition.ACTIVITY_TRANSITION_ENTER) "entro" else "salio"
    }
}
