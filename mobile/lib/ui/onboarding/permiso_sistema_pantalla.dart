import 'package:flutter/material.dart';

import '../../datos/nativo/permisos_nativos.dart';
import '../comun/boton_asincrono.dart';
import '../comun/guia_visual.dart';

/// Pide un permiso de Android que el participante ya aceptó en el
/// consentimiento: ubicación "todo el tiempo" o actividad física.
///
/// "Ahora no" deja seguir sin él: el participante puede cambiar de opinión, y
/// el semáforo de la pantalla de estado se lo recuerda.
class PermisoSistemaPantalla extends StatefulWidget {
  const PermisoSistemaPantalla({
    super.key,
    required this.titulo,
    required this.icono,
    required this.explicacion,
    required this.pasos,
    required this.alPermitir,
    required this.alAbrirAjustes,
    required this.alOmitir,
  });

  final String titulo;
  final IconData icono;
  final String explicacion;
  final List<String> pasos;
  final Future<ResultadoPermiso> Function() alPermitir;
  final Future<void> Function() alAbrirAjustes;
  final VoidCallback alOmitir;

  @override
  State<PermisoSistemaPantalla> createState() => _PermisoSistemaPantallaState();
}

class _PermisoSistemaPantallaState extends State<PermisoSistemaPantalla> {
  bool _bloqueado = false;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.titulo)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Encabezado(icono: widget.icono, titulo: widget.titulo, texto: widget.explicacion),
            const SizedBox(height: 20),
            PasosNumerados(pasos: widget.pasos),
            const SizedBox(height: 24),
            if (_bloqueado) ...[
              const Text(
                'Android ya no muestra la pregunta. Ábrelo en Ajustes → Permisos y elige la '
                'opción indicada arriba.',
              ),
              const SizedBox(height: 12),
              BotonAsincrono(texto: 'Abrir Ajustes', alPresionar: widget.alAbrirAjustes),
            ] else
              BotonAsincrono(
                texto: 'Permitir',
                alPresionar: () async {
                  final r = await widget.alPermitir();
                  if (mounted && r == ResultadoPermiso.bloqueado) {
                    setState(() => _bloqueado = true);
                  }
                },
              ),
            const SizedBox(height: 8),
            TextButton(onPressed: widget.alOmitir, child: const Text('Ahora no')),
            Text(
              'Si eliges «Ahora no», puedes activarlo después desde la pantalla de estado.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Theme.of(context).colorScheme.onSurfaceVariant),
            ),
          ],
        ),
      ),
    );
  }
}
