import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../servicios/pin_launcher.dart';

/// Pide el PIN del launcher. Verdadero solo si fue correcto; Cancelar o
/// Atrás devuelven falso.
///
/// [explicacion] dice por qué se pide (PLAN §10, «Explicación»): que el
/// dueño entienda que no es un fallo, sino que el uso no se pareció al suyo.
Future<bool> pedirPin(
  BuildContext context, {
  required PinLauncher pin,
  required String titulo,
  required String explicacion,
}) async =>
    await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _PedirPin(pin: pin, titulo: titulo, explicacion: explicacion),
    ) ??
    false;

class _PedirPin extends StatefulWidget {
  const _PedirPin({required this.pin, required this.titulo, required this.explicacion});

  final PinLauncher pin;
  final String titulo;
  final String explicacion;

  @override
  State<_PedirPin> createState() => _PedirPinState();
}

class _PedirPinState extends State<_PedirPin> {
  final _campo = TextEditingController();
  String? _error;
  bool _probando = false;

  @override
  void dispose() {
    _campo.dispose();
    super.dispose();
  }

  Future<void> _probar() async {
    if (_probando) return;
    setState(() => _probando = true);
    final resultado = await widget.pin.verificar(_campo.text);
    if (!mounted) return;
    if (resultado is PinCorrecto) {
      Navigator.of(context).pop(true);
      return;
    }
    _campo.clear();
    setState(() {
      _probando = false;
      _error = switch (resultado) {
        PinIncorrecto(:final intentosRestantes) =>
          'PIN incorrecto. Te quedan $intentosRestantes intentos.',
        PinBloqueado(:final hasta) =>
          'Demasiados intentos. Espera ${hasta.difference(DateTime.now()).inSeconds.clamp(1, 999)} s.',
        PinCorrecto() => null,
      };
    });
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      // Con letra grande y el teclado, el campo quedaría fuera de la pantalla.
      scrollable: true,
      icon: const Icon(Icons.lock_outline),
      title: Text(widget.titulo),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(widget.explicacion),
          const SizedBox(height: 16),
          _CampoPin(
            clave: const Key('pin_campo'),
            controlador: _campo,
            etiqueta: 'PIN',
            error: _error,
            alEnviar: _probar,
            autofocus: true,
          ),
        ],
      ),
      actions: [
        TextButton(
          key: const Key('pin_cancelar'),
          onPressed: () => Navigator.of(context).pop(false),
          child: const Text('Cancelar'),
        ),
        FilledButton(
          key: const Key('pin_aceptar'),
          onPressed: _probando ? null : _probar,
          child: const Text('Abrir'),
        ),
      ],
    );
  }
}

/// Crea (o reemplaza) el PIN. Verdadero si quedó guardado.
Future<bool> crearPin(BuildContext context, {required PinLauncher pin, bool cancelable = true}) async =>
    await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _CrearPin(pin: pin, cancelable: cancelable),
    ) ??
    false;

class _CrearPin extends StatefulWidget {
  const _CrearPin({required this.pin, required this.cancelable});

  final PinLauncher pin;
  final bool cancelable;

  @override
  State<_CrearPin> createState() => _CrearPinState();
}

class _CrearPinState extends State<_CrearPin> {
  final _nuevo = TextEditingController();
  final _repetido = TextEditingController();
  String? _error;

  @override
  void dispose() {
    _nuevo.dispose();
    _repetido.dispose();
    super.dispose();
  }

  Future<void> _guardar() async {
    final error = !PinLauncher.formato.hasMatch(_nuevo.text)
        ? 'El PIN lleva de 4 a 6 dígitos.'
        : _nuevo.text != _repetido.text
        ? 'Los dos PIN no coinciden.'
        : null;
    if (error != null) {
      setState(() => _error = error);
      return;
    }
    await widget.pin.definir(_nuevo.text);
    if (mounted) Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: widget.cancelable,
      child: AlertDialog(
        scrollable: true,
        icon: const Icon(Icons.pin_outlined),
        title: const Text('PIN del launcher'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'El launcher lo pide cuando un uso no se parece al tuyo. No reemplaza '
              'el bloqueo del celular: elige uno que solo tú sepas.',
            ),
            const SizedBox(height: 16),
            _CampoPin(
              clave: const Key('pin_nuevo'),
              controlador: _nuevo,
              etiqueta: 'PIN nuevo (4 a 6 dígitos)',
              autofocus: true,
            ),
            const SizedBox(height: 8),
            _CampoPin(
              clave: const Key('pin_repetir'),
              controlador: _repetido,
              etiqueta: 'Repite el PIN',
              error: _error,
              alEnviar: _guardar,
            ),
          ],
        ),
        actions: [
          if (widget.cancelable)
            TextButton(
              onPressed: () => Navigator.of(context).pop(false),
              child: const Text('Cancelar'),
            ),
          FilledButton(key: const Key('pin_guardar'), onPressed: _guardar, child: const Text('Guardar')),
        ],
      ),
    );
  }
}

class _CampoPin extends StatelessWidget {
  const _CampoPin({
    required this.clave,
    required this.controlador,
    required this.etiqueta,
    this.error,
    this.alEnviar,
    this.autofocus = false,
  });

  final Key clave;
  final TextEditingController controlador;
  final String etiqueta;
  final String? error;
  final VoidCallback? alEnviar;
  final bool autofocus;

  @override
  Widget build(BuildContext context) => TextField(
    key: clave,
    controller: controlador,
    autofocus: autofocus,
    obscureText: true,
    keyboardType: TextInputType.number,
    maxLength: 6,
    inputFormatters: [FilteringTextInputFormatter.digitsOnly],
    decoration: InputDecoration(labelText: etiqueta, errorText: error, counterText: ''),
    onSubmitted: alEnviar == null ? null : (_) => alEnviar!(),
  );
}
