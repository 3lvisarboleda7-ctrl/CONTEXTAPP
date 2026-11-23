package pe.uni.contextapp.launcher

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import pe.uni.contextapp.buffer.ContextoReciente
import pe.uni.contextapp.buffer.PuntoReciente
import pe.uni.contextapp.buffer.UsoReciente
import pe.uni.contextapp.captura.AppEnPrimerPlano
import pe.uni.contextapp.captura.EstadoCaptura
import pe.uni.contextapp.captura.SesionAbierta
import pe.uni.contextapp.inferencia.Features

class MotorLauncherTest {

    private val yape = "com.bcp.innovacxion.yapeapp"
    private val whatsapp = "com.whatsapp"

    @Test
    fun `lee los argumentos del canal`() {
        val pedido = MotorLauncher.Pedido.desde(
            mapOf(
                "paquete" to yape,
                "critica" to true,
                "categorias" to mapOf(yape to "billetera", whatsapp to "mensajeria"),
                "criticas" to listOf(yape),
            ),
        )

        assertEquals(MotorLauncher.Pedido(yape, true, mapOf(yape to "billetera", whatsapp to "mensajeria"), setOf(yape)), pedido)
    }

    @Test
    fun `argumentos faltantes o raros no rompen el pedido`() {
        assertEquals(
            MotorLauncher.Pedido(yape, false, emptyMap(), emptySet()),
            MotorLauncher.Pedido.desde(mapOf("paquete" to yape)),
        )
        assertEquals(
            MotorLauncher.Pedido(yape, false, mapOf(yape to "billetera"), setOf(whatsapp)),
            MotorLauncher.Pedido.desde(
                mapOf(
                    "paquete" to yape,
                    "critica" to "si",
                    "categorias" to mapOf(yape to "billetera", whatsapp to 3, 4 to "otro"),
                    "criticas" to listOf(whatsapp, 5, null),
                ),
            ),
        )
    }

    private val estado = EstadoCaptura(
        pantallaEncendida = true,
        sesion = SesionAbierta("s1", inicioMs = 0, ultimoMs = 50_000, aperturas = 1, app = AppEnPrimerPlano(whatsapp, 20_000)),
    )
    private val contexto = ContextoReciente(
        ubicaciones = listOf(PuntoReciente(55_000, -12.0464, -77.0428, 10.0)),
        usos = listOf(UsoReciente("s1", 5_000, "org.ejemplo.notas", 10, 1)),
    )
    private val pedido = MotorLauncher.Pedido(yape, true, mapOf(yape to "billetera", whatsapp to "mensajeria"), setOf(yape))

    @Test
    fun `calcula con el estado y la copia corta, y el nivel sigue en normal sin modelo del dueno`() {
        var vista: FloatArray? = null

        val evaluacion = MotorLauncher.calcular(pedido, 60_000, estado, contexto) { vista = it; 0.97 }

        assertEquals(0.97, evaluacion.puntaje!!, 0.0)
        assertEquals(NivelProteccion.NORMAL, evaluacion.nivel)
        assertFalse(evaluacion.conModeloDelDueno)
        assertEquals(3, evaluacion.posicionEnSesion)
        assertTrue(evaluacion.conUbicacion)

        // El modelo recibe las 49 variables de esta apertura.
        val v = vista!!
        assertEquals(Features.NOMBRES.size, v.size)
        val esperado = pe.uni.contextapp.inferencia.ContextoMomento.armar(yape, 60_000, estado, contexto, pedido.categorias, pedido.criticas)
            .let { Features.variables(it.uso, it.previos, it.movimientos, Features.PerfilDueno(emptyList(), emptyList())) }
        assertEquals(esperado.toList(), v.toList())
    }

    @Test
    fun `sin ubicacion vigente lo dice`() {
        val evaluacion = MotorLauncher.calcular(pedido, 60_000, estado, ContextoReciente()) { 0.1 }

        assertFalse(evaluacion.conUbicacion)
        assertEquals(3, evaluacion.posicionEnSesion)
    }

    @Test
    fun `una no critica se abre sin capturar ni correr el modelo`() {
        val pasos = mutableListOf<String>()

        val evaluacion = MotorLauncher.recorrer(
            pedido.copy(critica = false),
            capturar = { pasos += "capturar" },
            leer = { pasos += "leer"; Triple(60_000L, estado, contexto) },
            modelo = { pasos += "modelo"; 0.5 },
        )

        assertEquals(MotorLauncher.SIN_MODELO, evaluacion)
        assertEquals(emptyList<String>(), pasos)
    }

    @Test
    fun `una critica captura antes de leer y despues corre el modelo`() {
        val pasos = mutableListOf<String>()

        val evaluacion = MotorLauncher.recorrer(
            pedido,
            capturar = { pasos += "capturar" },
            leer = { pasos += "leer"; Triple(60_000L, estado, contexto) },
            modelo = { pasos += "modelo"; 0.5 },
        )

        assertEquals(listOf("capturar", "leer", "modelo"), pasos)
        assertEquals(MotorLauncher.calcular(pedido, 60_000, estado, contexto) { 0.5 }, evaluacion)
    }

    @Test
    fun `una falla del recorrido abre la app y queda registrada`() {
        val registradas = mutableListOf<Throwable>()

        val nivel = MotorLauncher.nivelSeguro({ registradas += it }) { throw IllegalStateException("sin ONNX") }

        assertEquals(NivelProteccion.NORMAL, nivel)
        assertEquals(listOf("sin ONNX"), registradas.map { it.message })
        // Sin falla, el nivel pasa tal cual y no se registra nada.
        assertEquals(NivelProteccion.PIN, MotorLauncher.nivelSeguro({ registradas += it }) { NivelProteccion.PIN })
        assertEquals(1, registradas.size)

        // ONNX sin su librería nativa lanza errores de enlace, no excepciones.
        assertEquals(NivelProteccion.NORMAL, MotorLauncher.nivelSeguro({ registradas += it }) { throw UnsatisfiedLinkError("libonnxruntime") })
        assertEquals(NivelProteccion.NORMAL, MotorLauncher.nivelSeguro({ registradas += it }) { throw ExceptionInInitializerError("OrtEnvironment") })
        assertEquals(3, registradas.size)
    }

    @Test
    fun `sin modelo para una no critica`() {
        assertNull(MotorLauncher.SIN_MODELO.puntaje)
        assertEquals(NivelProteccion.NORMAL, MotorLauncher.SIN_MODELO.nivel)
    }
}
