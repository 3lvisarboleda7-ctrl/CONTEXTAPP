import 'dart:convert';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/core/tiempo.dart';
import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/dominio/modelos/launcher.dart';
import 'package:contextapp/dominio/modelos/simulacro.dart';
import 'package:contextapp/servicios/registro_riesgo.dart';
import 'package:contextapp/servicios/simulacros.dart';

void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  const evaluacion = EvaluacionLauncher(
    nivel: NivelProteccion.pin,
    puntaje: 7.5,
    modeloVersion: 'P04-v2',
    categoria: 'banca',
    actividad: 'a_pie',
    latitud: -12.0464,
    longitud: -77.0428,
    latenciaMs: 12,
  );

  group('datosEvaluado', () {
    Map<String, Object?> datos(EvaluacionLauncher e, [ModoProteccion modo = ModoProteccion.activo]) =>
        datosEvaluado(e, eventoRiesgoId: 'id-1', modeloVersion: 'P04-v2', modo: modo);

    test('lleva todo lo del contrato', () {
      expect(datos(evaluacion), {
        'eventoRiesgoId': 'id-1',
        'modeloVersion': 'P04-v2',
        'puntaje': 7.5,
        'nivel': 'medio',
        'accion': 'pidio_pin',
        'modo': 'activo',
        'esCritica': true,
        'categoria': 'banca',
        'actividad': 'a_pie',
        'latenciaMs': 12,
        'latitud': -12.0464,
        'longitud': -77.0428,
      });
    });

    test('en modo activo, la acción sigue al nivel', () {
      EvaluacionLauncher con(NivelProteccion n) => EvaluacionLauncher(nivel: n, modeloVersion: 'v');
      expect([for (final n in NivelProteccion.values) (datos(con(n))['nivel'], datos(con(n))['accion'])], [
        ('bajo', 'permitio'),
        ('medio', 'pidio_pin'),
        ('alto', 'oculto'),
      ]);
    });

    test('en sombra o pausado siempre permitió, y el nivel dice lo que habría hecho', () {
      const alto = EvaluacionLauncher(nivel: NivelProteccion.oculta, modeloVersion: 'v');
      for (final modo in [ModoProteccion.sombra, ModoProteccion.pausado]) {
        final d = datos(alto, modo);
        expect((d['accion'], d['nivel'], d['modo']), ('permitio', 'alto', modo.name));
      }
    });

    test('un puntaje no finito, ausente o por encima del tope del servidor va como nulo (M4)', () {
      expect(datos(const EvaluacionLauncher(nivel: NivelProteccion.oculta, puntaje: 1e15, modeloVersion: 'v'))['puntaje'], 1e15);
      for (final p in [double.nan, double.infinity, double.negativeInfinity, null, 1.0000001e15, 1e300]) {
        final e = EvaluacionLauncher(nivel: NivelProteccion.oculta, puntaje: p, modeloVersion: 'v');
        expect(datos(e).containsKey('puntaje'), isTrue);
        expect(datos(e)['puntaje'], isNull);
      }
    });

    test('la ubicación va solo con las dos coordenadas', () {
      const soloLat = EvaluacionLauncher(nivel: NivelProteccion.normal, latitud: -12.0, modeloVersion: 'v');
      const soloLon = EvaluacionLauncher(nivel: NivelProteccion.normal, longitud: -77.0, modeloVersion: 'v');
      for (final e in [soloLat, soloLon]) {
        expect(datos(e).containsKey('latitud'), isFalse);
        expect(datos(e).containsKey('longitud'), isFalse);
      }
    });

    test('una latencia negativa no sale (el contrato pide >= 0)', () {
      const e = EvaluacionLauncher(nivel: NivelProteccion.normal, latenciaMs: -3, modeloVersion: 'v');
      expect(datos(e)['latenciaMs'], 0);
    });
  });

  group('RegistroRiesgo', () {
    late BaseLocal base;
    final ahora = DateTime.parse('2026-11-24T10:00:00-05:00');

    setUp(() => base = BaseLocal(NativeDatabase.memory()));
    tearDown(() => base.close());

    Future<List<Map<String, Object?>>> enviados() async => [
      for (final f in await base.select(base.outbox).get()) jsonDecode(f.sobre) as Map<String, Object?>,
    ];

    RegistroRiesgo registro({Entorno entorno = Entorno.dev}) =>
        RegistroRiesgo(base: base, entorno: entorno, reloj: () => ahora);

    test('sin versión de modelo no encola nada', () async {
      const sinVersion = EvaluacionLauncher(nivel: NivelProteccion.pin, puntaje: 9);

      expect(await registro().evaluado(sinVersion), isNull);
      expect(await enviados(), isEmpty);
    });

    test('con versión encola el sobre completo, con la hora y origen prueba en dev', () async {
      final id = await registro().evaluado(evaluacion, modo: ModoProteccion.sombra);

      final [sobre] = await enviados();
      expect(sobre['type'], 'pe.uni.contextapp.riesgo.evaluado.v1');
      expect(sobre['dataschema'], 'contracts/eventos/riesgo.evaluado.v1.json');
      // Con la zona de la máquina (el CI corre en UTC): el instante es el mismo.
      expect(sobre['time'], rfc3339(ahora));
      expect(DateTime.parse(sobre['time']! as String).isAtSameMomentAs(ahora), isTrue);
      expect(sobre['origen'], 'prueba');
      expect(sobre['correlationid'], id);
      final data = sobre['data']! as Map<String, Object?>;
      expect(data['eventoRiesgoId'], id);
      expect(data['modo'], 'sombra');
      expect(data['accion'], 'permitio');
      expect(id, matches(RegExp(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')));
      // El id del evento CloudEvents es otro: el riesgo lo cita riesgo.confirmado.
      expect(sobre['id'], isNot(id));
    });

    test('la respuesta lleva el origen de la evaluación, aunque el simulacro ya terminó', () async {
      final periodo = PeriodoSimulacro(
        id: 's1',
        escenario: Escenario.values.first,
        inicio: ahora.subtract(const Duration(minutes: 30)),
        fin: ahora.subtract(const Duration(minutes: 1)),
      );
      await base.escribirAjuste(Simulacros.clave, jsonEncode([periodo.aJson()]));

      await registro().confirmado(
        'id-x',
        fuiYo: true,
        espera: const Duration(minutes: 2),
        evaluadaEn: ahora.subtract(const Duration(minutes: 2)),
      );
      await registro().confirmado('id-y', fuiYo: true, espera: Duration.zero);

      expect((await enviados()).map((s) => s['origen']), ['simulacro', 'prueba']);
    });

    test('durante un simulacro el origen es simulacro', () async {
      final periodo = PeriodoSimulacro(
        id: 's1',
        escenario: Escenario.values.first,
        inicio: ahora.subtract(const Duration(minutes: 5)),
      );
      await base.escribirAjuste(Simulacros.clave, jsonEncode([periodo.aJson()]));

      await registro().evaluado(evaluacion);
      await registro().confirmado('id-x', fuiYo: false, espera: const Duration(seconds: 3));

      expect((await enviados()).map((s) => s['origen']), ['simulacro', 'simulacro']);
    });

    test('lo que el contrato rechazaría no se envía', () async {
      for (final malo in [
        const EvaluacionLauncher(nivel: NivelProteccion.pin, puntaje: -0.0001, modeloVersion: 'v'),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, puntaje: 1, modeloVersion: ''),
        EvaluacionLauncher(nivel: NivelProteccion.pin, puntaje: 1, modeloVersion: 'v' * 41),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', latitud: 90.0001, longitud: 0),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', latitud: -90.0001, longitud: 0),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', latitud: 0, longitud: 180.0001),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', latitud: 0, longitud: -180.0001),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', categoria: 'juegos'),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', categoria: ''),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', actividad: 'corriendo'),
      ]) {
        expect(enviable(malo), isFalse);
        expect(await registro().evaluado(malo), isNull);
      }
      expect(await enviados(), isEmpty);

      // El borde sí: 40 caracteres, puntaje 0 y uno no finito (va como nulo).
      for (final bueno in [
        EvaluacionLauncher(nivel: NivelProteccion.pin, puntaje: 0, modeloVersion: 'v' * 40),
        const EvaluacionLauncher(nivel: NivelProteccion.oculta, puntaje: double.nan, modeloVersion: 'v'),
        const EvaluacionLauncher(nivel: NivelProteccion.oculta, modeloVersion: 'v'),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', latitud: 90, longitud: 180),
        const EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', latitud: -90, longitud: -180),
        // 40 caracteres que en UTF-16 son 80 unidades: el contrato los acepta.
        EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: '😀' * 40),
        for (final a in ['quieto', 'a_pie', 'en_vehiculo', 'desconocida'])
          EvaluacionLauncher(nivel: NivelProteccion.pin, modeloVersion: 'v', actividad: a),
      ]) {
        expect(enviable(bueno), isTrue);
      }
    });

    test('confirmado cita al evaluado y cuenta los segundos (nunca negativos)', () async {
      await registro().confirmado('id-x', fuiYo: true, espera: const Duration(milliseconds: 4999));
      await registro().confirmado('id-y', fuiYo: false, espera: const Duration(seconds: -2));

      final [a, b] = await enviados();
      expect(a['type'], 'pe.uni.contextapp.riesgo.confirmado.v1');
      expect(a['data'], {'eventoRiesgoId': 'id-x', 'fuiYo': true, 'segundosHastaResponder': 4});
      expect(a['correlationid'], 'id-x');
      expect(b['data'], {'eventoRiesgoId': 'id-y', 'fuiYo': false, 'segundosHastaResponder': 0});
    });
  });
}
