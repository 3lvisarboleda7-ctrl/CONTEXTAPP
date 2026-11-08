import 'dart:convert';

import '../core/entorno.dart';
import '../core/errores.dart';
import '../datos/local/base_local.dart';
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

/// Lo que solo el servidor sabe del participante: con esto se decide si falta
/// el consentimiento o el perfil, o si se retiró.
class _LoQueDiceElServidor {
  const _LoQueDiceElServidor({
    required this.retirado,
    required this.vigentes,
    required this.tienePerfil,
  });

  final bool retirado;
  final Map<TipoConsentimiento, String> vigentes;
  final bool tienePerfil;
}

/// Decide qué le falta al participante y ejecuta cada paso (PLAN §14.1, S5).
///
/// El paso se recalcula siempre desde Supabase y el sistema: si el participante
/// reinstala, cambia de versión del texto o revoca el permiso en Ajustes, la app
/// vuelve al paso que corresponde.
///
/// Sin red, en cambio, usa lo último que dijo el servidor para esta misma
/// cuenta (#106): así quien ya participa ve su pantalla de estado sin
/// internet, en vez de «Sin conexión». Solo decide qué pantalla mostrar: el
/// servidor sigue rechazando lo que no corresponda. La primera vez, sin nada
/// recordado, hace falta red como siempre.
class Onboarding {
  Onboarding({
    required this.participantes,
    required this.captura,
    required this.entorno,
    this.base,
  });

  final Participantes participantes;
  final CapturaNativa captura;
  final Entorno entorno;

  /// Donde se recuerda la última respuesta del servidor. Nulo: no se recuerda.
  final BaseLocal? base;

  static const claveRecuerdo = 'onboarding_servidor';

  /// Cuánto se espera al servidor en cada consulta. Con señal mala no falla:
  /// se queda colgada hasta que Android corta la conexión.
  static const limite = EstadoRecoleccion.limite;

  /// Verdadero si el último [siguientePaso] usó lo recordado porque el
  /// servidor no contestó: la pantalla vuelve a preguntar cuando haya red.
  bool desdeRecuerdo = false;

  /// Los consentimientos del último cálculo; [alTerminar] los pasa a la captura.
  Map<TipoConsentimiento, String> _vigentes = const {};

  /// Pasos de permiso que el participante dejó para después ("Ahora no"). Solo
  /// en esta apertura de la app: la próxima vez se le vuelve a ofrecer, y
  /// mientras tanto el semáforo de la pantalla de estado lo muestra.
  final _omitidos = <PasoOnboarding>{};

  Future<PasoOnboarding> siguientePaso() async {
    desdeRecuerdo = false;
    try {
      await participantes.prepararSesion().timeout(limite);
    } catch (_) {
      // Sin red y con la sesión vencida: se sigue con lo que hay.
    }
    if (!participantes.haySesion) return PasoOnboarding.login;

    final servidor = await _loQueDiceElServidor();
    // Retirarse cierra todos los consentimientos: sin este paso, la app
    // volvería a pedirlos como si fuera un participante nuevo.
    if (servidor.retirado) return PasoOnboarding.retirado;

    final vigentes = servidor.vigentes;
    // Sin el de uso de apps con la versión actual del texto no se puede seguir.
    // Una versión anterior cuenta como no aceptada: hay que mostrar el texto nuevo.
    if (vigentes[TipoConsentimiento.usoApps] != versionConsentimiento) {
      return PasoOnboarding.consentimiento;
    }
    if (vigentes.containsKey(TipoConsentimiento.perfil) && !servidor.tienePerfil) {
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

  /// Pregunta al servidor y lo recuerda. Si no contesta, lo recordado para esta
  /// cuenta; sin nada recordado, el error sigue y la pantalla ofrece reintentar.
  Future<_LoQueDiceElServidor> _loQueDiceElServidor() async {
    try {
      final retirado = await participantes.retiradoEn().timeout(limite) != null;
      final vigentes = retirado
          ? const <TipoConsentimiento, String>{}
          : await participantes.consentimientosVigentes().timeout(limite);
      final tienePerfil =
          vigentes.containsKey(TipoConsentimiento.perfil) &&
          await participantes.tienePerfil().timeout(limite);
      final servidor = _LoQueDiceElServidor(
        retirado: retirado,
        vigentes: vigentes,
        tienePerfil: tienePerfil,
      );
      await _recordar(servidor);
      return servidor;
    } catch (error) {
      // Si el servidor contestó (aunque sea con un error), eso manda.
      if (!esFaltaDeRed(error)) rethrow;
      final recordado = await _recordado();
      if (recordado == null) rethrow;
      desdeRecuerdo = true;
      return recordado;
    }
  }

  Future<void> _recordar(_LoQueDiceElServidor s) async {
    final uid = participantes.uidLocal;
    if (base == null || uid == null) return;
    await base!.escribirAjuste(
      claveRecuerdo,
      jsonEncode({
        'uid': uid,
        'retirado': s.retirado,
        'vigentes': {for (final e in s.vigentes.entries) e.key.codigo: e.value},
        'tienePerfil': s.tienePerfil,
      }),
    );
  }

  /// Solo si es de la cuenta con sesión: el de otra cuenta no vale.
  Future<_LoQueDiceElServidor?> _recordado() async {
    final texto = await base?.leerAjuste(claveRecuerdo);
    final uid = participantes.uidLocal;
    if (texto == null || uid == null) return null;
    final datos = jsonDecode(texto) as Map<String, Object?>;
    if (datos['uid'] != uid) return null;
    final vigentes = <TipoConsentimiento, String>{};
    for (final e in (datos['vigentes']! as Map<String, Object?>).entries) {
      for (final tipo in TipoConsentimiento.values) {
        if (tipo.codigo == e.key) vigentes[tipo] = e.value! as String;
      }
    }
    return _LoQueDiceElServidor(
      retirado: datos['retirado']! as bool,
      vigentes: vigentes,
      tienePerfil: datos['tienePerfil']! as bool,
    );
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
