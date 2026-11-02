import 'dart:convert';

import '../datos/local/base_local.dart';
import '../datos/nativo/launcher_nativo.dart';
import '../dominio/modelos/catalogo.dart';
import '../dominio/modelos/launcher.dart';
import 'sincronizador.dart';

/// El launcher v2 (PLAN §10), en esqueleto: lista las apps, agrupa las
/// críticas y pregunta a `PoliticaProteccion` antes de abrir cada una.
///
/// No usa la red: las críticas salen del catálogo que guardó la última
/// sincronización y de las marcadas solo en este celular. Una pantalla de
/// inicio no puede esperar a Supabase.
class Launcher {
  Launcher({required this.base, this.nativo = const LauncherNativo()});

  final BaseLocal base;
  final LauncherNativo nativo;

  /// Primero las críticas, después el resto; cada grupo por nombre.
  Future<List<AppDelLauncher>> apps() async {
    final criticas = await _criticas();
    final apps = [
      for (final a in await nativo.apps())
        AppDelLauncher(
          paquete: a.paquete,
          nombre: a.nombre,
          icono: a.icono,
          critica: criticas(a.paquete),
        ),
    ];
    return [...apps.where((a) => a.critica), ...apps.where((a) => !a.critica)];
  }

  /// La abre si la política lo permite. Devuelve lo que decidió la política;
  /// con el esqueleto, siempre [NivelProteccion.normal].
  Future<NivelProteccion> abrir(AppDelLauncher app) async {
    final nivel = await nativo.evaluar(app.paquete, critica: app.critica);
    if (nivel == NivelProteccion.normal) await nativo.abrir(app.paquete);
    return nivel;
  }

  Future<bool Function(String paquete)> _criticas() async {
    final guardado = await base.leerAjuste(Sincronizador.claveCatalogo);
    final locales = await base.leerAjuste(Sincronizador.claveCriticasLocales);
    var catalogo = guardado == null ? const Catalogo(apps: {}) : Catalogo.desdeJson(guardado);
    if (locales != null) {
      catalogo = catalogo.conCriticas({...(jsonDecode(locales) as List<Object?>).cast<String>()});
    }
    return (paquete) =>
        (catalogo.apps[paquete]?.esCritica ?? false) || catalogo.criticasPropias.contains(paquete);
  }
}
