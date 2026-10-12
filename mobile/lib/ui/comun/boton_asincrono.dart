import 'package:flutter/material.dart';

import '../../core/errores.dart';

/// Botón que se deshabilita mientras espera al servidor y muestra el error si
/// falla. Evita el doble toque que mandaría dos veces el mismo consentimiento.
class BotonAsincrono extends StatefulWidget {
  const BotonAsincrono({super.key, required this.texto, required this.alPresionar});

  final String texto;

  /// Nulo = deshabilitado (p. ej. falta marcar algo).
  final Future<void> Function()? alPresionar;

  @override
  State<BotonAsincrono> createState() => _BotonAsincronoState();
}

class _BotonAsincronoState extends State<BotonAsincrono> {
  bool _ocupado = false;

  Future<void> _ejecutar() async {
    setState(() => _ocupado = true);
    try {
      await widget.alPresionar!();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(mensajeDeError(e))));
      }
    } finally {
      if (mounted) setState(() => _ocupado = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: double.infinity,
      child: FilledButton(
        onPressed: _ocupado || widget.alPresionar == null ? null : _ejecutar,
        child: _ocupado
            ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
            : Text(widget.texto),
      ),
    );
  }
}
