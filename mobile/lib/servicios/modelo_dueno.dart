import 'dart:convert';

import 'package:crypto/crypto.dart' as crypto;
import 'package:uuid/uuid.dart';

import '../datos/local/base_local.dart';
import '../datos/remoto/modelo_remoto.dart';
import '../dominio/modelos/modelo_dueno.dart';

/// Baja el modelo y el perfil del dueño y los deja en la base local, donde los
/// lee el launcher (#172). Solo en dev, como el launcher.
///
/// Van en `ajustes` y no en archivos sueltos a propósito: se escriben en una
/// transacción (nunca un modelo nuevo con el perfil del anterior) y
/// [BaseLocal.vaciar] se los lleva al retirarse o al cerrar la sesión. El
/// perfil son coordenadas del dueño.
class ModeloDueno {
  ModeloDueno({
    required this.base,
    this.remoto,
    this.uuid = const Uuid(),
    this.limiteConsulta = const Duration(seconds: 10),
    this.limiteArchivos = const Duration(seconds: 40),
  });

  final BaseLocal base;

  /// Nulo en el launcher, que no usa la red: solo lee lo guardado.
  final ModeloRemoto? remoto;
  final Uuid uuid;

  /// El worker corta a los 90 s y antes envía lo capturado: una red que no
  /// contesta no puede quedarse con todo ese tiempo.
  final Duration limiteConsulta;

  /// Para los dos archivos juntos.
  final Duration limiteArchivos;

  /// Lo más que puede tardar [alDia]: dos consultas y los archivos.
  Duration get peorCaso => limiteConsulta * 2 + limiteArchivos;

  static const claveFicha = 'modelo_dueno_ficha';
  static const claveOnnx = 'modelo_dueno_onnx';
  static const clavePerfil = 'modelo_dueno_perfil';
  static const claveDescarga = 'modelo_dueno_descarga';

  /// Deja guardado el modelo que dice el servidor. Si algo no cuadra (sin red,
  /// un archivo que no coincide con su huella) conserva el que había y lanza:
  /// la próxima sincronización lo reintenta.
  ///
  /// Lo guardado se comprueba siempre contra las huellas del servidor, no
  /// contra la ficha local: si se dañó o no se entiende, se repone solo.
  Future<void> alDia() async {
    final remoto = this.remoto!;
    // Si entretanto cierran la sesión o se retiran, `vaciar` borra esta marca
    // y lo bajado se descarta: no queda el perfil de quien ya no está.
    final marca = uuid.v4();
    await base.escribirAjuste(claveDescarga, marca);
    try {
      await _alDia(remoto, marca);
    } finally {
      await _siSigue(marca, () => base.borrarAjuste(claveDescarga));
    }
  }

  Future<void> _alDia(ModeloRemoto remoto, String marca) async {
    final ficha = await remoto.vigente().timeout(limiteConsulta);
    if (ficha == null) return _siSigue(marca, borrar);
    final problema = ficha.problema;
    if (problema != null) throw ModeloInvalido(problema);

    var cambia = await base.leerAjuste(claveFicha) != ficha.aJson();
    Future<String> archivo(String ruta, String sha, String clave) async {
      final guardado = await base.leerAjuste(clave);
      if (guardado != null && _coincide(guardado, sha)) return guardado;
      cambia = true;
      final bytes = await remoto.bajar(ruta);
      if (_huella(bytes) != sha) throw ModeloInvalido('un archivo no coincide con su huella');
      return base64Encode(bytes);
    }

    Future<(String, String?)> archivos() async => (
      await archivo(ficha.rutaOnnx, ficha.sha256, claveOnnx),
      ficha.usaPerfil ? await archivo(ficha.rutaPerfil!, ficha.sha256Perfil!, clavePerfil) : null,
    );
    final (onnx, perfil) = await archivos().timeout(limiteArchivos);
    if (!cambia) return;
    // La otra mitad de la marca: cerrar la sesión vacía la base y después avisa
    // al servidor, y una descarga que empiece entre las dos cosas la tendría.
    if (!await remoto.sigueSiendo(ficha.participanteId).timeout(limiteConsulta)) return;

    await _siSigue(marca, () async {
      await base.escribirAjuste(claveOnnx, onnx);
      perfil == null
          ? await base.borrarAjuste(clavePerfil)
          : await base.escribirAjuste(clavePerfil, perfil);
      await base.escribirAjuste(claveFicha, ficha.aJson());
    });
  }

  /// Solo si nadie vació la base ni empezó otra descarga desde [marca].
  Future<void> _siSigue(String marca, Future<void> Function() hacer) => base.transaction(() async {
    if (await base.leerAjuste(claveDescarga) == marca) await hacer();
  });

  static bool _coincide(String enBase64, String sha) {
    try {
      return _huella(base64Decode(enBase64)) == sha;
    } on FormatException {
      return false;
    }
  }

  Future<FichaModelo?> fichaGuardada() async {
    final texto = await base.leerAjuste(claveFicha);
    return texto == null ? null : FichaModelo.desdeJson(texto);
  }

  /// Lo guardado, de una sola lectura: la ficha y los archivos son del mismo
  /// modelo. Nulo si no hay ninguno.
  Future<ModeloBajado?> leer() => base.transaction(() async {
    final ficha = await fichaGuardada();
    if (ficha == null) return null;
    final onnx = await base.leerAjuste(claveOnnx);
    final perfil = ficha.usaPerfil ? await base.leerAjuste(clavePerfil) : null;
    if (onnx == null || (ficha.usaPerfil && perfil == null)) {
      throw ModeloInvalido('el modelo guardado está incompleto');
    }
    return (
      ficha: ficha,
      onnx: base64Decode(onnx),
      perfil: perfil == null ? null : base64Decode(perfil),
    );
  });

  Future<void> borrar() => base.transaction(() async {
    for (final clave in const [claveFicha, claveOnnx, clavePerfil, claveDescarga]) {
      await base.borrarAjuste(clave);
    }
  });

  static String _huella(List<int> bytes) => crypto.sha256.convert(bytes).toString();
}

/// El modelo no se puede usar. El motivo no lleva rutas ni coordenadas.
class ModeloInvalido implements Exception {
  ModeloInvalido(this.motivo);

  final String motivo;

  @override
  String toString() => 'ModeloInvalido: $motivo';
}
