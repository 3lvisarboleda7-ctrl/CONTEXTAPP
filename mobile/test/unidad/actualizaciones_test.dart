import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:contextapp/datos/nativo/instalador.dart';
import 'package:contextapp/datos/remoto/actualizaciones.dart';
import 'package:contextapp/servicios/actualizacion_en_app.dart';
import 'package:contextapp/ui/comun/con_aviso_actualizacion.dart';

void main() {
  // Los mismos casos que en Sistema-Inteligente-Ventas, de donde viene el servicio.
  group('evaluar', () {
    test('sin fila en app_config, no hay nada que avisar', () {
      expect(Actualizaciones.evaluar(null, 'abc123'), isNull);
    });

    test('mismo sha que el instalado: sin aviso', () {
      final fila = {'build_sha': 'abc123', 'apk_url': 'https://x/app.apk'};
      expect(Actualizaciones.evaluar(fila, 'abc123'), isNull);
    });

    test('sha distinto: avisa con la URL de la APK', () {
      final fila = {'build_sha': 'nuevo456', 'apk_url': 'https://x/app.apk'};
      expect(Actualizaciones.evaluar(fila, 'abc123')?.apkUrl, 'https://x/app.apk');
    });

    test('fila sin build_sha o sin apk_url: no revienta, no avisa', () {
      expect(Actualizaciones.evaluar({'apk_url': 'https://x/app.apk'}, 'abc'), isNull);
      expect(Actualizaciones.evaluar({'build_sha': 'nuevo'}, 'abc'), isNull);
      expect(Actualizaciones.evaluar({'build_sha': 1, 'apk_url': 'https://x/app.apk'}, 'abc'), isNull);
    });
  });

  group('comprobar', () {
    late List<http.Request> pedidos;

    Actualizaciones con(
      Future<http.Response> Function(http.Request) servidor, {
      String sha = 'abc123',
      String rama = 'main',
      String url = 'https://ref.supabase.co',
      String clave = 'sb_publishable_x',
      Duration limite = Actualizaciones.limitePorDefecto,
    }) {
      return Actualizaciones(
        cliente: MockClient((p) {
          pedidos.add(p);
          return servidor(p);
        }),
        url: url,
        clave: clave,
        shaActual: sha,
        rama: rama,
        limite: limite,
      );
    }

    setUp(() => pedidos = []);

    final fila = jsonEncode([
      {'build_sha': 'nuevo456', 'apk_url': 'https://x/app.apk'},
    ]);

    test('lee app_config por REST con la clave publicable y sin sesión', () async {
      final r = await con((_) async => http.Response(fila, 200)).comprobar();
      expect(r?.apkUrl, 'https://x/app.apk');

      final p = pedidos.single;
      expect(p.method, 'GET');
      expect(p.url.toString(), startsWith('https://ref.supabase.co/rest/v1/app_config?'));
      expect(p.url.queryParameters, {'select': 'build_sha,apk_url', 'rama': 'eq.main'});
      expect(p.headers['apikey'], 'sb_publishable_x');
      // Sin el token de nadie: así no puede renovar ni gastar una sesión.
      expect(p.headers.containsKey('Authorization'), isFalse);
      expect(p.headers.containsKey('authorization'), isFalse);
    });

    test('una URL con barra final (o varias) no arma //rest', () async {
      for (final url in ['https://ref.supabase.co/', 'https://ref.supabase.co//']) {
        pedidos.clear();
        await con((_) async => http.Response(fila, 200), url: url).comprobar();
        expect(pedidos.single.url.path, '/rest/v1/app_config', reason: url);
      }
    });

    test('mismo sha publicado: sin aviso', () async {
      final r = await con(
        (_) async => http.Response(
          jsonEncode([
            {'build_sha': 'abc123', 'apk_url': 'https://x/app.apk'},
          ]),
          200,
        ),
      ).comprobar();
      expect(r, isNull);
    });

    test('rama sin fila, error del servidor o respuesta rara: sin aviso', () async {
      expect(await con((_) async => http.Response('[]', 200)).comprobar(), isNull);
      expect(await con((_) async => http.Response(fila, 500)).comprobar(), isNull);
      expect(await con((_) async => http.Response('no es json', 200)).comprobar(), isNull);
      expect(await con((_) async => http.Response('{"a":1}', 200)).comprobar(), isNull);
      expect(await con((_) async => http.Response('[1]', 200)).comprobar(), isNull);
    });

    test('sin red: sin aviso y sin excepción', () async {
      expect(await con((_) async => throw http.ClientException('sin red')).comprobar(), isNull);
    });

    test('una consulta colgada se abandona al llegar al límite', () async {
      final nunca = Completer<http.Response>();
      final r = await con((_) => nunca.future, limite: const Duration(milliseconds: 50)).comprobar();
      expect(r, isNull);
    });

    test('build local o sin configuración: ni siquiera consulta', () async {
      Future<http.Response> servidor(http.Request _) async => http.Response(fila, 200);
      expect(await con(servidor, sha: '').comprobar(), isNull);
      expect(await con(servidor, rama: '').comprobar(), isNull);
      expect(await con(servidor, url: '').comprobar(), isNull);
      expect(await con(servidor, clave: '').comprobar(), isNull);
      expect(pedidos, isEmpty);
    });
  });

  group('banner', () {
    Future<List<String>> montar(WidgetTester tester, ActualizacionDisponible? disponible) async {
      final abiertas = <String>[];
      await tester.pumpWidget(
        MaterialApp(
          home: ConAvisoActualizacion(
            comprobar: () async => disponible,
            abrir: (url) async => abiertas.add(url),
            child: const Scaffold(body: Text('pantalla')),
          ),
        ),
      );
      await tester.pumpAndSettle();
      return abiertas;
    }

    testWidgets('sin versión nueva no aparece', (tester) async {
      await montar(tester, null);
      expect(find.text('Hay una versión nueva'), findsNothing);
      expect(find.text('pantalla'), findsOneWidget);
    });

    testWidgets('con versión nueva, Actualizar abre la APK en el navegador', (tester) async {
      final abiertas = await montar(
        tester,
        const ActualizacionDisponible(apkUrl: 'https://x/app.apk'),
      );
      expect(find.text('Hay una versión nueva'), findsOneWidget);
      expect(find.text('pantalla'), findsOneWidget, reason: 'la pantalla sigue debajo');
      expect(find.byKey(const Key('dialogo-ofrecer-actualizacion')), findsNothing,
          reason: 'recolección no ofrece descargar dentro de la app');
      expect(
        find.text('Se descarga en el navegador. Al terminar, ábrela e instálala.'),
        findsOneWidget,
      );

      await tester.tap(find.text('Actualizar'));
      await tester.pump();
      expect(abiertas, ['https://x/app.apk']);
    });
  });

  group('dentro de la app (dev)', () {
    late StreamController<double?> descarga;
    late List<String> descargadas;
    late List<String> abiertas;
    late int instalaciones;
    late List<ResultadoInstalacion> respuestasInstalador;
    late int comprobaciones;

    setUp(() {
      descargadas = [];
      abiertas = [];
      instalaciones = 0;
      respuestasInstalador = [ResultadoInstalacion.abierto];
      comprobaciones = 0;
    });

    Future<void> montar(
      WidgetTester tester, {
      Future<ResultadoInstalacion> Function()? instalar,
    }) async {
      final navegador = GlobalKey<NavigatorState>();
      final enApp = ActualizacionEnApp(
        descargar: (url) {
          descargadas.add(url);
          descarga = StreamController<double?>();
          return descarga.stream;
        },
        instalar: () async {
          instalaciones++;
          if (instalar != null) return instalar();
          return respuestasInstalador.removeAt(0);
        },
      );
      await tester.pumpWidget(
        MaterialApp(
          navigatorKey: navegador,
          builder: (context, child) => ConAvisoActualizacion(
            comprobar: () async {
              comprobaciones++;
              return const ActualizacionDisponible(apkUrl: 'https://x/app.apk');
            },
            abrir: (url) async => abiertas.add(url),
            enApp: enApp,
            navegador: navegador,
            child: child!,
          ),
          home: const Scaffold(body: Text('pantalla')),
        ),
      );
      await tester.pumpAndSettle();
    }

    final ofrecer = find.byKey(const Key('dialogo-ofrecer-actualizacion'));
    final dialogoDescarga = find.byKey(const Key('dialogo-descarga'));

    testWidgets('ofrece la versión una sola vez; «Más tarde» deja solo el banner', (tester) async {
      await montar(tester);
      expect(ofrecer, findsOneWidget);
      expect(find.text('Se descarga aquí mismo. Al terminar, Android te pide confirmar.'), findsOneWidget);

      await tester.tap(find.text('Más tarde'));
      await tester.pumpAndSettle();
      expect(ofrecer, findsNothing);
      expect(descargadas, isEmpty);

      // Al volver al frente se vuelve a comprobar, pero no se vuelve a ofrecer.
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      expect(comprobaciones, 2);
      expect(ofrecer, findsNothing);
      expect(find.text('Hay una versión nueva'), findsOneWidget, reason: 'el banner sigue');
    });

    testWidgets('descarga con barra, abre el instalador y se cierra', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();

      expect(dialogoDescarga, findsOneWidget);
      expect(descargadas, ['https://x/app.apk']);
      expect(abiertas, isEmpty, reason: 'no va al navegador');

      descarga.add(0.0);
      await tester.pump();
      expect(find.text('Descargando: 0 %'), findsOneWidget);

      descarga.add(0.45);
      await tester.pump();
      expect(find.text('Descargando: 45 %'), findsOneWidget);
      final barra = tester.widget<LinearProgressIndicator>(find.byType(LinearProgressIndicator));
      expect(barra.value, 0.45);

      await descarga.close();
      await tester.pumpAndSettle();
      expect(instalaciones, 1);
      expect(dialogoDescarga, findsNothing, reason: 'el instalador de Android toma el control');
    });

    testWidgets('sin el permiso de instalar: lo explica y Reintentar descarga otra vez', (tester) async {
      respuestasInstalador = [ResultadoInstalacion.sinPermiso, ResultadoInstalacion.abierto];
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();
      descarga.add(1.0);
      await descarga.close();
      await tester.pumpAndSettle();

      expect(dialogoDescarga, findsOneWidget);
      expect(find.textContaining('Falta un permiso'), findsOneWidget);
      await tester.tap(find.text('Reintentar'));
      await tester.pump();
      expect(descargadas, hasLength(2));
      descarga.add(1.0);
      await descarga.close();
      await tester.pumpAndSettle();
      expect(instalaciones, 2);
      expect(dialogoDescarga, findsNothing);
    });

    testWidgets('si la descarga falla, no instala y ofrece reintentar', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();
      descarga.add(0.3);
      descarga.addError(const HttpExceptionFalsa());
      await tester.pumpAndSettle();

      expect(find.textContaining('No se pudo descargar'), findsOneWidget);
      expect(find.text('Reintentar'), findsOneWidget);
      expect(instalaciones, 0);
    });

    testWidgets('Cancelar cierra el diálogo y corta la descarga', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();
      descarga.add(0.1);
      await tester.pump();
      expect(descarga.hasListener, isTrue);

      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
      expect(dialogoDescarga, findsNothing);
      expect(descarga.hasListener, isFalse);
      expect(instalaciones, 0);
    });

    testWidgets('con la oferta abierta, el banner no responde (no hay doble descarga)', (tester) async {
      await montar(tester);
      expect(ofrecer, findsOneWidget);
      // El banner está encima del Navigator: la barrera del diálogo no lo tapa.
      await tester.tap(find.text('Actualizar'), warnIfMissed: false);
      await tester.pump();
      await tester.pump();
      expect(dialogoDescarga, findsNothing);
      expect(descargadas, isEmpty);

      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();
      descarga.add(1.0);
      await descarga.close();
      await tester.pumpAndSettle();
      expect(descargadas, hasLength(1));
      expect(instalaciones, 1);
      expect(ofrecer, findsNothing, reason: 'no queda una oferta viva para descargar otra vez');
    });

    testWidgets('después de cancelar, el banner vuelve a descargar', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
      expect(dialogoDescarga, findsNothing);

      await tester.tap(find.text('Actualizar'));
      await tester.pump();
      await tester.pump();
      expect(descargadas, hasLength(2));
      expect(dialogoDescarga, findsOneWidget);
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
    });

    testWidgets('durante la descarga, el banner no abre otra', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();
      descarga.add(0.2);
      await tester.pump();

      await tester.tap(find.text('Actualizar'), warnIfMissed: false);
      await tester.pump();
      await tester.pump();
      expect(descargadas, hasLength(1));
      expect(dialogoDescarga, findsOneWidget);
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
    });

    testWidgets('tocar fuera de la oferta la cierra sin descargar', (tester) async {
      await montar(tester);
      await tester.tapAt(const Offset(5, 590));
      await tester.pumpAndSettle();
      expect(ofrecer, findsNothing);
      expect(descargadas, isEmpty);
    });

    testWidgets('tocar fuera del diálogo de descarga no lo cierra', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();
      descarga.add(0.4);
      await tester.pump();

      await tester.tapAt(const Offset(5, 590));
      await tester.pump();
      await tester.pump();
      expect(dialogoDescarga, findsOneWidget);
      expect(descarga.hasListener, isTrue, reason: 'la descarga sigue');
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
    });

    testWidgets('mientras se abre el instalador: barra llena y lo dice', (tester) async {
      final instalador = Completer<ResultadoInstalacion>();
      await montar(tester, instalar: () => instalador.future);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();
      await descarga.close(); // sin ningún porcentaje antes
      await tester.pump();
      await tester.pump();

      expect(find.text('Abriendo el instalador…'), findsOneWidget);
      final barra = tester.widget<LinearProgressIndicator>(find.byType(LinearProgressIndicator));
      expect(barra.value, 1);

      instalador.complete(ResultadoInstalacion.abierto);
      await tester.pumpAndSettle();
      expect(dialogoDescarga, findsNothing);
    });

    testWidgets('si el canal del instalador falla, lo dice y no se cierra', (tester) async {
      await montar(tester, instalar: () async => throw PlatformException(code: 'x'));
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump();
      await descarga.close();
      await tester.pumpAndSettle();

      expect(dialogoDescarga, findsOneWidget);
      expect(find.text('No se pudo abrir el instalador. Vuelve a intentarlo.'), findsOneWidget);
      expect(find.text('Reintentar'), findsOneWidget);
    });

    testWidgets('el banner también descarga dentro de la app', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Más tarde'));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Actualizar'));
      await tester.pump();
      await tester.pump();
      expect(dialogoDescarga, findsOneWidget);
      expect(abiertas, isEmpty);
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
    });
  });
}

class HttpExceptionFalsa implements Exception {
  const HttpExceptionFalsa();
}
