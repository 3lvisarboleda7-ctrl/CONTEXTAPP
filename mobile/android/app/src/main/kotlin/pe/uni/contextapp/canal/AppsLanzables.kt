package pe.uni.contextapp.canal

import android.content.Context
import android.content.Intent

/**
 * Las apps que aparecen en el cajón del celular, para que el participante
 * marque cuáles son críticas para él (issue #41). Se leen con el `<queries>`
 * de MAIN/LAUNCHER del manifiesto, sin QUERY_ALL_PACKAGES (PLAN §11.2).
 *
 * La lista y los nombres se quedan en el celular: solo se muestran en pantalla.
 */
object AppsLanzables {

    @Suppress("DEPRECATION") // La variante con ResolveInfoFlags es de Android 13.
    fun listar(context: Context): List<Map<String, String>> {
        val pm = context.packageManager
        val lanzables = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        return pm.queryIntentActivities(lanzables, 0)
            .map { it.activityInfo.applicationInfo }
            .filter { it.packageName != context.packageName }
            .distinctBy { it.packageName }
            .map { mapOf("paquete" to it.packageName, "nombre" to pm.getApplicationLabel(it).toString()) }
            .sortedBy { it.getValue("nombre").lowercase() }
    }
}
