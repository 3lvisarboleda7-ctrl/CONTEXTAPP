import 'dart:async';
import 'dart:convert';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:uuid/uuid.dart';
import 'package:uuid/data.dart' show V4Options;

import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/datos/nativo/launcher_nativo.dart';
import 'package:contextapp/dominio/modelos/catalogo.dart';
import 'package:contextapp/dominio/modelos/launcher.dart';
import 'package:contextapp/dominio/modelos/modelo_dueno.dart';
import 'package:contextapp/dominio/modelos/simulacro.dart';
import 'package:contextapp/servicios/launcher.dart';
import 'package:contextapp/servicios/modelo_dueno.dart';
import 'package:contextapp/servicios/pin_launcher.dart';
import 'package:contextapp/servicios/proteccion.dart';
import 'package:contextapp/servicios/registro_riesgo.dart';
import 'package:contextapp/servicios/simulacros.dart';
import 'package:contextapp/servicios/sincronizador.dart';
import 'package:contextapp/ui/comun/tema.dart';
import 'package:contextapp/ui/launcher/launcher_pantalla.dart';
import 'package:contextapp/ui/launcher/pin_dialogos.dart' show tituloPrimerPin;
import 'package:contextapp/ui/launcher/reloj_launcher.dart';

const _yape = 'com.bcp.innovacxion.yapeapp';
const _whatsapp = 'com.whatsapp';
const _citas = 'org.ejemplo.citas';
const _notas = 'org.ejemplo.notas';

/// Entre leer la ficha y leer los archivos, la sincronización publica otro.
class _ModeloQueCambia extends ModeloDueno {
  _ModeloQueCambia(BaseLocal base, this.cambiar) : super(base: base);

  Future<void> Function()? cambiar;

