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

  /// Nulo sin red o si el servidor tarda más de [EstadoRecoleccion.limite]:
  /// la pantalla simplemente no lo muestra.
  Future<EstadoRecoleccion?> estadoRecoleccion() async {
    try {
      return await participantes.estadoRecoleccion().timeout(EstadoRecoleccion.limite);
    } catch (_) {
      return null;
    }
  }

  Future<Map<TipoConsentimiento, String>> consentimientos() =>
      participantes.consentimientosVigentes();

  /// El de uso de apps no se cambia aquí: sin él no hay participación, y para
  /// eso está retirarse.
  Future<void> cambiarConsentimiento(TipoConsentimiento tipo, {required bool vigente}) {
    if (tipo.obligatorio) {
      throw ArgumentError('El consentimiento de ${tipo.titulo} no se revoca por separado');
    }
    return _cambiar(tipo, vigente: vigente);
  }

  /// Quitar la ubicación o el movimiento detiene su captura en el celular en
  /// el acto, no recién en el próximo arranque.
  Future<void> _cambiar(TipoConsentimiento tipo, {required bool vigente}) async {
    vigente ? await participantes.otorgar(tipo) : await participantes.revocar(tipo);
    final vigentes = await participantes.consentimientosVigentes();
    await captura.configurarTipos(
      ubicacion: vigentes.containsKey(TipoConsentimiento.ubicacion),
      movimiento: vigentes.containsKey(TipoConsentimiento.movimiento),
    );
  }

  Future<Map<String, Object?>> copiaDeMisDatos() => participantes.exportarDatos();

  /// Solo existe en dev. Lo capturado pertenece a quien tenía la sesión: si
  /// quedara en el celular, la cuenta siguiente lo enviaría a su nombre y
  /// mezclaría los datos de dos personas. Se intenta enviar lo pendiente, se
  /// detiene la captura y se vacía lo local antes de cerrar la sesión.
  Future<void> cerrarSesion({required Future<void> Function() enviarPendiente}) async {
    try {
      await enviarPendiente();
    } catch (_) {
      // Sin red, lo pendiente se pierde: es dev y no hay a nombre de quién guardarlo.
    }
    await captura.vaciar();
    await base.vaciar();
    await participantes.cerrarSesion();
  }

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
