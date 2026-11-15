package pe.uni.contextapp.canal

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.core.content.FileProvider
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodChannel
import java.io.File

/**
 * Solo en el flavor dev: instala dentro de la app la APK que descargó Dart
 * (`lib/datos/nativo/instalador.dart`). En `src/recoleccion/` hay una versión
 * que no instala nada, y ahí la app sigue abriendo el navegador.
 *
 * Necesita REQUEST_INSTALL_PACKAGES, que se declara solo en el manifiesto de
 * dev: la lista de permisos de la APK de los participantes no cambia
 * (`.github/workflows/permisos.yml`). Por eso no se usa el plugin `ota_update`,
 * que declara ese y otros cuatro permisos en su propio manifiesto y los habría
 * fusionado también en la APK de recolección.
 *
 * Entrega la APK al instalador del sistema con un `content://` del
 * FileProvider (el mismo camino que `ota_update`), que funciona también en
 * Xiaomi, donde el instalador por sesiones de PackageInstaller puede fallar.
 */
class InstaladorChannel(private val actividad: Activity, messenger: BinaryMessenger) {

    init {
        MethodChannel(messenger, NOMBRE).setMethodCallHandler { llamada, resultado ->
            when (llamada.method) {
                "ruta" -> resultado.success(archivoDescarga().absolutePath)
                "instalar" -> resultado.success(instalar())
                else -> resultado.notImplemented()
            }
        }
    }

    /** Siempre el mismo archivo, en la caché: cada descarga pisa la anterior. */
    private fun archivoDescarga(): File =
        File(File(actividad.cacheDir, CARPETA).apply { mkdirs() }, ARCHIVO)

    private fun instalar(): String {
        val apk = archivoDescarga()
        val pm = actividad.packageManager
        val decision = decidirInstalacion(
            existe = apk.isFile,
            tamano = apk.length(),
            paqueteDelArchivo = if (apk.isFile) pm.getPackageArchiveInfo(apk.absolutePath, 0)?.packageName else null,
            paquetePropio = actividad.packageName,
            puedeInstalar = pm.canRequestPackageInstalls(),
        )
        return when (decision) {
            DecisionInstalacion.SIN_PERMISO -> {
                // Android lleva a «Instalar apps desconocidas» de esta app; al
                // volver, la persona toca Reintentar en el diálogo.
                actividad.startActivity(
                    Intent(
                        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:${actividad.packageName}"),
                    )
                )
                respuestaParaDart(decision, abrioInstalador = false)
            }
            DecisionInstalacion.INSTALAR -> {
                val abrio = try {
                    val uri = FileProvider.getUriForFile(actividad, "${actividad.packageName}.instalador", apk)
                    actividad.startActivity(
                        Intent(Intent.ACTION_VIEW)
                            .setDataAndType(uri, "application/vnd.android.package-archive")
                            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
                    )
                    true
                } catch (e: Exception) {
                    false
                }
                respuestaParaDart(decision, abrio)
            }
            else -> respuestaParaDart(decision, abrioInstalador = false)
        }
    }

    companion object {
        const val NOMBRE = "pe.uni.contextapp/instalador"
        private const val CARPETA = "actualizacion"
        private const val ARCHIVO = "contextapp.apk"
    }
}

/** Qué hacer con la APK descargada. */
enum class DecisionInstalacion { ERROR, OTRA_APP, SIN_PERMISO, INSTALAR }

/**
 * Lo que recibe Dart (`lib/datos/nativo/instalador.dart`): `abierto` si se
 * abrió el instalador del sistema, `sin_permiso` si hay que dar «Instalar
 * apps desconocidas», y cualquier otra cosa es un error.
 */
fun respuestaParaDart(decision: DecisionInstalacion, abrioInstalador: Boolean): String = when (decision) {
    DecisionInstalacion.INSTALAR -> if (abrioInstalador) "abierto" else "error"
    DecisionInstalacion.SIN_PERMISO -> "sin_permiso"
    DecisionInstalacion.OTRA_APP -> "otra_app"
    DecisionInstalacion.ERROR -> "error"
}

/**
 * La decisión, sin Android de por medio para poder probarla en la JVM
 * (`src/testDev/.../DecisionInstalacionTest.kt`). En este orden: sin archivo
 * no hay nada que instalar; una APK de otra app no se instala nunca (Android
 * además exige la misma firma para actualizar esta); y sin «Instalar apps
 * desconocidas» primero hay que pedirlo.
 */
fun decidirInstalacion(
    existe: Boolean,
    tamano: Long,
    paqueteDelArchivo: String?,
    paquetePropio: String,
    puedeInstalar: Boolean,
): DecisionInstalacion = when {
    !existe || tamano <= 0L -> DecisionInstalacion.ERROR
    paqueteDelArchivo != paquetePropio -> DecisionInstalacion.OTRA_APP
    !puedeInstalar -> DecisionInstalacion.SIN_PERMISO
    else -> DecisionInstalacion.INSTALAR
}
