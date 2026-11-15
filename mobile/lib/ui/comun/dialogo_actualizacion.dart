import 'dart:async';

import 'package:flutter/material.dart';

import '../../datos/nativo/instalador.dart';
import '../../servicios/actualizacion_en_app.dart';
import 'tema.dart';

/// «Hay una versión nueva»: se ofrece una vez por cada vez que se abre la app.
/// Devuelve true si la persona eligió «Actualizar ahora».
Future<bool> ofrecerActualizacion(BuildContext context) async {
  final estilos = Theme.of(context).textTheme;
  final elegido = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      key: const Key('dialogo-ofrecer-actualizacion'),
      title: const Text('Hay una versión nueva'),
      content: Text(
        'Se descarga dentro de la app y Android te pide confirmar la instalación. '
        'Tus datos y tu sesión se conservan.',
        style: estilos.bodyMedium,
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Más tarde')),
        FilledButton(
          onPressed: () => Navigator.of(context).pop(true),
          child: const Text('Actualizar ahora'),
        ),
      ],
    ),
  );
  return elegido ?? false;
}

/// Descarga con barra de progreso y, al terminar, abre el instalador de Android.
/// No se cierra tocando afuera: solo con «Cancelar», o sola cuando el
/// instalador toma el control.
Future<void> mostrarDescarga(BuildContext context, ActualizacionEnApp enApp, String apkUrl) {
  return showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (_) => DescargaDialogo(enApp: enApp, apkUrl: apkUrl),
  );
}

class DescargaDialogo extends StatefulWidget {
  const DescargaDialogo({super.key, required this.enApp, required this.apkUrl});

  final ActualizacionEnApp enApp;
  final String apkUrl;

  @override
  State<DescargaDialogo> createState() => _DescargaDialogoState();
}

class _DescargaDialogoState extends State<DescargaDialogo> {
  StreamSubscription<double?>? _suscripcion;

  /// De 0 a 1; nulo mientras no se sabe el tamaño (la barra se mueve sola).
  double? _progreso;
  String? _error;
  bool _instalando = false;

  @override
  void initState() {
    super.initState();
    _empezar();
  }

  @override
  void dispose() {
    _suscripcion?.cancel();
    super.dispose();
  }

  void _empezar() {
    setState(() {
      _progreso = null;
      _error = null;
      _instalando = false;
    });
    _suscripcion?.cancel();
    _suscripcion = widget.enApp
        .descargar(widget.apkUrl)
        .listen(
          (p) {
            if (mounted) setState(() => _progreso = p);
          },
          onError: (Object _) {
            if (mounted) {
              setState(
                () => _error =
                    'No se pudo descargar la versión nueva. Revisa tu conexión y vuelve a intentarlo.',
              );
            }
          },
          onDone: _instalar,
          cancelOnError: true,
        );
  }

  Future<void> _instalar() async {
    if (!mounted || _error != null) return;
    setState(() => _instalando = true);
    ResultadoInstalacion resultado;
    try {
      resultado = await widget.enApp.instalar();
    } catch (_) {
      resultado = ResultadoInstalacion.error;
    }
    if (!mounted) return;
    switch (resultado) {
      case ResultadoInstalacion.abierto:
        // Android muestra su instalador encima; este diálogo ya no hace falta.
        Navigator.of(context).pop();
      case ResultadoInstalacion.sinPermiso:
        setState(
          () => _error =
              'Falta un permiso. En la pantalla que se abrió, activa «Permitir de esta fuente» '
              'y vuelve aquí para tocar Reintentar.',
        );
      case ResultadoInstalacion.error:
        setState(() => _error = 'No se pudo abrir el instalador. Vuelve a intentarlo.');
    }
  }

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    final error = _error;
    final porcentaje = _progreso == null ? null : (_progreso! * 100).round();
    return AlertDialog(
      key: const Key('dialogo-descarga'),
      title: const Text('Actualizando ContextApp'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: error != null
            ? [Text(error, style: estilos.bodyMedium?.copyWith(color: rojoEstado))]
            : [
                // Sin valor, la barra se mueve sola mientras se abre la conexión;
                // con el primer porcentaje se llena según lo descargado.
                LinearProgressIndicator(value: _instalando ? 1 : _progreso, minHeight: 6),
                const SizedBox(height: 12),
                Text(
                  _instalando
                      ? 'Abriendo el instalador…'
                      : porcentaje == null
                      ? 'Preparando la descarga…'
                      : 'Descargando: $porcentaje %',
                  style: estilos.bodyMedium?.copyWith(color: tintaSuave),
                ),
              ],
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: Text(error != null ? 'Cerrar' : 'Cancelar'),
        ),
        if (error != null) FilledButton(onPressed: _empezar, child: const Text('Reintentar')),
      ],
    );
  }
}
