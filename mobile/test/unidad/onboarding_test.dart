import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/core/entorno.dart';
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
