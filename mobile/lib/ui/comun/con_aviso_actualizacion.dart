import 'package:flutter/material.dart';

import '../../datos/remoto/actualizaciones.dart';
import '../../servicios/actualizacion_en_app.dart';
import 'banner_actualizacion.dart';
import 'dialogo_actualizacion.dart';

/// Pone [BannerActualizacion] encima de [child] cuando hay una versión nueva.
///
/// Comprueba al abrir la app y cada vez que vuelve al frente: un participante
/// puede tener la app abierta en segundo plano días enteros.
///
/// Con [enApp] (solo el flavor dev) la versión nueva se descarga dentro de la
/// app con barra de progreso, y además se ofrece en un diálogo la primera vez
/// que se detecta. Sin [enApp] (recolección), «Actualizar» abre la APK en el
/// navegador, como siempre.
class ConAvisoActualizacion extends StatefulWidget {
  const ConAvisoActualizacion({
    super.key,
    required this.comprobar,
    required this.abrir,
    required this.child,
    this.enApp,
    this.navegador,
  });

  final Future<ActualizacionDisponible?> Function() comprobar;
  final Future<void> Function(String url) abrir;
  final Widget child;
  final ActualizacionEnApp? enApp;

  /// Los diálogos necesitan el Navigator, que está debajo de este widget
  /// (vive en `MaterialApp.builder`): se abren con su contexto.
  final GlobalKey<NavigatorState>? navegador;

  @override
  State<ConAvisoActualizacion> createState() => _ConAvisoActualizacionState();
}

class _ConAvisoActualizacionState extends State<ConAvisoActualizacion> with WidgetsBindingObserver {
  ActualizacionDisponible? _disponible;

  /// Una sola oferta por cada vez que se abre la app; el banner queda igual.
  bool _ofrecida = false;

  /// El banner vive encima del Navigator, así que la barrera de una hoja no lo
  /// tapa: mientras hay una abierta, el banner no se muestra (se vería
  /// duplicado) y tocarlo no hace nada. Si no, con la oferta abierta se podía
  /// descargar desde el banner y la oferta seguía ahí después de instalar.
  bool _ofreciendo = false;
  bool _descargando = false;

  /// El contenido de la app (su Navigator) conserva su estado aunque el
  /// banner aparezca o desaparezca encima.
  final _contenido = GlobalKey(debugLabel: 'contenido-de-la-app');

  void _marcar({bool? ofreciendo, bool? descargando}) {
    if (!mounted) return;
    setState(() {
      _ofreciendo = ofreciendo ?? _ofreciendo;
      _descargando = descargando ?? _descargando;
    });
  }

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
    if (!mounted) return;
    setState(() => _disponible = disponible);
    if (disponible != null && widget.enApp != null && !_ofrecida) {
      _ofrecida = true;
      final contexto = widget.navegador?.currentContext;
      if (contexto == null || !contexto.mounted || _descargando) return;
      _marcar(ofreciendo: true);
      final bool aceptada;
      try {
        aceptada = await ofrecerActualizacion(contexto, disponible);
      } finally {
        _marcar(ofreciendo: false);
      }
      if (aceptada) await _actualizar(disponible);
    }
  }

  Future<void> _actualizar(ActualizacionDisponible disponible) async {
    final enApp = widget.enApp;
    final contexto = widget.navegador?.currentContext;
    if (enApp == null || contexto == null || !contexto.mounted) {
      await widget.abrir(disponible.apkUrl);
      return;
    }
    if (_descargando || _ofreciendo) return;
    _marcar(descargando: true);
    try {
      await mostrarDescarga(contexto, enApp, disponible.apkUrl);
    } finally {
      _marcar(descargando: false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final disponible = _disponible;
    final conBanner = disponible != null && !_ofreciendo && !_descargando;
    return Column(
      children: [
        if (conBanner)
          BannerActualizacion(
            enApp: widget.enApp != null,
            alActualizar: () => _actualizar(disponible),
          ),
        // El banner ya ocupa la barra de estado: lo de abajo no la reserva otra vez.
        Expanded(
          child: MediaQuery.removePadding(
            context: context,
            removeTop: conBanner,
            child: KeyedSubtree(key: _contenido, child: widget.child),
          ),
        ),
      ],
    );
  }
}
