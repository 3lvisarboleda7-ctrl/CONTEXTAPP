import 'dart:convert';
import 'dart:math';

import 'package:crypto/crypto.dart';
import 'package:flutter/foundation.dart';

import '../datos/local/base_local.dart';

/// El resultado de probar un PIN.
sealed class ResultadoPin {
  const ResultadoPin();
}

class PinCorrecto extends ResultadoPin {
  const PinCorrecto();
}

class PinIncorrecto extends ResultadoPin {
  const PinIncorrecto(this.intentosRestantes);

  /// Cuántos fallos más antes de la espera.
  final int intentosRestantes;
}

class PinBloqueado extends ResultadoPin {
  const PinBloqueado(this.hasta);

  final DateTime hasta;
}

/// El PIN propio del launcher (PLAN §10, nivel medio y alto). No es el
/// bloqueo de Android: es fricción extra que pide el launcher cuando el
/// modelo ve un uso fuera de lo habitual (Mayrhofer et al.).
///
/// Solo se guarda un PBKDF2-HMAC-SHA256 con sal aleatoria, en la base local
/// (que no sale del celular ni entra en el backup). Tras [maxIntentos] fallos
/// seguidos hay que esperar [espera]; los fallos se guardan, así que cerrar el
/// launcher no reinicia la cuenta.
class PinLauncher {
  PinLauncher({required this.base, DateTime Function()? reloj, this.iteraciones = 30000})
    : _reloj = reloj ?? DateTime.now;

  final BaseLocal base;
  final DateTime Function() _reloj;

  /// Para el PIN nuevo; uno guardado conserva las suyas. Con 4 a 6 dígitos el
  /// hash no resiste un ataque sin conexión de todos modos: lo que protege es
  /// que la base es privada de la app. Las iteraciones solo lo encarecen sin
  /// trabar la pantalla al verificar (corre en el hilo de la interfaz).
  final int iteraciones;

  static const clave = 'pin_launcher';
  static const claveFallos = 'pin_launcher_fallos';
  static const maxIntentos = 5;
  static const espera = Duration(seconds: 30);

  /// De 4 a 6 dígitos, como el de la pantalla de bloqueo.
  static final formato = RegExp(r'^[0-9]{4,6}$');

  Future<bool> tienePin() async => await base.leerAjuste(clave) != null;

  Future<void> definir(String pin) async {
    if (!formato.hasMatch(pin)) throw ArgumentError('El PIN lleva de 4 a 6 dígitos');
    final sal = List<int>.generate(16, (_) => Random.secure().nextInt(256));
    await base.escribirAjuste(
      clave,
      jsonEncode({
        'sal': base64Url.encode(sal),
        'hash': base64Url.encode(derivar(pin, sal, iteraciones)),
        'iteraciones': iteraciones,
      }),
    );
    await base.borrarAjuste(claveFallos);
  }

  Future<ResultadoPin> verificar(String pin) async {
    final guardado = await base.leerAjuste(clave);
    if (guardado == null) throw StateError('Todavía no hay PIN');
    final ahora = _reloj();
    var fallos = 0;
    final textoFallos = await base.leerAjuste(claveFallos);
    if (textoFallos != null) {
      final f = jsonDecode(textoFallos) as Map<String, Object?>;
      final hasta = f['hasta'] == null ? null : DateTime.parse(f['hasta']! as String);
      if (hasta != null && ahora.isBefore(hasta)) return PinBloqueado(hasta);
      // Pasada la espera, se empieza de cero.
      fallos = hasta == null ? f['fallos']! as int : 0;
    }

    final datos = jsonDecode(guardado) as Map<String, Object?>;
    final esperado = base64Url.decode(datos['hash']! as String);
    final obtenido = derivar(pin, base64Url.decode(datos['sal']! as String), datos['iteraciones']! as int);
    if (_iguales(esperado, obtenido)) {
      await base.borrarAjuste(claveFallos);
      return const PinCorrecto();
    }

    fallos++;
    if (fallos >= maxIntentos) {
      final hasta = ahora.add(espera);
      await base.escribirAjuste(claveFallos, jsonEncode({'hasta': hasta.toIso8601String()}));
      return PinBloqueado(hasta);
    }
    await base.escribirAjuste(claveFallos, jsonEncode({'fallos': fallos}));
    return PinIncorrecto(maxIntentos - fallos);
  }

  /// PBKDF2-HMAC-SHA256 (RFC 8018) de un bloque: 32 bytes.
  @visibleForTesting
  static List<int> derivar(String pin, List<int> sal, int iteraciones) {
    final hmac = Hmac(sha256, utf8.encode(pin));
    var u = hmac.convert([...sal, 0, 0, 0, 1]).bytes;
    final t = List<int>.of(u);
    for (var i = 1; i < iteraciones; i++) {
      u = hmac.convert(u).bytes;
      for (var j = 0; j < t.length; j++) {
        t[j] ^= u[j];
      }
    }
    return t;
  }

  /// Sin cortar en el primer byte distinto.
  static bool _iguales(List<int> a, List<int> b) {
    if (a.length != b.length) return false;
    var diferencia = 0;
    for (var i = 0; i < a.length; i++) {
      diferencia |= a[i] ^ b[i];
    }
    return diferencia == 0;
  }
}
