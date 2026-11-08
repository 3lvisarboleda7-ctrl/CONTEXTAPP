package pe.uni.contextapp.inferencia

import java.time.DayOfWeek
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import kotlin.math.PI
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.ln1p
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

/**
 * Las 49 variables LTM de una apertura de app, igual que
 * `ml/contextapp_ml/features.py` y `geo.py` (PLAN §9.2, hallazgo M7). El modelo
 * ONNX recibe este vector: si Kotlin calculara otra cosa, el puntaje no valdría.
 * La paridad la comprueba `FeaturesTest` con los vectores de
 * `ml/paridad/features_demo.json` (< 1e-4 en cada valor).
 *
 * Las mismas dos reglas que en Python:
 * - **Ninguna variable usa la identidad de la app** (paquete ni hash).
 * - **Nada posterior al instante de la apertura**: las funciones descartan
 *   ellas mismas lo que todavía no podía conocerse.
 *
 * Todo se calcula en Double y se pasa a Float una sola vez al final, como la
 * entrada del modelo.
 */
object Features {

    val ZONA: ZoneId = ZoneId.of("America/Lima")

    val CATEGORIAS = listOf(
        "banca", "billetera", "pagos", "correo", "autenticador", "mensajeria", "redes",
        "entretenimiento", "productividad", "navegador", "compras", "transporte", "utilidades", "otro",
    )
    val ACTIVIDADES = listOf("quieto", "a_pie", "en_vehiculo", "desconocida")

    const val RADIO_LUGAR_M = 65.0
    const val DISTANCIA_TOPE_M = 50_000.0
    const val K_VECINOS = 5
    const val MOVIMIENTO_VIGENTE_S = 30 * 60
    const val HORAS_POR_FRANJA = 6
    const val RADIO_TIERRA_M = 6_371_000.0

    /** El orden de las columnas: el de `features.nombres("LTM")`. */
    val NOMBRES: List<String> =
        listOf("hora_sin", "hora_cos", "dia_sin", "dia_cos", "es_habil") +
            CATEGORIAS.map { "cat_$it" } +
            listOf("es_critica", "posicion_en_sesion", "log_segundos_desde_desbloqueo") +
            CATEGORIAS.map { "ant_$it" } +
            listOf("ant_ninguna", "criticas_en_sesion", "log_duracion_anterior") +
            listOf("tiene_ubicacion", "en_lugar_habitual", "log_distancia_lugar", "frecuencia_franja_lugar", "log_distancia_knn") +
            ACTIVIDADES.map { "mov_$it" } + listOf("velocidad_ms")

    data class Uso(
        val sesionId: String,
        val abiertaEn: Instant,
        val categoria: String,
        val esCritica: Boolean,
        val posicionEnSesion: Int,
        val segundosDesdeDesbloqueo: Long,
        val categoriaAnterior: String?,
        val duracionS: Long,
        val latitud: Double? = null,
        val longitud: Double? = null,
        val actividad: String? = null,
    )

    data class Movimiento(
        val cambiadoEn: Instant,
        val actividad: String,
        /** `entro` o `salio`. */
        val transicion: String,
        val velocidadMs: Double? = null,
    )

    /** [frecuenciaFranja]: fracción del tiempo del dueño en cada franja de 6 h que pasó aquí. */
    data class Lugar(val latitud: Double, val longitud: Double, val frecuenciaFranja: List<Double>)

    /** Lo que el modelo sabe del dueño, armado solo con sus días de entrenamiento. */
    data class PerfilDueno(val lugares: List<Lugar>, val historial: List<Pair<Double, Double>>)

    /**
     * El vector de [uso]. [previos] puede traer cualquier uso (cuentan solo los
     * anteriores de la misma sesión) y [movimientos] en cualquier orden.
     */
    fun variables(
        uso: Uso,
        previos: List<Uso>,
        movimientos: List<Movimiento>,
        perfil: PerfilDueno,
    ): FloatArray {
        val vector = tiempo(uso.abiertaEn) + app(uso, previos) + ubicacion(uso, perfil) + movimiento(uso, movimientos)
        check(vector.size == NOMBRES.size) { "Se esperaban ${NOMBRES.size} variables y salieron ${vector.size}" }
        return FloatArray(vector.size) { vector[it].toFloat() }
    }

    fun tiempo(t: Instant): List<Double> {
        val local = t.atZone(ZONA)
        val hora = local.hour + local.minute / 60.0 + local.second / 3600.0
        // Python: weekday(), lunes = 0.
        val dia = (local.dayOfWeek.value - DayOfWeek.MONDAY.value).toDouble()
        return listOf(
            sin(2 * PI * hora / 24),
            cos(2 * PI * hora / 24),
            sin(2 * PI * dia / 7),
            cos(2 * PI * dia / 7),
            if (dia < 5) 1.0 else 0.0,
        )
    }

