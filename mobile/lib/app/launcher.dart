import 'package:flutter/material.dart';

import '../datos/local/base_local.dart';
import '../datos/nativo/launcher_nativo.dart';
import '../servicios/launcher.dart';
import '../servicios/pin_launcher.dart';
import '../ui/comun/tema.dart';
import '../ui/launcher/launcher_pantalla.dart';

/// El launcher v2 en su propio motor (`LauncherActivity`, solo en dev). No
/// inicia Supabase: todo lo que necesita está en la base local, que comparte
/// con la app y con el worker (`shareAcrossIsolates`).
void arrancarLauncher() {
  WidgetsFlutterBinding.ensureInitialized();
  const nativo = LauncherNativo();
  final base = BaseLocal();
  runApp(
    MaterialApp(
      title: 'ContextApp',
      debugShowCheckedModeBanner: false,
      theme: temaContextApp(),
      builder: (context, child) =>
          Banner(message: 'DEV', location: BannerLocation.topEnd, child: child!),
      home: LauncherPantalla(
        launcher: Launcher(base: base, nativo: nativo),
        pin: PinLauncher(base: base),
        elegirInicio: nativo.elegirInicio,
      ),
    ),
  );
}
