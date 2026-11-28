// Ajustes del launcher, sin botón a la vista: se entra manteniendo presionado el
// fondo, y desde ahí se abre ContextApp. Comprueba la orden que llega al canal
// de Android, no solo que se llame a una función.
import 'dart:convert';
import 'dart:io';

import 'package:contextapp/app/launcher.dart';
import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/datos/nativo/launcher_nativo.dart';
import 'package:contextapp/dominio/modelos/catalogo.dart';
import 'package:contextapp/servicios/launcher.dart';
import 'package:contextapp/servicios/pin_launcher.dart';
import 'package:contextapp/servicios/sincronizador.dart';
import 'package:contextapp/ui/launcher/launcher_pantalla.dart';
import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const notas = 'org.ejemplo.notas';
  const banco = 'org.ejemplo.banco';
  const nativo = LauncherNativo();
  late BaseLocal base;
  late List<String> acciones;
  late Duration demoraApps;
  late Uint8List iconoNotas;

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    acciones = [];
    demoraApps = Duration.zero;
    iconoNotas = Uint8List(0);
    final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(const MethodChannel(CapturaNativa.nombreCanal),
        (call) async => call.method == 'estado' ? {'activa': true} : null);
    messenger.setMockMethodCallHandler(const MethodChannel(LauncherNativo.nombreCanal), (call) async {
      if (call.method == 'apps') {
        if (demoraApps > Duration.zero) await Future<void>.delayed(demoraApps);
        return [
          {'paquete': banco, 'nombre': 'Banco', 'icono': Uint8List(0)},
          {'paquete': notas, 'nombre': 'Notas', 'icono': Uint8List.fromList(iconoNotas)},
        ];
      }
      acciones.add(call.method);
      return call.method == 'abrir' ? true : null;
    });
  });
  tearDown(() => base.close());

  Finder clave(String nombre) => find.byKey(Key(nombre));

  Future<void> montar(WidgetTester t, {bool conApp = true, bool cajon = false}) async {
    final pin = PinLauncher(base: base, iteraciones: 10);
    await t.runAsync(() async {
      await base.escribirAjuste(Sincronizador.claveCatalogo, const Catalogo(
        apps: {banco: AppCatalogo(categoria: 'billetera', esCritica: true)},
        criticasPropias: {},
      ).aJson());
      await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([notas]));
      await pin.definir('1234');
    });
    await t.pumpWidget(MaterialApp(home: LauncherPantalla(
      launcher: Launcher(base: base),
      pin: pin,
      abrirApp: conApp ? nativo.abrirContextApp : null,
      elegirInicio: nativo.elegirInicio,
    )));
    await t.pumpAndSettle();
    if (cajon) {
      await t.tap(clave('abrir_cajon'));
      await t.pumpAndSettle();
    }
  }

  void volver(WidgetTester t) {
    for (final estado in [
      AppLifecycleState.inactive, AppLifecycleState.hidden, AppLifecycleState.paused,
      AppLifecycleState.hidden, AppLifecycleState.inactive, AppLifecycleState.resumed,
    ]) {
      t.binding.handleAppLifecycleStateChanged(estado);
    }
  }

  Future<void> volverAlCajon(WidgetTester t, Duration demora) async {
    demoraApps = demora;
    volver(t);
    await t.pump();
    expect(clave('fav_$notas'), findsNothing);
    await t.tap(clave('abrir_cajon'));
    await t.pump();
    expect(clave('app_$banco'), findsNothing);
    expect(find.byType(CircularProgressIndicator), findsNothing);
  }

  testWidgets('Volver con una carga de 100 ms evita el círculo', (t) async {
    await montar(t, cajon: true);
    await volverAlCajon(t, const Duration(milliseconds: 100));
    await t.pump(const Duration(milliseconds: 99));
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(clave('app_$banco'), findsNothing);
    await t.pump(const Duration(milliseconds: 1));
    await t.pump();
    expect(clave('app_$banco'), findsOneWidget);
    expect(find.byType(CircularProgressIndicator), findsNothing);
  });

  testWidgets('Volver con una carga de 1 s muestra el círculo a los 300 ms', (t) async {
    await montar(t, cajon: true);
    await volverAlCajon(t, const Duration(seconds: 1));
    await t.pump(const Duration(milliseconds: 299));
    expect(find.byType(CircularProgressIndicator), findsNothing);
    await t.pump(const Duration(milliseconds: 1));
    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    expect(clave('app_$banco'), findsNothing);
    expect(clave('fav_$notas'), findsNothing);
    await t.pump(const Duration(milliseconds: 700));
    await t.pump();
    expect(clave('app_$banco'), findsOneWidget);
    expect(find.byType(CircularProgressIndicator), findsNothing);
  });

  testWidgets('Volver conserva los bytes del ícono sin cambios', (t) async {
    iconoNotas = base64Decode(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAEElEQVR4AQEF'
      'APr/AAAAAAAABQABZHiVOAAAAABJRU5ErkJggg==',
    );
    await montar(t);
    Uint8List bytes() {
      final imagen = find.descendant(of: clave('fav_$notas'), matching: find.byType(Image));
      return (t.widget<Image>(imagen).image as MemoryImage).bytes;
    }

    final antes = bytes();
    volver(t);
    await t.pumpAndSettle();
    expect(identical(bytes(), antes), isTrue);
  });

  // El borde de la lista queda fuera de las celdas, incluso al cambiar el teclado.
  Offset fondo(WidgetTester t) => t.getRect(clave('fila_lista')).centerLeft + const Offset(2, 0);

  Future<void> pedir(WidgetTester t) async {
    await t.longPressAt(fondo(t));
    await t.pumpAndSettle();
    expect(clave('pin_campo'), findsOneWidget);
    expect(clave('ajuste_app'), findsNothing);
  }

  Future<void> confirmar(WidgetTester t, String pin) async {
    await t.enterText(clave('pin_campo'), pin);
    await t.tap(clave('pin_aceptar'));
    await t.pumpAndSettle();
  }

  Iterable<String> aperturas() => acciones.where(
    (m) => ['abrir', 'abrirContextApp', 'elegirInicio'].contains(m),
  );

  for (final objetivo in ['app_$banco', 'fav_$notas']) {
    testWidgets('El ícono $objetivo conserva su menú con el cajón filtrado', (t) async {
      await montar(t, cajon: true);
      await t.enterText(clave('buscar_app'), 'Banco');
      await t.pumpAndSettle();
      await t.longPress(clave(objetivo));
      await t.pumpAndSettle();
      expect(clave('alternar_favorito'), findsOneWidget);
      expect(find.text(objetivo.startsWith('fav') ? 'Quitar de favoritos' : 'Agregar a favoritos'), findsOneWidget);
      expect(clave('pin_campo'), findsNothing);
      await t.binding.handlePopRoute();
      await t.pumpAndSettle();
      expect(clave('pin_campo'), findsNothing);
      expect(clave('app_$banco'), findsOneWidget);
      expect(aperturas(), isEmpty);
    });
  }

  testWidgets('Mantener el texto del buscador con teclado permite seguir filtrando', (t) async {
    await montar(t, cajon: true);
    final campo = clave('buscar_app');
    await t.enterText(campo, 'Banco');
    addTearDown(t.view.resetViewInsets);
    t.view.viewInsets = const FakeViewPadding(bottom: 180);
    await t.pumpAndSettle();
    expect(clave('fav_$notas'), findsNothing);
    await t.longPress(find.descendant(of: campo, matching: find.byType(EditableText)));
    await t.pumpAndSettle();
    expect(clave('pin_campo'), findsNothing);
    expect(clave('alternar_favorito'), findsNothing);
    await t.enterText(campo, 'Notas');
    await t.pumpAndSettle();
    expect(clave('app_$notas'), findsOneWidget);
    expect(clave('app_$banco'), findsNothing);
    expect(aperturas(), isEmpty);
  });

  testWidgets('Fondo del cajón sin resultados con teclado pide el PIN y permite cancelar', (t) async {
    await montar(t, cajon: true);
    await t.enterText(clave('buscar_app'), 'ContextApp');
    addTearDown(t.view.resetViewInsets);
    t.view.viewInsets = const FakeViewPadding(bottom: 180);
    await t.pumpAndSettle();
    expect(find.text('Ninguna app coincide.'), findsOneWidget);
    await pedir(t);
    await confirmar(t, '0000');
    expect(clave('pin_campo'), findsOneWidget);
    expect(clave('estado_proteccion'), findsNothing);
    await t.tap(find.text('Cancelar'));
    await t.pumpAndSettle();
    expect(clave('pin_campo'), findsNothing);
    expect(clave('ajuste_app'), findsNothing);
    expect(find.text('Ninguna app coincide.'), findsOneWidget);
    expect(aperturas(), isEmpty);
  });

  testWidgets('Un toque breve al fondo deja el inicio disponible', (t) async {
    await montar(t);
    await t.tapAt(fondo(t));
    await t.pumpAndSettle();
    expect(clave('pin_campo'), findsNothing);
    expect(clave('ajuste_app'), findsNothing);
    expect(aperturas(), isEmpty);
    await pedir(t);
  });

  testWidgets('Mostrar las críticas no autoriza a abrir ContextApp sin otro PIN', (t) async {
    await montar(t);
    await pedir(t);
    await confirmar(t, '1234');
    await t.tap(clave('ajuste_desbloquear'));
    await t.pumpAndSettle();
    expect(clave('app_$banco'), findsOneWidget);
    await pedir(t);
    await confirmar(t, '1234');
    expect(clave('ajuste_app'), findsOneWidget);
    expect(aperturas(), isEmpty);
  });

  testWidgets('Dos pulsaciones largas seguidas solo requieren cerrar un PIN', (t) async {
    await montar(t);
    // El segundo gesto cae dentro del diálogo, lejos de botones y barrera.
    await pedir(t);
    await t.longPress(find.text('Ajustes'));
    await t.pumpAndSettle();
    await t.tap(find.text('Cancelar'));
    await t.pumpAndSettle();
    expect(clave('pin_campo'), findsNothing);
    expect(clave('estado_proteccion'), findsNothing);
    await pedir(t);
    await confirmar(t, '1234');
    expect(clave('ajuste_app'), findsOneWidget);
    expect(aperturas(), isEmpty);
  });

  for (final (nombre, opcion, metodo, lanza) in [
    ('abrirApp lanza PlatformException', 'app', 'abrirContextApp', true),
    ('abrirApp devuelve false', 'app', 'abrirContextApp', false),
    ('elegirInicio lanza PlatformException', 'inicio', 'elegirInicio', true),
  ]) {
    testWidgets('$nombre muestra el aviso y conserva el inicio', (t) async {
      await montar(t);
      await pedir(t);
      await confirmar(t, '1234');
      final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(const MethodChannel(LauncherNativo.nombreCanal),
          (call) async {
        acciones.add(call.method);
        if (lanza) throw PlatformException(code: 'fallo');
        return false;
      });
      await t.ensureVisible(clave('ajuste_$opcion'));
      await t.tap(clave('ajuste_$opcion'));
      await t.pumpAndSettle();
      expect(aperturas(), [metodo]);
      expect(t.takeException(), isNull);
      expect(find.widgetWithText(SnackBar, 'No se pudo abrir.'), findsOneWidget);
      expect(clave('ajuste_$opcion'), findsNothing);
      expect(clave('inicio_launcher'), findsOneWidget);
    });
  }

  testWidgets('Sin abrirApp, elegirInicio por sí solo no ofrece abrir ContextApp', (t) async {
    await montar(t, conApp: false);
    await pedir(t);
    await confirmar(t, '1234');
    expect(clave('ajuste_inicio'), findsOneWidget);
    expect(clave('ajuste_app'), findsNothing);
    expect(find.text('Abrir ContextApp'), findsNothing);
  });

  testWidgets('Volver desde Ajustes exige un nuevo PIN y solo abre ContextApp una vez', (t) async {
    await montar(t, cajon: true);
    await pedir(t);
    await confirmar(t, '1234');
    await t.ensureVisible(clave('ajuste_app'));
    volver(t);
    await t.pumpAndSettle();
    expect(clave('abrir_cajon'), findsOneWidget);
    expect(clave('ajuste_app'), findsNothing);
    expect(aperturas(), isEmpty);
    await pedir(t);
    await confirmar(t, '1234');
    await t.ensureVisible(clave('ajuste_app'));
    await t.tap(clave('ajuste_app'));
    await t.pumpAndSettle();
    expect(clave('ajuste_app'), findsNothing);
    expect(aperturas(), ['abrirContextApp']);
    expect(find.text('No se pudo abrir.'), findsNothing);
  });

  testWidgets('El launcher real manda cada opción a su orden de Android', (t) async {
    final pin = PinLauncher(base: base, iteraciones: 10);
    await t.runAsync(() => pin.definir('1234'));
    await t.pumpWidget(MaterialApp(home: pantallaLauncher(base, pin: pin)));
    await t.pumpAndSettle();
    for (final (opcion, orden) in [('ajuste_app', 'abrirContextApp'), ('ajuste_inicio', 'elegirInicio')]) {
      acciones.clear();
      await pedir(t);
      await confirmar(t, '1234');
      await t.ensureVisible(clave(opcion));
      await t.tap(clave(opcion));
      await t.pumpAndSettle();
      expect(aperturas(), [orden], reason: opcion);
    }
  });

  for (final pausa in ['pausar', 'prestar']) {
    testWidgets('Con la protección en pausa ($pausa), ContextApp sigue en Ajustes', (t) async {
      await montar(t);
      await pedir(t);
      await confirmar(t, '1234');
      await t.ensureVisible(clave('ajuste_$pausa'));
      await t.tap(clave('ajuste_$pausa'));
      await t.pumpAndSettle();
      await t.tap(clave('confirmar_pausa'));
      await t.pumpAndSettle();
      expect(clave('ajuste_app'), findsNothing, reason: 'Ajustes se cierra al pausar');

      await pedir(t);
      await confirmar(t, '1234');
      expect(clave('ajuste_app'), findsOneWidget);
      await t.ensureVisible(clave('ajuste_app'));
      await t.tap(clave('ajuste_app'));
      await t.pumpAndSettle();
      expect(aperturas(), ['abrirContextApp']);
    });
  }

  test('El tema nativo deja la barra de abajo transparente desde antes del primer cuadro', () {
    // Lo que pinta Android hasta que Flutter dibuja: sin esto, el velo gris se ve al abrir.
    final xml = File('android/app/src/dev/res/values/tema_launcher.xml').readAsStringSync();
    final estilo = RegExp(r'<style name="LauncherTheme"[^>]*>([\s\S]*?)</style>').firstMatch(xml)!.group(1)!;
    String? item(String nombre) =>
        RegExp('<item name="android:$nombre">([^<]*)</item>').firstMatch(estilo)?.group(1);
    expect(item('windowDrawsSystemBarBackgrounds'), 'true');
    expect(item('navigationBarColor'), '@android:color/transparent');
    expect(item('enforceNavigationBarContrast'), 'false');
  });

  for (final cajon in [false, true]) {
    testWidgets('La fila de arriba deja 16 de margen a la derecha (cajón: $cajon)', (t) async {
      await montar(t, cajon: cajon);
      final fila = find.descendant(of: clave('fila_buscador'), matching: find.byType(Row)).first;
      final ancho = t.view.physicalSize.width / t.view.devicePixelRatio;
      expect(ancho - t.getRect(fila).right, 16);
    });
  }

  testWidgets('El divisor de navegación sigue transparente al abrir el cajón', (t) async {
    await montar(t, cajon: true);
    final region = find.ancestor(of: clave('inicio_launcher'),
        matching: find.byType(AnnotatedRegion<SystemUiOverlayStyle>)).first;
    final estilo = t.widget<AnnotatedRegion<SystemUiOverlayStyle>>(region).value;
    expect(estilo.systemNavigationBarDividerColor, Colors.transparent);
    expect(estilo.systemNavigationBarColor, Colors.transparent);
    expect(estilo.systemNavigationBarContrastEnforced, isFalse);
  });
}
