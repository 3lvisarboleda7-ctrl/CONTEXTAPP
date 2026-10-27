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
    required this.explicacion,
    required this.pasos,
    required this.alPermitir,
    required this.alAbrirAjustes,
    required this.alOmitir,
  });

  final String titulo;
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
    return PantallaPaso(
      contenido: [
        Encabezado(titulo: widget.titulo, texto: widget.explicacion),
        const SizedBox(height: 28),
        PasosNumerados(pasos: widget.pasos),
        if (_bloqueado)
          Text(
            'Android ya no muestra la pregunta. Toca «Abrir Ajustes», entra en Permisos y '
            'elige la opción de arriba.',
            style: Theme.of(context).textTheme.bodyLarge,
          ),
      ],
      acciones: [
        if (_bloqueado)
          BotonAsincrono(texto: 'Abrir Ajustes', alPresionar: widget.alAbrirAjustes)
        else
          BotonAsincrono(
            texto: 'Permitir',
            alPresionar: () async {
              final r = await widget.alPermitir();
              if (mounted && r == ResultadoPermiso.bloqueado) {
                setState(() => _bloqueado = true);
              }
            },
          ),
        const SizedBox(height: 4),
        TextButton(onPressed: widget.alOmitir, child: const Text('Ahora no')),
      ],
    );
  }
}
