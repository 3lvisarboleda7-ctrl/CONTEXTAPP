import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/errores.dart';
import '../../datos/nativo/permisos_nativos.dart';
import '../../servicios/onboarding.dart';
import '../../servicios/privacidad.dart';
import '../../servicios/sincronizador.dart';
import '../comun/guia_visual.dart';
import '../consentimiento/consentimiento_pantalla.dart';
import '../estado/estado_pantalla.dart';
import '../perfil/perfil_pantalla.dart';
import '../privacidad/retirado_pantalla.dart';
import 'login_pantalla.dart';
import 'permiso_sistema_pantalla.dart';
import 'permiso_uso_pantalla.dart';

/// Muestra la pantalla del paso que le falta al participante y, al terminar
/// cada uno, vuelve a preguntar a [Onboarding] cuál sigue.
class FlujoInicio extends StatefulWidget {
  const FlujoInicio({
    super.key,
    required this.onboarding,
    required this.sincronizador,
    required this.privacidad,
  });

  final Onboarding onboarding;
  final Sincronizador sincronizador;
  final Privacidad privacidad;

  /// Mientras se entró con lo recordado (sin red), cada cuánto se vuelve a
  /// preguntar al servidor, en silencio.
  static const cadaCuanto = Duration(seconds: 30);

  @override
  State<FlujoInicio> createState() => _FlujoInicioState();
}

class _FlujoInicioState extends State<FlujoInicio> with WidgetsBindingObserver {
  late Future<PasoOnboarding> _paso = _calcular();
  PasoOnboarding? _ultimo;

  Timer? _revision;
  final _permisos = PermisosNativos();

  /// Pasos que dependen de un ajuste que el participante cambia fuera de la app.
  static const _pasosDeAjustes = {
    PasoOnboarding.permisoUso,
    PasoOnboarding.permisoUbicacion,
    PasoOnboarding.permisoMovimiento,
  };

  Onboarding get _o => widget.onboarding;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    _revision?.cancel();
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  /// Al volver de Ajustes, el permiso de uso puede haber cambiado. Solo en ese
  /// paso: en los formularios, recalcular borraría lo que el participante ya marcó.
  @override
  void didChangeAppLifecycleState(AppLifecycleState estado) {
    if (estado == AppLifecycleState.resumed && _pasosDeAjustes.contains(_ultimo)) {
      _recalcular();
    }
  }

  Future<PasoOnboarding> _calcular() async {
    final paso = await _o.siguientePaso();
    if (paso == PasoOnboarding.listo) await _o.alTerminar();
    _vigilarRed();
    return _ultimo = paso;
  }

  /// Si el paso salió de lo recordado, el servidor pudo cambiar algo (un
  /// consentimiento nuevo, el retiro): se le vuelve a preguntar hasta que conteste.
  void _vigilarRed() {
    _revision?.cancel();
    if (_o.desdeRecuerdo) _revision = Timer.periodic(FlujoInicio.cadaCuanto, (_) => _revisar());
  }

  Future<void> _revisar() async {
    final antes = _ultimo;
    final PasoOnboarding paso;
    try {
      paso = await _o.siguientePaso();
    } catch (_) {
      return;
    }
    if (_o.desdeRecuerdo || !mounted) return;
    _revision?.cancel();
    // Si el servidor confirma lo recordado, no se toca la pantalla.
    if (paso != antes) _recalcular();
  }

  // Con llaves: una flecha devolvería el Future a setState, y Flutter lo rechaza.
  void _recalcular() => setState(() {
    _paso = _calcular();
  });

  Future<void> Function() _yLuego(Future<void> Function() accion) => () async {
    await accion();
    _recalcular();
  };

  Future<ResultadoPermiso> _pedir(PermisoSistema permiso) async {
    final r = await _permisos.pedir(permiso);
    if (r == ResultadoPermiso.concedido) _recalcular();
    return r;
  }

  /// Primero la de primer plano; con esa, Android deja pedir "todo el tiempo".
  Future<ResultadoPermiso> _pedirUbicacion() async {
    final r = await _permisos.pedir(PermisoSistema.ubicacion);
    if (r != ResultadoPermiso.concedido) return r;
    return _pedir(PermisoSistema.ubicacionSiempre);
  }

