import 'package:flutter/material.dart';

/// Quien se retiró y vuelve a entrar. El servidor ya no le acepta eventos
/// (`fn_publicar_evento` → `participante_retirado`), así que no hay nada que
/// capturar ni consentimiento que pedir.
class RetiradoPantalla extends StatelessWidget {
  const RetiradoPantalla({super.key, required this.alCerrarSesion});

  final Future<void> Function() alCerrarSesion;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Te retiraste del estudio', style: Theme.of(context).textTheme.headlineSmall),
              const SizedBox(height: 12),
              const Text(
                'La app no recoge nada y el equipo borra lo tuyo del servidor. '
                'Gracias por haber participado. Ya puedes desinstalar ContextApp.',
              ),
              const SizedBox(height: 24),
              OutlinedButton(onPressed: alCerrarSesion, child: const Text('Cerrar sesión')),
            ],
          ),
        ),
      ),
    );
  }
}
