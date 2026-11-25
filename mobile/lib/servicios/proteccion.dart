import 'dart:convert';

import 'package:flutter/foundation.dart' show debugPrint;

import '../datos/local/base_local.dart';
import '../datos/nativo/captura_nativa.dart';
import '../dominio/modelos/launcher.dart';

/// Los dos botones de la decisión L, hasta la medianoche de Lima.
enum TipoPausa {
  /// «Voy a prestar el celular»: no se evalúa, no se envía y no se captura
  /// nada, porque quien lo usa no firmó.
  prestado,

  /// «Pausar protección»: se sigue evaluando, en modo `pausado`, sin actuar.
  pausado,
}

/// Lo que vale ahora mismo.
typedef EstadoProteccion = ({ModoProteccion modo, TipoPausa? pausa, int dia});

/// Las evaluaciones de un día de Lima y cuántas pidieron (o habrían pedido) PIN.
typedef DiaProteccion = ({int evaluaciones, int pin});

/// El modo de cada día de la prueba de campo (#66, decisiones J y L). La
/// especificación es `backend/adaptacion/adaptacion_svc/modo.py`; corre en el
/// celular porque la prueba es en dev, donde no hay relay.
///
/// El reloj del celular lo puede cambiar quien lo tenga en la mano. Adelantarlo
/// solo termina una pausa o activa antes; atrasarlo no devuelve la sombra (que ya
/// se activó queda escrito) y termina la pausa (se recuerda la hora más tardía que
/// el launcher vio; lo que pase sin que se use el launcher no lo ve).
class Proteccion {
  Proteccion({required this.base, CapturaNativa? captura, DateTime Function()? reloj})
    : captura = captura ?? CapturaNativa(),
      _reloj = reloj ?? DateTime.now;

  final BaseLocal base;
  final CapturaNativa captura;
  final DateTime Function() _reloj;

  static const claveDias = 'proteccion_dias';
  static const clavePausa = 'proteccion_pausa';
  static const claveActivada = 'proteccion_activada';

  /// Lo que un celular se puede corregir solo hacia atrás, sin que lo toquen.
  static const toleranciaReloj = Duration(minutes: 5);

  /// Iguales que en `cambio_habitos.py`.
  static const limitePin = 0.10;
  static const minimoEvaluaciones = 5;

  Future<EstadoProteccion> ahora() async {
    final pausa = await _pausaVigente();
    final (modo, dia) = await _modoDelDia();
    return (modo: pausa == null ? modo : ModoProteccion.pausado, pausa: pausa, dia: dia);
  }

  Future<(ModoProteccion, int)> _modoDelDia() async {
    final Map<String, DiaProteccion> dias;
    try {
      dias = await _dias();
    } catch (e) {
      // Sin historial legible no se sabe si ya se había activado: se protege.
      debugPrint('El historial de la protección no se entiende (${e.runtimeType})');
      return (ModoProteccion.activo, 1);
    }
    if (dias.isEmpty) return (ModoProteccion.sombra, 1);
    final fechas = dias.keys.toList()..sort();
    final hoy = fechaLima(_reloj());
    // Con el reloj atrasado, hoy es el último día que se vio.
    final actual = hoy.compareTo(fechas.last) < 0 ? fechas.last : hoy;
    final dia = DateTime.parse('${actual}T00:00Z').difference(DateTime.parse('${fechas.first}T00:00Z')).inDays + 1;
    final anteriores = [
      for (final f in fechas)
        if (f.compareTo(actual) < 0) tasaPin(dias[f]!),
    ];
    if (await base.leerAjuste(claveActivada) != null) return (ModoProteccion.activo, dia);
    final modo = modoDelDia(dia, anteriores);
    // Queda activo: no se vuelve a decidir con el reloj de otro momento.
    if (modo == ModoProteccion.activo) {
      await _recordar(() => base.escribirAjuste(claveActivada, 'si'));
    }
    return (modo, dia);
  }

  /// El modo sin la pausa. Los días sin evaluaciones no están en [anteriores]:
  /// no activan ni impiden activar, igual que uno con muy pocas.
  static ModoProteccion modoDelDia(int dia, Iterable<double?> anteriores) =>
      dia > 1 && anteriores.any((t) => t != null && t <= limitePin)
      ? ModoProteccion.activo
      : ModoProteccion.sombra;

  /// Nula con menos de [minimoEvaluaciones]: un solo PIN ya pasaría del 10 %.
  static double? tasaPin(DiaProteccion d) =>
      d.evaluaciones < minimoEvaluaciones ? null : d.pin / d.evaluaciones;

  /// Cuenta una evaluación con el modelo del dueño, hecha en [instante].
  Future<void> anotar(NivelProteccion nivel, DateTime instante) => _sumar(nivel, instante, 1);

  /// «No fui yo»: era otra persona, y no cuenta en la tasa del dueño.
  Future<void> descontar(NivelProteccion nivel, DateTime instante) => _sumar(nivel, instante, -1);

