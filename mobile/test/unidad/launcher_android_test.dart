import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// El fondo del usuario depende de tres piezas de Android que ninguna prueba de
/// Dart ni de la JVM ejecuta. Aquí solo se comprueba que sigan escritas; que se
/// vea, en el celular.
void main() {
  const dev = 'android/app/src/dev';
  String leer(String ruta) => File('$dev/$ruta').readAsStringSync();

  test('el tema del launcher muestra el fondo del usuario', () {
    final tema = leer('res/values/tema_launcher.xml');
    expect(tema, contains('<style name="LauncherTheme" parent="@android:style/Theme.Wallpaper.NoTitleBar">'));
    expect(tema, contains('<item name="android:windowShowWallpaper">true</item>'));
    expect(tema, contains('<item name="android:windowBackground">@android:color/transparent</item>'));
  });

  test('la actividad del launcher usa ese tema al arrancar y después', () {
    final manifiesto = leer('AndroidManifest.xml');
    expect(manifiesto, contains('android:theme="@style/LauncherTheme"'));
    expect(
      manifiesto,
      matches(
        RegExp(
          r'io\.flutter\.embedding\.android\.NormalTheme"\s+android:resource="@style/LauncherTheme"',
        ),
      ),
    );
    expect(manifiesto, isNot(contains('READ_EXTERNAL_STORAGE')));
    expect(manifiesto, isNot(contains('READ_MEDIA_IMAGES')));
  });

  test('Flutter no pinta su fondo, y el canal de la captura está registrado', () {
    final actividad = leer('kotlin/pe/uni/contextapp/launcher/LauncherActivity.kt');
    expect(actividad, contains('getBackgroundMode(): BackgroundMode = BackgroundMode.transparent'));
    expect(
      actividad,
      contains('CapturaChannel(applicationContext, flutterEngine.dartExecutor.binaryMessenger)'),
    );
  });

  test('la APK de los participantes no tiene nada del fondo', () {
    for (final carpeta in ['android/app/src/main', 'android/app/src/recoleccion']) {
      for (final f in Directory(carpeta).listSync(recursive: true).whereType<File>()) {
        if (!f.path.endsWith('.xml')) continue;
        expect(f.readAsStringSync(), isNot(contains('windowShowWallpaper')), reason: f.path);
      }
    }
  });
}
