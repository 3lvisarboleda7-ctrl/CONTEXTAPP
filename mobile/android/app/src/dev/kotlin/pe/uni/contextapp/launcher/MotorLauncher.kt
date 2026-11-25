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
    /** Hay un modelo del dueño y no se pudo usar: se pide el PIN y no se envía nada. */
    val falla: Boolean = false,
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
        "falla" to falla,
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
 * Con el modelo del dueño ([ModeloDueno], #172) el nivel sale de sus umbrales y
 * su perfil. Mientras no haya uno publicado corre el de demostración, solo para
 * medir el recorrido: el nivel queda en normal y sin versión, así que Dart no
 * envía nada. Un puntaje sin los umbrales del dueño no dice nada, y pedir el PIN
 * con él sería inventar una decisión.
 */
class MotorLauncher(private val context: Context) {

    /**
     * Carga el modelo del dueño (nulo: lo quita). Si no se puede, lanza y queda sin
     * ninguno: el anterior ya no es el suyo, y Dart pide el PIN.
     */
    fun cargar(args: Map<*, *>?) = synchronized(cerrojo) {
        dueno.cargar(args)
    }

    fun evaluar(pedido: Pedido): Evaluacion = synchronized(cerrojo) { evaluarConCerrojo(pedido) }

    private fun evaluarConCerrojo(pedido: Pedido): Evaluacion {
        val buffer = BufferNativo.obtener(context)
        val evaluacion = recorrer(
            pedido,
            // La sesión, hasta este instante: lo mismo que haría el worker ahora.
            capturar = { UsoAppsCollector(context).capturar() },
            leer = { Momento.desde(System.currentTimeMillis(), buffer.estadoCaptura, buffer.contexto, buffer::tipoActivo) },
            modelo = { demo(context).puntaje(it) },
            cargado = dueno.actual,
            relojNs = SystemClock::elapsedRealtimeNanos,
        )
        if (evaluacion.puntaje != null) {
            Log.i(ETIQUETA, "apertura crítica: puntaje=%.4f, %s, modelo %s, %d ms, posición %d, con ubicación %b".format(
                evaluacion.puntaje, evaluacion.nivel.nombre, evaluacion.modeloVersion ?: "de demostración",
                evaluacion.latenciaMs, evaluacion.posicionEnSesion, evaluacion.conUbicacion,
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
        /** El modelo del dueño con el que Dart pide evaluar; nulo: el de demostración. */
        val modeloId: String? = null,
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
                modeloId = args["modeloId"] as String?,
            )
        }
    }

    companion object {
        const val ETIQUETA = "MotorLauncher"
        private const val ALGORITMO_DEMO = "bosque"

        /** El del modelo de demostración. */
        private val PERFIL_VACIO = Features.PerfilDueno(emptyList(), emptyList())

        val SIN_MODELO = Evaluacion(NivelProteccion.NORMAL, null)

        /** El modelo del dueño no se pudo usar: PIN, sin evaluación que enviar. */
        val CON_FALLA = Evaluacion(NivelProteccion.PIN, null, falla = true)

        /** Uno por proceso: la pantalla de inicio se puede recrear sin volver a cargarlo. */
        private val dueno = ModeloCargado()
        private val cerrojo = Any()

        /**
         * El modelo que pide Dart. Si no es el cargado, falla: evaluar con otro modelo
         * o con otros umbrales daría una decisión que no corresponde.
         */
        fun elegir(pedido: Pedido, cargado: ModeloDueno?): ModeloDueno? {
            val id = pedido.modeloId ?: return null
            return checkNotNull(cargado?.takeIf { it.id == id }) { "El modelo del dueño no está cargado" }
        }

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
            cargado: ModeloDueno? = null,
        ): Evaluacion {
            if (!pedido.critica) return SIN_MODELO
            val dueno = elegir(pedido, cargado)
            val inicio = relojNs()
            capturar()
            val evaluacion = calcular(pedido, leer(), dueno, modelo)
            return evaluacion.copy(latenciaMs = Math.round((relojNs() - inicio) / 1e6))
        }

        /**
         * Lo que hace el canal con `evaluar`: lee el pedido, evalúa y responde
         * siempre un mapa, aunque el recorrido falle.
         */
        fun atender(args: Map<*, *>, registrar: (Throwable) -> Unit = {}, evaluar: (Pedido) -> Evaluacion): Map<String, Any?> =
            // También un pedido mal formado: corre en hiloMotor, donde una excepción
            // sin atrapar cerraría la pantalla de inicio sin responder a Dart.
            evaluacionSegura(registrar, siFalla(args)) { evaluar(Pedido.desde(args)) }.aMapa()

        /** Mira los argumentos sin armar el [Pedido]: puede ser justo lo que falla. */
        private fun siFalla(args: Map<*, *>) =
            if (args["modeloId"] != null && args["critica"] == true) CON_FALLA else SIN_MODELO

        /**
         * Si el recorrido falla se registra y vale [siFalla]: sin modelo del dueño no
         * hay nada que proteger y se abre; con él se pide el PIN ([CON_FALLA]). Un
         * puntaje que no es número no es una falla: es riesgo alto (M4).
         *
         * Atrapa también los errores de enlace: si ONNX Runtime no carga su
         * librería nativa lanza `UnsatisfiedLinkError` o
         * `ExceptionInInitializerError`, que no son `Exception`. Sin esto el
         * error mataría el proceso de la pantalla de inicio y el toque quedaría
         * sin respuesta en Dart.
         */
        fun evaluacionSegura(
            registrar: (Throwable) -> Unit = {},
            siFalla: Evaluacion = SIN_MODELO,
            evaluar: () -> Evaluacion,
        ): Evaluacion =
            try {
                evaluar()
            } catch (e: Exception) {
                registrar(e)
                siFalla
            } catch (e: LinkageError) {
                registrar(e)
                siFalla
            }

        /** Lo que hace el canal con `cargarModelo`: éxito solo si se cargó. */
        fun atenderCarga(cargar: () -> Unit, exito: () -> Unit, error: (String) -> Unit) {
            val fallo = intentar(cargar)
            // Solo el tipo: el mensaje de un JSON roto lleva parte del perfil.
            if (fallo == null) exito() else error(fallo.javaClass.simpleName)
        }

        /** Lo que falló al hacer [accion], o nulo. Los errores de enlace, como en [evaluacionSegura]. */
        fun intentar(accion: () -> Unit): Throwable? =
            try {
                accion()
                null
            } catch (e: Exception) {
                e
            } catch (e: LinkageError) {
                e
            }

        /** Todo lo que no toca Android: se prueba en la JVM con un modelo de mentira. */
        fun calcular(
            pedido: Pedido,
            momento: Momento,
            dueno: ModeloDueno? = null,
            modelo: (FloatArray) -> Double,
        ): Evaluacion {
            val entrada = ContextoMomento.armar(
                pedido.paquete, momento.ahoraMs, momento.estado, momento.contexto, pedido.categorias, pedido.criticas,
            )
            val variables = Features.variables(entrada.uso, entrada.previos, entrada.movimientos, dueno?.perfil ?: PERFIL_VACIO)
            val puntaje = dueno?.puntaje(variables) ?: modelo(variables)
            return Evaluacion(
                dueno?.let { PoliticaProteccion.nivel(puntaje, it.umbrales, pedido.critica) } ?: NivelProteccion.NORMAL,
                puntaje,
                modeloVersion = dueno?.version,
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
