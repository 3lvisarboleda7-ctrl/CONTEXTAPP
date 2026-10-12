import 'package:flutter/material.dart';

import '../comun/boton_asincrono.dart';

/// "Acceso a datos de uso" no se pide con un diálogo: el participante lo activa
/// a mano en Ajustes (PLAN §11.3, paso 3). Al volver a la app se comprueba solo.
class PermisoUsoPantalla extends StatelessWidget {
  const PermisoUsoPantalla({super.key, required this.alAbrirAjustes});

  final Future<void> Function() alAbrirAjustes;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Un permiso más')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            const Text(
              'Para saber qué tipo de app usas y cuándo, Android pide activar '
              '«Acceso a datos de uso» a mano.',
            ),
            const SizedBox(height: 16),
            const Text(
              '1. Toca «Abrir Ajustes».\n'
              '2. Busca ContextApp en la lista y entra.\n'
              '3. Activa «Permitir acceso al uso».\n'
              '4. Vuelve a esta app con el botón Atrás.',
            ),
            const SizedBox(height: 24),
            BotonAsincrono(texto: 'Abrir Ajustes', alPresionar: alAbrirAjustes),
          ],
        ),
      ),
    );
  }
}
