package pe.uni.contextapp.captura

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.util.Log
import com.google.android.gms.common.ConnectionResult
import com.google.android.gms.common.GoogleApiAvailability
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import com.google.android.gms.tasks.Tasks
import org.json.JSONObject
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.buffer.RegistroGuardado
import java.util.concurrent.TimeUnit
import kotlin.math.round

/**
 * CONTEXTO (PLAN §7.1): una muestra de ubicación cada 15 min (desde el worker)
 * y al cambiar de actividad (desde [TransicionReceiver]).
 *
 * Precisión equilibrada, no GPS: alcanza para las paradas de ~65 m (PLAN §9.2)
 * y gasta mucho menos batería (PLAN §11.1). Sin Google Play Services (Huawei
 * recientes) usa la última posición de `LocationManager` (PLAN §16).
 */
class UbicacionCollector(private val context: Context) {

    private val buffer = BufferNativo.obtener(context)

    fun tienePermiso(): Boolean = concedido(Manifest.permission.ACCESS_FINE_LOCATION)

    /** "Permitir todo el tiempo": sin esto no hay muestras con la pantalla apagada. */
    fun tienePermisoSiempre(): Boolean =
        tienePermiso() && concedido(Manifest.permission.ACCESS_BACKGROUND_LOCATION)

    /**
     * Toma una muestra y la deja en el buffer. Bloquea hasta [limiteS]: se
     * llama desde el hilo del worker o de un receptor, nunca desde el principal.
     */
    fun muestrear(limiteS: Long = 20): Boolean {
        if (!buffer.tipoActivo(TIPO) || !tienePermiso()) return false
        val resultado = try {
            obtener(limiteS)
        } catch (e: SecurityException) {
            // Revocó el permiso en Ajustes: el semáforo de la app lo muestra.
            Log.w(ETIQUETA, "Sin permiso de ubicación", e)
            return false
        } catch (e: Exception) {
            Log.w(ETIQUETA, "No se pudo obtener la ubicación", e)
            return false
        }
        val (ubicacion, fuente) = resultado ?: return false

        // Fused Location devuelve la misma lectura en caché si se le pide dos veces
        // seguidas (el worker y una transición de movimiento): se guarda una sola.
        return buffer.agregarSiPosterior(
            RegistroGuardado(
                "ubicacion.muestreada",
                ubicacion.time,
                JSONObject()
                    // 4 decimales (~11 m) ya en el celular: el servidor igual
                    // redondea, pero lo que no hace falta no sale (ADR 0004).
                    .put("latitud", cuatroDecimales(ubicacion.latitude))
                    .put("longitud", cuatroDecimales(ubicacion.longitude))
                    .apply {
                        if (ubicacion.hasAccuracy()) put("precisionM", round(ubicacion.accuracy * 10.0) / 10)
                    }
                    .put("fuente", fuente),
            ),
            CLAVE_ULTIMA,
        )
    }

    @SuppressLint("MissingPermission") // comprobado en muestrear()
    private fun obtener(limiteS: Long): Pair<Location, String>? {
        val conPlayServices = GoogleApiAvailability.getInstance()
            .isGooglePlayServicesAvailable(context) == ConnectionResult.SUCCESS
        if (conPlayServices) {
            val cancelar = CancellationTokenSource()
            val tarea = LocationServices.getFusedLocationProviderClient(context)
                .getCurrentLocation(Priority.PRIORITY_BALANCED_POWER_ACCURACY, cancelar.token)
            return try {
                Tasks.await(tarea, limiteS, TimeUnit.SECONDS)?.let { it to "fused" }
            } finally {
                cancelar.cancel()
            }
        }
        val gestor = context.getSystemService(LocationManager::class.java)
        return listOf(LocationManager.NETWORK_PROVIDER to "red", LocationManager.GPS_PROVIDER to "gps")
            .mapNotNull { (proveedor, fuente) -> gestor.getLastKnownLocation(proveedor)?.let { it to fuente } }
            .maxByOrNull { it.first.time }
    }

    private fun concedido(permiso: String) =
        context.checkSelfPermission(permiso) == PackageManager.PERMISSION_GRANTED

    companion object {
        const val TIPO = "ubicacion"
        private const val CLAVE_ULTIMA = "ultima_ubicacion_ms"
        private const val ETIQUETA = "ContextApp.Ubicacion"

        fun cuatroDecimales(grados: Double): Double = round(grados * 10_000) / 10_000
    }
}
