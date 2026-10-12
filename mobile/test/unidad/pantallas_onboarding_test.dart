import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/dominio/modelos/consentimiento.dart';
import 'package:contextapp/dominio/modelos/perfil.dart';
import 'package:contextapp/ui/consentimiento/consentimiento_pantalla.dart';
import 'package:contextapp/ui/perfil/perfil_pantalla.dart';

Widget _app(Widget pantalla) => MaterialApp(home: pantalla);

/// Una pantalla alta: los formularios entran enteros y no hay que desplazarse.
void _pantallaAlta(WidgetTester tester) {
  tester.view.physicalSize = const Size(1080, 4000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
}

bool _habilitado(WidgetTester tester, String texto) =>
    tester.widget<FilledButton>(find.widgetWithText(FilledButton, texto)).onPressed != null;

void main() {
  testWidgets('el consentimiento exige uso de apps y la declaración', (tester) async {
    _pantallaAlta(tester);
    Set<TipoConsentimiento>? aceptados;
    await tester.pumpWidget(
      _app(ConsentimientoPantalla(alAceptar: (tipos) async => aceptados = tipos)),
    );

    Future<void> marcar(String clave) async {
      await tester.tap(find.byKey(Key(clave)));
      await tester.pump();
    }

    expect(_habilitado(tester, 'Aceptar'), isFalse, reason: 'nada viene marcado');

    await marcar('consentimiento_ubicacion');
    await marcar('declaracion');
    expect(_habilitado(tester, 'Aceptar'), isFalse, reason: 'falta uso de apps');

    await marcar('consentimiento_uso_apps');
    expect(_habilitado(tester, 'Aceptar'), isTrue);

    await tester.tap(find.text('Aceptar'));
    await tester.pump();
    expect(aceptados, {TipoConsentimiento.usoApps, TipoConsentimiento.ubicacion});
  });

  testWidgets('el perfil se envía solo con las cuatro respuestas', (tester) async {
    _pantallaAlta(tester);
    Perfil? enviado;
    await tester.pumpWidget(_app(PerfilPantalla(alGuardar: (p) async => enviado = p)));

    Future<void> elegir(String clave, String opcion) async {
      await tester.tap(find.byKey(Key('perfil_$clave')));
      await tester.pumpAndSettle();
      await tester.tap(find.text(opcion).last);
      await tester.pumpAndSettle();
    }

    await elegir('edad', '25 a 34 años');
    await elegir('estado_civil', 'Prefiero no responder');
    await elegir('ingresos', 'S/ 1 026 a S/ 2 500');
    expect(_habilitado(tester, 'Enviar perfil'), isFalse, reason: 'falta la ocupación');

    await elegir('ocupacion', 'Estudio y trabajo');
    await tester.tap(find.text('Enviar perfil'));
    await tester.pump();

    expect(enviado?.aFila(), {
      'rango_edad': '25-34',
      'estado_civil': 'prefiero_no_responder',
      'rango_ingresos': '1026_2500',
      'ocupacion': 'ambos',
    });
  });
}
