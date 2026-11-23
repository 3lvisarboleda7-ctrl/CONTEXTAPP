package pe.uni.contextapp.launcher

import android.content.Context
import android.os.SystemClock
import android.util.Log
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.buffer.ContextoReciente
import pe.uni.contextapp.captura.EstadoCaptura
import pe.uni.contextapp.captura.MovimientoCollector
import pe.uni.contextapp.captura.UbicacionCollector
import pe.uni.contextapp.captura.UsoAppsCollector
import pe.uni.contextapp.inferencia.ContextoMomento
import pe.uni.contextapp.inferencia.Features
import pe.uni.contextapp.inferencia.Inferencia

/**
 * Lo que salió de evaluar una apertura: lo que necesita `riesgo.evaluado.v1`.
 * Dart decide si se envía (solo con [modeloVersion], es decir, con el modelo
 * del dueño) y con qué modo.
 */
data class Evaluacion(
    val nivel: NivelProteccion,
    /** Nulo si no se corrió el modelo (app no crítica). Puede no ser finito (M4). */
    val puntaje: Double?,
    /**
     * La versión del modelo del dueño que dio el puntaje. Nula con el de
     * demostración: su puntaje no dice nada y no se envía.
     */
    val modeloVersion: String? = null,
    val posicionEnSesion: Int = 0,
    val categoria: String = "otro",
    /** La que vio el modelo (las columnas `mov_*`): quieto, a_pie, en_vehiculo o desconocida. */
    val actividad: String = "desconocida",
    /** Solo con el consentimiento de ubicación vigente, como exige el servidor. */
    val latitud: Double? = null,
    val longitud: Double? = null,
    val latenciaMs: Long = 0,
) {
    val conModeloDelDueno get() = modeloVersion != null
    val conUbicacion get() = latitud != null && longitud != null

    /** Para el canal: JSON no admite NaN, así que un puntaje no finito va como nulo (M4). */
    fun aMapa(): Map<String, Any?> = mapOf(
        "nivel" to nivel.nombre,
        "puntaje" to puntaje?.takeIf { it.isFinite() },
        "modeloVersion" to modeloVersion,
        "categoria" to categoria,
        "actividad" to actividad,
        "latitud" to latitud,
        "longitud" to longitud,
        "latenciaMs" to latenciaMs,
    )
}

/** Lo que se lee del celular para una apertura, después de capturar. */
data class Momento(
    val ahoraMs: Long,
    val estado: EstadoCaptura,
    val contexto: ContextoReciente,
    /** El consentimiento de ubicación sigue vigente: si no, la ubicación no sale. */
    val ubicacionPermitida: Boolean,
    /**
     * Igual con el de movimiento y la actividad: la copia corta guarda 30 min,
     * y lo capturado antes de revocarlo no debe salir en el evento.
     */
    val movimientoPermitido: Boolean = true,
) {
    companion object {
        /** [tipoActivo] es `BufferNativo.tipoActivo`: el consentimiento por tipo que fija Dart. */
        fun desde(ahoraMs: Long, estado: EstadoCaptura, contexto: ContextoReciente, tipoActivo: (String) -> Boolean) =
            Momento(
                ahoraMs, estado, contexto,
                ubicacionPermitida = tipoActivo(UbicacionCollector.TIPO),
                movimientoPermitido = tipoActivo(MovimientoCollector.TIPO),
            )
    }
}

/**
 * El recorrido de una apertura (PLAN §9.8): captura al día → datos del momento
 * ([ContextoMomento]) → 49 variables ([Features]) → puntaje ([Inferencia]) →
 * nivel ([PoliticaProteccion.nivel]).
 *
 * Todavía no llegan el modelo del dueño ni su perfil (#172): se corre el de
 * demostración para medir que el recorrido funciona y cuánto tarda, pero el
 * nivel queda en normal y sin versión, así que Dart no envía nada. Un puntaje
 * sin los umbrales del dueño no dice nada, y pedir el PIN con él sería inventar
 * una decisión. El nivel forzado de prueba (Dart) sigue sirviendo para probar
 * el PIN y el ocultamiento.
 */
class MotorLauncher(private val context: Context) {

    fun evaluar(pedido: Pedido): Evaluacion {
        val buffer = BufferNativo.obtener(context)
        val evaluacion = recorrer(
            pedido,
            // La sesión, hasta este instante: lo mismo que haría el worker ahora.
            capturar = { UsoAppsCollector(context).capturar() },
            leer = { Momento.desde(System.currentTimeMillis(), buffer.estadoCaptura, buffer.contexto, buffer::tipoActivo) },
            modelo = { demo(context).puntaje(it) },
            relojNs = SystemClock::elapsedRealtimeNanos,
        )
        if (evaluacion.puntaje != null) {
            Log.i(ETIQUETA, "apertura crítica: puntaje=%.4f, %d ms, posición %d, con ubicación %b".format(
                evaluacion.puntaje, evaluacion.latenciaMs, evaluacion.posicionEnSesion, evaluacion.conUbicacion,
            ))
        }
        return evaluacion
    }

