import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart' show RenderParagraph;
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:contextapp/datos/nativo/instalador.dart';
import 'package:contextapp/datos/remoto/actualizaciones.dart';
import 'package:contextapp/servicios/actualizacion_en_app.dart';
import 'package:contextapp/ui/comun/banner_actualizacion.dart';
import 'package:contextapp/ui/comun/con_aviso_actualizacion.dart';
import 'package:contextapp/ui/comun/dialogo_actualizacion.dart';
import 'package:contextapp/ui/comun/tema.dart';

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
      expect(p.url.queryParameters, {'select': 'build_sha,apk_url,actualizado_en', 'rama': 'eq.main'});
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
    late StreamController<Avance> descarga;

    /// Una fracción de una APK de 50 MB.
    Avance av(double f) => Avance((f * 50000000).round(), 50000000);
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
          descarga = StreamController<Avance>();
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
          theme: temaContextApp(),
          navigatorKey: navegador,
          builder: (context, child) => ConAvisoActualizacion(
            comprobar: () async {
              comprobaciones++;
              return ActualizacionDisponible(
                apkUrl: 'https://x/app.apk',
                publicadaEn: DateTime(2026, 11, 15, 0, 25),
              );
            },
            abrir: (url) async => abiertas.add(url),
            enApp: enApp,
            navegador: navegador,
            child: child!,
          ),
          home: const Scaffold(body: SafeArea(child: Text('pantalla'))),
        ),
      );
      await tester.pumpAndSettle();
    }

    final ofrecer = find.byKey(const Key('dialogo-ofrecer-actualizacion'));
    final dialogoDescarga = find.byKey(const Key('dialogo-descarga'));

    testWidgets('ofrece la versión una sola vez; «Más tarde» deja solo el banner', (tester) async {
      await montar(tester);
      expect(ofrecer, findsOneWidget);
      expect(find.text('Publicada el 15/11 a las 00:25'), findsOneWidget);
      expect(find.byType(BannerActualizacion), findsNothing, reason: 'con la hoja abierta no se repite arriba');

      await tester.tap(find.text('Más tarde'));
      await tester.pumpAndSettle();
      expect(ofrecer, findsNothing);
      expect(descargadas, isEmpty);
      expect(find.byType(BannerActualizacion), findsOneWidget, reason: 'queda como recordatorio');
      expect(find.text('Se descarga aquí mismo. Al terminar, Android te pide confirmar.'), findsOneWidget);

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
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir

      expect(dialogoDescarga, findsOneWidget);
      expect(descargadas, ['https://x/app.apk']);
      expect(abiertas, isEmpty, reason: 'no va al navegador');

      expect(find.text('Preparando la descarga…'), findsOneWidget);
      expect(find.byType(BannerActualizacion), findsNothing, reason: 'tampoco durante la descarga');

      descarga.add(av(0.0));
      await tester.pump();
      expect(find.text('0 %'), findsOneWidget);
      expect(find.text('0,0 MB de 50,0 MB'), findsOneWidget);

      descarga.add(av(0.45));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300)); // la barra avanza suave
      expect(find.text('45 %'), findsOneWidget);
      expect(find.text('22,5 MB de 50,0 MB'), findsOneWidget);
      final barra = tester.widget<LinearProgressIndicator>(find.byType(LinearProgressIndicator));
      expect(barra.value, closeTo(0.45, 1e-9));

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
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      descarga.add(av(1.0));
      await descarga.close();
      await tester.pumpAndSettle();

      expect(dialogoDescarga, findsOneWidget);
      expect(find.textContaining('Falta un permiso'), findsOneWidget);
      await tester.tap(find.text('Reintentar'));
      await tester.pump();
      expect(descargadas, hasLength(2));
      descarga.add(av(1.0));
      await descarga.close();
      await tester.pumpAndSettle();
      expect(instalaciones, 2);
      expect(dialogoDescarga, findsNothing);
    });

    testWidgets('si la descarga falla, no instala y ofrece reintentar', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      descarga.add(av(0.3));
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
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      descarga.add(av(0.1));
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
      // El banner vive encima del Navigator, donde la barrera de la hoja no
      // llega: con la hoja abierta no está, así que no se puede tocar.
      expect(find.byType(BannerActualizacion), findsNothing);
      expect(dialogoDescarga, findsNothing);
      expect(descargadas, isEmpty);

      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      descarga.add(av(1.0));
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
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
      expect(dialogoDescarga, findsNothing);

      await tester.tap(find.text('Actualizar'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      expect(descargadas, hasLength(2));
      expect(dialogoDescarga, findsOneWidget);
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
    });

    testWidgets('durante la descarga, el banner no abre otra', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      descarga.add(av(0.2));
      await tester.pump();

      expect(find.byType(BannerActualizacion), findsNothing, reason: 'no hay banner que abra otra');
      expect(descargadas, hasLength(1));
      expect(dialogoDescarga, findsOneWidget);
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
    });

    testWidgets('tocar fuera de la oferta la cierra sin descargar', (tester) async {
      await montar(tester);
      await tester.tapAt(const Offset(5, 5));
      await tester.pumpAndSettle();
      expect(ofrecer, findsNothing);
      expect(descargadas, isEmpty);
    });

    testWidgets('tocar fuera, Atrás y deslizar conservan la descarga activa', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      descarga.add(av(0.4));
      await tester.pump();

      await tester.tapAt(const Offset(5, 5));
      await tester.pumpAndSettle();
      expect(dialogoDescarga, findsOneWidget);
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(dialogoDescarga, findsOneWidget);
      await tester.dragFrom(
        tester.getTopLeft(dialogoDescarga) + const Offset(150, 40),
        const Offset(0, 500),
      );
      await tester.pumpAndSettle();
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
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      await descarga.close(); // sin ningún porcentaje antes
      await tester.pump();
      await tester.pump();

      expect(find.text('Abriendo el instalador…'), findsOneWidget);
      expect(find.text('Lista'), findsOneWidget);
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
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      await descarga.close();
      await tester.pumpAndSettle();

      expect(dialogoDescarga, findsOneWidget);
      expect(find.text('No se pudo abrir el instalador. Vuelve a intentarlo.'), findsOneWidget);
      expect(find.text('Reintentar'), findsOneWidget);
    });

    testWidgets('sin tamaño: muestra los MB que lleva', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Actualizar ahora'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500)); // la hoja termina de subir
      descarga.add(const Avance(0, null));
      await tester.pump();
      expect(find.text('Preparando la descarga…'), findsOneWidget);
      expect(find.text('0,0 MB'), findsNothing);
      descarga.add(const Avance(3200000, null));
      await tester.pump();
      expect(find.text('3,2 MB'), findsOneWidget);
      expect(find.text('Descargando la versión nueva'), findsOneWidget);
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
      expect(find.byType(BannerActualizacion), findsOneWidget, reason: 'al cerrar vuelve el banner');
    });

    testWidgets('solo la franja visible ocupa el espacio de la barra de estado', (tester) async {
      tester.view
        ..devicePixelRatio = 1
        ..padding = const FakeViewPadding(top: 35)
        ..viewPadding = const FakeViewPadding(top: 35);
      addTearDown(tester.view.reset);
      await montar(tester);
      final pantalla = find.text('pantalla');
      final banner = find.byType(BannerActualizacion);
      expect(banner, findsNothing);
      expect(tester.getTopLeft(pantalla).dy, 35);

      await tester.tap(find.text('Más tarde'));
      await tester.pumpAndSettle();
      final pieFranja = tester.getBottomLeft(banner).dy;
      expect(pieFranja, greaterThan(35));
      expect(tester.getTopLeft(pantalla).dy, pieFranja);
      final icono = find.byIcon(Icons.system_update_alt_rounded);
      final iconoConBarra = tester.getTopLeft(icono).dy;
      tester.view
        ..padding = FakeViewPadding.zero
        ..viewPadding = FakeViewPadding.zero;
      await tester.pumpAndSettle();
      expect(iconoConBarra - tester.getTopLeft(icono).dy, 35);
      tester.view
        ..padding = const FakeViewPadding(top: 35)
        ..viewPadding = const FakeViewPadding(top: 35);
      await tester.pumpAndSettle();

      await tester.tap(find.text('Actualizar'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      expect(banner, findsNothing);
      expect(tester.getTopLeft(pantalla).dy, 35);
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
    });

    Future<void> prepararPantallaConLetraGrande(WidgetTester tester) async {
      await tester.runAsync(() async {
        final fuente = FontLoader('IBMPlexSans')
          ..addFont(rootBundle.load('assets/fonts/IBMPlexSans-Regular.ttf'))
          ..addFont(rootBundle.load('assets/fonts/IBMPlexSans-Medium.ttf'))
          ..addFont(rootBundle.load('assets/fonts/IBMPlexSans-SemiBold.ttf'));
        await fuente.load();
      });
      tester.view
        ..devicePixelRatio = 1
        ..physicalSize = const Size(360, 640)
        ..padding = const FakeViewPadding(top: 32, bottom: 24);
      tester.platformDispatcher.textScaleFactorTestValue = 2;
      addTearDown(tester.view.reset);
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    }

    testWidgets('el asa sigue cerrando la oferta cuando el contenido se desplaza', (tester) async {
      await prepararPantallaConLetraGrande(tester);
      await montar(tester);
      expect(find.text('Actualizar ahora').hitTestable(), findsNothing);
      final asa = find.byKey(const Key('asa-oferta-actualizacion'));
      await tester.timedDragFrom(
        tester.getCenter(asa),
        const Offset(0, 500),
        const Duration(milliseconds: 350),
      );
      await tester.pumpAndSettle();
      expect(ofrecer, findsNothing);
      expect(descargadas, isEmpty);
      expect(tester.takeException(), isNull);
    });

    testWidgets('la oferta y la descarga caben con letra grande en 360 × 640', (tester) async {
      await prepararPantallaConLetraGrande(tester);
      await montar(tester);
      expect(tester.takeException(), isNull);
      expect(tester.getTopLeft(ofrecer).dy, greaterThanOrEqualTo(32));
      final actualizar = find.text('Actualizar ahora');
      expect(actualizar.hitTestable(), findsNothing);
      await tester.timedDragFrom(
        tester.getCenter(ofrecer),
        const Offset(0, -460),
        const Duration(milliseconds: 400),
      );
      await tester.pumpAndSettle();
      expect(actualizar.hitTestable(), findsOneWidget);
      await tester.tap(actualizar);
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      expect(dialogoDescarga, findsOneWidget);
      expect(tester.takeException(), isNull);
      expect(tester.getTopLeft(dialogoDescarga).dy, greaterThanOrEqualTo(32));

      // Una cifra larga mantiene todos sus dígitos, aunque ocupe más de una línea.
      const bytes = 9223372036854775807;
      descarga.add(const Avance(bytes, null));
      await tester.pump();
      final cifra = tester.renderObject<RenderParagraph>(find.text(megas(bytes)));
      expect(cifra.didExceedMaxLines, isFalse);
      expect(tester.takeException(), isNull);

      descarga.addError(const HttpExceptionFalsa());
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      final cerrar = find.text('Cerrar');
      await tester.ensureVisible(cerrar);
      await tester.pumpAndSettle();
      expect(cerrar.hitTestable(), findsOneWidget);
      await tester.tap(cerrar);
      await tester.pumpAndSettle();
      expect(dialogoDescarga, findsNothing);
    });

    testWidgets('el banner también descarga dentro de la app', (tester) async {
      await montar(tester);
      await tester.tap(find.text('Más tarde'));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Actualizar'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      expect(dialogoDescarga, findsOneWidget);
      expect(abiertas, isEmpty);
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
    });
  });

  group('formatos', () {
    test('fecha corta en la hora del celular', () {
      expect(fechaCorta(DateTime(2026, 11, 5, 7, 3)), '05/11 a las 07:03');
      final utc = DateTime.utc(2026, 11, 15, 5, 25);
      final local = utc.toLocal();
      expect(fechaCorta(utc), fechaCorta(local));
    });

    test('megas con un decimal y coma', () {
      expect(megas(48851323), '48,9 MB');
      expect(megas(0), '0,0 MB');
      expect(megas(960000), '1,0 MB');
    });

    test('la fecha de publicación viene de app_config', () {
      final d = Actualizaciones.evaluar(
        {'build_sha': 'nuevo', 'apk_url': 'https://x/app.apk', 'actualizado_en': '2026-11-15T05:25:00+00:00'},
        'viejo',
      );
      expect(d?.publicadaEn, DateTime.utc(2026, 11, 15, 5, 25).toLocal());
      expect(d?.publicadaEn?.isUtc, isFalse, reason: 'en la hora del celular');
      expect(Actualizaciones.evaluar({'build_sha': 'n', 'apk_url': 'https://x', 'actualizado_en': 'x'}, 'v')?.publicadaEn, isNull);
      expect(Actualizaciones.evaluar({'build_sha': 'n', 'apk_url': 'https://x'}, 'v')?.publicadaEn, isNull);
    });

    test('la consulta pide también actualizado_en', () async {
      http.Request? pedido;
      await Actualizaciones(
        cliente: MockClient((p) async {
          pedido = p;
          return http.Response('[]', 200);
        }),
        url: 'https://ref.supabase.co',
        clave: 'k',
        shaActual: 'a',
        rama: 'main',
      ).comprobar();
      expect(pedido!.url.queryParameters['select'], 'build_sha,apk_url,actualizado_en');
    });
  });

  testWidgets('una comprobación pendiente no abre oferta si ya empezó la descarga', (tester) async {
    const version = ActualizacionDisponible(apkUrl: 'https://x/app.apk');
    const nueva = ActualizacionDisponible(apkUrl: 'https://x/nueva.apk');
    final siguiente = Completer<ActualizacionDisponible?>();
    final descarga = StreamController<Avance>();
    final instalador = ValueNotifier<ActualizacionEnApp?>(null);
    final navegador = GlobalKey<NavigatorState>();
    var comprobaciones = 0;
    final descargas = <String>[];
    addTearDown(instalador.dispose);
    addTearDown(() => unawaited(descarga.close()));

    await tester.pumpWidget(
      MaterialApp(
        navigatorKey: navegador,
        builder: (context, child) => ValueListenableBuilder(
          valueListenable: instalador,
          child: child,
          builder: (context, enApp, child) => ConAvisoActualizacion(
            comprobar: () async => ++comprobaciones == 1 ? version : await siguiente.future,
            abrir: (_) async => fail('Dev descarga dentro de la app'),
            enApp: enApp,
            navegador: navegador,
            child: child!,
          ),
        ),
        home: const Scaffold(body: Text('pantalla')),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byType(BannerActualizacion), findsOneWidget);

    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
    expect(comprobaciones, 1);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    expect(comprobaciones, 2);
    instalador.value = ActualizacionEnApp(
      descargar: (url) {
        descargas.add(url);
        return descargas.length == 1 ? descarga.stream : const Stream<Avance>.empty();
      },
      instalar: () async => ResultadoInstalacion.abierto,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Actualizar'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    siguiente.complete(nueva);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.byKey(const Key('dialogo-ofrecer-actualizacion')), findsNothing);
    expect(find.byKey(const Key('dialogo-descarga')), findsOneWidget);
    expect(descargas, [version.apkUrl]);
    expect(descarga.hasListener, isTrue);

    await tester.tap(find.text('Cancelar'));
    await tester.pumpAndSettle();
    expect(find.byType(BannerActualizacion), findsOneWidget);
    await tester.tap(find.text('Actualizar'));
    await tester.pumpAndSettle();
    expect(descargas, [version.apkUrl, nueva.apkUrl]);
  });

  testWidgets('el contenido de la app conserva su estado cuando aparece o se oculta el banner', (tester) async {
    final navegador = GlobalKey<NavigatorState>();
    final llegada = Completer<ActualizacionDisponible?>();
    await tester.pumpWidget(
      MaterialApp(
        navigatorKey: navegador,
        builder: (context, child) => ConAvisoActualizacion(
          comprobar: () => llegada.future,
          abrir: (_) async {},
          enApp: ActualizacionEnApp(
            descargar: (_) => const Stream<Avance>.empty(),
            instalar: () async => ResultadoInstalacion.abierto,
          ),
          navegador: navegador,
          child: child!,
        ),
        home: const _Contador(),
      ),
    );
    await tester.tap(find.text('0'));
    await tester.pump();
    expect(find.text('1'), findsOneWidget);

    llegada.complete(const ActualizacionDisponible(apkUrl: 'https://x/app.apk'));
    await tester.pumpAndSettle(); // aparece la oferta (sin banner)
    await tester.tap(find.text('Más tarde'));
    await tester.pumpAndSettle(); // aparece el banner
    expect(find.byType(BannerActualizacion), findsOneWidget);
    expect(find.text('1'), findsOneWidget, reason: 'la pantalla no se volvió a crear');
  });
}

class HttpExceptionFalsa implements Exception {
  const HttpExceptionFalsa();
}

class _Contador extends StatefulWidget {
  const _Contador();

  @override
  State<_Contador> createState() => _ContadorState();
}

class _ContadorState extends State<_Contador> {
  var _n = 0;

  @override
  Widget build(BuildContext context) =>
      Scaffold(body: Center(child: TextButton(onPressed: () => setState(() => _n++), child: Text('$_n'))));
}
