import 'dart:developer' as dev;

import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../core/config.dart';
import '../core/entorno.dart';
import '../datos/local/base_local.dart';
import '../datos/nativo/captura_nativa.dart';
import '../datos/remoto/catalogo_remoto.dart';
import '../datos/remoto/publicador_eventos.dart';
import '../datos/remoto/sesion_compartida.dart';
import '../datos/remoto/simulacros_remoto.dart';
import 'simulacros.dart';
import 'sincronizador.dart';

/// Canal por el que el worker sabe que Dart terminó. El otro lado es
/// `trabajo/SincronizacionDart.kt`.
const canalSegundoPlano = MethodChannel('pe.uni.contextapp/segundo_plano');

/// Lo ejecuta `CapturaPeriodicaWorker` cada 15 min en un motor de Flutter sin
/// pantalla, después de capturar. Sin esto, lo capturado solo se enviaría
/// cuando el participante abre la app, y la mayoría no la abre nunca.
///
/// `vm:entry-point`: el compilador no ve ninguna llamada a esta función desde
/// Dart y la quitaría de la APK de release sin esta marca.
@pragma('vm:entry-point')
Future<void> sincronizarEnSegundoPlano() async {
  WidgetsFlutterBinding.ensureInitialized();
  var enviados = 0;
  // Va al registro de Android con "Sincronización terminada" (dev.log no sale
  // en release): sin esto, un worker que no envía no dice por qué.
  var detalle = '';
  try {
    if (!Config.tieneSupabase) return;
    await Supabase.initialize(
      url: Config.supabaseUrl,
      publishableKey: Config.supabasePublishableKey,
      // Sin pantalla no hay enlaces que abrir ni ciclo de vida que seguir, y
      // la sesión la renueva SesionCompartida (ver ahí por qué).
      authOptions: FlutterAuthClientOptions(
        detectSessionInUri: false,
        autoRefreshToken: false,
        localStorage: AlmacenSesion.paraUrl(Config.supabaseUrl),
      ),
    );
    try {
      await SesionCompartida().alDia();
    } catch (e) {
      detalle = 'sesión: ${e.runtimeType}: $e';
    }
    if (Supabase.instance.client.auth.currentSession == null) {
      detalle = detalle.isEmpty ? 'sin sesión' : '$detalle (sin sesión)';
      return;
    }

    final captura = CapturaNativa();
    final entorno = await captura.entorno();
    final base = BaseLocal();
    try {
      final resultado = await Sincronizador(
        base: base,
        captura: captura,
        publicador: PublicadorEventos.supabase(base),
        descargarCatalogo: descargarCatalogo,
        entorno: entorno,
        // Cierra en Supabase el simulacro olvidado aunque nadie abra la app.
        simulacros: Simulacros(base: base, remoto: SimulacrosSupabase()),
        // El worker ya capturó justo antes de despertar a Dart.
      ).sincronizar(capturarAntes: false);
      enviados = resultado.enviados;
      if (resultado.pendientes > 0) {
        detalle =
            '${detalle.isEmpty ? '' : '$detalle; '}${resultado.pendientes} pendientes'
            '${resultado.sinConexion ? ', sin conexión' : ', el servidor no aceptó'}';
      }
    } finally {
      await base.close();
    }
  } catch (e, pila) {
    detalle = '${e.runtimeType}: $e';
    dev.log(
      'Falló la sincronización en segundo plano',
      error: e,
      stackTrace: pila,
      name: 'ContextApp',
    );
  } finally {
    await canalSegundoPlano.invokeMethod<void>('terminado', {
      'enviados': enviados,
      'detalle': detalle,
    });
  }
}

extension on CapturaNativa {
  /// Sin pantalla no pasa por `main.dart` ni `main_dev.dart`: el flavor se
  /// pregunta al lado nativo, que lo sabe por el nombre del paquete.
  Future<Entorno> entorno() async =>
      (await infoCelular()).flavor == 'dev' ? Entorno.dev : Entorno.recoleccion;
}
