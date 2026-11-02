import 'package:uuid/uuid.dart';

import '../../core/entorno.dart';
import '../../core/tiempo.dart';
import '../../datos/nativo/captura_nativa.dart';
import '../modelos/catalogo.dart';
import '../modelos/simulacro.dart';

/// Un evento listo para el outbox: el sobre CloudEvents completo
/// (`contracts/sobre.schema.json`) menos `subject` y `recibidoen`, que pone Supabase.
class EventoArmado {
  const EventoArmado({required this.id, required this.tipo, required this.sobre});

  final String id;
  final String tipo;
  final Map<String, Object?> sobre;
}

/// Lo que se recuerda de una sesión entre un lote y otro.
class SesionEnCurso {
  SesionEnCurso({this.criticas = 0, this.ultimaCategoria});

  int criticas;
  String? ultimaCategoria;
}

/// Convierte los registros del buffer nativo en eventos de `contracts/`.
///
/// Es lo único que decide qué sale del celular: el nombre de la app en claro o
/// como hash, la categoría y si es crítica. Todo lo demás (sesiones, posiciones,
/// duraciones) ya viene calculado de `ProcesadorUso.kt`.
class ConversorEventos {
  ConversorEventos({
    required this.catalogo,
    required this.sal,
    required this.entorno,
    this.simulacros = const [],
    this.uuid = const Uuid(),
  });

  final Catalogo catalogo;
  final String sal;
  final Entorno entorno;

  /// Los periodos en «Modo simulacro». Se decide por la hora de cada registro
  /// y no por si el modo está activo al convertir: el lote llega hasta 15 min
  /// después, cuando el simulacro ya pudo terminar.
  final List<PeriodoSimulacro> simulacros;
  final Uuid uuid;

  /// Lo de un simulacro es la clase «otra persona» de los conjuntos A y B
  /// (PLAN §9.4), también en dev, para poder probarlo. Fuera de un simulacro,
  /// en dev los eventos son del equipo probando: `prueba`, que el análisis excluye.
  String _origen(DateTime instante) =>
      simulacroEn(simulacros, instante) != null ? 'simulacro' : origenNormal(entorno);

  /// [sesiones] se lee y se actualiza: trae lo pendiente de lotes anteriores y
  /// queda con lo que sigue abierto. Devuelve nulo si el tipo no se conoce.
  EventoArmado? convertir(RegistroCapturado r, Map<String, SesionEnCurso> sesiones) {
    final d = r.datos;
    // Solo los eventos de una sesión lo traen; la ubicación y el movimiento no.
    final sesionId = d['sesionId'] as String?;
    final Map<String, Object?> data;

    switch (r.tipo) {
      case 'sesion.iniciada' when sesionId != null:
        sesiones[sesionId] = SesionEnCurso();
        data = {'sesionId': sesionId};

      case 'uso.registrado' when sesionId != null:
        final sesion = sesiones.putIfAbsent(sesionId, SesionEnCurso.new);
        final app = catalogo.resolver(
          d['paquete']! as String,
          categoriaAndroid: (d['categoriaAndroid'] as num?)?.toInt() ?? -1,
          sal: sal,
        );
        data = {
          'sesionId': sesionId,
          if (app.paquete != null) 'paquete': app.paquete else 'paqueteHash': app.paqueteHash,
          'categoria': app.categoria,
          'esCritica': app.esCritica,
          'abiertaEn': rfc3339(r.instante),
          'duracionS': d['duracionS'],
          'posicionEnSesion': d['posicionEnSesion'],
          'segundosDesdeDesbloqueo': d['segundosDesdeDesbloqueo'],
          'categoriaAnterior': sesion.ultimaCategoria,
        };
        sesion
          ..ultimaCategoria = app.categoria
          ..criticas += app.esCritica ? 1 : 0;

      case 'sesion.terminada' when sesionId != null:
        final sesion = sesiones.remove(sesionId) ?? SesionEnCurso();
        data = {
          'sesionId': sesionId,
          'duracionS': d['duracionS'],
          'appsAbiertas': d['appsAbiertas'],
          'appsCriticasAbiertas': sesion.criticas,
        };

      // Ya vienen con los nombres y valores del contrato (redondeo a 4
      // decimales y traducción de la actividad hechos en Kotlin): pasan tal cual.
      case 'ubicacion.muestreada':
        data = {
          'latitud': d['latitud'],
          'longitud': d['longitud'],
          if (d['precisionM'] != null) 'precisionM': d['precisionM'],
          'fuente': d['fuente'],
        };

      case 'movimiento.cambiado':
        data = {'actividad': d['actividad'], 'transicion': d['transicion']};

      // El «Estado del celular» del consentimiento (EstadoCelularCollector.kt).
      case 'celular.muestreado':
        data = {
          'bateriaPct': d['bateriaPct'],
          'cargando': d['cargando'],
          'ahorroEnergia': d['ahorroEnergia'],
          'red': d['red'],
        };

      default:
        return null;
    }

    return armarEvento(
      tipo: r.tipo,
      instante: r.instante,
      origen: _origen(r.instante),
      data: data,
      correlacion: sesionId,
      uuid: uuid,
    );
  }
}

String origenNormal(Entorno entorno) => entorno == Entorno.dev ? 'prueba' : 'real';

/// El sobre CloudEvents de un evento de la app (`contracts/sobre.schema.json`).
///
/// [correlacion] agrupa los eventos de una sesión. Lo que no pertenece a
/// ninguna (una muestra de ubicación, el inicio de un simulacro) lleva su
/// propio id.
EventoArmado armarEvento({
  required String tipo,
  required DateTime instante,
  required String origen,
  required Map<String, Object?> data,
  String? correlacion,
  Uuid uuid = const Uuid(),
}) {
  final id = uuid.v4();
  return EventoArmado(
    id: id,
    tipo: tipo,
    sobre: {
      'specversion': '1.0',
      'id': id,
      'source': '/contextapp/mobile',
      'type': 'pe.uni.contextapp.$tipo.v1',
      'time': rfc3339(instante),
      'datacontenttype': 'application/json',
      'dataschema': 'contracts/eventos/$tipo.v1.json',
      'correlationid': correlacion ?? id,
      'origen': origen,
      'data': data,
    },
  );
}
