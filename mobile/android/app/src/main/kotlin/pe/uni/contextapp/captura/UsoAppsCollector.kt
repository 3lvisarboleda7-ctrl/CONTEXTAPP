package pe.uni.contextapp.captura

import android.app.AppOpsManager
import android.app.KeyguardManager
import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.Context
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.os.PowerManager
import android.os.Process
import android.os.UserManager
import android.util.Log
import org.json.JSONObject
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.buffer.RegistroGuardado

/**
 * CONTEXTO (PLAN §5.2): uso de apps y sesiones, leídos de `UsageStatsManager`.
 *
 * Cada llamada a [capturar] consulta desde donde quedó la anterior hasta ahora,
 * así que no importa si el worker se atrasa: el sistema guarda los eventos
 * varios días y el siguiente lote recupera el tramo.
 */
class UsoAppsCollector(private val context: Context) {

    private val buffer = BufferNativo.obtener(context)
    private val procesador = ProcesadorUso(ignorar = ::esIgnorado)
    private val launchers: Set<String> by lazy { paquetesLauncher() }

    /** "Acceso a datos de uso" es un acceso especial: el participante lo activa en Ajustes. */
    fun tienePermiso(): Boolean {
        val appOps = context.getSystemService(AppOpsManager::class.java)
        val modo = appOps.unsafeCheckOpNoThrow(
            AppOpsManager.OPSTR_GET_USAGE_STATS,
            Process.myUid(),
            context.packageName,
        )
        return modo == AppOpsManager.MODE_ALLOWED
    }

    /**
     * Empieza a capturar desde ahora, con la sesión abierta si el celular está
     * en uso en este momento (ver [ProcesadorUso.iniciar]).
     */
    fun activar() {
        synchronized(CANDADO) {
            val ahora = System.currentTimeMillis()
            val encendida = context.getSystemService(PowerManager::class.java).isInteractive
            val bloqueado = context.getSystemService(KeyguardManager::class.java).isKeyguardLocked
            val (estado, registros) = procesador.iniciar(encendida, bloqueado, ahora)
            buffer.activar(ahora, estado, registros.map(::serializar))
        }
    }

    /** Devuelve cuántos registros nuevos dejó en el buffer. */
    fun capturar(): Int {
        synchronized(CANDADO) { return capturarSinCandado() }
    }

    private fun capturarSinCandado(): Int {
        if (!buffer.capturaActiva || !tienePermiso()) return 0
        // Antes del primer desbloqueo tras reiniciar, queryEvents no devuelve
        // nada. Si se avanzara la marca, ese tramo se perdería para siempre.
        if (!context.getSystemService(UserManager::class.java).isUserUnlocked) return 0

        val desde = buffer.consultadoHastaMs
        val hasta = System.currentTimeMillis()
        if (hasta <= desde) return 0

        val (estado, registros) = procesador.procesar(buffer.estadoCaptura, leerEventos(desde, hasta))
        buffer.guardarLote(registros.map(::serializar), estado, hasta)
        Log.i(ETIQUETA, "Lote ${desde}..${hasta}: ${registros.size} registros")
        return registros.size
    }

    /** Pausar o retirarse: se captura hasta ahora y se cierra lo que quedó abierto. */
    fun detener() {
        synchronized(CANDADO) { detenerSinCandado() }
    }

    private fun detenerSinCandado() {
        if (!buffer.capturaActiva) return
        capturarSinCandado()
        val ahora = System.currentTimeMillis()
        val (estado, registros) = procesador.cerrar(buffer.estadoCaptura, ahora)
        buffer.guardarLote(registros.map(::serializar), estado.copy(sesion = null), ahora, desactivar = true)
    }

    private fun leerEventos(desde: Long, hasta: Long): List<EventoSistema> {
        val usm = context.getSystemService(UsageStatsManager::class.java)
        val eventos = usm.queryEvents(desde, hasta) ?: return emptyList()
        val e = UsageEvents.Event()
        return buildList {
            while (eventos.hasNextEvent()) {
                eventos.getNextEvent(e)
                if (e.eventType in TIPOS) add(EventoSistema(e.eventType, e.packageName ?: "", e.timeStamp))
            }
        }
    }

    private fun serializar(r: Registro): RegistroGuardado = when (r) {
        is SesionIniciada -> RegistroGuardado(
            "sesion.iniciada", r.instanteMs, JSONObject().put("sesionId", r.sesionId),
        )
        is SesionTerminada -> RegistroGuardado(
            "sesion.terminada",
            r.instanteMs,
            JSONObject()
                .put("sesionId", r.sesionId)
                .put("duracionS", r.duracionS)
                .put("appsAbiertas", r.appsAbiertas),
        )
        // El paquete se guarda en claro SOLO en el celular. Si sale al servidor
        // en claro o como hash lo decide Dart con el catálogo (PLAN §7.2).
        is UsoRegistrado -> RegistroGuardado(
            "uso.registrado",
            r.instanteMs,
            JSONObject()
                .put("sesionId", r.sesionId)
                .put("paquete", r.paquete)
                .put("categoriaAndroid", categoriaAndroid(r.paquete))
                .put("duracionS", r.duracionS)
                .put("posicionEnSesion", r.posicionEnSesion)
                .put("segundosDesdeDesbloqueo", r.segundosDesdeDesbloqueo)
                .put("paqueteAnterior", r.paqueteAnterior ?: JSONObject.NULL),
        )
    }

    /** `ApplicationInfo.category`; Dart la traduce a las categorías del contrato. */
    @Suppress("DEPRECATION")
    private fun categoriaAndroid(paquete: String): Int = try {
        context.packageManager.getApplicationInfo(paquete, 0).category
    } catch (_: PackageManager.NameNotFoundException) {
        ApplicationInfo.CATEGORY_UNDEFINED
    }

    private fun esIgnorado(paquete: String): Boolean =
        paquete.isEmpty() ||
            paquete.startsWith("pe.uni.contextapp") ||
            paquete == "com.android.systemui" ||
            paquete in launchers

    /** La pantalla de inicio no es "usar una app": volver a ella cierra la anterior. */
    @Suppress("DEPRECATION")
    private fun paquetesLauncher(): Set<String> {
        val inicio = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
        return context.packageManager.queryIntentActivities(inicio, 0)
            .mapNotNull { it.activityInfo?.packageName }
            .toSet()
    }

    companion object {
        private const val ETIQUETA = "ContextApp.Captura"

        /** El worker y el canal pueden pedir un lote a la vez: se procesa uno por vez. */
        private val CANDADO = Any()

        private val TIPOS = setOf(
            TipoEvento.ACTIVITY_RESUMED,
            TipoEvento.ACTIVITY_PAUSED,
            TipoEvento.SCREEN_INTERACTIVE,
            TipoEvento.SCREEN_NON_INTERACTIVE,
            TipoEvento.KEYGUARD_SHOWN,
            TipoEvento.KEYGUARD_HIDDEN,
        )
    }
}
