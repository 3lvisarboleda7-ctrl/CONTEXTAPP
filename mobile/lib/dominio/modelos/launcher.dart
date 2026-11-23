import 'dart:typed_data';

/// Qué hace el launcher al tocar una app (PLAN §10). Los nombres son los de
/// `PoliticaProteccion.kt`.
enum NivelProteccion {
  /// Se abre.
  normal,

  /// Se pide el PIN propio del launcher antes de abrirla.
  pin,

  /// No se muestra hasta que se ingrese el PIN.
  oculta;

  static NivelProteccion desdeNombre(String nombre) => values.byName(nombre);
}

/// Una app en la pantalla del launcher.
class AppDelLauncher {
  const AppDelLauncher({
    required this.paquete,
    required this.nombre,
    required this.icono,
    required this.critica,
    this.categoria = 'otro',
  });

  final String paquete;
  final String nombre;

  /// PNG que dibuja Android; vacío si no se pudo leer.
  final Uint8List icono;

  /// Del catálogo o marcada por el dueño en «Mis apps críticas».
  final bool critica;

  /// La del catálogo o la de Android, como en la captura (`Catalogo.resolver`).
  final String categoria;
}
