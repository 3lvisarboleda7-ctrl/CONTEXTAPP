import 'package:flutter/material.dart';

/// Ícono grande, título y una frase: lo primero que se ve en cada paso.
class Encabezado extends StatelessWidget {
  const Encabezado({super.key, required this.icono, required this.titulo, this.texto});

  final IconData icono;
  final String titulo;
  final String? texto;

  @override
  Widget build(BuildContext context) {
    final esquema = Theme.of(context).colorScheme;
    final estilos = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        CircleAvatar(
          radius: 30,
          backgroundColor: esquema.primaryContainer,
          child: Icon(icono, size: 32, color: esquema.onPrimaryContainer),
        ),
        const SizedBox(height: 16),
        Text(titulo, style: estilos.headlineSmall?.copyWith(fontWeight: FontWeight.w600)),
        if (texto != null) ...[
          const SizedBox(height: 8),
          Text(texto!, style: estilos.bodyLarge?.copyWith(color: esquema.onSurfaceVariant)),
        ],
      ],
    );
  }
}

/// Pasos con su número en un círculo, uno por línea: se siguen sin releer.
class PasosNumerados extends StatelessWidget {
  const PasosNumerados({super.key, required this.pasos});

  final List<String> pasos;

  @override
  Widget build(BuildContext context) {
    final esquema = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
        child: Column(
          children: [
            for (final (i, paso) in pasos.indexed)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    CircleAvatar(
                      radius: 13,
                      backgroundColor: esquema.secondary,
                      child: Text(
                        '${i + 1}',
                        style: TextStyle(
                          color: esquema.onSecondary,
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Padding(
                        padding: const EdgeInsets.only(top: 3),
                        child: Text(paso, style: Theme.of(context).textTheme.bodyLarge),
                      ),
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}
