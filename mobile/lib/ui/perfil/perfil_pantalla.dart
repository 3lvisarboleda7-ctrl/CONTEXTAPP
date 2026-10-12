import 'package:flutter/material.dart';

import '../../dominio/modelos/perfil.dart';
import '../comun/boton_asincrono.dart';

/// Perfil de control (PLAN §6.4). Se envía una sola vez y la app no puede
/// volver a leerlo; por eso se avisa antes de enviar.
class PerfilPantalla extends StatefulWidget {
  const PerfilPantalla({super.key, required this.alGuardar});

  final Future<void> Function(Perfil perfil) alGuardar;

  @override
  State<PerfilPantalla> createState() => _PerfilPantallaState();
}

class _PerfilPantallaState extends State<PerfilPantalla> {
  RangoEdad? _edad;
  EstadoCivil? _estadoCivil;
  RangoIngresos? _ingresos;
  Ocupacion? _ocupacion;

  Perfil? get _perfil {
    final (edad, civil, ingresos, ocupacion) = (_edad, _estadoCivil, _ingresos, _ocupacion);
    if (edad == null || civil == null || ingresos == null || ocupacion == null) return null;
    return Perfil(
      rangoEdad: edad,
      estadoCivil: civil,
      rangoIngresos: ingresos,
      ocupacion: ocupacion,
    );
  }

  @override
  Widget build(BuildContext context) {
    final perfil = _perfil;
    return Scaffold(
      appBar: AppBar(title: const Text('Tu perfil')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            const Text(
              'Sirve para ver si el modelo funciona igual en personas de distintas edades e '
              'ingresos. No se usa para identificarte. Cada pregunta tiene «prefiero no responder».',
            ),
            const SizedBox(height: 20),
            _Pregunta(
              clave: 'edad',
              titulo: 'Rango de edad',
              opciones: RangoEdad.values,
              valor: _edad,
              alCambiar: (v) => setState(() => _edad = v),
            ),
            _Pregunta(
              clave: 'estado_civil',
              titulo: 'Estado civil',
              opciones: EstadoCivil.values,
              valor: _estadoCivil,
              alCambiar: (v) => setState(() => _estadoCivil = v),
            ),
            _Pregunta(
              clave: 'ingresos',
              titulo: 'Ingresos mensuales',
              opciones: RangoIngresos.values,
              valor: _ingresos,
              alCambiar: (v) => setState(() => _ingresos = v),
            ),
            _Pregunta(
              clave: 'ocupacion',
              titulo: 'Ocupación principal',
              opciones: Ocupacion.values,
              valor: _ocupacion,
              alCambiar: (v) => setState(() => _ocupacion = v),
            ),
            const SizedBox(height: 8),
            const Text(
              'Se envía una sola vez. Si te equivocas, escríbele al equipo para corregirlo.',
            ),
            const SizedBox(height: 16),
            BotonAsincrono(
              texto: 'Enviar perfil',
              alPresionar: perfil == null ? null : () => widget.alGuardar(perfil),
            ),
          ],
        ),
      ),
    );
  }
}

class _Pregunta<T extends OpcionPerfil> extends StatelessWidget {
  const _Pregunta({
    required this.clave,
    required this.titulo,
    required this.opciones,
    required this.valor,
    required this.alCambiar,
  });

  final String clave;
  final String titulo;
  final List<T> opciones;
  final T? valor;
  final ValueChanged<T?> alCambiar;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: DropdownButtonFormField<T>(
        key: Key('perfil_$clave'),
        initialValue: valor,
        isExpanded: true,
        decoration: InputDecoration(labelText: titulo, border: const OutlineInputBorder()),
        items: [for (final o in opciones) DropdownMenuItem(value: o, child: Text(o.etiqueta))],
        onChanged: alCambiar,
      ),
    );
  }
}