  Future<void> _sumar(NivelProteccion nivel, DateTime instante, int n) => base.transaction(() async {
    final dias = await _dias();
    final fecha = fechaLima(instante);
    final d = dias[fecha] ?? (evaluaciones: 0, pin: 0);
    // Cerraron la sesión con «¿Fuiste tú?» abierto: ya no hay qué descontar.
    if (d.evaluaciones + n < 0 || d.pin + (nivel == NivelProteccion.normal ? 0 : n) < 0) return;
    final pin = nivel == NivelProteccion.normal ? 0 : n;
    // El día se queda aunque llegue a 0: el primero fija el día 1.
    dias[fecha] = (evaluaciones: d.evaluaciones + n, pin: d.pin + pin);
    await base.escribirAjuste(
      claveDias,
      jsonEncode({
        for (final MapEntry(:key, :value) in dias.entries)
          key: {'n': value.evaluaciones, 'pin': value.pin},
      }),
    );
  });

  Future<Map<String, DiaProteccion>> _dias() async {
    final texto = await base.leerAjuste(claveDias);
    if (texto == null) return {};
    return {
      for (final MapEntry(:key, :value) in (jsonDecode(texto) as Map<String, Object?>).entries)
        // Una fecha que no lo es no sirve para contar los días.
        _fecha(key): (
          evaluaciones: (value! as Map<String, Object?>)['n']! as int,
          pin: (value as Map<String, Object?>)['pin']! as int,
        ),
    };
  }

  static String _fecha(String f) => fechaLima(DateTime.parse('${f}T12:00Z'));

  /// Hasta la medianoche de Lima. Si prestarlo no logra detener la captura, no
  /// queda prestado: se diría que no se anota nada y no sería cierto.
  Future<void> pausar(TipoPausa tipo) async {
    await reanudar();
    final desde = _reloj();
    final capturaba = tipo == TipoPausa.prestado && (await captura.estado()).activa;
    await _guardarPausa(tipo, desde, capturaba: capturaba);
    if (!capturaba) return;
    try {
      await captura.pausar();
    } catch (_) {
      await base.borrarAjuste(clavePausa);
      rethrow;
    }
  }

  Future<void> _guardarPausa(TipoPausa tipo, DateTime desde, {required bool capturaba}) =>
      base.escribirAjuste(
        clavePausa,
        jsonEncode({
          'tipo': tipo.name,
          'visto': desde.toUtc().toIso8601String(),
          'hasta': medianocheLima(desde).toIso8601String(),
          'capturaba': capturaba,
        }),
      );

  /// Termina la pausa antes de tiempo y devuelve la captura a como estaba. Si
  /// la captura no arranca, la pausa se queda y se reintenta.
  Future<void> reanudar() async {
    final texto = await base.leerAjuste(clavePausa);
    if (texto == null) return;
    if (_capturaba(texto)) await captura.activar();
    await base.borrarAjuste(clavePausa);
  }

  /// La pausa que ya venció se cierra sola. Lo llama el launcher al volver al
  /// inicio: es la pantalla a la que se vuelve todo el día.
  Future<void> alDia() async {
    if (await base.leerAjuste(clavePausa) == null || await _pausaVigente() != null) return;
    await reanudar();
  }

  Future<TipoPausa?> _pausaVigente() async {
    final texto = await base.leerAjuste(clavePausa);
    if (texto == null) return null;
    try {
      final m = jsonDecode(texto) as Map<String, Object?>;
      if (m['vencida'] == true) return null;
      final tipo = TipoPausa.values.byName(m['tipo']! as String);
      final ahora = _reloj().toUtc();
      final visto = DateTime.parse(m['visto']! as String);
      final vigente =
          ahora.isBefore(DateTime.parse(m['hasta']! as String)) &&
          !ahora.isBefore(visto.subtract(toleranciaReloj));
      // Lo ya visto no se deshace atrasando el reloj: ni una pausa vencida revive
      // ni la vigente se estira. Solo si nadie la cambió entretanto.
      if (!vigente || ahora.isAfter(visto)) {
        await _recordar(
          () => _actualizarPausa(texto, {
            ...m,
            if (vigente) 'visto': ahora.toIso8601String() else 'vencida': true,
          }),
        );
      }
      return vigente ? tipo : null;
    } catch (e) {
      debugPrint('La pausa guardada no se entiende (${e.runtimeType})');
      return null;
    }
  }

  /// Lo que se recuerda al consultar no decide nada por sí mismo: si el disco no
  /// deja escribir, la respuesta es la misma y las apps se abren igual.
  Future<void> _recordar(Future<void> Function() escribir) async {
    try {
      await escribir();
    } catch (e) {
      debugPrint('La protección no pudo guardar lo visto (${e.runtimeType})');
    }
  }

  Future<void> _actualizarPausa(String anterior, Map<String, Object?> nueva) =>
      base.transaction(() async {
        if (await base.leerAjuste(clavePausa) != anterior) return;
        await base.escribirAjuste(clavePausa, jsonEncode(nueva));
      });

  static bool _capturaba(String texto) {
    try {
      return (jsonDecode(texto) as Map<String, Object?>)['capturaba'] == true;
    } catch (_) {
      return false;
    }
  }
}

/// `2026-11-29`: el día de Lima (UTC−5 todo el año), sea cual sea la zona del
/// celular.
String fechaLima(DateTime instante) =>
    instante.toUtc().subtract(const Duration(hours: 5)).toIso8601String().substring(0, 10);

/// La próxima medianoche de Lima, en UTC.
DateTime medianocheLima(DateTime instante) {
  final lima = instante.toUtc().subtract(const Duration(hours: 5));
  return DateTime.utc(lima.year, lima.month, lima.day + 1, 5);
}
