import 'dart:convert';

import 'package:crypto/crypto.dart';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

/// Solo en dev: deja en el registro de Android (`adb logcat -s flutter`) cada
/// renovación de la sesión de Supabase, para encontrar qué parte de la app
/// presenta un refresh token viejo (docs/HALLAZGOS.md → sesiones revocadas).
///
/// Supabase revoca la sesión entera cuando alguien usa un token de dos o más
/// renovaciones atrás pasado el intervalo de reutilización. Con estas líneas
/// se ve qué motor lo hizo (la pantalla o el de segundo plano), con qué token,
/// qué respondió el servidor y desde qué código de la app salió la petición.
///
/// Nunca escribe un token: solo una huella (los 8 primeros caracteres de su
/// SHA-256), que sirve para seguir la cadena de renovaciones y no permite
/// reconstruirlo.
abstract final class RegistroSesion {
  static void Function(String)? _salida;
  static String _motor = '';

  /// Lo llama cada motor al arrancar, solo en el flavor dev. [salida] existe
  /// para las pruebas; por defecto es `debugPrint`, que en una APK de release
  /// sí llega al registro de Android (a diferencia de `dart:developer`).
  static void activar(String motor, {void Function(String)? salida}) {
    _motor = motor;
    _salida = salida ?? debugPrint;
  }

  /// Vuelve al estado inicial, en el que no se escribe nada (pruebas).
  static void desactivar() {
    _salida = null;
    _motor = '';
  }

  static bool get activo => _salida != null;

  static void anotar(String mensaje) => _salida?.call('ContextApp.Sesion [$_motor] $mensaje');

  /// Los 8 primeros caracteres del SHA-256 de [token], o «-» si no hay.
  static String huella(String? token) {
    if (token == null || token.isEmpty) return '-';
    return sha256.convert(utf8.encode(token)).toString().substring(0, 8);
  }

  /// Las primeras líneas de la pila que son código de la app: dicen quién
  /// pidió la renovación (SesionCompartida o una consulta suelta).
  static String origen(StackTrace pila) {
    final propias = pila
        .toString()
        .split('\n')
        .where((l) => l.contains('package:contextapp/') && !l.contains('registro_sesion.dart'))
        .map((l) => l.replaceFirst(RegExp(r'^#\d+\s+'), '').trim())
        .take(4)
        .toList();
    return propias.isEmpty ? 'sin código de la app en la pila' : propias.join(' <- ');
  }
}

/// Cliente HTTP que anota las peticiones de renovación de sesión
/// (`POST /auth/v1/token?grant_type=refresh_token`) y deja pasar el resto tal cual.
class ClienteConRegistro extends http.BaseClient {
  ClienteConRegistro([http.Client? interno]) : _interno = interno ?? http.Client();

  final http.Client _interno;

  static bool esRenovacion(http.BaseRequest pedido) =>
      pedido.method == 'POST' &&
      pedido.url.path.endsWith('/auth/v1/token') &&
      pedido.url.queryParameters['grant_type'] == 'refresh_token';

  @override
  Future<http.StreamedResponse> send(http.BaseRequest pedido) async {
    if (!RegistroSesion.activo || !esRenovacion(pedido)) return _interno.send(pedido);

    final usado = pedido is http.Request ? _campo(pedido.body, 'refresh_token') : null;
    final origen = RegistroSesion.origen(StackTrace.current);
    final inicio = DateTime.now();
    final http.StreamedResponse respuesta;
    final List<int> bytes;
    try {
      respuesta = await _interno.send(pedido);
    } catch (e) {
      RegistroSesion.anotar(
        'renovación con ${RegistroSesion.huella(usado)} sin respuesta '
        '(${e.runtimeType}) tras ${DateTime.now().difference(inicio).inMilliseconds} ms; '
        'origen: $origen',
      );
      rethrow;
    }
    // Se lee entera para anotarla y se devuelve una copia idéntica. Un cuerpo
    // cortado también se anota: es el caso en que el servidor ya rotó el token
    // y el celular nunca recibió el nuevo.
    try {
      bytes = await respuesta.stream.toBytes();
    } catch (e) {
      RegistroSesion.anotar(
        'renovación con ${RegistroSesion.huella(usado)} -> HTTP ${respuesta.statusCode} '
        'pero el cuerpo se cortó (${e.runtimeType}) tras '
        '${DateTime.now().difference(inicio).inMilliseconds} ms; origen: $origen',
      );
      rethrow;
    }
    final cuerpo = utf8.decode(bytes, allowMalformed: true);
    final resultado = respuesta.statusCode == 200
        ? 'nuevo ${RegistroSesion.huella(_campo(cuerpo, 'refresh_token'))}'
        : 'error ${_campo(cuerpo, 'error_code') ?? _campo(cuerpo, 'code') ?? '?'}';
    RegistroSesion.anotar(
      'renovación con ${RegistroSesion.huella(usado)} -> HTTP ${respuesta.statusCode} '
      '$resultado en ${DateTime.now().difference(inicio).inMilliseconds} ms; origen: $origen',
    );
    return http.StreamedResponse(
      Stream.value(bytes),
      respuesta.statusCode,
      contentLength: bytes.length,
      request: respuesta.request,
      headers: respuesta.headers,
      isRedirect: respuesta.isRedirect,
      persistentConnection: respuesta.persistentConnection,
      reasonPhrase: respuesta.reasonPhrase,
    );
  }

  @override
  void close() => _interno.close();

  static String? _campo(String json, String clave) {
    try {
      final valor = (jsonDecode(json) as Map<String, dynamic>)[clave];
      return valor?.toString();
    } catch (_) {
      return null;
    }
  }
}
