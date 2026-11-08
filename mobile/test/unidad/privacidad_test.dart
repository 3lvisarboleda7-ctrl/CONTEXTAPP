import 'dart:async';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/datos/remoto/participantes.dart';
import 'package:contextapp/dominio/modelos/consentimiento.dart';
import 'package:contextapp/servicios/privacidad.dart';
import 'package:contextapp/ui/privacidad/privacidad_pantalla.dart';

import 'falsos.dart';

class _SinRed extends ParticipantesFalsos {
  @override
  Future<void> retirarse() async => throw Exception('SocketException');
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late BaseLocal base;
  late List<String> nativas;

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    nativas = [];
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(CapturaNativa.nombreCanal),
      (llamada) async {
        nativas.add(llamada.method);
        return null;
      },
    );
  });

  tearDown(() => base.close());

  Privacidad privacidad(ParticipantesFalsos p) =>
      Privacidad(participantes: p, captura: CapturaNativa(), base: base);

  testWidgets('si el servidor no responde, el último día queda en nulo al vencer el límite', (
    tester,
  ) async {
    final p = ParticipantesFalsos()..estadoColgado = Completer();
    EstadoRecoleccion? leido = const EstadoRecoleccion(terminada: true);
    var listo = false;
    unawaited(
      privacidad(p).estadoRecoleccion().then((r) {
        leido = r;
        listo = true;
      }),
    );

    await tester.pump(EstadoRecoleccion.limite - const Duration(seconds: 1));
    expect(listo, isFalse);
    await tester.pump(const Duration(seconds: 2));
    expect(listo, isTrue);
    expect(leido, isNull);
  });

  test('retirarse avisa al servidor, vacía el celular y cierra la sesión', () async {
    final p = ParticipantesFalsos();
    await base.escribirAjuste('sal_hash', 'secreta');

    await privacidad(p).retirarse();

    expect(p.retirado, isNotNull);
    expect(nativas, contains('vaciar'));
    expect(await base.leerAjuste('sal_hash'), isNull);
    expect(p.haySesion, isFalse);
  });

  test('sin red no se borra nada local: se puede reintentar', () async {
    final p = _SinRed();
    await base.escribirAjuste('sal_hash', 'secreta');

    await expectLater(privacidad(p).retirarse(), throwsException);

    expect(nativas, isNot(contains('vaciar')));
    expect(await base.leerAjuste('sal_hash'), 'secreta');
    expect(p.haySesion, isTrue);
  });

  test('cerrar sesión envía lo pendiente y no le deja nada a la cuenta siguiente', () async {
    final p = ParticipantesFalsos();
    await base.escribirAjuste('sal_hash', 'de-p01');
    var enviado = false;

    await privacidad(p).cerrarSesion(enviarPendiente: () async => enviado = true);

    expect(enviado, isTrue);
    expect(nativas, contains('vaciar'), reason: 'la captura se detiene y el buffer queda vacío');
    expect(await base.leerAjuste('sal_hash'), isNull);
    expect(p.haySesion, isFalse);
  });

  test('cerrar sesión sin red igual vacía: nada se envía a nombre de otro', () async {
    final p = ParticipantesFalsos();
    await privacidad(p).cerrarSesion(enviarPendiente: () async => throw Exception('sin red'));
    expect(nativas, contains('vaciar'));
    expect(p.haySesion, isFalse);
  });

  test('el uso de apps no se revoca por separado', () async {
    final p = ParticipantesFalsos();
    expect(
      () => privacidad(p).cambiarConsentimiento(TipoConsentimiento.usoApps, vigente: false),
      throwsArgumentError,
    );
    await privacidad(p).cambiarConsentimiento(TipoConsentimiento.ubicacion, vigente: false);
    expect(p.revocados, [TipoConsentimiento.ubicacion]);
  });

  testWidgets('retirarse pide confirmación antes de hacer nada', (tester) async {
    tester.view.physicalSize = const Size(1080, 4000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final p = ParticipantesFalsos()..vigentes[TipoConsentimiento.usoApps] = versionConsentimiento;
    var avisado = false;

    await tester.pumpWidget(
      MaterialApp(
        home: PrivacidadPantalla(
          privacidad: privacidad(p),
          capturaActiva: true,
          alRetirarse: () => avisado = true,
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Retirarme del estudio'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancelar'));
    await tester.pumpAndSettle();
    expect(p.retirado, isNull, reason: 'cancelar no hace nada');

    await tester.tap(find.text('Retirarme del estudio'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirmar_retiro')));
    // La base en memoria responde fuera del reloj falso de las pruebas: se
    // espera hasta que el retiro llegue al último paso (cerrar la sesión).
    await tester.runAsync(() async {
      while (p.haySesion) {
        await Future<void>.delayed(const Duration(milliseconds: 10));
      }
    });
    // En la app la pantalla se cierra aquí; en la prueba sigue el indicador.
    await tester.pump();

    expect(p.retirado, isNotNull);
    expect(avisado, isTrue);
  });
}
