import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:supabase_flutter/supabase_flutter.dart';

import 'package:contextapp/app/app.dart';
import 'package:contextapp/app/arranque.dart';
import 'package:contextapp/core/config.dart';
import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/datos/remoto/modelo_remoto.dart';
import 'package:contextapp/datos/remoto/publicador_eventos.dart';
import 'package:contextapp/datos/remoto/registro_sesion.dart';
import 'package:contextapp/datos/remoto/sesion_compartida.dart';
import 'package:contextapp/datos/remoto/simulacros_remoto.dart';
import 'package:contextapp/dominio/modelos/catalogo.dart';
import 'package:contextapp/dominio/modelos/modelo_dueno.dart';
import 'package:contextapp/servicios/simulacros.dart';
import 'package:contextapp/servicios/sincronizador.dart';

/// Lo que recibió `Supabase.initialize`.
class _Inicio {
  String? url;
  String? clave;
  http.Client? httpClient;
  FlutterAuthClientOptions? opciones;
  var veces = 0;

  Future<void> call({
    required String url,
    required String clave,
    required http.Client? httpClient,
    required FlutterAuthClientOptions opciones,
  }) async {
    veces++;
    this.url = url;
    this.clave = clave;
    this.httpClient = httpClient;
    this.opciones = opciones;
  }
}

class _SimulacrosVacios implements SimulacrosRemoto {
  @override
  Future<String> abrir({required String escenario, required DateTime inicio}) => throw UnimplementedError();

  @override
  Future<void> cerrar({required String id, required DateTime fin}) => throw UnimplementedError();
}

class _RemotoVacio implements ModeloRemoto {
  var consultas = 0;

  @override
  Future<FichaModelo?> vigente() async {
    consultas++;
    return null;
  }

  @override
  Future<Uint8List> bajar(String ruta) => throw UnimplementedError();

  @override
  Future<bool> sigueSiendo(String participanteId) => throw UnimplementedError();
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late List<String?> impresas;
  late DebugPrintCallback original;

  // RegistroSesion escribe con debugPrint, que en la APK de release llega al
  // registro de Android: se captura para ver qué motor quedó anotado.
  setUp(() {
    impresas = [];
    original = debugPrint;
    debugPrint = (mensaje, {wrapWidth}) => impresas.add(mensaje);
  });

  tearDown(() {
    debugPrint = original;
    RegistroSesion.desactivar();
  });

  Future<void> prepararSesion() async {}

  Sincronizador sincronizador(Arranque a, ModeloRemoto remoto) {
    final base = BaseLocal(NativeDatabase.memory());
    addTearDown(base.close);
    return a.sincronizador(
      base: base,
      captura: CapturaNativa(),
      publicador: PublicadorEventos(base: base, enviar: (_) async {}),
      descargarCatalogo: () async => const Catalogo(apps: {}),
      simulacros: Simulacros(base: base, remoto: _SimulacrosVacios()),
      modeloRemoto: remoto,
      prepararSesion: prepararSesion,
    );
  }

  Future<_Inicio> iniciar(Arranque a) async {
    final inicio = _Inicio();
    await a.iniciarSupabase(url: 'https://ref.supabase.co', clave: 'sb_publishable_x', inicializar: inicio.call);
    return inicio;
  }

  for (final entorno in Entorno.values) {
    testWidgets('arrancar conecta el registro de pantalla y el instalador según $entorno', (
      tester,
    ) async {
      try {
        expect(Config.tieneSupabase, isFalse, reason: 'el arranque de prueba es local');
        await arrancar(entorno);
        await tester.pumpAndSettle();
        final app = tester.widget<ContextApp>(find.byType(ContextApp));
        final esDev = entorno == Entorno.dev;
        expect(app.entorno, entorno);
        expect(app.inicio, isNull);
        expect(app.comprobarActualizacion, isNull);
        expect(app.actualizarEnApp, esDev ? isNotNull : isNull);
        expect(RegistroSesion.activo, esDev);
        RegistroSesion.anotar('prueba');
        expect(impresas, esDev ? ['ContextApp.Sesion [pantalla] prueba'] : isEmpty);
        await tester.pumpWidget(const SizedBox());
      } finally {
        debugPrint = original;
      }
    });
  }

