import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/ui/launcher/reloj_launcher.dart';

void main() {
  test('la hora en 24 y en 12 horas', () {
    DateTime a(int h, int m) => DateTime(2026, 11, 25, h, m);
    expect(horaDe(a(8, 3), con24: true), '08:03');
    expect(horaDe(a(0, 0), con24: true), '00:00');
    expect(horaDe(a(0, 5), con24: false), '12:05 a. m.');
    expect(horaDe(a(11, 59), con24: false), '11:59 a. m.');
    expect(horaDe(a(12, 0), con24: false), '12:00 p. m.');
    expect(horaDe(a(23, 9), con24: false), '11:09 p. m.');
  });

  test('la fecha, con cada día y cada mes', () {
    expect(fechaDe(DateTime(2026, 11, 25)), 'miércoles 25 de noviembre');
    // Del lunes 23 al domingo 29.
    expect(
      [for (var d = 23; d < 30; d++) fechaDe(DateTime(2026, 11, d)).split(' ').first],
      ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'],
    );
    expect(
      [for (var m = 1; m <= 12; m++) fechaDe(DateTime(2026, m, 1)).split(' ').last],
      [
        'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', //
        'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
      ],
    );
  });

  testWidgets('cambia justo con el minuto y sigue cambiando', (tester) async {
    var ahora = DateTime(2026, 11, 25, 8, 43, 59, 500);
    Future<void> avanzar(Duration d) async {
      ahora = ahora.add(d);
      await tester.pump(d);
    }

    await tester.pumpWidget(MaterialApp(home: RelojLauncher(reloj: () => ahora)));
    expect(find.text('8:43 a. m.'), findsOneWidget);
    await avanzar(const Duration(milliseconds: 499));
    expect(find.text('8:43 a. m.'), findsOneWidget);
    await avanzar(const Duration(milliseconds: 1));
    expect(find.text('8:44 a. m.'), findsOneWidget);
    await avanzar(const Duration(minutes: 1));
    expect(find.text('8:45 a. m.'), findsOneWidget);
  });

  testWidgets('usa 24 horas si el celular las usa', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (context) => MediaQuery(
            data: MediaQuery.of(context).copyWith(alwaysUse24HourFormat: true),
            child: RelojLauncher(reloj: () => DateTime(2026, 11, 25, 20, 5)),
          ),
        ),
      ),
    );
    expect(find.text('20:05'), findsOneWidget);
  });

  testWidgets('al despertar, el minuto cambia a su hora', (tester) async {
    var ahora = DateTime(2026, 11, 25, 8, 43, 10);
    Widget pantalla() => MaterialApp(home: RelojLauncher(reloj: () => ahora));
    await tester.pumpWidget(pantalla());

    // Dormido: pasan 20 minutos sin que avance el temporizador, y al volver al
    // inicio la pantalla se redibuja.
    ahora = DateTime(2026, 11, 25, 9, 3, 55);
    await tester.pumpWidget(pantalla());
    expect(find.text('9:03 a. m.'), findsOneWidget);
    ahora = DateTime(2026, 11, 25, 9, 4);
    await tester.pump(const Duration(seconds: 5));
    expect(find.text('9:04 a. m.'), findsOneWidget);
  });

  // El marco de pruebas falla si queda un temporizador al terminar.
  testWidgets('al quitarlo no deja un temporizador', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: RelojLauncher()));
    await tester.pumpWidget(const SizedBox());
  });
}
