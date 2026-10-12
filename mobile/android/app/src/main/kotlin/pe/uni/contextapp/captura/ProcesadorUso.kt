package pe.uni.contextapp.captura

import java.util.UUID

/**
 * Tipos de `UsageEvents.Event` que usa la captura. Son los valores de Android;
 * se copian aquí para que [ProcesadorUso] no dependa del SDK y se pruebe en la JVM.
 */
object TipoEvento {
    const val ACTIVITY_RESUMED = 1
    const val ACTIVITY_PAUSED = 2
    const val SCREEN_INTERACTIVE = 15
    const val SCREEN_NON_INTERACTIVE = 16
    const val KEYGUARD_SHOWN = 17
    const val KEYGUARD_HIDDEN = 18
}

/** Un evento tal como lo devuelve `UsageStatsManager.queryEvents`. */
data class EventoSistema(val tipo: Int, val paquete: String, val instanteMs: Long)

/** App en primer plano dentro de la sesión abierta. */
data class AppEnPrimerPlano(
    val paquete: String,
    val desdeMs: Long,
    /** Último `ACTIVITY_PAUSED`; si vuelve a `RESUMED` el mismo paquete, sigue abierta. */
    val pausadaEnMs: Long? = null,
)

data class SesionAbierta(
    val id: String,
    val inicioMs: Long,
    val ultimoMs: Long,
    val aperturas: Int = 0,
    val app: AppEnPrimerPlano? = null,
    val paqueteAnterior: String? = null,
)

/**
 * Lo que queda pendiente entre una ejecución del worker y la siguiente: una
 * sesión o una app pueden seguir abiertas cuando termina el lote.
 */
data class EstadoCaptura(
    val pantallaEncendida: Boolean = false,
    val keyguardVisible: Boolean = false,
    /** Pantalla encendida sin desbloqueo todavía: la sesión aún no empieza. */
    val encendidaEnMs: Long? = null,
    val sesion: SesionAbierta? = null,
)

/** Hechos que la captura deja en el buffer. Dart los convierte en eventos (contracts/). */
sealed interface Registro {
    val sesionId: String
    val instanteMs: Long
}

data class SesionIniciada(override val sesionId: String, override val instanteMs: Long) : Registro

data class SesionTerminada(
    override val sesionId: String,
    override val instanteMs: Long,
    val duracionS: Long,
    val appsAbiertas: Int,
) : Registro

data class UsoRegistrado(
    override val sesionId: String,
    /** Cuándo se abrió (`abiertaEn`). */
    override val instanteMs: Long,
    val paquete: String,
    val duracionS: Long,
    val posicionEnSesion: Int,
    val segundosDesdeDesbloqueo: Long,
    /** Para que Dart calcule `categoriaAnterior` con la categoría del catálogo. */
    val paqueteAnterior: String?,
) : Registro

/**
 * Convierte los eventos del sistema en sesiones y aperturas de apps (PLAN §9.1).
 *
 * La sesión va del desbloqueo al bloqueo. Con bloqueo de pantalla empieza en
 * `KEYGUARD_HIDDEN`. Sin bloqueo ese evento nunca llega, así que al encender la
 * pantalla la sesión queda pendiente y empieza (con la hora del encendido) en
 * cuanto se abre una app. No se abre directamente al encender porque hasta ver
 * el primer `KEYGUARD_SHOWN` no se sabe si el celular tiene bloqueo, y abrirla
 * antes correría `segundosDesdeDesbloqueo`. Se cierra al apagar la pantalla o
 * al volver el keyguard.
 *
 * Se reconstruye todo desde `queryEvents` y no con receptores de *broadcast*:
 * `SCREEN_OFF` no se puede declarar en el manifiesto, y un receptor dinámico
 * muere con el proceso. `queryEvents` guarda la historia aunque la app no corra.
 */
