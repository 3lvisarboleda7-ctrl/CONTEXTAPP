import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'package:contextapp/datos/remoto/registro_sesion.dart';
import 'package:contextapp/datos/remoto/sesion_compartida.dart';

String _jwt(int exp) {
  String parte(Map<String, Object?> j) =>
      base64Url.encode(utf8.encode(jsonEncode(j))).replaceAll('=', '');
  return '${parte({'alg': 'HS256', 'typ': 'JWT'})}.${parte({'sub': 'u-1', 'exp': exp})}.firma';
}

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

final _renovar = Uri.parse('http://localhost/auth/v1/token?grant_type=refresh_token');

/// Devuelve exactamente la respuesta recibida, sin la copia que hace MockClient.
class _ClienteDeRespuesta extends http.BaseClient {
  _ClienteDeRespuesta(this.responder);

  final http.StreamedResponse Function(http.BaseRequest) responder;

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async => responder(request);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const clave = 'sb-localhost-auth-token';

  late List<String> lineas;

  setUp(() {
    lineas = [];
    SharedPreferences.setMockInitialValues({});
  });

  tearDown(RegistroSesion.desactivar);

  group('huella', () {
    test('8 caracteres hexadecimales, estable y distinta por token', () {
      final a = RegistroSesion.huella('abcdefghijkl');
      expect(a, matches(RegExp(r'^[0-9a-f]{8}$')));
      expect(RegistroSesion.huella('abcdefghijkl'), a);
      expect(RegistroSesion.huella('abcdefghijkm'), isNot(a));
    });

    test('nunca contiene el token', () {
      const token = 'a1b2c3d4';
      expect(RegistroSesion.huella(token), isNot(contains(token)));
    });

    test('sin token: un guion', () {
      expect(RegistroSesion.huella(null), '-');
      expect(RegistroSesion.huella(''), '-');
    });
  });

  group('origen', () {
    test('hasta 4 marcos de la app, sin el propio registro ni los de otros paquetes', () {
      final pila = StackTrace.fromString([
        '#0      ClienteConRegistro.send (package:contextapp/datos/remoto/registro_sesion.dart:81:5)',
        '#1      BaseClient._sendUnstreamed (package:http/src/base_client.dart:93:38)',
        '#2      GoTrueClient._callRefreshToken (package:gotrue/src/gotrue_client.dart:1552:3)',
        '#3      SesionCompartida._alDia (package:contextapp/datos/remoto/sesion_compartida.dart:57:7)',
        '#4      SesionCompartida.alDia (package:contextapp/datos/remoto/sesion_compartida.dart:31:41)',
        '#5      PublicadorEventos.publicar (package:contextapp/datos/remoto/publicador_eventos.dart:109:9)',
        '#6      Sincronizador.sincronizar (package:contextapp/servicios/sincronizador.dart:80:5)',
        '#7      sincronizarEnSegundoPlano (package:contextapp/servicios/segundo_plano.dart:71:8)',
      ].join('\n'));
      expect(
        RegistroSesion.origen(pila),
        'SesionCompartida._alDia (package:contextapp/datos/remoto/sesion_compartida.dart:57:7) <- '
        'SesionCompartida.alDia (package:contextapp/datos/remoto/sesion_compartida.dart:31:41) <- '
        'PublicadorEventos.publicar (package:contextapp/datos/remoto/publicador_eventos.dart:109:9) <- '
        'Sincronizador.sincronizar (package:contextapp/servicios/sincronizador.dart:80:5)',
      );
    });

    test('sin código de la app en la pila, lo dice', () {
      final pila = StackTrace.fromString('#0      main (package:gotrue/src/x.dart:1:1)');
      expect(RegistroSesion.origen(pila), 'sin código de la app en la pila');
    });
  });

