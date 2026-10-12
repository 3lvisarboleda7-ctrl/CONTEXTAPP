import 'package:supabase_flutter/supabase_flutter.dart';

import '../../dominio/modelos/catalogo.dart';

/// `catalogo_apps` (público para la app) y las apps críticas propias del
/// participante (`apps_criticas_participante`, RLS: solo las suyas).
Future<Catalogo> descargarCatalogo([SupabaseClient? cliente]) async {
  final c = cliente ?? Supabase.instance.client;
  final apps = await c.from('catalogo_apps').select('paquete, categoria, es_critica');
  final propias = await c.from('apps_criticas_participante').select('paquete');
  return Catalogo(
    apps: {
      for (final a in apps)
        a['paquete'] as String: AppCatalogo(
          categoria: a['categoria'] as String,
          esCritica: a['es_critica'] as bool,
        ),
    },
    criticasPropias: {for (final p in propias) p['paquete'] as String},
  );
}
