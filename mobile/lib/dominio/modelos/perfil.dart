/// Variables de control del participante (PLAN §6.4). Nunca son entrada del
/// modelo: solo sirven para ver si rinde distinto por grupo (H2).
///
/// Los códigos son los de los dominios de `supabase/migrations/0002_perfil.sql`;
/// si no coinciden, el `insert` falla.
library;

/// Un valor de una pregunta del perfil: lo que se guarda y lo que se muestra.
abstract interface class OpcionPerfil {
  String get codigo;
  String get etiqueta;
}

const _prefieroNoResponder = 'prefiero_no_responder';

enum RangoEdad implements OpcionPerfil {
  de18a24('18-24', '18 a 24 años'),
  de25a34('25-34', '25 a 34 años'),
  de35a49('35-49', '35 a 49 años'),
  de50a64('50-64', '50 a 64 años'),
  de65oMas('65+', '65 años o más'),
  noResponde(_prefieroNoResponder, 'Prefiero no responder');

  const RangoEdad(this.codigo, this.etiqueta);
  @override
  final String codigo;
  @override
  final String etiqueta;
}

enum EstadoCivil implements OpcionPerfil {
  soltero('soltero', 'Soltero/a'),
  casadoOConviviente('casado_o_conviviente', 'Casado/a o conviviente'),
  divorciadoOSeparado('divorciado_o_separado', 'Divorciado/a o separado/a'),
  viudo('viudo', 'Viudo/a'),
  noResponde(_prefieroNoResponder, 'Prefiero no responder');

  const EstadoCivil(this.codigo, this.etiqueta);
  @override
  final String codigo;
  @override
  final String etiqueta;
}

/// Ingresos mensuales en soles. Es dato sensible: por eso va en rangos.
enum RangoIngresos implements OpcionPerfil {
  sinIngresos('sin_ingresos', 'Sin ingresos propios'),
  hasta1025('hasta_1025', 'Hasta S/ 1 025'),
  de1026a2500('1026_2500', 'S/ 1 026 a S/ 2 500'),
  de2501a5000('2501_5000', 'S/ 2 501 a S/ 5 000'),
  de5001a10000('5001_10000', 'S/ 5 001 a S/ 10 000'),
  masDe10000('mas_de_10000', 'Más de S/ 10 000'),
  noResponde(_prefieroNoResponder, 'Prefiero no responder');

  const RangoIngresos(this.codigo, this.etiqueta);
  @override
  final String codigo;
  @override
  final String etiqueta;
}

enum Ocupacion implements OpcionPerfil {
  estudia('estudia', 'Estudio'),
  trabaja('trabaja', 'Trabajo'),
  ambos('ambos', 'Estudio y trabajo'),
  otro('otro', 'Otro'),
  noResponde(_prefieroNoResponder, 'Prefiero no responder');

  const Ocupacion(this.codigo, this.etiqueta);
  @override
  final String codigo;
  @override
  final String etiqueta;
}

class Perfil {
  const Perfil({
    required this.rangoEdad,
    required this.estadoCivil,
    required this.rangoIngresos,
    required this.ocupacion,
  });

  final RangoEdad rangoEdad;
  final EstadoCivil estadoCivil;
  final RangoIngresos rangoIngresos;
  final Ocupacion ocupacion;

  /// Las columnas de `perfil_participante`. `participante_id` lo pone Supabase.
  Map<String, String> aFila() => {
    'rango_edad': rangoEdad.codigo,
    'estado_civil': estadoCivil.codigo,
    'rango_ingresos': rangoIngresos.codigo,
    'ocupacion': ocupacion.codigo,
  };
}
