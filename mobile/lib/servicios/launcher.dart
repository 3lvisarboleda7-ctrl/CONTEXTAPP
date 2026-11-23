import 'dart:convert';

import 'package:flutter/foundation.dart' show debugPrint;

import '../datos/local/base_local.dart';
import '../datos/nativo/launcher_nativo.dart';
import '../dominio/modelos/catalogo.dart';
import '../dominio/modelos/launcher.dart';
import 'registro_riesgo.dart';
import 'sincronizador.dart';

/// El launcher v2 (PLAN §10): lista las apps, agrupa las críticas y pregunta a
/// `PoliticaProteccion` antes de abrir cada una. Con nivel medio la pantalla
/// pide el PIN; con nivel alto las críticas ni se muestran hasta ingresarlo.
///
/// No usa la red: las críticas salen del catálogo que guardó la última
/// sincronización y de las marcadas solo en este celular. Una pantalla de
/// inicio no puede esperar a Supabase.
class Launcher {
  Launcher({required this.base, this.nativo = const LauncherNativo(), RegistroRiesgo? registro})
    : registro = registro ?? RegistroRiesgo(base: base);

  final BaseLocal base;
  final LauncherNativo nativo;

  /// Deja en el outbox lo que decidió el launcher al tocar una app.
  final RegistroRiesgo registro;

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

  /// Lo que la política decide para [app] ahora, sin registrar nada: lo usa
  /// también [ocultas], que no es una apertura.
  Future<NivelProteccion> evaluar(AppDelLauncher app) async => (await _evaluacion(app)).nivel;

  /// Si hay un nivel forzado para pruebas, vale para las críticas (las demás
  /// se abren siempre) y no lleva versión de modelo: no se envía.
  Future<EvaluacionLauncher> _evaluacion(AppDelLauncher app) async {
    final forzado = app.critica ? await nivelForzado() : null;
    if (forzado != null) return EvaluacionLauncher(nivel: forzado);
    return nativo.evaluar(
      app.paquete,
      critica: app.critica,
      categorias: _categorias,
      criticas: _paquetesCriticos,
    );
  }

  /// Una apertura: se evalúa, se registra (`riesgo.evaluado`, solo si hay
  /// modelo del dueño) y se abre si la política lo permite. Con otro nivel no
  /// la abre: la pantalla pide el PIN y llama a [abrirConPin].
  Future<Apertura> abrir(AppDelLauncher app) async {
    final evaluacion = await _evaluacion(app);
    final evaluadaEn = DateTime.now();
    final id = app.critica ? await _registrar(evaluacion) : null;
    if (evaluacion.nivel == NivelProteccion.normal) await nativo.abrir(app.paquete);
    return Apertura(evaluacion.nivel, eventoRiesgoId: id, evaluadaEn: evaluadaEn);
  }

  /// Un fallo al guardar el evento (outbox, disco) no puede dejar sin abrir la
  /// app: se pierde el registro de esa apertura, no la apertura.
  Future<String?> _registrar(EvaluacionLauncher evaluacion) async {
    try {
      return await registro.evaluado(evaluacion);
    } catch (e) {
      // Solo el tipo: un error de SQLite trae el sobre entero, coordenadas incluidas.
      debugPrint('No se pudo registrar la evaluación (${e.runtimeType})');
      return null;
    }
  }

  /// La respuesta del dueño después del PIN (`riesgo.confirmado`). Sin
  /// `riesgo.evaluado` enviado no hay nada que responder.
  Future<void> confirmar(Apertura apertura, {required bool fuiYo}) async {
    final id = apertura.eventoRiesgoId;
    if (id == null) return;
    final desde = apertura.evaluadaEn ?? DateTime.now();
    // Igual que al evaluar: un fallo al guardar no deja la app sin abrir.
    try {
      await registro.confirmado(id, fuiYo: fuiYo, espera: DateTime.now().difference(desde), evaluadaEn: desde);
    } catch (e) {
      debugPrint('No se pudo registrar la respuesta (${e.runtimeType})');
    }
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
