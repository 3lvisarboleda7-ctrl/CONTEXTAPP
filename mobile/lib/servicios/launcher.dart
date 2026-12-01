import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/foundation.dart' show debugPrint, listEquals;

import '../datos/local/base_local.dart';
import '../datos/nativo/launcher_nativo.dart';
import '../dominio/modelos/catalogo.dart';
import '../dominio/modelos/launcher.dart';
import '../dominio/modelos/simulacro.dart';
import 'modelo_dueno.dart';
import 'proteccion.dart';
import 'registro_riesgo.dart';
import 'simulacros.dart';
import 'sincronizador.dart';

/// El launcher v2 (PLAN §10): lista las apps, agrupa las críticas y pregunta a
/// `PoliticaProteccion` antes de abrir cada una. Con nivel medio la pantalla
/// pide el PIN; con nivel alto las críticas ni se muestran hasta ingresarlo.
///
/// No usa la red: las críticas salen del catálogo que guardó la última
/// sincronización y de las marcadas solo en este celular. Una pantalla de
/// inicio no puede esperar a Supabase.
class Launcher {
  Launcher({
    required this.base,
    this.nativo = const LauncherNativo(),
    RegistroRiesgo? registro,
    ModeloDueno? modelo,
    Proteccion? proteccion,
  }) : registro = registro ?? RegistroRiesgo(base: base),
       modelo = modelo ?? ModeloDueno(base: base),
       proteccion = proteccion ?? Proteccion(base: base);

  final BaseLocal base;
  final LauncherNativo nativo;

  /// Deja en el outbox lo que decidió el launcher al tocar una app.
  final RegistroRiesgo registro;

  /// El que bajó la última sincronización: aquí solo se lee.
  final ModeloDueno modelo;

  /// Si actúa, solo observa o está en pausa.
  final Proteccion proteccion;

  /// El `id` del modelo que tiene cargado Android, o nulo.
  String? _cargado;

  /// El que no se pudo cargar: no se reintenta en cada toque (son megas), sino
  /// al volver al inicio, en [apps].
  String? _fallido;

  /// El motor falló al evaluar: se vuelve a cargar al volver al inicio.
  bool _recargar = false;

  /// Una carga a la vez.
  Future<void> _carga = Future.value();

  /// Las de la última lista: el motor las usa también para las apps anteriores de la sesión.
  Map<String, String> _categorias = const {};
  Set<String> _paquetesCriticos = const {};
  Map<String, Uint8List> _iconos = const {};

  Uint8List _icono(String paquete, Uint8List nuevo) {
    final anterior = _iconos[paquete];
    return anterior != null && listEquals(anterior, nuevo) ? anterior : nuevo;
  }

  /// Todas por nombre, en el orden en que las da Android, sin separar las
  /// críticas: quien tenga el celular en la mano no debe poder saber cuáles son.
  Future<List<AppDelLauncher>> apps() async {
    _fallido = null;
    if (_recargar) _cargado = null;
    _recargar = false;
    try {
      await proteccion.alDia();
    } catch (e) {
      // La captura no volvió a arrancar: se reintenta al volver al inicio.
      debugPrint('No se pudo cerrar la pausa (${e.runtimeType})');
    }
    final catalogo = await _catalogo();
    final apps = [
      for (final a in await nativo.apps())
        AppDelLauncher(
          paquete: a.paquete,
          nombre: a.nombre,
          icono: _icono(a.paquete, a.icono),
          critica: _esCritica(catalogo, a.paquete),
          // Misma regla que la captura: el catálogo, o la categoría de Android.
          categoria: catalogo.apps[a.paquete]?.categoria ?? categoriaDesdeAndroid(a.categoriaAndroid),
        ),
    ];
    _iconos = {for (final app in apps) app.paquete: app.icono};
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
    return apps;
  }

  /// Lo que la política decide para [app] ahora, sin registrar nada ni mirar el
  /// modo. Un nivel forzado para pruebas vale para las críticas.
  Future<NivelProteccion> evaluar(AppDelLauncher app) async =>
      (app.critica ? await nivelForzado() : null) ?? (await _evaluacion(app)).nivel;

