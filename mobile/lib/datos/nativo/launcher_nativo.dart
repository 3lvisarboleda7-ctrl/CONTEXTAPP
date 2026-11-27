import 'package:flutter/services.dart';

import '../../dominio/modelos/launcher.dart';
import '../../dominio/modelos/modelo_dueno.dart';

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
  /// Con [modeloId] se evalúa con ese modelo del dueño, ya cargado con
  /// [cargarModelo]; sin él, con el de demostración, que no decide nada.
  Future<EvaluacionLauncher> evaluar(
    String paquete, {
    required bool critica,
    Map<String, String> categorias = const {},
    Set<String> criticas = const {},
    String? modeloId,
  }) async => EvaluacionLauncher.desdeMapa(
    (await _canal.invokeMapMethod<Object?, Object?>('evaluar', {
      'paquete': paquete,
      'critica': critica,
      'categorias': categorias,
      'criticas': criticas.toList(),
      'modeloId': ?modeloId,
    }))!,
  );

  /// Android vuelve a comprobar las huellas antes de cargarlo. Nulo lo quita.
  Future<void> cargarModelo(ModeloBajado? modelo) => _canal.invokeMethod<void>(
    'cargarModelo',
    modelo == null
        ? null
        : {
            'id': modelo.ficha.id,
            'version': modelo.ficha.version,
            'grupo': modelo.ficha.grupo,
            'umbralMedio': modelo.ficha.umbralMedio,
            'umbralAlto': modelo.ficha.umbralAlto,
            'onnx': modelo.onnx,
            'sha256': modelo.ficha.sha256,
            'perfil': modelo.perfil,
            'sha256Perfil': modelo.ficha.sha256Perfil,
          },
  );

  /// Falso si la app ya no está instalada.
  Future<bool> abrir(String paquete) async =>
      await _canal.invokeMethod<bool>('abrir', {'paquete': paquete}) ?? false;

  /// Ajustes → App de inicio: para volver a la pantalla de inicio de siempre.
  Future<void> elegirInicio() => _canal.invokeMethod<void>('elegirInicio');

  /// Abre la pantalla principal de ContextApp desde Ajustes.
  Future<bool> abrirContextApp() async =>
      await _canal.invokeMethod<bool>('abrirContextApp') ?? true;
}
