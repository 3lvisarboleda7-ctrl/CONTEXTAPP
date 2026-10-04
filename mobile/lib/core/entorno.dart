/// Entorno de la app según el flavor de Android (PLAN §9.3).
enum Entorno {
  /// `pe.uni.contextapp`: sale de la rama `recoleccion` y captura el dataset.
  recoleccion(capturaPorDefecto: true),

  /// `pe.uni.contextapp.dev`: desarrollo, escribe en `contextapp-dev`.
  dev(capturaPorDefecto: false);

  const Entorno({required this.capturaPorDefecto});

  /// En dev la captura queda apagada hasta activarla a mano.
  final bool capturaPorDefecto;
}
