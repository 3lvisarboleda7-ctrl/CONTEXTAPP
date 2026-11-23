package pe.uni.contextapp.inferencia

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import pe.uni.contextapp.buffer.ContextoReciente
import pe.uni.contextapp.buffer.MovimientoReciente
import pe.uni.contextapp.buffer.PuntoReciente
import pe.uni.contextapp.buffer.UsoReciente
import pe.uni.contextapp.captura.EstadoCaptura
import pe.uni.contextapp.captura.EventoSistema
import pe.uni.contextapp.captura.ProcesadorUso
import pe.uni.contextapp.captura.TipoEvento.ACTIVITY_PAUSED
import pe.uni.contextapp.captura.TipoEvento.ACTIVITY_RESUMED
import pe.uni.contextapp.captura.TipoEvento.KEYGUARD_HIDDEN
import pe.uni.contextapp.captura.TipoEvento.SCREEN_INTERACTIVE
import pe.uni.contextapp.captura.TipoEvento.SCREEN_NON_INTERACTIVE
import pe.uni.contextapp.captura.UsoRegistrado
import java.time.Instant

/**
 * Lo que arma el launcher al tocar una app tiene que ser lo mismo que la
 * captura registra después para esa apertura: con eso se entrenó el modelo.
 */
class ContextoMomentoTest {

    private val launcher = "pe.uni.contextapp.dev"
    private val whatsapp = "com.whatsapp"
    private val yape = "com.bcp.innovacxion.yapeapp"
    private val notas = "org.ejemplo.notas"
    private val categorias = mapOf(whatsapp to "mensajeria", yape to "billetera", notas to "productividad")
    private val criticas = setOf(yape)

    private val procesador = ProcesadorUso(ignorar = { it == launcher }, nuevoId = { "s1" })

    private fun ev(tipo: Int, segundo: Long, paquete: String = "") = EventoSistema(tipo, paquete, segundo * 1000)

    private fun usos(registros: List<Any>) = registros.filterIsInstance<UsoRegistrado>()

    private fun recientes(usos: List<UsoRegistrado>) =
        usos.map { UsoReciente(it.sesionId, it.instanteMs, it.paquete, it.duracionS, it.posicionEnSesion) }

    @Test
    fun `coincide con lo que la captura registra despues para esa apertura`() {
        // Notas (cerrada), WhatsApp y, desde el launcher, Yape.
        val antes = listOf(
            ev(SCREEN_INTERACTIVE, 0),
            ev(KEYGUARD_HIDDEN, 2),
            ev(ACTIVITY_RESUMED, 5, notas),
            ev(ACTIVITY_PAUSED, 20, notas),
            ev(ACTIVITY_RESUMED, 21, whatsapp),
            ev(ACTIVITY_PAUSED, 81, whatsapp),
            ev(ACTIVITY_RESUMED, 82, launcher),
        )
        val (estado, registrados) = procesador.procesar(EstadoCaptura(), antes)
        val contexto = ContextoReciente().conUsos(recientes(usos(registrados)), 90_000)

        val entrada = ContextoMomento.armar(yape, 90_000, estado, contexto, categorias, criticas)

        val (_, despues) = procesador.procesar(
            estado,
            listOf(ev(ACTIVITY_PAUSED, 90, launcher), ev(ACTIVITY_RESUMED, 90, yape), ev(SCREEN_NON_INTERACTIVE, 200)),
        )
        val todos = usos(registrados) + usos(despues)
        val real = todos.single { it.paquete == yape }

        assertEquals(real.posicionEnSesion, entrada.uso.posicionEnSesion)
        assertEquals(real.segundosDesdeDesbloqueo, entrada.uso.segundosDesdeDesbloqueo)
        assertEquals(categorias[real.paqueteAnterior], entrada.uso.categoriaAnterior)
        assertEquals("billetera", entrada.uso.categoria)
        assertEquals(true, entrada.uso.esCritica)
        assertEquals(real.sesionId, entrada.uso.sesionId)

        // Las anteriores, como quedaron registradas: la que seguía abierta incluida.
        val previosReales = todos.filter { it.paquete != yape }
        assertEquals(previosReales.map { it.posicionEnSesion }, entrada.previos.map { it.posicionEnSesion })
        assertEquals(previosReales.map { it.duracionS }, entrada.previos.map { it.duracionS })
        assertEquals(previosReales.map { it.instanteMs }, entrada.previos.map { it.abiertaEn.toEpochMilli() })
        assertEquals(listOf("productividad", "mensajeria"), entrada.previos.map { it.categoria })
        assertEquals(listOf(false, false), entrada.previos.map { it.esCritica })
    }