  group('ClienteConRegistro', () {
    test('desactivado (recolección): no escribe nada y deja pasar la renovación', () async {
      var llegaron = 0;
      final cliente = ClienteConRegistro(
        MockClient((_) async {
          llegaron++;
          return http.Response(jsonEncode(_datosSesion('nuevo')), 200);
        }),
      );
      final r = await cliente.post(_renovar, body: jsonEncode({'refresh_token': 'viejo'}));
      expect(r.statusCode, 200);
      expect(llegaron, 1);
      expect(RegistroSesion.activo, isFalse);
    });

    test('desactivado: devuelve la respuesta original antes de consumir el cuerpo', () async {
      var escuchado = false;
      final cuerpo = Stream<List<int>>.multi((salida) {
        escuchado = true;
        salida.add([1, 2, 3]);
        salida.add([255, 0]);
        salida.close();
      });
      final pedido = http.Request('POST', _renovar);
      final respuesta = http.StreamedResponse(
        cuerpo,
        503,
        request: pedido,
        headers: {'retry-after': '120'},
      );
      final cliente = ClienteConRegistro(
        _ClienteDeRespuesta((recibido) {
          expect(recibido, same(pedido));
          return respuesta;
        }),
      );
      addTearDown(cliente.close);

      final devuelta = await cliente.send(pedido);
      expect(devuelta, same(respuesta));
      expect(escuchado, isFalse);
      expect(await devuelta.stream.toBytes(), [1, 2, 3, 255, 0]);
    });

    test('anota la renovación con el token usado, el nuevo y el motor', () async {
      RegistroSesion.activar('pantalla', salida: lineas.add);
      final cliente = ClienteConRegistro(
        MockClient((_) async => http.Response(jsonEncode(_datosSesion('nuevo')), 200)),
      );
      final r = await cliente.post(_renovar, body: jsonEncode({'refresh_token': 'viejo'}));

      expect(lineas, hasLength(1));
      final linea = lineas.single;
      expect(linea, startsWith('ContextApp.Sesion [pantalla] '));
      expect(linea, contains('renovación con ${RegistroSesion.huella('viejo')}'));
      expect(linea, contains('HTTP 200 nuevo ${RegistroSesion.huella('nuevo')}'));
      expect(linea, isNot(contains('viejo')), reason: 'nunca el token en claro');
      expect(linea, isNot(contains('"nuevo"')));
      // Quien llamó recibe la respuesta intacta.
      expect((jsonDecode(r.body) as Map)['refresh_token'], 'nuevo');
    });

    test('anota el código de error del servidor', () async {
      RegistroSesion.activar('segundo plano', salida: lineas.add);
      final cliente = ClienteConRegistro(
        MockClient(
          (_) async => http.Response(
            jsonEncode({'code': 400, 'error_code': 'refresh_token_already_used', 'msg': 'x'}),
            400,
          ),
        ),
      );
      final r = await cliente.post(_renovar, body: jsonEncode({'refresh_token': 'abuelo'}));
      expect(r.statusCode, 400);
      expect(lineas.single, contains('[segundo plano]'));
      expect(lineas.single, contains('HTTP 400 error refresh_token_already_used'));
    });

    test('un código de error numérico también se anota', () async {
      RegistroSesion.activar('pantalla', salida: lineas.add);
      final cliente = ClienteConRegistro(
        MockClient((_) async => http.Response(jsonEncode({'code': 429, 'msg': 'x'}), 429)),
      );
      await cliente.post(_renovar, body: jsonEncode({'refresh_token': 'viejo'}));
      expect(lineas.single, contains('HTTP 429 error 429'));
    });

    test('la respuesta copiada conserva los encabezados (gotrue lee la versión de la API)', () async {
      RegistroSesion.activar('pantalla', salida: lineas.add);
      final encabezados = {
        'content-type': 'application/json',
        'x-supabase-api-version': '2024-01-01',
      };
      final cliente = ClienteConRegistro(
        MockClient(
          (_) async => http.Response(
            jsonEncode({'error_code': 'refresh_token_already_used'}),
            400,
            headers: encabezados,
          ),
        ),
      );
      final r = await cliente.post(_renovar, body: jsonEncode({'refresh_token': 'viejo'}));
      expect(r.headers, encabezados);
    });

    test('sin respuesta: lo anota y deja pasar la excepción', () async {
      RegistroSesion.activar('pantalla', salida: lineas.add);
      final cliente = ClienteConRegistro(
        MockClient((_) async => throw http.ClientException('sin red')),
      );
      await expectLater(
        cliente.post(_renovar, body: jsonEncode({'refresh_token': 'viejo'})),
        throwsA(isA<http.ClientException>()),
      );
      expect(lineas.single, contains('sin respuesta (ClientException)'));
    });

    test('si el cuerpo se corta a mitad, lo anota y deja pasar la excepción', () async {
      // El servidor ya rotó el token y el celular nunca recibe el nuevo.
      RegistroSesion.activar('pantalla', salida: lineas.add);
      final cliente = ClienteConRegistro(
        MockClient.streaming((pedido, _) async {
          final cuerpo = StreamController<List<int>>();
          cuerpo.add(utf8.encode('{"access_token":"a'));
          cuerpo.addError(http.ClientException('corte'));
          cuerpo.close();
          return http.StreamedResponse(cuerpo.stream, 200, request: pedido);
        }),
      );
      await expectLater(
        cliente.post(_renovar, body: jsonEncode({'refresh_token': 'viejo'})),
        throwsA(isA<http.ClientException>()),
      );
      expect(lineas.single, contains('renovación con ${RegistroSesion.huella('viejo')} -> HTTP 200'));
      expect(lineas.single, contains('el cuerpo se cortó (ClientException)'));
    });

    test('lo que no es una renovación pasa sin anotarse', () async {
      RegistroSesion.activar('pantalla', salida: lineas.add);
      final cliente = ClienteConRegistro(MockClient((_) async => http.Response('[]', 200)));
      await cliente.get(Uri.parse('http://localhost/rest/v1/app_config'));
      // Mismo camino que una renovación, pero no es un POST.
      await cliente.get(_renovar);
      await cliente.post(
        Uri.parse('http://localhost/auth/v1/token?grant_type=password'),
        body: jsonEncode({'email': 'x', 'password': 'y'}),
      );
      expect(lineas, isEmpty);
    });
  });

