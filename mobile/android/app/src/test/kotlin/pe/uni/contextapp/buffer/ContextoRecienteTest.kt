package pe.uni.contextapp.buffer

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ContextoRecienteTest {

    private val minuto = 60_000L
    private val ahora = 100 * minuto

    @Test
    fun `poda lo que tiene mas de 30 min y deja el borde`() {
        val c = ContextoReciente()
            .conUbicacion(PuntoReciente(ahora - 31 * minuto, -12.0, -77.0), ahora)
            .conUbicacion(PuntoReciente(ahora - 30 * minuto, -12.1, -77.1), ahora)
            .conMovimiento(MovimientoReciente(ahora - 31 * minuto, "quieto", "salio"), ahora)
            .conMovimiento(MovimientoReciente(ahora - minuto, "caminando", "entro"), ahora)

        assertEquals(listOf(-12.1), c.ubicaciones.map { it.latitud })
        assertEquals(listOf("caminando"), c.movimientos.map { it.actividad })

        // El borde de 30 min también vale para el movimiento.
        val borde = ContextoReciente()
            .conMovimiento(MovimientoReciente(ahora - 30 * minuto - 1, "quieto", "entro"), ahora)
            .conMovimiento(MovimientoReciente(ahora - 30 * minuto, "vehiculo", "entro"), ahora)
        assertEquals(listOf("vehiculo"), borde.movimientos.map { it.actividad })
    }

    @Test
    fun `ordena por instante aunque lleguen desordenados`() {
        val c = ContextoReciente()
            .conUbicacion(PuntoReciente(ahora - minuto, -12.2, -77.2), ahora)
            .conUbicacion(PuntoReciente(ahora - 5 * minuto, -12.1, -77.1), ahora)

        assertEquals(listOf(ahora - 5 * minuto, ahora - minuto), c.ubicaciones.map { it.instanteMs })
    }

    @Test
    fun `de las apps solo queda la sesion mas reciente`() {
        val c = ContextoReciente()
            .conUsos(listOf(UsoReciente("s1", ahora - 3 * minuto, "a", 10, 1)), ahora)
            .conUsos(listOf(UsoReciente("s1", ahora - 2 * minuto, "b", 10, 2)), ahora)

        assertEquals(listOf("a", "b"), c.usos.map { it.paquete })

        val nueva = c.conUsos(listOf(UsoReciente("s2", ahora - minuto, "c", 5, 1)), ahora)
        assertEquals(listOf("c"), nueva.usos.map { it.paquete })

        // Un lote vacío no borra nada.
        assertEquals(nueva, nueva.conUsos(emptyList(), ahora))

        // El movimiento que llega del buffer se suma al que ya había.
        val conMovimiento = ContextoReciente(movimientos = listOf(MovimientoReciente(ahora - 2 * minuto, "quieto", "entro")))
            .conRegistros(listOf(registro("movimiento.cambiado", ahora - minuto, """{"actividad":"caminando","transicion":"entro"}""")), ahora)
        assertEquals(listOf("quieto", "caminando"), conMovimiento.movimientos.map { it.actividad })

        // En un mismo lote cuenta la sesión de la última app, la más reciente.
        val lote = ContextoReciente().conUsos(
            listOf(UsoReciente("s1", ahora - 2 * minuto, "a", 1, 1), UsoReciente("s2", ahora - minuto, "b", 1, 1)),
            ahora,
        )
        assertEquals(listOf("s2"), lote.usos.map { it.sesionId })
    }

    @Test
    fun `una sesion larga conserva todas sus apps, en orden de posicion`() {
        // El modelo cuenta las críticas de toda la sesión: cortar las primeras cambiaría el número.
        val dia = 24 * 60 * minuto
        val muchas = (250 downTo 1).map { UsoReciente("s", ahora - dia - it * minuto, "p$it", 1, it) }

        val c = ContextoReciente().conUsos(muchas, ahora).podado(ahora)

        assertEquals((1..250).toList(), c.usos.map { it.posicionEnSesion })
    }

    @Test
    fun `ida y vuelta por json`() {
        val c = ContextoReciente(
            ubicaciones = listOf(PuntoReciente(1, -12.0464, -77.0428, 12.5), PuntoReciente(4, -12.0465, -77.0429)),
            movimientos = listOf(MovimientoReciente(2, "vehiculo", "entro")),
            usos = listOf(UsoReciente("s", 3, "com.whatsapp", 60, 1)),
        )

        assertEquals(c, ContextoReciente.desdeJson(c.aJson().toString()))
    }

    private fun registro(tipo: String, instante: Long, datos: String) = RegistroGuardado(tipo, instante, JSONObject(datos))

    @Test
    fun `toma del buffer las ubicaciones, el movimiento y las apps, con los mismos datos que se envian`() {
        val c = ContextoReciente().conRegistros(
            listOf(
                registro("sesion.iniciada", ahora - 9 * minuto, """{"sesionId":"s1"}"""),
                registro("ubicacion.muestreada", ahora - 8 * minuto, """{"latitud":-12.0464,"longitud":-77.0428,"precisionM":15.2}"""),
                registro("ubicacion.muestreada", ahora - 7 * minuto, """{"latitud":-12.1,"longitud":-77.1}"""),
                registro("movimiento.cambiado", ahora - 6 * minuto, """{"actividad":"caminando","transicion":"salio"}"""),
                registro(
                    "uso.registrado", ahora - 5 * minuto,
                    """{"sesionId":"s1","paquete":"com.whatsapp","categoriaAndroid":-1,"duracionS":42,"posicionEnSesion":3,"segundosDesdeDesbloqueo":9,"paqueteAnterior":null}""",
                ),
                registro("sesion.terminada", ahora - 4 * minuto, """{"sesionId":"s1","duracionS":60,"appsAbiertas":3}"""),
            ),
            ahora,
        )

        assertEquals(
            listOf(PuntoReciente(ahora - 8 * minuto, -12.0464, -77.0428, 15.2), PuntoReciente(ahora - 7 * minuto, -12.1, -77.1, null)),
            c.ubicaciones,
        )
        assertEquals(listOf(MovimientoReciente(ahora - 6 * minuto, "caminando", "salio")), c.movimientos)
        assertEquals(listOf(UsoReciente("s1", ahora - 5 * minuto, "com.whatsapp", 42, 3)), c.usos)
    }

    @Test
    fun `del buffer - un registro mal formado se salta sin perder los demas, y se poda`() {
        val antes = ContextoReciente(ubicaciones = listOf(PuntoReciente(ahora - 2 * minuto, -12.0, -77.0)))
        val c = antes.conRegistros(
            listOf(
                registro("ubicacion.muestreada", ahora - minuto, """{"latitud":-12.2}"""),
                registro("movimiento.cambiado", ahora - minuto, """{"actividad":"quieto"}"""),
                registro("uso.registrado", ahora - minuto, """{"paquete":"x"}"""),
                registro("ubicacion.muestreada", ahora - 31 * minuto, """{"latitud":-12.3,"longitud":-77.3}"""),
                registro("ubicacion.muestreada", ahora, """{"latitud":-12.4,"longitud":-77.4}"""),
            ),
            ahora,
        )

        assertEquals(listOf(-12.0, -12.4), c.ubicaciones.map { it.latitud })
        assertEquals(emptyList<MovimientoReciente>(), c.movimientos)
        assertEquals(emptyList<UsoReciente>(), c.usos)
        assertNull(c.ubicaciones.last().precisionM)
    }

    @Test
    fun `lo guardado se poda tambien al leer, y sin nada guardado esta vacio`() {
        val texto = ContextoReciente(
            ubicaciones = listOf(PuntoReciente(ahora - 40 * minuto, -12.0, -77.0), PuntoReciente(ahora - minuto, -12.1, -77.1)),
        ).aJson().toString()

        assertEquals(listOf(-12.1), ContextoReciente.leido(texto, ahora).ubicaciones.map { it.latitud })
        assertEquals(ContextoReciente(), ContextoReciente.leido(null, ahora))
    }

    @Test
    fun `lo que se guarda suma los registros nuevos a lo que habia, podado a ahora`() {
        val antes = ContextoReciente(
            ubicaciones = listOf(PuntoReciente(ahora - 40 * minuto, -12.0, -77.0), PuntoReciente(ahora - 2 * minuto, -12.1, -77.1)),
        ).aJson().toString()
        val nuevo = registro("ubicacion.muestreada", ahora - minuto, """{"latitud":-12.2,"longitud":-77.2}""")

        val despues = ContextoReciente.desdeJson(ContextoReciente.guardado(antes, listOf(nuevo), ahora))

        assertEquals(listOf(-12.1, -12.2), despues.ubicaciones.map { it.latitud })
        assertEquals(listOf(-12.2), ContextoReciente.desdeJson(ContextoReciente.guardado(null, listOf(nuevo), ahora)).ubicaciones.map { it.latitud })
    }

    @Test
    fun `un texto danado empieza de cero sin lanzar`() {
        assertEquals(ContextoReciente(), ContextoReciente.desdeJson("{no es json"))
        assertEquals(ContextoReciente(), ContextoReciente.desdeJson("""{"usos":[{"sesionId":"s"}]}"""))
        assertEquals(ContextoReciente(), ContextoReciente.desdeJson("{}"))
    }
}