  @override
  Future<ModeloBajado?> leer() async {
    final hacer = cambiar;
    cambiar = null;
    await hacer?.call();
    return super.leer();
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late BaseLocal base;
  late List<MethodCall> llamadas;
  late String nivel;
  // El nivel que da el modelo a una app en particular; las demás, [nivel].
  late Map<String, String> nivelPorPaquete;
  String? version;
  double? latitud;
  double? longitud;
  late bool falla;
  late bool otraApp;
  Object? errorAlListar;
  Future<void> Function()? alListar;
  Object? errorAlCargar;
  Future<void> Function()? alCargar;
  Object? errorAlEvaluar;
  late List<String> captura;
  late bool capturaActiva;
  Object? errorAlPausar;
  Object? errorAlActivar;

  setUp(() {
    base = BaseLocal(NativeDatabase.memory());
    llamadas = [];
    nivel = 'normal';
    nivelPorPaquete = {};
    version = null;
    latitud = null;
    longitud = null;
    falla = false;
    otraApp = false;
    errorAlListar = null;
    alListar = null;
    errorAlCargar = null;
    alCargar = null;
    errorAlEvaluar = null;
    captura = [];
    capturaActiva = true;
    errorAlPausar = null;
    errorAlActivar = null;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(CapturaNativa.nombreCanal),
      (llamada) async {
        captura.add(llamada.method);
        if (llamada.method == 'pausar' && errorAlPausar != null) throw errorAlPausar!;
        if (llamada.method == 'activar' && errorAlActivar != null) throw errorAlActivar!;
        return llamada.method == 'estado' ? {'activa': capturaActiva} : null;
      },
    );
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(LauncherNativo.nombreCanal),
      (llamada) async {
        llamadas.add(llamada);
        if (llamada.method == 'apps') await alListar?.call();
        if (llamada.method == 'cargarModelo') await alCargar?.call();
        if (llamada.method == 'cargarModelo' && errorAlCargar != null) throw errorAlCargar!;
        if (llamada.method == 'evaluar' && errorAlEvaluar != null) throw errorAlEvaluar!;
        return switch (llamada.method) {
          // Como las ordena Android: por nombre.
          'apps' when errorAlListar != null => throw errorAlListar!,
          'apps' => [
            {'paquete': _citas, 'nombre': 'Citas', 'icono': Uint8List(0)},
            // Fuera del catálogo: vale la categoría que declara en Android.
            {'paquete': _notas, 'nombre': 'Notas', 'icono': Uint8List(0), 'categoriaAndroid': 7},
            {'paquete': _whatsapp, 'nombre': 'WhatsApp', 'icono': Uint8List(0)},
            {'paquete': _yape, 'nombre': 'Yape', 'icono': Uint8List(0)},
            if (otraApp) {'paquete': 'org.ejemplo.zeta', 'nombre': 'Zeta', 'icono': Uint8List(0)},
          ],
          'evaluar' => {
            'nivel': nivelPorPaquete[(llamada.arguments as Map)['paquete']] ?? nivel,
            'puntaje': 3.25,
            'modeloVersion': version,
            'categoria': 'billetera',
            'actividad': 'quieto',
            'latitud': latitud,
            'longitud': longitud,
            'latenciaMs': 4,
            'falla': falla,
          },
          'abrir' => true,
          _ => null,
        };
      },
    );
  });

  tearDown(() => base.close());

  /// Un día anterior con 10 evaluaciones y sin PIN: la protección ya actúa.
  Future<void> activarProteccion() => base.escribirAjuste(
    Proteccion.claveDias,
    jsonEncode({
      fechaLima(DateTime.now().subtract(const Duration(days: 2))): {'n': 10, 'pin': 0},
    }),
  );

  /// Lo que deja la sincronización: el catálogo descargado y las críticas
  /// marcadas solo en el celular. Con [activa], la protección ya actúa.
  Future<void> guardarCriticas({List<String> locales = const [], bool activa = true}) async {
    if (activa) await activarProteccion();
    await base.escribirAjuste(
      Sincronizador.claveCatalogo,
      const Catalogo(
        apps: {
          _yape: AppCatalogo(categoria: 'billetera', esCritica: true),
          _whatsapp: AppCatalogo(categoria: 'mensajeria', esCritica: false),
        },
        criticasPropias: {_whatsapp},
      ).aJson(),
    );
    await base.escribirAjuste(Sincronizador.claveCriticasLocales, jsonEncode(locales));
  }

  /// Lo que deja `ModeloDueno.alDia` en la base.
  Future<FichaModelo> guardarModelo({String version = 'v1', double medio = 1}) async {
    final ficha = FichaModelo(
      participanteId: 'p1',
      version: version,
      grupo: 'LT',
      umbralMedio: medio,
      umbralAlto: 2,
      rutaOnnx: 'p1/$version.onnx',
      sha256: 'a' * 64,
      rutaPerfil: 'p1/$version.perfil.json',
      sha256Perfil: 'b' * 64,
    );
    await base.escribirAjuste(ModeloDueno.claveOnnx, base64Encode([1, 2]));
    await base.escribirAjuste(ModeloDueno.clavePerfil, base64Encode([3]));
    await base.escribirAjuste(ModeloDueno.claveFicha, ficha.aJson());
    return ficha;
  }

  group('favoritos', () {
    late Launcher launcher;
    late List<AppDelLauncher> apps;

    setUp(() async {
      launcher = Launcher(base: base);
      apps = await launcher.apps();
    });

    test('se agregan al final, se quitan y se conservan', () async {
      expect(await launcher.favoritos(), isEmpty);
      expect(await launcher.alternarFavorito(_yape, apps), isTrue);
      expect(await launcher.alternarFavorito(_citas, apps), isTrue);
      expect(await Launcher(base: base).favoritos(), [_yape, _citas]);
      expect(await launcher.alternarFavorito(_yape, apps), isTrue);
      expect(await launcher.favoritos(), [_citas]);
    });

    test('hasta cuatro; quitar siempre se puede', () async {
      otraApp = true;
      apps = await launcher.apps();
      for (final p in [_citas, _whatsapp, _yape, _notas]) {
        await launcher.alternarFavorito(p, apps);
      }
      expect(await launcher.alternarFavorito('org.ejemplo.zeta', apps), isFalse);
      expect(await launcher.favoritos(), [_citas, _whatsapp, _yape, _notas]);
      expect(await launcher.alternarFavorito(_whatsapp, apps), isTrue);
      expect(await launcher.favoritos(), hasLength(3));
    });

    test('una desinstalada no ocupa lugar', () async {
      await base.escribirAjuste(
        Launcher.claveFavoritos,
        jsonEncode(['no.esta', _citas, _whatsapp, _yape]),
      );
      expect(await launcher.alternarFavorito(_notas, apps), isTrue);
      expect(await launcher.favoritos(), [_citas, _whatsapp, _yape, _notas]);
    });

    test('repetidos y de más no se dibujan', () async {
      await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_yape, _yape, 'a', 'b', 'c', 'd']));
      expect(await launcher.favoritos(), [_yape, 'a', 'b', 'c']);
    });

    test('dos cambios a la vez no se pisan', () async {
      await Future.wait([
        launcher.alternarFavorito(_notas, apps),
        launcher.alternarFavorito(_citas, apps),
      ]);
      expect((await launcher.favoritos()).toSet(), {_notas, _citas});
    });

    test('una lista ilegible vale como ninguna y se puede reemplazar', () async {
      for (final roto in ['no es json', '{}', '[1]', 'null']) {
        await base.escribirAjuste(Launcher.claveFavoritos, roto);
        expect(await launcher.favoritos(), isEmpty, reason: roto);
      }
      await launcher.alternarFavorito(_notas, apps);
      expect(await launcher.favoritos(), [_notas]);
    });

    test('no salen del celular y se van al retirarse', () async {
      await launcher.alternarFavorito(_notas, apps);
      expect(await base.select(base.outbox).get(), isEmpty);
      await base.vaciar();
      expect(await launcher.favoritos(), isEmpty);
    });
  });

  group('modo de la protección', () {
    late Launcher launcher;
    late AppDelLauncher yape;

    Future<void> preparar({bool activa = false}) async {
      await guardarCriticas(activa: activa);
      await guardarModelo();
      version = 'v1';
      launcher = Launcher(base: base);
      yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);
    }

    Iterable<String> abiertas() => llamadas
        .where((l) => l.method == 'abrir')
        .map((l) => (l.arguments as Map)['paquete'] as String);
    Iterable<MethodCall> evaluadas() => llamadas.where((l) => l.method == 'evaluar');
    Future<List<Map<String, Object?>>> datos() async => [
      for (final f in await base.select(base.outbox).get())
        (jsonDecode(f.sobre) as Map<String, Object?>)['data']! as Map<String, Object?>,
    ];
    Future<Object?> contado() async {
      final texto = await base.leerAjuste(Proteccion.claveDias);
      return texto == null ? null : (jsonDecode(texto) as Map)[fechaLima(DateTime.now())];
    }

    for (final n in ['pin', 'oculta']) {
      test('en sombra evalúa y registra «$n», pero abre', () async {
        await preparar();
        nivel = n;

        final apertura = await launcher.abrir(yape);

        expect(apertura.nivel, NivelProteccion.normal);
        expect(abiertas(), [_yape]);
        final d = (await datos()).single;
        expect((d['modo'], d['nivel'], d['accion']), ('sombra', n == 'pin' ? 'medio' : 'alto', 'permitio'));
        expect(await contado(), {'n': 1, 'pin': 1});
      });

      test('pausada evalúa, registra y cuenta «$n», pero abre', () async {
        await preparar(activa: true);
        await launcher.proteccion.pausar(TipoPausa.pausado);
        nivel = n;

        expect((await launcher.abrir(yape)).nivel, NivelProteccion.normal);

        expect(abiertas(), [_yape]);
        expect(((await datos()).single['modo'], (await datos()).single['accion']), ('pausado', 'permitio'));
        expect(await contado(), {'n': 1, 'pin': 1});
      });
    }

    test('activa pide el PIN y lo cuenta; una normal cuenta sin PIN', () async {
      await preparar(activa: true);
      nivel = 'pin';
      expect((await launcher.abrir(yape)).nivel, NivelProteccion.pin);
      nivel = 'normal';
      await launcher.abrir(yape);

      expect((await datos()).map((d) => d['modo']), ['activo', 'activo']);
      expect(await contado(), {'n': 2, 'pin': 1});
    });

    test('prestado abre sin evaluar, registrar ni contar, también con nivel forzado', () async {
      await preparar(activa: true);
      await launcher.proteccion.pausar(TipoPausa.prestado);
      nivel = 'oculta';
      llamadas.clear();

      final apertura = await launcher.abrir(yape);
      await launcher.forzarNivel(NivelProteccion.oculta);
      await launcher.abrir(yape);

      expect((apertura.nivel, apertura.eventoRiesgoId), (NivelProteccion.normal, null));
      expect(abiertas(), [_yape, _yape]);
      expect(evaluadas(), isEmpty);
      expect(await launcher.ocultas([yape]), isEmpty);
      expect(await datos(), isEmpty);
      expect(await contado(), isNull);
    });

    test('solo activa esconde las críticas; en sombra ni las evalúa', () async {
      await preparar();
      nivel = 'oculta';
      expect(await launcher.ocultas([yape]), isEmpty);
      expect(evaluadas(), isEmpty);

      await activarProteccion();
      expect(await launcher.ocultas([yape]), {_yape});
      await launcher.proteccion.pausar(TipoPausa.pausado);
      expect(await launcher.ocultas([yape]), isEmpty);
    });

    test('el nivel forzado actúa también en sombra, y no cuenta ni se envía', () async {
      await preparar();
      await launcher.forzarNivel(NivelProteccion.oculta);

      expect((await launcher.abrir(yape)).nivel, NivelProteccion.oculta);
      expect(await launcher.ocultas([yape]), {_yape});
      expect(await datos(), isEmpty);
      expect(await contado(), isNull);
    });

    test('una falla del modelo en sombra no pide el PIN ni cuenta', () async {
      await preparar();
      errorAlCargar = PlatformException(code: 'modelo');

      final apertura = await launcher.abrir(yape);

      expect((apertura.nivel, apertura.falla), (NivelProteccion.normal, false));
      expect(abiertas(), [_yape]);
      expect(await contado(), isNull);
    });

    test('sin modelo del dueño no cuenta: el día 1 empieza con él', () async {
      await preparar();
      version = null;

      await launcher.abrir(yape);

      expect(await contado(), isNull);
      expect((await launcher.proteccion.ahora()).dia, 1);
    });

    test('lo de un simulacro no cuenta: es de otra persona', () async {
      await preparar();
      await base.escribirAjuste(
        Simulacros.clave,
        jsonEncode([
          PeriodoSimulacro(
            id: 's1',
            escenario: Escenario.b,
            inicio: DateTime.now().subtract(const Duration(minutes: 5)),
          ).aJson(),
        ]),
      );

      await launcher.abrir(yape);

      expect(await datos(), hasLength(1));
      expect(await contado(), isNull);
    });

    test('«no fui yo» la descuenta; «fui yo» no', () async {
      await preparar(activa: true);
      nivel = 'pin';
      final a = await launcher.abrir(yape);
      final b = await launcher.abrir(yape);
      expect(await contado(), {'n': 2, 'pin': 2});

      await launcher.confirmar(a, fuiYo: true);
      expect(await contado(), {'n': 2, 'pin': 2});
      await launcher.confirmar(b, fuiYo: false);
      expect(await contado(), {'n': 1, 'pin': 1});
    });

    test('«no fui yo» en un simulacro no toca la cuenta', () async {
      await preparar(activa: true);
      nivel = 'pin';
      await launcher.abrir(yape);
      final antes = await base.leerAjuste(Proteccion.claveDias);
      await base.escribirAjuste(
        Simulacros.clave,
        jsonEncode([
          PeriodoSimulacro(
            id: 's1',
            escenario: Escenario.b,
            inicio: DateTime.now().subtract(const Duration(minutes: 5)),
          ).aJson(),
        ]),
      );

      final apertura = await launcher.abrir(yape);
      expect(apertura.eventoRiesgoId, isNotNull);
      await launcher.confirmar(apertura, fuiYo: false);

      expect(await base.leerAjuste(Proteccion.claveDias), antes);
    });

    test('el nivel forzado no vale para una no crítica: se abre', () async {
      await preparar(activa: true);
      await launcher.forzarNivel(NivelProteccion.pin);
      final notas = (await launcher.apps()).firstWhere((a) => a.paquete == _notas);

      expect((await launcher.abrir(notas)).nivel, NivelProteccion.normal);
      expect(abiertas(), [_notas]);
    });

    test('con el disco lleno el día que se activa, las apps se abren igual', () async {
      await preparar(activa: true);
      final notas = (await launcher.apps()).firstWhere((a) => a.paquete == _notas);
      // El modelo ya está cargado; sin cargarlo se pediría el PIN (falla segura).
      await launcher.abrir(yape);
      llamadas.clear();
      await base.borrarAjuste(Proteccion.claveActivada);
      await base.customStatement('PRAGMA query_only = ON');

      await launcher.abrir(notas);
      await launcher.abrir(yape);

      expect(abiertas(), [_notas, _yape]);
    });

    test('prestado con el disco lleno tampoco evalúa', () async {
      await preparar(activa: true);
      await launcher.proteccion.pausar(TipoPausa.prestado);
      await base.customStatement('PRAGMA query_only = ON');
      await Future<void>.delayed(const Duration(milliseconds: 5));

      await launcher.abrir(yape);

      expect(abiertas(), [_yape]);
      expect(evaluadas(), isEmpty);
    });

    test('un historial ilegible protege, abre y envía igual', () async {
      await preparar();
      await base.escribirAjuste(Proteccion.claveDias, 'roto');
      nivel = 'pin';

      final apertura = await launcher.abrir(yape);

      expect(apertura.nivel, NivelProteccion.pin);
      expect(apertura.contada, isFalse);
      expect((await datos()).single['modo'], 'activo');
      await launcher.confirmar(apertura, fuiYo: false);
      expect(await datos(), hasLength(2));
    });

    test('al volver al inicio se cierra la pausa vencida; si la captura no arranca, sigue', () async {
      await preparar();
      await base.escribirAjuste(
        Proteccion.clavePausa,
        jsonEncode({
          'tipo': 'prestado',
          'visto': '2026-11-20T15:00:00.000Z',
          'hasta': '2026-11-21T05:00:00.000Z',
          'capturaba': true,
        }),
      );
      errorAlActivar = PlatformException(code: 'x');
      expect(await launcher.apps(), isNotEmpty);
      expect(await base.leerAjuste(Proteccion.clavePausa), isNotNull);

      errorAlActivar = null;
      await launcher.apps();
      expect(captura.last, 'activar');
      expect(await base.leerAjuste(Proteccion.clavePausa), isNull);
    });
  });

  group('modelo del dueño', () {
    late Launcher launcher;
    late AppDelLauncher yape;
    late AppDelLauncher notas;

    setUp(() async {
      await guardarCriticas();
      launcher = Launcher(base: base);
      final apps = await launcher.apps();
      yape = apps.firstWhere((a) => a.paquete == _yape);
      notas = apps.firstWhere((a) => a.paquete == _notas);
    });

    Iterable<MethodCall> cargas() => llamadas.where((l) => l.method == 'cargarModelo');
    Map<Object?, Object?> ultima(String metodo) =>
        llamadas.lastWhere((l) => l.method == metodo).arguments as Map<Object?, Object?>;

    test('sin uno guardado evalúa sin modeloId y no carga nada', () async {
      await launcher.abrir(yape);

      expect(cargas(), isEmpty);
      expect(ultima('evaluar').containsKey('modeloId'), isFalse);
    });

    test('lo carga una vez y evalúa con su id', () async {
      final ficha = await guardarModelo();

      await launcher.abrir(yape);
      await launcher.abrir(yape);

      expect(cargas(), hasLength(1));
      expect(ultima('cargarModelo'), {
        'id': ficha.id,
        'version': 'v1',
        'grupo': 'LT',
        'umbralMedio': 1.0,
        'umbralAlto': 2.0,
        'onnx': [1, 2],
        'sha256': 'a' * 64,
        'perfil': [3],
        'sha256Perfil': 'b' * 64,
      });
      expect(ultima('evaluar')['modeloId'], ficha.id);
    });

    test('una no crítica se abre sin tocar el modelo', () async {
      await guardarModelo();
      errorAlCargar = PlatformException(code: 'modelo');

      final apertura = await launcher.abrir(notas);

      expect(apertura.nivel, NivelProteccion.normal);
      expect(cargas(), isEmpty);
      expect(ultima('evaluar').containsKey('modeloId'), isFalse);
    });

    test('una recalibración con el launcher abierto se usa en la siguiente apertura', () async {
      await guardarModelo();
      await launcher.abrir(yape);
      final nueva = await guardarModelo(medio: 1.5);

      await launcher.abrir(yape);

      expect(cargas(), hasLength(2));
      expect(ultima('evaluar')['modeloId'], nueva.id);
    });

    test('si el dueño se queda sin modelo, se quita de Android', () async {
      await guardarModelo();
      await launcher.abrir(yape);
      await base.vaciar();

      await launcher.abrir(yape);

      expect(cargas().last.arguments, isNull);
      expect(ultima('evaluar').containsKey('modeloId'), isFalse);
    });

    test('si vuelve el mismo modelo después de quitarlo, se carga otra vez', () async {
      final ficha = await guardarModelo();
      await launcher.abrir(yape);
      await base.vaciar();
      await launcher.abrir(yape);
      await guardarModelo();

      await launcher.abrir(yape);

      expect(cargas().map((l) => (l.arguments as Map?)?['id']), [ficha.id, null, ficha.id]);
    });

    test('si no carga pide el PIN, no abre ni envía, y no insiste en cada toque', () async {
      await guardarModelo();
      errorAlCargar = PlatformException(code: 'modelo');

      for (var i = 0; i < 2; i++) {
        final apertura = await launcher.abrir(yape);
        expect((apertura.nivel, apertura.falla, apertura.eventoRiesgoId), (NivelProteccion.pin, true, null));
      }

      expect(cargas(), hasLength(1));
      expect(llamadas.map((l) => l.method), isNot(contains('abrir')));
      expect(await base.select(base.outbox).get(), isEmpty);

      // Al volver al inicio lo intenta otra vez.
      errorAlCargar = null;
      await launcher.apps();
      expect((await launcher.abrir(yape)).nivel, NivelProteccion.normal);
      expect(cargas(), hasLength(2));
    });

    test('una ficha ilegible o un modelo a medias piden el PIN', () async {
      await base.escribirAjuste(ModeloDueno.claveFicha, 'no es json');
      expect((await launcher.abrir(yape)).falla, isTrue);

      await guardarModelo();
      await base.borrarAjuste(ModeloDueno.claveOnnx);
      await launcher.apps();
      expect((await launcher.abrir(yape)).falla, isTrue);
      expect(cargas(), isEmpty);
    });

    test('si el motor falla al evaluar, pide el PIN y vuelve a cargar desde el inicio', () async {
      await guardarModelo();
      falla = true;
      nivel = 'pin';
      expect((await launcher.abrir(yape)).falla, isTrue);
      falla = false;
      nivel = 'normal';

      await launcher.apps();
      await launcher.abrir(yape);

      expect(cargas(), hasLength(2));
    });

    test('si el canal falla con modelo, pide el PIN; sin modelo, el error sube como antes', () async {
      errorAlEvaluar = PlatformException(code: 'x');
      await expectLater(launcher.abrir(yape), throwsA(isA<PlatformException>()));

      await guardarModelo();
      expect((await launcher.abrir(yape)).falla, isTrue);
    });

    test('una falla no esconde las críticas', () async {
      await guardarModelo();
      errorAlCargar = PlatformException(code: 'modelo');

      expect(await launcher.ocultas(await launcher.apps()), isEmpty);
      expect(cargas(), hasLength(1), reason: 'una sola carga para todas');
    });

    test('dos aperturas a la vez cargan una sola vez', () async {
      await guardarModelo();
      final puerta = Completer<void>();
      alCargar = () => puerta.future;

      final abiertas = Future.wait([launcher.abrir(yape), launcher.abrir(yape)]);
      // Las dos llegan a la carga antes de que la primera responda.
      await Future<void>.delayed(const Duration(milliseconds: 50));
      expect(cargas(), hasLength(1));
      puerta.complete();
      await abiertas;

      expect(cargas(), hasLength(1));
    });

    test('v1 carga, v2 no, y vuelve v1: se carga otra vez', () async {
      final v1 = await guardarModelo();
      await launcher.abrir(yape);
      await guardarModelo(version: 'v2');
      errorAlCargar = PlatformException(code: 'modelo');
      expect((await launcher.abrir(yape)).falla, isTrue);
      errorAlCargar = null;
      await guardarModelo();

      expect((await launcher.abrir(yape)).falla, isFalse);

      // Android se quedó sin ninguno al fallar v2.
      expect(cargas(), hasLength(3));
      expect((cargas().last.arguments as Map)['id'], v1.id);
    });

    test('si el modelo cambia mientras se lee, no se carga uno con el id de otro', () async {
      await guardarModelo();
      final cambiante = Launcher(base: base, modelo: _ModeloQueCambia(base, () => guardarModelo(version: 'v2')));
      final yape2 = (await cambiante.apps()).firstWhere((a) => a.paquete == _yape);

      expect((await cambiante.abrir(yape2)).falla, isTrue);
      expect(cargas(), isEmpty);

      expect((await cambiante.abrir(yape2)).falla, isFalse);
      expect((cargas().single.arguments as Map)['version'], 'v2');
    });

    test('si no se puede avisar que ya no hay modelo, la app se abre igual', () async {
      await guardarModelo();
      await launcher.abrir(yape);
      await base.vaciar();
      errorAlCargar = PlatformException(code: 'modelo');

      expect((await launcher.abrir(yape)).nivel, NivelProteccion.normal);
    });

    test('el nivel forzado de pruebas no carga el modelo', () async {
      await guardarModelo();
      await launcher.forzarNivel(NivelProteccion.pin);

      expect((await launcher.abrir(yape)).nivel, NivelProteccion.pin);
      expect(cargas(), isEmpty);
    });
  });

  group('Launcher', () {
    test('por nombre, con las críticas (del catálogo, propias y marcadas aquí) mezcladas', () async {
      await guardarCriticas(locales: [_citas]);

      final apps = await Launcher(base: base).apps();

      // El orden no delata cuáles son: es el de Android, por nombre.
      expect(apps.map((a) => a.paquete), [_citas, _notas, _whatsapp, _yape]);
      expect(apps.map((a) => a.critica), [true, false, true, true]);
    });

    test('sin catálogo guardado (nunca sincronizó) muestra todo, sin críticas', () async {
      final apps = await Launcher(base: base).apps();

      expect(apps.map((a) => a.paquete), [_citas, _notas, _whatsapp, _yape]);
      expect(apps.any((a) => a.critica), isFalse);
    });

    test('pregunta a la política antes de abrir, con si es crítica', () async {
      await guardarCriticas();
      final launcher = Launcher(base: base);
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);

      expect((await launcher.abrir(yape)).nivel, NivelProteccion.normal);

      final pedidos = llamadas.where((l) => l.method != 'apps').toList();
      expect(pedidos.map((l) => l.method), ['evaluar', 'abrir']);
      // El motor necesita también las categorías de las apps anteriores de la sesión.
      expect(pedidos.first.arguments, {
        'paquete': _yape,
        'critica': true,
        'categorias': {
          _citas: 'otro',
          _notas: 'productividad',
          _whatsapp: 'mensajeria',
          _yape: 'billetera',
        },
        'criticas': unorderedEquals([_whatsapp, _yape]),
      });
    });

    test('manda también las apps del catálogo que no están en el cajón', () async {
      // Una app anterior de la sesión puede no tener ícono: la captura la
      // resolvería con el catálogo, y el launcher tiene que hacer lo mismo.
      await base.escribirAjuste(
        Sincronizador.claveCatalogo,
        const Catalogo(
          apps: {
            _yape: AppCatalogo(categoria: 'billetera', esCritica: true),
            'pe.banco.sinicono': AppCatalogo(categoria: 'banca', esCritica: true),
            'pe.juego.sinicono': AppCatalogo(categoria: 'entretenimiento', esCritica: false),
          },
          criticasPropias: {'org.propia.sinicono'},
        ).aJson(),
      );
      final launcher = Launcher(base: base);
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);

      await launcher.evaluar(yape);

      final args = llamadas.firstWhere((l) => l.method == 'evaluar').arguments as Map;
      expect((args['categorias'] as Map)['pe.banco.sinicono'], 'banca');
      expect((args['categorias'] as Map)['pe.juego.sinicono'], 'entretenimiento');
      expect(args['criticas'], unorderedEquals([_yape, 'pe.banco.sinicono', 'org.propia.sinicono']));
    });

    test('una app que no es crítica se pregunta como no crítica', () async {
      await guardarCriticas();
      final launcher = Launcher(base: base);
      final notas = (await launcher.apps()).firstWhere((a) => a.paquete == _notas);

      await launcher.abrir(notas);

      final pedido = llamadas.firstWhere((l) => l.method == 'evaluar');
      expect((pedido.arguments as Map)['paquete'], _notas);
      expect((pedido.arguments as Map)['critica'], isFalse);
    });

    test('el nivel forzado vale solo para las críticas', () async {
      await guardarCriticas();
      final launcher = Launcher(base: base);
      final apps = await launcher.apps();
      AppDelLauncher app(String p) => apps.firstWhere((a) => a.paquete == p);

      await launcher.forzarNivel(NivelProteccion.oculta);
      expect(await launcher.evaluar(app(_yape)), NivelProteccion.oculta);
      expect(await launcher.evaluar(app(_notas)), NivelProteccion.normal);
      expect(await launcher.ocultas(apps), {_yape, _whatsapp});

      await launcher.forzarNivel(null);
      expect(await launcher.nivelForzado(), isNull);
      expect(await launcher.ocultas(apps), isEmpty);
    });

    test('si una crítica sale en nivel alto se esconden todas las críticas', () async {
      // Pasó el 01/12: Gmail salió alta y Yape y BCP quedaron a la vista.
      await guardarCriticas();
      final launcher = Launcher(base: base);
      final apps = await launcher.apps();

      // La primera crítica en orden (WhatsApp) y la última (Yape), cada una sola.
      nivelPorPaquete = {_whatsapp: 'oculta'};
      expect(await launcher.ocultas(apps), {_yape, _whatsapp});
      nivelPorPaquete = {_yape: 'oculta'};
      expect(await launcher.ocultas(apps), {_yape, _whatsapp});

      // Un PIN no esconde nada, y una no crítica nunca entra.
      nivelPorPaquete = {_yape: 'pin', _notas: 'oculta'};
      expect(await launcher.ocultas(apps), isEmpty);
      nivelPorPaquete = {_whatsapp: 'oculta'};
      await launcher.proteccion.pausar(TipoPausa.pausado);
      expect(await launcher.ocultas(apps), isEmpty);
    });

    test('no abre la app si la política la protege', () async {
      await activarProteccion();
      nivel = 'pin';
      final launcher = Launcher(base: base);
      final notas = (await launcher.apps()).firstWhere((a) => a.paquete == _notas);

      expect((await launcher.abrir(notas)).nivel, NivelProteccion.pin);
      expect(llamadas.map((l) => l.method), isNot(contains('abrir')));
    });
  });

  group('Launcher y riesgo.evaluado', () {
    Future<List<Map<String, Object?>>> enviados() async => [
      for (final f in await base.select(base.outbox).get()) jsonDecode(f.sobre) as Map<String, Object?>,
    ];

    test('sin modelo del dueño (sin versión) no envía nada', () async {
      await guardarCriticas();
      final launcher = Launcher(base: base);
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);

      final apertura = await launcher.abrir(yape);

      expect(apertura.eventoRiesgoId, isNull);
      expect(await enviados(), isEmpty);
    });

    test('con modelo del dueño, cada apertura crítica deja un riesgo.evaluado', () async {
      await guardarCriticas();
      version = 'P04-v1';
      nivel = 'pin';
      final launcher = Launcher(base: base);
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);

      final antes = DateTime.now();
      final apertura = await launcher.abrir(yape);
      final despues = DateTime.now();

      final [evento] = await enviados();
      expect(evento['type'], 'pe.uni.contextapp.riesgo.evaluado.v1');
      expect(evento['origen'], 'prueba');
      final data = evento['data']! as Map<String, Object?>;
      expect(data['eventoRiesgoId'], apertura.eventoRiesgoId);
      // Desde aquí se cuentan los segundos hasta responder.
      expect(apertura.evaluadaEn!.isBefore(antes), isFalse);
      expect(apertura.evaluadaEn!.isAfter(despues), isFalse);
      expect(data['modeloVersion'], 'P04-v1');
      expect(data['nivel'], 'medio');
      expect(data['accion'], 'pidio_pin');
      expect(data['modo'], 'activo');
      expect(data['puntaje'], 3.25);
      expect(data['categoria'], 'billetera');
      expect(data['actividad'], 'quieto');
      expect(data['latenciaMs'], 4);
      expect(data.containsKey('latitud'), isFalse);
    });

    test('lo que mide Kotlin llega al evento tal cual, ubicación incluida', () async {
      await guardarCriticas();
      version = 'P04-v1';
      latitud = -12.0464;
      longitud = -77.0428;
      final launcher = Launcher(base: base);
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);

      await launcher.abrir(yape);

      final data = (await enviados()).single['data']! as Map<String, Object?>;
      expect((data['latitud'], data['longitud']), (-12.0464, -77.0428));
    });

    test('desdeMapa lee cada campo, y los que faltan toman su valor por defecto', () {
      final e = EvaluacionLauncher.desdeMapa({
        'nivel': 'oculta',
        'puntaje': 3,
        'modeloVersion': 'v9',
        'categoria': 'banca',
        'actividad': 'en_vehiculo',
        'latitud': -12.5,
        'longitud': -76.5,
        'latenciaMs': 17,
      });
      expect(
        (e.nivel, e.puntaje, e.modeloVersion, e.categoria, e.actividad, e.latitud, e.longitud, e.latenciaMs),
        (NivelProteccion.oculta, 3.0, 'v9', 'banca', 'en_vehiculo', -12.5, -76.5, 17),
      );
      final minima = EvaluacionLauncher.desdeMapa({'nivel': 'normal'});
      expect(
        (minima.puntaje, minima.modeloVersion, minima.categoria, minima.actividad, minima.latitud, minima.latenciaMs),
        (null, null, 'otro', 'desconocida', null, 0),
      );
    });

    test('si guardar el evento falla, la app se abre igual y no queda nada que confirmar', () async {
      await guardarCriticas();
      version = 'P04-v1';
      final launcher = Launcher(base: base, registro: _RegistroQueFalla(base));
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);

      final apertura = await launcher.abrir(yape);

      expect(apertura.eventoRiesgoId, isNull);
      expect(llamadas.where((l) => l.method == 'abrir'), hasLength(1));
    });

    test('si guardar falla, lo que se imprime no lleva el sobre (ni las coordenadas)', () async {
      await guardarCriticas();
      version = 'P04-v1';
      latitud = -12.0464;
      longitud = -77.0428;
      final impresos = <String>[];
      final original = debugPrint;
      debugPrint = (mensaje, {wrapWidth}) => impresos.add(mensaje ?? '');
      addTearDown(() => debugPrint = original);
      // Un registro real con el mismo uuid siempre: el segundo choca en el outbox (UNIQUE).
      final launcher = Launcher(base: base, registro: RegistroRiesgo(base: base, uuid: _UuidFijo()));
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);

      await launcher.abrir(yape);
      final segunda = await launcher.abrir(yape);

      expect(segunda.eventoRiesgoId, isNull);
      expect(impresos, isNotEmpty);
      expect(impresos.join('\n'), isNot(contains('latitud')));
      expect(impresos.join('\n'), isNot(contains('-12.0464')));
    });

    test('si guardar la respuesta falla, confirmar no lanza', () async {
      final launcher = Launcher(base: base, registro: _RegistroQueFalla(base));

      await launcher.confirmar(const Apertura(NivelProteccion.pin, eventoRiesgoId: 'id-1'), fuiYo: true);
    });

    test('los segundos hasta responder se cuentan desde la evaluación', () async {
      final launcher = Launcher(base: base);
      final apertura = Apertura(
        NivelProteccion.pin,
        eventoRiesgoId: 'id-1',
        evaluadaEn: DateTime.now().subtract(const Duration(seconds: 10)),
      );

      await launcher.confirmar(apertura, fuiYo: true);

      final data = (await enviados()).single['data']! as Map<String, Object?>;
      expect(data['segundosHastaResponder'], inInclusiveRange(10, 12));
    });

    test('no envía al decidir qué ocultar, con nivel forzado ni para una no crítica', () async {
      await guardarCriticas();
      version = 'P04-v1';
      final launcher = Launcher(base: base);
      final apps = await launcher.apps();
      AppDelLauncher app(String p) => apps.firstWhere((a) => a.paquete == p);

      await launcher.ocultas(apps);
      await launcher.abrir(app(_notas));
      expect(await enviados(), isEmpty);

      await launcher.forzarNivel(NivelProteccion.pin);
      final apertura = await launcher.abrir(app(_yape));
      expect(apertura.nivel, NivelProteccion.pin);
      expect(apertura.eventoRiesgoId, isNull);
      expect(await enviados(), isEmpty);
    });

    test('confirmar deja un riesgo.confirmado que cita al evaluado; sin evaluado, nada', () async {
      await guardarCriticas();
      version = 'P04-v1';
      nivel = 'pin';
      final launcher = Launcher(base: base);
      final yape = (await launcher.apps()).firstWhere((a) => a.paquete == _yape);
      final apertura = await launcher.abrir(yape);

      await launcher.confirmar(apertura, fuiYo: true);
      await launcher.confirmar(const Apertura(NivelProteccion.pin), fuiYo: true);

      final eventos = await enviados();
      expect(eventos.map((e) => e['type']), [
        'pe.uni.contextapp.riesgo.evaluado.v1',
        'pe.uni.contextapp.riesgo.confirmado.v1',
      ]);
      final data = eventos.last['data']! as Map<String, Object?>;
      expect(data['eventoRiesgoId'], apertura.eventoRiesgoId);
      expect(data['fuiYo'], isTrue);
      expect(data['segundosHastaResponder'], greaterThanOrEqualTo(0));
      expect(eventos.last['correlationid'], apertura.eventoRiesgoId);
    });
  });

  group('LauncherPantalla', () {
    late PinLauncher pin;

    Future<void> abrirCajon(WidgetTester tester) async {
      await tester.tap(find.byKey(const Key('abrir_cajon')));
      await tester.pumpAndSettle();
    }

    /// Con [cajon], con todas las apps a la vista; sin él, el inicio.
    Future<void> mostrar(WidgetTester tester, {bool conPin = true, bool cajon = true}) async {
      pin = PinLauncher(base: base, iteraciones: 10);
      if (conPin) await tester.runAsync(() => pin.definir('1234'));
      await tester.pumpWidget(
        MaterialApp(home: LauncherPantalla(launcher: Launcher(base: base), pin: pin)),
      );
      await tester.pumpAndSettle();
      if (cajon && conPin) await abrirCajon(tester);
    }

    Future<void> escribirPin(WidgetTester tester, String valor) async {
      await tester.enterText(find.byKey(const Key('pin_campo')), valor);
      await tester.tap(find.byKey(const Key('pin_aceptar')));
      await tester.pumpAndSettle();
    }

    List<Object?> abiertas() => [
      for (final l in llamadas.where((l) => l.method == 'abrir')) (l.arguments as Map)['paquete'],
    ];

    /// Abre Ajustes con el PIN correcto.
    Future<void> ajustes(WidgetTester tester) async {
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
    }

    /// Una opción de Ajustes, que ya pidió el PIN.
    Future<void> ajuste(WidgetTester tester, String valor) async {
      await ajustes(tester);
      await tester.tap(find.byKey(Key('ajuste_$valor')));
      await tester.pumpAndSettle();
    }

    Future<void> desbloquear(WidgetTester tester) => ajuste(tester, 'desbloquear');

    String estadoEnAjustes(WidgetTester tester) =>
        tester.widget<Text>(find.byKey(const Key('estado_proteccion'))).data!;

    testWidgets('sin PIN, lo pide crear antes de usar el launcher y no deja saltarlo', (tester) async {
      await mostrar(tester, conPin: false);

      expect(find.text(tituloPrimerPin), findsOneWidget);
      expect(find.textContaining('no se envía a ningún servidor'), findsOneWidget);
      expect(find.text('Cancelar'), findsNothing);
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(find.text(tituloPrimerPin), findsOneWidget);

      await tester.enterText(find.byKey(const Key('pin_nuevo')), '2580');
      await tester.enterText(find.byKey(const Key('pin_repetir')), '2581');
      await tester.tap(find.byKey(const Key('pin_guardar')));
      await tester.pumpAndSettle();
      expect(find.text('Los dos PIN no coinciden.'), findsOneWidget);

      await tester.enterText(find.byKey(const Key('pin_repetir')), '2580');
      await tester.tap(find.byKey(const Key('pin_guardar')));
      await tester.pumpAndSettle();
      expect(find.text(tituloPrimerPin), findsNothing);
      expect(await tester.runAsync(() => pin.verificar('2580')), isA<PinCorrecto>());
    });

    testWidgets('cambiar el PIN es desde Ajustes, con el PIN de antes', (tester) async {
      await mostrar(tester);
      await ajuste(tester, 'cambiar_pin');

      expect(find.text('Elige un PIN nuevo'), findsOneWidget);
      await tester.enterText(find.byKey(const Key('pin_nuevo')), '9753');
      await tester.enterText(find.byKey(const Key('pin_repetir')), '9753');
      await tester.tap(find.byKey(const Key('pin_guardar')));
      await tester.pumpAndSettle();
      expect(await tester.runAsync(() => pin.verificar('9753')), isA<PinCorrecto>());
    });

    testWidgets('nivel medio: pide el PIN con la explicación y abre solo si es correcto', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'pin';
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      expect(find.text('Abrir Yape'), findsOneWidget);
      expect(find.textContaining('no se parecen a tu uso habitual'), findsOneWidget);

      await escribirPin(tester, '0000');
      expect(find.textContaining('PIN incorrecto'), findsOneWidget);
      expect(abiertas(), isEmpty);

      await escribirPin(tester, '1234');
      expect(find.text('Abrir Yape'), findsNothing);
      expect(abiertas(), [_yape]);
    });

    testWidgets('si el modelo falla, el PIN dice que no se pudo comprobar y no acusa a nadie', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await guardarModelo();
      });
      errorAlCargar = PlatformException(code: 'modelo');
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      expect(find.textContaining('No pudimos comprobar'), findsOneWidget);
      expect(find.textContaining('no se parecen a tu uso habitual'), findsNothing);
      expect(abiertas(), isEmpty);

      await escribirPin(tester, '1234');
      expect(find.text('¿Fuiste tú?'), findsNothing);
      expect(abiertas(), [_yape]);
    });

    Future<List<String?>> tiposEnviados(WidgetTester tester) async => [
      for (final f in (await tester.runAsync(() => base.select(base.outbox).get()))!) f.tipo,
    ];

    testWidgets('dos toques rápidos en una crítica registran una evaluación y piden un PIN', (
      tester,
    ) async {
      await tester.runAsync(guardarCriticas);
      version = 'P04-v1';
      nivel = 'pin';
      await mostrar(tester);
      final critica = find.byKey(const Key('app_$_yape'));

      await tester.tap(critica);
      await tester.tap(critica);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('pin_campo'), skipOffstage: false), findsOneWidget);
      expect(await tiposEnviados(tester), ['riesgo.evaluado']);
      expect(abiertas(), isEmpty);

      await tester.tap(find.byKey(const Key('pin_cancelar')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('pin_campo')), findsNothing);

      await tester.tap(critica);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('pin_campo')), findsOneWidget);
      expect(await tiposEnviados(tester), ['riesgo.evaluado', 'riesgo.evaluado']);
      await escribirPin(tester, '1234');
      await tester.tap(find.byKey(const Key('fui_yo')));
      await tester.pumpAndSettle();
      expect(abiertas(), [_yape]);
    });

    testWidgets('con modelo del dueño, después del PIN pregunta «¿Fuiste tú?» y lo envía', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      version = 'P04-v1';
      nivel = 'pin';
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      expect(find.text('¿Fuiste tú?'), findsOneWidget);
      // Todavía no abre: primero la respuesta.
      expect(abiertas(), isEmpty);

      await tester.tap(find.byKey(const Key('fui_yo')));
      await tester.pumpAndSettle();
      expect(abiertas(), [_yape]);
      expect(await tiposEnviados(tester), ['riesgo.evaluado', 'riesgo.confirmado']);
    });

    testWidgets('«No fui yo» también se envía, y la app se abre igual (el PIN fue correcto)', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      version = 'P04-v1';
      nivel = 'pin';
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      await tester.tap(find.byKey(const Key('no_fui_yo')));
      await tester.pumpAndSettle();

      expect(abiertas(), [_yape]);
      final filas = (await tester.runAsync(() => base.select(base.outbox).get()))!;
      final data = (jsonDecode(filas.last.sobre) as Map)['data'] as Map;
      expect(data['fuiYo'], isFalse);
    });

    testWidgets('cerrar «¿Fuiste tú?» sin responder abre la app y no envía respuesta', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      version = 'P04-v1';
      nivel = 'pin';
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      expect(find.text('¿Fuiste tú?'), findsOneWidget);
      await tester.tapAt(const Offset(5, 5)); // fuera del diálogo
      await tester.pumpAndSettle();

      expect(find.text('¿Fuiste tú?'), findsNothing);
      expect(abiertas(), [_yape]);
      expect(await tiposEnviados(tester), ['riesgo.evaluado']);
    });

    testWidgets('si guardar «Fui yo» falla, la app se abre igual (el PIN fue correcto)', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      version = 'P04-v1';
      nivel = 'pin';
      pin = PinLauncher(base: base, iteraciones: 10);
      await tester.runAsync(() => pin.definir('1234'));
      await tester.pumpWidget(
        MaterialApp(
          home: LauncherPantalla(
            launcher: Launcher(base: base, registro: _RegistroQueSoloEvalua(base)),
            pin: pin,
          ),
        ),
      );
      await tester.pumpAndSettle();
      await abrirCajon(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      await tester.tap(find.byKey(const Key('fui_yo')));
      await tester.pumpAndSettle();

      expect(abiertas(), [_yape]);
    });

    testWidgets('si al tocar el nivel sube a alto, pide el PIN y abre solo con él', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'pin'; // al cargar: visible
      await mostrar(tester);
      nivel = 'oculta'; // al tocar

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      expect(find.text('Abrir Yape'), findsOneWidget);
      expect(abiertas(), isEmpty);

      await escribirPin(tester, '1234');
      expect(abiertas(), [_yape]);
    });

    testWidgets('sin modelo del dueño no pregunta «¿Fuiste tú?»', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'pin';
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');

      expect(find.text('¿Fuiste tú?'), findsNothing);
      expect(abiertas(), [_yape]);
      expect(await tiposEnviados(tester), isEmpty);
    });

    testWidgets('Cancelar en el PIN no abre la app', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'pin';
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('pin_cancelar')));
      await tester.pumpAndSettle();

      expect(abiertas(), isEmpty);
    });

    testWidgets('nivel alto: oculta las críticas, también del buscador, hasta el PIN', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'oculta';
      await mostrar(tester);

      expect(find.byKey(const Key('app_$_yape')), findsNothing);
      expect(find.byKey(const Key('app_$_notas')), findsOneWidget);
      await tester.enterText(find.byKey(const Key('buscar_app')), 'yap');
      await tester.pump();
      expect(find.text('Ninguna app coincide.'), findsOneWidget);
      await tester.enterText(find.byKey(const Key('buscar_app')), '');
      await tester.pump();

      await desbloquear(tester);

      // Desbloqueadas se ven y se abren sin volver a pedir el PIN.
      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      expect(find.byType(AlertDialog), findsNothing);
      expect(abiertas(), [_yape]);
    });

    testWidgets('al volver al launcher el desbloqueo termina', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      nivel = 'oculta';
      await mostrar(tester);
      await desbloquear(tester);
      expect(find.byKey(const Key('app_$_yape')), findsOneWidget);

      // Salir a otra app y volver, en el orden en que Android los reporta.
      for (final estado in [
        AppLifecycleState.inactive,
        AppLifecycleState.hidden,
        AppLifecycleState.paused,
        AppLifecycleState.hidden,
        AppLifecycleState.inactive,
        AppLifecycleState.resumed,
      ]) {
        tester.binding.handleAppLifecycleStateChanged(estado);
      }
      await tester.pumpAndSettle();
      await abrirCajon(tester);

      expect(find.byKey(const Key('app_$_notas')), findsOneWidget);
      expect(find.byKey(const Key('app_$_yape')), findsNothing);
    });

    testWidgets('forzar el nivel es desde Ajustes y se aplica a las críticas', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      await mostrar(tester);
      expect(find.byKey(const Key('app_$_yape')), findsOneWidget);

      await ajuste(tester, 'forzar');
      await tester.tap(find.byKey(const Key('forzar_oculta')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('app_$_yape')), findsNothing);
      expect(find.byKey(const Key('app_$_notas')), findsOneWidget);
    });

    testWidgets('con el nivel forzado, el PIN de una app no lo dice; Ajustes, sí', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      await mostrar(tester);
      await ajuste(tester, 'forzar');
      await tester.tap(find.byKey(const Key('forzar_pin')));
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      expect(find.text('Abrir Yape'), findsOneWidget);
      expect(find.textContaining('forzado'), findsNothing);
      await tester.tap(find.byKey(const Key('pin_cancelar')));
      await tester.pumpAndSettle();

      await ajustes(tester);
      expect(estadoEnAjustes(tester), contains('manda el nivel forzado para pruebas: pedir el PIN.'));
    });

    for (final (clave, texto) in [
      ('forzar_normal', 'abrir.'),
      ('forzar_pin', 'pedir el PIN.'),
      ('forzar_oculta', 'ocultar.'),
    ]) {
      testWidgets('Ajustes dice el nivel forzado ($clave), y que manda sobre el modo', (tester) async {
        await tester.runAsync(() => guardarCriticas());
        await mostrar(tester);
        await ajuste(tester, 'forzar');
        await tester.tap(find.byKey(Key(clave)));
        await tester.pumpAndSettle();

        await ajustes(tester);
        expect(estadoEnAjustes(tester), endsWith('\nPero manda el nivel forzado para pruebas: $texto'));
      });
    }

    // Lo que sigue a la vista en Ajustes no pide el PIN otra vez: al volver al
    // launcher se cierra, y lo que se eligió antes de salir no se aplica.
    void salirYVolver(WidgetTester tester) {
      for (final e in [AppLifecycleState.inactive, AppLifecycleState.hidden, AppLifecycleState.paused]) {
        tester.binding.handleAppLifecycleStateChanged(e);
      }
      for (final e in [AppLifecycleState.hidden, AppLifecycleState.inactive, AppLifecycleState.resumed]) {
        tester.binding.handleAppLifecycleStateChanged(e);
      }
    }

    testWidgets('Ajustes abierto al salir del launcher se cierra al volver', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'oculta';
      await mostrar(tester);
      await ajustes(tester);
      expect(find.byKey(const Key('ajuste_desbloquear')), findsOneWidget);

      salirYVolver(tester);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('estado_proteccion')), findsNothing);
      expect(find.byKey(const Key('ajuste_desbloquear')), findsNothing);
      await abrirCajon(tester);
      expect(find.byKey(const Key('app_$_yape')), findsNothing);
    });

    testWidgets('forzar el nivel, con el cuadro abierto al salir, no se aplica al volver', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'oculta';
      await mostrar(tester);
      await ajuste(tester, 'forzar');
      expect(find.byKey(const Key('forzar_normal')), findsOneWidget);

      salirYVolver(tester);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('forzar_normal')), findsNothing);
      expect(await tester.runAsync(() => Launcher(base: base).nivelForzado()), isNull);
    });

    for (final valor in ['prestar', 'pausar']) {
      testWidgets('«$valor», con la confirmación abierta al salir, no pausa al volver', (tester) async {
        await tester.runAsync(guardarCriticas);
        await mostrar(tester);
        await ajuste(tester, valor);
        expect(find.byKey(const Key('confirmar_pausa')), findsOneWidget);

        salirYVolver(tester);
        await tester.pumpAndSettle();

        expect(find.byKey(const Key('confirmar_pausa')), findsNothing);
        expect(await tester.runAsync(() async => (await Proteccion(base: base).ahora()).pausa), isNull);
      });

      testWidgets('cerrar la confirmación de «$valor» tocando fuera no pausa', (tester) async {
        await tester.runAsync(guardarCriticas);
        await mostrar(tester);
        await ajuste(tester, valor);
        await tester.tapAt(const Offset(5, 5));
        await tester.pumpAndSettle();

        expect(find.byKey(const Key('confirmar_pausa')), findsNothing);
        expect(await tester.runAsync(() async => (await Proteccion(base: base).ahora()).pausa), isNull);
      });
    }

    testWidgets('prestado y con el estado ilegible, Ajustes ofrece reanudar', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await tester.runAsync(() async {
        await Proteccion(base: base).pausar(TipoPausa.prestado);
        await base.escribirAjuste(Launcher.claveNivelForzado, '{roto');
      });

      await ajustes(tester);
      expect(estadoEnAjustes(tester), 'No se pudo leer el estado de la protección.');
      await tester.tap(find.byKey(const Key('ajuste_reanudar')));
      await tester.pumpAndSettle();

      expect(await tester.runAsync(() async => (await Proteccion(base: base).ahora()).pausa), isNull);
    });

    testWidgets('un PIN sin confirmar se conserva en inactive y se borra al volver', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'oculta';
      await mostrar(tester);
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const Key('pin_campo')), '1234');

      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
      await tester.pumpAndSettle();
      final campo = find.byKey(const Key('pin_campo'));
      expect(tester.widget<TextField>(campo).controller!.text, '1234');
      expect(abiertas(), isEmpty);

      salirYVolver(tester);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('pin_campo')), findsNothing);
      expect(find.byKey(const Key('estado_proteccion')), findsNothing);
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      expect(tester.widget<TextField>(find.byKey(const Key('pin_campo'))).controller!.text, isEmpty);
    });

    testWidgets('el PIN de una app, escrito y sin confirmar, no la abre al volver', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'pin';
      await mostrar(tester);
      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const Key('pin_campo')), '1234');

      salirYVolver(tester);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('pin_campo')), findsNothing);
      expect(abiertas(), isEmpty);
    });

    testWidgets('«¿Fuiste tú?» abierto al salir: al volver se cierra y la app no se abre sola', (tester) async {
      await tester.runAsync(guardarCriticas);
      version = 'P04-v1';
      nivel = 'pin';
      await mostrar(tester);
      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      expect(find.text('¿Fuiste tú?'), findsOneWidget);

      salirYVolver(tester);
      await tester.pumpAndSettle();

      expect(find.text('¿Fuiste tú?'), findsNothing);
      expect(abiertas(), isEmpty);
      expect(await tiposEnviados(tester), ['riesgo.evaluado']);
    });

    testWidgets('sin PIN, salir y volver no deja saltarse el primero', (tester) async {
      await mostrar(tester, conPin: false);
      expect(find.text(tituloPrimerPin), findsOneWidget);

      final nuevo = find.byKey(const Key('pin_nuevo'));
      final repetir = find.byKey(const Key('pin_repetir'));
      await tester.enterText(nuevo, '1234');
      await tester.enterText(repetir, '123');

      salirYVolver(tester);
      await tester.pumpAndSettle();

      expect(find.text(tituloPrimerPin, skipOffstage: false), findsOneWidget);
      expect(tester.widget<TextField>(nuevo).controller!.text, isEmpty);
      expect(tester.widget<TextField>(repetir).controller!.text, isEmpty);
      expect(await tester.runAsync(() => pin.tienePin()), isFalse);
    });

    testWidgets('si se sale mientras Ajustes lee el estado, al volver no se abre', (tester) async {
      await tester.runAsync(guardarCriticas);
      pin = PinLauncher(base: base, iteraciones: 10);
      await tester.runAsync(() => pin.definir('1234'));
      final lento = _LauncherQueSaleAlLeer(base: base);
      await tester.pumpWidget(MaterialApp(home: LauncherPantalla(launcher: lento, pin: pin)));
      await tester.pumpAndSettle();
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      lento.alLeer = () async => salirYVolver(tester);
      await escribirPin(tester, '1234');

      expect(lento.leidas, 1);
      expect(find.byKey(const Key('estado_proteccion')), findsNothing);

      // Sin salir, se abre.
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      expect(find.byKey(const Key('estado_proteccion')), findsOneWidget);
    });

    testWidgets('prestado, Ajustes no dice que manda el nivel forzado, porque no manda', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await tester.runAsync(() async {
        await Proteccion(base: base).pausar(TipoPausa.prestado);
        await Launcher(base: base).forzarNivel(NivelProteccion.pin);
      });

      await ajustes(tester);
      expect(
        estadoEnAjustes(tester),
        'Celular prestado hasta la medianoche: no se calcula ni se anota nada.',
      );
      await tester.tapAt(const Offset(5, 5));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('pin_campo')), findsNothing);
      expect(abiertas(), [_yape]);
    });

    testWidgets('en pausa el nivel forzado sí manda, y Ajustes lo dice', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await tester.runAsync(() async {
        await Proteccion(base: base).pausar(TipoPausa.pausado);
        await Launcher(base: base).forzarNivel(NivelProteccion.pin);
      });

      await ajustes(tester);
      expect(
        estadoEnAjustes(tester),
        'Protección pausada hasta la medianoche.\nPero manda el nivel forzado para pruebas: pedir el PIN.',
      );
    });

    testWidgets('con el estado ilegible ofrece todo; legible y sin pausa, no reanudar', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await ajustes(tester);
      expect(find.byKey(const Key('ajuste_reanudar')), findsNothing);
      expect(find.byKey(const Key('ajuste_prestar')), findsOneWidget);
      expect(find.byKey(const Key('ajuste_pausar')), findsOneWidget);
      await tester.tapAt(const Offset(5, 5));
      await tester.pumpAndSettle();

      await tester.runAsync(() => base.escribirAjuste(Launcher.claveNivelForzado, '{roto'));
      await ajustes(tester);
      for (final valor in ['reanudar', 'prestar', 'pausar']) {
        expect(find.byKey(Key('ajuste_$valor')), findsOneWidget, reason: valor);
      }
    });

    Future<_LauncherQueSale> conLauncherQueSale(WidgetTester tester) async {
      pin = PinLauncher(base: base, iteraciones: 10);
      await tester.runAsync(() => pin.definir('1234'));
      final launcher = _LauncherQueSale(base: base);
      await tester.pumpWidget(MaterialApp(home: LauncherPantalla(launcher: launcher, pin: pin)));
      await tester.pumpAndSettle();
      return launcher;
    }

    for (final desbloqueada in [false, true]) {
      final descripcion = desbloqueada ? 'con las críticas visibles' : 'tras el PIN de la app';
      testWidgets('espera la respuesta de la apertura autorizada $descripcion', (tester) async {
        await tester.runAsync(guardarCriticas);
        nivel = desbloqueada ? 'oculta' : 'pin';
        final launcher = await conLauncherQueSale(tester);
        await abrirCajon(tester);
        if (desbloqueada) await desbloquear(tester);
        final puerta = Completer<void>();
        launcher.alAbrirConPin = () => puerta.future;
        final notas = find.byKey(const Key('app_$_notas'));

        await tester.tap(find.byKey(const Key('app_$_yape')));
        await tester.pumpAndSettle();
        if (!desbloqueada) await escribirPin(tester, '1234');
        expect(abiertas(), [_yape]);

        nivel = 'normal'; // El canal falso usa el mismo nivel para todas las apps.
        await tester.tap(notas);
        await tester.pumpAndSettle();
        expect(abiertas(), [_yape]);

        puerta.complete();
        await tester.pumpAndSettle();
        await tester.tap(notas);
        await tester.pumpAndSettle();
        expect(abiertas(), [_yape, _notas]);
      });
    }

    testWidgets('ignora otra app mientras una apertura normal sigue en curso', (
      tester,
    ) async {
      final launcher = await conLauncherQueSale(tester);
      await abrirCajon(tester);
      final puerta = Completer<void>();
      launcher.alAbrir = () => puerta.future;
      final notas = find.byKey(const Key('app_$_notas'));
      final whatsapp = find.byKey(const Key('app_$_whatsapp'));

      await tester.tap(notas);
      await tester.pumpAndSettle();
      expect(abiertas(), [_notas]);
      await tester.tap(whatsapp);
      await tester.pumpAndSettle();
      expect(abiertas(), [_notas]);

      puerta.complete();
      await tester.pumpAndSettle();
      await tester.tap(whatsapp);
      await tester.pumpAndSettle();
      expect(abiertas(), [_notas, _whatsapp]);
    });

    testWidgets('una apertura de antes de volver no libera la que está en curso', (tester) async {
      await tester.runAsync(guardarCriticas);
      version = 'P04-v1';
      nivel = 'pin';
      final launcher = await conLauncherQueSale(tester);
      final anterior = Completer<void>();
      final actual = Completer<void>();
      final critica = find.byKey(const Key('app_$_yape'));
      await abrirCajon(tester);
      launcher.alAbrir = () => anterior.future;
      await tester.tap(critica);
      await tester.pumpAndSettle();
      expect(await tiposEnviados(tester), ['riesgo.evaluado']);

      salirYVolver(tester);
      await tester.pumpAndSettle();
      await abrirCajon(tester);
      launcher.alAbrir = () => actual.future;
      await tester.tap(critica);
      await tester.pumpAndSettle();
      expect(await tiposEnviados(tester), ['riesgo.evaluado', 'riesgo.evaluado']);

      anterior.complete();
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('pin_campo')), findsNothing);
      await tester.tap(critica);
      await tester.pumpAndSettle();
      expect(await tiposEnviados(tester), ['riesgo.evaluado', 'riesgo.evaluado']);

      actual.complete();
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('pin_campo'), skipOffstage: false), findsOneWidget);
      expect(abiertas(), isEmpty);
    });

    testWidgets('si se sale mientras se lee el nivel forzado, al volver no se ofrece', (tester) async {
      await tester.runAsync(guardarCriticas);
      final launcher = await conLauncherQueSale(tester);
      await ajustes(tester);
      launcher.alLeerForzado = () async => salirYVolver(tester);
      await tester.tap(find.byKey(const Key('ajuste_forzar')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('forzar_normal')), findsNothing);
      expect(await tester.runAsync(() => Launcher(base: base).nivelForzado()), isNull);
    });

    testWidgets('si se sale mientras se guarda «Sí, fui yo», la app no se abre sola al volver', (tester) async {
      await tester.runAsync(guardarCriticas);
      version = 'P04-v1';
      nivel = 'pin';
      final launcher = await conLauncherQueSale(tester);
      await abrirCajon(tester);
      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      launcher.alConfirmar = () async => salirYVolver(tester);
      await tester.tap(find.byKey(const Key('fui_yo')));
      await tester.pumpAndSettle();

      expect(launcher.confirmadas, 1, reason: 'la respuesta se guarda igual');
      expect(abiertas(), isEmpty);
    });

    testWidgets('un toque de antes de salir no pide el PIN al volver', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'pin';
      final launcher = await conLauncherQueSale(tester);
      await abrirCajon(tester);
      launcher.alAbrir = () async => salirYVolver(tester);
      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('pin_campo')), findsNothing);
      expect(abiertas(), isEmpty);
    });

    testWidgets('sin PIN, volver dos veces seguidas no abre dos cuadros', (tester) async {
      await mostrar(tester, conPin: false);
      salirYVolver(tester);
      salirYVolver(tester);
      await tester.pumpAndSettle();

      expect(find.text(tituloPrimerPin), findsOneWidget);
    });

    Future<void> mostrarConLecturaDePin(WidgetTester tester, PinLauncher lector) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: temaContextApp(),
          home: LauncherPantalla(launcher: Launcher(base: base), pin: lector),
        ),
      );
      await tester.pumpAndSettle();
    }

    testWidgets('la lectura del PIN al iniciar se puede reintentar hasta que responda', (
      tester,
    ) async {
      final lector = _PinConErrorDeLectura(base: base);
      await mostrarConLecturaDePin(tester, lector);
      final reintentar = find.byKey(const Key('pin_reintentar_lectura'));
      expect(reintentar, findsOneWidget);
      expect(find.text(tituloPrimerPin), findsNothing);
      expect(lector.lecturas, 1);
      expect(tester.takeException(), isNull);
      final semantica = tester.ensureSemantics();
      try {
        await tester.pump();
        expect(find.bySemanticsLabel('Dismiss'), findsNothing);
      } finally {
        semantica.dispose();
      }

      await tester.tapAt(const Offset(5, 5));
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(reintentar, findsOneWidget);
      expect(lector.lecturas, 1);

      final enviar = tester.widget<FilledButton>(reintentar).onPressed!;
      enviar();
      enviar();
      await tester.pumpAndSettle();
      expect(reintentar, findsOneWidget);
      expect(lector.lecturas, 2);

      lector.falla = false;
      await tester.tap(reintentar);
      await tester.pumpAndSettle();
      expect(lector.lecturas, 3);
      expect(reintentar, findsNothing);
      expect(find.text(tituloPrimerPin, skipOffstage: false), findsOneWidget);
      expect(find.byType(LauncherPantalla), findsOneWidget);
    });

    testWidgets('al volver se puede recuperar la lectura de un PIN ya guardado', (tester) async {
      final lector = _PinConErrorDeLectura(base: base)..falla = false;
      await tester.runAsync(() => lector.definir('1234'));
      await mostrarConLecturaDePin(tester, lector);
      lector.falla = true;
      salirYVolver(tester);
      await tester.pumpAndSettle();
      final reintentar = find.byKey(const Key('pin_reintentar_lectura'));
      expect(reintentar, findsOneWidget);
      expect(find.text(tituloPrimerPin), findsNothing);
      expect(tester.takeException(), isNull);

      lector.falla = false;
      await tester.tap(reintentar);
      await tester.pumpAndSettle();
      expect(reintentar, findsNothing);
      expect(find.text(tituloPrimerPin), findsNothing);
      expect(await tester.runAsync(() => lector.verificar('1234')), isA<PinCorrecto>());
    });

    testWidgets('volver con el aviso del PIN inicia una única lectura nueva', (tester) async {
      final lector = _PinConErrorDeLectura(base: base);
      await mostrarConLecturaDePin(tester, lector);
      final reintentar = find.byKey(const Key('pin_reintentar_lectura'), skipOffstage: false);
      expect(reintentar, findsOneWidget);

      salirYVolver(tester);
      salirYVolver(tester);
      await tester.pumpAndSettle();
      expect(reintentar, findsOneWidget);
      expect(lector.lecturas, 2);
      expect(tester.takeException(), isNull);
    });

    testWidgets('un reintento de lectura pendiente termina al desmontar el launcher', (
      tester,
    ) async {
      final lector = _PinConErrorDeLectura(base: base);
      await mostrarConLecturaDePin(tester, lector);
      final puerta = Completer<void>();
      lector.espera = puerta.future;
      await tester.tap(find.byKey(const Key('pin_reintentar_lectura')));
      await tester.pumpAndSettle();
      expect(lector.lecturas, 2);

      await tester.pumpWidget(const SizedBox());
      puerta.complete();
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(find.byKey(const Key('pin_reintentar_lectura')), findsNothing);
    });

    testWidgets('Reintentar cabe con letra grande y teclado en una pantalla pequeña', (
      tester,
    ) async {
      tester.view
        ..devicePixelRatio = 1
        ..physicalSize = const Size(320, 568)
        ..padding = const FakeViewPadding(top: 24)
        ..viewInsets = const FakeViewPadding(bottom: 330);
      tester.platformDispatcher.textScaleFactorTestValue = 2;
      addTearDown(tester.view.reset);
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
      final lector = _PinConErrorDeLectura(base: base);
      await mostrarConLecturaDePin(tester, lector);
      final reintentar = find.byKey(const Key('pin_reintentar_lectura')).hitTestable();
      expect(tester.takeException(), isNull);
      expect(reintentar, findsOneWidget);
      await tester.tap(reintentar);
      await tester.pumpAndSettle();
      expect(lector.lecturas, 2);
      expect(tester.takeException(), isNull);
    });

    testWidgets('sin PIN, volver mientras se comprueba al arrancar no abre dos cuadros', (tester) async {
      final puerta = Completer<void>();
      pin = _PinQueEspera(base: base, puerta: puerta.future);
      await tester.pumpWidget(
        MaterialApp(home: LauncherPantalla(launcher: Launcher(base: base), pin: pin)),
      );
      await tester.pump();
      salirYVolver(tester);
      await tester.pump();
      puerta.complete();
      await tester.pumpAndSettle();

      expect(find.text(tituloPrimerPin), findsOneWidget);
      await tester.enterText(find.byKey(const Key('pin_nuevo')), '2580');
      await tester.enterText(find.byKey(const Key('pin_repetir')), '2580');
      await tester.tap(find.byKey(const Key('pin_guardar')));
      await tester.pumpAndSettle();
      expect(find.text(tituloPrimerPin), findsNothing, reason: 'no queda otro detrás');
    });

    testWidgets('forzar el nivel termina el desbloqueo', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'oculta';
      await mostrar(tester);
      await desbloquear(tester);
      expect(find.byKey(const Key('app_$_yape')), findsOneWidget);

      await ajuste(tester, 'forzar');
      await tester.tap(find.byKey(const Key('forzar_oculta')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('app_$_yape')), findsNothing);
    });

    testWidgets('el cuadro del PIN: pista sin etiqueta, «Continuar», y se vacía al fallar', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();

      final campo = tester.widget<TextField>(find.byKey(const Key('pin_campo')));
      expect((campo.decoration!.hintText, campo.decoration!.labelText), ('Tu PIN', null));
      expect(
        find.descendant(of: find.byKey(const Key('pin_aceptar')), matching: find.text('Continuar')),
        findsOneWidget,
      );
      await escribirPin(tester, '0000');
      expect(find.textContaining('PIN incorrecto'), findsOneWidget);
      expect(tester.widget<TextField>(find.byKey(const Key('pin_campo'))).controller!.text, isEmpty);
    });

    testWidgets('volver mientras se comprueba un PIN correcto no se lleva el inicio', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'pin';
      await mostrar(tester);
      for (final abrir in [
        () => tester.longPress(find.byKey(const Key('inicio_launcher'))),
        () => tester.tap(find.byKey(const Key('app_$_yape'))),
      ]) {
        await abrir();
        await tester.pumpAndSettle();
        await tester.enterText(find.byKey(const Key('pin_campo')), '1234');
        await tester.tap(find.byKey(const Key('pin_aceptar')));
        salirYVolver(tester);
        await tester.pumpAndSettle();

        expect(find.byType(LauncherPantalla), findsOneWidget);
        expect(find.byKey(const Key('estado_proteccion')), findsNothing);
        expect(abiertas(), isEmpty);
        await abrirCajon(tester);
      }
    });

    testWidgets('Continuar y el teclado verifican el PIN una sola vez mientras espera', (
      tester,
    ) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'pin';
      final puerta = Completer<void>();
      final lento = _PinQueTardaEnVerificar(base: base, puerta: puerta.future);
      await tester.runAsync(() => lento.definir('1234'));
      await tester.pumpWidget(
        MaterialApp(home: LauncherPantalla(launcher: Launcher(base: base), pin: lento)),
      );
      await tester.pumpAndSettle();
      await abrirCajon(tester);
      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const Key('pin_campo')), '0000');
      final continuar = find.byKey(const Key('pin_aceptar'));

      await tester.tap(continuar);
      await tester.tap(continuar);
      await tester.pumpAndSettle();
      expect(tester.widget<FilledButton>(continuar).onPressed, isNull);
      await tester.testTextInput.receiveAction(TextInputAction.done);
      await tester.pumpAndSettle();
      expect(lento.verificaciones, 1);
      expect(abiertas(), isEmpty);

      puerta.complete();
      await tester.pumpAndSettle();
      expect(find.text('PIN incorrecto. Te quedan 4 intentos.'), findsOneWidget);
      expect(tester.widget<FilledButton>(continuar).onPressed, isNotNull);

      await tester.enterText(find.byKey(const Key('pin_campo')), '1234');
      await tester.testTextInput.receiveAction(TextInputAction.done);
      await tester.pumpAndSettle();
      expect(lento.verificaciones, 2);
      expect(abiertas(), [_yape]);
    });

    testWidgets('volver mientras se guarda un PIN nuevo no se lleva el inicio', (tester) async {
      final puerta = Completer<void>();
      pin = _PinQueTardaEnGuardar(base: base, puerta: puerta.future);
      await tester.runAsync(() => PinLauncher(base: base, iteraciones: 10).definir('1234'));
      await tester.pumpWidget(
        MaterialApp(home: LauncherPantalla(launcher: Launcher(base: base), pin: pin)),
      );
      await tester.pumpAndSettle();
      await ajuste(tester, 'cambiar_pin');
      await tester.enterText(find.byKey(const Key('pin_nuevo')), '9753');
      await tester.enterText(find.byKey(const Key('pin_repetir')), '9753');
      await tester.tap(find.byKey(const Key('pin_guardar')));
      await tester.pump();
      salirYVolver(tester);
      await tester.pump();
      puerta.complete();
      await tester.pumpAndSettle();

      expect(find.byType(LauncherPantalla), findsOneWidget);
      expect(find.byKey(const Key('pin_nuevo')), findsNothing);
    });

    testWidgets('si el launcher se cierra mientras se fuerza el nivel, no queda un error', (tester) async {
      await tester.runAsync(guardarCriticas);
      final launcher = await conLauncherQueSale(tester);
      await ajuste(tester, 'forzar');
      final puerta = Completer<void>();
      launcher.alForzar = () => puerta.future;
      await tester.tap(find.byKey(const Key('forzar_pin')));
      await tester.pump();
      await tester.pumpWidget(const SizedBox());
      puerta.complete();
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
    });

    testWidgets('si el launcher se cierra mientras se evalúa una crítica, no pide el PIN', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'pin';
      final launcher = await conLauncherQueSale(tester);
      await abrirCajon(tester);
      final puerta = Completer<void>();
      launcher.alAbrir = () => puerta.future;
      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pump();
      await tester.pumpWidget(const SizedBox());
      puerta.complete();
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
      expect(find.byKey(const Key('pin_campo')), findsNothing);
    });

    testWidgets('el aspecto: margen en Ajustes, botones centrados y la pista sin el espacio del PIN', (
      tester,
    ) async {
      await tester.runAsync(guardarCriticas);
      version = 'P04-v1';
      nivel = 'pin';
      await mostrar(tester);
      const margen = EdgeInsets.symmetric(horizontal: 24);
      OverflowBarAlignment? botones() =>
          tester.widget<AlertDialog>(find.byType(AlertDialog)).actionsOverflowAlignment;

      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      expect(botones(), OverflowBarAlignment.center, reason: 'PIN');
      final campo = tester.widget<TextField>(find.byKey(const Key('pin_campo')));
      expect((campo.style!.letterSpacing, campo.textAlign), (12, TextAlign.center));
      expect(campo.decoration!.hintStyle!.letterSpacing, isNot(12));
      await escribirPin(tester, '1234');

      final estado = find.ancestor(of: find.byKey(const Key('estado_proteccion')), matching: find.byType(ListTile));
      expect(tester.widget<ListTile>(estado).contentPadding, margen, reason: 'estado');
      for (final valor in ['desbloquear', 'prestar', 'pausar', 'cambiar_pin', 'forzar']) {
        expect(tester.widget<ListTile>(find.byKey(Key('ajuste_$valor'))).contentPadding, margen, reason: valor);
      }
      await tester.tap(find.byKey(const Key('ajuste_pausar')));
      await tester.pumpAndSettle();
      expect(botones(), OverflowBarAlignment.center, reason: 'pausar');
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('app_$_yape')));
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      expect(find.text('¿Fuiste tú?'), findsOneWidget);
      expect(botones(), OverflowBarAlignment.center, reason: '¿Fuiste tú?');
    });

    testWidgets('ContextApp se abre desde Ajustes, con el PIN, y no está en el cajón', (
      tester,
    ) async {
      await tester.runAsync(guardarCriticas);
      pin = PinLauncher(base: base, iteraciones: 10);
      await tester.runAsync(() => pin.definir('1234'));
      var vecesApp = 0;
      await tester.pumpWidget(
        MaterialApp(
          home: LauncherPantalla(
            launcher: Launcher(base: base),
            pin: pin,
            abrirApp: () async {
              vecesApp++;
              return true;
            },
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Que ContextApp no esté en el cajón lo decide Kotlin (`AppsLanzables`, que
      // omite el paquete propio): esta lista simulada nunca la trae.
      await abrirCajon(tester);
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      final opcion = find.byKey(const Key('ajuste_app'));
      expect(opcion, findsNothing);
      expect(vecesApp, 0);

      await escribirPin(tester, '1234');
      await tester.ensureVisible(opcion);
      await tester.tap(opcion);
      await tester.pumpAndSettle();
      expect(vecesApp, 1);
    });

    testWidgets('el PIN no se ve al escribirlo, ni al crearlo ni al pedirlo', (tester) async {
      await mostrar(tester, conPin: false);
      for (final clave in ['pin_nuevo', 'pin_repetir']) {
        expect(tester.widget<TextField>(find.byKey(Key(clave))).obscureText, isTrue, reason: clave);
      }
      await tester.enterText(find.byKey(const Key('pin_nuevo')), '1234');
      await tester.enterText(find.byKey(const Key('pin_repetir')), '1234');
      await tester.tap(find.byKey(const Key('pin_guardar')));
      await tester.pumpAndSettle();

      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      expect(tester.widget<TextField>(find.byKey(const Key('pin_campo'))).obscureText, isTrue);
    });

    testWidgets('sin el PIN correcto, Ajustes no muestra nada', (tester) async {
      await tester.runAsync(() => guardarCriticas());
      await mostrar(tester);
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      expect(find.text('Ajustes'), findsOneWidget, reason: 'el título del PIN');
      expect(find.byKey(const Key('estado_proteccion')), findsNothing);

      await escribirPin(tester, '0000');
      expect(find.byKey(const Key('estado_proteccion')), findsNothing);
      await tester.tap(find.byKey(const Key('pin_cancelar')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('estado_proteccion')), findsNothing);
      expect(find.byKey(const Key('ajuste_desbloquear')), findsNothing);
      expect(find.byKey(const Key('ajuste_forzar')), findsNothing);
    });

    for (final (valor, estado, tipo) in [
      ('prestar', 'no se calcula ni se anota nada', TipoPausa.prestado),
      ('pausar', 'Protección pausada', TipoPausa.pausado),
    ]) {
      testWidgets('«$valor» desde Ajustes: confirma, no lo dice en el inicio, y se reanuda ahí', (
        tester,
      ) async {
        await tester.runAsync(guardarCriticas);
        await mostrar(tester);
        Future<TipoPausa?> pausa() async =>
            await tester.runAsync<TipoPausa?>(() async => (await Proteccion(base: base).ahora()).pausa);

        await ajuste(tester, valor);
        expect(find.textContaining('Hasta la medianoche'), findsOneWidget);
        expect(await pausa(), isNull, reason: 'todavía sin confirmar');
        await tester.tap(find.byKey(const Key('confirmar_pausa')));
        await tester.pumpAndSettle();

        expect(await pausa(), tipo);
        expect(captura.contains('pausar'), tipo == TipoPausa.prestado);
        // Quien tenga el celular no sabe que está en pausa: ni en el cajón ni en el inicio.
        expect(find.textContaining(estado), findsNothing);
        await tester.tap(find.byKey(const Key('cerrar_cajon')));
        await tester.pumpAndSettle();
        expect(find.textContaining(estado), findsNothing);

        await ajustes(tester);
        expect(estadoEnAjustes(tester), contains(estado));
        expect(find.byKey(Key('ajuste_$valor')), findsNothing);
        await tester.tap(find.byKey(const Key('ajuste_reanudar')));
        await tester.pumpAndSettle();

        expect(await pausa(), isNull);
        expect(captura.contains('activar'), tipo == TipoPausa.prestado);
      });
    }

    testWidgets('cancelar no pausa, no presta ni reanuda', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      Future<TipoPausa?> pausa() =>
          tester.runAsync<TipoPausa?>(() async => (await Proteccion(base: base).ahora()).pausa);

      for (final valor in ['prestar', 'pausar']) {
        await ajuste(tester, valor);
        await tester.tap(find.text('Cancelar'));
        await tester.pumpAndSettle();
        expect(await pausa(), isNull, reason: valor);
      }
      await tester.runAsync(() => Proteccion(base: base).pausar(TipoPausa.prestado));
      captura.clear();
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      // Para reanudar hace falta el PIN: cancelarlo no reanuda.
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('pin_cancelar')));
      await tester.pumpAndSettle();

      expect(await pausa(), TipoPausa.prestado);
      expect(captura.where((m) => m != 'estado'), isEmpty);
    });

    testWidgets('al pausar o reanudar termina el desbloqueo', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await guardarModelo();
      });
      nivel = 'oculta';
      await mostrar(tester);
      expect(find.byKey(const Key('app_$_yape')), findsNothing);
      await desbloquear(tester);
      expect(find.byKey(const Key('app_$_yape')), findsOneWidget);

      await ajuste(tester, 'pausar');
      await tester.tap(find.byKey(const Key('confirmar_pausa')));
      await tester.pumpAndSettle();
      // En pausa no se oculta nada; lo que importa es que al reanudar no sigue desbloqueado.
      await ajuste(tester, 'reanudar');

      expect(find.byKey(const Key('app_$_yape')), findsNothing);
    });

    testWidgets('si no se puede detener la captura, avisa y no queda prestado', (tester) async {
      await tester.runAsync(guardarCriticas);
      errorAlPausar = PlatformException(code: 'x');
      await mostrar(tester);

      await ajuste(tester, 'prestar');
      await tester.tap(find.byKey(const Key('confirmar_pausa')));
      await tester.pumpAndSettle();

      expect(find.textContaining('No se pudo'), findsOneWidget);
      await ajustes(tester);
      expect(estadoEnAjustes(tester), isNot(contains('prestado')));
    });

    for (final (nombre, activa, conModelo, esperado) in [
      ('en sombra sin modelo', false, false, 'Todavía sin tu modelo'),
      ('en sombra con modelo', false, true, 'En observación (día 1)'),
      ('activa con modelo', true, true, 'Protección activa (día '),
    ]) {
      testWidgets('$nombre: el inicio no lo dice y Ajustes sí', (tester) async {
        await tester.runAsync(() async {
          await guardarCriticas(activa: activa);
          if (conModelo) await guardarModelo();
        });
        await mostrar(tester, cajon: false);
        for (final texto in ['observación', 'activa', 'pausada', 'prestado', 'modelo']) {
          expect(find.textContaining(texto), findsNothing, reason: 'inicio: $texto');
        }
        await abrirCajon(tester);
        for (final texto in ['observación', 'activa', 'pausada', 'prestado', 'modelo']) {
          expect(find.textContaining(texto), findsNothing, reason: 'cajón: $texto');
        }

        await ajustes(tester);
        expect(estadoEnAjustes(tester), startsWith(esperado));
      });
    }

    testWidgets('si no se puede leer el estado, Ajustes se abre igual', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await tester.runAsync(() => base.escribirAjuste(Launcher.claveNivelForzado, '{roto'));

      await ajustes(tester);

      expect(estadoEnAjustes(tester), 'No se pudo leer el estado de la protección.');
      expect(find.byKey(const Key('ajuste_cambiar_pin')), findsOneWidget);
    });

    Future<void> alternar(WidgetTester tester, String clave) async {
      await tester.ensureVisible(find.byKey(Key(clave)));
      await tester.longPress(find.byKey(Key(clave)));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('alternar_favorito')));
      await tester.pumpAndSettle();
    }

    testWidgets('mantener presionada una app la agrega a favoritos, y desde ahí se quita', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      expect(find.byKey(const Key('fav_$_notas')), findsNothing);

      await alternar(tester, 'app_$_notas');
      expect(find.byKey(const Key('fav_$_notas')), findsOneWidget);
      expect(find.byKey(const Key('app_$_notas')), findsOneWidget, reason: 'sigue en la lista');

      await tester.tap(find.byKey(const Key('fav_$_notas')));
      await tester.pumpAndSettle();
      expect(abiertas(), [_notas]);

      await alternar(tester, 'fav_$_notas');
      expect(find.byKey(const Key('fav_$_notas')), findsNothing);
    });

    testWidgets('cerrar la hoja sin elegir no cambia los favoritos', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await tester.longPress(find.byKey(const Key('app_$_notas')));
      await tester.pumpAndSettle();
      expect(find.text('Agregar a favoritos'), findsOneWidget);
      await tester.tapAt(const Offset(20, 20));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('fav_$_notas')), findsNothing);
      expect(abiertas(), isEmpty);
    });

    testWidgets('una crítica en favoritos pide el PIN igual que en la lista', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_yape]));
      });
      nivel = 'pin';
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('fav_$_yape')));
      await tester.pumpAndSettle();
      expect(abiertas(), isEmpty);
      await escribirPin(tester, '1234');
      expect(abiertas(), [_yape]);
    });

    testWidgets('una crítica oculta tampoco está en favoritos, hasta el PIN', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_yape, _notas]));
      });
      nivel = 'oculta';
      await mostrar(tester);
      expect(find.byKey(const Key('fav_$_yape')), findsNothing);
      expect(find.byKey(const Key('fav_$_notas')), findsOneWidget);

      await desbloquear(tester);
      expect(find.byKey(const Key('fav_$_yape')), findsOneWidget);
    });

    testWidgets('buscar no cambia los favoritos', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_notas]));
      });
      await mostrar(tester);
      await tester.enterText(find.byKey(const Key('buscar_app')), 'yape');
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('app_$_notas')), findsNothing);
      expect(find.byKey(const Key('fav_$_notas')), findsOneWidget);
    });

    testWidgets('con cuatro favoritos avisa y no agrega otro', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_citas, _whatsapp, _yape, _notas]));
      });
      otraApp = true;
      await mostrar(tester);
      await alternar(tester, 'app_org.ejemplo.zeta');
      expect(find.textContaining('Ya hay 4 favoritos'), findsOneWidget);
      expect(find.byKey(const Key('fav_org.ejemplo.zeta')), findsNothing);
    });

    testWidgets('volver con la hoja de favoritos abierta la cierra sin agregar, y lo oculto sigue oculto', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await tester.longPress(find.byKey(const Key('app_$_notas')));
      await tester.pumpAndSettle();
      nivel = 'oculta';
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('alternar_favorito')), findsNothing);
      expect(find.byKey(const Key('fav_$_notas')), findsNothing);
      await abrirCajon(tester);
      expect(find.byKey(const Key('app_$_notas')), findsOneWidget);
      expect(find.byKey(const Key('app_$_yape')), findsNothing);
    });

    testWidgets('agregar un favorito no termina el desbloqueo ni vuelve a evaluar', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'oculta';
      await mostrar(tester);
      await desbloquear(tester);
      llamadas.clear();
      await alternar(tester, 'app_$_notas');
      expect(find.byKey(const Key('app_$_yape')), findsOneWidget);
      expect(llamadas, isEmpty);
    });

    testWidgets('al subir y bajar el teclado el buscador sigue siendo el mismo, con su foco', (tester) async {
      tester.view
        ..devicePixelRatio = 1
        ..physicalSize = const Size(360, 640);
      addTearDown(tester.view.reset);
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_notas]));
      });
      await mostrar(tester);
      await tester.tap(find.byKey(const Key('buscar_app')));
      await tester.pumpAndSettle();
      final campo = tester.state<EditableTextState>(find.byType(EditableText));
      final lista = tester.state(find.byType(Scrollable).last);

      for (final alto in [40.0, 160.0, 260.0]) {
        tester.view.viewInsets = FakeViewPadding(bottom: alto);
        await tester.pump();
      }
      await tester.pumpAndSettle();
      expect(tester.state(find.byType(EditableText)), same(campo));
      expect(campo.widget.focusNode.hasFocus, isTrue);
      expect(tester.testTextInput.isVisible, isTrue);
      tester.testTextInput.enterText('not');
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('app_$_notas')), findsOneWidget);
      expect(find.byKey(const Key('app_$_yape')), findsNothing);

      tester.view.viewInsets = FakeViewPadding.zero;
      await tester.pumpAndSettle();
      expect(tester.state(find.byType(EditableText)), same(campo));
      expect(tester.state(find.byType(Scrollable).last), same(lista));
    });

    testWidgets('Ajustes abierto con el teclado sigue sirviendo cuando el teclado baja', (tester) async {
      tester.view.viewInsets = const FakeViewPadding(bottom: 300);
      addTearDown(tester.view.reset);
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      tester.view.viewInsets = FakeViewPadding.zero;
      await tester.pumpAndSettle();
      await escribirPin(tester, '1234');
      expect(find.byKey(const Key('ajuste_desbloquear')), findsOneWidget);
    });

    testWidgets('en orden, y uno desinstalado no rompe la pantalla', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode(['no.esta', _yape, _notas]));
      });
      await mostrar(tester);
      expect(find.byKey(const Key('fav_no.esta')), findsNothing);
      final x = tester.getCenter(find.byKey(const Key('fav_$_yape'))).dx;
      expect(x, lessThan(tester.getCenter(find.byKey(const Key('fav_$_notas'))).dx));
    });

    for (final escala in [1.0, 2.0]) {
      testWidgets('con el teclado abierto en una pantalla chica se ven los resultados (letra $escala)', (tester) async {
        tester.view
          ..devicePixelRatio = 1
          ..physicalSize = const Size(360, 640)
          ..padding = const FakeViewPadding(top: 24, bottom: 24);
        tester.platformDispatcher.textScaleFactorTestValue = escala;
        addTearDown(tester.view.reset);
        addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
        await tester.runAsync(() async {
          await guardarCriticas();
          await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_citas, _whatsapp, _yape, _notas]));
        });
        await mostrar(tester, cajon: false);
        expect(tester.takeException(), isNull, reason: 'el inicio cabe');
        await abrirCajon(tester);
        tester.view.viewInsets = const FakeViewPadding(bottom: 300);
        await tester.enterText(find.byKey(const Key('buscar_app')), 'not');
        await tester.pumpAndSettle();

        expect(tester.takeException(), isNull);
        expect(find.byKey(const Key('hora_launcher')), findsNothing);
        expect(find.byKey(const Key('fav_$_notas')), findsNothing);
        await tester.tap(find.byKey(const Key('app_$_notas')));
        await tester.pumpAndSettle();
        expect(abiertas(), [_notas]);

        // Al cerrar el teclado vuelven los favoritos, y todo cabe.
        tester.view.viewInsets = FakeViewPadding.zero;
        await tester.enterText(find.byKey(const Key('buscar_app')), '');
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        expect(find.byKey(const Key('fav_$_notas')), findsOneWidget);
        expect(tester.getSize(find.byType(CustomScrollView)).height, greaterThan(150));
      });
    }

    // El fallo puede llegar antes del cuadro en que la lista escucha, o después.
    for (final espera in [false, true]) {
      testWidgets('si volver al inicio falla con la hoja abierta, la cierra sin dejar un error suelto ($espera)', (tester) async {
        await tester.runAsync(guardarCriticas);
        await mostrar(tester);
        await tester.longPress(find.byKey(const Key('app_$_notas')));
        await tester.pumpAndSettle();
        errorAlListar = PlatformException(code: 'x');
        final puerta = Completer<void>();
        if (espera) alListar = () => puerta.future;
        tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
        await tester.pump();
        await tester.pump();
        puerta.complete();
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        // Al volver se cierra todo lo abierto, también la hoja de favoritos.
        expect(find.byKey(const Key('alternar_favorito')), findsNothing);
        expect(find.textContaining('Algo salió mal'), findsOneWidget, reason: 'en el inicio');
        await abrirCajon(tester);
        expect(find.textContaining('Algo salió mal'), findsOneWidget, reason: 'en el cajón');
      });
    }

    testWidgets('los textos se leen sobre el fondo, y el buscador es blanco', (tester) async {
      await tester.runAsync(() => guardarCriticas(activa: false));
      await tester.runAsync(guardarModelo);
      await mostrar(tester);
      for (final t in ['Notas', 'Yape']) {
        final estilo = tester.widget<Text>(find.text(t)).style!;
        expect(estilo.color, Colors.white, reason: t);
        expect(estilo.shadows, isNotEmpty, reason: t);
      }
      final buscador = tester.widget<TextField>(find.byKey(const Key('buscar_app'))).decoration!;
      expect((buscador.filled, buscador.fillColor), (true, Colors.white));
      final barras = tester.widget<AnnotatedRegion<SystemUiOverlayStyle>>(
        find.byType(AnnotatedRegion<SystemUiOverlayStyle>).first,
      );
      expect(barras.value.statusBarIconBrightness, Brightness.light);
    });

    testWidgets('muestra la hora y la fecha, y el fondo del usuario detrás', (tester) async {
      await tester.runAsync(guardarCriticas);
      await tester.pumpWidget(
        MaterialApp(
          home: LauncherPantalla(
            launcher: Launcher(base: base),
            pin: PinLauncher(base: base, iteraciones: 10),
            reloj: () => DateTime(2026, 11, 25, 8, 43),
          ),
        ),
      );
      await tester.pump();
      expect(find.text('8:43 a. m.'), findsOneWidget);
      expect(find.text('miércoles 25 de noviembre'), findsOneWidget);
      final color = tester.widget<Scaffold>(find.byType(Scaffold).first).backgroundColor!;
      expect(color.a, inExclusiveRange(0.5, 0.7), reason: 'un velo: ni opaco ni sin contraste');
      await tester.pumpAndSettle();
    });

    testWidgets('las críticas van mezcladas por nombre, sin sección que las delate', (tester) async {
      await tester.runAsync(() => guardarCriticas(locales: [_citas]));
      await mostrar(tester);

      for (final t in ['Apps críticas', 'Otras apps', 'Apps', 'Críticas']) {
        expect(find.text(t), findsNothing, reason: t);
      }
      // Citas y WhatsApp son críticas; Notas, no: el orden es solo por nombre.
      final x = [
        for (final p in [_citas, _notas, _whatsapp, _yape]) tester.getTopLeft(find.byKey(Key('app_$p'))),
      ];
      expect(x.map((o) => o.dy).toSet(), hasLength(1), reason: 'una sola fila');
      for (var i = 1; i < x.length; i++) {
        expect(x[i].dx, greaterThan(x[i - 1].dx));
      }
      // Ni el ícono ni el nombre de una crítica se ven distintos.
      Text nombre(String t) => tester.widget<Text>(find.text(t));
      expect(nombre('Citas').style, nombre('Notas').style);
    });

    testWidgets('el buscador filtra por nombre', (tester) async {
      await mostrar(tester);

      await tester.enterText(find.byKey(const Key('buscar_app')), 'what');
      await tester.pump();

      expect(find.text('WhatsApp'), findsOneWidget);
      expect(find.text('Notas'), findsNothing);

      await tester.enterText(find.byKey(const Key('buscar_app')), 'zzz');
      await tester.pump();
      expect(find.text('Ninguna app coincide.'), findsOneWidget);
    });

    testWidgets('tocar una app la abre', (tester) async {
      await mostrar(tester);

      await tester.tap(find.byKey(const Key('app_$_notas')));
      await tester.pumpAndSettle();

      final abrir = llamadas.lastWhere((l) => l.method == 'abrir');
      expect(abrir.arguments, {'paquete': _notas});
    });

    testWidgets('el inicio es limpio: hora y favoritos, sin la lista ni el buscador', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_notas]));
      });
      await mostrar(tester, cajon: false);

      expect(find.byKey(const Key('hora_launcher')), findsOneWidget);
      expect(find.byKey(const Key('fav_$_notas')), findsOneWidget);
      expect(find.byKey(const Key('app_$_notas')), findsNothing);
      expect(find.byKey(const Key('buscar_app')), findsNothing);
      expect(find.byKey(const Key('cerrar_cajon')), findsNothing);
      expect(find.byKey(const Key('ayuda_inicio')), findsNothing);

      await abrirCajon(tester);
      expect(find.byKey(const Key('hora_launcher')), findsNothing);
      expect(find.byKey(const Key('app_$_notas')), findsOneWidget);
      expect(find.byKey(const Key('abrir_cajon')), findsNothing);
    });

    testWidgets('sin favoritos, el inicio explica cómo se usa', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester, cajon: false);
      final ayuda = tester.widget<Text>(find.byKey(const Key('ayuda_inicio'))).style!;
      expect((ayuda.color, ayuda.shadows), (Colors.white, sombraTexto));
    });

    testWidgets('una crítica oculta tampoco está en los favoritos del inicio', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_yape, _notas]));
      });
      nivel = 'oculta';
      await mostrar(tester, cajon: false);
      expect(find.byKey(const Key('fav_$_notas')), findsOneWidget);
      expect(find.byKey(const Key('fav_$_yape')), findsNothing);

      await desbloquear(tester);
      await tester.tap(find.byKey(const Key('cerrar_cajon')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('fav_$_yape')), findsOneWidget);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('fav_$_yape')), findsNothing);
    });

    testWidgets('deslizar sirve desde el borde, la hora y los favoritos, y no abre el favorito', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_notas]));
      });
      await mostrar(tester, cajon: false);
      final alto = tester.view.physicalSize.height / tester.view.devicePixelRatio;
      for (final desde in [
        Offset(5, alto / 2),
        tester.getCenter(find.byKey(const Key('hora_launcher'))),
        tester.getCenter(find.byKey(const Key('fav_$_notas'))),
      ]) {
        await tester.flingFrom(desde, const Offset(0, -150), 1000);
        await tester.pumpAndSettle();
        expect(find.byKey(const Key('buscar_app')), findsOneWidget, reason: '$desde');
        await tester.tap(find.byKey(const Key('cerrar_cajon')));
        await tester.pumpAndSettle();
      }
      expect(abiertas(), isEmpty);
    });

    testWidgets('con letra grande y teclado, el campo del PIN se alcanza y nada desborda', (tester) async {
      tester.view
        ..devicePixelRatio = 1
        ..physicalSize = const Size(320, 568);
      tester.platformDispatcher.textScaleFactorTestValue = 2;
      addTearDown(tester.view.reset);
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_yape]));
      });
      nivel = 'pin';
      await mostrar(tester, cajon: false);
      await tester.tap(find.byKey(const Key('fav_$_yape')));
      await tester.pumpAndSettle();
      tester.view.viewInsets = const FakeViewPadding(bottom: 280);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      await tester.ensureVisible(find.byKey(const Key('pin_campo')));
      await escribirPin(tester, '1234');
      expect(abiertas(), [_yape]);
    });

    testWidgets('deslizar hacia arriba abre el cajón; hacia abajo, a los lados o despacio, no', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester, cajon: false);
      final inicio = find.byKey(const Key('inicio_launcher'));
      for (final (gesto, velocidad) in [
        (const Offset(0, 200), 1000.0),
        (const Offset(200, 0), 1000.0),
        (const Offset(0, -200), 200.0),
      ]) {
        await tester.fling(inicio, gesto, velocidad, warnIfMissed: false);
        await tester.pumpAndSettle();
        expect(find.byKey(const Key('buscar_app')), findsNothing, reason: '$gesto a $velocidad');
      }
      await tester.fling(inicio, const Offset(0, -200), 1000);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('buscar_app')), findsOneWidget);
    });

    for (final (nombre, cerrar) in [
      ('la flecha', (WidgetTester t) => t.tap(find.byKey(const Key('cerrar_cajon')))),
      ('Atrás', (WidgetTester t) => t.binding.handlePopRoute()),
    ]) {
      testWidgets('$nombre cierra el cajón y borra la búsqueda', (tester) async {
        await tester.runAsync(guardarCriticas);
        await mostrar(tester);
        await tester.enterText(find.byKey(const Key('buscar_app')), 'yape');
        await tester.pumpAndSettle();
        await cerrar(tester);
        await tester.pumpAndSettle();
        expect(find.byKey(const Key('hora_launcher')), findsOneWidget);

        await abrirCajon(tester);
        expect(find.byKey(const Key('app_$_notas')), findsOneWidget, reason: 'sin filtro');
        expect(tester.widget<TextField>(find.byKey(const Key('buscar_app'))).controller!.text, isEmpty);
      });
    }

    testWidgets('volver al inicio cierra el cajón y borra la búsqueda', (tester) async {
      await tester.runAsync(guardarCriticas);
      await mostrar(tester);
      await tester.enterText(find.byKey(const Key('buscar_app')), 'yape');
      await tester.pumpAndSettle();
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('hora_launcher')), findsOneWidget);
      expect(find.byKey(const Key('buscar_app')), findsNothing);

      await abrirCajon(tester);
      expect(find.byKey(const Key('app_$_notas')), findsOneWidget, reason: 'sin filtro');
      expect(tester.widget<TextField>(find.byKey(const Key('buscar_app'))).controller!.text, isEmpty);
    });

    testWidgets('mostrar las ocultas abre el cajón; cancelar el PIN, no', (tester) async {
      await tester.runAsync(guardarCriticas);
      nivel = 'oculta';
      await mostrar(tester, cajon: false);
      await tester.longPress(find.byKey(const Key('inicio_launcher')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Cancelar'));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('buscar_app')), findsNothing);

      // Cerrar Ajustes sin elegir tampoco desbloquea.
      await ajustes(tester);
      await tester.tapAt(const Offset(5, 5));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('buscar_app')), findsNothing);

      await desbloquear(tester);
      expect(find.byKey(const Key('app_$_yape')), findsOneWidget);
      // Ya desbloqueadas, Ajustes no lo vuelve a ofrecer.
      await ajustes(tester);
      expect(find.byKey(const Key('ajuste_desbloquear')), findsNothing);
    });

    testWidgets('ningún botón de Ajustes a la vista: ni en sombra, ni en pausa, ni desbloqueado', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas(activa: false);
        await guardarModelo();
      });
      await mostrar(tester, cajon: false);
      // Los únicos botones son los del cajón: abrirlo y, adentro, volver al inicio.
      List<String?> botones() => [
        for (final b in tester.widgetList<IconButton>(find.byType(IconButton))) b.tooltip,
      ]..sort((a, b) => '$a'.compareTo('$b'));
      expect(botones(), ['Todas las apps'], reason: 'inicio');
      await abrirCajon(tester);
      expect(botones(), ['Volver al inicio'], reason: 'cajón');
      expect(find.byIcon(Icons.settings_outlined), findsNothing);
      expect(find.byType(PopupMenuButton<String>), findsNothing);

      await ajuste(tester, 'pausar');
      await tester.tap(find.byKey(const Key('confirmar_pausa')));
      await tester.pumpAndSettle();
      expect(botones(), ['Volver al inicio'], reason: 'en pausa, en el cajón');
      await tester.tap(find.byKey(const Key('cerrar_cajon')));
      await tester.pumpAndSettle();
      expect(botones(), ['Todas las apps'], reason: 'en pausa, en el inicio');
      await desbloquear(tester);
      expect(botones(), ['Volver al inicio'], reason: 'desbloqueado');
      expect(find.byIcon(Icons.settings_outlined), findsNothing);
    });

    testWidgets('mantener presionado el fondo abre Ajustes con el PIN; un ícono, sus favoritos', (tester) async {
      await tester.runAsync(() async {
        await guardarCriticas();
        await base.escribirAjuste(Launcher.claveFavoritos, jsonEncode([_notas]));
      });
      await mostrar(tester, cajon: false);

      await tester.longPress(find.byKey(const Key('fav_$_notas')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('alternar_favorito')), findsOneWidget);
      expect(find.byKey(const Key('pin_campo')), findsNothing);
      await tester.tapAt(const Offset(5, 5));
      await tester.pumpAndSettle();

      // El fondo del cajón, debajo de la última fila de íconos, también.
      await abrirCajon(tester);
      final ultima = tester.getBottomLeft(find.byKey(const Key('app_$_yape')));
      await tester.longPressAt(Offset(ultima.dx + 10, ultima.dy + 100));
      await tester.pumpAndSettle();
      expect(find.text('Ajustes'), findsOneWidget, reason: 'el título del PIN');
      await escribirPin(tester, '1234');
      expect(find.byKey(const Key('estado_proteccion')), findsOneWidget);
    });

    testWidgets('la barra de los botones de abajo es transparente, sin el velo de contraste', (tester) async {
      await mostrar(tester, cajon: false);
      final barras = tester.widget<AnnotatedRegion<SystemUiOverlayStyle>>(
        find.byType(AnnotatedRegion<SystemUiOverlayStyle>).first,
      );
      expect(barras.value.systemNavigationBarColor, Colors.transparent);
      expect(barras.value.systemNavigationBarContrastEnforced, isFalse);
      expect(barras.value.systemNavigationBarIconBrightness, Brightness.light);
    });

    testWidgets('con críticas ocultas, el inicio y el cajón no dicen nada distinto', (tester) async {
      await tester.runAsync(guardarCriticas);
      const nombres = {'Citas', 'Notas', 'WhatsApp', 'Yape'};
      Future<List<String>> textos() async => [
        for (final t in tester.widgetList<Text>(find.byType(Text)))
          if (t.data != null && !nombres.contains(t.data)) t.data!,
      ]..sort();

      await mostrar(tester, cajon: false);
      final inicio = await textos();
      await abrirCajon(tester);
      final cajon = await textos();
      expect(find.byKey(const Key('app_$_yape')), findsOneWidget);

      nivel = 'oculta';
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      expect(await textos(), inicio, reason: 'inicio');
      await abrirCajon(tester);
      expect(find.byKey(const Key('app_$_yape')), findsNothing);
      expect(await textos(), cajon, reason: 'cajón');
    });

    testWidgets('Atrás no cierra la pantalla de inicio', (tester) async {
      await mostrar(tester, cajon: false);

      final puedeCerrar = await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();

      expect(puedeCerrar, isTrue); // Lo atendió PopScope, no el sistema.
      expect(find.byKey(const Key('buscar_app')), findsNothing, reason: 'ni abre el cajón');
      expect(find.byType(LauncherPantalla), findsOneWidget);
    });
  });
}

