package pe.uni.contextapp.launcher

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class PoliticaProteccionTest {

    private val umbrales = Umbrales(p95 = 0.6, p99 = 0.9)

    private fun nivel(puntaje: Double, critica: Boolean = true) =
        PoliticaProteccion.nivel(puntaje, umbrales, critica)

    @Test
    fun bajoElP95SeAbre() {
        assertEquals(NivelProteccion.NORMAL, nivel(0.1))
        assertEquals(NivelProteccion.NORMAL, nivel(0.6)) // El borde todavía es del dueño.
    }

    @Test
    fun entreP95yP99PideElPin() {
        assertEquals(NivelProteccion.PIN, nivel(0.61))
        assertEquals(NivelProteccion.PIN, nivel(0.9))
    }

    @Test
    fun sobreElP99Oculta() {
        assertEquals(NivelProteccion.OCULTA, nivel(0.91))
    }

    @Test
    fun elPrimerNumeroSobreCadaUmbralYaSube() {
        // Sin holgura: el siguiente double sobre el umbral ya cambia de nivel.
        assertEquals(NivelProteccion.PIN, nivel(Math.nextUp(0.6)))
        assertEquals(NivelProteccion.OCULTA, nivel(Math.nextUp(0.9)))
    }

    @Test
    fun unPuntajeQueNoEsNumeroEsRiesgoAlto() {
        assertEquals(NivelProteccion.OCULTA, nivel(Double.NaN))
        assertEquals(NivelProteccion.OCULTA, nivel(Double.POSITIVE_INFINITY))
        assertEquals(NivelProteccion.OCULTA, nivel(Double.NEGATIVE_INFINITY))
    }

    @Test
    fun lasAppsNoCriticasSeAbrenSiempre() {
        assertEquals(NivelProteccion.NORMAL, nivel(5.0, critica = false))
        assertEquals(NivelProteccion.NORMAL, nivel(Double.NaN, critica = false))
    }

    @Test
    fun rechazaUmbralesInvalidos() {
        assertThrows(IllegalArgumentException::class.java) { Umbrales(0.9, 0.6) }
        assertThrows(IllegalArgumentException::class.java) { Umbrales(Double.NaN, 0.9) }
        // Un umbral infinito no oculta nunca: Python (umbrales.py) tampoco lo acepta.
        assertThrows(IllegalArgumentException::class.java) { Umbrales(Double.NEGATIVE_INFINITY, 0.9) }
        assertThrows(IllegalArgumentException::class.java) { Umbrales(0.6, Double.POSITIVE_INFINITY) }
    }

    @Test
    fun losNombresSonLosQueLeeDart() {
        // `values.byName` en lib/dominio/modelos/launcher.dart: otro nombre rompe el launcher.
        assertEquals(listOf("normal", "pin", "oculta"), NivelProteccion.values().map { it.nombre })
    }

    @Test
    fun sinModeloElLauncherAbreTodo() {
        // Hasta S8 no hay modelo del dueño: ninguna app se protege todavía.
        assertEquals(NivelProteccion.NORMAL, PoliticaProteccion.evaluar("com.banco", critica = true))
        assertEquals(NivelProteccion.NORMAL, PoliticaProteccion.evaluar("com.banco", critica = false))
    }
}
