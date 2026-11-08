import 'dart:async';

import 'package:supabase_flutter/supabase_flutter.dart';

/// El servidor no llegó a contestar: sin red, señal mala o tardó demasiado.
/// Una respuesta del servidor, aunque sea un error, no cuenta: ese sí dijo algo.
bool esFaltaDeRed(Object error) =>
    error is TimeoutException || (error is! PostgrestException && error is! AuthException);

/// Un mensaje que el participante entienda. Los participantes no son del
/// equipo: "PostgrestException 42501" no les dice qué hacer.
String mensajeDeError(Object error) {
  if (error is AuthException) {
    if (error.code == 'invalid_credentials' || error.statusCode == '400') {
      return 'Correo o contraseña incorrectos.';
    }
    return 'No se pudo iniciar sesión. Revisa tu conexión e inténtalo otra vez.';
  }
  if (error is PostgrestException) {
    return 'El servidor no aceptó la operación (${error.message}). Avísale al equipo.';
  }
  final texto = error.toString();
  if (error is TimeoutException ||
      texto.contains('SocketException') ||
      texto.contains('ClientException')) {
    return 'Sin conexión a internet. Inténtalo otra vez.';
  }
  return 'Algo salió mal: $texto';
}
