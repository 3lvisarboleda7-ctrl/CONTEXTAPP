import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/dominio/modelos/consentimiento.dart';
import 'package:contextapp/dominio/modelos/perfil.dart';

/// Los valores que la app envía tienen que ser los mismos que aceptan los
/// dominios de Supabase. Si alguien cambia uno de los dos lados, esto falla en
/// CI en vez de fallar el `insert` en el celular de un participante.
void main() {
  /// Los valores del `check (value in (...))` del dominio [nombre] en [migracion].
  Set<String> dominio(String migracion, String nombre) {
    final sql = File('../supabase/migrations/$migracion').readAsStringSync();
    final definicion = RegExp(
      'create domain public\\.$nombre as text\\s+check \\(value in \\(([^)]*)\\)\\)',
    ).firstMatch(sql);
    expect(definicion, isNotNull, reason: 'No se encontró el dominio $nombre en $migracion');
    return RegExp("'([^']+)'").allMatches(definicion!.group(1)!).map((m) => m.group(1)!).toSet();
  }

  Set<String> codigos(List<OpcionPerfil> opciones) => {for (final o in opciones) o.codigo};

  test('tipos de consentimiento', () {
    expect({
      for (final t in TipoConsentimiento.values) t.codigo,
    }, dominio('0001_participantes.sql', 'tipo_consentimiento'));
  });

  test('rango de edad', () {
    expect(codigos(RangoEdad.values), dominio('0002_perfil.sql', 'rango_edad'));
  });

  test('estado civil', () {
    expect(codigos(EstadoCivil.values), dominio('0002_perfil.sql', 'estado_civil'));
  });

  test('rango de ingresos', () {
    expect(codigos(RangoIngresos.values), dominio('0002_perfil.sql', 'rango_ingresos'));
  });

  test('ocupación', () {
    expect(codigos(Ocupacion.values), dominio('0002_perfil.sql', 'ocupacion'));
  });
}
