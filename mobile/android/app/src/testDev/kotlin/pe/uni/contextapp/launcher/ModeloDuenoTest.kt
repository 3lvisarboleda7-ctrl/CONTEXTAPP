package pe.uni.contextapp.launcher

import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import pe.uni.contextapp.inferencia.Features
import pe.uni.contextapp.inferencia.Inferencia
import java.io.File

class ModeloDuenoTest {

    private val perfil = """{"lugares":[{"latitud":-12.0464,"longitud":-77.0428,"frecuencia_franja":[0.1,0.2,0.3,0.4]}],
        "historial":[[-12.0464,-77.0428],[-12.05,-77.05]]}""".toByteArray()

    private fun args(vararg cambios: Pair<String, Any?>) = mapOf(
        "id" to "id-1", "version" to "v7", "grupo" to "LTM", "umbralMedio" to 1.0, "umbralAlto" to 2,
        "onnx" to byteArrayOf(1, 2, 3), "sha256" to "abc", "perfil" to perfil, "sha256Perfil" to Inferencia.sha256(perfil),
    ) + cambios

    private class Abierto {
        var veces = 0
        var cerrado = 0
        var recibido: Triple<List<Byte>, String, Int>? = null
        var visto: FloatArray? = null
        val abrir: (ByteArray, String, Int) -> Pair<(FloatArray) -> Double, () -> Unit> = { onnx, sha, d ->
            veces++
            recibido = Triple(onnx.toList(), sha, d)
            Pair({ v -> visto = v; 0.5 }, { cerrado++ })
        }
    }

    @Test
    fun `arma el modelo con lo que manda Dart`() {
        val abierto = Abierto()

        val m = ModeloDueno.desde(args(), abierto.abrir)

        assertEquals("id-1", m.id)
        assertEquals("v7", m.version)
        assertEquals(Umbrales(1.0, 2.0), m.umbrales)
        assertEquals(Triple(listOf<Byte>(1, 2, 3), "abc", 49), abierto.recibido)
        assertEquals(
            Features.PerfilDueno(
                listOf(Features.Lugar(-12.0464, -77.0428, listOf(0.1, 0.2, 0.3, 0.4))),
                listOf(-12.0464 to -77.0428, -12.05 to -77.05),
            ),
            m.perfil,
        )
        m.close()
        assertEquals(1, abierto.cerrado)
    }

    @Test
    fun `cada grupo recibe sus primeras columnas`() {
        val completas = FloatArray(Features.NOMBRES.size) { it.toFloat() }
        for ((grupo, d) in mapOf("T" to 39, "LT" to 44, "LTM" to 49)) {
            val abierto = Abierto()
            val m = ModeloDueno.desde(args("grupo" to grupo), abierto.abrir)
            assertEquals(0.5, m.puntaje(completas), 0.0)
            assertArrayEquals(FloatArray(d) { it.toFloat() }, abierto.visto!!, 0f)
            assertEquals(d, abierto.recibido!!.third)
            // Un LT sin su perfil diría «lejos de sus lugares» (#172).
            assertEquals(if (grupo == "T") 0 else 1, m.perfil.lugares.size)
        }
        // Donde empiezan la ubicación y el movimiento: si features.py cambia de orden, no vale recortar.
        assertEquals("tiene_ubicacion", Features.NOMBRES[39])
        assertEquals("mov_quieto", Features.NOMBRES[44])
    }

    @Test
    fun `un modelo T no necesita perfil`() {
        val m = ModeloDueno.desde(args("grupo" to "T", "perfil" to null, "sha256Perfil" to null), Abierto().abrir)

        assertEquals(Features.PerfilDueno(emptyList(), emptyList()), m.perfil)
    }

