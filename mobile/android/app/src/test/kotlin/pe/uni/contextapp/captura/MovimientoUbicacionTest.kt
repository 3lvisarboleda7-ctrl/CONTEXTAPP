package pe.uni.contextapp.captura

import com.google.android.gms.location.ActivityTransition
import com.google.android.gms.location.DetectedActivity
import org.junit.Assert.assertEquals
import org.junit.Test

class MovimientoUbicacionTest {

    @Test
    fun `las actividades de Android se traducen a las del contrato`() {
        // contracts/eventos/movimiento.cambiado.v1.json y el check de 0009.
        assertEquals("quieto", MovimientoCollector.actividad(DetectedActivity.STILL))
        assertEquals("a_pie", MovimientoCollector.actividad(DetectedActivity.WALKING))
        assertEquals("a_pie", MovimientoCollector.actividad(DetectedActivity.RUNNING))
        assertEquals("en_vehiculo", MovimientoCollector.actividad(DetectedActivity.ON_BICYCLE))
        assertEquals("en_vehiculo", MovimientoCollector.actividad(DetectedActivity.IN_VEHICLE))
        assertEquals("desconocida", MovimientoCollector.actividad(DetectedActivity.TILTING))
    }

    @Test
    fun `entrar y salir de una actividad`() {
        assertEquals("entro", MovimientoCollector.transicion(ActivityTransition.ACTIVITY_TRANSITION_ENTER))
        assertEquals("salio", MovimientoCollector.transicion(ActivityTransition.ACTIVITY_TRANSITION_EXIT))
    }

    @Test
    fun `las coordenadas salen del celular con 4 decimales`() {
        // ADR 0004: ~11 m. Lo que no hace falta no sale.
        assertEquals(-12.0464, UbicacionCollector.cuatroDecimales(-12.046437891), 0.0)
        assertEquals(-77.0428, UbicacionCollector.cuatroDecimales(-77.04276), 0.0)
    }
}
