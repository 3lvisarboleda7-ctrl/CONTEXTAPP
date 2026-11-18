import 'package:flutter/material.dart';

import '../core/config.dart';
import '../core/entorno.dart';
import '../datos/local/base_local.dart';
import '../datos/nativo/captura_nativa.dart';
import '../datos/remoto/actualizaciones.dart';
import '../datos/remoto/catalogo_remoto.dart';
import '../datos/remoto/participantes.dart';
import '../datos/remoto/publicador_eventos.dart';
import '../datos/remoto/sesion_compartida.dart';
import '../datos/remoto/simulacros_remoto.dart';
import '../servicios/actualizacion_en_app.dart';
import '../servicios/onboarding.dart';
import '../servicios/privacidad.dart';
import 'arranque.dart';
import '../servicios/simulacros.dart';
import '../servicios/sincronizador.dart';
import '../ui/comun/con_aviso_actualizacion.dart';
import '../ui/comun/tema.dart';
import '../ui/onboarding/flujo_inicio.dart';

// Lo llama el worker desde Kotlin (`trabajo/SincronizacionDart.kt`), no Dart.
// Sin esta referencia el compilador deja fuera la biblioteca y el motor sin
// pantalla no la encuentra: "Dart_LookupLibrary: library not found".
export '../servicios/segundo_plano.dart' show sincronizarEnSegundoPlano;

Future<void> arrancar(Entorno entorno) async {
  WidgetsFlutterBinding.ensureInitialized();
  // Solo dev: registro de la sesión y actualizar dentro de la app.
  final arranque = Arranque.pantalla(entorno);
  // Sin configuración la app arranca igual y lo dice en pantalla, en vez de
  // cerrarse: un `flutter run` sin env.json es el error más probable en local.
  if (Config.tieneSupabase) await arranque.iniciarSupabase();
  runApp(
    ContextApp(
      entorno: entorno,
      inicio: Config.tieneSupabase ? _flujo(entorno) : null,
      comprobarActualizacion: Config.tieneSupabase ? Actualizaciones().comprobar : null,
      actualizarEnApp: arranque.actualizarEnApp,
    ),
  );
}

/// Se arma una sola vez: la base local no debe abrirse dos veces.
Widget _flujo(Entorno entorno) {
  final captura = CapturaNativa();
  final base = BaseLocal();
  final participantes = ParticipantesSupabase();
  return FlujoInicio(
    onboarding: Onboarding(
      participantes: participantes,
      captura: captura,
      entorno: entorno,
      base: base,
    ),
    sincronizador: Sincronizador(
      base: base,
      captura: captura,
      publicador: PublicadorEventos.supabase(base),
      descargarCatalogo: descargarCatalogo,
      entorno: entorno,
      prepararSesion: SesionCompartida().alDia,
      simulacros: Simulacros(base: base, remoto: SimulacrosSupabase()),
    ),
    privacidad: Privacidad(participantes: participantes, captura: captura, base: base),
  );
}

/// Una sola para toda la vida de la app: los diálogos de actualización se
/// abren desde encima del Navigator (`builder`) y lo necesitan.
final _navegador = GlobalKey<NavigatorState>();

class ContextApp extends StatelessWidget {
  const ContextApp({
    super.key,
    required this.entorno,
    this.inicio,
    this.comprobarActualizacion,
    this.actualizarEnApp,
  });

  final Entorno entorno;

  /// Nulo si la APK se compiló sin Supabase.
  final Widget? inicio;

  /// Nulo sin Supabase: no hay `app_config` que consultar.
  final Future<ActualizacionDisponible?> Function()? comprobarActualizacion;

  /// Solo dev: descargar e instalar sin salir de la app. Nulo en recolección,
  /// que abre la APK en el navegador.
  final ActualizacionEnApp? actualizarEnApp;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'ContextApp',
      navigatorKey: _navegador,
      // La cinta "DEBUG" ocuparía la misma esquina que la cinta DEV.
      debugShowCheckedModeBanner: false,
      theme: temaContextApp(),
      // La cinta DEV distingue las dos apps instaladas en el mismo celular.
      builder: (context, child) {
        final comprobar = comprobarActualizacion;
        final conAviso = comprobar == null
            ? child!
            : ConAvisoActualizacion(
                comprobar: comprobar,
                abrir: CapturaNativa().abrirEnlace,
                enApp: actualizarEnApp,
                navegador: _navegador,
                child: child!,
              );
        return entorno == Entorno.dev
            ? Banner(message: 'DEV', location: BannerLocation.topEnd, child: conAviso)
            : conAviso;
      },
      home: inicio ?? const SinConfiguracion(),
    );
  }
}

/// Se muestra cuando la APK se compiló sin URL o sin clave de Supabase.
class SinConfiguracion extends StatelessWidget {
  const SinConfiguracion({super.key});

  @override
  Widget build(BuildContext context) {
    return const Scaffold(
      body: Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Text(
            'Falta la configuración de Supabase.\n\n'
            'En local: crear mobile/env.json y ejecutar con '
            '--dart-define-from-file=env.json (ver mobile/README.md).',
            textAlign: TextAlign.center,
          ),
        ),
      ),
    );
  }
}