    fun app(uso: Uso, previos: List<Uso>): List<Double> {
        val anteriores = previos.filter {
            it.sesionId == uso.sesionId &&
                it.posicionEnSesion < uso.posicionEnSesion &&
                !it.abiertaEn.isAfter(uso.abiertaEn)
        }
        val criticas = anteriores.count { it.esCritica } + if (uso.esCritica) 1 else 0
        // maxByOrNull, como max() de Python, se queda con el primero en un empate.
        val duracionAnterior = anteriores.maxByOrNull { it.posicionEnSesion }?.duracionS ?: 0L
        return unaCaliente(uso.categoria, CATEGORIAS) +
            listOf(
                if (uso.esCritica) 1.0 else 0.0,
                uso.posicionEnSesion.toDouble(),
                ln1p(maxOf(0L, uso.segundosDesdeDesbloqueo).toDouble()),
            ) +
            unaCaliente(uso.categoriaAnterior, CATEGORIAS) +
            listOf(
                if (uso.categoriaAnterior == null) 1.0 else 0.0,
                criticas.toDouble(),
                ln1p(maxOf(0L, duracionAnterior).toDouble()),
            )
    }

    fun ubicacion(uso: Uso, perfil: PerfilDueno): List<Double> {
        val tope = ln1p(DISTANCIA_TOPE_M)
        val lat = uso.latitud
        val lon = uso.longitud
        if (lat == null || lon == null) return listOf(0.0, 0.0, tope, 0.0, tope)

        var cercano: Lugar? = null
        var dLugar = DISTANCIA_TOPE_M
        for (lugar in perfil.lugares) {
            val d = distanciaM(lat, lon, lugar.latitud, lugar.longitud)
            if (d < dLugar) {
                cercano = lugar
                dLugar = d
            }
        }
        val enLugar = cercano != null && dLugar <= RADIO_LUGAR_M
        val horaLocal = uso.abiertaEn.atZone(ZONA).hour
        val frecuencia = if (enLugar) cercano!!.frecuenciaFranja[horaLocal / HORAS_POR_FRANJA] else 0.0

        val distancias = perfil.historial.map { (a, b) -> distanciaM(lat, lon, a, b) }.sorted().take(K_VECINOS)
        val dKnn = if (distancias.isEmpty()) DISTANCIA_TOPE_M else min(DISTANCIA_TOPE_M, distancias.sum() / distancias.size)

        return listOf(
            1.0,
            if (enLugar) 1.0 else 0.0,
            ln1p(min(dLugar, DISTANCIA_TOPE_M)),
            frecuencia,
            ln1p(dKnn),
        )
    }

    /** El estado del propio uso; si no trae, la última entrada a un estado en los 30 min previos. */
    fun movimiento(uso: Uso, movimientos: List<Movimiento>): List<Double> {
        val vigentes = movimientos.filter {
            !it.cambiadoEn.isAfter(uso.abiertaEn) &&
                Duration.between(it.cambiadoEn, uso.abiertaEn) <= Duration.ofSeconds(MOVIMIENTO_VIGENTE_S.toLong())
        }
        val actividad = uso.actividad
            ?: vigentes.filter { it.transicion == "entro" }.maxByOrNull { it.cambiadoEn }?.actividad
        val velocidad = vigentes.filter { it.velocidadMs != null }.maxByOrNull { it.cambiadoEn }?.velocidadMs ?: 0.0
        // `actividad or "desconocida"` en Python: también un texto vacío cuenta como ninguno.
        return unaCaliente(actividad?.ifEmpty { null } ?: "desconocida", ACTIVIDADES) + listOf(velocidad)
    }

    /** Haversine en metros (`geo.distancia_m`). */
    fun distanciaM(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val p1 = Math.toRadians(lat1)
        val p2 = Math.toRadians(lat2)
        val dp = p2 - p1
        val dl = Math.toRadians(lon2 - lon1)
        val s1 = sin(dp / 2)
        val s2 = sin(dl / 2)
        val a = s1 * s1 + cos(p1) * cos(p2) * s2 * s2
        return 2 * RADIO_TIERRA_M * asin(min(1.0, sqrt(a)))
    }

    private fun unaCaliente(valor: String?, opciones: List<String>) = opciones.map { if (valor == it) 1.0 else 0.0 }
}
