import '../core/entorno.dart';
import '../datos/nativo/captura_nativa.dart';
import '../datos/remoto/participantes.dart';
import '../dominio/modelos/consentimiento.dart';
import '../dominio/modelos/perfil.dart';

enum PasoOnboarding {
  login,
  retirado,
  consentimiento,
  perfil,
  permisoUso,
  permisoUbicacion,
  permisoMovimiento,
  listo,
}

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

  /// Los consentimientos del último cálculo; [alTerminar] los pasa a la captura.
  Map<TipoConsentimiento, String> _vigentes = const {};

  /// Pasos de permiso que el participante dejó para después ("Ahora no"). Solo
  /// en esta apertura de la app: la próxima vez se le vuelve a ofrecer, y
  /// mientras tanto el semáforo de la pantalla de estado lo muestra.
  final _omitidos = <PasoOnboarding>{};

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

    // Los permisos de ubicación y movimiento se piden solo a quien aceptó ese
    // tipo de dato: sin consentimiento no hace falta el permiso.
    final pideUbicacion = vigentes.containsKey(TipoConsentimiento.ubicacion);
    final pideMovimiento = vigentes.containsKey(TipoConsentimiento.movimiento);
    if (pideUbicacion || pideMovimiento) {
      final sistema = await captura.estadoSistema();
      if (pideUbicacion &&
          !sistema.ubicacionSiempre &&
          !_omitidos.contains(PasoOnboarding.permisoUbicacion)) {
        return PasoOnboarding.permisoUbicacion;
      }
      if (pideMovimiento &&
          !sistema.permisoActividad &&
          !_omitidos.contains(PasoOnboarding.permisoMovimiento)) {
        return PasoOnboarding.permisoMovimiento;
      }
    }
    _vigentes = vigentes;
    return PasoOnboarding.listo;
  }

  /// "Ahora no" en un paso de permiso.
  void omitir(PasoOnboarding paso) => _omitidos.add(paso);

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

  Future<bool> _recoleccionTerminada() async {
    try {
      return (await participantes.estadoRecoleccion().timeout(EstadoRecoleccion.limite)).terminada;
    } catch (_) {
      return false;
    }
  }

  /// Con todo listo, la captura arranca sola en `recoleccion`. En `dev` queda
  /// apagada hasta activarla a mano (PLAN §11, `Entorno.capturaPorDefecto`).
  /// Activarla de nuevo no hace nada: no reinicia el tramo pendiente.
  Future<void> alTerminar() async {
    await captura.configurarTipos(
      ubicacion: _vigentes.containsKey(TipoConsentimiento.ubicacion),
      movimiento: _vigentes.containsKey(TipoConsentimiento.movimiento),
    );
    if (!entorno.capturaPorDefecto) return;
    // Al abrir la app después del día 30, no se vuelve a capturar. Sin red (o si
    // el servidor no responde a tiempo) no se sabe: se activa, y el primer envío
    // que el servidor rechace la detiene.
    if (await _recoleccionTerminada()) {
      await captura.pausar();
    } else {
      await captura.activar();
    }
  }
}
