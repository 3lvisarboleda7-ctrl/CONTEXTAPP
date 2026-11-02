package pe.uni.contextapp.launcher

import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import pe.uni.contextapp.canal.AppsLanzables
import java.io.ByteArrayOutputStream
import java.util.concurrent.Executors

/**
 * Lo que la pantalla del launcher le pide a Android. El otro lado es
 * `lib/datos/nativo/launcher_nativo.dart`; los nombres de los métodos tienen
 * que coincidir en los dos archivos.
 *
 * Las apps se listan con el mismo `<queries>` de MAIN/LAUNCHER que usa «Mis
 * apps críticas» (`AppsLanzables`), sin QUERY_ALL_PACKAGES. Nada de esto sale
 * del celular: los íconos y los nombres solo se dibujan en pantalla.
 */
class LauncherChannel(private val activity: Activity, messenger: BinaryMessenger) {

    private val canal = MethodChannel(messenger, NOMBRE)
    private val hilo = Executors.newSingleThreadExecutor()
    private val principal = Handler(Looper.getMainLooper())

    init {
        canal.setMethodCallHandler(::atender)
    }

    private fun atender(llamada: MethodCall, resultado: MethodChannel.Result) {
        when (llamada.method) {
            "abrir" -> {
                val paquete = llamada.argument<String>("paquete")!!
                val intent = activity.packageManager.getLaunchIntentForPackage(paquete)
                if (intent == null) {
                    // Se desinstaló entre que se listó y se tocó.
                    resultado.success(false)
                } else {
                    activity.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                    resultado.success(true)
                }
            }
            // La salida de emergencia: volver a la pantalla de inicio de siempre.
            "elegirInicio" -> {
                activity.startActivity(Intent(Settings.ACTION_HOME_SETTINGS))
                resultado.success(null)
            }
            "evaluar" -> resultado.success(
                PoliticaProteccion.evaluar(
                    llamada.argument<String>("paquete")!!,
                    llamada.argument<Boolean>("critica") ?: false,
                ).nombre
            )
            // Dibujar cien íconos tarda: fuera del hilo principal.
            "apps" -> hilo.execute {
                try {
                    val pm = activity.packageManager
                    val apps = AppsLanzables.listar(activity).map {
                        it + ("icono" to icono(pm.getApplicationIcon(it.getValue("paquete"))))
                    }
                    principal.post { resultado.success(apps) }
                } catch (e: Exception) {
                    principal.post { resultado.error("launcher", e.message, null) }
                }
            }
            else -> resultado.notImplemented()
        }
    }

    /** PNG de [LADO_ICONO] px: Flutter no sabe dibujar un Drawable. */
    private fun icono(dibujo: android.graphics.drawable.Drawable): ByteArray {
        val mapa = Bitmap.createBitmap(LADO_ICONO, LADO_ICONO, Bitmap.Config.ARGB_8888)
        dibujo.setBounds(0, 0, LADO_ICONO, LADO_ICONO)
        dibujo.draw(Canvas(mapa))
        return ByteArrayOutputStream().use {
            mapa.compress(Bitmap.CompressFormat.PNG, 100, it)
            it.toByteArray()
        }
    }

    companion object {
        const val NOMBRE = "pe.uni.contextapp/launcher"
        private const val LADO_ICONO = 144
    }
}
