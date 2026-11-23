package pe.uni.contextapp.buffer

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import android.util.Log
import org.json.JSONObject
import pe.uni.contextapp.captura.AppEnPrimerPlano
import pe.uni.contextapp.captura.EstadoCaptura
import pe.uni.contextapp.captura.SesionAbierta

/** Un registro ya serializado, listo para que Dart lo lea por el canal. */
data class RegistroGuardado(val tipo: String, val instanteMs: Long, val datos: JSONObject)

/**
 * SQLite nativo entre la captura y Dart. El worker escribe aquí aunque Dart no
 * esté corriendo; Dart lo vacía por `CapturaChannel` y confirma lo que ya pasó
 * a su outbox.
 *
 * Guarda también el estado de la captura (sesión o app abiertas, hasta dónde se
 * consultó), en la misma transacción que los registros: si el proceso muere a
 * la mitad, no queda ni un registro duplicado ni un tramo sin consultar.
 */
class BufferNativo private constructor(context: Context) :
    SQLiteOpenHelper(context, "captura.db", null, 1) {

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(
            """
            create table registros (
              id          integer primary key autoincrement,
              tipo        text    not null,
              instante_ms integer not null,
              datos       text    not null
            )
            """.trimIndent()
        )
        db.execSQL("create table estado (clave text primary key, valor text not null)")
    }

    override fun onUpgrade(db: SQLiteDatabase, anterior: Int, nueva: Int) = Unit

    // Estado -------------------------------------------------------------------

    /** La captura solo corre después del consentimiento y mientras no esté pausada. */
    val capturaActiva: Boolean get() = leer(CLAVE_ACTIVA) == "1"

    /** Hasta dónde se consultó `queryEvents`. Nunca antes de activar la captura. */
    val consultadoHastaMs: Long get() = leer(CLAVE_HASTA)?.toLongOrNull() ?: 0L

    val estadoCaptura: EstadoCaptura get() = leer(CLAVE_ESTADO)?.let(::estadoDesdeJson) ?: EstadoCaptura()

    /**
     * Tipos de dato con consentimiento vigente, aparte del uso de apps. Los
     * fija Dart (que es quien habla con Supabase): sin consentimiento no se
     * captura nada de ese tipo, ni siquiera para descartarlo después.
     */
    fun tipoActivo(tipo: String): Boolean =
        capturaActiva && (leer(CLAVE_TIPOS)?.let { JSONObject(it).optBoolean(tipo) } ?: false)

    /** Lo último capturado, para el launcher (ver [ContextoReciente]). */
    val contexto: ContextoReciente
        get() = ContextoReciente.leido(leer(CLAVE_CONTEXTO), System.currentTimeMillis())

    fun configurarTipos(tipos: Map<String, Boolean>) {
        writableDatabase.transaction { escribir(this, CLAVE_TIPOS, JSONObject(tipos).toString()) }
    }

    /** Un registro suelto: una muestra de ubicación o una transición de movimiento. */
    fun agregar(registro: RegistroGuardado) {
        writableDatabase.transaction { insertar(this, listOf(registro)) }
    }

    /**
     * Agrega [registro] solo si su [firma] no es la misma que la del último que
     * se guardó con esa [clave]. Comparar y guardar van en la misma transacción:
     * dos avisos repetidos que llegan a la vez no pasan los dos.
     */
    fun agregarSiCambio(registro: RegistroGuardado, clave: String, firma: String): Boolean {
        var agregado = false
        writableDatabase.transaction {
            if (leer(clave, this) == firma) return@transaction
            insertar(this, listOf(registro))
            escribir(this, clave, firma)
            agregado = true
        }
        return agregado
    }

    /** Agrega [registro] solo si es posterior al último guardado con esa [clave]. */
    fun agregarSiPosterior(registro: RegistroGuardado, clave: String): Boolean {
        var agregado = false
        writableDatabase.transaction {
            val ultimo = leer(clave, this)?.toLongOrNull() ?: Long.MIN_VALUE
            if (registro.instanteMs <= ultimo) return@transaction
            insertar(this, listOf(registro))
            escribir(this, clave, registro.instanteMs.toString())
            agregado = true
        }
        return agregado
    }

    /**
     * Activa la captura desde [desdeMs] con su estado inicial. Si ya estaba
     * activa no hace nada y devuelve `false`: volver a activarla no debe
     * saltarse el tramo pendiente ni abrir otra sesión.
     */
    fun activar(desdeMs: Long, estado: EstadoCaptura, registros: List<RegistroGuardado>): Boolean {
        var activada = false
        writableDatabase.transaction {
            if (leer(CLAVE_ACTIVA, this) == "1") return@transaction
            insertar(this, registros)
            escribir(this, CLAVE_ACTIVA, "1")
            escribir(this, CLAVE_HASTA, desdeMs.toString())
            escribir(this, CLAVE_ESTADO, estadoAJson(estado).toString())
            activada = true
        }
        return activada
    }

    /** Guarda el último lote (con [registros] posiblemente vacío) y la marca de consulta. */
    fun guardarLote(registros: List<RegistroGuardado>, estado: EstadoCaptura, hastaMs: Long, desactivar: Boolean = false) {
        writableDatabase.transaction {
            insertar(this, registros)
            escribir(this, CLAVE_ESTADO, estadoAJson(estado).toString())
            escribir(this, CLAVE_HASTA, hastaMs.toString())
            if (desactivar) escribir(this, CLAVE_ACTIVA, "0")
        }
    }

    // Lo que lee Dart -----------------------------------------------------------

    /** Los registros más antiguos primero, hasta [limite]. */
    fun pendientes(limite: Int): List<Map<String, Any>> =
        readableDatabase.rawQuery(
            "select id, tipo, instante_ms, datos from registros order by id limit ?",
            arrayOf(limite.toString()),
        ).use { c ->
            buildList {
                while (c.moveToNext()) {
                    add(
                        mapOf(
                            "id" to c.getLong(0),
                            "tipo" to c.getString(1),
                            "instanteMs" to c.getLong(2),
                            "datos" to c.getString(3),
                        )
                    )
                }
            }
        }

    fun contarPendientes(): Int =
        readableDatabase.rawQuery("select count(*) from registros", null).use { c ->
            c.moveToFirst()
            c.getInt(0)
        }

    /** Dart ya guardó en su outbox todo hasta [hastaId]. */
    fun confirmar(hastaId: Long) {
        writableDatabase.delete("registros", "id <= ?", arrayOf(hastaId.toString()))
    }

    /** Retirarse del estudio: no queda nada capturado en el celular. */
    fun vaciar() {
        writableDatabase.transaction {
            delete("registros", null, null)
            delete("estado", null, null)
        }
    }

    // Auxiliares ----------------------------------------------------------------

    private fun leer(clave: String, db: SQLiteDatabase = readableDatabase): String? =
        db.rawQuery("select valor from estado where clave = ?", arrayOf(clave)).use { c ->
            if (c.moveToFirst()) c.getString(0) else null
        }

    private fun insertar(db: SQLiteDatabase, registros: List<RegistroGuardado>) {
        for (r in registros) {
            db.insert("registros", null, ContentValues().apply {
                put("tipo", r.tipo)
                put("instante_ms", r.instanteMs)
                put("datos", r.datos.toString())
            })
        }
        recordar(db, registros)
    }

    /**
     * La copia corta para el launcher ([ContextoReciente]), con los mismos
     * registros que se acaban de guardar y en la misma transacción: no hay un
     * segundo camino que pueda quedar desfasado de lo que se envía. Nunca
     * traba la captura: si falla, el registro ya está guardado y solo se pierde
     * la copia.
     */
    private fun recordar(db: SQLiteDatabase, registros: List<RegistroGuardado>) {
        if (registros.isEmpty()) return
        try {
            escribir(db, CLAVE_CONTEXTO, ContextoReciente.guardado(leer(CLAVE_CONTEXTO, db), registros, System.currentTimeMillis()))
        } catch (e: Exception) {
            Log.w("BufferNativo", "No se pudo actualizar el contexto reciente", e)
        }
    }

    private fun escribir(db: SQLiteDatabase, clave: String, valor: String) {
        db.insertWithOnConflict(
            "estado",
            null,
            ContentValues().apply {
                put("clave", clave)
                put("valor", valor)
            },
            SQLiteDatabase.CONFLICT_REPLACE,
        )
    }

    private inline fun SQLiteDatabase.transaction(cuerpo: SQLiteDatabase.() -> Unit) {
        beginTransaction()
        try {
            cuerpo()
            setTransactionSuccessful()
        } finally {
            endTransaction()
        }
    }

    companion object {
        private const val CLAVE_ACTIVA = "captura_activa"
        private const val CLAVE_HASTA = "consultado_hasta_ms"
        private const val CLAVE_ESTADO = "estado_captura"
        private const val CLAVE_TIPOS = "tipos_activos"
        private const val CLAVE_CONTEXTO = "contexto_reciente"

        @Volatile private var instancia: BufferNativo? = null

        /** Una sola conexión por proceso: el worker y el canal comparten esta. */
        fun obtener(context: Context): BufferNativo =
            instancia ?: synchronized(this) {
                instancia ?: BufferNativo(context.applicationContext).also { instancia = it }
            }

        internal fun estadoAJson(e: EstadoCaptura): JSONObject = JSONObject().apply {
            put("pantallaEncendida", e.pantallaEncendida)
            put("keyguardVisible", e.keyguardVisible)
            put("encendidaEnMs", e.encendidaEnMs ?: JSONObject.NULL)
            e.sesion?.let { s ->
                put("sesion", JSONObject().apply {
                    put("id", s.id)
                    put("inicioMs", s.inicioMs)
                    put("ultimoMs", s.ultimoMs)
                    put("aperturas", s.aperturas)
                    put("paqueteAnterior", s.paqueteAnterior ?: JSONObject.NULL)
                    s.app?.let { a ->
                        put("app", JSONObject().apply {
                            put("paquete", a.paquete)
                            put("desdeMs", a.desdeMs)
                            put("pausadaEnMs", a.pausadaEnMs ?: JSONObject.NULL)
                        })
                    }
                })
            }
        }

        internal fun estadoDesdeJson(texto: String): EstadoCaptura {
            val j = JSONObject(texto)
            val s = j.optJSONObject("sesion")
            return EstadoCaptura(
                pantallaEncendida = j.optBoolean("pantallaEncendida"),
                keyguardVisible = j.optBoolean("keyguardVisible"),
                encendidaEnMs = if (j.isNull("encendidaEnMs")) null else j.getLong("encendidaEnMs"),
                sesion = s?.let {
                    val a = it.optJSONObject("app")
                    SesionAbierta(
                        id = it.getString("id"),
                        inicioMs = it.getLong("inicioMs"),
                        ultimoMs = it.getLong("ultimoMs"),
                        aperturas = it.getInt("aperturas"),
                        paqueteAnterior = if (it.isNull("paqueteAnterior")) null else it.getString("paqueteAnterior"),
                        app = a?.let { app ->
                            AppEnPrimerPlano(
                                paquete = app.getString("paquete"),
                                desdeMs = app.getLong("desdeMs"),
                                pausadaEnMs = if (app.isNull("pausadaEnMs")) null else app.getLong("pausadaEnMs"),
                            )
                        },
                    )
                },
            )
        }
    }
}
