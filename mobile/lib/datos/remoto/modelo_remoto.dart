import 'dart:typed_data';

import 'package:supabase_flutter/supabase_flutter.dart';

import '../../dominio/modelos/modelo_dueno.dart';
import 'sesion_compartida.dart';

/// El modelo del dueño en el servidor: su fila vigente de `modelos` (RLS: solo
/// la propia) y sus archivos en el bucket privado `modelos` (solo su carpeta).
abstract interface class ModeloRemoto {
  /// Nulo si el dueño no tiene un modelo vigente.
  Future<FichaModelo?> vigente();

  Future<Uint8List> bajar(String ruta);

  /// Si la sesión guardada sigue siendo la de ese participante.
  Future<bool> sigueSiendo(String participanteId);
}

class ModeloSupabase implements ModeloRemoto {
  ModeloSupabase([SupabaseClient? cliente]) : _cliente = cliente ?? Supabase.instance.client;

  final SupabaseClient _cliente;

  @override
  Future<FichaModelo?> vigente() async {
    await SesionCompartida(_cliente).alDia();
    final fila = await _cliente
        .from('modelos')
        .select(FichaModelo.columnas)
        .eq('vigente', true)
        .maybeSingle();
    return fila == null ? null : FichaModelo.desdeMapa(fila);
  }

  @override
  Future<Uint8List> bajar(String ruta) => _cliente.storage.from('modelos').download(ruta);

  @override
  Future<bool> sigueSiendo(String participanteId) async {
    await SesionCompartida(_cliente).alDia();
    return _cliente.auth.currentUser?.id == participanteId;
  }
}
