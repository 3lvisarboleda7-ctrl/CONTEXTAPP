import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'tema.dart';

/// En qué paso del registro va el participante. Lo pone `FlujoInicio` alrededor
/// de cada pantalla, y [PantallaPaso] lo dibuja arriba.
class ProgresoPaso extends InheritedWidget {
  const ProgresoPaso({super.key, required this.actual, required this.total, required super.child});

  final int actual;
  final int total;

  static ProgresoPaso? de(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<ProgresoPaso>();

  @override
  bool updateShouldNotify(ProgresoPaso anterior) =>
      anterior.actual != actual || anterior.total != total;
}

/// Pantalla de un paso: el contenido se desplaza y lo que hay que tocar queda
/// fijo abajo, al alcance del pulgar, como en los Ajustes de Android.
class PantallaPaso extends StatelessWidget {
  const PantallaPaso({super.key, required this.contenido, required this.acciones});

  final List<Widget> contenido;
  final List<Widget> acciones;

  @override
  Widget build(BuildContext context) {
    final progreso = ProgresoPaso.de(context);
    final oscuro = Theme.of(context).brightness == Brightness.dark;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: oscuro ? barrasSobreAzul : barrasSobreBlanco,
      child: Scaffold(
        body: SafeArea(
          child: Column(
            children: [
              if (progreso != null)
                Padding(
                  padding: const EdgeInsets.fromLTRB(24, 16, 24, 0),
                  child: _BarraProgreso(actual: progreso.actual, total: progreso.total),
                ),
              Expanded(
                child: ListView(
                  padding: EdgeInsets.fromLTRB(24, progreso == null ? 40 : 32, 24, 24),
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
      ),
    );
  }
}

/// Un segmento por paso: los hechos y el actual en naranja, el resto en gris.
class _BarraProgreso extends StatelessWidget {
  const _BarraProgreso({required this.actual, required this.total});

  final int actual;
  final int total;

  @override
  Widget build(BuildContext context) {
    final esquema = Theme.of(context).colorScheme;
    return Semantics(
      label: 'Paso $actual de $total',
      child: Row(
        children: [
          for (var i = 0; i < total; i++) ...[
            if (i > 0) const SizedBox(width: 6),
            Expanded(
              child: Container(
                height: 4,
                decoration: BoxDecoration(
                  color: i < actual ? esquema.secondary : esquema.outlineVariant,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
          ],
        ],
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
