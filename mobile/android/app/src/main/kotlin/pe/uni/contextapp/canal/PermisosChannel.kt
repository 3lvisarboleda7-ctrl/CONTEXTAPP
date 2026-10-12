package pe.uni.contextapp.canal

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodChannel

/**
 * Pide los permisos de ubicación y de actividad física. El otro lado es
 * `lib/datos/nativo/permisos_nativos.dart`.
 *
 * Solo pide los que ya están en el manifiesto (lista congelada, PLAN §11.2).
 * La ubicación "todo el tiempo" se pide aparte y después de la de primer plano,
 * como exige Android 11+: el sistema lleva al participante a Ajustes para que
 * elija "Permitir todo el tiempo".
 */
class PermisosChannel(private val actividad: Activity, messenger: BinaryMessenger) {

    private var pendiente: MethodChannel.Result? = null

    init {
        MethodChannel(messenger, NOMBRE).setMethodCallHandler { llamada, resultado ->
            when (llamada.method) {
                "pedir" -> pedir(llamada.argument<String>("permiso"), resultado)
                "abrirAjustesApp" -> {
                    actividad.startActivity(
                        Intent(
                            Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                            Uri.parse("package:${actividad.packageName}"),
                        )
                    )
                    resultado.success(null)
                }
                else -> resultado.notImplemented()
            }
        }
    }

    private fun pedir(permiso: String?, resultado: MethodChannel.Result) {
        val permisos = when (permiso) {
            "ubicacion" -> arrayOf(Manifest.permission.ACCESS_FINE_LOCATION)
            "ubicacionSiempre" -> arrayOf(Manifest.permission.ACCESS_BACKGROUND_LOCATION)
            "actividad" -> arrayOf(Manifest.permission.ACTIVITY_RECOGNITION)
            else -> {
                resultado.error("permiso", "Permiso desconocido: $permiso", null)
                return
            }
        }
        if (permisos.all(::concedido)) {
            resultado.success("concedido")
            return
        }
        // Una petición a la vez: si quedó otra colgada, se responde antes.
        pendiente?.success("denegado")
        pendiente = resultado
        actividad.requestPermissions(permisos, CODIGO)
    }

    /** Lo llama MainActivity con la respuesta de Android. */
    fun alResponder(codigo: Int, permisos: Array<out String>, resultados: IntArray) {
        if (codigo != CODIGO) return
        val resultado = pendiente ?: return
        pendiente = null
        val concedido = resultados.isNotEmpty() && resultados.all { it == PackageManager.PERMISSION_GRANTED }
        resultado.success(
            when {
                concedido -> "concedido"
                // Negado dos veces: Android ya no vuelve a mostrar el diálogo y
                // solo queda ir a Ajustes.
                permisos.none(actividad::shouldShowRequestPermissionRationale) -> "bloqueado"
                else -> "denegado"
            }
        )
    }

    private fun concedido(permiso: String) =
        actividad.checkSelfPermission(permiso) == PackageManager.PERMISSION_GRANTED

    companion object {
        const val NOMBRE = "pe.uni.contextapp/permisos"
        private const val CODIGO = 4701
    }
}
