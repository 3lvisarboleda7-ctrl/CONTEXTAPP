import '../../datos/nativo/captura_nativa.dart';

enum Nivel { ok, aviso, problema }

/// Lo que se puede hacer desde la pantalla de estado para resolver un chequeo.
enum AccionChequeo {
  permisoUso,
  ubicacion,
  actividad,
  bateria,
  pausa,
  autoencendido,
  reanudar,
  enviar,
}

class Chequeo {
  const Chequeo(this.nivel, this.titulo, {this.detalle, this.accion});

  final Nivel nivel;
  final String titulo;
  final String? detalle;
  final AccionChequeo? accion;
}

/// Más de esto sin enviar, con registros pendientes, ya no es un atraso del
/// worker (15 min, o un poco más en Doze): algo impide enviar.
const atrasoMaximo = Duration(hours: 2);

/// El semáforo de la pantalla de estado (PLAN §14.1, S7). Es lo que mira el
/// participante cuando se le pregunta si funciona, así que cada problema dice
/// qué hacer, no qué falló por dentro.
List<Chequeo> evaluarEstado({
  required EstadoSistema sistema,
  required bool capturaActiva,
  required int pendientes,
  required DateTime? ultimoEnvio,
  required bool sinConexion,
  required DateTime ahora,
}) => [
  if (!capturaActiva)
    const Chequeo(
      Nivel.problema,
      'La captura está en pausa',
      detalle: 'No se recoge nada hasta que la reanudes.',
      accion: AccionChequeo.reanudar,
    ),
  if (!sistema.permisoUso)
    const Chequeo(
      Nivel.problema,
      'Falta el acceso a datos de uso',
      detalle: 'Sin él no se puede saber qué tipo de app usas.',
      accion: AccionChequeo.permisoUso,
    ),
  // Solo si aceptó ese tipo de dato: sin consentimiento no hace falta el permiso.
  if (sistema.ubicacionActiva && !sistema.permisoUbicacion)
    const Chequeo(
      Nivel.problema,
      'Falta el permiso de ubicación',
      detalle: 'Aceptaste compartir tu ubicación, pero Android no lo permite todavía.',
      accion: AccionChequeo.ubicacion,
    )
  else if (sistema.ubicacionActiva && !sistema.ubicacionSiempre)
    const Chequeo(
      Nivel.problema,
      'La ubicación no está en «Permitir todo el tiempo»',
      detalle:
          'Sin eso no se toma con la pantalla apagada. En Ajustes → Permisos → Ubicación, '
          'elige «Permitir todo el tiempo».',
      accion: AccionChequeo.ubicacion,
    ),
  if (sistema.movimientoActivo && !sistema.permisoActividad)
    const Chequeo(
      Nivel.aviso,
      'Falta el permiso de actividad física',
      detalle: 'Aceptaste compartir si estás quieto o en movimiento, pero Android no lo permite.',
      accion: AccionChequeo.actividad,
    ),
  if (!sistema.sinOptimizacionBateria)
    const Chequeo(
      Nivel.problema,
      'La optimización de batería está activa',
      detalle:
          'Android puede detener la captura. En Ajustes, busca ContextApp con la lupa, '
          'entra a «Permitir uso en segundo plano» y elige «Sin restricciones».',
      accion: AccionChequeo.bateria,
    ),
  if (sistema.exentaDePausa == false)
    const Chequeo(
      Nivel.aviso,
      '«Pausar actividad si no se usa» está activo',
      detalle:
          'Android puede apagar la app si no la abres en un tiempo. En Ajustes, baja hasta '
          'el final y desactiva «Administrar la app si no se usa».',
      accion: AccionChequeo.pausa,
    ),
  // MIUI lo trae apagado y Android no lo ve: es lo único que deja a un Xiaomi
  // en verde sin estarlo (issue #44). Si no se puede leer, se avisa igual.
  if (sistema.esXiaomi && sistema.autoencendido != true)
    Chequeo(
      Nivel.aviso,
      'Falta activar el autoencendido',
      detalle: sistema.autoencendido == null
          ? 'Este Xiaomi no deja comprobarlo. Si ya activaste el interruptor de ContextApp '
                'en «Autoencendido», puedes ignorar este aviso.'
          : 'Sin él la captura se detiene al reiniciar el celular. Busca ContextApp en la '
                'lista y activa su interruptor.',
      accion: AccionChequeo.autoencendido,
    ),
  ..._envio(pendientes, ultimoEnvio, sinConexion, ahora),
];

Iterable<Chequeo> _envio(int pendientes, DateTime? ultimo, bool sinConexion, DateTime ahora) sync* {
  if (sinConexion && pendientes > 0) {
    yield Chequeo(
      Nivel.aviso,
      'Sin conexión',
      detalle: '$pendientes registros esperan. Se envían solos cuando vuelva internet.',
      accion: AccionChequeo.enviar,
    );
    return;
  }
  if (ultimo == null) {
    yield Chequeo(
      pendientes > 0 ? Nivel.aviso : Nivel.ok,
      'Todavía no se envió nada',
      detalle: pendientes > 0 ? '$pendientes registros esperan envío.' : null,
      accion: pendientes > 0 ? AccionChequeo.enviar : null,
    );
    return;
  }
  final hace = ahora.difference(ultimo);
  if (pendientes > 0 && hace > atrasoMaximo) {
    yield Chequeo(
      Nivel.problema,
      'No se envía desde ${haceCuanto(ultimo, ahora)}',
      detalle: '$pendientes registros esperan envío.',
      accion: AccionChequeo.enviar,
    );
    return;
  }
  yield Chequeo(
    Nivel.ok,
    'Último envío: ${haceCuanto(ultimo, ahora)}',
    detalle: pendientes > 0 ? '$pendientes registros esperan el próximo envío.' : null,
  );
}

String haceCuanto(DateTime instante, DateTime ahora) {
  final hace = ahora.difference(instante);
  if (hace.inMinutes < 1) return 'hace un momento';
  if (hace.inHours < 1) return 'hace ${hace.inMinutes} min';
  if (hace.inDays < 1) return 'hace ${hace.inHours} h';
  return hace.inDays == 1 ? 'hace 1 día' : 'hace ${hace.inDays} días';
}
