import 'package:flutter/material.dart';

/// Franja arriba de todas las pantallas cuando hay una versión nueva publicada.
///
/// Vive por encima del Navigator (`ContextApp.builder`), así que se ve también
/// en el login y el onboarding: no depende de tener sesión.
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
    final esquema = Theme.of(context).colorScheme;
    final estilos = Theme.of(context).textTheme;
    return Material(
      color: esquema.primary,
      child: SafeArea(
        bottom: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
          child: Row(
            children: [
              Icon(Icons.system_update, color: esquema.onPrimary),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Hay una versión nueva',
                      style: estilos.labelLarge?.copyWith(color: esquema.onPrimary),
                    ),
                    Text(
                      enApp
                          ? 'Se descarga aquí mismo. Al terminar, Android te pide confirmar.'
                          : 'Se descarga en el navegador. Al terminar, ábrela e instálala.',
                      style: estilos.bodySmall?.copyWith(color: esquema.onPrimary),
                    ),
                  ],
                ),
              ),
              TextButton(
                onPressed: alActualizar,
                style: TextButton.styleFrom(foregroundColor: esquema.onPrimary),
                child: const Text('Actualizar'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
