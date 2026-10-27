import 'package:flutter/material.dart';

/// Pantalla de un paso: el contenido se desplaza y lo que hay que tocar queda
/// fijo abajo, al alcance del pulgar, como en los Ajustes de Android.
class PantallaPaso extends StatelessWidget {
  const PantallaPaso({super.key, required this.contenido, required this.acciones});

  final List<Widget> contenido;
  final List<Widget> acciones;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.fromLTRB(24, 40, 24, 24),
                children: contenido,
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: acciones,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Título y una frase: lo primero que se lee en cada paso.
class Encabezado extends StatelessWidget {
  const Encabezado({super.key, required this.titulo, this.texto});

  final String titulo;
  final String? texto;

  @override
  Widget build(BuildContext context) {
    final esquema = Theme.of(context).colorScheme;
    final estilos = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(titulo, style: estilos.headlineMedium),
        if (texto != null) ...[
          const SizedBox(height: 12),
          Text(texto!, style: estilos.bodyLarge?.copyWith(color: esquema.onSurfaceVariant)),
        ],
      ],
    );
  }
}

/// Pasos numerados, uno por línea: se siguen sin releer.
class PasosNumerados extends StatelessWidget {
  const PasosNumerados({super.key, required this.pasos});

  final List<String> pasos;

  @override
  Widget build(BuildContext context) {
    final esquema = Theme.of(context).colorScheme;
    final estilo = Theme.of(context).textTheme.bodyLarge;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (final (i, paso) in pasos.indexed)
          Padding(
            padding: const EdgeInsets.only(bottom: 14),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SizedBox(
                  width: 28,
                  child: Text(
                    '${i + 1}.',
                    style: estilo?.copyWith(
                      color: esquema.onSurfaceVariant,
                      fontFeatures: const [FontFeature.tabularFigures()],
                    ),
                  ),
                ),
                Expanded(child: Text(paso, style: estilo)),
              ],
            ),
          ),
      ],
    );
  }
}

/// Texto pequeño y gris bajo los botones: ayuda que no compite con la acción.
class NotaAlPie extends StatelessWidget {
  const NotaAlPie(this.texto, {super.key});

  final String texto;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Text(
        texto,
        textAlign: TextAlign.center,
        style: Theme.of(context).textTheme.bodySmall
            ?.copyWith(color: Theme.of(context).colorScheme.onSurfaceVariant, height: 1.4),
      ),
    );
  }
}
