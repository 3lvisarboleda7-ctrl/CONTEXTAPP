/// RFC 3339 con la zona horaria del celular: `2026-10-20T08:15:04.123-05:00`.
///
/// Sin la zona, el servidor leería la hora como UTC y la hora del día, que es
/// la variable principal del modelo, saldría corrida cinco horas
/// (`contracts/README.md`). Por eso no se usa `toIso8601String()`, que en hora
/// local no escribe la zona.
String rfc3339(DateTime instante) {
  final local = instante.toLocal();
  String dos(int n) => n.toString().padLeft(2, '0');
  final fecha =
      '${local.year.toString().padLeft(4, '0')}-${dos(local.month)}-${dos(local.day)}'
      'T${dos(local.hour)}:${dos(local.minute)}:${dos(local.second)}'
      '.${local.millisecond.toString().padLeft(3, '0')}';
  final desfase = local.timeZoneOffset;
  final signo = desfase.isNegative ? '-' : '+';
  final minutos = desfase.inMinutes.abs();
  return '$fecha$signo${dos(minutos ~/ 60)}:${dos(minutos % 60)}';
}
