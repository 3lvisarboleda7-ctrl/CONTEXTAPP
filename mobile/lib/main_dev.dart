import 'app/app.dart';
import 'app/launcher.dart';
import 'core/entorno.dart';

/// Entrada del flavor `dev`: `flutter run --flavor dev -t lib/main_dev.dart`.
void main() => arrancar(Entorno.dev);

/// Entrada del launcher v2, que solo existe en dev: la abre
/// `LauncherActivity` por nombre. `vm:entry-point` para que el compilador no
/// la quite de la APK de release (nadie la llama desde Dart).
@pragma('vm:entry-point')
void principalLauncher() => arrancarLauncher();
