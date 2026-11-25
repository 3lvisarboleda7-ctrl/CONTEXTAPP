import 'dart:async';

import 'package:flutter/material.dart';

/// La hora y la fecha de la pantalla de inicio, en la hora del celular.
class RelojLauncher extends StatefulWidget {
  const RelojLauncher({super.key, this.reloj = DateTime.now});

  final DateTime Function() reloj;

  @override
  State<RelojLauncher> createState() => _RelojLauncherState();
}

class _RelojLauncherState extends State<RelojLauncher> {
  Timer? _espera;

  @override
  void initState() {
    super.initState();
    _programar();
  }

  /// Al volver al inicio la pantalla se redibuja: el tiempo dormido no lo contó
  /// el temporizador, y sin esto el minuto cambiaría tarde.
  @override
  void didUpdateWidget(RelojLauncher anterior) {
    super.didUpdateWidget(anterior);
    _programar();
  }

  @override
  void dispose() {
    _espera?.cancel();
    super.dispose();
  }

  /// Justo al cambiar el minuto, y no cada segundo: la pantalla de inicio está
  /// abierta todo el día y la batería es un criterio de la prueba de campo.
  void _programar() {
    _espera?.cancel();
    final ahora = widget.reloj();
    final pasado = Duration(
      seconds: ahora.second,
      milliseconds: ahora.millisecond,
      microseconds: ahora.microsecond,
    );
    _espera = Timer(const Duration(minutes: 1) - pasado, () {
      if (!mounted) return;
      setState(() {});
      _programar();
    });
  }

  @override
  Widget build(BuildContext context) {
    final ahora = widget.reloj();
    final estilos = Theme.of(context).textTheme;
    final conSombra = estilos.bodyLarge?.copyWith(color: Colors.white, shadows: sombraTexto);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          horaDe(ahora, con24: MediaQuery.alwaysUse24HourFormatOf(context)),
          key: const Key('hora_launcher'),
          style: estilos.headlineLarge?.copyWith(
            fontSize: 48,
            color: Colors.white,
            shadows: sombraTexto,
          ),
        ),
        Text(fechaDe(ahora), key: const Key('fecha_launcher'), style: conSombra),
      ],
    );
  }
}

/// Para leerse sobre cualquier fondo de pantalla.
const sombraTexto = [Shadow(blurRadius: 4, color: Color(0xB3000000))];

/// `08:43`, o `8:43 a. m.` si el celular usa 12 horas.
String horaDe(DateTime t, {required bool con24}) {
  final minutos = t.minute.toString().padLeft(2, '0');
  if (con24) return '${t.hour.toString().padLeft(2, '0')}:$minutos';
  final hora = t.hour % 12 == 0 ? 12 : t.hour % 12;
  return '$hora:$minutos ${t.hour < 12 ? 'a. m.' : 'p. m.'}';
}

/// `miércoles 25 de noviembre`.
String fechaDe(DateTime t) => '${_dias[t.weekday - 1]} ${t.day} de ${_meses[t.month - 1]}';

const _dias = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'];
const _meses = [
  'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', //
  'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
];
