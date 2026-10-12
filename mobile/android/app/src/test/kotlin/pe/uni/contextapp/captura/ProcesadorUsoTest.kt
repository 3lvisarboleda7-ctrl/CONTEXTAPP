package pe.uni.contextapp.captura

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import pe.uni.contextapp.captura.TipoEvento.ACTIVITY_PAUSED
import pe.uni.contextapp.captura.TipoEvento.ACTIVITY_RESUMED
import pe.uni.contextapp.captura.TipoEvento.KEYGUARD_HIDDEN
import pe.uni.contextapp.captura.TipoEvento.KEYGUARD_SHOWN
import pe.uni.contextapp.captura.TipoEvento.SCREEN_INTERACTIVE
import pe.uni.contextapp.captura.TipoEvento.SCREEN_NON_INTERACTIVE

class ProcesadorUsoTest {

    private val launcher = "com.motorola.launcher3"
    private var siguienteId = 0
    private val procesador = ProcesadorUso(
        ignorar = { it == launcher || it == "com.android.systemui" },
        nuevoId = { "sesion-${++siguienteId}" },
    )

    private fun ev(tipo: Int, segundo: Long, paquete: String = "") = EventoSistema(tipo, paquete, segundo * 1000)

    private fun procesar(vararg eventos: EventoSistema, estado: EstadoCaptura = EstadoCaptura()) =
        procesador.procesar(estado, eventos.toList())

    private inline fun <reified T> List<Registro>.de() = filterIsInstance<T>()

    @Test
    fun `una sesion con bloqueo y dos apps`() {
        val (estado, registros) = procesar(
            ev(SCREEN_INTERACTIVE, 0),
            ev(KEYGUARD_HIDDEN, 2),
            ev(ACTIVITY_RESUMED, 5, "com.whatsapp"),
            ev(ACTIVITY_PAUSED, 65, "com.whatsapp"),
            ev(ACTIVITY_RESUMED, 66, "com.bcp.innovacxion.yapeapp"),
            ev(ACTIVITY_PAUSED, 100, "com.bcp.innovacxion.yapeapp"),
            ev(SCREEN_NON_INTERACTIVE, 110),
        )

        val usos = registros.de<UsoRegistrado>()
        assertEquals(listOf("com.whatsapp", "com.bcp.innovacxion.yapeapp"), usos.map { it.paquete })
        assertEquals(listOf(1, 2), usos.map { it.posicionEnSesion })
        assertEquals(listOf(3L, 64L), usos.map { it.segundosDesdeDesbloqueo }) // desde el desbloqueo, no el encendido
        assertEquals(listOf(60L, 34L), usos.map { it.duracionS })
        assertEquals(listOf(null, "com.whatsapp"), usos.map { it.paqueteAnterior })

        val inicio = registros.de<SesionIniciada>().single()
        assertEquals(2000L, inicio.instanteMs)
        val fin = registros.de<SesionTerminada>().single()
        assertEquals(108L, fin.duracionS)
        assertEquals(2, fin.appsAbiertas)
        assertTrue(registros.first() is SesionIniciada && registros.last() is SesionTerminada)
        assertNull(estado.sesion)
    }

    @Test
    fun `sin bloqueo de pantalla la sesion empieza al encender`() {
        val (_, registros) = procesar(
            ev(SCREEN_INTERACTIVE, 10),
            ev(ACTIVITY_RESUMED, 13, "com.whatsapp"),
            ev(SCREEN_NON_INTERACTIVE, 40),
        )
        assertEquals(10_000L, registros.de<SesionIniciada>().single().instanteMs)
        assertEquals(3L, registros.de<UsoRegistrado>().single().segundosDesdeDesbloqueo)
        assertEquals(30L, registros.de<SesionTerminada>().single().duracionS)
    }

    @Test
    fun `mirar la pantalla bloqueada no abre sesion`() {
        // Primer ciclo: todavía no se vio ningún KEYGUARD_SHOWN.
        val (_, registros) = procesar(ev(SCREEN_INTERACTIVE, 0), ev(SCREEN_NON_INTERACTIVE, 5))
        assertTrue(registros.isEmpty())
    }

    @Test
    fun `la camara del bloqueo no abre sesion`() {
        val bloqueado = EstadoCaptura(keyguardVisible = true)
        val (_, registros) = procesar(
            ev(SCREEN_INTERACTIVE, 0),
            ev(ACTIVITY_RESUMED, 1, "com.motorola.camera3"),
            ev(SCREEN_NON_INTERACTIVE, 30),
            estado = bloqueado,
        )
        assertTrue(registros.isEmpty())
    }

    @Test
    fun `otra activity de la misma app es la misma apertura`() {
        val (_, registros) = procesar(
            ev(KEYGUARD_HIDDEN, 0),
            ev(ACTIVITY_RESUMED, 1, "com.android.chrome"),
            ev(ACTIVITY_PAUSED, 10, "com.android.chrome"),
            ev(ACTIVITY_RESUMED, 10, "com.android.chrome"),
            ev(ACTIVITY_PAUSED, 50, "com.android.chrome"),
            ev(SCREEN_NON_INTERACTIVE, 51),
        )
        val uso = registros.de<UsoRegistrado>().single()
        assertEquals(49L, uso.duracionS)
    }

