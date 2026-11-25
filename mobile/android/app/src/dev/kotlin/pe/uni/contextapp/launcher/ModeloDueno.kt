package pe.uni.contextapp.launcher

import org.json.JSONArray
import org.json.JSONObject
import pe.uni.contextapp.inferencia.Features
import pe.uni.contextapp.inferencia.Inferencia

/** Abre el ONNX con su huella y su dimensión: cómo puntuar y cómo cerrarlo. */
typealias AbrirOnnx = (onnx: ByteArray, sha: String, dimension: Int) -> Pair<(FloatArray) -> Double, () -> Unit>

/**
 * El modelo cargado. Al cambiarlo se cierra el anterior **antes**, y si el nuevo
 * no carga queda ninguno: el viejo ya no es el que dice el servidor.
 */
class ModeloCargado {
    var actual: ModeloDueno? = null
        private set

    /** [args], los del canal; nulo lo quita. */
    fun cargar(args: Map<*, *>?, abrir: AbrirOnnx = ModeloDueno::abrirOnnx) =
        cambiar { args?.let { ModeloDueno.desde(it, abrir) } }

    fun cambiar(nuevo: () -> ModeloDueno?) {
        actual.also { actual = null }?.close()
        actual = nuevo()
    }
}

/**
 * El modelo publicado para el dueño, con todo lo que decide con él: su versión,
 * sus umbrales y el perfil con el que se entrenó (#172). Lo baja y lo guarda Dart
 * (`lib/servicios/modelo_dueno.dart`); aquí se vuelven a comprobar las huellas
 * antes de usarlo.
 */
class ModeloDueno(
    /** El que le puso Dart: cambia si cambia la versión, un archivo o un umbral. */
    val id: String,
    val version: String,
    val umbrales: Umbrales,
    val perfil: Features.PerfilDueno,
    /** 39 en T, 44 en LT y 49 en LTM: las primeras columnas de LTM. */
    private val dimension: Int,
    private val puntuar: (FloatArray) -> Double,
    private val cerrar: () -> Unit = {},
) : AutoCloseable {

    init {
        require(version.isNotBlank()) { "Modelo sin versión" }
    }

    /** [variables] son siempre las 49 de [Features]; el modelo recibe las de su grupo. */
    fun puntaje(variables: FloatArray): Double = puntuar(variables.copyOf(dimension))

    override fun close() = cerrar()

    companion object {
        /** `len(features.nombres(grupo))` de `ml/`. */
        val DIMENSIONES = mapOf("T" to 39, "LT" to 44, "LTM" to 49)

        /** Un modelo T no usa la ubicación: no trae perfil. */
        private val SIN_PERFIL = Features.PerfilDueno(emptyList(), emptyList())

        /**
         * Con los argumentos del canal (`LauncherNativo.cargarModelo`). Lanza si algo
         * no cuadra; el perfil se valida antes de crear la sesión de ONNX, para no
         * dejarla abierta.
         */
        fun desde(
            args: Map<*, *>,
            abrir: AbrirOnnx = ::abrirOnnx,
        ): ModeloDueno {
            val grupo = args["grupo"] as String
            val dimension = requireNotNull(DIMENSIONES[grupo]) { "Grupo desconocido" }
            val umbrales = Umbrales((args["umbralMedio"] as Number).toDouble(), (args["umbralAlto"] as Number).toDouble())
            val perfil = if (grupo == "T") SIN_PERFIL else perfil(args["perfil"] as ByteArray, args["sha256Perfil"] as String)
            val id = args["id"] as String
            val version = args["version"] as String
            val (puntuar, cerrar) = abrir(args["onnx"] as ByteArray, args["sha256"] as String, dimension)
            return ModeloDueno(id, version, umbrales, perfil, dimension, puntuar, cerrar)
        }

        fun abrirOnnx(onnx: ByteArray, sha: String, dimension: Int): Pair<(FloatArray) -> Double, () -> Unit> {
            val inferencia = Inferencia(onnx, sha, dimension)
            return Pair(inferencia::puntaje, inferencia::close)
        }

        /** El `perfil.json` del contrato `perfil_dueno.v1`. */
        fun perfil(bytes: ByteArray, sha: String): Features.PerfilDueno {
            require(Inferencia.sha256(bytes) == sha) { "El perfil no coincide con su SHA-256" }
            val o = JSONObject(String(bytes, Charsets.UTF_8))
            return Features.PerfilDueno(
                lugares = lista(o.getJSONArray("lugares")) { a, i ->
                    val l = a.getJSONObject(i)
                    val franjas = lista(l.getJSONArray("frecuencia_franja")) { f, j -> f.getDouble(j) }
                    require(franjas.size == 24 / Features.HORAS_POR_FRANJA) { "Un lugar lleva cuatro franjas" }
                    Features.Lugar(l.getDouble("latitud"), l.getDouble("longitud"), franjas)
                },
                historial = lista(o.getJSONArray("historial")) { a, i ->
                    val p = a.getJSONArray(i)
                    require(p.length() == 2) { "Un punto son dos coordenadas" }
                    p.getDouble(0) to p.getDouble(1)
                },
            )
        }

        private fun <T> lista(a: JSONArray, f: (JSONArray, Int) -> T) = List(a.length()) { f(a, it) }
    }
}
