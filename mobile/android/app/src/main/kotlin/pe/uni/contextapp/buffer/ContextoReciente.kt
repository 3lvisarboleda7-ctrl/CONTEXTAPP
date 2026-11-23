package pe.uni.contextapp.buffer

import org.json.JSONArray
import org.json.JSONObject

/** Una muestra de ubicación, ya con 4 decimales (ADR 0004). La precisión hace falta para limpiarla como `ml/`. */
data class PuntoReciente(
    val instanteMs: Long,
    val latitud: Double,
    val longitud: Double,
    val precisionM: Double? = null,
)

/** Una transición de movimiento: `entro` o `salio` de una actividad. */
data class MovimientoReciente(val instanteMs: Long, val actividad: String, val transicion: String)

/** Una app ya cerrada de la sesión en curso, como la registra `ProcesadorUso`. */
data class UsoReciente(
    val sesionId: String,
    val instanteMs: Long,
    val paquete: String,
    val duracionS: Long,
    val posicionEnSesion: Int,
)

/**
 * Lo último que capturó el celular, para que el launcher (solo en dev) arme
 * las variables de una apertura en el momento: la ubicación de los 15 min
 * previos (decisión K), el movimiento de los 30 min previos y las apps ya
 * cerradas de la sesión en curso.
 *
 * Hace falta aparte del buffer porque el buffer se vacía en cuanto Dart envía:
 * dos minutos después de un envío, el launcher no tendría con qué calcular.
 *
 * Son los mismos datos que la captura ya guarda y envía, con los mismos
 * consentimientos (solo se agrega lo que se capturó). Se quedan en el celular y
 * nunca salen de él. Se podan ([VENTANA_MS], solo la sesión en curso) cada vez que se
 * escribe y cada vez que se leen: con la captura en pausa lo viejo sigue en la
 * base hasta la próxima escritura, pero nadie lo ve. `BufferNativo.vaciar()`
 * los borra con todo lo demás. La APK de recolección también los escribe (el
 * buffer es código compartido), aunque allí no los lea nadie.
 */