class ProcesadorUso(
    /** Paquetes que no son "usar una app": el launcher, la UI del sistema, ContextApp. */
    private val ignorar: (String) -> Boolean,
    private val nuevoId: () -> String = { UUID.randomUUID().toString() },
) {
    fun procesar(estado: EstadoCaptura, eventos: List<EventoSistema>): Pair<EstadoCaptura, List<Registro>> {
        val lote = Lote(estado)
        for (e in eventos.sortedBy { it.instanteMs }) lote.aplicar(e)
        return lote.estado() to lote.registros
    }

    /**
     * Estado inicial al activar (o reanudar) la captura. Se activa casi siempre
     * desde la app, con el celular en uso: si la sesión no se abriera aquí, todo
     * lo que pase hasta el próximo bloqueo quedaría fuera de una sesión y se
     * perdería. Empieza en [instanteMs] y no en el desbloqueo real, que fue
     * antes del consentimiento.
     */
    fun iniciar(pantallaEncendida: Boolean, bloqueado: Boolean, instanteMs: Long): Pair<EstadoCaptura, List<Registro>> {
        val lote = Lote(EstadoCaptura(pantallaEncendida = pantallaEncendida, keyguardVisible = bloqueado))
        if (pantallaEncendida && !bloqueado) lote.abrirSesion(instanteMs)
        return lote.estado() to lote.registros
    }

    /** Cierra lo que esté abierto, por ejemplo al pausar la captura. */
    fun cerrar(estado: EstadoCaptura, instanteMs: Long): Pair<EstadoCaptura, List<Registro>> {
        val lote = Lote(estado)
        lote.cerrarSesion(instanteMs)
        return lote.estado() to lote.registros
    }

    private inner class Lote(inicial: EstadoCaptura) {
        var pantalla = inicial.pantallaEncendida
        var keyguard = inicial.keyguardVisible
        var encendidaEn = inicial.encendidaEnMs
        var sesion = inicial.sesion
        val registros = mutableListOf<Registro>()

        fun estado() = EstadoCaptura(pantalla, keyguard, encendidaEn, sesion)

        fun aplicar(e: EventoSistema) {
            when (e.tipo) {
                TipoEvento.SCREEN_INTERACTIVE -> {
                    // La pantalla solo se enciende si estaba apagada: una sesión
                    // que siga abierta perdió su SCREEN_NON_INTERACTIVE (el
                    // celular se apagó o se reinició). Se cierra en su último
                    // evento conocido, no ahora.
                    sesion?.let { cerrarSesion(it.ultimoMs) }
                    pantalla = true
                    encendidaEn = e.instanteMs
                }
                TipoEvento.KEYGUARD_HIDDEN -> {
                    cerrarColgada()
                    keyguard = false
                    pantalla = true
                    encendidaEn = null
                    abrirSesion(e.instanteMs)
                }
                TipoEvento.KEYGUARD_SHOWN -> {
                    keyguard = true
                    cerrarSesion(e.instanteMs)
                }
                TipoEvento.SCREEN_NON_INTERACTIVE -> {
                    pantalla = false
                    encendidaEn = null
                    cerrarSesion(e.instanteMs)
                }
                TipoEvento.ACTIVITY_RESUMED -> alAbrir(e)
                TipoEvento.ACTIVITY_PAUSED -> {
                    val app = sesion?.app
                    if (app != null && app.paquete == e.paquete && app.pausadaEnMs == null) {
                        sesion = sesion!!.copy(app = app.copy(pausadaEnMs = e.instanteMs))
                    }
                }
            }
            sesion = sesion?.let { it.copy(ultimoMs = maxOf(it.ultimoMs, e.instanteMs)) }
        }

        /** Un desbloqueo con la pantalla apagada según el estado: la sesión anterior quedó colgada. */
        private fun cerrarColgada() {
            if (!pantalla) sesion?.let { cerrarSesion(it.ultimoMs) }
        }

        private fun alAbrir(e: EventoSistema) {
            if (ignorar(e.paquete)) {
                // Volver al launcher es dejar la app anterior.
                cerrarApp(e.instanteMs)
                return
            }
            // Una app abierta sin desbloqueo previo, con el keyguard sin mostrarse:
            // el celular no tiene bloqueo y la sesión empezó al encender.
            val pendiente = encendidaEn
            if (sesion == null && pendiente != null && !keyguard) {
                encendidaEn = null
                abrirSesion(pendiente)
            }
            val actual = sesion ?: return // fuera de una sesión (p. ej. la cámara del bloqueo) no se registra
            val app = actual.app
            if (app != null && app.paquete == e.paquete) {
                // Otra activity de la misma app: sigue siendo la misma apertura.
                sesion = actual.copy(app = app.copy(pausadaEnMs = null))
                return
            }
            cerrarApp(e.instanteMs)
            sesion = sesion!!.copy(app = AppEnPrimerPlano(e.paquete, e.instanteMs))
        }

        fun abrirSesion(instanteMs: Long) {
            if (sesion != null) return
            val id = nuevoId()
            sesion = SesionAbierta(id, inicioMs = instanteMs, ultimoMs = instanteMs)
            registros += SesionIniciada(id, instanteMs)
        }

        private fun cerrarApp(instanteMs: Long) {
            val s = sesion ?: return
            val app = s.app ?: return
            val fin = app.pausadaEnMs ?: instanteMs
            registros += UsoRegistrado(
                sesionId = s.id,
                instanteMs = app.desdeMs,
                paquete = app.paquete,
                duracionS = segundos(fin - app.desdeMs),
                posicionEnSesion = s.aperturas + 1,
                segundosDesdeDesbloqueo = segundos(app.desdeMs - s.inicioMs),
                paqueteAnterior = s.paqueteAnterior,
            )
            sesion = s.copy(app = null, aperturas = s.aperturas + 1, paqueteAnterior = app.paquete)
        }

        fun cerrarSesion(instanteMs: Long) {
            cerrarApp(instanteMs)
            val s = sesion ?: return
            registros += SesionTerminada(
                sesionId = s.id,
                instanteMs = instanteMs,
                duracionS = segundos(instanteMs - s.inicioMs),
                appsAbiertas = s.aperturas,
            )
            sesion = null
        }

        private fun segundos(ms: Long) = maxOf(0L, ms / 1000)
    }
}
