import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:crypto/crypto.dart' as crypto;
import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/remoto/modelo_remoto.dart';
import 'package:contextapp/dominio/modelos/modelo_dueno.dart';
import 'package:contextapp/servicios/modelo_dueno.dart';

final _onnx = Uint8List.fromList([1, 2, 3]);
final _perfil = Uint8List.fromList(utf8.encode('{"lugares":[],"historial":[]}'));

String _sha(List<int> b) => crypto.sha256.convert(b).toString();

FichaModelo _ficha({
  String participante = 'p1',
  String version = 'v1',
  String grupo = 'LTM',
  double medio = 1,
  double alto = 2,
  List<int>? onnx,
  List<int>? perfil,
  bool conPerfil = true,
}) => FichaModelo(
  participanteId: participante,
  version: version,
  grupo: grupo,
  umbralMedio: medio,
  umbralAlto: alto,
  rutaOnnx: '$participante/$version.onnx',
  sha256: _sha(onnx ?? _onnx),
  rutaPerfil: conPerfil ? '$participante/$version.perfil.json' : null,
  sha256Perfil: conPerfil ? _sha(perfil ?? _perfil) : null,
);

class _RemotoFalso implements ModeloRemoto {
  FichaModelo? fila;
  final archivos = <String, Uint8List>{};
  final bajados = <String>[];
  var sinRed = false;
  var consultaColgada = false;
  Future<void> Function()? alConsultar;

  /// Lo que pasa mientras se baja un archivo.
  Future<void> Function()? mientras;

  void publicar(FichaModelo f, {Uint8List? onnx, Uint8List? perfil}) {
    fila = f;
    archivos[f.rutaOnnx] = onnx ?? _onnx;
    if (f.rutaPerfil != null) archivos[f.rutaPerfil!] = perfil ?? _perfil;
  }

  @override
  Future<FichaModelo?> vigente() async {
    if (sinRed) throw const SocketException('sin red');
    if (consultaColgada) await Completer<void>().future;
    await alConsultar?.call();
    return fila;
  }

  /// Quién tiene la sesión al terminar de bajar.
  String? sesion = 'p1';
  final comprobados = <String>[];

  @override
  Future<bool> sigueSiendo(String participanteId) async {
    comprobados.add(participanteId);
    if (sesionColgada) await Completer<void>().future;
    return sesion == participanteId;
  }

  /// La red no contesta.
  var colgado = false;
  var sesionColgada = false;

  /// Lo que tarda cada archivo.
  Duration? demora;

  @override
  Future<Uint8List> bajar(String ruta) async {
    bajados.add(ruta);
    await mientras?.call();
    if (colgado) await Completer<void>().future;
    if (demora case final d?) await Future<void>.delayed(d);
    return archivos[ruta] ?? (throw Exception('404'));
  }
}

