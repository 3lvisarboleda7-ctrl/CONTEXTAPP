import 'dart:async';
import 'dart:convert';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/datos/remoto/apps_criticas_remoto.dart';
import 'package:contextapp/datos/remoto/publicador_eventos.dart';
import 'package:contextapp/dominio/modelos/catalogo.dart';
import 'package:contextapp/servicios/apps_criticas.dart';
import 'package:contextapp/servicios/sincronizador.dart';
import 'package:contextapp/ui/privacidad/apps_criticas_pantalla.dart';

const _yape = 'com.bcp.innovacxion.yapeapp';
const _whatsapp = 'com.whatsapp';
const _citas = 'org.ejemplo.citas';

class RemotoFalso implements AppsCriticasRemoto {
  final enServidor = <String>{};
  var sinRed = false;

  /// Si está, marcar espera a que se complete: la pantalla se mira a mitad
  /// del guardado.
  Completer<void>? espera;

  @override
  Future<Catalogo> catalogo() async {
    if (sinRed) throw Exception('sin red');
    return Catalogo(
      apps: const {
        _yape: AppCatalogo(categoria: 'billetera', esCritica: true),
        _whatsapp: AppCatalogo(categoria: 'mensajeria', esCritica: false),
      },
      criticasPropias: {...enServidor},
    );
  }

  @override
  Future<void> marcar(String paquete) async {
    await espera?.future;
    if (sinRed) throw Exception('sin red');
    enServidor.add(paquete);
  }

