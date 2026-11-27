import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../servicios/pin_launcher.dart';
import '../comun/tema.dart';

/// Pide el PIN del launcher. Verdadero solo si fue correcto; Cancelar o
/// Atrás devuelven falso.
///
/// El launcher cierra los cuadros al volver al inicio. Uno que estaba esperando
/// a la base sigue montado mientras se va: no se cierra de nuevo, porque se
/// llevaría la pantalla de inicio.
bool _alFrente(BuildContext context) => ModalRoute.of(context)?.isCurrent ?? false;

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
    if (!mounted || !_alFrente(context)) return;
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
      icon: const Icon(Icons.lock_outline, color: azulContextApp, size: 32),
      title: Text(widget.titulo, textAlign: TextAlign.center),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            widget.explicacion,
            key: const Key('pin_explicacion'),
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(color: tintaSuave),
          ),
          const SizedBox(height: 20),
          _CampoPin(
            clave: const Key('pin_campo'),
            controlador: _campo,
            pista: 'Tu PIN',
            error: _error,
            alEnviar: _probar,
            autofocus: true,
            grande: true,
          ),
        ],
      ),
      // Con el tema, el botón principal ocupa todo el ancho y no caben en una fila:
      // Cancelar va centrado arriba y Continuar abajo, donde no lo tapa el campo
      // con la letra grande y el teclado abierto.
      actionsOverflowAlignment: OverflowBarAlignment.center,
      actions: [
        TextButton(
          key: const Key('pin_cancelar'),
          onPressed: () => Navigator.of(context).pop(false),
          child: const Text('Cancelar'),
        ),
        FilledButton(
          key: const Key('pin_aceptar'),
          onPressed: _probando ? null : _probar,
          child: const Text('Continuar'),
        ),
      ],
    );
  }
}

/// Crea (o reemplaza) el PIN. Verdadero si quedó guardado. Sin [cancelable],
/// es el primero: sin él no hay protección.
Future<bool> crearPin(BuildContext context, {required PinLauncher pin, bool cancelable = true}) async =>
    await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _CrearPin(pin: pin, cancelable: cancelable),
    ) ??
    false;

/// El título del primer PIN; al cambiarlo dice otra cosa.
const tituloPrimerPin = 'Crea tu PIN';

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
    if (mounted && _alFrente(context)) Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: widget.cancelable,
      child: AlertDialog(
        scrollable: true,
        icon: const Icon(Icons.lock_outline, color: azulContextApp, size: 32),
        title: Text(widget.cancelable ? 'Elige un PIN nuevo' : tituloPrimerPin, textAlign: TextAlign.center),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Te lo pediremos cuando el uso del celular no se parezca al tuyo. Que no sea el '
              'mismo del bloqueo de pantalla, y que solo tú lo sepas.',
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
            const SizedBox(height: 12),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(Icons.phone_android, size: 18, color: tintaSuave),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Se guarda protegido solo en este celular: no se envía a ningún servidor.',
                    key: const Key('pin_solo_aqui'),
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(color: tintaSuave),
                  ),
                ),
              ],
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
    this.etiqueta,
    this.pista,
    this.error,
    this.alEnviar,
    this.autofocus = false,
    this.grande = false,
  });

  final Key clave;
  final TextEditingController controlador;
  final String? etiqueta;
  final String? pista;
  final String? error;
  final VoidCallback? alEnviar;
  final bool autofocus;

  /// Centrado y con los puntos separados, como el bloqueo del celular.
  final bool grande;

  @override
  Widget build(BuildContext context) => TextField(
    key: clave,
    controller: controlador,
    autofocus: autofocus,
    obscureText: true,
    obscuringCharacter: '●',
    keyboardType: TextInputType.number,
    maxLength: 6,
    textAlign: grande ? TextAlign.center : TextAlign.start,
    style: grande ? Theme.of(context).textTheme.headlineSmall?.copyWith(letterSpacing: 12) : null,
    inputFormatters: [FilteringTextInputFormatter.digitsOnly],
    decoration: InputDecoration(
      labelText: etiqueta,
      hintText: pista,
      // Sin el espacio de los puntos: si no, la pista se lee «T u  P I N».
      hintStyle: grande ? Theme.of(context).textTheme.titleMedium?.copyWith(color: tintaSuave) : null,
      errorText: error,
      errorMaxLines: 2,
      counterText: '',
    ),
    onSubmitted: alEnviar == null ? null : (_) => alEnviar!(),
  );
}
