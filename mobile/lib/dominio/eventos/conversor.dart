import 'package:uuid/uuid.dart';

import '../../core/entorno.dart';
import '../../core/tiempo.dart';
import '../../datos/nativo/captura_nativa.dart';
import '../modelos/catalogo.dart';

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
    this.uuid = const Uuid(),
  });

  final Catalogo catalogo;
  final String sal;
  final Entorno entorno;
  final Uuid uuid;

  /// En dev los eventos son del equipo probando: `prueba`, que el análisis excluye.
  String get _origen => entorno == Entorno.dev ? 'prueba' : 'real';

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

      default:
        return null;
    }

    final id = uuid.v4();
    return EventoArmado(
      id: id,
      tipo: r.tipo,
      sobre: {
        'specversion': '1.0',
        'id': id,
        'source': '/contextapp/mobile',
        'type': 'pe.uni.contextapp.${r.tipo}.v1',
        'time': rfc3339(r.instante),
        'datacontenttype': 'application/json',
        'dataschema': 'contracts/eventos/${r.tipo}.v1.json',
        // Agrupa los eventos de una sesión (contracts/sobre.schema.json). Una
        // muestra de ubicación o de movimiento no pertenece a ninguna: lleva
        // el suyo propio.
        'correlationid': sesionId ?? id,
        'origen': _origen,
        'data': data,
      },
    );
  }
}
