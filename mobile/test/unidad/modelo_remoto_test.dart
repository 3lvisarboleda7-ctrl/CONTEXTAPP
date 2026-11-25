import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'package:contextapp/datos/remoto/modelo_remoto.dart';

String _sesionDe(String uid) {
  final exp = DateTime.now().add(const Duration(hours: 1)).millisecondsSinceEpoch ~/ 1000;
  String parte(Map<String, Object?> j) =>
      base64Url.encode(utf8.encode(jsonEncode(j))).replaceAll('=', '');
  return jsonEncode({
    'access_token': '${parte({'alg': 'HS256', 'typ': 'JWT'})}.${parte({'sub': uid, 'exp': exp})}.firma',
    'token_type': 'bearer',
    'expires_in': 3600,
    'expires_at': exp,
    'refresh_token': 'r-$uid',
    'user': {
      'id': uid,
      'aud': 'authenticated',
      'created_at': '2026-10-12T00:00:00Z',
      'app_metadata': <String, Object?>{},
      'user_metadata': <String, Object?>{},
    },
  });
}

const _clave = 'sb-localhost-auth-token';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late List<http.Request> pedidos;
  late List<Map<String, Object?>> filas;
  late SupabaseClient cliente;
  late ModeloSupabase remoto;

  setUp(() {
    SharedPreferences.setMockInitialValues({_clave: _sesionDe('p1')});
    pedidos = [];
    filas = [];
    cliente = SupabaseClient(
      'http://localhost',
      'clave-publica',
      httpClient: MockClient((pedido) async {
        pedidos.add(pedido);
        return pedido.url.path.startsWith('/storage/')
            ? http.Response.bytes([1, 2, 3], 200, request: pedido)
            : http.Response(jsonEncode(filas), 200, request: pedido, headers: {'content-type': 'application/json'});
      }),
      authOptions: const AuthClientOptions(autoRefreshToken: false),
    );
    remoto = ModeloSupabase(cliente);
  });
  tearDown(() => cliente.dispose());

  test('pide solo la fila vigente, con la sesión del disco', () async {
    filas = [
      {
        'participante_id': 'p1',
        'version': 'v1',
        'grupo_variables': 'LT',
        'umbral_medio': 1,
        'umbral_alto': 2,
        'ruta_onnx': 'p1/v1.onnx',
        'sha256': 'a',
        'ruta_perfil': 'p1/v1.perfil.json',
        'sha256_perfil': 'b',
      },
    ];

    final ficha = (await remoto.vigente())!;

    expect((ficha.version, ficha.sha256Perfil), ('v1', 'b'));
    final url = pedidos.single.url;
    expect(url.path, '/rest/v1/modelos');
    expect(url.queryParameters['vigente'], 'eq.true');
    expect(url.queryParameters['select'], contains('sha256_perfil'));
    expect(pedidos.single.headers['Authorization'], isNot(contains('clave-publica')));
  });

  test('sin fila vigente da nulo', () async {
    expect(await remoto.vigente(), isNull);
  });

  test('baja del bucket de modelos', () async {
    expect(await remoto.bajar('p1/v1.onnx'), [1, 2, 3]);
    expect(pedidos.single.url.path, endsWith('/modelos/p1/v1.onnx'));
  });

  test('sabe si la sesión del disco sigue siendo la del participante', () async {
    expect(await remoto.sigueSiendo('p1'), isTrue);
    expect(await remoto.sigueSiendo('p2'), isFalse);

    // Otro motor cerró la sesión, o entró otra cuenta.
    SharedPreferences.setMockInitialValues({_clave: _sesionDe('p2')});
    expect(await remoto.sigueSiendo('p1'), isFalse);
    SharedPreferences.setMockInitialValues({});
    expect(await remoto.sigueSiendo('p2'), isFalse);
  });
}
