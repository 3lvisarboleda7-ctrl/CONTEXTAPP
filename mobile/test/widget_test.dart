import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/app/app.dart';
import 'package:contextapp/core/entorno.dart';

final _cintaDev = find.byWidgetPredicate((widget) => widget is Banner && widget.message == 'DEV');

void main() {
  testWidgets('el flavor dev muestra la cinta DEV', (tester) async {
    await tester.pumpWidget(const ContextApp(entorno: Entorno.dev));
    expect(_cintaDev, findsOneWidget);
  });

  testWidgets('el flavor recoleccion no muestra la cinta', (tester) async {
    await tester.pumpWidget(const ContextApp(entorno: Entorno.recoleccion));
    expect(_cintaDev, findsNothing);
  });

  testWidgets('sin Supabase configurado avisa en vez de cerrarse', (tester) async {
    await tester.pumpWidget(const ContextApp(entorno: Entorno.dev));
    expect(find.byType(SinConfiguracion), findsOneWidget);
  });
}