data class ContextoReciente(
    val ubicaciones: List<PuntoReciente> = emptyList(),
    val movimientos: List<MovimientoReciente> = emptyList(),
    val usos: List<UsoReciente> = emptyList(),
) {

    /**
     * Suma lo que la captura acaba de guardar para enviar (`BufferNativo`): las
     * ubicaciones, el movimiento y las apps cerradas. Un registro mal formado
     * se salta; los demás tipos no se guardan aquí.
     */
    fun conRegistros(registros: List<RegistroGuardado>, ahoraMs: Long): ContextoReciente {
        val puntos = mutableListOf<PuntoReciente>()
        val cambios = mutableListOf<MovimientoReciente>()
        val apps = mutableListOf<UsoReciente>()
        for (r in registros) {
            try {
                val d = r.datos
                when (r.tipo) {
                    TIPO_UBICACION -> puntos += PuntoReciente(
                        r.instanteMs,
                        d.getDouble("latitud"),
                        d.getDouble("longitud"),
                        if (d.has("precisionM")) d.getDouble("precisionM") else null,
                    )
                    TIPO_MOVIMIENTO -> cambios += MovimientoReciente(r.instanteMs, d.getString("actividad"), d.getString("transicion"))
                    TIPO_USO -> apps += UsoReciente(
                        d.getString("sesionId"), r.instanteMs, d.getString("paquete"), d.getLong("duracionS"), d.getInt("posicionEnSesion"),
                    )
                }
            } catch (_: Exception) {
                // Sin ese dato no hay con qué calcular; el registro igual se envía.
            }
        }
        return copy(ubicaciones = ubicaciones + puntos, movimientos = movimientos + cambios)
            .conUsos(apps, ahoraMs)
            .podado(ahoraMs)
    }

    fun conUbicacion(p: PuntoReciente, ahoraMs: Long) = copy(ubicaciones = ubicaciones + p).podado(ahoraMs)

    fun conMovimiento(m: MovimientoReciente, ahoraMs: Long) = copy(movimientos = movimientos + m).podado(ahoraMs)

    /** Solo se conservan las apps de la sesión más reciente: las de antes ya no cuentan. */
    fun conUsos(nuevos: List<UsoReciente>, ahoraMs: Long): ContextoReciente {
        if (nuevos.isEmpty()) return this
        val sesion = nuevos.last().sesionId
        return copy(usos = (usos + nuevos).filter { it.sesionId == sesion }).podado(ahoraMs)
    }

    /**
     * Fuera la ubicación y el movimiento de más de [VENTANA_MS]. Las apps no se
     * cortan: el modelo cuenta todas las críticas de la sesión, y quitar las
     * primeras de una sesión larga daría otro número que el del entrenamiento.
     * Las limita la propia sesión (solo se guarda la que está en curso).
     */
    fun podado(ahoraMs: Long) = ContextoReciente(
        ubicaciones = ubicaciones.filter { ahoraMs - it.instanteMs <= VENTANA_MS }.sortedBy { it.instanteMs },
        movimientos = movimientos.filter { ahoraMs - it.instanteMs <= VENTANA_MS }.sortedBy { it.instanteMs },
        usos = usos.sortedBy { it.posicionEnSesion },
    )

    fun aJson(): JSONObject = JSONObject()
        .put("ubicaciones", JSONArray(ubicaciones.map {
            JSONObject().put("t", it.instanteMs).put("lat", it.latitud).put("lon", it.longitud)
                .put("precision", it.precisionM ?: JSONObject.NULL)
        }))
        .put("movimientos", JSONArray(movimientos.map {
            JSONObject().put("t", it.instanteMs).put("actividad", it.actividad).put("transicion", it.transicion)
        }))
        .put("usos", JSONArray(usos.map {
            JSONObject().put("sesionId", it.sesionId).put("t", it.instanteMs).put("paquete", it.paquete)
                .put("duracionS", it.duracionS).put("posicion", it.posicionEnSesion)
        }))

    companion object {
        const val TIPO_UBICACION = "ubicacion.muestreada"
        const val TIPO_MOVIMIENTO = "movimiento.cambiado"
        const val TIPO_USO = "uso.registrado"

        /** El movimiento se mira 30 min hacia atrás; la ubicación, 15. */
        const val VENTANA_MS = 30 * 60 * 1000L


        /** Lo guardado ([texto], nulo si nunca se escribió), ya podado a [ahoraMs]. */
        fun leido(texto: String?, ahoraMs: Long): ContextoReciente =
            (texto?.let(::desdeJson) ?: ContextoReciente()).podado(ahoraMs)

        /** Lo que queda guardado después de sumar [registros]. */
        fun guardado(texto: String?, registros: List<RegistroGuardado>, ahoraMs: Long): String =
            leido(texto, ahoraMs).conRegistros(registros, ahoraMs).aJson().toString()

        /** Un texto dañado no debe trabar la captura: se empieza de cero. */
        fun desdeJson(texto: String): ContextoReciente = try {
            val j = JSONObject(texto)
            ContextoReciente(
                ubicaciones = lista(j.optJSONArray("ubicaciones")) {
                    PuntoReciente(
                        it.getLong("t"), it.getDouble("lat"), it.getDouble("lon"),
                        if (it.isNull("precision")) null else it.getDouble("precision"),
                    )
                },
                movimientos = lista(j.optJSONArray("movimientos")) {
                    MovimientoReciente(it.getLong("t"), it.getString("actividad"), it.getString("transicion"))
                },
                usos = lista(j.optJSONArray("usos")) {
                    UsoReciente(it.getString("sesionId"), it.getLong("t"), it.getString("paquete"), it.getLong("duracionS"), it.getInt("posicion"))
                },
            )
        } catch (_: Exception) {
            ContextoReciente()
        }

        private fun <T> lista(a: JSONArray?, f: (JSONObject) -> T): List<T> =
            if (a == null) emptyList() else List(a.length()) { f(a.getJSONObject(it)) }
    }
}
