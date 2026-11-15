import 'package:flutter/services.dart';

/// Qué pasó al pedirle a Android que instale la versión descargada.
enum ResultadoInstalacion {
  /// Se abrió el instalador del sistema: la persona confirma ahí.
  abierto,

  /// Falta «Instalar apps desconocidas» para esta app; Android ya abrió ese
  /// ajuste, y al volver se reintenta.
  sinPermiso,

  /// El archivo no está, no es una APK de esta app o el instalador no abrió.
  error,
}

/// El otro lado es `canal/InstaladorChannel.kt` de `src/dev/`. Solo se usa en
/// el flavor dev: en recolección la app no llega a llamarlo (abre el
/// navegador), y su `InstaladorChannel.kt` no responde a nada.
class Instalador {
  const Instalador([this._canal = const MethodChannel('pe.uni.contextapp/instalador')]);

  final MethodChannel _canal;

  /// Dónde se guarda la descarga: un archivo fijo en la caché de la app.
  Future<String> rutaDescarga() async {
    final ruta = await _canal.invokeMethod<String>('ruta');
    if (ruta == null || ruta.isEmpty) throw StateError('Android no dio la ruta de la descarga');
    return ruta;
  }

  Future<ResultadoInstalacion> instalar() async {
    final r = await _canal.invokeMethod<String>('instalar');
    return switch (r) {
      'abierto' => ResultadoInstalacion.abierto,
      'sin_permiso' => ResultadoInstalacion.sinPermiso,
      _ => ResultadoInstalacion.error,
    };
  }
}
