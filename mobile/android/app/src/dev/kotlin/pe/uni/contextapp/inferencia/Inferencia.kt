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
 * [N, 49] (grupo LTM, en el orden de `nombres`), salida `puntaje` float64 [N],
 * y mayor puntaje es más anomalía. El puntaje se lee como Double: pasarlo a
 * Float rompe la tolerancia de 1e-4 con kNN.
 *
 * Antes de cargar un modelo se comprueba su SHA-256: un archivo cambiado o
 * corrupto no llega a ejecutarse.
 */
class Inferencia(modelo: ByteArray, shaEsperado: String) : AutoCloseable {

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

    /** El puntaje de cada fila de [filas] (cada una con [VARIABLES] valores). */
    fun puntajes(filas: List<FloatArray>): DoubleArray {
        require(filas.all { it.size == VARIABLES }) { "Cada fila lleva $VARIABLES variables" }
        val datos = FloatArray(filas.size * VARIABLES)
        filas.forEachIndexed { i, fila -> fila.copyInto(datos, i * VARIABLES) }
        OnnxTensor.createTensor(entorno, FloatBuffer.wrap(datos), longArrayOf(filas.size.toLong(), VARIABLES.toLong()))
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
            return Inferencia(modelo, referencia.getString("sha256"))
        }

        private fun sha256(bytes: ByteArray) = MessageDigest.getInstance("SHA-256").digest(bytes)
            .joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }
}
