import 'package:flutter/material.dart';

import '../../core/entorno.dart';
import '../../core/errores.dart';
import '../../datos/nativo/captura_nativa.dart';
import '../../servicios/sincronizador.dart';
import '../comun/boton_asincrono.dart';

/// Pantalla principal tras el onboarding. Por ahora muestra el código y si la
/// captura está activa; el semáforo completo de PLAN §14.1 (S7) llega después.
class EstadoPantalla extends StatefulWidget {
  const EstadoPantalla({
    super.key,
    required this.entorno,
    required this.codigo,
    required this.captura,
    required this.sincronizador,
    required this.alCerrarSesion,
  });

  final Entorno entorno;
  final Future<String> codigo;
  final CapturaNativa captura;
  final Sincronizador sincronizador;
  final Future<void> Function() alCerrarSesion;

  @override
  State<EstadoPantalla> createState() => _EstadoPantallaState();
}

typedef _Resumen = ({EstadoCapturaNativa captura, int enOutbox, DateTime? ultimoEnvio});

class _EstadoPantallaState extends State<EstadoPantalla> {
  late Future<_Resumen> _resumen = _leer();
  String? _errorEnvio;

  @override
  void initState() {
    super.initState();
    // Al abrir la app se envía lo pendiente sin esperar al worker.
    _sincronizar();
  }

  Future<_Resumen> _leer() async => (
    captura: await widget.captura.estado(),
    enOutbox: await widget.sincronizador.enOutbox(),
    ultimoEnvio: await widget.sincronizador.ultimoEnvio(),
  );

  void _refrescar() => setState(() {
    _resumen = _leer();
  });

  Future<void> _sincronizar() async {
    String? error;
    try {
      await widget.sincronizador.sincronizar();
    } catch (e) {
      error = mensajeDeError(e);
    }
    if (!mounted) return;
    setState(() {
      _errorEnvio = error;
      _resumen = _leer();
    });
  }

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('ContextApp')),
      body: RefreshIndicator(
        onRefresh: _sincronizar,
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
              future: _resumen,
              builder: (context, s) {
                final resumen = s.data;
                if (resumen == null) return const LinearProgressIndicator();
                final estado = resumen.captura;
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
                      subtitle: Text(
                        '${estado.pendientes + resumen.enOutbox} registros esperando envío',
                      ),
                    ),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: const Icon(Icons.cloud_upload_outlined),
                      title: Text(_textoUltimoEnvio(resumen.ultimoEnvio)),
                      subtitle: _errorEnvio == null ? null : Text(_errorEnvio!),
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

String _textoUltimoEnvio(DateTime? instante) {
  if (instante == null) return 'Todavía no se envió nada';
  final hace = DateTime.now().difference(instante);
  if (hace.inMinutes < 1) return 'Último envío: hace un momento';
  if (hace.inHours < 1) return 'Último envío: hace ${hace.inMinutes} min';
  if (hace.inDays < 1) return 'Último envío: hace ${hace.inHours} h';
  return 'Último envío: hace ${hace.inDays} días';
}
