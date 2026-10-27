import 'package:flutter/material.dart';

import '../comun/boton_asincrono.dart';
import '../comun/guia_visual.dart';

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
            const Encabezado(
              icono: Icons.apps_outlined,
              titulo: 'Acceso a datos de uso',
              texto:
                  'Para saber qué tipo de app usas y cuándo, Android pide activar '
                  '«Acceso a datos de uso» a mano. Nunca vemos qué haces dentro de las apps.',
            ),
            const SizedBox(height: 20),
            const PasosNumerados(
              pasos: [
                'Toca «Abrir Ajustes».',
                'Busca ContextApp en la lista y entra.',
                'Activa «Permitir acceso al uso».',
                'Vuelve a esta app con el botón Atrás.',
              ],
            ),
            const SizedBox(height: 24),
            BotonAsincrono(texto: 'Abrir Ajustes', alPresionar: alAbrirAjustes),
          ],
        ),
      ),
    );
  }
}
