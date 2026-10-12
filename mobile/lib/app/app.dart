import 'package:flutter/material.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../core/config.dart';
import '../core/entorno.dart';
import '../datos/nativo/captura_nativa.dart';
import '../datos/remoto/participantes.dart';
import '../servicios/onboarding.dart';
import '../ui/onboarding/flujo_inicio.dart';

Future<void> arrancar(Entorno entorno) async {
  WidgetsFlutterBinding.ensureInitialized();
  // Sin configuración la app arranca igual y lo dice en pantalla, en vez de
  // cerrarse: un `flutter run` sin env.json es el error más probable en local.
  if (Config.tieneSupabase) {
    await Supabase.initialize(
      url: Config.supabaseUrl,
      publishableKey: Config.supabasePublishableKey,
    );
  }
  runApp(ContextApp(entorno: entorno, configurada: Config.tieneSupabase));
}

class ContextApp extends StatelessWidget {
  const ContextApp({super.key, required this.entorno, this.configurada = false});

  final Entorno entorno;

  /// Si Supabase quedó inicializado en [arrancar].
  final bool configurada;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'ContextApp',
      // La cinta "DEBUG" ocuparía la misma esquina que la cinta DEV.
      debugShowCheckedModeBanner: false,
      theme: ThemeData(colorScheme: .fromSeed(seedColor: Colors.indigo)),
      // La cinta DEV distingue las dos apps instaladas en el mismo celular.
      builder: (context, child) => entorno == Entorno.dev
          ? Banner(message: 'DEV', location: BannerLocation.topEnd, child: child!)
          : child!,
      home: configurada
          ? FlujoInicio(
              onboarding: Onboarding(
                participantes: ParticipantesSupabase(),
                captura: CapturaNativa(),
                entorno: entorno,
              ),
            )
          : const SinConfiguracion(),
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
