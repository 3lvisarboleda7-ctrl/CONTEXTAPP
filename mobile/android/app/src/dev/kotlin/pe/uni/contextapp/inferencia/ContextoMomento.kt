package pe.uni.contextapp.inferencia

import pe.uni.contextapp.buffer.ContextoReciente
import pe.uni.contextapp.captura.EstadoCaptura
import java.time.Instant

/**
 * Arma lo que `Features.variables` necesita para la app que se acaba de tocar
 * en el launcher, con las mismas reglas con que la captura y `ml/` arman cada
 * `uso.registrado` del entrenamiento:
 *
 * - **Sesión** (`ProcesadorUso`): la app que estaba abierta se cierra al tocar
 *   otra, así que cuenta como anterior y la nueva va en la posición siguiente.
 *   Los segundos desde el desbloqueo se truncan igual (`ms / 1000`).
 * - **Categoría**: la que da Dart con el catálogo o la categoría de Android
 *   (`Catalogo.resolver`), para la app nueva y para la anterior.
 * - **Sin bloqueo de pantalla** la sesión queda pendiente desde el encendido y
 *   se abre, con esa hora, al abrir la primera app (`ProcesadorUso.alAbrir`).
 * - **Ubicación** (decisión K, `features.asociar_ubicaciones`): el último punto
 *   de los 15 min previos, nunca uno posterior ni un GPS nuevo, sin los de
 *   precisión peor que 100 m (`limpieza.limpiar_ubicaciones`). Los duplicados
 *   no cambian cuál es el último. Los picos (ir y volver a más de 55 m/s) sí
 *   son la única diferencia con el entrenamiento, e inevitable: un pico se
 *   reconoce con el punto siguiente, que en vivo todavía no existe (y si
 *   existiera, sería él el último).
 * - **Movimiento**: las transiciones de los 30 min previos; el filtro fino lo
 *   hace `Features.movimiento`.
 *
 * Función pura: el estado y la copia corta se leen afuera, y así se prueba en la JVM.
 */
object ContextoMomento {

    const val UBICACION_VIGENTE_MS = 15 * 60 * 1000L
    const val PRECISION_MAX_M = 100.0

    /** Sin sesión abierta (captura apagada o pantalla recién encendida). */
    const val SIN_SESION = "sin-sesion"

    data class Entrada(
        val uso: Features.Uso,
        val previos: List<Features.Uso>,
        val movimientos: List<Features.Movimiento>,
    )

    fun armar(
        paquete: String,
        ahoraMs: Long,
        estado: EstadoCaptura,
        contexto: ContextoReciente,
        categorias: Map<String, String>,
        criticas: Set<String>,
    ): Entrada {
        fun categoria(p: String) = categorias[p] ?: "otro"
        val sesion = estado.sesion

        val previos = buildList {
            if (sesion != null) {
                contexto.usos.filter { it.sesionId == sesion.id && it.instanteMs <= ahoraMs }.forEach {
                    add(previo(sesion.id, it.instanteMs, categoria(it.paquete), it.paquete in criticas, it.posicionEnSesion, it.duracionS))
                }
                // La que sigue abierta se cierra al tocar esta: es la anterior inmediata.
                sesion.app?.let { app ->
                    val fin = app.pausadaEnMs ?: ahoraMs
                    add(previo(sesion.id, app.desdeMs, categoria(app.paquete), app.paquete in criticas, sesion.aperturas + 1, segundos(fin - app.desdeMs)))
                }
            }
        }

        val posicion = if (sesion == null) 1 else sesion.aperturas + 1 + (if (sesion.app != null) 1 else 0)
        val anterior = sesion?.app?.paquete ?: sesion?.paqueteAnterior
        // Sin bloqueo: la sesión pendiente empieza en el encendido.
        val inicio = sesion?.inicioMs ?: estado.encendidaEnMs?.takeIf { !estado.keyguardVisible }
        val punto = contexto.ubicaciones
            .filter { it.instanteMs <= ahoraMs && ahoraMs - it.instanteMs <= UBICACION_VIGENTE_MS }
            // Sin precisión (el GPS no la dio) se conserva, como un NaN en pandas.
            .filterNot { (it.precisionM ?: 0.0) > PRECISION_MAX_M }
            .maxByOrNull { it.instanteMs }

        val uso = Features.Uso(
            sesionId = sesion?.id ?: SIN_SESION,
            abiertaEn = Instant.ofEpochMilli(ahoraMs),
            categoria = categoria(paquete),
            esCritica = paquete in criticas,
            posicionEnSesion = posicion,
            segundosDesdeDesbloqueo = if (inicio == null) 0 else segundos(ahoraMs - inicio),
            categoriaAnterior = anterior?.let(::categoria),
            // La duración de esta apertura todavía no existe: no es variable de esta fila.
            duracionS = 0,
            latitud = punto?.latitud,
            longitud = punto?.longitud,
        )

        val movimientos = contexto.movimientos.map {
            Features.Movimiento(Instant.ofEpochMilli(it.instanteMs), it.actividad, it.transicion)
        }
        return Entrada(uso, previos, movimientos)
    }

    private fun previo(sesionId: String, desdeMs: Long, categoria: String, critica: Boolean, posicion: Int, duracionS: Long) =
        Features.Uso(
            sesionId = sesionId,
            abiertaEn = Instant.ofEpochMilli(desdeMs),
            categoria = categoria,
            esCritica = critica,
            posicionEnSesion = posicion,
            segundosDesdeDesbloqueo = 0,
            categoriaAnterior = null,
            duracionS = duracionS,
        )

    private fun segundos(ms: Long) = maxOf(0L, ms / 1000)
}
