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

    private val momento = Momento(60_000, estado, contexto, ubicacionPermitida = true)

    @Test
    fun `calcula con el estado y la copia corta, y sin modelo del dueno no hay version`() {
        var vista: FloatArray? = null

        val evaluacion = MotorLauncher.calcular(pedido, momento) { vista = it; 0.97 }

        assertEquals(0.97, evaluacion.puntaje!!, 0.0)
        assertEquals(NivelProteccion.NORMAL, evaluacion.nivel)
        assertNull(evaluacion.modeloVersion)
        assertFalse(evaluacion.conModeloDelDueno)
        assertEquals(3, evaluacion.posicionEnSesion)
        assertEquals("billetera", evaluacion.categoria)
        assertEquals(-12.0464, evaluacion.latitud!!, 0.0)
        assertEquals(-77.0428, evaluacion.longitud!!, 0.0)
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
        val evaluacion = MotorLauncher.calcular(pedido, momento.copy(contexto = ContextoReciente())) { 0.1 }

        assertFalse(evaluacion.conUbicacion)
        assertNull(evaluacion.longitud)
        // Con una sola coordenada tampoco hay ubicación.
        assertFalse(Evaluacion(NivelProteccion.NORMAL, null, longitud = -77.0).conUbicacion)
        assertFalse(Evaluacion(NivelProteccion.NORMAL, null, latitud = -12.0).conUbicacion)
        assertEquals(3, evaluacion.posicionEnSesion)
    }

    @Test
    fun `sin el consentimiento de ubicacion, la ubicacion no sale aunque este en la copia`() {
        val evaluacion = MotorLauncher.calcular(pedido, momento.copy(ubicacionPermitida = false)) { 0.1 }

        assertNull(evaluacion.latitud)
        assertNull(evaluacion.longitud)
    }

    @Test
    fun `la actividad es la que vio el modelo`() {
        val conMovimiento = momento.copy(
            contexto = contexto.copy(
                movimientos = listOf(
                    pe.uni.contextapp.buffer.MovimientoReciente(40_000, "quieto", "entro"),
                    pe.uni.contextapp.buffer.MovimientoReciente(50_000, "en_vehiculo", "entro"),
                ),
            ),
        )

        assertEquals("en_vehiculo", MotorLauncher.calcular(pedido, conMovimiento) { 0.1 }.actividad)
        // Sin el consentimiento de movimiento, lo de la copia corta no sale.
        assertEquals("desconocida", MotorLauncher.calcular(pedido, conMovimiento.copy(movimientoPermitido = false)) { 0.1 }.actividad)
        assertEquals("desconocida", MotorLauncher.calcular(pedido, momento) { 0.1 }.actividad)
        for (a in Features.ACTIVIDADES) {
            val v = FloatArray(Features.NOMBRES.size).also { it[Features.NOMBRES.indexOf("mov_$a")] = 1f }
            assertEquals(a, MotorLauncher.actividad(v))
        }
        assertEquals("desconocida", MotorLauncher.actividad(FloatArray(Features.NOMBRES.size)))
    }

    @Test
    fun `al canal - un puntaje no finito va como nulo y lo demas tal cual`() {
        val e = Evaluacion(
            NivelProteccion.PIN, Double.NaN, modeloVersion = "v3", categoria = "banca", actividad = "a_pie",
            latitud = -12.1, longitud = -77.1, latenciaMs = 4,
        )

        assertEquals(
            mapOf(
                "nivel" to "pin", "puntaje" to null, "modeloVersion" to "v3", "categoria" to "banca",
                "actividad" to "a_pie", "latitud" to -12.1, "longitud" to -77.1, "latenciaMs" to 4L,
            ),
            e.aMapa(),
        )
        assertNull(e.copy(puntaje = Double.POSITIVE_INFINITY).aMapa()["puntaje"])
        assertEquals(1.5, e.copy(puntaje = 1.5).aMapa()["puntaje"])
        assertTrue(e.conModeloDelDueno)
    }

    @Test
    fun `una no critica se abre sin capturar ni correr el modelo`() {
        val pasos = mutableListOf<String>()

        val evaluacion = MotorLauncher.recorrer(
            pedido.copy(critica = false),
            capturar = { pasos += "capturar" },
            leer = { pasos += "leer"; momento },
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
            leer = { pasos += "leer"; momento },
            modelo = { pasos += "modelo"; 0.5 },
            relojNs = { 0L },
        )

        assertEquals(listOf("capturar", "leer", "modelo"), pasos)
        assertEquals(MotorLauncher.calcular(pedido, momento) { 0.5 }, evaluacion)
    }

    @Test
    fun `una falla del recorrido abre la app sin evaluacion que enviar, y queda registrada`() {
        val registradas = mutableListOf<Throwable>()

        val evaluacion = MotorLauncher.evaluacionSegura({ registradas += it }) { throw IllegalStateException("sin ONNX") }

        assertEquals(MotorLauncher.SIN_MODELO, evaluacion)
        assertEquals(listOf("sin ONNX"), registradas.map { it.message })
        // Sin falla, la evaluación pasa tal cual y no se registra nada.
        val buena = Evaluacion(NivelProteccion.PIN, 2.0, modeloVersion = "v1")
        assertEquals(buena, MotorLauncher.evaluacionSegura({ registradas += it }) { buena })
        assertEquals(1, registradas.size)

        // ONNX sin su librería nativa lanza errores de enlace, no excepciones.
        assertEquals(MotorLauncher.SIN_MODELO, MotorLauncher.evaluacionSegura({ registradas += it }) { throw UnsatisfiedLinkError("libonnxruntime") })
        assertEquals(MotorLauncher.SIN_MODELO, MotorLauncher.evaluacionSegura({ registradas += it }) { throw ExceptionInInitializerError("OrtEnvironment") })
        assertEquals(3, registradas.size)
    }

    @Test
    fun `el momento pregunta por el consentimiento de ubicacion`() {
        val preguntados = mutableListOf<String>()

        val sin = Momento.desde(60_000, estado, contexto) { preguntados += it; false }
        val soloUbicacion = Momento.desde(60_000, estado, contexto) { it == "ubicacion" }
        val soloMovimiento = Momento.desde(60_000, estado, contexto) { it == "movimiento" }

        assertEquals(listOf("ubicacion", "movimiento"), preguntados)
        assertEquals(Momento(60_000, estado, contexto, ubicacionPermitida = false, movimientoPermitido = false), sin)
        assertEquals(Momento(60_000, estado, contexto, ubicacionPermitida = true, movimientoPermitido = false), soloUbicacion)
        assertEquals(Momento(60_000, estado, contexto, ubicacionPermitida = false, movimientoPermitido = true), soloMovimiento)
    }

    @Test
    fun `la latencia va de antes de capturar a despues del modelo`() {
        val tiempos = ArrayDeque(listOf(1_000_000L, 8_600_000L))
        val pasos = mutableListOf<String>()

        val evaluacion = MotorLauncher.recorrer(
            pedido,
            capturar = { pasos += "capturar" },
            leer = { momento },
            modelo = { pasos += "modelo"; 0.5 },
            relojNs = { pasos += "reloj"; tiempos.removeFirst() },
        )

        assertEquals(8L, evaluacion.latenciaMs) // 7,6 ms redondeados
        assertEquals(listOf("reloj", "capturar", "modelo", "reloj"), pasos)
    }

    @Test
    fun `el canal lee el pedido, evalua y siempre responde un mapa`() {
        val buena = Evaluacion(NivelProteccion.PIN, 2.0, modeloVersion = "v1", latenciaMs = 3)
        val args = mapOf("paquete" to yape, "critica" to true, "categorias" to mapOf(yape to "billetera"), "criticas" to listOf(yape))
        var recibido: MotorLauncher.Pedido? = null

        assertEquals(buena.aMapa(), MotorLauncher.atender(args) { recibido = it; buena })
        assertEquals(MotorLauncher.Pedido(yape, true, mapOf(yape to "billetera"), setOf(yape)), recibido)

        // Un pedido mal formado también responde, sin llegar al motor.
        for (malo in listOf(mapOf("critica" to true), mapOf("paquete" to 5))) {
            val registradas = mutableListOf<Throwable>()
            assertEquals(MotorLauncher.SIN_MODELO.aMapa(), MotorLauncher.atender(malo, { registradas += it }) { buena })
            assertEquals(1, registradas.size)
        }

        val fallida = MotorLauncher.atender(args) { throw IllegalStateException("x") }
        assertEquals(MotorLauncher.SIN_MODELO.aMapa(), fallida)
        assertNull(fallida["modeloVersion"])
        assertEquals("normal", fallida["nivel"])
    }

    @Test
    fun `sin modelo para una no critica`() {
        assertNull(MotorLauncher.SIN_MODELO.puntaje)
        assertNull(MotorLauncher.SIN_MODELO.modeloVersion)
        assertEquals(NivelProteccion.NORMAL, MotorLauncher.SIN_MODELO.nivel)
    }
}
