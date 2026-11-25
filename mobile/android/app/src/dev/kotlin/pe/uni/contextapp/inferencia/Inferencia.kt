package pe.uni.contextapp.inferencia

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.content.Context
import org.json.JSONObject
import java.nio.FloatBuffer
import java.security.MessageDigest

/**
 * Ejecuta en el celular el modelo exportado por `ml/` (PLAN §9.8): la
 * inferencia nunca corre en el servidor. Solo en dev, como el launcher.
 *
 * El contrato es el de `ml/paridad/README.md`: entrada `entrada` float32
 * [N, 49] (grupo LTM, en el orden de `nombres`; [N, 39] en T y [N, 44] en LT, que
 * son las primeras columnas de LTM), salida `puntaje` float64 [N],
 * y mayor puntaje es más anomalía. El puntaje se lee como Double: pasarlo a
 * Float rompe la tolerancia de 1e-4 con kNN.
 *
 * Antes de cargar un modelo se comprueba su SHA-256: un archivo cambiado o
 * corrupto no llega a ejecutarse.
 */
class Inferencia(modelo: ByteArray, shaEsperado: String, private val dimension: Int) : AutoCloseable {

    private val entorno = OrtEnvironment.getEnvironment()
    private val sesion: OrtSession

    init {
        val sha = sha256(modelo)
        require(sha == shaEsperado) { "El modelo no coincide con su SHA-256 ($sha)" }
        sesion = OrtSession.SessionOptions().use { opciones ->
            // Un hilo: el puntaje de una apertura es una sola fila, y así el
            // launcher no compite con la app que se está abriendo.
            opciones.setIntraOpNumThreads(1)
            opciones.setInterOpNumThreads(1)
            entorno.createSession(modelo, opciones)
        }
    }

    /** El puntaje de cada fila de [filas] (cada una con [dimension] valores). */
    fun puntajes(filas: List<FloatArray>): DoubleArray {
        val (datos, forma) = tensor(filas, dimension)
        OnnxTensor.createTensor(entorno, FloatBuffer.wrap(datos), forma)
            .use { entrada ->
                sesion.run(mapOf(ENTRADA to entrada)).use { resultados ->
                    val salida = resultados.get(SALIDA).get() as OnnxTensor
                    val buffer = salida.doubleBuffer
                    return DoubleArray(filas.size) { buffer.get(it) }
                }
            }
    }

    fun puntaje(variables: FloatArray): Double = puntajes(listOf(variables))[0]

    override fun close() = sesion.close()

    companion object {
        const val VARIABLES = 49
        private const val ENTRADA = "entrada"
        private const val SALIDA = "puntaje"
        const val MANIFIESTO_DEMO = "vectores_demo.json"

        /**
         * Uno de los siete modelos de demostración de `ml/paridad/`, que la
         * APK dev trae entre sus assets. Sirven para probar la inferencia,
         * no para proteger a nadie: no están entrenados con un dueño. Los
         * modelos de cada participante llegan de Storage en S8.
         */
        fun demo(context: Context, algoritmo: String): Inferencia {
            val manifiesto = context.assets.open(MANIFIESTO_DEMO).bufferedReader().use { JSONObject(it.readText()) }
            val referencia = manifiesto.getJSONObject("modelos").getJSONObject(algoritmo)
            val modelo = context.assets.open(referencia.getString("archivo")).use { it.readBytes() }
            return Inferencia(modelo, referencia.getString("sha256"), VARIABLES)
        }

        /** Las filas seguidas y la forma [N, dimension] que espera el modelo. */
        fun tensor(filas: List<FloatArray>, dimension: Int): Pair<FloatArray, LongArray> {
            require(filas.all { it.size == dimension }) { "Cada fila lleva $dimension variables" }
            val datos = FloatArray(filas.size * dimension)
            filas.forEachIndexed { i, fila -> fila.copyInto(datos, i * dimension) }
            return Pair(datos, longArrayOf(filas.size.toLong(), dimension.toLong()))
        }

        fun sha256(bytes: ByteArray) = MessageDigest.getInstance("SHA-256").digest(bytes)
            .joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }
}
