package pe.uni.contextapp.launcher

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * `PoliticaProteccion.kt` contra los casos del motor de política en Python
 * (`backend/adaptacion/politica_vectores.json`, que genera
 * `adaptacion_svc/vectores.py`): lo que decide el launcher tiene que ser lo
 * mismo que espera el servidor, igual que la paridad de `Features.kt`.
 *
 * Se compara la acción del modo «activo», la única que el launcher aplica
 * hoy: `permitio` es abrir, `pidio_pin` es el PIN y `oculto` es ocultar. Un
 * puntaje `null` en el JSON es un `NaN` del modelo (hallazgo M4). La sombra
 * del día 1 y la pausa todavía no llegan al launcher (#66).
 *
 *     cd mobile/android
 *     ./gradlew :app:testDevDebugUnitTest -Ptarget=lib/main_dev.dart
 */
class PoliticaVectoresTest {

    private val casos = JSONObject(File(System.getProperty("politica.vectores")!!).readText(Charsets.UTF_8))
        .getJSONArray("casos")

    private fun esperado(accion: String) = when (accion) {
        "permitio" -> NivelProteccion.NORMAL
        "pidio_pin" -> NivelProteccion.PIN
        "oculto" -> NivelProteccion.OCULTA
        else -> throw IllegalArgumentException("Acción desconocida en los vectores: $accion")
    }

    @Test
    fun hayCasosDeLosTresNiveles() {
        val acciones = (0 until casos.length()).map { casos.getJSONObject(it).getJSONObject("accion").getString("activo") }
        assertEquals(42, casos.length())
        assertEquals(setOf("permitio", "pidio_pin", "oculto"), acciones.toSet())
        assertTrue("Faltan casos de puntaje nulo", (0 until casos.length()).any { casos.getJSONObject(it).isNull("puntaje") })
    }

    @Test
    fun cadaCasoDaLaMismaAccionQueEnPython() {
        val distintos = mutableListOf<String>()
        for (i in 0 until casos.length()) {
            val caso = casos.getJSONObject(i)
            val puntaje = if (caso.isNull("puntaje")) Double.NaN else caso.getDouble("puntaje")
            val umbrales = Umbrales(p95 = caso.getDouble("umbralMedio"), p99 = caso.getDouble("umbralAlto"))
            val critica = caso.getBoolean("critica")
            val esperado = esperado(caso.getJSONObject("accion").getString("activo"))
            val obtenido = PoliticaProteccion.nivel(puntaje, umbrales, critica)
            if (obtenido != esperado) {
                distintos += "caso $i (puntaje=$puntaje, umbrales=$umbrales, crítica=$critica): " +
                    "Python $esperado, Kotlin $obtenido"
            }
        }
        assertTrue("Difieren ${distintos.size} de ${casos.length()}:\n" + distintos.joinToString("\n"), distintos.isEmpty())
    }
}
