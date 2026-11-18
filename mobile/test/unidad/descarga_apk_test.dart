import 'dart:async';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:contextapp/datos/nativo/instalador.dart';
import 'package:contextapp/servicios/actualizacion_en_app.dart';

/// Un servidor que entrega [trozos] con el tamaño [tamano] (o sin decirlo).
MockClient _servidor(List<List<int>> trozos, {int? tamano, int estado = 200}) {
  return MockClient.streaming((pedido, _) async {
    return http.StreamedResponse(
      Stream.fromIterable(trozos),
      estado,
      contentLength: tamano,
      request: pedido,
    );
  });
}

void main() {
  late Directory carpeta;
  late File destino;
  final url = Uri.parse('https://x/app.apk');

  setUp(() async {
    carpeta = await Directory.systemTemp.createTemp('descarga_apk_');
    destino = File('${carpeta.path}/contextapp.apk');
  });

  tearDown(() => carpeta.delete(recursive: true));

  group('descargarApk', () {
    test('con tamaño: emite el avance hasta 1 y deja el archivo completo', () async {
      final trozos = [List.filled(250, 1), List.filled(250, 2), List.filled(500, 3)];
      final avance = await descargarApk(_servidor(trozos, tamano: 1000), url, destino).toList();

      expect(avance.map((a) => a.fraccion), [0.0, 0.25, 0.5, 1.0]);
      expect(avance.map((a) => a.recibidos), [0, 250, 500, 1000]);
      expect(avance.map((a) => a.total).toSet(), {1000});
      final bytes = await destino.readAsBytes();
      expect(bytes, hasLength(1000));
      expect(bytes.first, 1);
      expect(bytes.last, 3);
    });

    test('emite a lo más un valor por punto porcentual', () async {
      final trozos = List.generate(1000, (_) => [7]);
      final avance = (await descargarApk(_servidor(trozos, tamano: 1000), url, destino).toList()).map((a) => a.fraccion).toList();
      expect(avance.first, 0.0);
      expect(avance.length, 101);
      expect(avance.last, 1.0);
    });

    test('sin tamaño: avisa cada MB descargado, sin fracción', () async {
      final mega = 1 << 20;
      final trozos = [for (var i = 0; i < 5; i++) List.filled(mega ~/ 2, 1)]; // 2,5 MB
      final avance = await descargarApk(_servidor(trozos), url, destino).toList();
      expect(avance.map((a) => a.recibidos), [0, mega, 2 * mega]);
      expect(avance.every((a) => a.total == null && a.fraccion == null), isTrue);
      expect(await destino.length(), 5 * (mega ~/ 2));
    });

    test('sin tamaño: solo avisa que no lo sabe, pero descarga igual', () async {
      final avance = await descargarApk(_servidor([List.filled(300, 9)]), url, destino).toList();
      expect(avance.map((a) => a.fraccion), [null]);
      expect(await destino.length(), 300);
    });

    test('HTTP distinto de 200: falla sin escribir', () async {
      // 206 es una respuesta parcial: no es la APK entera.
      for (final estado in [404, 206, 302]) {
        await expectLater(
          descargarApk(_servidor([List.filled(10, 1)], tamano: 10, estado: estado), url, destino).toList(),
          throwsA(isA<HttpException>()),
          reason: '$estado',
        );
        expect(destino.existsSync(), isFalse, reason: '$estado');
      }
    });

    test('cancelar mientras se abre la conexión: ni lee ni crea el archivo', () async {
      var leidos = 0;
      final lento = MockClient.streaming((pedido, _) async {
        await Future<void>.delayed(const Duration(milliseconds: 60));
        final cuerpo = Stream<List<int>>.fromIterable(List.generate(5, (_) => [1, 2, 3])).map((t) {
          leidos++;
          return t;
        });
        return http.StreamedResponse(cuerpo, 200, contentLength: 15, request: pedido);
      });
      final suscripcion = descargarApk(lento, url, destino).listen((_) {});
      await Future<void>.delayed(const Duration(milliseconds: 10));
      await suscripcion.cancel();
      await Future<void>.delayed(const Duration(milliseconds: 120));
      expect(leidos, 0);
      expect(destino.existsSync(), isFalse);
    });

    test('al avisar que el servidor se calló, ya dejó de leerlo', () async {
      final fuente = StreamController<List<int>>();
      final callado = MockClient.streaming(
        (p, _) async => http.StreamedResponse(fuente.stream, 200, contentLength: 100, request: p),
      );
      bool? escuchandoAlAvisar;
      final hecho = Completer<void>();
      descargarApk(callado, url, destino, silencio: const Duration(milliseconds: 50)).listen(
        (_) {},
        onError: (Object _) => escuchandoAlAvisar = fuente.hasListener,
        onDone: hecho.complete,
      );
      await Future<void>.delayed(const Duration(milliseconds: 10));
      fuente.add(List.filled(10, 1));
      await hecho.future;
      expect(escuchandoAlAvisar, isFalse);
    });

    test('si la conexión se corta a mitad, al avisar el archivo ya está cerrado', () async {
      // En Windows un archivo abierto no se puede borrar.
      final cortada = MockClient.streaming((p, _) async {
        final cuerpo = StreamController<List<int>>();
        cuerpo.add(List.filled(10, 1));
        cuerpo.addError(const SocketException('cortada'));
        cuerpo.close();
        return http.StreamedResponse(cuerpo.stream, 200, contentLength: 100, request: p);
      });
      final errores = <Object>[];
      Object? alBorrar;
      final hecho = Completer<void>();
      descargarApk(cortada, url, destino).listen(
        (_) {},
        onError: (Object e) {
          errores.add(e);
          try {
            destino.deleteSync();
          } catch (x) {
            alBorrar = x;
          }
        },
        onDone: hecho.complete,
      );
      await hecho.future;
      expect(errores.single, isA<SocketException>());
      expect(alBorrar, isNull, reason: 'el archivo ya estaba cerrado');
    });

    test('descarga incompleta: falla', () async {
      await expectLater(
        descargarApk(_servidor([List.filled(400, 1)], tamano: 1000), url, destino).toList(),
        throwsA(isA<HttpException>().having((e) => e.message, 'mensaje', contains('incompleta'))),
      );
    });

    test('APK vacía: falla', () async {
      await expectLater(
        descargarApk(_servidor([]), url, destino).toList(),
        throwsA(isA<HttpException>()),
      );
    });

    test('si el servidor se queda callado, se corta', () async {
      final callado = MockClient.streaming((pedido, _) async {
        final nunca = StreamController<List<int>>();
        return http.StreamedResponse(nunca.stream, 200, contentLength: 100, request: pedido);
      });
      await expectLater(
        descargarApk(callado, url, destino, silencio: const Duration(milliseconds: 50)).toList(),
        throwsA(isA<TimeoutException>()),
      );
    });

    test('si el servidor ni siquiera responde, se corta', () async {
      final mudo = MockClient.streaming((_, _) => Completer<http.StreamedResponse>().future);
      await expectLater(
        descargarApk(mudo, url, destino, silencio: const Duration(milliseconds: 50)).toList(),
        throwsA(isA<TimeoutException>()),
      );
    });

    test('Content-Length 0 cuenta como tamaño desconocido', () async {
      final avance = <double?>[];
      await expectLater(
        descargarApk(_servidor([], tamano: 0), url, destino).forEach((a) => avance.add(a.fraccion)),
        throwsA(isA<HttpException>()),
        reason: 'y vacía, falla',
      );
      expect(avance, [null]);
    });

    /// Un servidor que manda un trozo de 10 bytes cada 10 ms (20 en total) y
    /// cuenta cuántos le pidieron.
    ({MockClient cliente, int Function() enviados, bool Function() escuchado}) lento({int? tamano}) {
      var enviados = 0;
      late StreamController<List<int>> fuente;
      Timer? reloj;
      fuente = StreamController<List<int>>(
        onListen: () {
          reloj = Timer.periodic(const Duration(milliseconds: 10), (_) {
            fuente.add(List.filled(10, 1));
            enviados++;
            if (enviados == 20) {
              reloj?.cancel();
              fuente.close();
            }
          });
        },
        onCancel: () => reloj?.cancel(),
      );
      final cliente = MockClient.streaming(
        (pedido, _) async =>
            http.StreamedResponse(fuente.stream, 200, contentLength: tamano, request: pedido),
      );
      return (cliente: cliente, enviados: () => enviados, escuchado: () => fuente.hasListener);
    }

    for (final tamano in [null, 200]) {
      test('Cancelar corta la descarga en el acto (tamaño: $tamano)', () async {
        final s = lento(tamano: tamano);
        final primero = Completer<void>();
        final suscripcion = descargarApk(s.cliente, url, destino).listen((_) {
          if (!primero.isCompleted) primero.complete();
        });
        await primero.future;
        await Future<void>.delayed(const Duration(milliseconds: 35));
        await suscripcion.cancel();
        final alCancelar = s.enviados();
        expect(s.escuchado(), isFalse, reason: 'dejó de leer al servidor');

        await Future<void>.delayed(const Duration(milliseconds: 150));
        expect(s.enviados(), alCancelar, reason: 'no pidió ni un trozo más');
        expect(alCancelar, lessThan(20));
        final escrito = destino.existsSync() ? destino.lengthSync() : 0;
        expect(escrito, lessThanOrEqualTo(alCancelar * 10), reason: 'el archivo no siguió creciendo');
      });
    }
  });

  group('Avance', () {
    test('fracción solo con un tamaño positivo', () {
      expect(const Avance(250, 1000).fraccion, 0.25);
      expect(const Avance(250, null).fraccion, isNull);
      expect(const Avance(0, 0).fraccion, isNull);
    });
  });

  group('Instalador', () {
    TestWidgetsFlutterBinding.ensureInitialized();
    const canal = MethodChannel('pe.uni.contextapp/instalador');
    final mensajero = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;

    void responder(Object? Function(MethodCall) f) {
      mensajero.setMockMethodCallHandler(canal, (llamada) async => f(llamada));
    }

    tearDown(() => mensajero.setMockMethodCallHandler(canal, null));

    test('sin ruta de Kotlin no se descarga a ciegas', () async {
      for (final ruta in [null, '']) {
        responder((_) => ruta);
        await expectLater(const Instalador().rutaDescarga(), throwsA(isA<StateError>()));
      }
      responder((_) => '/cache/actualizacion/contextapp.apk');
      expect(await const Instalador().rutaDescarga(), '/cache/actualizacion/contextapp.apk');
    });

    test('en recolección (canal sin respuesta) instalar falla, no abre nada', () async {
      responder((_) => throw MissingPluginException());
      await expectLater(const Instalador().instalar(), throwsA(isA<MissingPluginException>()));
    });

    test('instalar traduce la respuesta de Kotlin', () async {
      for (final (respuesta, esperado) in [
        ('abierto', ResultadoInstalacion.abierto),
        ('sin_permiso', ResultadoInstalacion.sinPermiso),
        ('otra_app', ResultadoInstalacion.error),
        ('error', ResultadoInstalacion.error),
        (null, ResultadoInstalacion.error),
      ]) {
        responder((llamada) => llamada.method == 'instalar' ? respuesta : null);
        expect(await const Instalador().instalar(), esperado, reason: '$respuesta');
      }
    });

    test('la versión nativa descarga al archivo que indica Kotlin y luego instala', () async {
      final llamadas = <String>[];
      responder((llamada) {
        llamadas.add(llamada.method);
        return switch (llamada.method) {
          'ruta' => destino.path,
          'instalar' => 'abierto',
          _ => null,
        };
      });
      final enApp = ActualizacionEnApp.nativa(
        cliente: _servidor([List.filled(100, 5)], tamano: 100),
      );
      final avance = await enApp.descargar('https://x/app.apk').toList();
      expect(avance.last.fraccion, 1.0);
      expect(await destino.length(), 100);
      expect(await enApp.instalar(), ResultadoInstalacion.abierto);
      expect(llamadas, ['ruta', 'instalar']);
    });
  });
}
