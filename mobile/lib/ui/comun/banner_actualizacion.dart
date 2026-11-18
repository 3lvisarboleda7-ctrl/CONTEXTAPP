import 'package:flutter/material.dart';

import 'tema.dart';

/// Franja arriba de todas las pantallas cuando hay una versión nueva publicada.
///
/// Vive por encima del Navigator (`ContextApp.builder`), así que se ve también
/// en el login y el onboarding: no depende de tener sesión. Mientras hay una
/// hoja de actualización abierta no se muestra (`ConAvisoActualizacion`).
///
/// En recolección, «Actualizar» abre la APK en el navegador, que la descarga y
/// ofrece instalarla. Descargarla dentro de la app pide REQUEST_INSTALL_PACKAGES,
/// que no está en la lista congelada de la APK de los participantes (PLAN
/// §11.2); el navegador ya tiene ese permiso, porque con él se instaló la app
/// desde el QR. En dev ([enApp]) sí se descarga dentro de la app: ese flavor
/// declara el permiso en su propio manifiesto.
class BannerActualizacion extends StatelessWidget {
  const BannerActualizacion({super.key, required this.alActualizar, this.enApp = false});

  final VoidCallback alActualizar;
  final bool enApp;

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    return Material(
      color: azulContextApp,
      child: SafeArea(
        bottom: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 12, 16, 14),
          child: Row(
            children: [
              const Icon(Icons.system_update_alt_rounded, color: Color(0xB3FFFFFF), size: 22),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Hay una versión nueva',
                      style: estilos.titleSmall?.copyWith(color: Colors.white, fontWeight: FontWeight.w600),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      enApp
                          ? 'Se descarga aquí mismo. Al terminar, Android te pide confirmar.'
                          : 'Se descarga en el navegador. Al terminar, ábrela e instálala.',
                      style: estilos.bodySmall?.copyWith(color: const Color(0xB3FFFFFF), height: 1.35),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              FilledButton(
                onPressed: alActualizar,
                style: FilledButton.styleFrom(
                  backgroundColor: Colors.white,
                  foregroundColor: azulContextApp,
                  minimumSize: const Size(0, 40),
                  padding: const EdgeInsets.symmetric(horizontal: 18),
                  shape: const StadiumBorder(),
                  textStyle: estilos.labelLarge?.copyWith(fontSize: 14),
                ),
                child: const Text('Actualizar'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
