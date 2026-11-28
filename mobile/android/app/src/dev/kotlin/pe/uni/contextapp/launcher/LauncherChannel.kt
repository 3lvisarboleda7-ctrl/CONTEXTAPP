package pe.uni.contextapp.launcher

import android.app.Activity
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.util.Log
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

/** Una orden que abre una app; [paquete] es nulo si Dart no mandó cuál («abrir» sin argumento). */
internal data class Apertura(val paquete: String?)

/**
 * El paquete que abre cada orden de Dart: el que se tocó o, con
 * `abrirContextApp`, la app misma, que no está en el cajón porque muestra las
 * críticas (se abre desde Ajustes, con el PIN). Nulo si la orden no abre nada:
 * `atender` pregunta aquí primero, así que una orden de abrir no puede quedar sin atender.
 */
internal fun paqueteParaAbrir(metodo: String, argumento: String?, propio: String): Apertura? =
    when (metodo) {
        "abrir" -> Apertura(argumento)
        "abrirContextApp" -> Apertura(propio)
        else -> null
    }

/**
 * Abre [intent] si lo hay y da la respuesta para Dart: falso si no, por ejemplo
 * si la app se desinstaló entre que se listó y se tocó.
 */
internal fun <T : Any> abrirSiHay(intent: T?, iniciar: (T) -> Unit): Boolean {
    if (intent == null) return false
    iniciar(intent)
    return true
}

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
    private val motor = MotorLauncher(activity.applicationContext)
    private val hiloMotor = Executors.newSingleThreadExecutor()
    private val principal = Handler(Looper.getMainLooper())

    init {
        canal.setMethodCallHandler(::atender)
    }

    private fun atender(llamada: MethodCall, resultado: MethodChannel.Result) {
        val apertura = paqueteParaAbrir(
            llamada.method, llamada.argument<String>("paquete"), activity.packageName,
        )
        if (apertura != null) {
            val paquete = apertura.paquete
            if (paquete == null) {
                return resultado.error("sin_paquete", "Falta el paquete que se quiere abrir.", null)
            }
            val intent = activity.packageManager.getLaunchIntentForPackage(paquete)
            resultado.success(abrirSiHay(intent) {
                activity.startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            })
            return
        }
        when (llamada.method) {
            // La salida de emergencia: volver a la pantalla de inicio de siempre.
            "elegirInicio" -> {
                activity.startActivity(Intent(Settings.ACTION_HOME_SETTINGS))
                resultado.success(null)
            }
            // En el hilo del motor: una apertura posterior lo espera.
            "cargarModelo" -> hiloMotor.execute {
                MotorLauncher.atenderCarga(
                    cargar = { motor.cargar(llamada.arguments as Map<*, *>?) },
                    exito = { principal.post { resultado.success(null) } },
                    error = {
                        Log.e(MotorLauncher.ETIQUETA, "No se pudo cargar el modelo del dueño ($it)")
                        principal.post { resultado.error("modelo", it, null) }
                    },
                )
            }
            // Captura al día y modelo: fuera del hilo principal.
            "evaluar" -> {
                val args = llamada.arguments as Map<*, *>
                // Su propio hilo: no espera detrás de los íconos de «apps».
                hiloMotor.execute {
                    val respuesta = MotorLauncher.atender(
                        args, { Log.e(MotorLauncher.ETIQUETA, "No se pudo evaluar la apertura", it) }, motor::evaluar,
                    )
                    principal.post { resultado.success(respuesta) }
                }
            }
            // Dibujar cien íconos tarda: fuera del hilo principal.
            "apps" -> hilo.execute {
                try {
                    val pm = activity.packageManager
                    val lanzables = AppsLanzables.listar(activity)
                    cacheIconos.conservarSolo(lanzables.map { it.getValue("paquete") }.toSet())
                    val apps = lanzables.map {
                        val paquete = it.getValue("paquete")
                        it + mapOf(
                            "icono" to iconoDelPaquete(pm, paquete),
                            "categoriaAndroid" to categoriaAndroid(paquete),
                        )
                    }
                    principal.post { resultado.success(apps) }
                } catch (e: Exception) {
                    principal.post { resultado.error("launcher", e.message, null) }
                }
            }
            else -> resultado.notImplemented()
        }
    }

    /** `ApplicationInfo.category`, como en la captura: Dart la traduce con la misma tabla. */
    @Suppress("DEPRECATION")
    private fun categoriaAndroid(paquete: String): Int = try {
        activity.packageManager.getApplicationInfo(paquete, 0).category
    } catch (_: PackageManager.NameNotFoundException) {
        ApplicationInfo.CATEGORY_UNDEFINED
    }

    @Suppress("DEPRECATION")
    private fun iconoDelPaquete(pm: PackageManager, paquete: String): ByteArray {
        val version = try {
            pm.getPackageInfo(paquete, 0).lastUpdateTime
        } catch (_: Exception) {
            return icono(pm.getApplicationIcon(paquete))
        }
        return cacheIconos.obtener(paquete, version) { icono(pm.getApplicationIcon(paquete)) }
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
        private val cacheIconos = CacheIconos<ByteArray>()
        const val NOMBRE = "pe.uni.contextapp/launcher"
        private const val LADO_ICONO = 144
    }
}
