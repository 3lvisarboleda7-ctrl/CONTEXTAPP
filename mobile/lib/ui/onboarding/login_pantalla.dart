import 'package:flutter/material.dart';

import '../comun/boton_asincrono.dart';
import '../comun/guia_visual.dart';
import '../comun/tema.dart';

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
    // Sobre azul noche, como la portada de la guía impresa.
    return Theme(
      data: temaMarca(),
      child: Builder(builder: _contenido),
    );
  }

  Widget _contenido(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    final esquema = Theme.of(context).colorScheme;
    return PantallaPaso(
      contenido: [
        const SizedBox(height: 48),
        Text('ContextApp', style: estilos.headlineLarge?.copyWith(fontSize: 40)),
        const SizedBox(height: 12),
        Text(
          'Estudio de seguridad móvil de la FIIS–UNI. Ingresa con el correo y la '
          'contraseña de tu tarjeta.',
          style: estilos.bodyLarge?.copyWith(color: esquema.onSurfaceVariant),
        ),
        const SizedBox(height: 40),
        TextField(
          key: const Key('correo'),
          controller: _correo,
          keyboardType: TextInputType.emailAddress,
          textInputAction: TextInputAction.next,
          autocorrect: false,
          autofillHints: const [AutofillHints.username],
          decoration: const InputDecoration(labelText: 'Correo'),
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
            suffixIcon: IconButton(
              tooltip: _verClave ? 'Ocultar contraseña' : 'Mostrar contraseña',
              icon: Icon(_verClave ? Icons.visibility_off_outlined : Icons.visibility_outlined),
              onPressed: () => setState(() => _verClave = !_verClave),
            ),
          ),
          onChanged: (_) => setState(() {}),
        ),
      ],
      acciones: [
        BotonAsincrono(
          texto: 'Ingresar',
          alPresionar: _completo ? () => widget.alIngresar(_correo.text, _clave.text) : null,
        ),
        const NotaAlPie('¿Perdiste tu tarjeta u olvidaste la contraseña? Pídesela al equipo.'),
      ],
    );
  }
}
