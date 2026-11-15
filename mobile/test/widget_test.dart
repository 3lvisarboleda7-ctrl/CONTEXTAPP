import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/app/app.dart';
import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/nativo/instalador.dart';
import 'package:contextapp/datos/remoto/actualizaciones.dart';
import 'package:contextapp/servicios/actualizacion_en_app.dart';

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

  group('versión nueva en la app completa', () {
    final ofrecer = find.byKey(const Key('dialogo-ofrecer-actualizacion'));
    Future<ActualizacionDisponible?> hayVersion() async =>
        const ActualizacionDisponible(apkUrl: 'https://x/app.apk');
    final enApp = ActualizacionEnApp(
      descargar: (_) => const Stream<Avance>.empty(),
      instalar: () async => ResultadoInstalacion.abierto,
    );

    testWidgets('con instalación dentro de la app (dev), se ofrece en un diálogo', (tester) async {
      await tester.pumpWidget(
        ContextApp(
          entorno: Entorno.dev,
          inicio: const Scaffold(body: Text('inicio')),
          comprobarActualizacion: hayVersion,
          actualizarEnApp: enApp,
        ),
      );
      await tester.pumpAndSettle();
      expect(ofrecer, findsOneWidget, reason: 'la hoja encuentra el Navigator de la app');
      expect(find.text('Se descarga aquí mismo'), findsOneWidget);
      expect(
        find.text('Se descarga aquí mismo. Al terminar, Android te pide confirmar.'),
        findsNothing,
        reason: 'con la hoja abierta, el banner no se repite arriba',
      );
    });

    testWidgets('sin ella (recolección), solo la franja que abre el navegador', (tester) async {
      await tester.pumpWidget(
        ContextApp(
          entorno: Entorno.recoleccion,
          inicio: const Scaffold(body: Text('inicio')),
          comprobarActualizacion: hayVersion,
        ),
      );
      await tester.pumpAndSettle();
      expect(ofrecer, findsNothing);
      expect(
        find.text('Se descarga en el navegador. Al terminar, ábrela e instálala.'),
        findsOneWidget,
      );
    });
  });
}
