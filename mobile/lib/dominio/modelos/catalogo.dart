import 'dart:convert';

import 'package:crypto/crypto.dart';

/// Categorías de `contracts/eventos/uso.registrado.v1.json` y del dominio
/// `categoria_app` de `supabase/migrations/0003_catalogo_apps.sql`.
const categoriasApp = {
  'banca', 'billetera', 'pagos', 'correo', 'autenticador', 'mensajeria', 'redes', //
  'entretenimiento', 'productividad', 'navegador', 'compras', 'transporte', 'utilidades', 'otro',
};

class AppCatalogo {
  const AppCatalogo({required this.categoria, required this.esCritica});

  final String categoria;
  final bool esCritica;
}

/// Cómo viaja una app al servidor: en claro solo si está en el catálogo.
class AppResuelta {
  const AppResuelta({
    this.paquete,
    this.paqueteHash,
    required this.categoria,
    required this.esCritica,
  }) : assert((paquete == null) != (paqueteHash == null));

  final String? paquete;
  final String? paqueteHash;
  final String categoria;
  final bool esCritica;
}

/// `catalogo_apps` más las apps que el participante marcó como críticas.
class Catalogo {
  const Catalogo({required this.apps, this.criticasPropias = const {}});

  factory Catalogo.desdeJson(String texto) {
    final j = jsonDecode(texto) as Map<String, Object?>;
    return Catalogo(
      apps: {
        for (final MapEntry(:key, :value) in (j['apps']! as Map<String, Object?>).entries)
          if (value case {'categoria': final String categoria, 'esCritica': final bool critica})
            key: AppCatalogo(categoria: categoria, esCritica: critica),
      },
      criticasPropias: {...(j['criticasPropias']! as List).cast<String>()},
    );
  }

  final Map<String, AppCatalogo> apps;
  final Set<String> criticasPropias;

  /// Suma las críticas marcadas solo en el celular (las de fuera del catálogo,
  /// que no pueden ir al servidor con su nombre).
  Catalogo conCriticas(Set<String> locales) => locales.isEmpty
      ? this
      : Catalogo(apps: apps, criticasPropias: {...criticasPropias, ...locales});

  String aJson() => jsonEncode({
    'apps': {
      for (final MapEntry(:key, :value) in apps.entries)
        key: {'categoria': value.categoria, 'esCritica': value.esCritica},
    },
    'criticasPropias': criticasPropias.toList(),
  });

  /// El nombre solo sale del celular si la app está en el catálogo público. Si
  /// no, sale un SHA-256 con la [sal] de esta instalación, que nunca se envía:
  /// sin ella, el servidor no puede probar nombres de apps contra el hash
  /// (PLAN §7.2). La categoría de las apps de fuera del catálogo es la que
  /// declara la propia app en Android ([categoriaAndroid]).
  AppResuelta resolver(String paquete, {required int categoriaAndroid, required String sal}) {
    final propia = criticasPropias.contains(paquete);
    final enCatalogo = apps[paquete];
    if (enCatalogo != null) {
      return AppResuelta(
        paquete: paquete,
        categoria: enCatalogo.categoria,
        esCritica: enCatalogo.esCritica || propia,
      );
    }
    return AppResuelta(
      paqueteHash: hashPaquete(paquete, sal),
      categoria: categoriaDesdeAndroid(categoriaAndroid),
      esCritica: propia,
    );
  }
}

String hashPaquete(String paquete, String sal) =>
    sha256.convert(utf8.encode('$sal:$paquete')).toString();

/// `ApplicationInfo.category` → categorías del contrato. Es una aproximación:
/// las apps que importan (bancos, billeteras, mensajería) están en el catálogo.
String categoriaDesdeAndroid(int categoria) => switch (categoria) {
  0 || 1 || 2 => 'entretenimiento', // GAME, AUDIO, VIDEO
  4 => 'redes', // SOCIAL
  6 => 'transporte', // MAPS
  7 => 'productividad', // PRODUCTIVITY
  8 => 'utilidades', // ACCESSIBILITY
  _ => 'otro', // IMAGE, NEWS, UNDEFINED
};
