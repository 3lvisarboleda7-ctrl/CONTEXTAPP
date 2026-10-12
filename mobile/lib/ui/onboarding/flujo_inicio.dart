import 'package:flutter/material.dart';

import '../../core/errores.dart';
import '../../servicios/onboarding.dart';
import '../../servicios/privacidad.dart';
import '../../servicios/sincronizador.dart';
import '../consentimiento/consentimiento_pantalla.dart';
import '../estado/estado_pantalla.dart';
import '../perfil/perfil_pantalla.dart';
import '../privacidad/retirado_pantalla.dart';
import 'login_pantalla.dart';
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

  @override
  State<FlujoInicio> createState() => _FlujoInicioState();
}

class _FlujoInicioState extends State<FlujoInicio> with WidgetsBindingObserver {
  late Future<PasoOnboarding> _paso = _calcular();
  PasoOnboarding? _ultimo;

  Onboarding get _o => widget.onboarding;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  /// Al volver de Ajustes, el permiso de uso puede haber cambiado. Solo en ese
  /// paso: en los formularios, recalcular borraría lo que el participante ya marcó.
  @override
  void didChangeAppLifecycleState(AppLifecycleState estado) {
    if (estado == AppLifecycleState.resumed && _ultimo == PasoOnboarding.permisoUso) {
      _recalcular();
    }
  }

  Future<PasoOnboarding> _calcular() async {
    final paso = await _o.siguientePaso();
    if (paso == PasoOnboarding.listo) await _o.alTerminar();
    return _ultimo = paso;
  }

  // Con llaves: una flecha devolvería el Future a setState, y Flutter lo rechaza.
  void _recalcular() => setState(() {
    _paso = _calcular();
  });

  Future<void> Function() _yLuego(Future<void> Function() accion) => () async {
    await accion();
    _recalcular();
  };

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
        return switch (s.data) {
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
      },
    );
  }
}
