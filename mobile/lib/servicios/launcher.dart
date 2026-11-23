import 'dart:convert';

import '../datos/local/base_local.dart';
import '../datos/nativo/launcher_nativo.dart';
import '../dominio/modelos/catalogo.dart';
import '../dominio/modelos/launcher.dart';
import 'sincronizador.dart';

/// El launcher v2 (PLAN §10): lista las apps, agrupa las críticas y pregunta a
/// `PoliticaProteccion` antes de abrir cada una. Con nivel medio la pantalla
/// pide el PIN; con nivel alto las críticas ni se muestran hasta ingresarlo.
///
/// No usa la red: las críticas salen del catálogo que guardó la última
/// sincronización y de las marcadas solo en este celular. Una pantalla de
/// inicio no puede esperar a Supabase.
class Launcher {
  Launcher({required this.base, this.nativo = const LauncherNativo()});

  final BaseLocal base;
  final LauncherNativo nativo;

  /// Las de la última lista: el motor las usa también para las apps anteriores de la sesión.
  Map<String, String> _categorias = const {};
  Set<String> _paquetesCriticos = const {};

  /// Primero las críticas, después el resto; cada grupo por nombre.
  Future<List<AppDelLauncher>> apps() async {
    final catalogo = await _catalogo();
    final apps = [
      for (final a in await nativo.apps())
        AppDelLauncher(
          paquete: a.paquete,
          nombre: a.nombre,
          icono: a.icono,
          critica: _esCritica(catalogo, a.paquete),
          // Misma regla que la captura: el catálogo, o la categoría de Android.
          categoria: catalogo.apps[a.paquete]?.categoria ?? categoriaDesdeAndroid(a.categoriaAndroid),
        ),
    ];
    // Con todo el catálogo: una app anterior de la sesión puede no estar en el
    // cajón (sin ícono o instalada después) y la captura la resolvería igual.
    _categorias = {
      for (final MapEntry(:key, :value) in catalogo.apps.entries) key: value.categoria,
      for (final a in apps) a.paquete: a.categoria,
    };
    _paquetesCriticos = {
      for (final MapEntry(:key, :value) in catalogo.apps.entries)
        if (value.esCritica) key,
      ...catalogo.criticasPropias,
      for (final a in apps.where((a) => a.critica)) a.paquete,
    };
    return [...apps.where((a) => a.critica), ...apps.where((a) => !a.critica)];
  }

  /// Lo que la política decide para [app] ahora. Si hay un nivel forzado para
  /// pruebas, vale para las críticas: las demás se abren siempre.
  Future<NivelProteccion> evaluar(AppDelLauncher app) async {
    final forzado = app.critica ? await nivelForzado() : null;
    return forzado ??
        await nativo.evaluar(
          app.paquete,
          critica: app.critica,
          categorias: _categorias,
          criticas: _paquetesCriticos,
        );
  }

  /// La abre si la política lo permite y devuelve lo que decidió. Con otro
  /// nivel no la abre: la pantalla pide el PIN y llama a [abrirConPin].
  Future<NivelProteccion> abrir(AppDelLauncher app) async {
    final nivel = await evaluar(app);
    if (nivel == NivelProteccion.normal) await nativo.abrir(app.paquete);
    return nivel;
  }

  /// Después de un PIN correcto: sin volver a preguntar a la política.
  Future<bool> abrirConPin(AppDelLauncher app) => nativo.abrir(app.paquete);

  /// Los paquetes que hay que esconder ahora (nivel alto).
  Future<Set<String>> ocultas(List<AppDelLauncher> apps) async => {
    for (final app in apps.where((a) => a.critica))
      if (await evaluar(app) == NivelProteccion.oculta) app.paquete,
  };

  /// Solo para probar el PIN y el ocultamiento mientras `PoliticaProteccion`
  /// no tenga modelo (S8): fuerza el nivel de todas las críticas. Nulo vuelve
  /// a lo que diga la política.
  Future<NivelProteccion?> nivelForzado() async {
    final texto = await base.leerAjuste(claveNivelForzado);
    return texto == null ? null : NivelProteccion.desdeNombre(texto);
  }

  Future<void> forzarNivel(NivelProteccion? nivel) => nivel == null
      ? base.borrarAjuste(claveNivelForzado)
      : base.escribirAjuste(claveNivelForzado, nivel.name);

  static const claveNivelForzado = 'launcher_nivel_forzado';

  /// El que guardó la última sincronización, con las críticas marcadas solo aquí.
  Future<Catalogo> _catalogo() async {
    final guardado = await base.leerAjuste(Sincronizador.claveCatalogo);
    final locales = await base.leerAjuste(Sincronizador.claveCriticasLocales);
    final catalogo = guardado == null ? const Catalogo(apps: {}) : Catalogo.desdeJson(guardado);
    return locales == null
        ? catalogo
        : catalogo.conCriticas({...(jsonDecode(locales) as List<Object?>).cast<String>()});
  }

  static bool _esCritica(Catalogo catalogo, String paquete) =>
      (catalogo.apps[paquete]?.esCritica ?? false) || catalogo.criticasPropias.contains(paquete);
}
