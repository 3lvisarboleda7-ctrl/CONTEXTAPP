import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/datos/remoto/actualizaciones.dart';
import 'package:contextapp/ui/comun/con_aviso_actualizacion.dart';

void main() {
  // Los mismos casos que en Sistema-Inteligente-Ventas, de donde viene el servicio.
  group('evaluar', () {
    test('sin fila en app_config, no hay nada que avisar', () {
      expect(Actualizaciones.evaluar(null, 'abc123'), isNull);
    });

    test('mismo sha que el instalado: sin aviso', () {
      final fila = {'build_sha': 'abc123', 'apk_url': 'https://x/app.apk'};
      expect(Actualizaciones.evaluar(fila, 'abc123'), isNull);
    });

    test('sha distinto: avisa con la URL de la APK', () {
      final fila = {'build_sha': 'nuevo456', 'apk_url': 'https://x/app.apk'};
      expect(Actualizaciones.evaluar(fila, 'abc123')?.apkUrl, 'https://x/app.apk');
    });

    test('fila sin build_sha o sin apk_url: no revienta, no avisa', () {
      expect(Actualizaciones.evaluar({'apk_url': 'https://x/app.apk'}, 'abc'), isNull);
      expect(Actualizaciones.evaluar({'build_sha': 'nuevo'}, 'abc'), isNull);
    });
  });

  group('banner', () {
    Future<List<String>> montar(WidgetTester tester, ActualizacionDisponible? disponible) async {
      final abiertas = <String>[];
      await tester.pumpWidget(
        MaterialApp(
          home: ConAvisoActualizacion(
            comprobar: () async => disponible,
            abrir: (url) async => abiertas.add(url),
            child: const Scaffold(body: Text('pantalla')),
          ),
        ),
      );
      await tester.pumpAndSettle();
      return abiertas;
    }

    testWidgets('sin versión nueva no aparece', (tester) async {
      await montar(tester, null);
      expect(find.text('Hay una versión nueva'), findsNothing);
      expect(find.text('pantalla'), findsOneWidget);
    });

    testWidgets('con versión nueva, Actualizar abre la APK en el navegador', (tester) async {
      final abiertas = await montar(
        tester,
        const ActualizacionDisponible(apkUrl: 'https://x/app.apk'),
      );
      expect(find.text('Hay una versión nueva'), findsOneWidget);
      expect(find.text('pantalla'), findsOneWidget, reason: 'la pantalla sigue debajo');

      await tester.tap(find.text('Actualizar'));
      await tester.pump();
      expect(abiertas, ['https://x/app.apk']);
    });
  });
}
