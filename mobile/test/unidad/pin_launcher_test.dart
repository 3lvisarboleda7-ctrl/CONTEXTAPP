import 'dart:convert';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/servicios/pin_launcher.dart';

String _hex(List<int> bytes) => bytes.map((b) => b.toRadixString(16).padLeft(2, '0')).join();

void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late BaseLocal base;
  late DateTime ahora;
  PinLauncher pin() => PinLauncher(base: base, iteraciones: 10, reloj: () => ahora);

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    ahora = DateTime(2026, 11, 6, 12);
  });
  tearDown(() => base.close());

  test('PBKDF2-HMAC-SHA256 da los vectores del RFC 7914', () {
    expect(
      _hex(PinLauncher.derivar('passwd', utf8.encode('salt'), 1)),
      '55ac046e56e3089fec1691c22544b605f94185216dde0465e68b9d57c20dacbc',
    );
    expect(
      _hex(PinLauncher.derivar('Password', utf8.encode('NaCl'), 80000)),
      '4ddcd8f60b98be21830cee5ef22701f9641a4418d04c0414aeff08876b34ab56',
    );
  });

  test('guarda un hash con sal, nunca el PIN', () async {
    await pin().definir('482915');

    final guardado = await base.leerAjuste(PinLauncher.clave);
    expect(guardado, isNot(contains('482915')));
    expect(jsonDecode(guardado!), containsPair('iteraciones', 10));
  });

  test('el mismo PIN en dos celulares da hashes distintos', () async {
    await pin().definir('1234');
    final primero = await base.leerAjuste(PinLauncher.clave);
    await pin().definir('1234');
    expect(await base.leerAjuste(PinLauncher.clave), isNot(primero));
  });

  test('rechaza un PIN que no es de 4 a 6 dígitos', () async {
    for (final malo in ['123', '1234567', '12a4', '']) {
      expect(() => pin().definir(malo), throwsArgumentError, reason: malo);
    }
  });

  test('acepta el correcto y cuenta los intentos que quedan', () async {
    final p = pin();
    expect(await p.tienePin(), isFalse);
    await p.definir('1234');
    expect(await p.tienePin(), isTrue);

    expect(await p.verificar('1234'), isA<PinCorrecto>());
    expect((await p.verificar('0000') as PinIncorrecto).intentosRestantes, 4);
    expect((await p.verificar('1111') as PinIncorrecto).intentosRestantes, 3);
    // Uno correcto reinicia la cuenta.
    expect(await p.verificar('1234'), isA<PinCorrecto>());
    expect((await p.verificar('0000') as PinIncorrecto).intentosRestantes, 4);
  });

  test('tras 5 fallos hay que esperar, aunque se reabra el launcher', () async {
    await pin().definir('1234');
    for (var i = 0; i < 4; i++) {
      expect(await pin().verificar('0000'), isA<PinIncorrecto>());
    }
    expect(await pin().verificar('0000'), isA<PinBloqueado>());

    // Ni el correcto entra durante la espera, y un launcher nuevo la respeta.
    expect(await pin().verificar('1234'), isA<PinBloqueado>());

    ahora = ahora.add(PinLauncher.espera);
    expect(await pin().verificar('1234'), isA<PinCorrecto>());
  });

  test('pasada la espera, los fallos empiezan de cero', () async {
    await pin().definir('1234');
    for (var i = 0; i < 5; i++) {
      await pin().verificar('0000');
    }
    ahora = ahora.add(PinLauncher.espera);
    expect((await pin().verificar('0000') as PinIncorrecto).intentosRestantes, 4);
  });

  test('definir un PIN nuevo borra los fallos', () async {
    await pin().definir('1234');
    for (var i = 0; i < 5; i++) {
      await pin().verificar('0000');
    }
    await pin().definir('5678');
    expect(await pin().verificar('5678'), isA<PinCorrecto>());
  });
}
