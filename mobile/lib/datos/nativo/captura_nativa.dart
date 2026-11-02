import 'dart:convert';

import 'package:flutter/services.dart';

/// Un hecho que la captura nativa dejó en su buffer SQLite.
///
/// Todavía no es un evento: el sobre CloudEvents, la categoría del catálogo y
/// la decisión de enviar el paquete en claro o como *hash* se agregan en Dart
/// antes de pasarlo al outbox (PLAN §7.2).
class RegistroCapturado {
  const RegistroCapturado({
    required this.id,
    required this.tipo,
    required this.instante,
    required this.datos,
  });

  factory RegistroCapturado.desdeMapa(Map<Object?, Object?> mapa) => RegistroCapturado(
    id: (mapa['id']! as num).toInt(),
    tipo: mapa['tipo']! as String,
    instante: DateTime.fromMillisecondsSinceEpoch((mapa['instanteMs']! as num).toInt()),
    datos: jsonDecode(mapa['datos']! as String) as Map<String, Object?>,
  );

  /// Posición en el buffer nativo; sirve para confirmar hasta dónde se leyó.
  final int id;

  /// `sesion.iniciada`, `sesion.terminada` o `uso.registrado`.
  final String tipo;

  final DateTime instante;
  final Map<String, Object?> datos;
}

/// Estado de la captura nativa, para la pantalla de estado.
class EstadoCapturaNativa {
  const EstadoCapturaNativa({
    required this.activa,
    required this.pendientes,
    required this.consultadoHasta,
  });

  final bool activa;

  /// Registros en el buffer nativo que Dart todavía no pasó a su outbox.
  final int pendientes;

  /// Hasta dónde llegó la última consulta a `UsageStatsManager`. Nulo si nunca corrió.
  final DateTime? consultadoHasta;
}

/// Lo que el sistema dice de los ajustes que afectan la captura.
class EstadoSistema {
  const EstadoSistema({
    required this.permisoUso,
    required this.sinOptimizacionBateria,
    required this.exentaDePausa,
    this.permisoUbicacion = false,
    this.ubicacionSiempre = false,
    this.permisoActividad = false,
    this.ubicacionActiva = false,
    this.movimientoActivo = false,
    this.esXiaomi = false,
    this.autoencendido,
  });

  /// "Acceso a datos de uso" concedido.
  final bool permisoUso;

  /// La app está fuera de la optimización de batería: Android no la duerme.
  final bool sinOptimizacionBateria;

  /// "Pausar actividad si no se usa" desactivado. Nulo antes de Android 11.
  final bool? exentaDePausa;

  /// Ubicación concedida, al menos con la app abierta.
  final bool permisoUbicacion;

  /// "Permitir todo el tiempo": sin esto no hay muestras con la pantalla apagada.
  final bool ubicacionSiempre;

  /// Actividad física (quieto, a pie, en vehículo).
  final bool permisoActividad;

  /// El participante aceptó la ubicación y la captura está activa.
  final bool ubicacionActiva;

  /// El participante aceptó el movimiento y la captura está activa.
  final bool movimientoActivo;

  /// Xiaomi, Redmi o POCO (MIUI o HyperOS).
  final bool esXiaomi;

  /// «Autoencendido en segundo plano» de MIUI. Nulo si no es Xiaomi o si esta
  /// versión de MIUI no deja leerlo.
  final bool? autoencendido;
}

/// Pantallas de Ajustes que se pueden abrir desde la app.
enum AjusteSistema { uso, bateria, pausa, autoencendido }

/// Lado Dart de `canal/CapturaChannel.kt`. Los nombres de los métodos tienen que
/// coincidir en los dos archivos.
class CapturaNativa {
  CapturaNativa({MethodChannel? canal}) : _canal = canal ?? const MethodChannel(nombreCanal);

  static const nombreCanal = 'pe.uni.contextapp/captura';

  final MethodChannel _canal;

  /// "Acceso a datos de uso" concedido en Ajustes.
  Future<bool> tienePermisoUso() async =>
      await _canal.invokeMethod<bool>('tienePermisoUso') ?? false;

  /// Fabricante, modelo, API level y flavor. Nunca un identificador del aparato.
  Future<({String modelo, int versionAndroid, String flavor})> infoCelular() async {
    final mapa = await _canal.invokeMapMethod<String, Object?>('infoCelular') ?? const {};
    return (
      modelo: mapa['modelo'] as String? ?? 'desconocido',
      versionAndroid: (mapa['versionAndroid'] as num?)?.toInt() ?? 0,
      flavor: mapa['flavor'] as String? ?? 'recoleccion',
    );
  }