    @Test
    fun `una sesion de mas de 200 aperturas cuenta todas sus criticas, como la captura`() {
        // Yape (crítica) primero y después 205 aperturas de otras apps, en lotes como el worker.
        val apps = listOf(yape) + (1..205).map { if (it % 2 == 0) whatsapp else notas }
        val eventos = listOf(ev(SCREEN_INTERACTIVE, 0), ev(KEYGUARD_HIDDEN, 1)) +
            apps.mapIndexed { i, p -> ev(ACTIVITY_RESUMED, 10L + i * 10, p) }
        var estado = EstadoCaptura()
        var contexto = ContextoReciente()
        val registrados = mutableListOf<UsoRegistrado>()
        for (lote in eventos.chunked(37)) {
            val (nuevo, registros) = procesador.procesar(estado, lote)
            estado = nuevo
            registrados += usos(registros)
            contexto = contexto.conUsos(recientes(usos(registros)), lote.last().instanteMs)
        }
        val ahora = 10L * 1000 + apps.size * 10_000L

        val entrada = ContextoMomento.armar(yape, ahora, estado, contexto, categorias, criticas)

        // Lo que la captura registra para esa apertura, con todos los usos reales de la sesión.
        val (_, despues) = procesador.procesar(
            estado,
            listOf(ev(ACTIVITY_RESUMED, ahora / 1000, yape), ev(SCREEN_NON_INTERACTIVE, ahora / 1000 + 5)),
        )
        val todos = registrados + usos(despues)
        val real = todos.last { it.paquete == yape }
        val criticasReales = todos.count { it.posicionEnSesion < real.posicionEnSesion && it.paquete in criticas } + 1
        assertEquals(real.posicionEnSesion, entrada.uso.posicionEnSesion)
        assertEquals(criticasReales, entrada.previos.count { it.esCritica } + 1)
        assertEquals(2, criticasReales)
    }

    @Test
    fun `la app que sigue abierta cuenta hasta ahora`() {
        val (estado, _) = procesador.procesar(
            EstadoCaptura(),
            listOf(ev(SCREEN_INTERACTIVE, 0), ev(KEYGUARD_HIDDEN, 1), ev(ACTIVITY_RESUMED, 10, whatsapp)),
        )

        val entrada = ContextoMomento.armar(yape, 70_500, estado, ContextoReciente(), categorias, criticas)

        assertEquals(60L, entrada.previos.single().duracionS)
        assertEquals(1, entrada.previos.single().posicionEnSesion)
        assertEquals(2, entrada.uso.posicionEnSesion)
        assertEquals(69L, entrada.uso.segundosDesdeDesbloqueo)
        assertEquals("mensajeria", entrada.uso.categoriaAnterior)
    }

    @Test
    fun `sin bloqueo de pantalla cuenta desde el encendido, como la captura`() {
        // Sin bloqueo no llega KEYGUARD_HIDDEN: la sesión se abre con la primera app.
        val (estado, _) = procesador.procesar(EstadoCaptura(), listOf(ev(SCREEN_INTERACTIVE, 0), ev(ACTIVITY_RESUMED, 1, launcher)))

        val entrada = ContextoMomento.armar(yape, 30_000, estado, ContextoReciente(), categorias, criticas)

        val (_, despues) = procesador.procesar(
            estado,
            listOf(ev(ACTIVITY_PAUSED, 30, launcher), ev(ACTIVITY_RESUMED, 30, yape), ev(SCREEN_NON_INTERACTIVE, 90)),
        )
        val real = usos(despues).single()
        assertEquals(30L, real.segundosDesdeDesbloqueo)
        assertEquals(real.segundosDesdeDesbloqueo, entrada.uso.segundosDesdeDesbloqueo)
        assertEquals(real.posicionEnSesion, entrada.uso.posicionEnSesion)
        assertNull(entrada.uso.categoriaAnterior)
    }