  group('con Supabase', () {
    late SupabaseClient supabase;
    late List<String> usados;

    setUp(() {
      usados = [];
      supabase = SupabaseClient(
        'http://localhost',
        'clave-publica',
        httpClient: ClienteConRegistro(
          MockClient((pedido) async {
            if (ClienteConRegistro.esRenovacion(pedido)) {
              usados.add((jsonDecode(pedido.body) as Map)['refresh_token'] as String);
              return http.Response(jsonEncode(_datosSesion('nuevo')), 200);
            }
            return http.Response(
              '[]',
              200,
              request: pedido,
              headers: {'content-type': 'application/json'},
            );
          }),
        ),
        authOptions: const AuthClientOptions(autoRefreshToken: false),
      );
    });

    tearDown(() => supabase.dispose());

    test('una consulta suelta renueva con el token de memoria, sin pasar por el disco', () async {
      // Lo que se encontró el 14/11: el cliente de Supabase renueva la sesión
      // de memoria antes de cada consulta si está vencida, aunque en el disco
      // haya una más nueva. Esta prueba lo deja fijado.
      RegistroSesion.activar('pantalla', salida: lineas.add);
      SharedPreferences.setMockInitialValues({clave: _sesion('del-disco')});
      await supabase.auth.recoverSession(_sesion('de-memoria'));
      // recoverSession con una vencida la cerraría: se vence "a mano" después.
      await supabase.auth.setInitialSession(_sesion('de-memoria', vencida: true));

      await supabase.from('app_config').select();

      expect(usados, ['de-memoria'], reason: 'renovó con el de memoria, no con el del disco');
      expect(lineas.single, contains('renovación con ${RegistroSesion.huella('de-memoria')}'));
    });

    test('SesionCompartida anota qué leyó y desde dónde salió la renovación', () async {
      RegistroSesion.activar('segundo plano', salida: lineas.add);
      SharedPreferences.setMockInitialValues({clave: _sesion('del-disco', vencida: true)});

      await SesionCompartida(supabase).alDia();

      expect(usados, ['del-disco']);
      expect(
        lineas.first,
        contains('alDia: disco ${RegistroSesion.huella('del-disco')}, memoria -; el disco venció'),
      );
      final renovacion = lineas.firstWhere((l) => l.contains('renovación con'));
      final origen = renovacion.split('origen: ').last;
      expect(origen, startsWith('SesionCompartida'), reason: 'el origen dice quién la pidió');
      expect(origen, contains('sesion_compartida.dart'));
      expect(origen, isNot(contains('registro_sesion.dart')), reason: 'sin el propio registro');
    });

    test('SesionCompartida anota qué token de memoria cierra cuando el disco quedó vacío', () async {
      RegistroSesion.activar('pantalla', salida: lineas.add);
      SharedPreferences.setMockInitialValues({});
      await supabase.auth.recoverSession(_sesion('de-memoria'));

      await SesionCompartida(supabase).alDia();

      expect(
        lineas.first,
        'ContextApp.Sesion [pantalla] alDia: disco vacío, memoria '
        '${RegistroSesion.huella('de-memoria')} -> cierra la local',
      );
      expect(supabase.auth.currentSession, isNull);
    });

    test('SesionCompartida anota cuando adopta la sesión vigente del disco', () async {
      RegistroSesion.activar('pantalla', salida: lineas.add);
      SharedPreferences.setMockInitialValues({clave: _sesion('del-disco')});
      await supabase.auth.recoverSession(_sesion('de-memoria'));

      await SesionCompartida(supabase).alDia();

      expect(usados, isEmpty, reason: 'vigente: no hace falta renovar');
      expect(
        lineas,
        contains(
          'ContextApp.Sesion [pantalla] alDia: disco ${RegistroSesion.huella('del-disco')}, '
          'memoria ${RegistroSesion.huella('de-memoria')}; el disco está vigente -> adopta la del disco',
        ),
      );
    });
  });

  group('AlmacenSesion', () {
    test('anota cuando el disco cambia de token, y cuando se borra', () async {
      RegistroSesion.activar('pantalla', salida: lineas.add);
      final almacen = AlmacenSesion(clave);

      await almacen.persistSession(_sesion('A'));
      await almacen.persistSession(_sesion('A')); // mismo token: no se repite
      await almacen.persistSession(_sesion('B'));
      await almacen.removePersistedSession();

      expect(lineas, [
        'ContextApp.Sesion [pantalla] disco: guarda ${RegistroSesion.huella('A')} (tenía -)',
        'ContextApp.Sesion [pantalla] disco: guarda ${RegistroSesion.huella('B')} '
            '(tenía ${RegistroSesion.huella('A')})',
        'ContextApp.Sesion [pantalla] disco: borra la sesión (tenía ${RegistroSesion.huella('B')})',
      ]);
      expect(await almacen.guardada(), isNull);
    });

    test('desactivado guarda y borra igual, sin anotar', () async {
      final almacen = AlmacenSesion(clave);
      await almacen.persistSession(_sesion('A'));
      expect(jsonDecode((await almacen.guardada())!)['refresh_token'], 'A');
      await almacen.removePersistedSession();
      expect(await almacen.guardada(), isNull);
      expect(lineas, isEmpty);
    });
  });
}
