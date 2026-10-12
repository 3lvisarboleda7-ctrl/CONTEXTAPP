import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/dominio/modelos/consentimiento.dart';
import 'package:contextapp/servicios/onboarding.dart';
import 'package:contextapp/ui/onboarding/flujo_inicio.dart';

import 'falsos.dart';

/// Las pantallas se prueban por separado en `pantallas_onboarding_test.dart`.
/// Aquí se prueba lo que las une: que cada paso lleve al siguiente.
void main() {
  testWidgets('del login a la pantalla de estado', (tester) async {
    tester.view.physicalSize = const Size(1080, 4000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    final participantes = ParticipantesFalsos()..haySesion = false;
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(CapturaNativa.nombreCanal),
      (llamada) async => switch (llamada.method) {
        'tienePermisoUso' => true,
        'infoCelular' => {'modelo': 'motorola edge 50', 'versionAndroid': 36},
        'estado' => {'activa': true, 'pendientes': 3, 'consultadoHastaMs': 1},
        _ => null,
      },
    );

    await tester.pumpWidget(
      MaterialApp(
        home: FlujoInicio(
          onboarding: Onboarding(
            participantes: participantes,
            captura: CapturaNativa(),
            entorno: Entorno.dev,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Login
    await tester.enterText(find.byKey(const Key('correo')), 'p01@ejemplo.pe');
    await tester.enterText(find.byKey(const Key('clave')), 'clave');
    await tester.pump();
    await tester.tap(find.text('Ingresar'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);

    // Consentimiento
    expect(find.text('Consentimiento informado'), findsOneWidget);
    await tester.tap(find.byKey(const Key('consentimiento_uso_apps')));
    await tester.tap(find.byKey(const Key('declaracion')));
    await tester.pump();
    await tester.tap(find.text('Aceptar'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);

    // Sin consentimiento de perfil y con el permiso concedido: directo al estado.
    expect(participantes.vigentes.keys, [TipoConsentimiento.usoApps]);
    expect(find.text('Participante P01'), findsOneWidget);
    expect(find.text('Capturando'), findsOneWidget);
  });
}