    @Test
    fun `pantalla encendida pero bloqueada no abre una sesion pendiente`() {
        val estado = EstadoCaptura(pantallaEncendida = true, keyguardVisible = true, encendidaEnMs = 0)

        val entrada = ContextoMomento.armar(yape, 30_000, estado, ContextoReciente(), categorias, criticas)

        assertEquals(0L, entrada.uso.segundosDesdeDesbloqueo)
    }

    @Test
    fun `la app pausada que sigue abierta dura hasta su pausa`() {
        // Pausada sin volver al launcher (p. ej. algo encima): cerrarApp usa la pausa.
        val (estado, _) = procesador.procesar(
            EstadoCaptura(),
            listOf(ev(SCREEN_INTERACTIVE, 0), ev(KEYGUARD_HIDDEN, 1), ev(ACTIVITY_RESUMED, 10, whatsapp), ev(ACTIVITY_PAUSED, 40, whatsapp)),
        )

        val entrada = ContextoMomento.armar(notas, 70_000, estado, ContextoReciente(), categorias, criticas)

        val (_, despues) = procesador.procesar(estado, listOf(ev(ACTIVITY_RESUMED, 70, notas)))
        assertEquals(usos(despues).single { it.paquete == whatsapp }.duracionS, entrada.previos.single().duracionS)
        assertEquals(30L, entrada.previos.single().duracionS)
    }

    @Test
    fun `las previas criticas se marcan, abiertas o ya cerradas`() {
        val (estado, registrados) = procesador.procesar(
            EstadoCaptura(),
            listOf(
                ev(SCREEN_INTERACTIVE, 0), ev(KEYGUARD_HIDDEN, 1),
                ev(ACTIVITY_RESUMED, 5, yape), ev(ACTIVITY_RESUMED, 20, whatsapp), ev(ACTIVITY_RESUMED, 40, yape),
            ),
        )
        val contexto = ContextoReciente().conUsos(recientes(usos(registrados)), 50_000)

        val entrada = ContextoMomento.armar(notas, 50_000, estado, contexto, categorias, criticas)

        assertEquals(listOf(true, false, true), entrada.previos.map { it.esCritica })
        assertEquals("billetera", entrada.uso.categoriaAnterior)
    }

    @Test
    fun `sin sesion abierta es la primera apertura y sin anterior`() {
        val entrada = ContextoMomento.armar(yape, 10_000, EstadoCaptura(), ContextoReciente(), categorias, criticas)

        assertEquals(ContextoMomento.SIN_SESION, entrada.uso.sesionId)
        assertEquals(1, entrada.uso.posicionEnSesion)
        assertEquals(0L, entrada.uso.segundosDesdeDesbloqueo)
        assertNull(entrada.uso.categoriaAnterior)
        assertEquals(emptyList<Features.Uso>(), entrada.previos)
    }

    @Test
    fun `ignora las apps de otra sesion`() {
        val (estado, _) = procesador.procesar(EstadoCaptura(), listOf(ev(SCREEN_INTERACTIVE, 0), ev(KEYGUARD_HIDDEN, 1)))
        val vieja = ContextoReciente(usos = listOf(UsoReciente("otra", 500, notas, 3, 1)))

        val entrada = ContextoMomento.armar(yape, 5_000, estado, vieja, categorias, criticas)

        assertEquals(emptyList<Features.Uso>(), entrada.previos)
        assertEquals(1, entrada.uso.posicionEnSesion)
    }

