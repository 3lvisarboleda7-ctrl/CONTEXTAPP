package pe.uni.contextapp.receptores

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import pe.uni.contextapp.captura.MovimientoCollector
import pe.uni.contextapp.trabajo.CapturaPeriodicaWorker

/**
 * Reprograma la captura al reiniciar el celular y al instalar una versión nueva
 * de la app. WorkManager ya lo intenta por su cuenta, pero algunos fabricantes
 * (Xiaomi, Huawei) bloquean su receptor; con este hay una segunda oportunidad.
 * `programar` no hace nada si la captura está pausada o ya programada.
 */
class ArranqueReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.action) {
            Intent.ACTION_BOOT_COMPLETED, Intent.ACTION_MY_PACKAGE_REPLACED -> {
                CapturaPeriodicaWorker.programar(context)
                MovimientoCollector(context).registrar()
            }
        }
    }
}
