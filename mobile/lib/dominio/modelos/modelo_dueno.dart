import 'dart:convert';
import 'dart:typed_data';

/// El modelo del dueño con sus archivos.
typedef ModeloBajado = ({FichaModelo ficha, Uint8List onnx, Uint8List? perfil});

/// La fila vigente de `modelos` (0008, 0022, 0025): qué modelo le toca al
/// dueño, sin los archivos. También es lo que se guarda en el celular, para
/// saber si lo bajado sigue siendo lo que dice el servidor.
class FichaModelo {
  const FichaModelo({
    required this.participanteId,
    required this.version,
    required this.grupo,
    required this.umbralMedio,
    required this.umbralAlto,
    required this.rutaOnnx,
    required this.sha256,
    this.rutaPerfil,
    this.sha256Perfil,
  });

  factory FichaModelo.desdeMapa(Map<String, Object?> m) => FichaModelo(
    participanteId: m['participante_id']! as String,
    version: m['version']! as String,
    grupo: m['grupo_variables']! as String,
    umbralMedio: (m['umbral_medio']! as num).toDouble(),
    umbralAlto: (m['umbral_alto']! as num).toDouble(),
    rutaOnnx: m['ruta_onnx']! as String,
    sha256: m['sha256']! as String,
    rutaPerfil: m['ruta_perfil'] as String?,
    sha256Perfil: m['sha256_perfil'] as String?,
  );

  factory FichaModelo.desdeJson(String texto) =>
      FichaModelo.desdeMapa((jsonDecode(texto) as Map<Object?, Object?>).cast());

  /// Las columnas que se piden a la tabla, con los mismos nombres del mapa.
  static const columnas =
      'participante_id, version, grupo_variables, umbral_medio, umbral_alto, '
      'ruta_onnx, sha256, ruta_perfil, sha256_perfil';

  final String participanteId;
  final String version;

  /// T, LT o LTM.
  final String grupo;

  /// Percentiles 95 y 99 de los puntajes del dueño, en la escala del modelo.
  final double umbralMedio;
  final double umbralAlto;

  final String rutaOnnx;
  final String sha256;
  final String? rutaPerfil;
  final String? sha256Perfil;

  String aJson() => jsonEncode({
    'participante_id': participanteId,
    'version': version,
    'grupo_variables': grupo,
    'umbral_medio': umbralMedio,
    'umbral_alto': umbralAlto,
    'ruta_onnx': rutaOnnx,
    'sha256': sha256,
    'ruta_perfil': rutaPerfil,
    'sha256_perfil': sha256Perfil,
  });

  /// Cambia si cambia cualquier cosa que decide: también una recalibración,
  /// que conserva la versión y los archivos y solo mueve los umbrales.
  String get id => aJson();

  /// LT y LTM usan el perfil del dueño; sin él, las variables de ubicación
  /// dirían «lejos de sus lugares» y el PIN saldría de más (#172).
  bool get usaPerfil => grupo != 'T';

  /// Nulo si se puede usar; si no, por qué no. El servidor ya lo exige
  /// (contrato del manifiesto); aquí es la última barrera antes de decidir.
  String? get problema {
    if (!const {'T', 'LT', 'LTM'}.contains(grupo)) return 'grupo desconocido';
    if (version.trim().isEmpty || version.runes.length > 40) return 'versión inválida';
    if (!umbralMedio.isFinite || !umbralAlto.isFinite || umbralAlto < umbralMedio) {
      return 'umbrales inválidos';
    }
    if (usaPerfil && (rutaPerfil == null || sha256Perfil == null)) {
      return 'falta el perfil del dueño';
    }
    return null;
  }
}
