import 'package:flutter/material.dart';

/// Azul noche de la guía impresa: solo en el botón principal de cada pantalla,
/// para que lo único con color sea lo que hay que tocar.
const azulContextApp = Color(0xFF14213D);

/// Tinta, texto secundario y líneas: el resto de la app es blanco y gris.
const tinta = Color(0xFF1C1F24);
const tintaSuave = Color(0xFF5E6570);
const linea = Color(0xFFE4E6EA);

/// Verde, ámbar y rojo del semáforo de la pantalla de estado. Cada uno va
/// siempre con un ícono y un texto: el color nunca es la única señal.
const verdeEstado = Color(0xFF2E7D4F);
const ambarEstado = Color(0xFFB26A00);
const rojoEstado = Color(0xFFB3261E);

ThemeData temaContextApp() {
  final esquema = ColorScheme.fromSeed(
    seedColor: azulContextApp,
    primary: azulContextApp,
    surface: Colors.white,
    onSurface: tinta,
    onSurfaceVariant: tintaSuave,
    outlineVariant: linea,
  );
  final base = ThemeData(colorScheme: esquema);
  final texto = base.textTheme.copyWith(
    headlineMedium: base.textTheme.headlineMedium?.copyWith(
      fontWeight: FontWeight.w600,
      height: 1.15,
      letterSpacing: -0.5,
    ),
    headlineSmall: base.textTheme.headlineSmall?.copyWith(
      fontWeight: FontWeight.w600,
      letterSpacing: -0.3,
    ),
    bodyLarge: base.textTheme.bodyLarge?.copyWith(height: 1.45, letterSpacing: 0.1),
    bodyMedium: base.textTheme.bodyMedium?.copyWith(height: 1.45, letterSpacing: 0.1),
  );
  final redondeo = RoundedRectangleBorder(borderRadius: BorderRadius.circular(12));
  return base.copyWith(
    textTheme: texto,
    scaffoldBackgroundColor: Colors.white,
    // Los estilos parten del tema y no de un TextStyle suelto: así heredan la
    // familia tipográfica en vez de caer a la de reserva.
    appBarTheme: AppBarTheme(
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      foregroundColor: tinta,
      elevation: 0,
      scrolledUnderElevation: 0,
      titleTextStyle: texto.titleLarge?.copyWith(
        fontSize: 18,
        fontWeight: FontWeight.w600,
        color: tinta,
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        shape: redondeo,
        textStyle: texto.labelLarge?.copyWith(fontSize: 16, fontWeight: FontWeight.w600),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        shape: redondeo,
        foregroundColor: tinta,
        side: const BorderSide(color: linea),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(minimumSize: const Size(64, 48), foregroundColor: azulContextApp),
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