  group('recolección (la APK de los participantes)', () {
    for (final (nombre, crear) in [
      ('pantalla', Arranque.pantalla),
      ('segundo plano', Arranque.segundoPlano),
    ]) {
      test('no activa nada ($nombre)', () async {
        final a = crear(Entorno.recoleccion);
        expect(a.httpClient, isNull, reason: 'el cliente HTTP de siempre');
        expect(a.actualizarEnApp, isNull, reason: 'Actualizar abre el navegador');
        final remoto = _RemotoVacio();
        final s = sincronizador(a, remoto);
        expect(s.modeloDueno, isNull, reason: 'no hay launcher');
        expect(s.entorno, Entorno.recoleccion);
        expect(s.simulacros, isNotNull);
        expect(s.prepararSesion, same(prepararSesion));
        expect(RegistroSesion.activo, isFalse, reason: 'sin registro de la sesión');
        RegistroSesion.anotar('no debe salir');
        expect(impresas, isEmpty);

        final inicio = await iniciar(a);
        expect(inicio.veces, 1);
        expect(inicio.httpClient, isNull);
      });
    }
  });

  group('dev', () {
    test('la pantalla anota la sesión con su nombre y actualiza dentro de la app', () async {
      final a = Arranque.pantalla(Entorno.dev);
      expect(a.httpClient, isA<ClienteConRegistro>());
      expect(a.actualizarEnApp, isNotNull);
      RegistroSesion.anotar('hola');
      expect(impresas, ['ContextApp.Sesion [pantalla] hola'], reason: 'sale por debugPrint');

      final inicio = await iniciar(a);
      expect(inicio.httpClient, same(a.httpClient), reason: 'Supabase recibe el cliente que anota');
    });

    test('el segundo plano anota la sesión con su nombre y no actualiza', () async {
      final a = Arranque.segundoPlano(Entorno.dev);
      expect(a.httpClient, isA<ClienteConRegistro>());
      expect(a.actualizarEnApp, isNull, reason: 'sin pantalla no hay qué mostrar');
      RegistroSesion.anotar('hola');
      expect(impresas, ['ContextApp.Sesion [segundo plano] hola']);

      final inicio = await iniciar(a);
      expect(inicio.httpClient, same(a.httpClient));
    });
  });

  for (final (nombre, crear) in [
    ('pantalla', Arranque.pantalla),
    ('segundo plano', Arranque.segundoPlano),
  ]) {
    test('dev baja el modelo del dueño ($nombre)', () async {
      final remoto = _RemotoVacio();
      final s = sincronizador(crear(Entorno.dev), remoto);
      await s.modeloDueno!();
      expect(remoto.consultas, 1);
      expect(s.entorno, Entorno.dev);
    });
  }

  group('opciones de Supabase, iguales en los dos flavors', () {
    for (final entorno in Entorno.values) {
      test('$entorno: sin renovación automática y con la sesión en AlmacenSesion', () async {
        for (final a in [Arranque.pantalla(entorno), Arranque.segundoPlano(entorno)]) {
          final inicio = await iniciar(a);
          expect(inicio.url, 'https://ref.supabase.co');
          expect(inicio.clave, 'sb_publishable_x');
          final o = inicio.opciones!;
          expect(o.autoRefreshToken, isFalse, reason: 'la renueva SesionCompartida');
          expect(o.localStorage, isA<AlmacenSesion>());
          expect((o.localStorage! as AlmacenSesion).clave, 'sb-ref-auth-token');
          expect(o.detectSessionInUri, a.conPantalla, reason: 'sin pantalla no hay enlaces');
        }
      });
    }
  });
}
