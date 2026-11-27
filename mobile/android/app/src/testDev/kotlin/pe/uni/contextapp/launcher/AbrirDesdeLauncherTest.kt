package pe.uni.contextapp.launcher

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Qué abre `LauncherChannel.kt` (solo dev) con cada orden de Dart.
 *
 *     cd mobile/android
 *     ./gradlew :app:testDevDebugUnitTest -Ptarget=lib/main_dev.dart
 */
class AbrirDesdeLauncherTest {

    private val propio = "pe.uni.contextapp.dev"

    @Test
    fun abrirContextAppAbreLaAppMismaYNoLaQueSeTocoAntes() {
        assertEquals(Apertura(propio), paqueteParaAbrir("abrirContextApp", null, propio))
        val conArgumento = paqueteParaAbrir("abrirContextApp", "org.ejemplo.banco", propio)
        assertEquals(Apertura(propio), conArgumento)
    }

    @Test
    fun abrirAbreElPaqueteQueSeToco() {
        val banco = "org.ejemplo.banco"
        assertEquals(Apertura(banco), paqueteParaAbrir("abrir", banco, propio))
    }

    @Test
    fun lasOtrasOrdenesNoAbrenNingunPaquete() {
        for (metodo in listOf("elegirInicio", "apps", "cargarModelo", "")) {
            assertNull(metodo, paqueteParaAbrir(metodo, "org.ejemplo.banco", propio))
        }
    }

    @Test
    fun abrirSinPaqueteReconoceLaOrden() {
        assertEquals(Apertura(null), paqueteParaAbrir("abrir", null, propio))
    }

    @Test
    fun reconoceLasOrdenesDeAperturaDeDart() {
        for (metodo in listOf("abrir", "abrirContextApp", "elegirInicio")) {
            val apertura = paqueteParaAbrir(metodo, "org.ejemplo.banco", propio)
            assertEquals(metodo, metodo != "elegirInicio", apertura != null)
        }
    }

    @Test
    fun conIntentSeAbreUnaVezYResponde() {
        val abiertos = mutableListOf<String>()
        assertTrue(abrirSiHay("intent") { abiertos.add(it) })
        assertEquals(listOf("intent"), abiertos)
    }

    @Test
    fun sinIntentNoSeAbreNadaYRespondeFalso() {
        val abiertos = mutableListOf<String>()
        assertFalse(abrirSiHay<String>(null) { abiertos.add(it) })
        assertEquals(emptyList<String>(), abiertos)
    }
}
