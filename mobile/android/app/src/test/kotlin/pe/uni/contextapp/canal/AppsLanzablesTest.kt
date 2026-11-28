package pe.uni.contextapp.canal

import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * Desde mobile/android:
 *     ./gradlew :app:testDevDebugUnitTest -Ptarget=lib/main_dev.dart
 */
class AppsLanzablesTest {
    private val propio = "pe.uni.contextapp.dev"

    @Test
    fun excluyeElPaquetePropioAunqueSeRepita() {
        val apps = listOf(propio to "ContextApp", "notas" to "Notas", propio to "Inicio")
        assertEquals(listOf(mapOf("paquete" to "notas", "nombre" to "Notas")),
            AppsLanzables.ordenar(apps, propio))
    }

    @Test
    fun conservaLaPrimeraEntradaPorPaquete() {
        val apps = listOf("notas" to "Notas", "notas" to "Apuntes")
        assertEquals(listOf(mapOf("paquete" to "notas", "nombre" to "Notas")),
            AppsLanzables.ordenar(apps, propio))
    }

    @Test
    fun ordenaPorNombreSinDistinguirMayusculas() {
        val apps = listOf("a" to "yape", "b" to "Notas", "c" to "banco")
        val nombres = AppsLanzables.ordenar(apps, propio).map { it.getValue("nombre") }
        assertEquals(listOf("banco", "Notas", "yape"), nombres)
    }

    @Test
    fun aceptaListaVacia() {
        assertEquals(emptyList<Map<String, String>>(), AppsLanzables.ordenar(emptyList(), propio))
    }
}
