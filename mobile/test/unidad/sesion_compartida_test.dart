import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'package:contextapp/datos/remoto/sesion_compartida.dart';

/// Un JWT sin firma válida: gotrue calcula el vencimiento leyendo su `exp`,
/// no el campo `expires_at` de la sesión.
String _jwt(int exp) {
  String parte(Map<String, Object?> j) =>
      base64Url.encode(utf8.encode(jsonEncode(j))).replaceAll('=', '');
  return '${parte({'alg': 'HS256', 'typ': 'JWT'})}.${parte({'sub': 'u-1', 'exp': exp})}.firma';
}

/// Una sesión de Supabase. Vigente: se adopta sin ir a la red. Vencida: hay
/// que renovarla contra `/auth/v1/token?grant_type=refresh_token`.
Map<String, Object?> _datosSesion(String refreshToken, {bool vencida = false}) {
  final exp = DateTime.now().add(Duration(hours: vencida ? -1 : 1)).millisecondsSinceEpoch ~/ 1000;
  return {
    'access_token': _jwt(exp),
    'token_type': 'bearer',
    'expires_in': 3600,
    'expires_at': exp,
    'refresh_token': refreshToken,
    'user': {
      'id': 'u-1',
      'aud': 'authenticated',
      'created_at': '2026-10-12T00:00:00Z',
      'app_metadata': <String, Object?>{},
      'user_metadata': <String, Object?>{},
    },
  };
}

String _sesion(String refreshToken, {bool vencida = false}) =>
    jsonEncode(_datosSesion(refreshToken, vencida: vencida));

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const clave = 'sb-localhost-auth-token';

  late SupabaseClient cliente;

  /// Los refresh tokens que recibió el servidor de autenticación simulado.
  late List<String> renovaciones;

  setUp(() {
    renovaciones = [];
    final servidor = MockClient((pedido) async {
      if (pedido.url.path.endsWith('/auth/v1/token') &&
          pedido.url.queryParameters['grant_type'] == 'refresh_token') {
        renovaciones.add((jsonDecode(pedido.body) as Map)['refresh_token'] as String);
        return http.Response(jsonEncode(_datosSesion('nuevo')), 200);
      }
      return http.Response('{}', 200);
    });
    cliente = SupabaseClient(
      'http://localhost',
      'clave-publica',
      httpClient: servidor,
      authOptions: const AuthClientOptions(autoRefreshToken: false),
    );
  });

  tearDown(() => cliente.dispose());

  test('usa la misma clave que supabase_flutter', () {
    expect(
      AlmacenSesion.paraUrl('https://lkuetwpkobgjukeekkyq.supabase.co').clave,
      'sb-lkuetwpkobgjukeekkyq-auth-token',
    );
  });

  test('adopta la sesión que el otro motor dejó en el disco', () async {
    // La app tiene en memoria el token A; el worker lo rotó y guardó el B.
    await cliente.auth.recoverSession(_sesion('A'));
    SharedPreferences.setMockInitialValues({clave: _sesion('B')});

    await SesionCompartida(cliente).alDia();

    expect(cliente.auth.currentSession?.refreshToken, 'B');
  });

  test('una sesión vencida se renueva con el token del disco, sin cerrarla', () async {
    // Así se perdió la sesión a las 11:25 del 12/10: con la renovación
    // automática apagada, recoverSession cerraba la sesión vencida.
    await cliente.auth.recoverSession(_sesion('A'));
    SharedPreferences.setMockInitialValues({clave: _sesion('B', vencida: true)});

    await SesionCompartida(cliente).alDia();

    expect(renovaciones, ['B'], reason: 'con el token del disco, no con el de memoria');
    expect(cliente.auth.currentSession?.refreshToken, 'nuevo');
  });

  test('si el otro motor cerró la sesión, este también la cierra', () async {
    await cliente.auth.recoverSession(_sesion('A'));
    SharedPreferences.setMockInitialValues({});

    await SesionCompartida(cliente).alDia();

    expect(cliente.auth.currentSession, isNull);
  });

  test('con la misma sesión vigente no cambia nada', () async {
    await cliente.auth.recoverSession(_sesion('A'));
    final antes = cliente.auth.currentSession;
    SharedPreferences.setMockInitialValues({clave: _sesion('A')});

    await SesionCompartida(cliente).alDia();

    expect(identical(cliente.auth.currentSession, antes), isTrue);
  });

  test('el almacén relee el disco: dos instancias ven lo mismo', () async {
    SharedPreferences.setMockInitialValues({});
    await AlmacenSesion(clave).persistSession(_sesion('C'));
    expect(await AlmacenSesion(clave).guardada(), _sesion('C'));
    await AlmacenSesion(clave).removePersistedSession();
    expect(await AlmacenSesion(clave).guardada(), isNull);
  });

  test('supabase_flutter no ve la sesión guardada y no puede cerrarla al arrancar', () async {
    // Supabase.initialize restaura con recoverSession, que con la renovación
    // automática apagada cierra y BORRA una sesión vencida: así se perdió a las
    // 11:25 y a las 12:43 del 12/10.
    SharedPreferences.setMockInitialValues({clave: _sesion('D', vencida: true)});
    final almacen = AlmacenSesion(clave);
    expect(await almacen.hasAccessToken(), isFalse);
    expect(await almacen.accessToken(), isNull);
    expect(await almacen.guardada(), isNotNull, reason: 'sigue en el disco para alDia');
  });
}
