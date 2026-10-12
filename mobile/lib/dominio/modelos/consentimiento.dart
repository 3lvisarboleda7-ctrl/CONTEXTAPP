/// Versión del texto de `docs/CONSENTIMIENTO.md` que muestra esta app.
///
/// Se registra con cada consentimiento (PLAN §6.3). Si el texto cambia, sube la
/// versión aquí y en el documento, y la app vuelve a pedir el consentimiento a
/// quien ya lo dio: `fn_otorgar_consentimiento` cierra el anterior.
const versionConsentimiento = '2026-10';

/// Un tipo de dato con consentimiento propio. Los códigos son los del dominio
/// `tipo_consentimiento` de `supabase/migrations/0001_participantes.sql`.
enum TipoConsentimiento {
  usoApps(
    'uso_apps',
    'Uso de aplicaciones',
    'Tipo de app, cuándo y cuánto tiempo. También cuándo desbloqueas y bloqueas la pantalla.',
    obligatorio: true,
  ),
  ubicacion(
    'ubicacion',
    'Ubicación aproximada',
    'Tu posición, redondeada a unos 11 metros, cada 15 minutos.',
  ),
  movimiento('movimiento', 'Estado de movimiento', 'Si estás quieto, caminando o en un vehículo.'),
  perfil(
    'perfil',
    'Mi perfil',
    'Rango de edad, estado civil, rango de ingresos y ocupación. '
        'Todas las preguntas tienen «prefiero no responder».',
  ),
  simulacros(
    'simulacros',
    'Participar en los simulacros',
    'Otra persona del estudio usa tu celular en tu presencia, sin iniciar sesión en ninguna app.',
  );

  const TipoConsentimiento(this.codigo, this.titulo, this.descripcion, {this.obligatorio = false});

  final String codigo;
  final String titulo;
  final String descripcion;

  /// Sin el uso de apps no hay nada que estudiar (CONSENTIMIENTO.md).
  final bool obligatorio;

  static TipoConsentimiento? desdeCodigo(String codigo) {
    for (final t in values) {
      if (t.codigo == codigo) return t;
    }
    return null;
  }
}
