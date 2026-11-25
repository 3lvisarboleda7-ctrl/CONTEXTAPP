import 'dart:convert';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/dominio/modelos/launcher.dart';
import 'package:contextapp/servicios/proteccion.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late BaseLocal base;
  late DateTime reloj;
  late Proteccion proteccion;
  late List<String> captura;
  late bool activa;
  Object? error;

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    // 29/11 a las 10:00 de Lima.
    reloj = DateTime.utc(2026, 11, 29, 15);
    captura = [];
    activa = true;
    error = null;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(CapturaNativa.nombreCanal),
      (llamada) async {
        captura.add(llamada.method);
        if (error != null && llamada.method != 'estado') throw error!;
        return llamada.method == 'estado' ? {'activa': activa} : null;
      },
    );
    proteccion = Proteccion(base: base, reloj: () => reloj);
  });
  tearDown(() => base.close());

  Future<void> historial(Map<String, (int, int)> dias) => base.escribirAjuste(
    Proteccion.claveDias,
    jsonEncode({
      for (final MapEntry(:key, :value) in dias.entries) key: {'n': value.$1, 'pin': value.$2},
    }),
  );

  Future<ModoProteccion> modo() async => (await proteccion.ahora()).modo;

  group('modo del día (los casos de backend/adaptacion/tests/test_politica.py)', () {
    test('el día 1 va en sombra', () {
      expect(Proteccion.modoDelDia(1, []), ModoProteccion.sombra);
    });

    test('se activa después de un día que no pasa del 10 %', () {
      expect(Proteccion.modoDelDia(2, [0.08]), ModoProteccion.activo);
      expect(Proteccion.modoDelDia(2, [0.10]), ModoProteccion.activo, reason: '10 % justo sí');
    });

    test('sigue en sombra si pasó del 10 % o no hubo datos', () {
      expect(Proteccion.modoDelDia(2, [0.15]), ModoProteccion.sombra);
      expect(Proteccion.modoDelDia(3, [null, null]), ModoProteccion.sombra);
      expect(Proteccion.modoDelDia(3, [0.15, 0.06]), ModoProteccion.activo);
    });

    test('una vez activo, un día malo no lo apaga', () {
      expect(Proteccion.modoDelDia(4, [0.06, 0.30, 0.25]), ModoProteccion.activo);
    });

    test('la tasa necesita 5 evaluaciones', () {
      expect(Proteccion.tasaPin((evaluaciones: 4, pin: 0)), isNull);
      expect(Proteccion.tasaPin((evaluaciones: 5, pin: 1)), 0.2);
      expect(Proteccion.tasaPin((evaluaciones: 10, pin: 1)), 0.1);
    });
  });

  group('con el historial del celular', () {
    test('sin evaluaciones: día 1, en sombra', () async {
      expect(await proteccion.ahora(), (modo: ModoProteccion.sombra, pausa: null, dia: 1));
    });

    test('el día 1 sigue en sombra aunque ya tenga datos buenos', () async {
      for (var i = 0; i < 20; i++) {
        await proteccion.anotar(NivelProteccion.normal, reloj);
      }
      expect(await modo(), ModoProteccion.sombra);
      // A las 23:59 de Lima (04:59 UTC del 30) sigue siendo el día 1.
      reloj = DateTime.utc(2026, 11, 30, 4, 59);
      expect(await modo(), ModoProteccion.sombra);
      reloj = DateTime.utc(2026, 11, 30, 5);
      expect(await proteccion.ahora(), (modo: ModoProteccion.activo, pausa: null, dia: 2));
    });

    test('cuenta PIN y ocultar como PIN, por el día de Lima de la evaluación', () async {
      for (final n in NivelProteccion.values) {
        await proteccion.anotar(n, reloj);
      }
      await proteccion.anotar(NivelProteccion.pin, DateTime.utc(2026, 11, 30, 4, 59));
      await proteccion.anotar(NivelProteccion.pin, DateTime.utc(2026, 11, 30, 5));

      expect(jsonDecode((await base.leerAjuste(Proteccion.claveDias))!), {
        '2026-11-29': {'n': 4, 'pin': 3},
        '2026-11-30': {'n': 1, 'pin': 1},
      });
    });

    test('descontar quita la evaluación y conserva el día 1', () async {
      await proteccion.anotar(NivelProteccion.pin, reloj);
      await proteccion.descontar(NivelProteccion.pin, reloj);

      expect(jsonDecode((await base.leerAjuste(Proteccion.claveDias))!), {
        '2026-11-29': {'n': 0, 'pin': 0},
      });
      reloj = DateTime.utc(2026, 12, 1, 15);
      expect((await proteccion.ahora()).dia, 3);
    });

    test('un día con pocas evaluaciones o con más de 10 % no activa; uno bueno, sí', () async {
      reloj = DateTime.utc(2026, 12, 2, 15);
      await historial({'2026-11-29': (4, 0), '2026-11-30': (10, 2)});
      expect(await proteccion.ahora(), (modo: ModoProteccion.sombra, pausa: null, dia: 4));
      await historial({'2026-11-29': (4, 0), '2026-11-30': (10, 2), '2026-12-01': (5, 0)});
      expect(await modo(), ModoProteccion.activo);
    });

    test('lo de hoy no decide hoy', () async {
      reloj = DateTime.utc(2026, 11, 30, 15);
      await historial({'2026-11-29': (3, 0), '2026-11-30': (50, 0)});
      expect(await modo(), ModoProteccion.sombra);
    });

    test('cruza de mes y año al contar los días', () async {
      reloj = DateTime.utc(2027, 1, 1, 15);
      await historial({'2026-11-29': (1, 0)});
      expect((await proteccion.ahora()).dia, 34);
    });

    test('atrasar el reloj no devuelve la sombra aunque hoy no haya evaluaciones', () async {
      for (final (dias, activa, atras) in [
        ({'2026-11-29': (10, 0)}, DateTime.utc(2026, 11, 30, 15), DateTime.utc(2026, 11, 29, 15)),
        ({'2026-11-29': (10, 5), '2026-11-30': (10, 0)}, DateTime.utc(2026, 12, 1, 15), DateTime.utc(2020)),
      ]) {
        await base.vaciar();
        await historial(dias);
        reloj = activa;
        expect(await modo(), ModoProteccion.activo);
        reloj = atras;
        expect(await modo(), ModoProteccion.activo);
      }
    });

    test('descontar sin nada contado no deja números negativos ni fija el día 1', () async {
      await proteccion.descontar(NivelProteccion.pin, reloj);
      expect(await base.leerAjuste(Proteccion.claveDias), isNull);

      // Ni el de PIN, si ese día solo hubo evaluaciones normales.
      await proteccion.anotar(NivelProteccion.normal, reloj);
      await proteccion.descontar(NivelProteccion.pin, reloj);
      expect(jsonDecode((await base.leerAjuste(Proteccion.claveDias))!), {
        '2026-11-29': {'n': 1, 'pin': 0},
      });
    });

    test('sin poder escribir (disco lleno), el día que se activa responde igual', () async {
      await historial({'2026-11-28': (10, 0)});
      await base.customStatement('PRAGMA query_only = ON');
      expect(await modo(), ModoProteccion.activo);
    });

    test('atrasar el reloj no devuelve la sombra', () async {
      await historial({'2026-11-29': (10, 0), '2026-11-30': (1, 0)});
      for (final atras in [DateTime.utc(2026, 11, 29, 15), DateTime.utc(2020)]) {
        reloj = atras;
        expect(await proteccion.ahora(), (modo: ModoProteccion.activo, pausa: null, dia: 2));
      }
    });

    test('un historial ilegible protege', () async {
      for (final roto in ['no es json', '[]', '{"2026-11-29":{}}', '{"x":{"n":1,"pin":0}}']) {
        await base.escribirAjuste(Proteccion.claveDias, roto);
        expect(await modo(), ModoProteccion.activo, reason: roto);
      }
    });

    test('las evaluaciones a la vez no se pisan', () async {
      await Future.wait([for (var i = 0; i < 20; i++) proteccion.anotar(NivelProteccion.pin, reloj)]);
      expect(jsonDecode((await base.leerAjuste(Proteccion.claveDias))!), {
        '2026-11-29': {'n': 20, 'pin': 20},
      });
    });

    test('retirarse o cerrar sesión borra el historial y la pausa', () async {
      await proteccion.anotar(NivelProteccion.pin, reloj);
      await proteccion.pausar(TipoPausa.pausado);
      await base.vaciar();
      expect(await proteccion.ahora(), (modo: ModoProteccion.sombra, pausa: null, dia: 1));
    });
  });

  group('pausa', () {
    test('manda sobre la sombra y sobre activo, hasta la medianoche de Lima', () async {
      await proteccion.pausar(TipoPausa.pausado);
      expect(await proteccion.ahora(), (modo: ModoProteccion.pausado, pausa: TipoPausa.pausado, dia: 1));
      await historial({'2026-11-28': (10, 0)});
      expect(await modo(), ModoProteccion.pausado);
      reloj = DateTime.utc(2026, 11, 30, 4, 59, 59);
      expect(await modo(), ModoProteccion.pausado);
      reloj = DateTime.utc(2026, 11, 30, 5);
      expect(await modo(), ModoProteccion.activo);
    });

    test('a las 23:30 de Lima dura media hora, no un día', () async {
      reloj = DateTime.utc(2026, 11, 30, 4, 30);
      await proteccion.pausar(TipoPausa.pausado);
      reloj = DateTime.utc(2026, 11, 30, 5);
      expect((await proteccion.ahora()).pausa, isNull);
    });

    test('atrasar el reloj termina la pausa, también desde una hora ya vista', () async {
      await proteccion.pausar(TipoPausa.pausado);
      reloj = DateTime.utc(2026, 11, 30, 4, 59);
      expect((await proteccion.ahora()).pausa, TipoPausa.pausado);

      // Sigue siendo después de cuando se pausó, pero antes de lo último visto.
      reloj = DateTime.utc(2026, 11, 29, 16);
      expect((await proteccion.ahora()).pausa, isNull);
      // Y devolver la hora no la revive.
      reloj = DateTime.utc(2026, 11, 30, 4, 59);
      expect((await proteccion.ahora()).pausa, isNull);
    });

    test('una corrección pequeña del reloj no la termina; una de más de 5 minutos, sí', () async {
      await proteccion.pausar(TipoPausa.pausado);
      reloj = reloj.subtract(const Duration(minutes: 5));
      expect((await proteccion.ahora()).pausa, TipoPausa.pausado);
      reloj = reloj.subtract(const Duration(seconds: 1));
      expect((await proteccion.ahora()).pausa, isNull);
    });

    test('una pausa vencida no revive al atrasar el reloj antes de cerrarla', () async {
      await proteccion.pausar(TipoPausa.prestado);
      reloj = DateTime.utc(2026, 11, 30, 14);
      expect((await proteccion.ahora()).pausa, isNull);
      reloj = DateTime.utc(2026, 11, 29, 16);
      expect((await proteccion.ahora()).pausa, isNull);

      await proteccion.alDia();
      expect(captura.last, 'activar', reason: 'la captura vuelve igual');
      expect(await base.leerAjuste(Proteccion.clavePausa), isNull);
    });

    test('una consulta no pisa la pausa que se quitó entretanto', () async {
      await proteccion.pausar(TipoPausa.pausado);
      reloj = reloj.add(const Duration(hours: 1));
      await Future.wait([proteccion.ahora(), proteccion.reanudar(), proteccion.ahora()]);
      expect(await base.leerAjuste(Proteccion.clavePausa), isNull);
    });

    test('sin poder escribir (disco lleno), prestado sigue prestado y la vencida sigue vencida', () async {
      await proteccion.pausar(TipoPausa.prestado);
      captura.clear();
      await base.customStatement('PRAGMA query_only = ON');

      reloj = reloj.add(const Duration(hours: 1));
      expect((await proteccion.ahora()).pausa, TipoPausa.prestado);
      await proteccion.alDia();
      expect(captura, isEmpty, reason: 'no vuelve a capturar');

      reloj = DateTime.utc(2026, 11, 30, 5);
      expect((await proteccion.ahora()).pausa, isNull);
    });

    test('se puede volver a pausar después', () async {
      await proteccion.pausar(TipoPausa.pausado);
      reloj = DateTime.utc(2026, 11, 30, 14);
      await proteccion.ahora();
      await proteccion.pausar(TipoPausa.pausado);
      expect((await proteccion.ahora()).pausa, TipoPausa.pausado);
    });

    test('prestado también es modo pausado, y las horas se guardan en UTC', () async {
      reloj = reloj.toLocal();
      await proteccion.pausar(TipoPausa.prestado);
      expect((await proteccion.ahora()).modo, ModoProteccion.pausado);
      final m = jsonDecode((await base.leerAjuste(Proteccion.clavePausa))!) as Map;
      expect(m['visto'], '2026-11-29T15:00:00.000Z');
      expect(m['hasta'], '2026-11-30T05:00:00.000Z');
      reloj = reloj.add(const Duration(minutes: 1));
      await proteccion.ahora();
      final despues = jsonDecode((await base.leerAjuste(Proteccion.clavePausa))!) as Map;
      expect(despues['visto'], '2026-11-29T15:01:00.000Z');
      expect(despues['capturaba'], true);
    });

    test('«pausar» no toca la captura; «prestar» la detiene y reanudar la devuelve', () async {
      await proteccion.pausar(TipoPausa.pausado);
      await proteccion.reanudar();
      expect(captura.where((m) => m != 'estado'), isEmpty);

      await proteccion.pausar(TipoPausa.prestado);
      expect((await proteccion.ahora()).pausa, TipoPausa.prestado);
      expect(captura, ['estado', 'pausar']);
      await proteccion.reanudar();
      expect(captura.last, 'activar');
      expect((await proteccion.ahora()).pausa, isNull);
    });

    test('si la captura ya estaba apagada, reanudar no la enciende', () async {
      activa = false;
      await proteccion.pausar(TipoPausa.prestado);
      await proteccion.reanudar();
      expect(captura, ['estado']);
    });

    test('si no se puede detener la captura, no queda prestado', () async {
      error = PlatformException(code: 'x');
      await expectLater(proteccion.pausar(TipoPausa.prestado), throwsA(isA<PlatformException>()));
      expect((await proteccion.ahora()).pausa, isNull);
      expect(await base.leerAjuste(Proteccion.clavePausa), isNull);
    });

    test('si la captura no vuelve a arrancar, la pausa se queda', () async {
      await proteccion.pausar(TipoPausa.prestado);
      error = PlatformException(code: 'x');
      await expectLater(proteccion.reanudar(), throwsA(isA<PlatformException>()));
      expect((await proteccion.ahora()).pausa, TipoPausa.prestado);
    });

    test('de prestado a pausado: la captura vuelve', () async {
      await proteccion.pausar(TipoPausa.prestado);
      await proteccion.pausar(TipoPausa.pausado);
      expect(captura, ['estado', 'pausar', 'activar']);
      expect((await proteccion.ahora()).pausa, TipoPausa.pausado);
    });

    test('al día: la vencida se cierra y devuelve la captura; la vigente sigue', () async {
      await proteccion.alDia();
      expect(captura, isEmpty);
      await proteccion.pausar(TipoPausa.prestado);
      await proteccion.alDia();
      expect((await proteccion.ahora()).pausa, TipoPausa.prestado);

      reloj = DateTime.utc(2026, 11, 30, 5);
      await proteccion.alDia();

      expect(captura.last, 'activar');
      expect(await base.leerAjuste(Proteccion.clavePausa), isNull);
    });

    test('una pausa ilegible no pausa, y se puede quitar', () async {
      for (final roto in ['no es json', '[]', '{}']) {
        await base.escribirAjuste(Proteccion.clavePausa, roto);
        expect((await proteccion.ahora()).pausa, isNull, reason: roto);
        await proteccion.alDia();
        expect(await base.leerAjuste(Proteccion.clavePausa), isNull, reason: roto);
      }
      expect(captura, isEmpty);
    });
  });

  test('el día y la medianoche de Lima no dependen de la zona del celular', () {
    expect(fechaLima(DateTime.utc(2026, 12, 1, 4, 59)), '2026-11-30');
    expect(fechaLima(DateTime.utc(2026, 12, 1, 5)), '2026-12-01');
    expect(fechaLima(DateTime.utc(2026, 12, 1, 4, 59).toLocal()), '2026-11-30');
    expect(fechaLima(DateTime.utc(2026, 12, 1, 5).toLocal()), '2026-12-01');
    expect(medianocheLima(DateTime.utc(2026, 12, 31, 15)), DateTime.utc(2027, 1, 1, 5));
    expect(medianocheLima(DateTime.utc(2026, 12, 1, 5)), DateTime.utc(2026, 12, 2, 5));
    expect(medianocheLima(DateTime.utc(2026, 12, 1, 5).toLocal()), DateTime.utc(2026, 12, 2, 5));
  });
}
