import 'package:flutter/material.dart';

/// Azul noche y naranja: los mismos colores de la presentación y la guía impresa,
/// para que el participante reconozca la app que vio en clase.
const azulContextApp = Color(0xFF14213D);
const naranjaContextApp = Color(0xFFB4561B);

/// Verde, ámbar y rojo del semáforo de la pantalla de estado. Cada uno va
/// siempre con un ícono y un texto: el color nunca es la única señal.
const verdeEstado = Color(0xFF2E7D4F);
const ambarEstado = Color(0xFFB26A00);
const rojoEstado = Color(0xFFB3261E);

ThemeData temaContextApp() {
  final esquema = ColorScheme.fromSeed(
    seedColor: azulContextApp,
    primary: azulContextApp,
    secondary: naranjaContextApp,
    surface: const Color(0xFFF8F7F3),
  );
  final redondeo = RoundedRectangleBorder(borderRadius: BorderRadius.circular(14));
  return ThemeData(
    colorScheme: esquema,
    scaffoldBackgroundColor: esquema.surface,
    appBarTheme: AppBarTheme(
      backgroundColor: esquema.surface,
      foregroundColor: azulContextApp,
      titleTextStyle: const TextStyle(
        fontSize: 20,
        fontWeight: FontWeight.w600,
        color: azulContextApp,
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(54),
        shape: redondeo,
        textStyle: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(50), shape: redondeo),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(minimumSize: const Size(64, 48)),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
    ),
    cardTheme: CardThemeData(
      elevation: 0,
      color: Colors.white,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: esquema.outlineVariant),
      ),
    ),
    checkboxTheme: CheckboxThemeData(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
    ),
  );
}
