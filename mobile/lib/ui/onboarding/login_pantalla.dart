import 'package:flutter/material.dart';

import '../comun/boton_asincrono.dart';
import '../comun/guia_visual.dart';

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
  bool _verClave = false;

  bool get _completo => _correo.text.trim().isNotEmpty && _clave.text.isNotEmpty;

  @override
  void dispose() {
    _correo.dispose();
    _clave.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final esquema = Theme.of(context).colorScheme;
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            const SizedBox(height: 24),
            const Encabezado(
              icono: Icons.shield_outlined,
              titulo: 'ContextApp',
              texto:
                  'Estudio de seguridad móvil · FIIS–UNI.\n'
                  'Ingresa con el correo y la contraseña que te dio el equipo.',
            ),
            const SizedBox(height: 32),
            TextField(
              key: const Key('correo'),
              controller: _correo,
              keyboardType: TextInputType.emailAddress,
              textInputAction: TextInputAction.next,
              autocorrect: false,
              autofillHints: const [AutofillHints.username],
              decoration: const InputDecoration(
                labelText: 'Correo',
                prefixIcon: Icon(Icons.mail_outline),
              ),
              onChanged: (_) => setState(() {}),
            ),
            const SizedBox(height: 16),
            TextField(
              key: const Key('clave'),
              controller: _clave,
              obscureText: !_verClave,
              textInputAction: TextInputAction.done,
              autofillHints: const [AutofillHints.password],
              decoration: InputDecoration(
                labelText: 'Contraseña',
                prefixIcon: const Icon(Icons.lock_outline),
                suffixIcon: IconButton(
                  tooltip: _verClave ? 'Ocultar contraseña' : 'Mostrar contraseña',
                  icon: Icon(_verClave ? Icons.visibility_off : Icons.visibility),
                  onPressed: () => setState(() => _verClave = !_verClave),
                ),
              ),
              onChanged: (_) => setState(() {}),
            ),
            const SizedBox(height: 24),
            BotonAsincrono(
              texto: 'Ingresar',
              alPresionar: _completo ? () => widget.alIngresar(_correo.text, _clave.text) : null,
            ),
            const SizedBox(height: 16),
            Text(
              '¿No tienes tu tarjeta o olvidaste la contraseña? Pídesela al equipo: no hay '
              'registro ni recuperación por correo.',
              textAlign: TextAlign.center,
              style: TextStyle(color: esquema.onSurfaceVariant),
            ),
          ],
        ),
      ),
    );
  }
}