  @override
  Future<void> desmarcar(String paquete) async {
    if (sinRed) throw Exception('sin red');
    enServidor.remove(paquete);
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late BaseLocal base;
  late RemotoFalso remoto;
  late AppsCriticas apps;
  final buffer = <Map<String, Object?>>[];

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    remoto = RemotoFalso();
    buffer.clear();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(CapturaNativa.nombreCanal),
      (llamada) async => switch (llamada.method) {
        'appsLanzables' => [
          {'paquete': _citas, 'nombre': 'Citas'},
          {'paquete': _whatsapp, 'nombre': 'WhatsApp'},
          {'paquete': _yape, 'nombre': 'Yape'},
        ],
        'leerPendientes' => buffer.toList(),
        'confirmar' => buffer.clear(),
        _ => null,
      },
    );
    apps = AppsCriticas(base: base, captura: CapturaNativa(), remoto: remoto);
  });
  tearDown(() => base.close());

  OpcionApp opcion(List<OpcionApp> l, String paquete) => l.firstWhere((o) => o.paquete == paquete);

  test('las del catálogo crítico vienen marcadas y no se pueden quitar', () async {
    final l = await apps.opciones();
    expect(l.first.paquete, _yape, reason: 'las críticas van primero');
    expect(opcion(l, _yape).criticaParaTodos, isTrue);

    await apps.cambiar(opcion(l, _yape), marcada: false);
    expect(opcion(await apps.opciones(), _yape).criticaParaTodos, isTrue);
  });

  test('una app del catálogo se marca en el servidor', () async {
    await apps.cambiar(opcion(await apps.opciones(), _whatsapp), marcada: true);
    expect(remoto.enServidor, {_whatsapp});
    expect(await base.leerAjuste(Sincronizador.claveCriticasLocales), isNull);
    expect(opcion(await apps.opciones(), _whatsapp).marcada, isTrue);
  });

  test('una de fuera del catálogo se marca solo en el celular', () async {
    await apps.cambiar(opcion(await apps.opciones(), _citas), marcada: true);
    expect(remoto.enServidor, isEmpty, reason: 'su nombre no puede ir al servidor');
    expect(opcion(await apps.opciones(), _citas).marcada, isTrue);

    await apps.cambiar(opcion(await apps.opciones(), _citas), marcada: false);
    expect(opcion(await apps.opciones(), _citas).marcada, isFalse);
  });

  test('una marca local de antes de entrar al catálogo se puede quitar', () async {
    await base.escribirAjuste(Sincronizador.claveCriticasLocales, jsonEncode([_whatsapp]));
    expect(opcion(await apps.opciones(), _whatsapp).marcada, isTrue);

    await apps.cambiar(opcion(await apps.opciones(), _whatsapp), marcada: false);

    expect(opcion(await apps.opciones(), _whatsapp).marcada, isFalse);
  });

  test('sin red se lista con el catálogo que guardó la última sincronización', () async {
    await base.escribirAjuste(Sincronizador.claveCatalogo, (await remoto.catalogo()).aJson());
    remoto.sinRed = true;
    expect(opcion(await apps.opciones(), _yape).criticaParaTodos, isTrue);
  });

  test('la marca local hace crítica la app en sus eventos, con el nombre como hash', () async {
    await apps.cambiar(opcion(await apps.opciones(), _citas), marcada: true);
    buffer.addAll([
      {
        'id': 1,
        'tipo': 'uso.registrado',
        'instanteMs': 1792502104000,
        'datos': jsonEncode({
          'sesionId': '7f3a1c20-0000-4000-8000-000000000001',
          'paquete': _citas,
          'categoriaAndroid': 4,
          'duracionS': 10,
          'posicionEnSesion': 1,
          'segundosDesdeDesbloqueo': 2,
          'paqueteAnterior': null,
        }),
      },
    ]);
    final recibidos = <Map<String, Object?>>[];
    await Sincronizador(
      base: base,
      captura: CapturaNativa(),
      publicador: PublicadorEventos(base: base, enviar: (s) async => recibidos.add(s)),
      descargarCatalogo: remoto.catalogo,
      entorno: Entorno.recoleccion,
      modeloDueno: null,
    ).sincronizar(capturarAntes: false);

    final data = recibidos.single['data']! as Map<String, Object?>;
    expect(data['esCritica'], isTrue);
    expect(data.containsKey('paquete'), isFalse);
    expect(jsonEncode(recibidos.single), isNot(contains('citas')));
  });

  group('pantalla', () {
    Future<void> abrir(WidgetTester tester) async {
      await tester.pumpWidget(MaterialApp(home: AppsCriticasPantalla(appsCriticas: apps)));
      // La lista sale de la base local (drift), que necesita tiempo real.
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
      await tester.pumpAndSettle();
    }

    CheckboxListTile casilla(WidgetTester tester, String paquete) =>
        tester.widget<CheckboxListTile>(find.byKey(Key('app_$paquete')));

    List<String> orden(WidgetTester tester) => [
      for (final c in tester.widgetList<CheckboxListTile>(find.byType(CheckboxListTile)))
        (c.key! as ValueKey<String>).value,
    ];

    testWidgets('la marca aparece al instante, sin recargar ni reordenar la lista', (tester) async {
      await abrir(tester);
      final antes = orden(tester);
      remoto.espera = Completer<void>();

      await tester.tap(find.byKey(const Key('app_$_whatsapp')));
      await tester.pump();
      expect(casilla(tester, _whatsapp).value, isTrue, reason: 'antes de que termine de guardarse');
      expect(casilla(tester, _whatsapp).onChanged, isNotNull, reason: 'sin ponerse en gris');

      remoto.espera!.complete();
      await tester.pumpAndSettle();
      expect(find.byType(CircularProgressIndicator), findsNothing);
      expect(orden(tester), antes, reason: 'la app marcada no salta de lugar');
      expect(casilla(tester, _whatsapp).value, isTrue);
      expect(remoto.enServidor, {_whatsapp});
    });

    testWidgets('si no se puede guardar, la marca vuelve atrás y avisa', (tester) async {
      await abrir(tester);
      remoto.sinRed = true;

      await tester.tap(find.byKey(const Key('app_$_whatsapp')));
      await tester.pumpAndSettle();
      expect(casilla(tester, _whatsapp).value, isFalse);
      expect(find.byType(SnackBar), findsOneWidget);
    });
  });
}
