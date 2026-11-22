package pe.uni.contextapp.launcher

/**
 * Qué hace el launcher al tocar una app (PLAN §10, «Niveles de protección»):
 * bajo, abrirla; medio, pedir el PIN propio del launcher; alto, tenerla oculta
 * hasta que se ingrese el PIN. Los nombres viajan a Dart tal cual
 * (`NivelProteccion` en `lib/dominio/modelos/launcher.dart`).
 */
enum class NivelProteccion(val nombre: String) {
    NORMAL("normal"),
    PIN("pin"),
    OCULTA("oculta"),
}

/**
 * Los percentiles 95 y 99 de los puntajes del propio dueño (PLAN §9.7): por
 * encima del primero se pide el PIN y por encima del segundo se ocultan las
 * críticas. Vienen con cada modelo: un solo par, en la escala de ese modelo
 * (decisión H; el movimiento es una variable del modelo LTM, no otro par).
 */
data class Umbrales(val p95: Double, val p99: Double) {
    init {
        require(p95.isFinite() && p99.isFinite() && p95 <= p99) { "Umbrales inválidos: $p95, $p99" }
    }
}

/**
 * La especificación es la de `backend/adaptacion/` (todavía en esqueleto);
 * mientras tanto sigue al PLAN §9.7 y §10.
 */
object PoliticaProteccion {

    /**
     * El nivel para un [puntaje] del modelo. Las apps que no son críticas se
     * abren siempre: el launcher protege solo lo que preocupa al dueño.
     *
     * Un puntaje que no es un número (`NaN`, infinito) cuenta como riesgo
     * alto. Varios algoritmos devuelven `NaN` si les llega una variable mal
     * calculada, y cualquier comparación con `NaN` da falso: sin esta regla,
     * el launcher dejaría pasar justo cuando algo falla (hallazgo M4).
     */
    fun nivel(puntaje: Double, umbrales: Umbrales, critica: Boolean): NivelProteccion = when {
        !critica -> NivelProteccion.NORMAL
        !puntaje.isFinite() -> NivelProteccion.OCULTA
        puntaje > umbrales.p99 -> NivelProteccion.OCULTA
        puntaje > umbrales.p95 -> NivelProteccion.PIN
        else -> NivelProteccion.NORMAL
    }

    /**
     * Lo que pregunta la pantalla del launcher al tocar una app. Todavía no
     * hay de dónde sacar las 49 variables del momento (`Features.kt`, M7) ni
     * modelos del dueño (S8), así que es uso normal; cuando estén, se calcula
     * el puntaje con `Inferencia` y se pasa por [nivel].
     */
    @Suppress("UNUSED_PARAMETER") // Los usará el modelo; la firma ya es la final.
    fun evaluar(paquete: String, critica: Boolean): NivelProteccion = NivelProteccion.NORMAL
}
