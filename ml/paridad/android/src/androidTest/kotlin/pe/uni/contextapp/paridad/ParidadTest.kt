package pe.uni.contextapp.paridad

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import androidx.test.platform.app.InstrumentationRegistry
import java.nio.FloatBuffer
import java.security.MessageDigest
import kotlin.math.abs
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

/** Ejecuta los artefactos sintéticos congelados: no necesita cuentas ni red. */
@RunWith(Parameterized::class)
class ParidadTest(private val algoritmo: String) {
    companion object {
        @JvmStatic @Parameterized.Parameters(name = "{0}")
        fun algoritmos() = listOf(
            "regresion_logistica", "arbol", "bosque", "mlp",
            "knn", "isolation_forest", "autoencoder"
        ).map { arrayOf(it) }
    }

    @Test fun coincideConPythonEn200VectoresYLotesDinamicos() {
        val instrumentacion = InstrumentationRegistry.getInstrumentation()
        val assets = instrumentacion.context.assets
        val manifiesto = assets.open("vectores_demo.json").bufferedReader().use {
            JSONObject(it.readText())
        }
        assertEquals("sintetico", manifiesto.getString("origen"))
        val entradas = manifiesto.getJSONArray("entradas")
        assertEquals(200, entradas.length())
        val referencia = manifiesto.getJSONObject("modelos").getJSONObject(algoritmo)
        val modelo = assets.open(referencia.getString("archivo")).use { it.readBytes() }
        val hash = MessageDigest.getInstance("SHA-256").digest(modelo)
            .joinToString("") { "%02x".format(it.toInt() and 255) }
        assertEquals("SHA del modelo", referencia.getString("sha256"), hash)
        val esperado = referencia.getJSONArray("puntajes_python")
        val tolerancia = manifiesto.getDouble("tolerancia_absoluta")
        val entorno = OrtEnvironment.getEnvironment()
        var maximo = 0.0
        OrtSession.SessionOptions().use { opciones ->
            opciones.setIntraOpNumThreads(1)
            opciones.setInterOpNumThreads(1)
            entorno.createSession(modelo, opciones).use { sesion ->
                for (n in listOf(200, 1, 7)) {
                    val datos = FloatArray(n * 49) { indice ->
                        entradas.getJSONArray(indice / 49).getDouble(indice % 49).toFloat()
                    }
                    OnnxTensor.createTensor(entorno, FloatBuffer.wrap(datos),
                        longArrayOf(n.toLong(), 49)).use { tensor ->
                        sesion.run(mapOf("entrada" to tensor)).use { resultados ->
                            val salida = resultados.get("puntaje").get() as OnnxTensor
                            assertArrayEquals(longArrayOf(n.toLong()), salida.info.shape)
                            val puntajes = salida.doubleBuffer
                            for (i in 0 until n) {
                                val observado = puntajes.get(i)
                                assertTrue("Puntaje no finito", observado.isFinite())
                                val error = abs(observado - esperado.getDouble(i))
                                maximo = maxOf(maximo, error)
                                assertTrue("$algoritmo fila $i: error $error", error < tolerancia)
                            }
                        }
                    }
                }
            }
        }
        val evidencia = JSONObject().put("algoritmo", algoritmo)
            .put("filas", 200).put("lotes", "200,1,7")
            .put("error_maximo_absoluto", maximo)
            .put("modelo_sha256", hash)
            .put("onnxruntime", entorno.version)
            .put("dispositivo", android.os.Build.MODEL)
            .put("api", android.os.Build.VERSION.SDK_INT)
        instrumentacion.targetContext.openFileOutput("paridad_$algoritmo.json", 0)
            .bufferedWriter().use { it.write(evidencia.toString(2)) }
        println("PARIDAD_CONTEXTAPP " + evidencia.toString())
    }
}
