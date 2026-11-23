import 'package:flutter/services.dart';

import '../../dominio/modelos/launcher.dart';

/// El canal del launcher. El otro lado es `launcher/LauncherChannel.kt`, que
/// solo existe en el flavor dev.
class LauncherNativo {
  const LauncherNativo();

  static const nombreCanal = 'pe.uni.contextapp/launcher';
  static const _canal = MethodChannel(nombreCanal);

  /// Las apps del cajón, por nombre, sin ContextApp.
  Future<List<({String paquete, String nombre, Uint8List icono, int categoriaAndroid})>> apps() async {
    final lista = await _canal.invokeListMethod<Object?>('apps');
    return [
      for (final a in (lista ?? const []).cast<Map<Object?, Object?>>())
        (
          paquete: a['paquete']! as String,
          nombre: a['nombre']! as String,
          icono: a['icono'] as Uint8List? ?? Uint8List(0),
          categoriaAndroid: (a['categoriaAndroid'] as num?)?.toInt() ?? -1,
        ),
    ];
  }

  /// [categorias] y [criticas] son las de todas las apps del launcher: el
  /// motor necesita también las de las apps anteriores de la sesión.
  Future<EvaluacionLauncher> evaluar(
    String paquete, {
    required bool critica,
    Map<String, String> categorias = const {},
    Set<String> criticas = const {},
  }) async => EvaluacionLauncher.desdeMapa(
    (await _canal.invokeMapMethod<Object?, Object?>('evaluar', {
      'paquete': paquete,
      'critica': critica,
      'categorias': categorias,
      'criticas': criticas.toList(),
    }))!,
  );

  /// Falso si la app ya no está instalada.
  Future<bool> abrir(String paquete) async =>
      await _canal.invokeMethod<bool>('abrir', {'paquete': paquete}) ?? false;

  /// Ajustes → App de inicio: para volver a la pantalla de inicio de siempre.
  Future<void> elegirInicio() => _canal.invokeMethod<void>('elegirInicio');
}
