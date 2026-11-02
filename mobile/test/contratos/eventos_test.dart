import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:json_schema/json_schema.dart';

import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/dominio/eventos/conversor.dart';
import 'package:contextapp/dominio/modelos/catalogo.dart';

/// Lo que arma la app tiene que pasar los mismos JSON Schema que validan el
/// backend y `contratos.yml`. Un evento que no pasa aquí lo rechazaría
/// `fn_publicar_evento` en el celular de un participante.
void main() {
  JsonSchema esquema(String ruta) => JsonSchema.create(
    jsonDecode(File('../contracts/$ruta').readAsStringSync()),
    schemaVersion: SchemaVersion.draft2020_12,
  );

  final sobreSchema = esquema('sobre.schema.json');
  const sesionId = '7f3a1c20-0000-4000-8000-000000000001';
  // El mismo patrón que `fn_publicar_evento` (0005_outbox.sql).
  final rfc3339 = RegExp(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,9})?(Z|[+-]\d{2}:\d{2})$');

  final conversor = ConversorEventos(
    catalogo: const Catalogo(
      apps: {
        'com.bcp.innovacxion.yapeapp': AppCatalogo(categoria: 'billetera', esCritica: true),
        'com.whatsapp': AppCatalogo(categoria: 'mensajeria', esCritica: false),
      },
    ),
    sal: 'sal-de-prueba',
    entorno: Entorno.recoleccion,
  );

  var siguienteId = 0;
  RegistroCapturado registro(String tipo, Map<String, Object?> datos) => RegistroCapturado(
    id: ++siguienteId,
    tipo: tipo,
    instante: DateTime.utc(2026, 10, 20, 13, 15, 4),
    datos: {'sesionId': sesionId, ...datos},
  );

  RegistroCapturado uso(String paquete, int posicion, {int categoriaAndroid = -1}) =>
      registro('uso.registrado', {
        'paquete': paquete,
        'categoriaAndroid': categoriaAndroid,
        'duracionS': 73,
        'posicionEnSesion': posicion,
        'segundosDesdeDesbloqueo': 4,
        'paqueteAnterior': null,
      });

  /// Valida como lo haría el servidor: el sobre (con el `subject` que agrega
  /// Supabase) y su `data` contra el schema que cita `dataschema`.
  void validar(EventoArmado evento) {
    final sobre = evento.sobre;
    expect(sobre.containsKey('subject'), isFalse, reason: 'el subject lo pone Supabase');
    expect(sobre.containsKey('recibidoen'), isFalse, reason: 'recibidoen lo pone Supabase');
    expect(sobre['time'], matches(rfc3339));

    final comoEnElServidor = {...sobre, 'subject': '11111111-1111-1111-1111-111111111111'};
    final r = sobreSchema.validate(comoEnElServidor, validateFormats: true);
    expect(r.isValid, isTrue, reason: '${evento.tipo}: ${r.errors}');

    final ruta = (sobre['dataschema']! as String).replaceFirst('contracts/', '');
    final rd = esquema(ruta).validate(sobre['data'], validateFormats: true);
    expect(rd.isValid, isTrue, reason: '${evento.tipo}: ${rd.errors}');
  }

  test('una sesión completa produce eventos válidos y en orden', () {
    final sesiones = <String, SesionEnCurso>{};
    final eventos = [
      registro('sesion.iniciada', {}),
      uso('com.whatsapp', 1),
      uso('com.bcp.innovacxion.yapeapp', 2),
      uso('org.ejemplo.citas', 3, categoriaAndroid: 4),
      registro('sesion.terminada', {'duracionS': 300, 'appsAbiertas': 3}),
    ].map((r) => conversor.convertir(r, sesiones)!).toList();

    eventos.forEach(validar);
    expect(eventos.map((e) => e.sobre['type']), [
      'pe.uni.contextapp.sesion.iniciada.v1',
      'pe.uni.contextapp.uso.registrado.v1',
      'pe.uni.contextapp.uso.registrado.v1',
      'pe.uni.contextapp.uso.registrado.v1',
      'pe.uni.contextapp.sesion.terminada.v1',
    ]);
    expect(eventos.map((e) => e.sobre['correlationid']).toSet(), {sesionId});
    expect(eventos.map((e) => e.id).toSet(), hasLength(5), reason: 'cada evento con su id');

    final datos = [for (final e in eventos) e.sobre['data']! as Map<String, Object?>];
    expect(datos[1]['categoriaAnterior'], isNull);
    expect(datos[2]['categoriaAnterior'], 'mensajeria');
    expect(datos[3]['categoriaAnterior'], 'billetera');
    expect(datos[4]['appsCriticasAbiertas'], 1);
    expect(sesiones, isEmpty, reason: 'la sesión terminada no queda pendiente');
  });

  test('una app del catálogo viaja en claro; una de fuera, solo como hash', () {
    final sesiones = <String, SesionEnCurso>{};
    final yape = conversor.convertir(uso('com.bcp.innovacxion.yapeapp', 1), sesiones)!;
    final citas = conversor.convertir(uso('org.ejemplo.citas', 2, categoriaAndroid: 4), sesiones)!;

    final dYape = yape.sobre['data']! as Map<String, Object?>;
    expect(dYape['paquete'], 'com.bcp.innovacxion.yapeapp');
    expect(dYape.containsKey('paqueteHash'), isFalse);
    expect(dYape['esCritica'], isTrue);

    final dCitas = citas.sobre['data']! as Map<String, Object?>;
    expect(dCitas.containsKey('paquete'), isFalse);
    expect(dCitas['paqueteHash'], hashPaquete('org.ejemplo.citas', 'sal-de-prueba'));
    expect(dCitas['categoria'], 'redes');
    expect(jsonEncode(citas.sobre), isNot(contains('citas')), reason: 'el nombre no sale');
  });

  test('ubicación y movimiento producen eventos válidos fuera de una sesión', () {
    RegistroCapturado sinSesion(String tipo, Map<String, Object?> datos) => RegistroCapturado(
      id: ++siguienteId,
      tipo: tipo,
      instante: DateTime.utc(2026, 10, 20, 13, 15, 4),
      datos: datos,
    );
    final sesiones = <String, SesionEnCurso>{};
    final eventos = [
      sinSesion('ubicacion.muestreada', {
        'latitud': -12.0464,
        'longitud': -77.0428,
        'precisionM': 35.5,
        'fuente': 'fused',
      }),
      // Sin Play Services no siempre hay precisión.
      sinSesion('ubicacion.muestreada', {'latitud': -12.1, 'longitud': -77.03, 'fuente': 'red'}),
      sinSesion('movimiento.cambiado', {'actividad': 'en_vehiculo', 'transicion': 'entro'}),
    ].map((r) => conversor.convertir(r, sesiones)!).toList();

    eventos.forEach(validar);
    expect(eventos.map((e) => e.sobre['type']), [
      'pe.uni.contextapp.ubicacion.muestreada.v1',
      'pe.uni.contextapp.ubicacion.muestreada.v1',
      'pe.uni.contextapp.movimiento.cambiado.v1',
    ]);
    // Sin sesión, cada uno se agrupa consigo mismo.
    for (final e in eventos) {
      expect(e.sobre['correlationid'], e.id);
    }
    expect((eventos[1].sobre['data']! as Map).containsKey('precisionM'), isFalse);
  });

  test('el estado del celular produce un evento válido fuera de una sesión', () {
    final r = RegistroCapturado(
      id: ++siguienteId,
      tipo: 'celular.muestreado',
      instante: DateTime.utc(2026, 11, 2, 4, 15),
      datos: {'bateriaPct': 64, 'cargando': true, 'ahorroEnergia': false, 'red': 'wifi'},
    );
    final e = conversor.convertir(r, {})!;
    validar(e);
    expect(e.sobre['type'], 'pe.uni.contextapp.celular.muestreado.v1');
    expect(e.sobre['correlationid'], e.id);
    expect(e.sobre['data'], {'bateriaPct': 64, 'cargando': true, 'ahorroEnergia': false, 'red': 'wifi'});
  });

  test('en dev los eventos van como prueba', () {
    final dev = ConversorEventos(
      catalogo: const Catalogo(apps: {}),
      sal: 's',
      entorno: Entorno.dev,
    );
    final e = dev.convertir(registro('sesion.iniciada', {}), {})!;
    validar(e);
    expect(e.sobre['origen'], 'prueba');
  });

  test('los eventos del simulacro pasan su contrato', () {
    const id = '00000000-0000-4000-8000-000000000001';
    final instante = DateTime.utc(2026, 11, 17, 15);
    final eventos = [
      armarEvento(
        tipo: 'simulacro.iniciado',
        instante: instante,
        origen: 'simulacro',
        data: {'simulacroId': id, 'escenario': 'A'},
      ),
      armarEvento(
        tipo: 'simulacro.terminado',
        instante: instante.add(const Duration(minutes: 10)),
        origen: 'simulacro',
        data: {'simulacroId': id},
      ),
    ];
    eventos.forEach(validar);
  });

  test('la hora sale con la zona del celular', () {
    final e = conversor.convertir(registro('sesion.iniciada', {}), {})!;
    final leida = DateTime.parse(e.sobre['time']! as String);
    expect(leida.isAtSameMomentAs(DateTime.utc(2026, 10, 20, 13, 15, 4)), isTrue);
  });
}
