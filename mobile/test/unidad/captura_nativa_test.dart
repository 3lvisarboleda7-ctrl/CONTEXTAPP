import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/datos/nativo/captura_nativa.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const canal = MethodChannel(CapturaNativa.nombreCanal);
  final llamadas = <MethodCall>[];

  void responder(Object? Function(MethodCall) respuesta) {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      canal,
      (llamada) async {
        llamadas.add(llamada);
        return respuesta(llamada);
      },
    );
  }

  setUp(llamadas.clear);

  test('lee los registros del buffer nativo con sus datos', () async {
    responder(
      (_) => [
        {
          'id': 7,
          'tipo': 'uso.registrado',
          'instanteMs': 1792502104000,
          'datos':
              '{"sesionId":"7f3a1c20-0000-4000-8000-000000000001","paquete":"com.whatsapp",'
              '"categoriaAndroid":4,"duracionS":73,"posicionEnSesion":2,'
              '"segundosDesdeDesbloqueo":4,"paqueteAnterior":null}',
        },
      ],
    );

    final registros = await CapturaNativa().leerPendientes(limite: 50);

    expect(llamadas.single.arguments, {'limite': 50});
    final r = registros.single;
    expect(r.id, 7);
    expect(r.tipo, 'uso.registrado');
    expect(r.instante, DateTime.fromMillisecondsSinceEpoch(1792502104000));
    expect(r.datos['paquete'], 'com.whatsapp');
    expect(r.datos['posicionEnSesion'], 2);
    expect(r.datos['paqueteAnterior'], isNull);
  });

  test('el estado sin ninguna consulta previa no inventa una fecha', () async {
    responder((_) => {'activa': false, 'pendientes': 0, 'consultadoHastaMs': 0});

    final estado = await CapturaNativa().estado();

    expect(estado.activa, isFalse);
    expect(estado.consultadoHasta, isNull);
  });

  test('confirmar manda hasta qué id se leyó', () async {
    responder((_) => null);

    await CapturaNativa().confirmar(42);

    expect(llamadas.single.method, 'confirmar');
    expect(llamadas.single.arguments, {'hastaId': 42});
  });
}
