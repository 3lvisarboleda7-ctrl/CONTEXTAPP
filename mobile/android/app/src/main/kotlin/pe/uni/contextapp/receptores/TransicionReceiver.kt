package pe.uni.contextapp.receptores

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.SystemClock
import com.google.android.gms.location.ActivityTransition
import com.google.android.gms.location.ActivityTransitionResult
import org.json.JSONObject
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.buffer.RegistroGuardado
import pe.uni.contextapp.captura.MovimientoCollector
import pe.uni.contextapp.captura.UbicacionCollector

/**
 * Recibe las transiciones de actividad que registra [MovimientoCollector]. Cada
 * una queda en el buffer como `movimiento.cambiado`, y al entrar en una
 * actividad nueva se toma además una muestra de ubicación (PLAN §7.1: "al
 * cambiar de actividad").
 */
class TransicionReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != ACCION || !ActivityTransitionResult.hasResult(intent)) return
        val resultado = ActivityTransitionResult.extractResult(intent) ?: return
        val buffer = BufferNativo.obtener(context)
        if (!buffer.tipoActivo(MovimientoCollector.TIPO)) return

        // Los eventos traen el reloj monotónico; se pasan a hora de pared.
        val desfase = System.currentTimeMillis() - SystemClock.elapsedRealtime()
        var entroEnAlgo = false
        for (e in resultado.transitionEvents) {
            val actividad = MovimientoCollector.actividad(e.activityType)
            val transicion = MovimientoCollector.transicion(e.transitionType)
            // Al registrarse (el worker lo renueva cada 15 min) Google Play
            // Services vuelve a avisar la actividad actual. Las transiciones
            // reales alternan, así que dos iguales seguidas son ese aviso repetido.
            val nueva = buffer.agregarSiCambio(
                RegistroGuardado(
                    "movimiento.cambiado",
                    desfase + e.elapsedRealTimeNanos / 1_000_000,
                    JSONObject().put("actividad", actividad).put("transicion", transicion),
                ),
                CLAVE_ULTIMA,
                "$actividad|$transicion",
            )
            if (nueva && e.transitionType == ActivityTransition.ACTIVITY_TRANSITION_ENTER) entroEnAlgo = true
        }

        if (entroEnAlgo) {
            // Un receptor tiene ~10 s: la muestra se toma fuera del hilo principal.
            val pendiente = goAsync()
            Thread {
                try {
                    UbicacionCollector(context.applicationContext).muestrear(limiteS = 8)
                } finally {
                    pendiente.finish()
                }
            }.start()
        }
    }

    companion object {
        const val ACCION = "pe.uni.contextapp.TRANSICION_ACTIVIDAD"
        private const val CLAVE_ULTIMA = "ultima_transicion"
    }
}
