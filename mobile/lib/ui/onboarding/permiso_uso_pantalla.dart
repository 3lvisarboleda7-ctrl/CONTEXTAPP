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
    return PantallaPaso(
      contenido: const [
        Encabezado(
          titulo: 'Acceso a datos de uso',
          texto:
              'Android pide activarlo a mano para que la app sepa qué tipo de app usas y '
              'cuándo. Nunca vemos qué haces dentro de ellas.',
        ),
        SizedBox(height: 28),
        PasosNumerados(
          pasos: [
            'Toca «Abrir Ajustes».',
            'Busca ContextApp en la lista y entra.',
            'Activa «Permitir acceso al uso».',
            'Vuelve con el botón Atrás.',
          ],
        ),
      ],
      acciones: [BotonAsincrono(texto: 'Abrir Ajustes', alPresionar: alAbrirAjustes)],
    );
  }
}
