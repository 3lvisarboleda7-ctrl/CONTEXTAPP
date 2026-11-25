import 'dart:convert';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/datos/remoto/publicador_eventos.dart';
import 'package:contextapp/dominio/modelos/catalogo.dart';
import 'package:contextapp/servicios/sincronizador.dart';

const _sesion = '7f3a1c20-0000-4000-8000-000000000001';

/// El buffer SQLite de Kotlin, en memoria, detrás del mismo canal.
class BufferFalso {
  final registros = <Map<String, Object?>>[];
  var siguienteId = 0;

  /// Simula que la app muere justo antes de confirmarle al buffer nativo.
  var ignorarConfirmaciones = false;

  void agregar(String tipo, Map<String, Object?> datos) => registros.add({
    'id': ++siguienteId,
    'tipo': tipo,
    'instanteMs': 1792502104000 + siguienteId * 1000,
    'datos': jsonEncode({'sesionId': _sesion, ...datos}),
  });

  void sesionCon(int apps) {
    agregar('sesion.iniciada', {});
    for (var i = 1; i <= apps; i++) {
      agregar('uso.registrado', {
        'paquete': 'com.whatsapp',
        'categoriaAndroid': 4,
        'duracionS': 10,
        'posicionEnSesion': i,
        'segundosDesdeDesbloqueo': i,
        'paqueteAnterior': null,
      });
    }
    agregar('sesion.terminada', {'duracionS': 60, 'appsAbiertas': apps});
  }

  final llamadas = <String>[];

  Future<Object?> atender(MethodCall llamada) async {
    llamadas.add(llamada.method);
    switch (llamada.method) {
      case 'leerPendientes':
        return registros.take((llamada.arguments as Map)['limite'] as int).toList();
      case 'confirmar':
        if (!ignorarConfirmaciones) {
          final hasta = (llamada.arguments as Map)['hastaId'] as int;
          registros.removeWhere((r) => (r['id']! as int) <= hasta);
        }
        return null;
      default:
        return null;
    }
  }
}

