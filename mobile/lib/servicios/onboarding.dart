import '../core/entorno.dart';
import '../datos/nativo/captura_nativa.dart';
import '../datos/remoto/participantes.dart';
import '../dominio/modelos/consentimiento.dart';
import '../dominio/modelos/perfil.dart';

enum PasoOnboarding { login, retirado, consentimiento, perfil, permisoUso, listo }

/// Decide qué le falta al participante y ejecuta cada paso (PLAN §14.1, S5).
///
/// El paso se recalcula siempre desde Supabase y el sistema, nunca se guarda en
/// el celular: si el participante reinstala, cambia de versión del texto o
/// revoca el permiso en Ajustes, la app vuelve al paso que corresponde.
class Onboarding {
  Onboarding({required this.participantes, required this.captura, required this.entorno});

  final Participantes participantes;
  final CapturaNativa captura;
  final Entorno entorno;

  Future<PasoOnboarding> siguientePaso() async {
    try {
      await participantes.prepararSesion();
    } catch (_) {
      // Sin red y con la sesión vencida: se sigue con lo que hay.
    }
    if (!participantes.haySesion) return PasoOnboarding.login;
    // Retirarse cierra todos los consentimientos: sin este paso, la app
    // volvería a pedirlos como si fuera un participante nuevo.
    if (await participantes.retiradoEn() != null) return PasoOnboarding.retirado;

    final vigentes = await participantes.consentimientosVigentes();
    // Sin el de uso de apps con la versión actual del texto no se puede seguir.
    // Una versión anterior cuenta como no aceptada: hay que mostrar el texto nuevo.
    if (vigentes[TipoConsentimiento.usoApps] != versionConsentimiento) {
      return PasoOnboarding.consentimiento;
    }
    if (vigentes.containsKey(TipoConsentimiento.perfil) && !await participantes.tienePerfil()) {
      return PasoOnboarding.perfil;
    }
    if (!await captura.tienePermisoUso()) return PasoOnboarding.permisoUso;
    return PasoOnboarding.listo;
  }

  Future<void> iniciarSesion(String correo, String clave) async {
    await participantes.iniciarSesion(correo, clave);
    final celular = await captura.infoCelular();
    await participantes.describirCelular(
      modelo: celular.modelo,
      versionAndroid: celular.versionAndroid,
      flavor: entorno.name,
    );
  }

  /// Uno por tipo marcado. El de uso de apps va primero: es el que habilita todo lo demás.
  Future<void> aceptarConsentimientos(Set<TipoConsentimiento> tipos) async {
    if (!tipos.contains(TipoConsentimiento.usoApps)) {
      throw ArgumentError('Sin el consentimiento de uso de apps no se puede participar');
    }
    for (final tipo in TipoConsentimiento.values.where(tipos.contains)) {
      await participantes.otorgar(tipo);
    }
  }

  Future<void> guardarPerfil(Perfil perfil) => participantes.guardarPerfil(perfil);

  Future<void> abrirAjustesUso() => captura.abrirAjustesUso();

  /// Con todo listo, la captura arranca sola en `recoleccion`. En `dev` queda
  /// apagada hasta activarla a mano (PLAN §11, `Entorno.capturaPorDefecto`).
  /// Activarla de nuevo no hace nada: no reinicia el tramo pendiente.
  Future<void> alTerminar() async {
    if (entorno.capturaPorDefecto) await captura.activar();
  }
}