/// Sale del launcher y vuelve en medio de una lectura o una escritura, una vez.
class _LauncherQueSale extends Launcher {
  _LauncherQueSale({required super.base});

  Future<void> Function()? alLeerForzado;
  Future<void> Function()? alConfirmar;
  Future<void> Function()? alAbrir;
  Future<void> Function()? alAbrirConPin;
  Future<void> Function()? alForzar;
  int confirmadas = 0;

  static Future<void> _una(Future<void> Function()? f) async => await f?.call();

  @override
  Future<NivelProteccion?> nivelForzado() async {
    final f = alLeerForzado;
    alLeerForzado = null;
    await _una(f);
    return super.nivelForzado();
  }

  @override
  Future<void> confirmar(Apertura apertura, {required bool fuiYo}) async {
    await super.confirmar(apertura, fuiYo: fuiYo);
    confirmadas++;
    final f = alConfirmar;
    alConfirmar = null;
    await _una(f);
  }

  @override
  Future<void> forzarNivel(NivelProteccion? nivel) async {
    final f = alForzar;
    alForzar = null;
    await _una(f);
    await super.forzarNivel(nivel);
  }

  @override
  Future<Apertura> abrir(AppDelLauncher app) async {
    final apertura = await super.abrir(app);
    final f = alAbrir;
    alAbrir = null;
    await _una(f);
    return apertura;
  }

