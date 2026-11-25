import 'package:http/http.dart' as http;
import 'package:supabase_flutter/supabase_flutter.dart';

import '../core/config.dart';
import '../core/entorno.dart';
import '../datos/local/base_local.dart';
import '../datos/nativo/captura_nativa.dart';
import '../datos/remoto/modelo_remoto.dart';
import '../datos/remoto/publicador_eventos.dart';
import '../datos/remoto/registro_sesion.dart';
import '../datos/remoto/sesion_compartida.dart';
import '../dominio/modelos/catalogo.dart';
import '../servicios/actualizacion_en_app.dart';
import '../servicios/modelo_dueno.dart';
import '../servicios/simulacros.dart';
import '../servicios/sincronizador.dart';

/// `Supabase.initialize` con los parámetros que usa la app; se reemplaza en
/// las pruebas para ver qué recibe.
typedef InicializarSupabase =
    Future<void> Function({
      required String url,
      required String clave,
      required http.Client? httpClient,
      required FlutterAuthClientOptions opciones,
    });

Future<void> _inicializarDeVerdad({
  required String url,
  required String clave,
  required http.Client? httpClient,
  required FlutterAuthClientOptions opciones,
}) => Supabase.initialize(url: url, publishableKey: clave, httpClient: httpClient, authOptions: opciones);

/// Lo que cada flavor activa al arrancar un motor de Flutter. Está aparte de
/// `app.dart` y `segundo_plano.dart` para poder probar que la APK de los
/// participantes (recolección) no activa nada de esto.
class Arranque {
  const Arranque._({
    required this.entorno,
    required this.conPantalla,
    this.httpClient,
    this.actualizarEnApp,
    this.bajaModelo = false,
  });

  final Entorno entorno;

  /// La app con su interfaz, o el motor sin pantalla del worker.
  final bool conPantalla;

  /// Para `Supabase.initialize`: nulo es el cliente de siempre.
  final http.Client? httpClient;

  /// Nulo: «Actualizar» abre la APK en el navegador.
  final ActualizacionEnApp? actualizarEnApp;

  /// Si cada sincronización baja el modelo del dueño. Solo en dev, que es donde
  /// hay launcher.
  final bool bajaModelo;

  /// El de los dos motores, armado en un solo lugar: el worker es el que
  /// sincroniza casi siempre, y que le falte algo que la app sí tiene no da error.
  Sincronizador sincronizador({
    required BaseLocal base,
    required CapturaNativa captura,
    required PublicadorEventos publicador,
    required Future<Catalogo> Function() descargarCatalogo,
    required Simulacros simulacros,
    Future<void> Function()? prepararSesion,
    ModeloRemoto? modeloRemoto,
  }) => Sincronizador(
    base: base,
    captura: captura,
    publicador: publicador,
    descargarCatalogo: descargarCatalogo,
    entorno: entorno,
    prepararSesion: prepararSesion,
    simulacros: simulacros,
    modeloDueno: bajaModelo
        ? () => ModeloDueno(base: base, remoto: modeloRemoto ?? ModeloSupabase()).alDia()
        : null,
  );

  /// La app con su interfaz (`app.dart`).
  factory Arranque.pantalla(Entorno entorno) => Arranque._para(entorno, conPantalla: true);

  /// El motor sin pantalla del worker (`segundo_plano.dart`).
  factory Arranque.segundoPlano(Entorno entorno) => Arranque._para(entorno, conPantalla: false);

  /// Solo dev: cada renovación de la sesión queda en el registro de Android
  /// (S16), y en la pantalla la versión nueva se descarga dentro de la app
  /// (el permiso de instalar solo está en `src/dev/AndroidManifest.xml`).
  /// El motor de segundo plano no muestra nada, así que no actualiza.
  factory Arranque._para(Entorno entorno, {required bool conPantalla}) {
    if (entorno != Entorno.dev) return Arranque._(entorno: entorno, conPantalla: conPantalla);
    RegistroSesion.activar(conPantalla ? 'pantalla' : 'segundo plano');
    return Arranque._(
      entorno: entorno,
      conPantalla: conPantalla,
      httpClient: ClienteConRegistro(),
      actualizarEnApp: conPantalla ? ActualizacionEnApp.nativa() : null,
      bajaModelo: true,
    );
  }

  /// Inicia Supabase. La sesión la renueva SesionCompartida en los dos
  /// motores, no un temporizador por motor (ver ahí por qué), y se guarda en
  /// [AlmacenSesion]. Sin pantalla no hay enlaces que abrir.
  Future<void> iniciarSupabase({
    String? url,
    String? clave,
    InicializarSupabase inicializar = _inicializarDeVerdad,
  }) {
    final u = url ?? Config.supabaseUrl;
    return inicializar(
      url: u,
      clave: clave ?? Config.supabasePublishableKey,
      httpClient: httpClient,
      opciones: FlutterAuthClientOptions(
        detectSessionInUri: conPantalla,
        autoRefreshToken: false,
        localStorage: AlmacenSesion.paraUrl(u),
      ),
    );
  }
}
