import 'dart:typed_data';

/// Qué hace el launcher al tocar una app (PLAN §10). Los nombres son los de
/// `PoliticaProteccion.kt`.
enum NivelProteccion {
  /// Se abre.
  normal,

  /// Se pide el PIN propio del launcher antes de abrirla.
  pin,

  /// No se muestra hasta que se ingrese el PIN.
  oculta;

  static NivelProteccion desdeNombre(String nombre) => values.byName(nombre);
}

/// Qué hace el launcher con lo que decide (`riesgo.evaluado.v1`, #66).
enum ModoProteccion {
  /// El launcher actúa: pide el PIN u oculta.
  activo,

  /// Solo registra lo que habría hecho (día 1 de la prueba de campo).
  sombra,

  /// El dueño pausó la protección (decisión L).
  pausado,
}

/// Lo que devolvió el motor al evaluar una apertura
/// (`MotorLauncher.Evaluacion.aMapa`): lo que necesita `riesgo.evaluado.v1`.
class EvaluacionLauncher {
  const EvaluacionLauncher({
    required this.nivel,
    this.puntaje,
    this.modeloVersion,
    this.categoria = 'otro',
    this.actividad = 'desconocida',
    this.latitud,
    this.longitud,
    this.latenciaMs = 0,
    this.falla = false,
  });

  /// Hay un modelo del dueño y no se pudo usar (archivo dañado, ONNX que no
  /// carga, captura que falla). Se pide el PIN: abrir dejaría pasar a cualquiera
  /// justo cuando algo falla, y ocultar castigaría al dueño por un error técnico.
  /// Sin versión: no hay puntaje que enviar.
  static const conFalla = EvaluacionLauncher(nivel: NivelProteccion.pin, falla: true);

  factory EvaluacionLauncher.desdeMapa(Map<Object?, Object?> m) => EvaluacionLauncher(
    nivel: NivelProteccion.desdeNombre(m['nivel']! as String),
    puntaje: (m['puntaje'] as num?)?.toDouble(),
    modeloVersion: m['modeloVersion'] as String?,
    categoria: m['categoria'] as String? ?? 'otro',
    actividad: m['actividad'] as String? ?? 'desconocida',
    latitud: (m['latitud'] as num?)?.toDouble(),
    longitud: (m['longitud'] as num?)?.toDouble(),
    latenciaMs: (m['latenciaMs'] as num?)?.toInt() ?? 0,
    falla: m['falla'] as bool? ?? false,
  );

  final NivelProteccion nivel;

  /// Nulo si el modelo no dio un número finito (M4) o si no se corrió.
  final double? puntaje;

  /// La del modelo del dueño. Nula con el de demostración o con un nivel
  /// forzado: entonces no hay nada que enviar.
  final String? modeloVersion;
  final String categoria;
  final String actividad;
  final double? latitud;
  final double? longitud;
  final int latenciaMs;

  /// No se pudo evaluar con el modelo del dueño ([conFalla]).
  final bool falla;
}

/// Una apertura ya decidida. [eventoRiesgoId] es el del `riesgo.evaluado` que
/// se envió, o nulo si no se envió nada: sin él no hay «fui yo» que responder.
class Apertura {
  const Apertura(
    this.nivel, {
    this.eventoRiesgoId,
    this.evaluadaEn,
    this.falla = false,
    this.contada = false,
  });

  final NivelProteccion nivel;
  final String? eventoRiesgoId;
  final DateTime? evaluadaEn;

  /// Se pide el PIN porque el modelo falló, no porque el uso parezca ajeno.
  final bool falla;

  /// Entró en la tasa de PIN del día: un «no fui yo» la descuenta.
  final bool contada;
}

/// Una app en la pantalla del launcher.
class AppDelLauncher {
  const AppDelLauncher({
    required this.paquete,
    required this.nombre,
    required this.icono,
    required this.critica,
    this.categoria = 'otro',
  });

  final String paquete;
  final String nombre;

  /// PNG que dibuja Android; vacío si no se pudo leer.
  final Uint8List icono;

  /// Del catálogo o marcada por el dueño en «Mis apps críticas».
  final bool critica;

  /// La del catálogo o la de Android, como en la captura (`Catalogo.resolver`).
  final String categoria;
}
