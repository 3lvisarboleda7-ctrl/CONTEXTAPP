/// Valores que se compilan dentro de la APK.
///
/// Llegan con `--dart-define-from-file=env.json`: en local, desde `mobile/env.json`
/// (que git ignora); en CI, desde el `env.json` que arma `apk.yml` con los
/// secretos de la rama. Nunca se escriben en el código.
abstract final class Config {
  /// URL del proyecto de Supabase: `contextapp-dev` en dev, `contextapp` en recolección.
  static const supabaseUrl = String.fromEnvironment('SUPABASE_URL');

  /// Clave *publishable* (`sb_publishable_…`). Es pública por diseño: la protege RLS.
  static const supabasePublishableKey = String.fromEnvironment('SUPABASE_PUBLISHABLE_KEY');

  /// Commit con el que se compiló. Vacío en local: entonces no se buscan actualizaciones.
  static const buildSha = String.fromEnvironment('BUILD_SHA');

  /// Rama de origen (`main`, `recoleccion`…), para comparar con `app_config`.
  static const buildRama = String.fromEnvironment('BUILD_RAMA');

  /// Sin URL o sin clave, la app no puede hablar con Supabase.
  static bool get tieneSupabase => supabaseUrl.isNotEmpty && supabasePublishableKey.isNotEmpty;
}
