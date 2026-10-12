import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/dominio/modelos/consentimiento.dart';
import 'package:contextapp/servicios/onboarding.dart';

import 'falsos.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late ParticipantesFalsos participantes;
  late bool permisoUso;
  late List<String> llamadasNativas;

  setUp(() {
    participantes = ParticipantesFalsos();
    permisoUso = true;
    llamadasNativas = [];
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(CapturaNativa.nombreCanal),
      (llamada) async {
        llamadasNativas.add(llamada.method);
        return switch (llamada.method) {
          'tienePermisoUso' => permisoUso,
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

  test('la captura arranca sola en recolección y no en dev', () async {
    await onboarding(Entorno.dev).alTerminar();
    expect(llamadasNativas, isNot(contains('activar')));

    await onboarding().alTerminar();
    expect(llamadasNativas, contains('activar'));
  });
}
