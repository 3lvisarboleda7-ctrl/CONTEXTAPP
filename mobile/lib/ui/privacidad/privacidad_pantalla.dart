import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../core/errores.dart';
import '../../datos/remoto/apps_criticas_remoto.dart';
import '../../dominio/modelos/consentimiento.dart';
import '../../servicios/apps_criticas.dart';
import '../../servicios/privacidad.dart';
import 'apps_criticas_pantalla.dart';

/// Los derechos del participante (CONSENTIMIENTO.md → Tus derechos).
class PrivacidadPantalla extends StatefulWidget {
  const PrivacidadPantalla({
    super.key,
    required this.privacidad,
    required this.capturaActiva,
    required this.alRetirarse,
  });

  final Privacidad privacidad;
  final bool capturaActiva;

  /// Después de retirarse: la app vuelve al inicio.
  final VoidCallback alRetirarse;

  @override
  State<PrivacidadPantalla> createState() => _PrivacidadPantallaState();
}

class _PrivacidadPantallaState extends State<PrivacidadPantalla> {
  late bool _activa = widget.capturaActiva;
  late Future<Map<TipoConsentimiento, String>> _vigentes = widget.privacidad.consentimientos();
  final _cambiando = <TipoConsentimiento>{};
  bool _retirando = false;

  Privacidad get _p => widget.privacidad;

  void _avisar(String texto) =>
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(texto)));

  Future<void> _cambiarConsentimiento(TipoConsentimiento tipo, bool vigente) async {
    setState(() => _cambiando.add(tipo));
    try {
      await _p.cambiarConsentimiento(tipo, vigente: vigente);
    } catch (e) {
      if (mounted) _avisar(mensajeDeError(e));
    }
    if (!mounted) return;
    setState(() {
      _cambiando.remove(tipo);
      _vigentes = _p.consentimientos();
    });
  }

  Future<void> _confirmarRetiro() async {
    final confirmado = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('¿Retirarte del estudio?'),
        content: const Text(
          'La app deja de recoger datos, se borra lo que hay en este celular y el equipo borra '
          'lo tuyo del servidor. No se puede deshacer. No afecta tu nota ni nada más.',
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancelar')),
          FilledButton(
            key: const Key('confirmar_retiro'),
            style: FilledButton.styleFrom(backgroundColor: Theme.of(context).colorScheme.error),
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Retirarme'),
          ),
        ],
      ),
    );
    if (confirmado != true) return;
    setState(() => _retirando = true);
    try {
      await _p.retirarse();
      if (mounted) widget.alRetirarse();
    } catch (e) {
      if (!mounted) return;
      setState(() => _retirando = false);
      _avisar(mensajeDeError(e));
    }
  }

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('Privacidad')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Text('Captura', style: estilos.titleMedium),
          SwitchListTile(
            key: const Key('captura_activa'),
            contentPadding: EdgeInsets.zero,
            title: Text(_activa ? 'Recogiendo datos' : 'En pausa'),
            subtitle: const Text(
              'Puedes pausarla unos días. Lo que pase durante la pausa no se recoge.',
            ),
            value: _activa,
            onChanged: (valor) async {
              try {
                valor ? await _p.reanudar() : await _p.pausar();
                if (mounted) setState(() => _activa = valor);
              } catch (e) {
                if (mounted) _avisar(mensajeDeError(e));
              }
            },
          ),
          const Divider(height: 32),
          Text('Qué datos aceptas', style: estilos.titleMedium),
          const SizedBox(height: 4),
          const Text('Puedes quitar un tipo de dato y dejar el resto.'),
          FutureBuilder(
            future: _vigentes,
            builder: (context, s) {
              if (s.hasError) return Text(mensajeDeError(s.error!));
              final vigentes = s.data;
              if (vigentes == null) return const LinearProgressIndicator();
              return Column(
                children: [
                  for (final tipo in TipoConsentimiento.values.where((t) => !t.obligatorio))
                    SwitchListTile(
                      key: Key('permiso_${tipo.codigo}'),
                      contentPadding: EdgeInsets.zero,
                      title: Text(tipo.titulo),
                      subtitle: Text(tipo.descripcion),
                      value: vigentes.containsKey(tipo),
                      onChanged: _cambiando.contains(tipo)
                          ? null
                          : (v) => _cambiarConsentimiento(tipo, v),
                    ),
                ],
              );
            },
          ),
          const Divider(height: 32),
          Text('Apps críticas', style: estilos.titleMedium),
          const SizedBox(height: 4),
          const Text('Las que te preocuparía que otra persona abra en tu celular.'),
          const SizedBox(height: 8),
          OutlinedButton(
            key: const Key('abrir_apps_criticas'),
            onPressed: () => Navigator.push(
              context,
              MaterialPageRoute<void>(
                builder: (_) => AppsCriticasPantalla(
                  appsCriticas: AppsCriticas(
                    base: _p.base,
                    captura: _p.captura,
                    remoto: AppsCriticasSupabase(),
                  ),
                ),
              ),
            ),
            child: const Text('Marcar mis apps críticas'),
          ),
          const Divider(height: 32),
          Text('Tus datos', style: estilos.titleMedium),
          const SizedBox(height: 8),
          OutlinedButton(
            onPressed: () => Navigator.push(
              context,
              MaterialPageRoute<void>(
                builder: (_) => CopiaDatosPantalla(copia: _p.copiaDeMisDatos()),
              ),
            ),
            child: const Text('Ver una copia de lo que el servidor tiene de mí'),
          ),
          const SizedBox(height: 32),
          Text('Retirarte del estudio', style: estilos.titleMedium),
          const SizedBox(height: 4),
          const Text('Sin dar explicaciones. Hace falta conexión a internet.'),
          const SizedBox(height: 8),
          // No es un BotonAsincrono: mientras el diálogo pregunta no hay nada
          // que esperar, y el indicador de carga recién va tras confirmar.
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              style: FilledButton.styleFrom(backgroundColor: Theme.of(context).colorScheme.error),
              onPressed: _retirando ? null : _confirmarRetiro,
              child: _retirando
                  ? const SizedBox.square(
                      dimension: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Retirarme del estudio'),
            ),
          ),
        ],
      ),
    );
  }
}

/// Derecho de acceso: la copia que devuelve `fn_exportar_datos` (coordenadas a
/// 3 decimales), para leerla o copiarla.
class CopiaDatosPantalla extends StatelessWidget {
  const CopiaDatosPantalla({super.key, required this.copia});

  final Future<Map<String, Object?>> copia;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Copia de mis datos')),
      body: FutureBuilder(
        future: copia,
        builder: (context, s) {
          if (s.hasError) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Text(mensajeDeError(s.error!)),
              ),
            );
          }
          final datos = s.data;
          if (datos == null) return const Center(child: CircularProgressIndicator());
          final texto = const JsonEncoder.withIndent('  ').convert(datos);
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              OutlinedButton.icon(
                onPressed: () async {
                  await Clipboard.setData(ClipboardData(text: texto));
                  if (context.mounted) {
                    ScaffoldMessenger.of(context)
                        .showSnackBar(const SnackBar(content: Text('Copiado')));
                  }
                },
                icon: const Icon(Icons.copy),
                label: const Text('Copiar'),
              ),
              const SizedBox(height: 12),
              SelectableText(texto, style: const TextStyle(fontFamily: 'monospace', fontSize: 12)),
            ],
          );
        },
      ),
    );
  }
}