    @Test
    fun `lo que no cuadra no se carga, ni abre la sesion de ONNX`() {
        fun roto(texto: String) = texto.toByteArray().let { arrayOf("perfil" to it, "sha256Perfil" to Inferencia.sha256(it)) }
        val malos = listOf(
            args("grupo" to "X"),
            args("grupo" to null),
            args("umbralAlto" to 0.5),
            args("umbralMedio" to Double.NaN),
            args("umbralMedio" to null),
            args("version" to null),
            args("id" to null),
            args("perfil" to null),
            args("sha256Perfil" to "0".repeat(64)),
            args(*roto("{}")),
            args(*roto("no es json")),
            args(*roto("""{"lugares":[{"latitud":1,"longitud":2,"frecuencia_franja":[1,1,1]}],"historial":[]}""")),
            args(*roto("""{"lugares":[],"historial":[[1]]}""")),
            args(*roto("""{"lugares":[],"historial":[[1,2,3]]}""")),
        )
        for (malo in malos) {
            val abierto = Abierto()
            assertTrue("$malo", MotorLauncher.intentar { ModeloDueno.desde(malo, abierto.abrir) } is Exception)
            assertEquals("$malo", 0, abierto.veces)
        }
        assertThrows(IllegalArgumentException::class.java) { ModeloDueno.desde(args("version" to " "), Abierto().abrir) }
    }

    private fun modelo(id: String, cerrar: () -> Unit = {}) =
        ModeloDueno(id, "v1", Umbrales(1.0, 2.0), Features.PerfilDueno(emptyList(), emptyList()), 49, { 0.0 }, cerrar)

    @Test
    fun `al cambiar de modelo cierra el anterior antes de abrir el nuevo`() {
        val pasos = mutableListOf<String>()
        val cargado = ModeloCargado()
        cargado.cambiar { modelo("a") { pasos += "cierra a" } }

        cargado.cambiar { pasos += "abre b"; modelo("b") { pasos += "cierra b" } }
        assertEquals("b", cargado.actual!!.id)
        cargado.cambiar { null }

        assertEquals(listOf("cierra a", "abre b", "cierra b"), pasos)
        assertEquals(null, cargado.actual)
    }

    @Test
    fun `carga con los argumentos del canal, y sin ellos lo quita`() {
        val abierto = Abierto()
        val cargado = ModeloCargado()

        cargado.cargar(args(), abierto.abrir)
        assertEquals("id-1", cargado.actual!!.id)
        cargado.cargar(null, abierto.abrir)

        assertEquals(null, cargado.actual)
        assertEquals(1, abierto.cerrado)
    }

    @Test
    fun `si el nuevo no carga, o el anterior no cierra, no queda ninguno`() {
        val cargado = ModeloCargado()
        cargado.cambiar { modelo("a") }
        assertThrows(IllegalStateException::class.java) { cargado.cambiar { error("roto") } }
        assertEquals(null, cargado.actual)

        cargado.cambiar { modelo("a") { error("no cierra") } }
        assertThrows(IllegalStateException::class.java) { cargado.cambiar { modelo("b") } }
        assertEquals(null, cargado.actual)
    }

    @Test
    fun `el tensor lleva la dimension del grupo`() {
        for (d in listOf(39, 44, 49)) {
            val (datos, forma) = Inferencia.tensor(listOf(FloatArray(d) { 1f }, FloatArray(d) { 2f }), d)
            assertArrayEquals(longArrayOf(2, d.toLong()), forma)
            assertArrayEquals(FloatArray(2 * d) { if (it < d) 1f else 2f }, datos, 0f)
            assertThrows(IllegalArgumentException::class.java) { Inferencia.tensor(listOf(FloatArray(d + 1)), d) }
        }
    }

    @Test
    fun `lee los mismos perfiles que la paridad`() {
        val perfiles = JSONObject(File(System.getProperty("paridad.features")!!).readText(Charsets.UTF_8)).getJSONObject("perfiles")
        var lugares = 0
        for (clave in perfiles.keys()) {
            val bytes = perfiles.getJSONObject(clave).toString().toByteArray()
            val p = ModeloDueno.perfil(bytes, Inferencia.sha256(bytes))
            assertEquals(perfiles.getJSONObject(clave).getJSONArray("historial").length(), p.historial.size)
            lugares += p.lugares.size
        }
        assertTrue(lugares > 0)
    }
}
