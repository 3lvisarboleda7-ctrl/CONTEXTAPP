import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:supabase_flutter/supabase_flutter.dart' show AuthException, AuthRetryableFetchException, PostgrestException;

import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/datos/remoto/simulacros_remoto.dart';
import 'package:contextapp/dominio/eventos/conversor.dart';
import 'package:contextapp/dominio/modelos/catalogo.dart';
import 'package:contextapp/dominio/modelos/simulacro.dart';
import 'package:contextapp/servicios/simulacros.dart';
import 'package:contextapp/ui/simulacro/seccion_simulacro.dart';

class RemotoFalso implements SimulacrosRemoto {
  final abiertos = <String, String>{};
  final cerrados = <String, DateTime>{};
  var sinRed = false;
  var siguiente = 0;

  @override
  Future<String> abrir({required String escenario, required DateTime inicio}) async {
    if (sinRed) throw Exception('sin red');
    final id = '00000000-0000-4000-8000-${(++siguiente).toString().padLeft(12, '0')}';
    abiertos[id] = escenario;
    return id;
  }

  @override
  Future<void> cerrar({required String id, required DateTime fin}) async {
    if (sinRed) throw Exception('sin red');
    cerrados[id] = fin;
  }
}

void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late BaseLocal base;
  late RemotoFalso remoto;
  late DateTime ahora;
  late Simulacros simulacros;

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    remoto = RemotoFalso();
    ahora = DateTime(2026, 11, 17, 10);
    simulacros = Simulacros(base: base, remoto: remoto, reloj: () => ahora);
  });
  tearDown(() => base.close());

  Future<List<Map<String, Object?>>> outbox() async => [
    for (final f in await base.select(base.outbox).get())
      jsonDecode(f.sobre) as Map<String, Object?>,
  ];

  test('iniciar y terminar deja los dos eventos y cierra la fila', () async {
    final p = await simulacros.iniciar(Escenario.a);
    expect(await simulacros.enCurso(), isNotNull);
    expect(remoto.abiertos[p.id], 'A');

    ahora = ahora.add(const Duration(minutes: 12));
    await simulacros.terminar();

    expect(await simulacros.enCurso(), isNull);
    expect(remoto.cerrados[p.id], ahora);
    final eventos = await outbox();
    expect(eventos.map((e) => e['type']), [
      'pe.uni.contextapp.simulacro.iniciado.v1',
      'pe.uni.contextapp.simulacro.terminado.v1',
    ]);
    expect(eventos.map((e) => e['origen']).toSet(), {'simulacro'});
    expect((eventos.first['data']! as Map)['escenario'], 'A');
  });

  test('sin red no se inicia y no queda nada a medias', () async {
    remoto.sinRed = true;
    await expectLater(simulacros.iniciar(Escenario.b), throwsException);
    expect(await Simulacros.leer(base), isEmpty);
    expect(await outbox(), isEmpty);
  });

  test('terminar sin red lo cierra en el celular y se reintenta después', () async {
    final p = await simulacros.iniciar(Escenario.b);
    remoto.sinRed = true;
    ahora = ahora.add(const Duration(minutes: 5));
    await simulacros.terminar();

    expect(await simulacros.enCurso(), isNull, reason: 'la etiqueta deja de aplicarse ya');
    expect((await Simulacros.leer(base)).single.cerradoEnServidor, isFalse);

    remoto.sinRed = false;
    await simulacros.alDia();
    expect(remoto.cerrados[p.id], isNotNull);
    expect((await Simulacros.leer(base)).single.cerradoEnServidor, isTrue);
    expect((await outbox()).where((e) => '${e['type']}'.contains('terminado')), hasLength(1));
  });

  test('uno olvidado se cierra solo al tope, una sola vez', () async {
    final p = await simulacros.iniciar(Escenario.a);
    ahora = ahora.add(topeSimulacro + const Duration(hours: 3));

    expect(await simulacros.enCurso(), isNull);
    await simulacros.alDia();
    await simulacros.alDia();

    expect(remoto.cerrados[p.id]!.isAtSameMomentAs(p.inicio.add(topeSimulacro)), isTrue);
    expect((await outbox()).where((e) => '${e['type']}'.contains('terminado')), hasLength(1));
  });

  test('no se abren dos a la vez', () async {
    await simulacros.iniciar(Escenario.a);
    await expectLater(simulacros.iniciar(Escenario.b), throwsStateError);
  });

  group('etiqueta de cada registro', () {
    final inicio = DateTime(2026, 11, 17, 10);
    final periodo = PeriodoSimulacro(
      id: '00000000-0000-4000-8000-000000000001',
      escenario: Escenario.a,
      inicio: inicio,
      fin: inicio.add(const Duration(minutes: 20)),
    );

    String origen(DateTime instante, {Entorno entorno = Entorno.recoleccion}) {
      final conversor = ConversorEventos(
        catalogo: const Catalogo(apps: {}),
        sal: 's',
        entorno: entorno,
        simulacros: [periodo],
      );
      final r = RegistroCapturado(
        id: 1,
        tipo: 'sesion.iniciada',
        instante: instante,
        datos: const {'sesionId': '7f3a1c20-0000-4000-8000-000000000001'},
      );
      return conversor.convertir(r, {})!.sobre['origen']! as String;
    }

    test('se decide por la hora del registro, no por cuándo se convierte', () {
      expect(origen(inicio.subtract(const Duration(seconds: 1))), 'real');
      expect(origen(inicio), 'simulacro');
      expect(origen(inicio.add(const Duration(minutes: 19))), 'simulacro');
      expect(origen(inicio.add(const Duration(minutes: 20))), 'real');
    });

    test('en dev también se marca, para poder probarlo', () {
      expect(origen(inicio.add(const Duration(minutes: 1)), entorno: Entorno.dev), 'simulacro');
      expect(origen(inicio.subtract(const Duration(hours: 1)), entorno: Entorno.dev), 'prueba');
    });

    test('sin terminar, la etiqueta no pasa del tope', () {
      final abierto = PeriodoSimulacro(id: periodo.id, escenario: Escenario.b, inicio: inicio);
      expect(abierto.contiene(inicio.add(topeSimulacro - const Duration(minutes: 1))), isTrue);
      expect(abierto.contiene(inicio.add(topeSimulacro)), isFalse);
    });

    test('un periodo se guarda y se lee igual', () {
      final leido = PeriodoSimulacro.desdeJson(
        jsonDecode(jsonEncode(periodo.aJson())) as Map<String, Object?>,
      );
      expect(leido.id, periodo.id);
      expect(leido.escenario, Escenario.a);
      expect(leido.inicio.isAtSameMomentAs(periodo.inicio), isTrue);
      expect(leido.fin!.isAtSameMomentAs(periodo.fin!), isTrue);
    });
  });

  test('si no se abre, dice por qué: internet solo cuando el servidor no contestó', () {
    PostgrestException rechazo({String? hint, String? code}) =>
        PostgrestException(message: 'x', hint: hint, code: code ?? 'P0001');

    expect(porQueNoSeInicio(const SocketException('x')), contains('internet'));
    expect(porQueNoSeInicio(TimeoutException('x')), contains('internet'));
    // Sesión vencida y sin red: gotrue no pudo renovarla, no hay que volver a entrar.
    expect(porQueNoSeInicio(AuthRetryableFetchException(message: 'x')), contains('internet'));
    final delServidor = {
      rechazo(hint: 'fuera_de_ventana_simulacros'): 'días de simulacros',
      rechazo(hint: 'sin_consentimiento'): 'consentimiento',
      rechazo(hint: 'participante_retirado'): 'se retiró',
      rechazo(hint: 'sobre_invalido'): 'hora del celular',
      rechazo(code: '23505'): 'ya hay un simulacro',
      rechazo(): 'no lo aceptó',
      const AuthException('x'): 'volver a entrar',
    };
    for (final MapEntry(key: error, value: texto) in delServidor.entries) {
      expect(porQueNoSeInicio(error), allOf(contains(texto), isNot(contains('internet'))));
    }
  });

  testWidgets('el motivo del rechazo llega a la pantalla', (tester) async {
    final rechaza = _RemotoQueRechaza();
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SeccionSimulacro(
            simulacros: Simulacros(base: base, remoto: rechaza),
            enCurso: null,
            alCambiar: () {},
          ),
        ),
      ),
    );
    await tester.tap(find.byKey(const Key('iniciar_simulacro')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('escenario_B')));
    await tester.pumpAndSettle();
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
    await tester.pumpAndSettle();

    expect(rechaza.veces, 1);
    expect(find.textContaining('días de simulacros'), findsOneWidget);
    expect(find.textContaining('internet'), findsNothing);
  });
}

class _RemotoQueRechaza implements SimulacrosRemoto {
  var veces = 0;

  @override
  Future<String> abrir({required String escenario, required DateTime inicio}) async {
    veces++;
    throw const PostgrestException(message: 'x', hint: 'fuera_de_ventana_simulacros', code: 'P0001');
  }

  @override
  Future<void> cerrar({required String id, required DateTime fin}) async {}
}
