import 'package:flutter/material.dart';

import '../comun/boton_asincrono.dart';

/// Login con correo y contraseña. No hay registro: el equipo crea cada cuenta
/// a mano en Supabase y le entrega los datos al participante (PLAN §14.1, E11).
class LoginPantalla extends StatefulWidget {
  const LoginPantalla({super.key, required this.alIngresar});

  final Future<void> Function(String correo, String clave) alIngresar;

  @override
  State<LoginPantalla> createState() => _LoginPantallaState();
}

class _LoginPantallaState extends State<LoginPantalla> {
  final _correo = TextEditingController();
  final _clave = TextEditingController();

  bool get _completo => _correo.text.trim().isNotEmpty && _clave.text.isNotEmpty;

  @override
  void dispose() {
    _correo.dispose();
    _clave.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            const SizedBox(height: 32),
            Text('ContextApp', style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 8),
            const Text(
              'Estudio de seguridad móvil · FIIS–UNI.\n'
              'Ingresa con el correo y la contraseña que te dio el equipo.',
            ),
            const SizedBox(height: 32),
            TextField(
              key: const Key('correo'),
              controller: _correo,
              keyboardType: TextInputType.emailAddress,
              autocorrect: false,
              decoration: const InputDecoration(labelText: 'Correo', border: OutlineInputBorder()),
              onChanged: (_) => setState(() {}),
            ),
            const SizedBox(height: 16),
            TextField(
              key: const Key('clave'),
              controller: _clave,
              obscureText: true,
              decoration: const InputDecoration(
                labelText: 'Contraseña',
                border: OutlineInputBorder(),
              ),
              onChanged: (_) => setState(() {}),
            ),
            const SizedBox(height: 24),
            BotonAsincrono(
              texto: 'Ingresar',
              alPresionar: _completo ? () => widget.alIngresar(_correo.text, _clave.text) : null,
            ),
          ],
        ),
      ),
    );
  }
}
