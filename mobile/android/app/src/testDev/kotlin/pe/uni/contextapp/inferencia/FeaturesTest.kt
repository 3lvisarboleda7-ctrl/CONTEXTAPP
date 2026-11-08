package pe.uni.contextapp.inferencia

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.time.Instant
import java.time.OffsetDateTime
import kotlin.math.abs

/**
 * Paridad de `Features.kt` con `ml/contextapp_ml/features.py` (hallazgo M7, #95):
 * los 128 vectores de `ml/paridad/features_demo.json` que preparó Juan, valor
 * por valor, con error < 1e-4 (igual a 1e-4 no pasa).
 *
 *     cd mobile/android
 *     ./gradlew :app:testDevDebugUnitTest -Ptarget=lib/main_dev.dart
 */
class FeaturesTest {

    private val referencia = JSONObject(File(System.getProperty("paridad.features")!!).readText(Charsets.UTF_8))

    @Test
    fun usaLasMismasColumnasYParametros() {
        assertEquals("LTM", referencia.getString("grupo"))
        assertEquals(textos(referencia.getJSONArray("nombres")), Features.NOMBRES)

        val p = referencia.getJSONObject("parametros")
        assertEquals("America/Lima", p.getString("zona_horaria"))
        assertEquals(textos(p.getJSONArray("categorias")), Features.CATEGORIAS)
        assertEquals(textos(p.getJSONArray("actividades")), Features.ACTIVIDADES)
        assertEquals(Features.RADIO_LUGAR_M, p.getDouble("radio_lugar_m"), 0.0)
        assertEquals(Features.RADIO_TIERRA_M, p.getDouble("radio_tierra_m"), 0.0)
        assertEquals(Features.DISTANCIA_TOPE_M, p.getDouble("distancia_tope_m"), 0.0)
        assertEquals(Features.K_VECINOS, p.getInt("k_vecinos"))
        assertEquals(Features.MOVIMIENTO_VIGENTE_S, p.getInt("movimiento_vigente_s"))
        assertEquals(Features.HORAS_POR_FRANJA, p.getInt("horas_por_franja"))
    }

    @Test
    fun daLoMismoQuePythonEnTodosLosVectores() {
        val tolerancia = referencia.getDouble("tolerancia_absoluta")
        val perfiles = referencia.getJSONObject("perfiles")
        val casos = referencia.getJSONArray("casos")
        val fallos = mutableListOf<String>()
        var vectores = 0

        for (i in 0 until casos.length()) {
            val caso = casos.getJSONObject(i)
            val perfil = perfil(perfiles.getJSONObject(caso.getString("perfil_id")))
            val usos = lista(caso.getJSONArray("usos")) { uso(it) }
            val movimientos = lista(caso.getJSONArray("movimientos")) { movimiento(it) }
            val esperadas = caso.getJSONArray("variables_esperadas")
            assertEquals("${caso.getString("id")}: una fila por uso", usos.size, esperadas.length())

            usos.forEachIndexed { j, uso ->
                val obtenido = Features.variables(uso, usos, movimientos, perfil)
                val esperado = esperadas.getJSONArray(j)
                assertEquals(Features.NOMBRES.size, esperado.length())
                for (k in obtenido.indices) {
                    val error = abs(obtenido[k].toDouble() - esperado.getDouble(k))
                    if (!obtenido[k].isFinite() || error >= tolerancia) {
                        fallos += "${caso.getString("id")} uso $j ${Features.NOMBRES[k]}: " +
                            "Kotlin ${obtenido[k]}, Python ${esperado.getDouble(k)}"
                    }
                }
                vectores++
            }
        }

        assertTrue("Distintos de Python (${fallos.size}):\n" + fallos.take(20).joinToString("\n"), fallos.isEmpty())
        assertEquals(128, vectores)
    }

    private fun perfil(o: JSONObject) = Features.PerfilDueno(
        lugares = lista(o.getJSONArray("lugares")) { l ->
            val f = l.getJSONArray("frecuencia_franja")
            Features.Lugar(l.getDouble("latitud"), l.getDouble("longitud"), List(f.length()) { f.getDouble(it) })
        },
        historial = List(o.getJSONArray("historial").length()) {
            val par = o.getJSONArray("historial").getJSONArray(it)
            par.getDouble(0) to par.getDouble(1)
        },
    )

    private fun uso(o: JSONObject) = Features.Uso(
        sesionId = o.getString("sesion_id"),
        abiertaEn = instante(o.getString("abierta_en")),
        categoria = o.getString("categoria"),
        esCritica = o.getBoolean("es_critica"),
        posicionEnSesion = o.getInt("posicion_en_sesion"),
        segundosDesdeDesbloqueo = o.getLong("segundos_desde_desbloqueo"),
        categoriaAnterior = texto(o, "categoria_anterior"),
        duracionS = o.getLong("duracion_s"),
        latitud = numero(o, "latitud"),
        longitud = numero(o, "longitud"),
        actividad = texto(o, "actividad"),
    )

    private fun movimiento(o: JSONObject) = Features.Movimiento(
        cambiadoEn = instante(o.getString("cambiado_en")),
        actividad = o.getString("actividad"),
        transicion = o.getString("transicion"),
        velocidadMs = numero(o, "velocidad_ms"),
    )

    private fun instante(texto: String): Instant = OffsetDateTime.parse(texto).toInstant()

    private fun texto(o: JSONObject, clave: String) = if (o.isNull(clave)) null else o.getString(clave)

    private fun numero(o: JSONObject, clave: String) = if (o.isNull(clave)) null else o.getDouble(clave)

    private fun textos(a: JSONArray) = List(a.length()) { a.getString(it) }

    private fun <T> lista(a: JSONArray, f: (JSONObject) -> T) = List(a.length()) { f(a.getJSONObject(it)) }
}
