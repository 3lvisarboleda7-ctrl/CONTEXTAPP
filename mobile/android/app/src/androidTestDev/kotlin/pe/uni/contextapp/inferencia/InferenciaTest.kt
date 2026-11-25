package pe.uni.contextapp.inferencia

import android.os.Build
import android.os.SystemClock
import androidx.test.platform.app.InstrumentationRegistry
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized
import kotlin.math.abs

/**
 * La inferencia dentro de la APK dev da lo mismo que Python en los 200
 * vectores de `ml/paridad/` (< 1e-4), y mide cuánto tarda una apertura.
 *
 *     cd mobile/android
 *     ./gradlew :app:connectedDevDebugAndroidTest -Ptarget=lib/main_dev.dart
 *
 * La latencia sale en logcat con la etiqueta LATENCIA_CONTEXTAPP.
 */
@RunWith(Parameterized::class)
class InferenciaTest(private val algoritmo: String) {

    companion object {
        @JvmStatic
        @Parameterized.Parameters(name = "{0}")
        fun algoritmos() = listOf(
            "regresion_logistica", "arbol", "bosque", "mlp", "knn", "isolation_forest", "autoencoder",
        ).map { arrayOf(it) }

        /** Criterio de éxito del PLAN §15: < 100 ms por inferencia en gama media. */
        private const val TOPE_MS = 100.0
    }

    private val contexto = InstrumentationRegistry.getInstrumentation().targetContext
    private val manifiesto = contexto.assets.open(Inferencia.MANIFIESTO_DEMO).bufferedReader()
        .use { JSONObject(it.readText()) }
    private val entradas = manifiesto.getJSONArray("entradas")
    private val filas = List(entradas.length()) { i ->
        val fila = entradas.getJSONArray(i)
        FloatArray(Inferencia.VARIABLES) { fila.getDouble(it).toFloat() }
    }

    @Test
    fun daLoMismoQuePythonEnLos200Vectores() {
        val esperado = manifiesto.getJSONObject("modelos").getJSONObject(algoritmo).getJSONArray("puntajes_python")
        val tolerancia = manifiesto.getDouble("tolerancia_absoluta")
        Inferencia.demo(contexto, algoritmo).use { inferencia ->
            val obtenidos = inferencia.puntajes(filas)
            assertEquals(200, obtenidos.size)
            obtenidos.forEachIndexed { i, obtenido ->
                assertTrue("$algoritmo fila $i: no es un número", obtenido.isFinite())
                val error = abs(obtenido - esperado.getDouble(i))
                assertTrue("$algoritmo fila $i: error $error", error < tolerancia)
            }
        }
    }

    @Test
    fun unaAperturaTardaPoco() {
        Inferencia.demo(contexto, algoritmo).use { inferencia ->
            inferencia.puntaje(filas[0]) // La primera ejecución prepara la sesión.
            val tiempos = filas.map { fila ->
                val inicio = SystemClock.elapsedRealtimeNanos()
                inferencia.puntaje(fila)
                (SystemClock.elapsedRealtimeNanos() - inicio) / 1e6
            }.sorted()
            val mediana = tiempos[tiempos.size / 2]
            val p95 = tiempos[(tiempos.size * 95) / 100]
            println(
                "LATENCIA_CONTEXTAPP " + JSONObject()
                    .put("algoritmo", algoritmo).put("mediana_ms", mediana).put("p95_ms", p95)
                    .put("celular", Build.MODEL).put("api", Build.VERSION.SDK_INT)
            )
            assertTrue("$algoritmo: p95 de $p95 ms", p95 < TOPE_MS)
        }
    }

    @Test
    fun rechazaUnModeloCambiado() {
        val referencia = manifiesto.getJSONObject("modelos").getJSONObject(algoritmo)
        val modelo = contexto.assets.open(referencia.getString("archivo")).use { it.readBytes() }
        modelo[modelo.size - 1] = (modelo.last() + 1).toByte()
        assertThrows(IllegalArgumentException::class.java) {
            Inferencia(modelo, referencia.getString("sha256"), Inferencia.VARIABLES).close()
        }
    }
}
