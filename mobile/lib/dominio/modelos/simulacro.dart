/// Escenarios del protocolo de simulacros (PLAN §3.1 y §6.5). Los códigos son
/// los del `check` de `simulacros.escenario` (0007_simulacros.sql).
enum Escenario {
  a(
    'A',
    'Lugar u hora inusual',
    'Donde o cuando casi nunca usas el celular: otro distrito, de madrugada.',
  ),
  b(
    'B',
    'Ruta y hora habituales',
    'Donde y cuando sueles usarlo: tu casa, la universidad, tu ruta de siempre.',
  );

  const Escenario(this.codigo, this.titulo, this.descripcion);

  final String codigo;
  final String titulo;
  final String descripcion;

  static Escenario desdeCodigo(String codigo) => values.firstWhere((e) => e.codigo == codigo);
}

/// Un simulacro dura minutos: desbloquear, abrir una o dos apps y una crítica
/// hasta el inicio de sesión. Si el dueño se olvida de terminarlo, se cierra
/// solo aquí, para que no quede media tarde de uso real marcada como impostor.
const topeSimulacro = Duration(minutes: 60);

/// Un periodo en «Modo simulacro», tal como lo recuerda el celular.
///
/// Las horas son del reloj del celular a propósito: lo que se etiqueta con
/// ellas es el `time` de cada evento, que también sale de ese reloj. Con la
/// hora del servidor, un celular adelantado un minuto marcaría mal los bordes.
class PeriodoSimulacro {
  const PeriodoSimulacro({
    required this.id,
    required this.escenario,
    required this.inicio,
    this.fin,
    this.cerradoEnServidor = false,
  });

  factory PeriodoSimulacro.desdeJson(Map<String, Object?> j) => PeriodoSimulacro(
    id: j['id']! as String,
    escenario: Escenario.desdeCodigo(j['escenario']! as String),
    inicio: DateTime.parse(j['inicio']! as String),
    fin: j['fin'] == null ? null : DateTime.parse(j['fin']! as String),
    cerradoEnServidor: j['cerradoEnServidor'] as bool? ?? false,
  );

  /// El id de la fila en `simulacros`: lo asigna Supabase.
  final String id;
  final Escenario escenario;
  final DateTime inicio;

  /// Nulo mientras sigue abierto.
  final DateTime? fin;

  /// `terminado_en` ya quedó escrito en Supabase. Sin red se reintenta.
  final bool cerradoEnServidor;

  /// Dónde termina de verdad: al terminarlo, o al llegar al tope.
  DateTime get finEfectivo {
    final tope = inicio.add(topeSimulacro);
    final fin = this.fin;
    return fin == null || fin.isAfter(tope) ? tope : fin;
  }

  bool abiertoEn(DateTime ahora) => fin == null && ahora.isBefore(finEfectivo);

  /// Un registro es del simulacro si su hora cae en [inicio, finEfectivo).
  bool contiene(DateTime instante) => !instante.isBefore(inicio) && instante.isBefore(finEfectivo);

  PeriodoSimulacro cerrado({DateTime? fin, bool? enServidor}) => PeriodoSimulacro(
    id: id,
    escenario: escenario,
    inicio: inicio,
    fin: fin ?? this.fin,
    cerradoEnServidor: enServidor ?? cerradoEnServidor,
  );

  Map<String, Object?> aJson() => {
    'id': id,
    'escenario': escenario.codigo,
    'inicio': inicio.toUtc().toIso8601String(),
    'fin': fin?.toUtc().toIso8601String(),
    'cerradoEnServidor': cerradoEnServidor,
  };
}

/// El periodo que contiene [instante], o nulo si fue uso normal.
PeriodoSimulacro? simulacroEn(Iterable<PeriodoSimulacro> periodos, DateTime instante) {
  for (final p in periodos) {
    if (p.contiene(instante)) return p;
  }
  return null;
}
