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
 * La especificación es la de `backend/adaptacion/` (percentiles y umbrales por
 * participante). En el esqueleto todavía no hay modelo: todo es uso normal.
 * En S6 entra aquí el puntaje de ONNX Runtime (`inferencia/`) y en S7 los
 * umbrales del participante.
 */
object PoliticaProteccion {

    @Suppress("UNUSED_PARAMETER") // Los usará el modelo; la firma ya es la final.
    fun evaluar(paquete: String, critica: Boolean): NivelProteccion = NivelProteccion.NORMAL
}