PostgrestException _rechazo(String hint) =>
    PostgrestException(message: 'rechazado', hint: hint, code: 'P0001');

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  // Cada prueba abre su base en memoria: no son la misma instancia.
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late BaseLocal base;
  late BufferFalso buffer;
  late List<Map<String, Object?>> recibidos;
  late Future<void> Function(Map<String, Object?>) enviar;

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    buffer = BufferFalso();
    recibidos = [];
    enviar = (sobre) async => recibidos.add(sobre);
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(CapturaNativa.nombreCanal),
      buffer.atender,
    );
  });

  tearDown(() => base.close());

  Sincronizador sincronizador() => Sincronizador(
    base: base,
    captura: CapturaNativa(),
    publicador: PublicadorEventos(base: base, enviar: (s) => enviar(s)),
    descargarCatalogo: () async => const Catalogo(
      apps: {'com.whatsapp': AppCatalogo(categoria: 'mensajeria', esCritica: false)},
    ),
    entorno: Entorno.recoleccion,
    modeloDueno: null,
  );

  group('sincronizar', () {
    test('al terminar la recolección deja de capturar y no guarda nada más', () async {
      buffer.sesionCon(1);
      final s = Sincronizador(
        base: base,
        captura: CapturaNativa(),
        publicador: PublicadorEventos(
          base: base,
          enviar: (_) async => throw _rechazo('recoleccion_terminada'),
        ),
        descargarCatalogo: () async => const Catalogo(apps: {}),
        entorno: Entorno.recoleccion,
        modeloDueno: null,
      );
      await base.escribirAjuste('prueba', 'se conserva');

      final r = await s.sincronizar(capturarAntes: false);

      expect(r.terminada, isTrue);
      expect(buffer.llamadas, containsAll(['pausar', 'vaciar']));
      expect(await base.select(base.outbox).get(), isEmpty);
      expect(await base.leerAjuste('prueba'), 'se conserva', reason: 'no es un retiro');
    });

    Sincronizador conModelo(Future<void> Function() alDia, {String? rechazo}) => Sincronizador(
      base: base,
      captura: CapturaNativa(),
      publicador: PublicadorEventos(
        base: base,
        enviar: (s) async => rechazo == null ? recibidos.add(s) : throw _rechazo(rechazo),
      ),
      descargarCatalogo: () async => const Catalogo(apps: {}),
      entorno: Entorno.dev,
      modeloDueno: alDia,
    );

    test('baja el modelo del dueño después de enviar lo capturado', () async {
      buffer.sesionCon(1);
      int? enviadosAntes;

      await conModelo(() async => enviadosAntes = recibidos.length).sincronizar(capturarAntes: false);

      expect(enviadosAntes, isPositive);
      expect(recibidos, hasLength(enviadosAntes!));
    });

    test('un fallo al bajar el modelo no cambia el resultado del envío', () async {
      buffer.sesionCon(1);

      final r = await conModelo(() async => throw Exception('sin red')).sincronizar(capturarAntes: false);

      expect(r.enviados, recibidos.length);
      expect(r.enviados, isPositive);
    });

    test('a quien se retiró no se le baja el modelo', () async {
      buffer.sesionCon(1);
      var veces = 0;

      final r = await conModelo(() async => veces++, rechazo: 'participante_retirado').sincronizar(capturarAntes: false);

      expect(r.retirado, isTrue);
      expect(veces, 0);
    });

    test('lleva el buffer al servidor, en orden, y lo vacía', () async {
      buffer.sesionCon(2);

      final r = await sincronizador().sincronizar(capturarAntes: false);

      expect(r.enviados, 4);
      expect(recibidos.map((s) => s['type']), [
        'pe.uni.contextapp.sesion.iniciada.v1',
        'pe.uni.contextapp.uso.registrado.v1',
        'pe.uni.contextapp.uso.registrado.v1',
        'pe.uni.contextapp.sesion.terminada.v1',
      ]);
      expect(buffer.registros, isEmpty);
      expect(await sincronizador().enOutbox(), 0);
      expect(await sincronizador().ultimoEnvio(), isNotNull);
    });

    test('si la app muere antes de confirmar, no convierte dos veces', () async {
      buffer.sesionCon(1);
      buffer.ignorarConfirmaciones = true;
      enviar = (_) async => throw Exception('sin red');

      await sincronizador().sincronizar(capturarAntes: false);
      await sincronizador().sincronizar(capturarAntes: false);

      // El buffer nativo devolvió los mismos 3 registros las dos veces.
      expect(await sincronizador().enOutbox(), 3);
    });

    test('la sesión terminada en otro lote cuenta las críticas del anterior', () async {
      buffer.agregar('sesion.iniciada', {});
      buffer.agregar('uso.registrado', {
        'paquete': 'com.bcp.innovacxion.yapeapp',
        'categoriaAndroid': -1,
        'duracionS': 10,
        'posicionEnSesion': 1,
        'segundosDesdeDesbloqueo': 2,
        'paqueteAnterior': null,
      });
      final s = Sincronizador(
        base: base,
        captura: CapturaNativa(),
        publicador: PublicadorEventos(base: base, enviar: (s) => enviar(s)),
        descargarCatalogo: () async => const Catalogo(
          apps: {
            'com.bcp.innovacxion.yapeapp': AppCatalogo(categoria: 'billetera', esCritica: true),
          },
        ),
        entorno: Entorno.recoleccion,
        modeloDueno: null,
      );
      await s.sincronizar(capturarAntes: false);

      buffer.agregar('sesion.terminada', {'duracionS': 30, 'appsAbiertas': 1});
      await s.sincronizar(capturarAntes: false);

      final fin = recibidos.last['data']! as Map<String, Object?>;
      expect(fin['appsCriticasAbiertas'], 1);
    });

    test('sin catálogo ni copia guardada no convierte: espera', () async {
      buffer.sesionCon(1);
      final s = Sincronizador(
        base: base,
        captura: CapturaNativa(),
        publicador: PublicadorEventos(base: base, enviar: (s) => enviar(s)),
        descargarCatalogo: () async => throw Exception('sin red'),
        entorno: Entorno.recoleccion,
        modeloDueno: null,
      );
      await s.sincronizar(capturarAntes: false);
      expect(buffer.registros, hasLength(3), reason: 'se queda en el buffer nativo');
      expect(recibidos, isEmpty);
    });

    test('la sal se crea una vez y se reutiliza', () async {
      buffer.sesionCon(1);
      await sincronizador().sincronizar(capturarAntes: false);
      final sal = await base.leerAjuste(Sincronizador.claveSal);
      buffer.sesionCon(1);
      await sincronizador().sincronizar(capturarAntes: false);
      expect(await base.leerAjuste(Sincronizador.claveSal), sal);
      expect(sal, hasLength(greaterThanOrEqualTo(40)));
    });
  });

  group('publicar', () {
    Future<void> encolar(int n) async {
      for (var i = 0; i < n; i++) {
        await base
            .into(base.outbox)
            .insert(
              OutboxCompanion.insert(
                idEvento: 'e$i',
                tipo: 'sesion.iniciada',
                sobre: jsonEncode({'id': 'e$i'}),
                creadoEn: DateTime.now(),
              ),
            );
      }
    }

    test('un rechazo definitivo se descarta y la cola sigue', () async {
      await encolar(3);
      final r = await PublicadorEventos(
        base: base,
        enviar: (s) async {
          if (s['id'] == 'e1') throw _rechazo('sin_consentimiento');
          recibidos.add(s);
        },
      ).publicar();

      expect(r.enviados, 2);
      expect(r.descartados, 1);
      expect(r.pendientes, 0);
    });

    test('sin red se detiene y conserva el orden', () async {
      await encolar(3);
      final r = await PublicadorEventos(
        base: base,
        enviar: (s) async {
          if (s['id'] == 'e1') throw Exception('SocketException');
          recibidos.add(s);
        },
      ).publicar();

      expect(recibidos.map((s) => s['id']), ['e0']);
      expect(r.pendientes, 2, reason: 'e1 y e2 esperan, en ese orden');
    });

    test('con la sesión vencida la renueva una vez y reintenta', () async {
      await encolar(2);
      var vencida = true;
      var renovaciones = 0;
      final r = await PublicadorEventos(
        base: base,
        enviar: (s) async {
          if (vencida) throw _rechazo('no_autenticado');
          recibidos.add(s);
        },
        renovarSesion: () async {
          renovaciones++;
          vencida = false;
        },
      ).publicar();

      expect(renovaciones, 1);
      expect(r.enviados, 2);
    });

    test('si terminó su recolección, se detiene sin reintentar', () async {
      await encolar(2);
      var intentos = 0;
      final r = await PublicadorEventos(
        base: base,
        enviar: (_) async {
          intentos++;
          throw _rechazo('recoleccion_terminada');
        },
      ).publicar();
      expect(r.terminada, isTrue);
      expect(intentos, 1, reason: 'lo que sigue también se rechazaría');
    });

    test('si el participante se retiró, no envía nada más', () async {
      await encolar(2);
      final r = await PublicadorEventos(
        base: base,
        enviar: (_) async => throw _rechazo('participante_retirado'),
      ).publicar();
      expect(r.retirado, isTrue);
    });
  });
}
