import 'dart:convert';

import 'package:uuid/uuid.dart';

import '../core/entorno.dart';
import '../datos/local/base_local.dart';
import '../dominio/eventos/conversor.dart';
import '../dominio/modelos/launcher.dart';
import '../dominio/modelos/simulacro.dart';
import 'simulacros.dart';

/// Qué hace el launcher con lo que decide (`riesgo.evaluado.v1`, #66).
enum ModoProteccion {
  /// El launcher actúa: pide el PIN u oculta.
  activo,

  /// Solo registra lo que habría hecho (día 1 de la prueba de campo).
  sombra,

  /// El dueño pausó la protección (decisión L).
  pausado,
}

/// Deja en el outbox lo que decidió el launcher (`riesgo.evaluado`) y la
/// respuesta del dueño después del PIN (`riesgo.confirmado`). Los envía el
/// sincronizador, como todo lo demás: el celular nunca escribe directo en
/// `eventos_riesgo` (0009).
///
/// **Solo con el modelo del dueño.** Una evaluación sin versión (el modelo de
/// demostración, un nivel forzado de prueba) no se envía: su puntaje no dice
/// nada del dueño y ensuciaría lo que usa el juicio de cambio de hábitos.
class RegistroRiesgo {
  RegistroRiesgo({
    required this.base,
    this.entorno = Entorno.dev,
    DateTime Function()? reloj,
    this.uuid = const Uuid(),
  }) : _reloj = reloj ?? DateTime.now;

  final BaseLocal base;

  /// El launcher solo existe en dev: sus eventos salen con `origen: prueba`
  /// (la prueba de campo es en dev, decisión J), o `simulacro` durante uno.
  final Entorno entorno;
  final DateTime Function() _reloj;
  final Uuid uuid;

  /// Devuelve el `eventoRiesgoId`, o nulo si no se envió nada.
  Future<String?> evaluado(EvaluacionLauncher e, {ModoProteccion modo = ModoProteccion.activo}) async {
    final version = e.modeloVersion;
    if (version == null || !enviable(e)) return null;
    final ahora = _reloj();
    final id = uuid.v4();
    await _encolar(
      armarEvento(
        tipo: 'riesgo.evaluado',
        instante: ahora,
        origen: await _origen(ahora),
        data: datosEvaluado(e, eventoRiesgoId: id, modeloVersion: version, modo: modo),
        correlacion: id,
        uuid: uuid,
      ),
    );
    return id;
  }

  /// El origen es el de la evaluación ([evaluadaEn]): si un simulacro termina
  /// mientras el dueño responde, la respuesta sigue siendo del simulacro.
  Future<void> confirmado(
    String eventoRiesgoId, {
    required bool fuiYo,
    required Duration espera,
    DateTime? evaluadaEn,
  }) async {
    final ahora = _reloj();
    await _encolar(
      armarEvento(
        tipo: 'riesgo.confirmado',
        instante: ahora,
        origen: await _origen(evaluadaEn ?? ahora),
        data: {
          'eventoRiesgoId': eventoRiesgoId,
          'fuiYo': fuiYo,
          'segundosHastaResponder': espera.isNegative ? 0 : espera.inSeconds,
        },
        correlacion: eventoRiesgoId,
        uuid: uuid,
      ),
    );
  }

  Future<String> _origen(DateTime instante) async =>
      simulacroEn(await Simulacros.leer(base), instante) != null ? 'simulacro' : origenNormal(entorno);

  Future<void> _encolar(EventoArmado evento) => base
      .into(base.outbox)
      .insert(
        OutboxCompanion.insert(
          idEvento: evento.id,
          tipo: evento.tipo,
          sobre: jsonEncode(evento.sobre),
          creadoEn: DateTime.now(),
        ),
      );
}

/// Lo que el contrato rechazaría no se envía: el servidor lo descartaría
/// entero (`sobre_invalido`) y la pantalla preguntaría «¿Fuiste tú?» por un
/// evento que no existe. Un puntaje negativo sería un modelo roto (#96: mayor
/// es más anómalo, desde 0).
bool enviable(EvaluacionLauncher e) {
  final version = e.modeloVersion;
  final puntaje = e.puntaje;
  final lat = e.latitud;
  final lon = e.longitud;
  return version != null &&
      version.isNotEmpty &&
      // maxLength de JSON Schema cuenta caracteres, no unidades UTF-16.
      version.runes.length <= 40 &&
      _categorias.contains(e.categoria) &&
      _actividades.contains(e.actividad) &&
      !(puntaje != null && puntaje.isFinite && puntaje < 0) &&
      (lat == null || (lat >= -90 && lat <= 90)) &&
      (lon == null || (lon >= -180 && lon <= 180));
}

const _categorias = {
  'banca', 'billetera', 'pagos', 'correo', 'autenticador', 'mensajeria', 'redes', //
  'entretenimiento', 'productividad', 'navegador', 'compras', 'transporte', 'utilidades', 'otro',
};
const _actividades = {'quieto', 'a_pie', 'en_vehiculo', 'desconocida'};

/// El tope general del servidor para un número de `data` (0023, `c_maximo_general`):
/// un puntaje mayor se rechazaría con todo el evento.
const puntajeMaximo = 1e15;

/// El `data` de `riesgo.evaluado.v1`.
Map<String, Object?> datosEvaluado(
  EvaluacionLauncher e, {
  required String eventoRiesgoId,
  required String modeloVersion,
  required ModoProteccion modo,
}) {
  final nivel = switch (e.nivel) {
    NivelProteccion.normal => 'bajo',
    NivelProteccion.pin => 'medio',
    NivelProteccion.oculta => 'alto',
  };
  // Fuera de activo, el launcher no actuó: nivel dice lo que habría hecho.
  final accion = modo != ModoProteccion.activo
      ? 'permitio'
      : switch (e.nivel) {
          NivelProteccion.normal => 'permitio',
          NivelProteccion.pin => 'pidio_pin',
          NivelProteccion.oculta => 'oculto',
        };
  final puntaje = e.puntaje;
  final conUbicacion = e.latitud != null && e.longitud != null;
  return {
    'eventoRiesgoId': eventoRiesgoId,
    'modeloVersion': modeloVersion,
    // JSON no admite NaN: un puntaje no finito va como nulo, y es riesgo alto (M4).
    // Uno por encima del tope del servidor, igual: es un impostor muy raro, y
    // perder el evento entero sería perder justo esa señal.
    'puntaje': puntaje != null && puntaje.isFinite && puntaje <= puntajeMaximo ? puntaje : null,
    'nivel': nivel,
    'accion': accion,
    'modo': modo.name,
    'esCritica': true,
    'categoria': e.categoria,
    'actividad': e.actividad,
    'latenciaMs': e.latenciaMs < 0 ? 0 : e.latenciaMs,
    if (conUbicacion) 'latitud': e.latitud,
    if (conUbicacion) 'longitud': e.longitud,
  };
}
