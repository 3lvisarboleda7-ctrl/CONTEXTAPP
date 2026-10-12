import 'package:flutter/services.dart';

/// Los permisos que se piden en tiempo de ejecución. Todos están ya en el
/// manifiesto (lista congelada, PLAN §11.2).
enum PermisoSistema {
  ubicacion,

  /// "Permitir todo el tiempo". Se pide después de [ubicacion]: en Android 11+
  /// el sistema lleva al participante a Ajustes para elegirlo.
  ubicacionSiempre,

  actividad,
}

enum ResultadoPermiso {
  concedido,
  denegado,

  /// Negado dos veces: Android ya no muestra el diálogo, solo queda Ajustes.
  bloqueado,
}

/// Lado Dart de `canal/PermisosChannel.kt`.
class PermisosNativos {
  PermisosNativos({MethodChannel? canal}) : _canal = canal ?? const MethodChannel(nombreCanal);

  static const nombreCanal = 'pe.uni.contextapp/permisos';

  final MethodChannel _canal;

  Future<ResultadoPermiso> pedir(PermisoSistema permiso) async {
    final r = await _canal.invokeMethod<String>('pedir', {'permiso': permiso.name});
    return ResultadoPermiso.values.firstWhere(
      (v) => v.name == r,
      orElse: () => ResultadoPermiso.denegado,
    );
  }

  /// La pantalla de la app en Ajustes, para cuando el permiso quedó bloqueado.
  Future<void> abrirAjustesApp() => _canal.invokeMethod<void>('abrirAjustesApp');
}
