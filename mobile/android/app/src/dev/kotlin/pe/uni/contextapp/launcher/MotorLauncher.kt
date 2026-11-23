package pe.uni.contextapp.launcher

import android.content.Context
import android.os.SystemClock
import android.util.Log
import pe.uni.contextapp.buffer.BufferNativo
import pe.uni.contextapp.buffer.ContextoReciente
import pe.uni.contextapp.captura.EstadoCaptura
import pe.uni.contextapp.captura.UsoAppsCollector
import pe.uni.contextapp.inferencia.ContextoMomento
import pe.uni.contextapp.inferencia.Features
import pe.uni.contextapp.inferencia.Inferencia

/** Lo que salió de evaluar una apertura. */
data class Evaluacion(
    val nivel: NivelProteccion,
    /** Nulo si no se corrió el modelo (app no crítica). */
    val puntaje: Double?,
    /** Falso mientras se usa el modelo de demostración: no hay umbrales del dueño. */
    val conModeloDelDueno: Boolean,
    /** Para el registro: posición en la sesión y si hubo ubicación. */
    val posicionEnSesion: Int = 0,
    val conUbicacion: Boolean = false,
)

/**
 * El recorrido de una apertura (PLAN §9.8): captura al día → datos del momento
 * ([ContextoMomento]) → 49 variables ([Features]) → puntaje ([Inferencia]) →
 * nivel ([PoliticaProteccion.nivel]).
 *
 * Todavía no llegan el modelo del dueño ni su perfil (#172): se corre el de
 * demostración para medir que el recorrido funciona y cuánto tarda, pero el
 * nivel queda en normal. Un puntaje sin los umbrales del dueño no dice nada, y
 * pedir el PIN con él sería inventar una decisión. El nivel forzado de prueba
 * (Dart) sigue sirviendo para probar el PIN y el ocultamiento.
 */
class MotorLauncher(private val context: Context) {

    fun evaluar(pedido: Pedido): Evaluacion {
        val inicio = SystemClock.elapsedRealtimeNanos()
        val buffer = BufferNativo.obtener(context)
        val evaluacion = recorrer(
            pedido,
            // La sesión, hasta este instante: lo mismo que haría el worker ahora.
            capturar = { UsoAppsCollector(context).capturar() },
            leer = { Triple(System.currentTimeMillis(), buffer.estadoCaptura, buffer.contexto) },
            modelo = { demo(context).puntaje(it) },
        )
        if (evaluacion.puntaje == null) return evaluacion
        val latencia = (SystemClock.elapsedRealtimeNanos() - inicio) / 1e6
        Log.i(ETIQUETA, "apertura crítica: puntaje=%.4f, %.1f ms, posición %d, con ubicación %b".format(
            evaluacion.puntaje, latencia, evaluacion.posicionEnSesion, evaluacion.conUbicacion,
        ))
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

        val SIN_MODELO = Evaluacion(NivelProteccion.NORMAL, null, conModeloDelDueno = false)

        /**
         * El orden del recorrido: una app no crítica se abre sin capturar ni
         * correr el modelo; una crítica captura primero y después lee.
         */
        fun recorrer(
            pedido: Pedido,
            capturar: () -> Unit,
            leer: () -> Triple<Long, EstadoCaptura, ContextoReciente>,
            modelo: (FloatArray) -> Double,
        ): Evaluacion {
            if (!pedido.critica) return SIN_MODELO
            capturar()
            val (ahoraMs, estado, contexto) = leer()
            return calcular(pedido, ahoraMs, estado, contexto, modelo)
        }

        /**
         * Sin modelo del dueño todavía, una falla del recorrido no protege nada:
         * se registra y se abre. Con el modelo real, un puntaje que no es número
         * ya cuenta como riesgo alto (M4).
         *
         * Atrapa también los errores de enlace: si ONNX Runtime no carga su
         * librería nativa lanza `UnsatisfiedLinkError` o
         * `ExceptionInInitializerError`, que no son `Exception`. Sin esto el
         * error mataría el proceso de la pantalla de inicio y el toque quedaría
         * sin respuesta en Dart.
         */
        fun nivelSeguro(registrar: (Throwable) -> Unit = {}, evaluar: () -> NivelProteccion): NivelProteccion =
            try {
                evaluar()
            } catch (e: Exception) {
                registrar(e)
                NivelProteccion.NORMAL
            } catch (e: LinkageError) {
                registrar(e)
                NivelProteccion.NORMAL
            }

        /** Todo lo que no toca Android: se prueba en la JVM con un modelo de mentira. */
        fun calcular(
            pedido: Pedido,
            ahoraMs: Long,
            estado: EstadoCaptura,
            contexto: ContextoReciente,
            modelo: (FloatArray) -> Double,
        ): Evaluacion {
            val entrada = ContextoMomento.armar(pedido.paquete, ahoraMs, estado, contexto, pedido.categorias, pedido.criticas)
            val puntaje = modelo(Features.variables(entrada.uso, entrada.previos, entrada.movimientos, PERFIL_VACIO))
            return Evaluacion(
                NivelProteccion.NORMAL, puntaje, conModeloDelDueno = false,
                posicionEnSesion = entrada.uso.posicionEnSesion, conUbicacion = entrada.uso.latitud != null,
            )
        }

        @Volatile private var inferencia: Inferencia? = null

        /** Cargar el ONNX tarda: una vez por proceso. */
        private fun demo(context: Context): Inferencia =
            inferencia ?: synchronized(this) {
                inferencia ?: Inferencia.demo(context, ALGORITMO_DEMO).also { inferencia = it }
            }
    }
}
