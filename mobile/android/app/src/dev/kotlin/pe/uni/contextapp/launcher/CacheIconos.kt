package pe.uni.contextapp.launcher

/**
 * Los íconos ya dibujados, por paquete y versión (`lastUpdateTime`), mientras viva
 * el proceso: el cajón no vuelve a dibujar y comprimir todos al volver al inicio
 * (tardaba cerca de 1 s en un Xiaomi, 27/11). Una app actualizada se dibuja de nuevo.
 */
internal class CacheIconos<T : Any> {
    private val entradas = mutableMapOf<String, Pair<Long, T>>()

    @Synchronized
    fun obtener(paquete: String, version: Long, dibujar: () -> T): T {
        val anterior = entradas[paquete]
        if (anterior != null && anterior.first == version) return anterior.second
        return dibujar().also { entradas[paquete] = version to it }
    }

    @Synchronized
    fun conservarSolo(paquetes: Set<String>) {
        entradas.keys.retainAll(paquetes)
    }
}
