import 'dart:convert';

import '../datos/local/base_local.dart';
import '../datos/remoto/simulacros_remoto.dart';
import '../dominio/eventos/conversor.dart';
import '../dominio/modelos/simulacro.dart';

/// «Modo simulacro» (PLAN §6.5, issue #41): el dueño lo activa, otra persona
/// usa el celular en su presencia, y todo lo capturado en ese tramo sale con
/// `origen: simulacro`.
///
/// Supabase guarda el periodo (es lo que delimita los conjuntos A y B) y el
/// celular una copia, que es la que usa el conversor para etiquetar cada
/// registro por su hora. Abrir necesita red: sin la fila del servidor no hay
/// id que citar en los eventos. Cerrar no: queda en el celular y se reintenta.
class Simulacros {
  Simulacros({required this.base, required this.remoto, DateTime Function()? reloj})
    : _reloj = reloj ?? DateTime.now;

  final BaseLocal base;
  final SimulacrosRemoto remoto;
  final DateTime Function() _reloj;

  static const clave = 'simulacros';

  /// Todos los periodos de esta instalación, abiertos y cerrados. Son pocos
  /// (cuatro por participante) y se guardan todos: un lote atrasado de días
  /// tiene que poder etiquetarse igual.
  static Future<List<PeriodoSimulacro>> leer(BaseLocal base) async {
    final texto = await base.leerAjuste(clave);
    if (texto == null) return const [];
    return [
      for (final j in jsonDecode(texto) as List<Object?>)
        PeriodoSimulacro.desdeJson((j! as Map<Object?, Object?>).cast()),
    ];
  }

  Future<void> _guardar(List<PeriodoSimulacro> periodos) =>
      base.escribirAjuste(clave, jsonEncode([for (final p in periodos) p.aJson()]));

  /// El simulacro abierto, o nulo. Uno que llegó al tope ya no cuenta.
  Future<PeriodoSimulacro?> enCurso() async {
    final ahora = _reloj();
    for (final p in await leer(base)) {
      if (p.abiertoEn(ahora)) return p;
    }
    return null;
  }

  Future<PeriodoSimulacro> iniciar(Escenario escenario) async {
    // Antes que nada, lo pendiente: el servidor admite un solo simulacro
    // abierto por participante y rechazaría el nuevo.
    await alDia();
    if (await enCurso() != null) throw StateError('Ya hay un simulacro en curso');

    final inicio = _reloj();
    final id = await remoto.abrir(escenario: escenario.codigo, inicio: inicio);
    final periodo = PeriodoSimulacro(id: id, escenario: escenario, inicio: inicio);
    await base.transaction(() async {
      await _guardar([...await leer(base), periodo]);
      await _encolar(
        armarEvento(
          tipo: 'simulacro.iniciado',
          instante: inicio,
          origen: 'simulacro',
          data: {'simulacroId': id, 'escenario': escenario.codigo},
        ),
      );
    });
    return periodo;
  }

  Future<void> terminar() async {
    final periodo = await enCurso();
    if (periodo != null) await _cerrar(periodo.id, _reloj());
  }

  /// Cierra el que llegó al tope y reintenta los cierres que no llegaron al
  /// servidor. Lo llaman la pantalla de estado y cada sincronización.
  Future<void> alDia() async {
    final ahora = _reloj();
    for (final p in await leer(base)) {
      if (p.fin == null && !p.abiertoEn(ahora)) {
        await _cerrar(p.id, p.finEfectivo);
      } else if (p.fin != null && !p.cerradoEnServidor) {
        await _cerrarEnServidor(p);
      }
    }
  }

  /// La app y el worker pueden llegar aquí a la vez: se vuelve a leer dentro
  /// de la transacción para no encolar dos `simulacro.terminado`.
  Future<void> _cerrar(String id, DateTime fin) async {
    final cerrado = await base.transaction(() async {
      final periodos = await leer(base);
      final i = periodos.indexWhere((p) => p.id == id);
      if (i < 0 || periodos[i].fin != null) return null;
      final cerrado = periodos[i].cerrado(fin: fin);
      await _guardar([...periodos]..[i] = cerrado);
      await _encolar(
        armarEvento(
          tipo: 'simulacro.terminado',
          instante: fin,
          origen: 'simulacro',
          data: {'simulacroId': id},
        ),
      );
      return cerrado;
    });
    if (cerrado != null) await _cerrarEnServidor(cerrado);
  }

  Future<void> _cerrarEnServidor(PeriodoSimulacro periodo) async {
    try {
      await remoto.cerrar(id: periodo.id, fin: periodo.fin!);
    } catch (_) {
      // Sin red: queda marcado y alDia lo reintenta en la próxima sincronización.
      return;
    }
    await base.transaction(() async {
      final periodos = await leer(base);
      await _guardar([
        for (final p in periodos) p.id == periodo.id ? p.cerrado(enServidor: true) : p,
      ]);
    });
  }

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
