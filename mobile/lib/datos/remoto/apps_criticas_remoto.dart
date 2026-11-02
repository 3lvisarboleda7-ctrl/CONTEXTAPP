import 'package:supabase_flutter/supabase_flutter.dart';

import '../../dominio/modelos/catalogo.dart';
import 'catalogo_remoto.dart';
import 'sesion_compartida.dart';

/// `apps_criticas_participante` (0003_catalogo_apps.sql). Guarda el paquete en
/// claro, así que solo recibe apps del catálogo público (CONSENTIMIENTO.md:
/// el nombre exacto solo se guarda si está en esa lista).
abstract interface class AppsCriticasRemoto {
  /// El catálogo con las críticas propias que ya están en el servidor.
  Future<Catalogo> catalogo();

  Future<void> marcar(String paquete);

  Future<void> desmarcar(String paquete);
}

class AppsCriticasSupabase implements AppsCriticasRemoto {
  AppsCriticasSupabase([SupabaseClient? cliente]) : _cliente = cliente ?? Supabase.instance.client;

  final SupabaseClient _cliente;

  @override
  Future<Catalogo> catalogo() async {
    await SesionCompartida(_cliente).alDia();
    return descargarCatalogo(_cliente);
  }

  /// `participante_id` no va: la columna tiene `default auth.uid()`. Marcar
  /// dos veces no falla.
  @override
  Future<void> marcar(String paquete) async {
    await SesionCompartida(_cliente).alDia();
    await _cliente
        .from('apps_criticas_participante')
        .upsert(
          {'paquete': paquete},
          onConflict: 'participante_id,paquete',
          ignoreDuplicates: true,
        );
  }

  @override
  Future<void> desmarcar(String paquete) async {
    await SesionCompartida(_cliente).alDia();
    await _cliente.from('apps_criticas_participante').delete().eq('paquete', paquete);
  }
}
