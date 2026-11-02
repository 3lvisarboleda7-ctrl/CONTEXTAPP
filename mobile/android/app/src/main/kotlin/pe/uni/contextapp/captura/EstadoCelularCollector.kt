package pe.uni.contextapp.captura

import android.annotation.SuppressLint
import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.BatteryManager
import android.os.PowerManager
import android.util.Log
import org.json.JSONObject
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.buffer.RegistroGuardado

/**
 * El «Estado del celular» que promete el consentimiento (PLAN §7.1): nivel de
 * batería, si está cargando, el ahorro de energía y el tipo de conexión, una
 * vez por lote del worker (cada 15 min). Sirve para medir cuánta batería gasta
 * la app (PLAN §11.1) y para explicar un hueco en la captura. No es variable
 * del modelo.
 *
 * Sin permisos nuevos (el manifiesto está congelado, PLAN §11.2): la batería
 * se lee sin permiso, y el tipo de red con ACCESS_NETWORK_STATE, un permiso
 * normal que el manifiesto fusionado ya trae por WorkManager. Nunca el nombre
 * de la red ni del operador.
 *
 * Va con el consentimiento de uso de apps: corre solo mientras la captura está
 * activa, que es lo que ese consentimiento enciende.
 */
class EstadoCelularCollector(private val context: Context) {

    private val buffer = BufferNativo.obtener(context)

    fun muestrear(ahoraMs: Long = System.currentTimeMillis()): Boolean {
        if (!buffer.capturaActiva) return false
        val datos = try {
            leer()
        } catch (e: Exception) {
            Log.w(ETIQUETA, "No se pudo leer el estado del celular", e)
            return false
        }
        buffer.agregar(RegistroGuardado(TIPO, ahoraMs, datos))
        return true
    }

    private fun leer(): JSONObject {
        val bateria = context.getSystemService(BatteryManager::class.java)
        val energia = context.getSystemService(PowerManager::class.java)
        return JSONObject()
            .put("bateriaPct", bateria.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY).coerceIn(0, 100))
            .put("cargando", bateria.isCharging)
            .put("ahorroEnergia", energia?.isPowerSaveMode ?: false)
            .put("red", tipoDeRed())
    }

    @SuppressLint("MissingPermission") // ACCESS_NETWORK_STATE llega por WorkManager
    private fun tipoDeRed(): String {
        val conectividad = context.getSystemService(ConnectivityManager::class.java) ?: return "ninguna"
        val capacidades = try {
            conectividad.getNetworkCapabilities(conectividad.activeNetwork)
        } catch (e: SecurityException) {
            Log.w(ETIQUETA, "Sin acceso al estado de la red", e)
            return "otra"
        } ?: return "ninguna"
        return when {
            capacidades.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "wifi"
            capacidades.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "movil"
            else -> "otra"
        }
    }

    companion object {
        const val TIPO = "celular.muestreado"
        private const val ETIQUETA = "ContextApp.Celular"
    }
}
