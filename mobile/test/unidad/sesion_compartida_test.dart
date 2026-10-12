import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'package:contextapp/datos/remoto/sesion_compartida.dart';

/// Una sesión vigente: `recoverSession` la adopta sin ir a la red.
String _sesion(String refreshToken, {String usuario = 'u-1'}) => jsonEncode({
  'access_token': 'acceso-$refreshToken',
  'token_type': 'bearer',
  'expires_in': 3600,
  'expires_at': DateTime.now().add(const Duration(hours: 1)).millisecondsSinceEpoch ~/ 1000,
  'refresh_token': refreshToken,
  'user': {
    'id': usuario,
    'aud': 'authenticated',
    'created_at': '2026-10-12T00:00:00Z',
    'app_metadata': <String, Object?>{},
    'user_metadata': <String, Object?>{},
  },
});

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const clave = 'sb-localhost-auth-token';

  late SupabaseClient cliente;

  setUp(() {
    cliente = SupabaseClient(
      'http://localhost',
      'clave-publica',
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
    expect(await AlmacenSesion(clave).accessToken(), _sesion('C'));
    await AlmacenSesion(clave).removePersistedSession();
    expect(await AlmacenSesion(clave).hasAccessToken(), isFalse);
  });
}
