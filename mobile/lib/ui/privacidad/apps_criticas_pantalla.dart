import 'package:flutter/material.dart';

import '../../core/errores.dart';
import '../../servicios/apps_criticas.dart';

/// «Mis apps críticas» (issue #41): las que, si las abre otra persona, le
/// preocuparían al dueño. Lo que se marca aquí cambia solo `esCritica` de lo
/// que se capture desde ahora.
class AppsCriticasPantalla extends StatefulWidget {
  const AppsCriticasPantalla({super.key, required this.appsCriticas});

  final AppsCriticas appsCriticas;

  @override
  State<AppsCriticasPantalla> createState() => _AppsCriticasPantallaState();
}

class _AppsCriticasPantallaState extends State<AppsCriticasPantalla> {
  // La lista se carga una sola vez: recargarla tras cada marca mostraba la
  // ruedita, volvía arriba y reordenaba las apps bajo el dedo.
  late final Future<List<OpcionApp>> _opciones = widget.appsCriticas.opciones();

  /// Cómo se ve cada app que se tocó en esta pantalla. La marca aparece al
  /// instante y se guarda por detrás; si falla, vuelve a como estaba.
  final _marcadas = <String, bool>{};
  final _guardando = <String>{};
  String _filtro = '';

  bool _estaMarcada(OpcionApp app) => _marcadas[app.paquete] ?? app.marcada;

  Future<void> _cambiar(OpcionApp app, bool marcada) async {
    // Un segundo toque mientras se guarda el primero se ignora, sin poner la
    // casilla en gris: así no hay dos guardados cruzados de la misma app.
    if (!_guardando.add(app.paquete)) return;
    final antes = _estaMarcada(app);
    setState(() => _marcadas[app.paquete] = marcada);
    try {
      await widget.appsCriticas.cambiar(app, marcada: marcada);
    } catch (e) {
      if (mounted) {
        setState(() => _marcadas[app.paquete] = antes);
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(mensajeDeError(e))));
      }
    } finally {
      _guardando.remove(app.paquete);
    }
  }

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('Mis apps críticas')),
      body: FutureBuilder(
        future: _opciones,
        builder: (context, s) {
          if (s.hasError) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Text(mensajeDeError(s.error!)),
              ),
            );
          }
          final opciones = s.data;
          if (opciones == null) return const Center(child: CircularProgressIndicator());
          final filtro = _filtro.trim().toLowerCase();
          final visibles = filtro.isEmpty
              ? opciones
              : opciones.where((o) => o.nombre.toLowerCase().contains(filtro)).toList();
          return ListView(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
            children: [
              Text(
                'Marca las apps que te preocuparía que otra persona abra: correo, fotos, '
                'redes, trabajo. Los bancos y billeteras de nuestra lista ya vienen marcados.',
                style: estilos.bodyLarge,
              ),
              const SizedBox(height: 8),
              Text(
                'La lista de tus apps no sale del celular. De las que marques, solo se guarda '
                'en el servidor el nombre de las que están en nuestra lista pública; las demás '
                'quedan aquí y viajan como código, igual que siempre.',
                style: estilos.bodyMedium?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 16),
              TextField(
                key: const Key('buscar_app'),
                decoration: const InputDecoration(
                  prefixIcon: Icon(Icons.search),
                  hintText: 'Buscar una app',
                ),
                onChanged: (texto) => setState(() => _filtro = texto),
              ),
              const SizedBox(height: 8),
              for (final app in visibles)
                CheckboxListTile(
                  key: Key('app_${app.paquete}'),
                  contentPadding: EdgeInsets.zero,
                  title: Text(app.nombre),
                  subtitle: app.criticaParaTodos ? const Text('Crítica para todos') : null,
                  value: app.criticaParaTodos || _estaMarcada(app),
                  onChanged: app.criticaParaTodos ? null : (v) => _cambiar(app, v ?? false),
                ),
              if (visibles.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 24),
                  child: Text('Ninguna app coincide.', textAlign: TextAlign.center),
                ),
            ],
          );
        },
      ),
    );
  }
}
