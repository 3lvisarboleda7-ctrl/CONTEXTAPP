import 'package:flutter/material.dart';

import '../../datos/remoto/actualizaciones.dart';
import 'banner_actualizacion.dart';

/// Pone [BannerActualizacion] encima de [child] cuando hay una versión nueva.
///
/// Comprueba al abrir la app y cada vez que vuelve al frente: un participante
/// puede tener la app abierta en segundo plano días enteros.
class ConAvisoActualizacion extends StatefulWidget {
  const ConAvisoActualizacion({
    super.key,
    required this.comprobar,
    required this.abrir,
    required this.child,
  });

  final Future<ActualizacionDisponible?> Function() comprobar;
  final Future<void> Function(String url) abrir;
  final Widget child;

  @override
  State<ConAvisoActualizacion> createState() => _ConAvisoActualizacionState();
}

class _ConAvisoActualizacionState extends State<ConAvisoActualizacion> with WidgetsBindingObserver {
  ActualizacionDisponible? _disponible;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _comprobar();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState estado) {
    if (estado == AppLifecycleState.resumed) _comprobar();
  }

  Future<void> _comprobar() async {
    final disponible = await widget.comprobar();
    if (mounted) setState(() => _disponible = disponible);
  }

  @override
  Widget build(BuildContext context) {
    final disponible = _disponible;
    if (disponible == null) return widget.child;
    return Column(
      children: [
        BannerActualizacion(alActualizar: () => widget.abrir(disponible.apkUrl)),
        // El banner ya ocupa la barra de estado: lo de abajo no la reserva otra vez.
        Expanded(
          child: MediaQuery.removePadding(context: context, removeTop: true, child: widget.child),
        ),
      ],
    );
  }
}
