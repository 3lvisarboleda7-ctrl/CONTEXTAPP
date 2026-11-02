import 'package:supabase_flutter/supabase_flutter.dart';

import 'sesion_compartida.dart';

/// La tabla `simulacros` (0007_simulacros.sql): delimita los conjuntos de
/// prueba A y B. La RLS solo deja abrir y cerrar los propios, y uno a la vez.
abstract interface class SimulacrosRemoto {
  /// Abre la fila y devuelve su id.
  Future<String> abrir({required String escenario, required DateTime inicio});

  /// Escribe `terminado_en`. Repetirlo con la misma hora no cambia nada.
  Future<void> cerrar({required String id, required DateTime fin});
}

class SimulacrosSupabase implements SimulacrosRemoto {
  SimulacrosSupabase([SupabaseClient? cliente]) : _cliente = cliente ?? Supabase.instance.client;

  final SupabaseClient _cliente;

  /// `participante_id` no va: la columna tiene `default auth.uid()`.
  @override
  Future<String> abrir({required String escenario, required DateTime inicio}) async {
    await SesionCompartida(_cliente).alDia();
    final fila = await _cliente
        .from('simulacros')
        .insert({'escenario': escenario, 'iniciado_en': inicio.toUtc().toIso8601String()})
        .select('id')
        .single();
    return fila['id'] as String;
  }

  @override
  Future<void> cerrar({required String id, required DateTime fin}) async {
    await SesionCompartida(_cliente).alDia();
    await _cliente
        .from('simulacros')
        .update({'terminado_en': fin.toUtc().toIso8601String()})
        .eq('id', id);
  }
}