    /** Lo que manda Dart al tocar una app. */
    data class Pedido(
        val paquete: String,
        val critica: Boolean,
        val categorias: Map<String, String>,
        val criticas: Set<String>,
    ) {
        companion object {
            /** Los argumentos del canal (`LauncherNativo.evaluar`). */
            fun desde(args: Map<*, *>) = Pedido(
                paquete = args["paquete"] as String,
                critica = args["critica"] as? Boolean ?: false,
                categorias = (args["categorias"] as? Map<*, *>)
                    ?.entries?.mapNotNull { (k, v) -> if (k is String && v is String) k to v else null }?.toMap()
                    ?: emptyMap(),
                criticas = (args["criticas"] as? List<*>)?.filterIsInstance<String>()?.toSet() ?: emptySet(),
            )
        }
    }

    companion object {
        const val ETIQUETA = "MotorLauncher"
        private const val ALGORITMO_DEMO = "bosque"

        /** Hasta que llegue el perfil del dueño con su modelo (#172). */
        private val PERFIL_VACIO = Features.PerfilDueno(emptyList(), emptyList())

        val SIN_MODELO = Evaluacion(NivelProteccion.NORMAL, null)

        /**
         * El orden del recorrido: una app no crítica se abre sin capturar ni
         * correr el modelo; una crítica captura primero y después lee.
         *
         * La latencia es lo que espera quien tocó la app: captura, variables y
         * modelo (PLAN §9.8). La captura es parte de armar la entrada del modelo.
         */
        fun recorrer(
            pedido: Pedido,
            capturar: () -> Unit,
            leer: () -> Momento,
            modelo: (FloatArray) -> Double,
            relojNs: () -> Long = System::nanoTime,
        ): Evaluacion {
            if (!pedido.critica) return SIN_MODELO
            val inicio = relojNs()
            capturar()
            val evaluacion = calcular(pedido, leer(), modelo)
            return evaluacion.copy(latenciaMs = Math.round((relojNs() - inicio) / 1e6))
        }

        /**
         * Lo que hace el canal con `evaluar`: lee el pedido, evalúa y responde
         * siempre un mapa, aunque el recorrido falle.
         */
        fun atender(args: Map<*, *>, registrar: (Throwable) -> Unit = {}, evaluar: (Pedido) -> Evaluacion): Map<String, Any?> =
            // También un pedido mal formado: corre en hiloMotor, donde una excepción
            // sin atrapar cerraría la pantalla de inicio sin responder a Dart.
            evaluacionSegura(registrar) { evaluar(Pedido.desde(args)) }.aMapa()

        /**
         * Sin modelo del dueño todavía, una falla del recorrido no protege nada:
         * se registra y se abre, sin evaluación que enviar. Con el modelo real,
         * un puntaje que no es número ya cuenta como riesgo alto (M4).
         *
         * Atrapa también los errores de enlace: si ONNX Runtime no carga su
         * librería nativa lanza `UnsatisfiedLinkError` o
         * `ExceptionInInitializerError`, que no son `Exception`. Sin esto el
         * error mataría el proceso de la pantalla de inicio y el toque quedaría
         * sin respuesta en Dart.
         */
        fun evaluacionSegura(registrar: (Throwable) -> Unit = {}, evaluar: () -> Evaluacion): Evaluacion =
            try {
                evaluar()
            } catch (e: Exception) {
                registrar(e)
                SIN_MODELO
            } catch (e: LinkageError) {
                registrar(e)
                SIN_MODELO
            }

        /** Todo lo que no toca Android: se prueba en la JVM con un modelo de mentira. */
        fun calcular(pedido: Pedido, momento: Momento, modelo: (FloatArray) -> Double): Evaluacion {
            val entrada = ContextoMomento.armar(
                pedido.paquete, momento.ahoraMs, momento.estado, momento.contexto, pedido.categorias, pedido.criticas,
            )
            val variables = Features.variables(entrada.uso, entrada.previos, entrada.movimientos, PERFIL_VACIO)
            val puntaje = modelo(variables)
            return Evaluacion(
                NivelProteccion.NORMAL, puntaje,
                posicionEnSesion = entrada.uso.posicionEnSesion,
                categoria = entrada.uso.categoria,
                actividad = if (momento.movimientoPermitido) actividad(variables) else "desconocida",
                latitud = entrada.uso.latitud?.takeIf { momento.ubicacionPermitida },
                longitud = entrada.uso.longitud?.takeIf { momento.ubicacionPermitida },
            )
        }

        /** La actividad que recibió el modelo: la columna `mov_*` encendida. */
        fun actividad(variables: FloatArray): String =
            Features.ACTIVIDADES.firstOrNull { variables[Features.NOMBRES.indexOf("mov_$it")] == 1f } ?: "desconocida"

        @Volatile private var inferencia: Inferencia? = null

        /** Cargar el ONNX tarda: una vez por proceso. */
        private fun demo(context: Context): Inferencia =
            inferencia ?: synchronized(this) {
                inferencia ?: Inferencia.demo(context, ALGORITMO_DEMO).also { inferencia = it }
            }
    }
}