  @override
  Future<bool> abrirConPin(AppDelLauncher app) async {
    final abierta = await super.abrirConPin(app);
    final f = alAbrirConPin;
    alAbrirConPin = null;
    await _una(f);
    return abierta;
  }
}

/// Un PIN que tarda en verificarse, como la base de un celular lento.
class _PinQueTardaEnVerificar extends PinLauncher {
  _PinQueTardaEnVerificar({required super.base, required this.puerta}) : super(iteraciones: 10);

  final Future<void> puerta;
  int verificaciones = 0;

  @override
  Future<ResultadoPin> verificar(String pin) async {
    verificaciones++;
    await puerta;
    return super.verificar(pin);
  }
}

/// Un PIN que tarda en guardarse, como la base de un celular lento.
class _PinQueTardaEnGuardar extends PinLauncher {
  _PinQueTardaEnGuardar({required super.base, required this.puerta}) : super(iteraciones: 10);

  final Future<void> puerta;

  @override
  Future<void> definir(String pin) async {
    await puerta;
    await super.definir(pin);
  }
}

/// Un PIN que tarda en decir si existe, como la base al arrancar.
class _PinQueEspera extends PinLauncher {
  _PinQueEspera({required super.base, required this.puerta}) : super(iteraciones: 10);

  final Future<void> puerta;

