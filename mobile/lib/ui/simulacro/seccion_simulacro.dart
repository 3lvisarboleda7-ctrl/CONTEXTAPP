import 'package:flutter/material.dart';
import 'package:supabase_flutter/supabase_flutter.dart' show AuthException, AuthRetryableFetchException, PostgrestException;

import '../../dominio/modelos/simulacro.dart';
import '../../servicios/simulacros.dart';
import '../comun/boton_asincrono.dart';
import '../comun/tema.dart';

/// Por qué no se pudo abrir. El 25/11 decía «hace falta internet» también cuando
/// el servidor contestaba que no (una cuenta de dev sin día 1), y se buscó en la
/// red un problema que no estaba ahí. Los avisos son los de 0017 y 0021.
String porQueNoSeInicio(Object error) {
  // Sin red, con la sesión vencida no se puede renovar, y eso también llega como
  // AuthException: pedir que vuelva a entrar cerraría una sesión sana.
  if (error is AuthException && error is! AuthRetryableFetchException) {
    return 'No se pudo iniciar: hay que volver a entrar con tu cuenta.';
  }
  if (error is! PostgrestException) {
    return 'No se pudo iniciar: hace falta internet para registrarlo.';
  }
  // La unicidad la impone un índice, no el trigger: llega con su código.
  if (error.code == '23505') return 'No se pudo iniciar: ya hay un simulacro abierto.';
  return switch (error.hint) {
    'fuera_de_ventana_simulacros' =>
      'No se pudo iniciar: esta cuenta no está en sus días de simulacros. Avísale al equipo.',
    'sin_consentimiento' => 'No se pudo iniciar: falta aceptar el consentimiento de simulacros.',
    'participante_retirado' => 'No se pudo iniciar: esta cuenta se retiró del estudio.',
    'sobre_invalido' => 'No se pudo iniciar: revisa que la fecha y la hora del celular estén bien.',
    _ => 'No se pudo iniciar: el servidor no lo aceptó. Avísale al equipo.',
  };
}

/// «Modo simulacro» en la pantalla de estado (PLAN §6.5). Solo se muestra a
/// quien aceptó el consentimiento de simulacros, o mientras hay uno en curso.
class SeccionSimulacro extends StatelessWidget {
  const SeccionSimulacro({
    super.key,
    required this.simulacros,
    required this.enCurso,
    required this.alCambiar,
  });

  final Simulacros simulacros;
  final PeriodoSimulacro? enCurso;
  final VoidCallback alCambiar;

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    final enCurso = this.enCurso;
    if (enCurso == null) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Simulacros', style: estilos.titleMedium),
          const SizedBox(height: 4),
          Text(
            'Solo con alguien del equipo presente. Actívalo antes de pasarle el celular a la '
            'otra persona, y termínalo cuando te lo devuelva.',
            style: estilos.bodyMedium?.copyWith(
              color: Theme.of(context).colorScheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: 12),
          OutlinedButton(
            key: const Key('iniciar_simulacro'),
            onPressed: () => _elegirEscenario(context),
            child: const Text('Iniciar un simulacro'),
          ),
        ],
      );
    }

    final hora = MaterialLocalizations.of(context);
    String hhmm(DateTime t) => hora.formatTimeOfDay(TimeOfDay.fromDateTime(t.toLocal()));
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: naranjaContextApp.withValues(alpha: 0.08),
        border: Border.all(color: naranjaContextApp.withValues(alpha: 0.4)),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'Simulacro ${enCurso.escenario.codigo} en curso',
            style: estilos.titleMedium?.copyWith(color: naranjaContextApp),
          ),
          const SizedBox(height: 4),
          Text(
            'Desde las ${hhmm(enCurso.inicio)}. Todo lo que se use ahora cuenta como otra '
            'persona. Si no lo terminas, se cierra solo a las ${hhmm(enCurso.finEfectivo)}.',
            style: estilos.bodyMedium,
          ),
          const SizedBox(height: 12),
          BotonAsincrono(
            key: const Key('terminar_simulacro'),
            texto: 'Terminar simulacro',
            alPresionar: () async {
              await simulacros.terminar();
              alCambiar();
            },
          ),
        ],
      ),
    );
  }

  Future<void> _elegirEscenario(BuildContext context) async {
    final escenario = await showModalBottomSheet<Escenario>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(24, 0, 24, 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('¿Qué escenario es?', style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              for (final e in Escenario.values)
                ListTile(
                  key: Key('escenario_${e.codigo}'),
                  leading: CircleAvatar(child: Text(e.codigo)),
                  title: Text(e.titulo),
                  subtitle: Text(e.descripcion),
                  onTap: () => Navigator.pop(context, e),
                ),
            ],
          ),
        ),
      ),
    );
    if (escenario == null || !context.mounted) return;
    try {
      await simulacros.iniciar(escenario);
    } on StateError {
      // Otro motor lo abrió entretanto: basta con mostrarlo.
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(porQueNoSeInicio(e))));
      }
      return;
    }
    alCambiar();
  }
}