    @Test
    fun `una app con hora posterior a ahora no cuenta como previa`() {
        val estado = EstadoCaptura(pantallaEncendida = true, sesion = pe.uni.contextapp.captura.SesionAbierta("s1", 0, 5_000))
        val futuro = ContextoReciente(usos = listOf(UsoReciente("s1", 20_000, notas, 5, 1), UsoReciente("s1", 10_000, whatsapp, 5, 1)))

        val entrada = ContextoMomento.armar(yape, 10_000, estado, futuro, categorias, criticas)

        // La de las 10 000 justas sí; la de las 20 000, no.
        assertEquals(listOf(10_000L), entrada.previos.map { it.abiertaEn.toEpochMilli() })
    }

    @Test
    fun `app fuera del mapa de categorias es otro`() {
        val entrada = ContextoMomento.armar("org.rara", 10_000, EstadoCaptura(), ContextoReciente(), categorias, criticas)

        assertEquals("otro", entrada.uso.categoria)
        assertEquals(false, entrada.uso.esCritica)
    }

    @Test
    fun `ubicacion - el ultimo punto de los 15 min previos, nunca uno posterior`() {
        val ahora = 20 * 60_000L
        val contexto = ContextoReciente(
            ubicaciones = listOf(
                PuntoReciente(ahora - 16 * 60_000, -12.0, -77.0), // vencido
                PuntoReciente(ahora - 15 * 60_000, -12.1, -77.1), // justo en el borde: vale
                PuntoReciente(ahora - 60_000, -12.2, -77.2), // el último previo
                PuntoReciente(ahora + 1, -12.3, -77.3), // posterior
            ),
        )

        val entrada = ContextoMomento.armar(yape, ahora, EstadoCaptura(), contexto, categorias, criticas)
        assertEquals(-12.2, entrada.uso.latitud!!, 0.0)
        assertEquals(-77.2, entrada.uso.longitud!!, 0.0)

        val soloBorde = contexto.copy(ubicaciones = contexto.ubicaciones.take(2))
        val enBorde = ContextoMomento.armar(yape, ahora, EstadoCaptura(), soloBorde, categorias, criticas)
        assertEquals(-12.1, enBorde.uso.latitud!!, 0.0)

        val soloVencido = contexto.copy(ubicaciones = contexto.ubicaciones.take(1))
        val sin = ContextoMomento.armar(yape, ahora, EstadoCaptura(), soloVencido, categorias, criticas)
        assertNull(sin.uso.latitud)
        assertNull(sin.uso.longitud)
    }

    @Test
    fun `pasa el movimiento tal cual`() {
        val contexto = ContextoReciente(
            movimientos = listOf(MovimientoReciente(1_000, "caminando", "salio"), MovimientoReciente(1_500, "quieto", "entro")),
        )

        val entrada = ContextoMomento.armar(yape, 2_000, EstadoCaptura(), contexto, categorias, criticas)

        assertEquals(
            listOf(
                Features.Movimiento(Instant.ofEpochMilli(1_000), "caminando", "salio"),
                Features.Movimiento(Instant.ofEpochMilli(1_500), "quieto", "entro"),
            ),
            entrada.movimientos,
        )
    }

    // Precisión, como ml/contextapp_ml/limpieza.py.

    private val minuto = 60_000L

    private fun punto(min: Long, lat: Double, precision: Double? = null) = PuntoReciente(min * minuto, lat, -77.0, precision)

    private fun latitudEn(ahoraMs: Long, vararg p: PuntoReciente) =
        ContextoMomento.armar(yape, ahoraMs, EstadoCaptura(), ContextoReciente(ubicaciones = p.toList()), categorias, criticas).uso.latitud

    @Test
    fun `limpieza - se descarta la precision peor que 100 m, la de 100 justos se queda`() {
        val ahora = 20 * minuto
        assertEquals(-12.1, latitudEn(ahora, punto(10, -12.1, 20.0), punto(19, -12.2, 150.0))!!, 0.0)
        assertEquals(-12.2, latitudEn(ahora, punto(10, -12.1, 20.0), punto(19, -12.2, 100.0))!!, 0.0)
        assertNull(latitudEn(ahora, punto(19, -12.2, 100.1)))
        // Sin precisión (el GPS no la dio) se conserva, como un NaN en pandas.
        assertEquals(-12.2, latitudEn(ahora, punto(19, -12.2))!!, 0.0)
    }

}