  Future<EvaluacionLauncher> _evaluacion(AppDelLauncher app) async {
    // Una no crítica se abre siempre: ni siquiera hace falta el modelo.
    final id = app.critica ? await _modeloGuardado() : null;
    try {
      if (app.critica) await _cargar(id);
      final evaluacion = await nativo.evaluar(
        app.paquete,
        critica: app.critica,
        categorias: _categorias,
        criticas: _paquetesCriticos,
        modeloId: id,
      );
      if (evaluacion.falla) _recargar = true;
      return evaluacion;
    } catch (e) {
      if (id == null) rethrow;
      // Solo el tipo: el mensaje podría llevar parte del perfil.
      debugPrint('No se pudo evaluar con el modelo del dueño (${e.runtimeType})');
      return EvaluacionLauncher.conFalla;
    }
  }

  /// Una ficha que no se entiende también es un modelo que no se puede usar:
  /// devuelve un id que no carga, y la apertura pide el PIN.
  Future<String?> _modeloGuardado() async {
    try {
      return (await modelo.fichaGuardada())?.id;
    } catch (_) {
      return 'ilegible';
    }
  }

  /// Deja en Android el modelo [id] (nulo: ninguno). Se compara en cada
  /// apertura porque la sincronización puede cambiarlo con el launcher abierto.
  Future<void> _cargar(String? id) => _carga = _carga.catchError((_) {}).then((_) async {
    if (id == _cargado) return;
    if (id == null) return _quitar();
    if (id == _fallido) throw ModeloInvalido('no se pudo cargar');
    try {
      final bajado = await modelo.leer();
      if (bajado?.ficha.id != id) throw ModeloInvalido('cambió mientras se cargaba');
      // Si la carga falla, Android queda sin ninguno.
      _cargado = null;
      await nativo.cargarModelo(bajado);
      _cargado = id;
    } catch (_) {
      _fallido = id;
      rethrow;
    }
  });

  /// Sin modelo guardado el motor usa el de demostración, aunque este aviso no
  /// llegue: quitarlo es para no dejar el perfil en la memoria.
  Future<void> _quitar() async {
    _cargado = null;
    try {
      await nativo.cargarModelo(null);
    } catch (e) {
      debugPrint('No se pudo quitar el modelo del dueño (${e.runtimeType})');
    }
  }

  /// Una apertura: se evalúa, se registra (`riesgo.evaluado`, solo si hay
  /// modelo del dueño) y se abre si la política lo permite. Con otro nivel no
  /// la abre: la pantalla pide el PIN y llama a [abrirConPin].
  ///
  /// En sombra o en pausa se evalúa y se registra igual, y se abre siempre.
  /// Prestado no se evalúa nada.
  Future<Apertura> abrir(AppDelLauncher app) async {
    final estado = await proteccion.ahora();
    final forzado = app.critica ? await nivelForzado() : null;
    if (estado.pausa == TipoPausa.prestado) {
      await nativo.abrir(app.paquete);
      return const Apertura(NivelProteccion.normal);
    }
    // El nivel forzado actúa en cualquier modo: es para probar y para la demo.
    // No lleva versión de modelo, así que no se envía ni cuenta.
    final evaluacion = forzado == null ? await _evaluacion(app) : EvaluacionLauncher(nivel: forzado);
    final evaluadaEn = DateTime.now();
    final id = app.critica ? await _registrar(evaluacion, estado.modo) : null;
    final contada = app.critica && await _contar(evaluacion, evaluadaEn);
    final actua = forzado != null || estado.modo == ModoProteccion.activo;
    final nivel = actua ? evaluacion.nivel : NivelProteccion.normal;
    if (nivel == NivelProteccion.normal) await nativo.abrir(app.paquete);
    return Apertura(
      nivel,
      eventoRiesgoId: id,
      evaluadaEn: evaluadaEn,
      falla: actua && evaluacion.falla,
      contada: contada,
    );
  }

