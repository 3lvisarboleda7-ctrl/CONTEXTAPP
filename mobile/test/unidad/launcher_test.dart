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
import 'package:contextapp/servicios/pin_launcher.dart';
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
            // Fuera del catálogo: vale la categoría que declara en Android.
            {'paquete': _notas, 'nombre': 'Notas', 'icono': Uint8List(0), 'categoriaAndroid': 7},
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
      // El motor necesita también las categorías de las apps anteriores de la sesión.
      expect(pedidos.first.arguments, {
        'paquete': _yape,
        'critica': true,
        'categorias': {
          _citas: 'otro',
          _notas: 'productividad',
          _whatsapp: 'mensajeria',
          _yape: 'billetera',
        },
        'criticas': unorderedEquals([_whatsapp, _yape]),
      });
    });

    test('manda también las apps del catálogo que no están en el cajón', () async {
      // Una app anterior de la sesión puede no tener ícono: la captura la
      // resolvería con el catálogo, y el launcher tiene que hacer lo mismo.
      await base.escribirAjuste(
        Sincronizador.claveCatalogo,
        const Catalogo(
          apps: {
            _yape: AppCatalogo(categoria: 'billetera', esCritica: true),
            'pe.banco.sinicono': AppCatalogo(categoria: 'banca', esCritica: true),
            'pe.juego.sinicono': AppCatalogo(categoria: 'entretenimiento', esCritica: false),
          },
          criticasPropias: {'org.propia.sinicono'},
        ).aJson(),
      );
      final launcher = Launcher(base: base);
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);

      await launcher.evaluar(yape);

      final args = llamadas.firstWhere((l) => l.method == 'evaluar').arguments as Map;
      expect((args['categorias'] as Map)['pe.banco.sinicono'], 'banca');
      expect((args['categorias'] as Map)['pe.juego.sinicono'], 'entretenimiento');
      expect(args['criticas'], unorderedEquals([_yape, 'pe.banco.sinicono', 'org.propia.sinicono']));
    });

    test('una app que no es crítica se pregunta como no crítica', () async {
      await guardarCriticas();
      final launcher = Launcher(base: base);
      final notas = (await launcher.apps()).firstWhere((a) => a.paquete == _notas);

      await launcher.abrir(notas);

      final pedido = llamadas.firstWhere((l) => l.method == 'evaluar');
      expect((pedido.arguments as Map)['paquete'], _notas);
      expect((pedido.arguments as Map)['critica'], isFalse);
    });

    test('el nivel forzado vale solo para las críticas', () async {
      await guardarCriticas();
      final launcher = Launcher(base: base);
      final apps = await launcher.apps();
      AppDelLauncher app(String p) => apps.firstWhere((a) => a.paquete == p);

      await launcher.forzarNivel(NivelProteccion.oculta);
      expect(await launcher.evaluar(app(_yape)), NivelProteccion.oculta);
      expect(await launcher.evaluar(app(_notas)), NivelProteccion.normal);
      expect(await launcher.ocultas(apps), {_yape, _whatsapp});

      await launcher.forzarNivel(null);
      expect(await launcher.nivelForzado(), isNull);
      expect(await launcher.ocultas(apps), isEmpty);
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
    late PinLauncher pin;

    Future<void> mostrar(WidgetTester tester, {bool conPin = true}) async {
      pin = PinLauncher(base: base, iteraciones: 10);
      if (conPin) await tester.runAsync(() => pin.definir('1234'));
      await tester.pumpWidget(
        MaterialApp(home: LauncherPantalla(launcher: Launcher(base: base), pin: pin)),
      );
      await tester.pumpAndSettle();
    }

    Future<void> escribirPin(WidgetTester tester, String valor) async {
      await tester.enterText(find.byKey(const Key('pin_campo')), valor);
      await tester.tap(find.byKey(const Key('pin_aceptar')));
      await tester.pumpAndSettle();
    }

    List<Object?> abiertas() => [
      for (final l in llamadas.where((l) => l.method == 'abrir')) (l.arguments as Map)['paquete'],
    ];

    Future<void> desbloquear(WidgetTester tester) async {
      await tester.tap(find.byKey(const Key('menu_launcher')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Desbloquear con PIN'));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
    }

    testWidgets('sin PIN, lo pide crear antes de usar el launcher y no deja saltarlo', (tester) async {
      await mostrar(tester, conPin: false);

      expect(find.text('PIN del launcher'), findsOneWidget);
      expect(find.text('Cancelar'), findsNothing);
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(find.text('PIN del launcher'), findsOneWidget);

      await tester.enterText(find.byKey(const Key('pin_nuevo')), '2580');
      await tester.enterText(find.byKey(const Key('pin_repetir')), '2581');
      await tester.tap(find.byKey(const Key('pin_guardar')));
      await tester.pumpAndSettle();
      expect(find.text('Los dos PIN no coinciden.'), findsOneWidget);

      await tester.enterText(find.byKey(const Key('pin_repetir')), '2580');
      await tester.tap(find.byKey(const Key('pin_guardar')));
      await tester.pumpAndSettle();
      expect(find.text('PIN del launcher'), findsNothing);
      expect(await tester.runAsync(() => pin.verificar('2580')), isA<PinCorrecto>());
    });

    testWidgets('nivel medio: pide el PIN con la explicación y abre solo si es correcto', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'pin';
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      expect(find.text('Abrir Yape'), findsOneWidget);
      expect(find.textContaining('no se parece al habitual'), findsOneWidget);

      await escribirPin(tester, '0000');
      expect(find.textContaining('PIN incorrecto'), findsOneWidget);
      expect(abiertas(), isEmpty);

      await escribirPin(tester, '1234');
      expect(find.text('Abrir Yape'), findsNothing);
      expect(abiertas(), [_yape]);
    });

    testWidgets('Cancelar en el PIN no abre la app', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'pin';
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('pin_cancelar')));
      await tester.pumpAndSettle();

      expect(abiertas(), isEmpty);
    });

    testWidgets('nivel alto: oculta las críticas, también del buscador, hasta el PIN', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'oculta';
      await mostrar(tester);

      expect(find.byKey(const Key('app_$_yape')), findsNothing);
      expect(find.byKey(const Key('app_$_notas')), findsOneWidget);
      await tester.enterText(find.byKey(const Key('buscar_app')), 'yap');
      await tester.pump();
      expect(find.text('Ninguna app coincide.'), findsOneWidget);
      await tester.enterText(find.byKey(const Key('buscar_app')), '');
      await tester.pump();

      await desbloquear(tester);

      // Desbloqueadas se ven y se abren sin volver a pedir el PIN.
      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      expect(find.byType(AlertDialog), findsNothing);
      expect(abiertas(), [_yape]);
    });

    testWidgets('al volver al launcher el desbloqueo termina', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'oculta';
      await mostrar(tester);
      await desbloquear(tester);
      expect(find.byKey(const Key('app_$_yape')), findsOneWidget);

      // Salir a otra app y volver, en el orden en que Android los reporta.
      for (final estado in [
        AppLifecycleState.inactive,
        AppLifecycleState.hidden,
        AppLifecycleState.paused,
        AppLifecycleState.hidden,
        AppLifecycleState.inactive,
        AppLifecycleState.resumed,
      ]) {
        tester.binding.handleAppLifecycleStateChanged(estado);
      }
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('app_$_yape')), findsNothing);
    });

    testWidgets('forzar el nivel pide el PIN y se aplica a las críticas', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      await mostrar(tester);
      expect(find.byKey(const Key('app_$_yape')), findsOneWidget);

      await tester.tap(find.byKey(const Key('menu_launcher')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Pruebas: forzar nivel'));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      await tester.tap(find.byKey(const Key('forzar_oculta')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('app_$_yape')), findsNothing);
      expect(find.byKey(const Key('app_$_notas')), findsOneWidget);
    });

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