void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late BaseLocal base;
  late _RemotoFalso remoto;
  late ModeloDueno modelo;

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    remoto = _RemotoFalso();
    modelo = ModeloDueno(base: base, remoto: remoto);
  });
  tearDown(() => base.close());

  test('baja el modelo y el perfil, y quedan como se publicaron', () async {
    remoto.publicar(_ficha());

    await modelo.alDia();

    final m = (await modelo.leer())!;
    expect(m.ficha.id, _ficha().id);
    expect(m.onnx, _onnx);
    expect(m.perfil, _perfil);
    expect(await base.leerAjuste(ModeloDueno.claveDescarga), isNull);
  });

  test('sin cambios no vuelve a bajar ni a escribir nada', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();
    remoto.bajados.clear();
    remoto.comprobados.clear();

    await modelo.alDia();

    expect(remoto.bajados, isEmpty);
    expect(remoto.comprobados, isEmpty, reason: 'no llegó a guardar');
    expect(await base.leerAjuste(ModeloDueno.claveDescarga), isNull);
    expect((await modelo.leer())!.ficha.id, _ficha().id);
  });

  test('una recalibración cambia los umbrales sin bajar los archivos otra vez', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();
    remoto.bajados.clear();
    remoto.publicar(_ficha(medio: 1.5, alto: 2.5));

    await modelo.alDia();

    final m = (await modelo.leer())!;
    expect(remoto.bajados, isEmpty);
    expect((m.ficha.umbralMedio, m.ficha.umbralAlto), (1.5, 2.5));
    expect(m.onnx, _onnx);
    expect(m.perfil, _perfil);
  });

  test('si lo guardado se dañó, la siguiente versión lo vuelve a bajar', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();
    remoto.bajados.clear();
    await base.escribirAjuste(ModeloDueno.claveOnnx, base64Encode([9]));
    remoto.publicar(_ficha(medio: 1.5));

    await modelo.alDia();

    expect(remoto.bajados, ['p1/v1.onnx']);
    expect((await modelo.leer())!.onnx, _onnx);
  });

  test('una versión nueva reemplaza el modelo y el perfil', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();
    final onnx = Uint8List.fromList([4, 5]);
    final perfil = Uint8List.fromList([6]);
    remoto.publicar(_ficha(version: 'v2', onnx: onnx, perfil: perfil), onnx: onnx, perfil: perfil);

    await modelo.alDia();

    final m = (await modelo.leer())!;
    expect(m.ficha.version, 'v2');
    expect(m.onnx, onnx);
    expect(m.perfil, perfil);
  });

  test('un modelo T no baja perfil y borra el del anterior', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();
    remoto.bajados.clear();
    final onnx = Uint8List.fromList([7]);
    remoto.publicar(_ficha(version: 'v2', grupo: 'T', conPerfil: false, onnx: onnx), onnx: onnx);

    await modelo.alDia();

    expect(remoto.bajados, ['p1/v2.onnx']);
    expect((await modelo.leer())!.perfil, isNull);
    expect(await base.leerAjuste(ModeloDueno.clavePerfil), isNull);
  });

  for (final (nombre, onnx, perfil) in [
    ('el modelo', Uint8List.fromList([9]), _perfil),
    ('el perfil', Uint8List.fromList([4, 5]), Uint8List.fromList([9])),
  ]) {
    test('si $nombre no coincide con su huella, se queda el anterior entero', () async {
      remoto.publicar(_ficha());
      await modelo.alDia();
      remoto.publicar(_ficha(version: 'v2', onnx: [4, 5], perfil: [6]), onnx: onnx, perfil: perfil);

      await expectLater(modelo.alDia(), throwsA(isA<ModeloInvalido>()));

      final m = (await modelo.leer())!;
      expect(m.ficha.version, 'v1');
      expect(m.onnx, _onnx);
      expect(m.perfil, _perfil);
    });
  }

  test('sin red o sin el archivo, se queda el anterior', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();
    remoto.sinRed = true;
    await expectLater(modelo.alDia(), throwsA(isA<SocketException>()));
    remoto
      ..sinRed = false
      ..fila = _ficha(version: 'v2', onnx: [4]);
    await expectLater(modelo.alDia(), throwsException);

    expect((await modelo.leer())!.ficha.version, 'v1');
  });

  test('sin modelo vigente, se borra el que había', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();
    remoto.fila = null;

    await modelo.alDia();

    expect(await modelo.leer(), isNull);
    expect(await base.select(base.ajustes).get(), isEmpty);
  });

  test('si se retiran mientras baja, no queda nada en el celular', () async {
    remoto
      ..publicar(_ficha())
      ..mientras = base.vaciar;

    await modelo.alDia();

    expect(await base.select(base.ajustes).get(), isEmpty);
  });

  test('retirarse se lleva el modelo y el perfil', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();

    await base.vaciar();

    expect(await modelo.leer(), isNull);
    expect(await base.select(base.ajustes).get(), isEmpty);
  });

  test('si cierran la sesión o entra otra cuenta mientras baja, no se guarda', () async {
    for (final otra in [null, 'p2']) {
      remoto
        ..publicar(_ficha())
        ..sesion = otra;

      await modelo.alDia();

      expect(remoto.comprobados.last, 'p1');
      expect(await base.select(base.ajustes).get(), isEmpty);
    }
  });

  // Lo guardado se dañó: se repone en la siguiente sincronización, aunque el
  // servidor no haya publicado nada nuevo (si no, el launcher pediría el PIN
  // en cada apertura hasta la próxima publicación).
  for (final (nombre, clave, valor) in [
    ('la ficha no es JSON', ModeloDueno.claveFicha, 'no es json'),
    ('la ficha es de otra versión de la app', ModeloDueno.claveFicha, '{}'),
    ('falta el modelo', ModeloDueno.claveOnnx, null),
    ('el modelo cambió', ModeloDueno.claveOnnx, base64Encode([9])),
    ('el modelo no es base64', ModeloDueno.claveOnnx, '***'),
    ('falta el perfil', ModeloDueno.clavePerfil, null),
    ('el perfil cambió', ModeloDueno.clavePerfil, base64Encode([9])),
    ('el perfil no es base64', ModeloDueno.clavePerfil, '***'),
  ]) {
    test('se repone solo: $nombre', () async {
      remoto.publicar(_ficha());
      await modelo.alDia();
      valor == null ? await base.borrarAjuste(clave) : await base.escribirAjuste(clave, valor);

      await modelo.alDia();

      final m = (await modelo.leer())!;
      expect(m.ficha.id, _ficha().id);
      expect(m.onnx, _onnx);
      expect(m.perfil, _perfil);
    });

    test('se borra si ya no hay modelo: $nombre', () async {
      remoto.publicar(_ficha());
      await modelo.alDia();
      valor == null ? await base.borrarAjuste(clave) : await base.escribirAjuste(clave, valor);
      remoto.fila = null;

      await modelo.alDia();

      expect(await base.select(base.ajustes).get(), isEmpty);
    });
  }

  test('una red que no contesta se corta y se queda el anterior', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();
    const corto = Duration(milliseconds: 20);
    const largo = Duration(seconds: 20);
    remoto
      ..publicar(_ficha(version: 'v2', onnx: [4]), onnx: Uint8List.fromList([4]))
      ..consultaColgada = true;
    await expectLater(
      ModeloDueno(base: base, remoto: remoto, limiteConsulta: corto, limiteArchivos: largo).alDia(),
      throwsA(isA<TimeoutException>()),
    );
    remoto
      ..consultaColgada = false
      ..colgado = true;
    await expectLater(
      ModeloDueno(base: base, remoto: remoto, limiteConsulta: largo, limiteArchivos: corto).alDia(),
      throwsA(isA<TimeoutException>()),
    );

    remoto
      ..colgado = false
      ..sesionColgada = true;
    await expectLater(
      ModeloDueno(base: base, remoto: remoto, limiteConsulta: corto, limiteArchivos: largo).alDia(),
      throwsA(isA<TimeoutException>()),
    );

    expect((await modelo.leer())!.ficha.version, 'v1');
    expect(await base.leerAjuste(ModeloDueno.claveDescarga), isNull);
  }, timeout: const Timeout(Duration(seconds: 10)));

  test('el límite de los archivos es para los dos juntos', () async {
    remoto
      ..publicar(_ficha())
      ..demora = const Duration(milliseconds: 300);
    await expectLater(
      ModeloDueno(base: base, remoto: remoto, limiteArchivos: const Duration(milliseconds: 450)).alDia(),
      throwsA(isA<TimeoutException>()),
    );
    expect(remoto.bajados, hasLength(2));
    // Lo que termina de bajar después del límite tampoco se guarda.
    await Future<void>.delayed(const Duration(milliseconds: 300));
    expect(await modelo.leer(), isNull);
  });

  test('el peor caso deja al worker (90 s) 30 s para arrancar y enviar', () {
    expect(modelo.peorCaso, modelo.limiteConsulta * 2 + modelo.limiteArchivos);
    expect(modelo.peorCaso, lessThanOrEqualTo(const Duration(seconds: 60)));
  });

  test('«ya no hay modelo» no borra el que otra descarga acaba de guardar', () async {
    final otro = ModeloDueno(base: base, remoto: _RemotoFalso()..publicar(_ficha(version: 'v2')));
    remoto.alConsultar = otro.alDia;

    await modelo.alDia();

    expect((await modelo.leer())!.ficha.version, 'v2');
  });

  test('una descarga que empezó antes no pisa a la más nueva', () async {
    remoto.publicar(_ficha());
    final otro = ModeloDueno(base: base, remoto: _RemotoFalso()..publicar(_ficha(version: 'v2')));
    remoto.mientras = () async {
      remoto.mientras = null;
      await otro.alDia();
    };

    await modelo.alDia();

    expect((await modelo.leer())!.ficha.version, 'v2');
  });

  test('una ficha que no se puede usar no se baja', () async {
    for (final mala in [
      _ficha(conPerfil: false),
      _ficha(grupo: 'X'),
      _ficha(version: ' '),
      _ficha(version: 'v' * 41),
      _ficha(medio: 3),
      _ficha(medio: double.nan),
      _ficha(alto: double.infinity),
    ]) {
      remoto.publicar(mala);
      await expectLater(modelo.alDia(), throwsA(isA<ModeloInvalido>()));
    }
    expect(remoto.bajados, isEmpty);
    expect(_ficha(grupo: 'T', conPerfil: false).problema, isNull);
    expect(_ficha(grupo: 'LT').problema, isNull);
    expect(_ficha(medio: 2, alto: 2).problema, isNull);
  });

  test('lo guardado a medias no se usa', () async {
    remoto.publicar(_ficha());
    await modelo.alDia();
    await base.borrarAjuste(ModeloDueno.clavePerfil);
    await expectLater(modelo.leer(), throwsA(isA<ModeloInvalido>()));
    await base.escribirAjuste(ModeloDueno.clavePerfil, base64Encode(_perfil));
    await base.borrarAjuste(ModeloDueno.claveOnnx);
    await expectLater(modelo.leer(), throwsA(isA<ModeloInvalido>()));
  });

  test('la ficha se lee de la fila de Supabase: los enteros también valen', () {
    final f = FichaModelo.desdeMapa({
      'participante_id': 'p1',
      'version': 'v1',
      'grupo_variables': 'T',
      'umbral_medio': 1,
      'umbral_alto': 2.5,
      'ruta_onnx': 'p1/v1.onnx',
      'sha256': 'a',
      'ruta_perfil': null,
      'sha256_perfil': null,
    });

    expect((f.umbralMedio, f.umbralAlto, f.rutaPerfil), (1.0, 2.5, null));
    expect(FichaModelo.desdeJson(f.aJson()).id, f.id);
    for (final columna in (jsonDecode(f.aJson()) as Map).keys) {
      expect(FichaModelo.columnas, contains(columna));
    }
  });

  test('cualquier cambio que decide cambia el id', () {
    final ids = {
      for (final f in [
        _ficha(),
        _ficha(participante: 'p2'),
        _ficha(version: 'v2'),
        _ficha(grupo: 'LT'),
        _ficha(medio: 1.1),
        _ficha(alto: 2.1),
        _ficha(onnx: [8]),
        _ficha(perfil: [8]),
      ])
        f.id,
    };
    expect(ids, hasLength(8));
  });
}
