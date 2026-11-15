import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../../core/config.dart';

/// Una versión más nueva que la instalada.
class ActualizacionDisponible {
  const ActualizacionDisponible({required this.apkUrl, this.publicadaEn});

  /// La que publica `apk.yml` para esta rama, en una ruta por commit que nunca
  /// se sobrescribe (así la caché del CDN no puede servir una APK vieja).
  final String apkUrl;

  /// Cuándo se publicó (`app_config.actualizado_en`); nulo si no vino.
  final DateTime? publicadaEn;
}

/// Compara este build con `app_config`, que `apk.yml` actualiza justo después
/// de publicar cada APK (heredado del proyecto Sistema-Inteligente-Ventas).
///
/// Lee la tabla por REST con la clave publicable y sin sesión
/// (0006_actualizaciones.sql la deja leer a `anon`), con un cliente HTTP
/// propio y no con el de Supabase: el de Supabase renueva la sesión de
/// memoria antes de cada consulta, y esta corre cada vez que la app vuelve al
/// frente (docs/HALLAZGOS.md → sesiones revocadas).
///
/// Sin red, o en un build local sin `BUILD_SHA` (`flutter run`), no avisa:
/// mejor no avisar que avisar mal.
class Actualizaciones {
  Actualizaciones({
    http.Client? cliente,
    String? url,
    String? clave,
    String? shaActual,
    String? rama,
    this.limite = limitePorDefecto,
  }) : _cliente = cliente ?? http.Client(),
      // Sin la barra final: con ella, la consulta saldría a `//rest/v1/...`.
      _url = (url ?? Config.supabaseUrl).replaceFirst(RegExp(r'/+$'), ''),
      _clave = clave ?? Config.supabasePublishableKey,
      _shaActual = shaActual ?? Config.buildSha,
      _rama = rama ?? Config.buildRama;

  final http.Client _cliente;
  final String _url;
  final String _clave;
  final String _shaActual;
  final String _rama;

  /// Con mala señal la consulta no falla: se queda colgada.
  static const limitePorDefecto = Duration(seconds: 12);
  final Duration limite;

  Future<ActualizacionDisponible?> comprobar() async {
    if (_shaActual.isEmpty || _rama.isEmpty || _url.isEmpty || _clave.isEmpty) return null;
    try {
      final uri = Uri.parse('$_url/rest/v1/app_config').replace(
        queryParameters: {'select': 'build_sha,apk_url,actualizado_en', 'rama': 'eq.$_rama'},
      );
      final respuesta = await _cliente
          .get(uri, headers: {'apikey': _clave, 'Accept': 'application/json'})
          .timeout(limite);
      if (respuesta.statusCode != 200) return null;
      final filas = jsonDecode(utf8.decode(respuesta.bodyBytes));
      if (filas is! List || filas.isEmpty || filas.first is! Map<String, dynamic>) return null;
      return evaluar(filas.first as Map<String, dynamic>, _shaActual);
    } catch (_) {
      // Un fallo de red aquí no debe molestar a nadie.
      return null;
    }
  }

  /// Separada de la consulta para probarla sin red.
  static ActualizacionDisponible? evaluar(Map<String, dynamic>? fila, String shaActual) {
    if (fila == null) return null;
    final shaServidor = fila['build_sha'];
    final apkUrl = fila['apk_url'];
    if (shaServidor is! String || apkUrl is! String || shaServidor == shaActual) return null;
    final fecha = fila['actualizado_en'];
    return ActualizacionDisponible(
      apkUrl: apkUrl,
      publicadaEn: fecha is String ? DateTime.tryParse(fecha)?.toLocal() : null,
    );
  }
}
