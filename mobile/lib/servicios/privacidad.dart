import '../datos/local/base_local.dart';
import '../datos/nativo/captura_nativa.dart';
import '../datos/remoto/participantes.dart';
import '../dominio/modelos/consentimiento.dart';

/// Los derechos de CONSENTIMIENTO.md → Tus derechos: pausar, quitar un tipo de
/// dato, pedir una copia y retirarse.
class Privacidad {
  Privacidad({required this.participantes, required this.captura, required this.base});

  final Participantes participantes;
  final CapturaNativa captura;
  final BaseLocal base;

  /// Detiene la captura y cierra la sesión abierta. Lo ya capturado se sigue
  /// enviando; lo que pase durante la pausa no se recoge nunca.
  Future<void> pausar() => captura.pausar();

  /// Vuelve a capturar desde ahora, sin recuperar el tramo pausado.
  Future<void> reanudar() => captura.activar();

  Future<Map<TipoConsentimiento, String>> consentimientos() =>
      participantes.consentimientosVigentes();

  /// El de uso de apps no se cambia aquí: sin él no hay participación, y para
  /// eso está retirarse.
  Future<void> cambiarConsentimiento(TipoConsentimiento tipo, {required bool vigente}) {
    if (tipo.obligatorio) {
      throw ArgumentError('El consentimiento de ${tipo.titulo} no se revoca por separado');
    }
    return vigente ? participantes.otorgar(tipo) : participantes.revocar(tipo);
  }

  Future<Map<String, Object?>> copiaDeMisDatos() => participantes.exportarDatos();

  /// Primero el servidor: si no hay red, falla aquí y no se borra nada local,
  /// para que el participante pueda reintentar. Con el retiro registrado, el
  /// celular se vacía: buffer nativo, outbox y la sal del hash.
  Future<void> retirarse() async {
    await participantes.retirarse();
    await captura.vaciar();
    await base.vaciar();
    await participantes.cerrarSesion();
  }
}
