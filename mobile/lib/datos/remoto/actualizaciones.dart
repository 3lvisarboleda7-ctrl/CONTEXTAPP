import 'package:supabase_flutter/supabase_flutter.dart';

import '../../core/config.dart';

/// Una versión más nueva que la instalada.
class ActualizacionDisponible {
  const ActualizacionDisponible({required this.apkUrl});

  /// La que publica `apk.yml` para esta rama; el archivo se reemplaza en cada
  /// versión, así que la URL no cambia.
  final String apkUrl;
}

/// Compara este build con `app_config`, que `apk.yml` actualiza justo después
/// de publicar cada APK (heredado del proyecto Sistema-Inteligente-Ventas).
///
/// Sin red, o en un build local sin `BUILD_SHA` (`flutter run`), no avisa:
/// mejor no avisar que avisar mal.
class Actualizaciones {
  Actualizaciones([SupabaseClient? cliente, String? shaActual, String? rama])
    : _cliente = cliente ?? Supabase.instance.client,
      _shaActual = shaActual ?? Config.buildSha,
      _rama = rama ?? Config.buildRama;

  final SupabaseClient _cliente;
  final String _shaActual;
  final String _rama;

  Future<ActualizacionDisponible?> comprobar() async {
    if (_shaActual.isEmpty || _rama.isEmpty) return null;
    try {
      // app_config se lee con sesión o sin ella (0006_actualizaciones.sql).
      final fila = await _cliente.from('app_config').select().eq('rama', _rama).maybeSingle();
      return evaluar(fila, _shaActual);
    } catch (_) {
      // Un fallo de red aquí no debe molestar a nadie.
      return null;
    }
  }

  /// Separada de la consulta para probarla sin Supabase.
  static ActualizacionDisponible? evaluar(Map<String, dynamic>? fila, String shaActual) {
    if (fila == null) return null;
    final shaServidor = fila['build_sha'] as String?;
    final apkUrl = fila['apk_url'] as String?;
    if (shaServidor == null || apkUrl == null || shaServidor == shaActual) return null;
    return ActualizacionDisponible(apkUrl: apkUrl);
  }
}