    @Test
    fun `volver al launcher cierra la app y no cuenta como uso`() {
        val (_, registros) = procesar(
            ev(KEYGUARD_HIDDEN, 0),
            ev(ACTIVITY_RESUMED, 1, "com.whatsapp"),
            ev(ACTIVITY_RESUMED, 20, launcher),
            ev(ACTIVITY_RESUMED, 30, "com.whatsapp"),
            ev(SCREEN_NON_INTERACTIVE, 40),
        )
        val usos = registros.de<UsoRegistrado>()
        assertEquals(listOf(19L, 10L), usos.map { it.duracionS })
        assertEquals(listOf(1, 2), usos.map { it.posicionEnSesion })
        assertTrue(usos.none { it.paquete == launcher })
    }

    @Test
    fun `una app abierta sin sesion no se registra`() {
        val (_, registros) = procesar(ev(ACTIVITY_RESUMED, 1, "com.whatsapp"), ev(ACTIVITY_PAUSED, 5, "com.whatsapp"))
        assertTrue(registros.isEmpty())
    }

    @Test
    fun `una sesion abierta sigue en el lote siguiente`() {
        val (estado1, lote1) = procesar(ev(KEYGUARD_HIDDEN, 0), ev(ACTIVITY_RESUMED, 5, "com.whatsapp"))
        assertEquals(1, lote1.size) // solo SesionIniciada: la app sigue abierta
        val (estado2, lote2) = procesar(
            ev(ACTIVITY_PAUSED, 900, "com.whatsapp"),
            ev(SCREEN_NON_INTERACTIVE, 901),
            estado = estado1,
        )
        assertEquals(895L, lote2.de<UsoRegistrado>().single().duracionS)
        assertEquals("sesion-1", lote2.de<SesionTerminada>().single().sesionId)
        assertNull(estado2.sesion)
    }

    @Test
    fun `volver a bloquear sin apagar la pantalla cierra la sesion`() {
        val (_, registros) = procesar(ev(KEYGUARD_HIDDEN, 0), ev(KEYGUARD_SHOWN, 30))
        assertEquals(30L, registros.de<SesionTerminada>().single().duracionS)
    }

    @Test
    fun `una sesion colgada por un reinicio se cierra en su ultimo evento`() {
        val (estado1, _) = procesar(
            ev(KEYGUARD_HIDDEN, 0),
            ev(ACTIVITY_RESUMED, 10, "com.whatsapp"),
            ev(ACTIVITY_PAUSED, 70, "com.whatsapp"),
        )
        // Se apagó sin SCREEN_NON_INTERACTIVE: el estado guardado sigue diciendo
        // "pantalla encendida". Horas después vuelve a encender:
        assertTrue(estado1.pantallaEncendida)
        val (estado2, registros) = procesar(ev(SCREEN_INTERACTIVE, 7200), ev(KEYGUARD_HIDDEN, 7205), estado = estado1)

        val fin = registros.de<SesionTerminada>().single()
        assertEquals("sesion-1", fin.sesionId)
        assertEquals(70L, fin.duracionS) // no 7200
        assertEquals(60L, registros.de<UsoRegistrado>().single().duracionS)
        assertEquals("sesion-2", registros.de<SesionIniciada>().single().sesionId)
        assertEquals("sesion-2", estado2.sesion?.id)
    }

    @Test
    fun `activar con el celular en uso abre la sesion en ese momento`() {
        val (estado, inicio) = procesador.iniciar(pantallaEncendida = true, bloqueado = false, instanteMs = 100_000)
        assertEquals(100_000L, inicio.de<SesionIniciada>().single().instanteMs)

        // Sin bloquear ni desbloquear, como pasó en el celular de prueba:
        val (_, registros) = procesar(
            ev(ACTIVITY_RESUMED, 105, "com.whatsapp"),
            ev(ACTIVITY_PAUSED, 125, "com.whatsapp"),
            ev(SCREEN_NON_INTERACTIVE, 130),
            estado = estado,
        )
        assertEquals(20L, registros.de<UsoRegistrado>().single().duracionS)
        assertEquals(5L, registros.de<UsoRegistrado>().single().segundosDesdeDesbloqueo)
        assertEquals("sesion-1", registros.de<SesionTerminada>().single().sesionId)
    }

    @Test
    fun `activar con la pantalla bloqueada no abre sesion`() {
        val (estado, inicio) = procesador.iniciar(pantallaEncendida = true, bloqueado = true, instanteMs = 0)
        assertTrue(inicio.isEmpty())
        assertTrue(estado.keyguardVisible)
    }

    @Test
    fun `cerrar al pausar emite lo pendiente`() {
        val (estado, _) = procesar(ev(KEYGUARD_HIDDEN, 0), ev(ACTIVITY_RESUMED, 5, "com.whatsapp"))
        val (final, registros) = procesador.cerrar(estado, 25_000)
        assertEquals(20L, registros.de<UsoRegistrado>().single().duracionS)
        assertEquals(1, registros.de<SesionTerminada>().single().appsAbiertas)
        assertNull(final.sesion)
    }
}