  /// En la tasa de PIN del dueño (decisión L: también en pausa). No la de un
  /// simulacro, que es de otra persona.
  Future<bool> _contar(EvaluacionLauncher evaluacion, DateTime instante) async {
    if (evaluacion.modeloVersion == null) return false;
    try {
      if (simulacroEn(await Simulacros.leer(base), instante) != null) return false;
      await proteccion.anotar(evaluacion.nivel, instante);
      return true;
    } catch (e) {
      debugPrint('No se pudo contar la evaluación (${e.runtimeType})');
      return false;
    }
  }

  /// Un fallo al guardar el evento (outbox, disco) no puede dejar sin abrir la
  /// app: se pierde el registro de esa apertura, no la apertura.
  Future<String?> _registrar(EvaluacionLauncher evaluacion, ModoProteccion modo) async {
    try {
      return await registro.evaluado(evaluacion, modo: modo);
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
      if (!fuiYo && apertura.contada) await proteccion.descontar(apertura.nivel, desde);
    } catch (e) {
      debugPrint('No se pudo descontar la evaluación (${e.runtimeType})');
    }
    try {
      await registro.confirmado(id, fuiYo: fuiYo, espera: DateTime.now().difference(desde), evaluadaEn: desde);
    } catch (e) {
      debugPrint('No se pudo registrar la respuesta (${e.runtimeType})');
    }
  }

  /// Después de un PIN correcto: sin volver a preguntar a la política.
  Future<bool> abrirConPin(AppDelLauncher app) => nativo.abrir(app.paquete);

  /// Los paquetes que hay que esconder ahora, sin registrar nada: no es una
  /// apertura. Fuera de activo no se esconde ninguna.
  ///
  /// Si una sola crítica sale en nivel alto se esconden todas (PLAN §10): el
  /// nivel alto dice que quien tiene el celular probablemente no es el dueño, y
  /// dejar a la vista las demás (Yape, el banco) se las dejaría a mano. Cada
  /// crítica puntúa distinto porque su categoría es una variable del modelo: el
  /// 01/12 se ocultó Gmail y Yape y BCP siguieron a la vista.
  Future<Set<String>> ocultas(List<AppDelLauncher> apps) async {
    final estado = await proteccion.ahora();
    if (estado.pausa == TipoPausa.prestado) return const {};
    final forzado = await nivelForzado();
    if (forzado == null && estado.modo != ModoProteccion.activo) return const {};
    final criticas = [...apps.where((a) => a.critica)];
    for (final app in criticas) {
      if (await evaluar(app) == NivelProteccion.oculta) return {for (final a in criticas) a.paquete};
    }
    return const {};
  }

  /// La fila de abajo, en orden. Solo en este celular: no va a Supabase ni al
  /// modelo, y se borra al retirarse. Se abren como cualquier otra, con [abrir].
  Future<List<String>> favoritos() async {
    final texto = await base.leerAjuste(claveFavoritos);
    if (texto == null) return const [];
    try {
      return [...{...(jsonDecode(texto) as List<Object?>).cast<String>()}.take(maximoFavoritos)];
    } catch (_) {
      // Una lista ilegible no puede dejar sin pantalla de inicio.
      return const [];
    }
  }

  /// La agrega al final o la quita. Falso si ya hay [maximoFavoritos]. Las que
  /// se desinstalaron ([apps] son las del celular) no ocupan lugar.
  Future<bool> alternarFavorito(String paquete, List<AppDelLauncher> apps) => base.transaction(() async {
    final instaladas = {for (final a in apps) a.paquete};
    final actuales = [...(await favoritos()).where(instaladas.contains)];
    if (!actuales.remove(paquete)) {
      if (actuales.length >= maximoFavoritos) return false;
      actuales.add(paquete);
    }
    await base.escribirAjuste(claveFavoritos, jsonEncode(actuales));
    return true;
  });

  static const claveFavoritos = 'launcher_favoritos';
  static const maximoFavoritos = 4;

  /// Si hay un modelo del dueño guardado: sin él no hay protección que anunciar.
  Future<bool> tieneModelo() async => await _modeloGuardado() != null;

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