  void _omitir(PasoOnboarding paso) {
    _o.omitir(paso);
    _recalcular();
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder(
      future: _paso,
      builder: (context, s) {
        if (s.hasError) {
          return Scaffold(
            body: Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(mensajeDeError(s.error!), textAlign: TextAlign.center),
                    const SizedBox(height: 16),
                    FilledButton(onPressed: _recalcular, child: const Text('Reintentar')),
                  ],
                ),
              ),
            ),
          );
        }
        final pantalla = _pantalla(s.data);
        final n = s.data == null ? -1 : _pasosConProgreso.indexOf(s.data!);
        return n < 0
            ? pantalla
            : ProgresoPaso(actual: n + 1, total: _pasosConProgreso.length, child: pantalla);
      },
    );
  }

  /// Los pasos del registro, en orden, que muestran la barra de progreso. Si uno
  /// no hace falta (p. ej. sin consentimiento de perfil), la barra salta.
  static const _pasosConProgreso = [
    PasoOnboarding.consentimiento,
    PasoOnboarding.perfil,
    PasoOnboarding.permisoUso,
    PasoOnboarding.permisoUbicacion,
    PasoOnboarding.permisoMovimiento,
  ];

  Widget _pantalla(PasoOnboarding? paso) {
    return switch (paso) {
      null => const Scaffold(body: Center(child: CircularProgressIndicator())),
      PasoOnboarding.login => LoginPantalla(
        alIngresar: (correo, clave) => _yLuego(() => _o.iniciarSesion(correo, clave))(),
      ),
      PasoOnboarding.retirado => RetiradoPantalla(
        alCerrarSesion: _yLuego(_o.participantes.cerrarSesion),
      ),
      PasoOnboarding.consentimiento => ConsentimientoPantalla(
        alAceptar: (tipos) => _yLuego(() => _o.aceptarConsentimientos(tipos))(),
      ),
      PasoOnboarding.perfil => PerfilPantalla(
        alGuardar: (perfil) => _yLuego(() => _o.guardarPerfil(perfil))(),
      ),
      PasoOnboarding.permisoUso => PermisoUsoPantalla(alAbrirAjustes: _o.abrirAjustesUso),
      PasoOnboarding.permisoUbicacion => PermisoSistemaPantalla(
        titulo: 'Ubicación',
        explicacion:
            'Aceptaste compartir tu ubicación aproximada. Para tomarla cada 15 minutos, '
            'también con la pantalla apagada, Android pide permitirla «todo el tiempo».',
        pasos: const [
          'Toca «Permitir» y elige «Mientras la app está en uso».',
          'En Ajustes, elige «Permitir todo el tiempo».',
          'Vuelve con el botón Atrás.',
        ],
        alPermitir: _pedirUbicacion,
        alAbrirAjustes: _permisos.abrirAjustesApp,
        alOmitir: () => _omitir(PasoOnboarding.permisoUbicacion),
      ),
      PasoOnboarding.permisoMovimiento => PermisoSistemaPantalla(
        titulo: 'Movimiento',
        explicacion:
            'Aceptaste compartir si estás quieto, caminando o en un vehículo. Android lo '
            'llama «Actividad física».',
        pasos: const ['Toca «Permitir».', 'Acepta «Actividad física».'],
        alPermitir: () => _pedir(PermisoSistema.actividad),
        alAbrirAjustes: _permisos.abrirAjustesApp,
        alOmitir: () => _omitir(PasoOnboarding.permisoMovimiento),
      ),
      PasoOnboarding.listo => EstadoPantalla(
        entorno: _o.entorno,
        codigo: _o.participantes.codigo(),
        captura: _o.captura,
        sincronizador: widget.sincronizador,
        privacidad: widget.privacidad,
        alCerrarSesion: _yLuego(
          () => widget.privacidad.cerrarSesion(
            enviarPendiente: () => widget.sincronizador.sincronizar(),
          ),
        ),
        alRetirarse: _recalcular,
      ),
    };
  }
}
