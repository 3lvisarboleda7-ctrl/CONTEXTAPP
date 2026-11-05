import 'dart:convert';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/launcher_nativo.dart';
import 'package:contextapp/dominio/modelos/catalogo.dart';
import 'package:contextapp/dominio/modelos/launcher.dart';
import 'package:contextapp/servicios/launcher.dart';
import 'package:contextapp/servicios/sincronizador.dart';
import 'package:contextapp/ui/launcher/launcher_pantalla.dart';

const _yape = 'com.bcp.innovacxion.yapeapp';
const _whatsapp = 'com.whatsapp';
const _citas = 'org.ejemplo.citas';
const _notas = 'org.ejemplo.notas';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late BaseLocal base;
  late List<MethodCall> llamadas;
  late String nivel;

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    llamadas = [];
    nivel = 'normal';
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(LauncherNativo.nombreCanal),
      (llamada) async {
        llamadas.add(llamada);
        return switch (llamada.method) {
          // Como las ordena Android: por nombre.
          'apps' => [
            {'paquete': _citas, 'nombre': 'Citas', 'icono': Uint8List(0)},
            {'paquete': _notas, 'nombre': 'Notas', 'icono': Uint8List(0)},
            {'paquete': _whatsapp, 'nombre': 'WhatsApp', 'icono': Uint8List(0)},
            {'paquete': _yape, 'nombre': 'Yape', 'icono': Uint8List(0)},
          ],
          'evaluar' => nivel,
          'abrir' => true,
          _ => null,
        };
      },
    );
  });

  tearDown(() => base.close());

  /// Lo que deja la sincronización: el catálogo descargado y las críticas
  /// marcadas solo en el celular.
  Future<void> guardarCriticas({List<String> locales = const []}) async {
    await base.escribirAjuste(
      Sincronizador.claveCatalogo,
      const Catalogo(
        apps: {
          _yape: AppCatalogo(categoria: 'billetera', esCritica: true),
          _whatsapp: AppCatalogo(categoria: 'mensajeria', esCritica: false),
        },
        criticasPropias: {_whatsapp},
      ).aJson(),
    );
    await base.escribirAjuste(Sincronizador.claveCriticasLocales, jsonEncode(locales));
  }

  group('Launcher', () {
    test('pone primero las críticas: del catálogo, propias y marcadas solo aquí', () async {
      await guardarCriticas(locales: [_citas]);

      final apps = await Launcher(base: base).apps();

      expect(apps.map((a) => a.paquete), [_citas, _whatsapp, _yape, _notas]);
      expect(apps.map((a) => a.critica), [true, true, true, false]);
    });

    test('sin catálogo guardado (nunca sincronizó) muestra todo, sin críticas', () async {
      final apps = await Launcher(base: base).apps();

      expect(apps.map((a) => a.paquete), [_citas, _notas, _whatsapp, _yape]);
      expect(apps.any((a) => a.critica), isFalse);
    });

    test('pregunta a la política antes de abrir, con si es crítica', () async {
      await guardarCriticas();
      final launcher = Launcher(base: base);
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);

      expect(await launcher.abrir(yape), NivelProteccion.normal);

      final pedidos = llamadas.where((l) => l.method != 'apps').toList();
      expect(pedidos.map((l) => l.method), ['evaluar', 'abrir']);
      expect(pedidos.first.arguments, {'paquete': _yape, 'critica': true});
    });

    test('no abre la app si la política la protege', () async {
      nivel = 'pin';
      final launcher = Launcher(base: base);
      final notas = (await launcher.apps()).firstWhere((a) => a.paquete == _notas);

      expect(await launcher.abrir(notas), NivelProteccion.pin);
      expect(llamadas.map((l) => l.method), isNot(contains('abrir')));
    });
  });

  group('LauncherPantalla', () {
    Future<void> mostrar(WidgetTester tester) async {
      await tester.pumpWidget(MaterialApp(home: LauncherPantalla(launcher: Launcher(base: base))));
      await tester.pumpAndSettle();
    }

    testWidgets('separa las críticas del resto', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      await mostrar(tester);

      expect(find.text('Apps críticas'), findsOneWidget);
      expect(find.text('Otras apps'), findsOneWidget);
      final yape = tester.getTopLeft(find.byKey(const Key('app_$_yape')));
      final notas = tester.getTopLeft(find.byKey(const Key('app_$_notas')));
      expect(yape.dy, lessThan(notas.dy));
    });

    testWidgets('sin críticas no muestra la sección', (tester) async {
      await mostrar(tester);

      expect(find.text('Apps críticas'), findsNothing);
      expect(find.text('Apps'), findsOneWidget);
    });

    testWidgets('el buscador filtra por nombre', (tester) async {
      await mostrar(tester);

      await tester.enterText(find.byKey(const Key('buscar_app')), 'what');
      await tester.pump();

      expect(find.text('WhatsApp'), findsOneWidget);
      expect(find.text('Notas'), findsNothing);

      await tester.enterText(find.byKey(const Key('buscar_app')), 'zzz');
      await tester.pump();
      expect(find.text('Ninguna app coincide.'), findsOneWidget);
    });

    testWidgets('tocar una app la abre', (tester) async {
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_notas')));
      await tester.pumpAndSettle();

      final abrir = llamadas.lastWhere((l) => l.method == 'abrir');
      expect(abrir.arguments, {'paquete': _notas});
    });

    testWidgets('Atrás no cierra la pantalla de inicio', (tester) async {
      await mostrar(tester);

      final puedeCerrar = await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();

      expect(puedeCerrar, isTrue); // Lo atendió PopScope, no el sistema.
      expect(find.byType(LauncherPantalla), findsOneWidget);
    });
  });
}
