import 'dart:convert';
import 'dart:developer' as dev;

import 'package:drift/drift.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../local/base_local.dart';
import 'sesion_compartida.dart';

/// Qué hacer con un evento según la respuesta de `fn_publicar_evento`
/// (`supabase/README.md` → Cómo la usa la app).
enum Respuesta {
  /// Ya pasó su último día: deja de capturar y no reintenta.
  terminada,

  /// Llegó, o ya había llegado antes (mismo `id`): se borra del outbox.
  aceptado,

  /// El servidor no lo aceptará nunca: se borra y se registra.
  descartar,

  /// Problema pasajero (red, sesión vencida): se deja y se para hasta el próximo intento.
  reintentar,

  /// El participante se retiró del estudio: no se envía nada más.
  retirado,
}

/// Traduce el `hint` de un rechazo de `fn_publicar_evento`.
Respuesta clasificarError(Object error) {
  if (error is! PostgrestException) return Respuesta.reintentar; // red, timeout
  return switch (error.hint) {
    'participante_retirado' => Respuesta.retirado,
    // Pasó su día 30: lo que sigue también se rechazaría (0019_fin_recoleccion.sql).
    'recoleccion_terminada' => Respuesta.terminada,
    // El usuario no autorizó ese dato, o es un error de la app: reenviarlo
    // daría el mismo rechazo para siempre y trabaría la cola.
    'sin_consentimiento' ||
    'sobre_invalido' ||
    'tipo_no_permitido' ||
    'subject_ajeno' ||
    'id_repetido' => Respuesta.descartar,
    // no_autenticado y cualquier otra cosa: se reintenta con la sesión renovada.
    _ => Respuesta.reintentar,
  };
}

class ResultadoPublicacion {
  const ResultadoPublicacion({
    this.enviados = 0,
    this.descartados = 0,
    this.pendientes = 0,
    this.retirado = false,
    this.terminada = false,
    this.sinConexion = false,
  });

  final int enviados;
  final int descartados;
  final int pendientes;
  final bool retirado;

  /// El servidor dijo que ya pasó su último día: no hay nada más que capturar.
  final bool terminada;

  /// Se detuvo porque no hubo respuesta del servidor (red, timeout).
  final bool sinConexion;
}

/// Envía el outbox de a uno y en orden, del más antiguo al más nuevo.
class PublicadorEventos {
  PublicadorEventos({required this.base, required this.enviar, this.renovarSesion});

  final BaseLocal base;

  /// `rpc('fn_publicar_evento', {evento})`. Inyectable para las pruebas.
  final Future<void> Function(Map<String, Object?> sobre) enviar;

  /// Se llama una vez si el servidor responde `no_autenticado`.
  final Future<void> Function()? renovarSesion;

  static PublicadorEventos supabase(BaseLocal base, [SupabaseClient? cliente]) {
    final c = cliente ?? Supabase.instance.client;
    return PublicadorEventos(
      base: base,
      enviar: (sobre) => c.rpc<void>('fn_publicar_evento', params: {'evento': sobre}),
      // No refreshSession(): usaría el token de memoria, quizá ya rotado.
      renovarSesion: SesionCompartida(c).alDia,
    );
  }

  Future<ResultadoPublicacion> publicar({int maximo = 500}) async {
    var enviados = 0;
    var descartados = 0;
    var renovada = false;
    _ultimoError = null;

    final cola =
        await (base.select(base.outbox)
              ..orderBy([(o) => OrderingTerm.asc(o.seq)])
              ..limit(maximo))
            .get();

    for (final fila in cola) {
      var respuesta = await _intentar(fila);
      if (respuesta == Respuesta.reintentar && !renovada && renovarSesion != null) {
        renovada = true;
        try {
          await renovarSesion!();
          respuesta = await _intentar(fila);
        } catch (_) {
          // Sin red tampoco se renueva: queda para el próximo intento.
        }
      }

      switch (respuesta) {
        case Respuesta.aceptado:
          await _borrar(fila);
          enviados++;
        case Respuesta.descartar:
          await _borrar(fila);
          descartados++;
        case Respuesta.retirado:
          return ResultadoPublicacion(enviados: enviados, descartados: descartados, retirado: true);
        case Respuesta.terminada:
          return ResultadoPublicacion(
            enviados: enviados,
            descartados: descartados,
            terminada: true,
          );
        case Respuesta.reintentar:
          // En orden: si este no pasa, los siguientes esperan.
          await (base.update(base.outbox)..where((o) => o.seq.equals(fila.seq))).write(
            OutboxCompanion(intentos: Value(fila.intentos + 1)),
          );
          return ResultadoPublicacion(
            enviados: enviados,
            descartados: descartados,
            pendientes: await _contar(),
            sinConexion: _ultimoError is! PostgrestException,
          );
      }
    }
    return ResultadoPublicacion(
      enviados: enviados,
      descartados: descartados,
      pendientes: await _contar(),
    );
  }

  Future<Respuesta> _intentar(OutboxData fila) async {
    try {
      await enviar(jsonDecode(fila.sobre) as Map<String, Object?>);
      return Respuesta.aceptado;
    } catch (e) {
      _ultimoError = e;
      final respuesta = clasificarError(e);
      if (respuesta == Respuesta.descartar) {
        dev.log('Evento ${fila.idEvento} (${fila.tipo}) descartado: $e', name: 'ContextApp.Envio');
      }
      return respuesta;
    }
  }

  Object? _ultimoError;

  Future<void> _borrar(OutboxData fila) =>
      (base.delete(base.outbox)..where((o) => o.seq.equals(fila.seq))).go();

  Future<int> _contar() => base.outbox.count().getSingle();
}
