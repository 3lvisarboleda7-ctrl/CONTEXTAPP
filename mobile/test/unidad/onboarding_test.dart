import 'dart:async';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/datos/remoto/participantes.dart';
import 'package:contextapp/dominio/modelos/consentimiento.dart';
import 'package:contextapp/servicios/onboarding.dart';

import 'falsos.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late ParticipantesFalsos participantes;
  late bool permisoUso;
  late List<String> llamadasNativas;
  late Map<String, Object?> sistema;
  late Map<Object?, Object?>? tiposConfigurados;

  setUp(() {
    participantes = ParticipantesFalsos();
    permisoUso = true;
    llamadasNativas = [];
    sistema = {'ubicacionSiempre': false, 'permisoActividad': false};
    tiposConfigurados = null;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(CapturaNativa.nombreCanal),
      (llamada) async {
        llamadasNativas.add(llamada.method);
        if (llamada.method == 'configurarTipos') {
          tiposConfigurados = llamada.arguments as Map<Object?, Object?>;
        }
        return switch (llamada.method) {
          'tienePermisoUso' => permisoUso,
          'estadoSistema' => sistema,
          'infoCelular' => {'modelo': 'motorola edge 50', 'versionAndroid': 36},
          _ => null,
        };
      },
    );
  });

  Onboarding onboarding([Entorno entorno = Entorno.recoleccion]) =>
      Onboarding(participantes: participantes, captura: CapturaNativa(), entorno: entorno);

  void aceptarUsoApps() =>
      participantes.vigentes[TipoConsentimiento.usoApps] = versionConsentimiento;

  group('sin red (#106)', () {
    late BaseLocal base;
    setUp(() {
      driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
      base = BaseLocal(NativeDatabase.memory());
    });
    tearDown(() => base.close());

    Onboarding conRecuerdo() => Onboarding(
      participantes: participantes,
      captura: CapturaNativa(),
      entorno: Entorno.recoleccion,
      base: base,
    );

    test('la primera vez, sin nada recordado, el error sigue: hace falta red', () async {
      aceptarUsoApps();
      participantes.sinRed = true;
      await expectLater(conRecuerdo().siguientePaso(), throwsA(isA<Exception>()));
    });

    test('con red recuerda; sin red entra con lo recordado', () async {
      aceptarUsoApps();
      final o = conRecuerdo();
      expect(await o.siguientePaso(), PasoOnboarding.listo);
      expect(o.desdeRecuerdo, isFalse);

      participantes.sinRed = true;
      expect(await o.siguientePaso(), PasoOnboarding.listo);
      expect(o.desdeRecuerdo, isTrue);
    });

    test('lo recordado vale solo para la misma cuenta', () async {
      aceptarUsoApps();
      await conRecuerdo().siguientePaso();
      participantes
        ..sinRed = true
        ..uidLocal = 'uid-de-otra-cuenta';
      await expectLater(conRecuerdo().siguientePaso(), throwsA(isA<Exception>()));
    });

    test('quien se retiró sigue retirado sin red', () async {
      participantes.retirado = DateTime(2026, 11, 7);
      await conRecuerdo().siguientePaso();
      participantes.sinRed = true;
      expect(await conRecuerdo().siguientePaso(), PasoOnboarding.retirado);
    });

    test('un consentimiento viejo recordado sigue pidiendo el texto nuevo', () async {
      participantes.vigentes[TipoConsentimiento.usoApps] = '2026-10';
      await conRecuerdo().siguientePaso();
      participantes.sinRed = true;
      expect(await conRecuerdo().siguientePaso(), PasoOnboarding.consentimiento);
    });

    test('si el servidor contesta con un error, no se usa lo recordado', () async {
      aceptarUsoApps();
      await conRecuerdo().siguientePaso();
      participantes.errorDelServidor = true;
      await expectLater(conRecuerdo().siguientePaso(), throwsA(isA<Exception>()));
    });

    testWidgets('si el servidor no contesta, a los 5 s entra con lo recordado', (tester) async {
      aceptarUsoApps();
      await tester.runAsync(() => conRecuerdo().siguientePaso());
      participantes.retiradoColgado = Completer();
      PasoOnboarding? paso;
      final o = conRecuerdo();
      unawaited(o.siguientePaso().then((p) => paso = p));

      await tester.pump(Onboarding.limite - const Duration(seconds: 1));
      expect(paso, isNull);
      await tester.pump(const Duration(seconds: 2));
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 100)));
      await tester.pump();
      expect(paso, PasoOnboarding.listo);
      expect(o.desdeRecuerdo, isTrue);
    });
  });

  group('siguientePaso', () {
    test('sin sesión pide el login', () async {
      participantes.haySesion = false;
      expect(await onboarding().siguientePaso(), PasoOnboarding.login);
    });

    test('quien se retiró no vuelve a ver el consentimiento', () async {
      participantes.retirado = DateTime(2026, 10, 30);
      expect(await onboarding().siguientePaso(), PasoOnboarding.retirado);
    });

    test('sin el consentimiento de uso de apps pide el consentimiento', () async {
      participantes.vigentes[TipoConsentimiento.ubicacion] = versionConsentimiento;
      expect(await onboarding().siguientePaso(), PasoOnboarding.consentimiento);
    });

    test('con una versión anterior del texto lo vuelve a pedir', () async {
      participantes.vigentes[TipoConsentimiento.usoApps] = '2026-09';
      expect(await onboarding().siguientePaso(), PasoOnboarding.consentimiento);
    });

    test('pide el perfil solo si aceptó ese tipo de dato', () async {
      aceptarUsoApps();
      expect(await onboarding().siguientePaso(), PasoOnboarding.listo);

      participantes.vigentes[TipoConsentimiento.perfil] = versionConsentimiento;
      expect(await onboarding().siguientePaso(), PasoOnboarding.perfil);

      participantes.perfilEnviado = true;
      expect(await onboarding().siguientePaso(), PasoOnboarding.listo);
    });

    test('sin el acceso a datos de uso pide el permiso', () async {
      aceptarUsoApps();
      permisoUso = false;
      expect(await onboarding().siguientePaso(), PasoOnboarding.permisoUso);
    });
  });

  group('permisos de ubicación y movimiento', () {
    test('no se piden a quien no aceptó ese tipo de dato', () async {
      aceptarUsoApps();
      expect(await onboarding().siguientePaso(), PasoOnboarding.listo);
    });

    test('se piden a quien los aceptó, primero la ubicación', () async {
      aceptarUsoApps();
      participantes.vigentes[TipoConsentimiento.ubicacion] = versionConsentimiento;
      participantes.vigentes[TipoConsentimiento.movimiento] = versionConsentimiento;
      final o = onboarding();

      expect(await o.siguientePaso(), PasoOnboarding.permisoUbicacion);
      sistema['ubicacionSiempre'] = true;
      expect(await o.siguientePaso(), PasoOnboarding.permisoMovimiento);
      sistema['permisoActividad'] = true;
      expect(await o.siguientePaso(), PasoOnboarding.listo);
    });

    test('con solo «mientras se usa» se vuelve a pedir: hace falta «todo el tiempo»', () async {
      aceptarUsoApps();
      participantes.vigentes[TipoConsentimiento.ubicacion] = versionConsentimiento;
      sistema['permisoUbicacion'] = true;
      expect(await onboarding().siguientePaso(), PasoOnboarding.permisoUbicacion);
    });

    test('«Ahora no» deja seguir', () async {
      aceptarUsoApps();
      participantes.vigentes[TipoConsentimiento.ubicacion] = versionConsentimiento;
      final o = onboarding()..omitir(PasoOnboarding.permisoUbicacion);
      expect(await o.siguientePaso(), PasoOnboarding.listo);
    });

    test('al terminar, la captura sabe qué tipos aceptó', () async {
      aceptarUsoApps();
      participantes.vigentes[TipoConsentimiento.movimiento] = versionConsentimiento;
      sistema['permisoActividad'] = true;
      final o = onboarding();
      expect(await o.siguientePaso(), PasoOnboarding.listo);

      await o.alTerminar();

      expect(tiposConfigurados, {'ubicacion': false, 'movimiento': true});
    });
  });

  test('al iniciar sesión describe el celular con el flavor', () async {
    participantes.haySesion = false;
    await onboarding(Entorno.dev).iniciarSesion('p01@ejemplo.pe', 'clave');
    expect(participantes.celular, {
      'modelo': 'motorola edge 50',
      'versionAndroid': 36,
      'flavor': 'dev',
    });
  });

  test('sin uso de apps no registra ningún consentimiento', () async {
    await expectLater(
      onboarding().aceptarConsentimientos({TipoConsentimiento.ubicacion}),
      throwsArgumentError,
    );
    expect(participantes.otorgados, isEmpty);
  });

  test('otorga solo lo marcado, uso de apps primero', () async {
    await onboarding().aceptarConsentimientos({
      TipoConsentimiento.perfil,
      TipoConsentimiento.usoApps,
    });
    expect(participantes.otorgados, [TipoConsentimiento.usoApps, TipoConsentimiento.perfil]);
  });

  test('pasado su último día, abrir la app no vuelve a capturar', () async {
    participantes.recoleccion = const EstadoRecoleccion(terminada: true);
    await onboarding().alTerminar();
    expect(llamadasNativas, contains('pausar'));
    expect(llamadasNativas, isNot(contains('activar')));
  });

  testWidgets('si el servidor no responde, no frena el inicio: activa la captura', (tester) async {
    participantes.estadoColgado = Completer();
    var listo = false;
    unawaited(onboarding().alTerminar().then((_) => listo = true));

    await tester.pump(EstadoRecoleccion.limite - const Duration(seconds: 1));
    expect(listo, isFalse);
    await tester.pump(const Duration(seconds: 2));
    expect(listo, isTrue);
    expect(llamadasNativas, contains('activar'));
  });

  test('sin red no se sabe si terminó: la captura se activa', () async {
    participantes.estadoFalla = true;
    await onboarding().alTerminar();
    expect(llamadasNativas, contains('activar'));
  });

  test('la captura arranca sola en recolección y no en dev', () async {
    await onboarding(Entorno.dev).alTerminar();
    expect(llamadasNativas, isNot(contains('activar')));

    await onboarding().alTerminar();
    expect(llamadasNativas, contains('activar'));
  });
}