  Future<EstadoSistema> estadoSistema() async {
    final mapa = await _canal.invokeMapMethod<String, Object?>('estadoSistema') ?? const {};
    return EstadoSistema(
      permisoUso: mapa['permisoUso'] as bool? ?? false,
      sinOptimizacionBateria: mapa['sinOptimizacionBateria'] as bool? ?? false,
      exentaDePausa: mapa['exentaDePausa'] as bool?,
      permisoUbicacion: mapa['permisoUbicacion'] as bool? ?? false,
      ubicacionSiempre: mapa['ubicacionSiempre'] as bool? ?? false,
      permisoActividad: mapa['permisoActividad'] as bool? ?? false,
      ubicacionActiva: mapa['ubicacionActiva'] as bool? ?? false,
      movimientoActivo: mapa['movimientoActivo'] as bool? ?? false,
      esXiaomi: mapa['esXiaomi'] as bool? ?? false,
      autoencendido: mapa['autoencendido'] as bool?,
    );
  }

  /// Qué tipos de dato aceptó el participante, aparte del uso de apps. Sin
  /// consentimiento, la parte nativa no captura nada de ese tipo.
  Future<void> configurarTipos({required bool ubicacion, required bool movimiento}) => _canal
      .invokeMethod<void>('configurarTipos', {'ubicacion': ubicacion, 'movimiento': movimiento});

  /// Toma una muestra de ubicación ya (por ejemplo, al conceder el permiso).
  Future<bool> muestrearUbicacion() async =>
      await _canal.invokeMethod<bool>('muestrearUbicacion') ?? false;

  /// Las apps del cajón del celular, por nombre. Nunca salen del celular.
  Future<List<({String paquete, String nombre})>> appsLanzables() async {
    final lista = await _canal.invokeListMethod<Object?>('appsLanzables');
    return [
      for (final a in (lista ?? const []).cast<Map<Object?, Object?>>())
        (paquete: a['paquete']! as String, nombre: a['nombre']! as String),
    ];
  }

  /// Abre [url] en el navegador del celular.
  Future<void> abrirEnlace(String url) => _canal.invokeMethod<void>('abrirEnlace', {'url': url});

  Future<void> abrirAjustes(AjusteSistema ajuste) =>
      _canal.invokeMethod<void>('abrirAjustes', {'destino': ajuste.name});

  /// Abre la pantalla de Ajustes donde el participante concede el acceso.
  Future<void> abrirAjustesUso() => _canal.invokeMethod<void>('abrirAjustesUso');

  /// Empieza a capturar desde ahora. Solo después del consentimiento de uso de apps.
  Future<void> activar() => _canal.invokeMethod<void>('activar');

  /// Detiene la captura y cierra la sesión abierta. Al reactivar, no se recupera lo pausado.
  Future<void> pausar() => _canal.invokeMethod<void>('pausar');

  /// Corre un lote ya, sin esperar al worker. Devuelve cuántos registros dejó.
  Future<int> capturarAhora() async => await _canal.invokeMethod<int>('capturarAhora') ?? 0;

  Future<EstadoCapturaNativa> estado() async {
    final mapa = await _canal.invokeMapMethod<String, Object?>('estado') ?? const {};
    final hasta = (mapa['consultadoHastaMs'] as num?)?.toInt() ?? 0;
    return EstadoCapturaNativa(
      activa: mapa['activa'] as bool? ?? false,
      pendientes: (mapa['pendientes'] as num?)?.toInt() ?? 0,
      consultadoHasta: hasta > 0 ? DateTime.fromMillisecondsSinceEpoch(hasta) : null,
    );
  }

  /// Los registros más antiguos primero.
  Future<List<RegistroCapturado>> leerPendientes({int limite = 200}) async {
    final lista = await _canal.invokeListMethod<Object?>('leerPendientes', {'limite': limite});
    return [
      for (final r in lista ?? const []) RegistroCapturado.desdeMapa(r! as Map<Object?, Object?>),
    ];
  }

  /// Borra del buffer nativo todo hasta [hastaId], ya guardado en el outbox de Dart.
  Future<void> confirmar(int hastaId) =>
      _canal.invokeMethod<void>('confirmar', {'hastaId': hastaId});

  /// Retirarse del estudio: detiene la captura y borra el buffer nativo.
  Future<void> vaciar() => _canal.invokeMethod<void>('vaciar');
}
