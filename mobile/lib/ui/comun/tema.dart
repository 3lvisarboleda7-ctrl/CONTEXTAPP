import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// Azul noche y naranja de la guía impresa. El azul es la superficie de marca
/// (login y panel de estado) y el botón principal; el naranja solo marca en qué
/// paso del registro va el participante.
const azulContextApp = Color(0xFF14213D);
const naranjaContextApp = Color(0xFFB4561B);

/// Tinta, texto secundario y líneas: el resto de la app es blanco y gris.
const tinta = Color(0xFF1C1F24);
const tintaSuave = Color(0xFF5E6570);
const linea = Color(0xFFE4E6EA);

/// Verde, ámbar y rojo del semáforo de la pantalla de estado. Cada uno va
/// siempre con un ícono y un texto: el color nunca es la única señal.
const verdeEstado = Color(0xFF2E7D4F);
const ambarEstado = Color(0xFFB26A00);
const rojoEstado = Color(0xFFB3261E);

/// Los mismos tres, aclarados para leerse sobre el azul noche.
const verdeSobreAzul = Color(0xFF7BD8A1);
const ambarSobreAzul = Color(0xFFF4C05A);
const rojoSobreAzul = Color(0xFFFF8A80);

/// Barra de estado (hora, batería) transparente: sin esto Android le pone una
/// sombra y se ve una franja más oscura que el fondo (visto en un Xiaomi).
const barrasSobreAzul = SystemUiOverlayStyle(
  statusBarColor: Colors.transparent,
  statusBarIconBrightness: Brightness.light,
  statusBarBrightness: Brightness.dark,
);
/// El launcher, sobre el fondo del usuario: también la barra de navegación (los
/// botones de abajo) es transparente. Sin `systemNavigationBarContrastEnforced`,
/// Android le pone un velo gris con la navegación de tres botones (visto en un
/// Xiaomi, 27/11).
const barrasLauncher = SystemUiOverlayStyle(
  statusBarColor: Colors.transparent,
  statusBarIconBrightness: Brightness.light,
  statusBarBrightness: Brightness.dark,
  systemNavigationBarColor: Colors.transparent,
  systemNavigationBarDividerColor: Colors.transparent,
  systemNavigationBarIconBrightness: Brightness.light,
  systemNavigationBarContrastEnforced: false,
);
const barrasSobreBlanco = SystemUiOverlayStyle(
  statusBarColor: Colors.transparent,
  statusBarIconBrightness: Brightness.dark,
  statusBarBrightness: Brightness.light,
);

/// IBM Plex Sans va dentro de la APK (pubspec.yaml → fonts).
const _familia = 'IBMPlexSans';

TextTheme _texto(TextTheme base) => base.copyWith(
  headlineLarge: base.headlineLarge?.copyWith(
    fontSize: 34,
    fontWeight: FontWeight.w600,
    height: 1.12,
    letterSpacing: -0.8,
  ),
  headlineMedium: base.headlineMedium?.copyWith(
    fontSize: 28,
    fontWeight: FontWeight.w600,
    height: 1.15,
    letterSpacing: -0.5,
  ),
  titleMedium: base.titleMedium?.copyWith(fontWeight: FontWeight.w600),
  titleSmall: base.titleSmall?.copyWith(fontSize: 15, fontWeight: FontWeight.w500),
  bodyLarge: base.bodyLarge?.copyWith(height: 1.45, letterSpacing: 0),
  bodyMedium: base.bodyMedium?.copyWith(height: 1.45, letterSpacing: 0),
  labelLarge: base.labelLarge?.copyWith(fontSize: 16, fontWeight: FontWeight.w600),
);

RoundedRectangleBorder get _redondeo =>
    RoundedRectangleBorder(borderRadius: BorderRadius.circular(12));

ThemeData temaContextApp() {
  final esquema = ColorScheme.fromSeed(
    seedColor: azulContextApp,
    primary: azulContextApp,
    secondary: naranjaContextApp,
    surface: Colors.white,
    onSurface: tinta,
    onSurfaceVariant: tintaSuave,
    outlineVariant: linea,
  );
  final base = ThemeData(colorScheme: esquema, fontFamily: _familia);
  // Los estilos parten del tema y no de un TextStyle suelto: así heredan la
  // familia tipográfica en vez de caer a la de reserva.
  final texto = _texto(base.textTheme);
  return base.copyWith(
    textTheme: texto,
    scaffoldBackgroundColor: Colors.white,
    appBarTheme: AppBarTheme(
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      foregroundColor: tinta,
      elevation: 0,
      scrolledUnderElevation: 0,
      systemOverlayStyle: barrasSobreBlanco,
      titleTextStyle: texto.titleLarge?.copyWith(
        fontSize: 18,
        fontWeight: FontWeight.w600,
        color: tinta,
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        shape: _redondeo,
        textStyle: texto.labelLarge,
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        shape: _redondeo,
        foregroundColor: tinta,
        side: const BorderSide(color: linea),
        textStyle: texto.labelLarge,
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        minimumSize: const Size(64, 48),
        foregroundColor: azulContextApp,
        textStyle: texto.labelLarge,
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: Color(0xFFC9CDD3)),
      ),
    ),
    dividerTheme: const DividerThemeData(color: linea, space: 1, thickness: 1),
    listTileTheme: const ListTileThemeData(contentPadding: EdgeInsets.zero),
    checkboxTheme: CheckboxThemeData(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
    ),
  );
}

/// Variante sobre azul noche para el login: la primera pantalla que se ve,
/// con la misma cara que la guía impresa.
ThemeData temaMarca() {
  final esquema = ColorScheme.fromSeed(
    seedColor: azulContextApp,
    brightness: Brightness.dark,
    primary: Colors.white,
    onPrimary: azulContextApp,
    surface: azulContextApp,
    onSurface: Colors.white,
    onSurfaceVariant: const Color(0xFFB9C1D3),
  );
  final base = ThemeData(colorScheme: esquema, fontFamily: _familia);
  final texto = _texto(base.textTheme);
  final borde = OutlineInputBorder(
    borderRadius: BorderRadius.circular(12),
    borderSide: const BorderSide(color: Color(0x40FFFFFF)),
  );
  return base.copyWith(
    textTheme: texto,
    scaffoldBackgroundColor: azulContextApp,
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        shape: _redondeo,
        textStyle: texto.labelLarge,
        disabledBackgroundColor: const Color(0x1FFFFFFF),
        disabledForegroundColor: const Color(0x66FFFFFF),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: const Color(0x0FFFFFFF),
      border: borde,
      enabledBorder: borde,
      focusedBorder: borde.copyWith(borderSide: const BorderSide(color: Colors.white, width: 1.5)),
    ),
  );
}