  @override
  Future<bool> tienePin() async {
    await puerta;
    return super.tienePin();
  }
}

class _PinConErrorDeLectura extends PinLauncher {
  _PinConErrorDeLectura({required super.base}) : super(iteraciones: 10);

  bool falla = true;
  int lecturas = 0;
  Future<void>? espera;

  @override
  Future<bool> tienePin() async {
    lecturas++;
    if (espera case final puerta?) await puerta;
    if (falla) throw StateError('Lectura de prueba');
    return super.tienePin();
  }
}

/// Sale del launcher y vuelve mientras Ajustes lee el estado, una sola vez.
class _LauncherQueSaleAlLeer extends Launcher {
  _LauncherQueSaleAlLeer({required super.base});

  Future<void> Function()? alLeer;
  int leidas = 0;

  @override
  Future<bool> tieneModelo() async {
    leidas++;
    final f = alLeer;
    alLeer = null;
    await f?.call();
    return super.tieneModelo();
  }
}

/// Un registro que no puede guardar (outbox lleno, disco).
class _RegistroQueFalla extends RegistroRiesgo {
  _RegistroQueFalla(BaseLocal base) : super(base: base);

  @override
  Future<String?> evaluado(EvaluacionLauncher e, {ModoProteccion modo = ModoProteccion.activo}) =>
      Future.error(StateError('outbox lleno'));

  @override
  Future<void> confirmado(
    String eventoRiesgoId, {
    required bool fuiYo,
    required Duration espera,
    DateTime? evaluadaEn,
  }) => Future.error(StateError('disco lleno'));
}

/// Guarda la evaluación, pero no la respuesta.
class _RegistroQueSoloEvalua extends RegistroRiesgo {
  _RegistroQueSoloEvalua(BaseLocal base) : super(base: base);

  @override
  Future<void> confirmado(
    String eventoRiesgoId, {
    required bool fuiYo,
    required Duration espera,
    DateTime? evaluadaEn,
  }) => Future.error(StateError('disco lleno'));
}

/// Siempre el mismo uuid: la segunda inserción en el outbox choca (UNIQUE).
class _UuidFijo extends Uuid {
  @override
  String v4({Map<String, dynamic>? options, V4Options? config}) => '11111111-2222-4333-8444-555555555555';
}
