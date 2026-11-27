package pe.uni.contextapp.launcher

import org.junit.Assert.assertEquals
import org.junit.Test

class CacheIconosTest {
    private val cache = CacheIconos<Int>()
    private var dibujos = 0

    private fun obtener(paquete: String, version: Long = 1) =
        cache.obtener(paquete, version) { ++dibujos }

    @Test fun reutilizaLaMismaVersion() {
        assertEquals(1, obtener("a"))
        assertEquals(1, obtener("a"))
        assertEquals(1, dibujos)
    }

    @Test fun redibujaAlCambiarLaVersion() {
        obtener("a")
        assertEquals(2, obtener("a", 2))
        assertEquals(2, obtener("a", 2))
    }

    @Test fun conservaSoloLosInstalados() {
        obtener("a")
        obtener("b")
        cache.conservarSolo(setOf("b"))
        assertEquals(2, obtener("b"))
        assertEquals(3, obtener("a"))
    }

    @Test fun separaLosPaquetes() {
        assertEquals(1, obtener("a"))
        assertEquals(2, obtener("b"))
        assertEquals(1, obtener("a"))
    }
}
