import 'package:flutter/material.dart';

import '../../core/entorno.dart';
import '../../datos/nativo/captura_nativa.dart';
import '../comun/boton_asincrono.dart';

/// Pantalla principal tras el onboarding. Por ahora muestra el código y si la
/// captura está activa; el semáforo completo de PLAN §14.1 (S7) llega después.
class EstadoPantalla extends StatefulWidget {
  const EstadoPantalla({
    super.key,
    required this.entorno,
    required this.codigo,
    required this.captura,
    required this.alCerrarSesion,
  });

  final Entorno entorno;
  final Future<String> codigo;
  final CapturaNativa captura;
  final Future<void> Function() alCerrarSesion;

  @override
  State<EstadoPantalla> createState() => _EstadoPantallaState();
}

class _EstadoPantallaState extends State<EstadoPantalla> {
  late Future<EstadoCapturaNativa> _estado = widget.captura.estado();

  void _refrescar() => setState(() {
    _estado = widget.captura.estado();
  });

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('ContextApp')),
      body: RefreshIndicator(
        onRefresh: () async => _refrescar(),
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            FutureBuilder(
              future: widget.codigo,
              builder: (context, codigo) =>
                  Text('Participante ${codigo.data ?? '…'}', style: estilos.headlineSmall),
            ),
            const SizedBox(height: 16),
            FutureBuilder(
              future: _estado,
              builder: (context, s) {
                final estado = s.data;
                if (estado == null) return const LinearProgressIndicator();
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: Icon(
                        estado.activa ? Icons.check_circle : Icons.pause_circle,
                        color: estado.activa ? Colors.green : Colors.orange,
                      ),
                      title: Text(estado.activa ? 'Capturando' : 'Captura apagada'),
                      subtitle: Text('${estado.pendientes} registros esperando envío'),
                    ),
                    // En dev la captura no arranca sola (Entorno.capturaPorDefecto).
                    if (!estado.activa && widget.entorno == Entorno.dev)
                      BotonAsincrono(
                        texto: 'Activar captura (dev)',
                        alPresionar: () async {
                          await widget.captura.activar();
                          _refrescar();
                        },
                      ),
                  ],
                );
              },
            ),
            if (widget.entorno == Entorno.dev) ...[
              const SizedBox(height: 32),
              OutlinedButton(onPressed: widget.alCerrarSesion, child: const Text('Cerrar sesión')),
            ],
          ],
        ),
      ),
    );
  }
}
