package pe.uni.contextapp.canal

import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * La decisión de `InstaladorChannel.kt` (solo dev) antes de abrir el
 * instalador de Android.
 *
 *     cd mobile/android
 *     ./gradlew :app:testDevDebugUnitTest -Ptarget=lib/main_dev.dart
 */
class DecisionInstalacionTest {

    private val propio = "pe.uni.contextapp.dev"

    private fun decidir(
        existe: Boolean = true,
        tamano: Long = 48_000_000L,
        paquete: String? = propio,
        puedeInstalar: Boolean = true,
    ) = decidirInstalacion(existe, tamano, paquete, propio, puedeInstalar)

    @Test
    fun unaApkDeEstaAppConPermisoSeInstala() {
        assertEquals(DecisionInstalacion.INSTALAR, decidir())
    }

    @Test
    fun sinArchivoOVacioEsError() {
        assertEquals(DecisionInstalacion.ERROR, decidir(existe = false))
        assertEquals(DecisionInstalacion.ERROR, decidir(tamano = 0L))
        assertEquals(DecisionInstalacion.ERROR, decidir(existe = false, puedeInstalar = false))
    }

    @Test
    fun unaApkDeOtraAppNoSeInstalaNunca() {
        assertEquals(DecisionInstalacion.OTRA_APP, decidir(paquete = "com.otra.app"))
        // Tampoco la de recolección: se instala aparte y tiene otro paquete.
        assertEquals(DecisionInstalacion.OTRA_APP, decidir(paquete = "pe.uni.contextapp"))
        // Un archivo que Android no puede leer como APK.
        assertEquals(DecisionInstalacion.OTRA_APP, decidir(paquete = null))
        // Aunque falte el permiso: primero se descarta la APK ajena.
        assertEquals(DecisionInstalacion.OTRA_APP, decidir(paquete = "com.otra.app", puedeInstalar = false))
    }

    @Test
    fun sinPermisoSePideAntesDeAbrirElInstalador() {
        assertEquals(DecisionInstalacion.SIN_PERMISO, decidir(puedeInstalar = false))
    }

    @Test
    fun lasRespuestasSonLasQueEntiendeDart() {
        // lib/datos/nativo/instalador.dart: 'abierto', 'sin_permiso' y lo demás es error.
        assertEquals("abierto", respuestaParaDart(DecisionInstalacion.INSTALAR, abrioInstalador = true))
        assertEquals("error", respuestaParaDart(DecisionInstalacion.INSTALAR, abrioInstalador = false))
        assertEquals("sin_permiso", respuestaParaDart(DecisionInstalacion.SIN_PERMISO, abrioInstalador = false))
        assertEquals("error", respuestaParaDart(DecisionInstalacion.ERROR, abrioInstalador = false))
        assertEquals("otra_app", respuestaParaDart(DecisionInstalacion.OTRA_APP, abrioInstalador = false))
    }
}
