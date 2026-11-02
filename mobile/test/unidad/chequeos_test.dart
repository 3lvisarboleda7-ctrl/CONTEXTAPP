import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/dominio/modelos/chequeos.dart';

void main() {
  final ahora = DateTime(2026, 10, 20, 12);
  const todoBien = EstadoSistema(
    permisoUso: true,
    sinOptimizacionBateria: true,
    exentaDePausa: true,
  );

  List<Chequeo> evaluar({
    EstadoSistema sistema = todoBien,
    bool capturaActiva = true,
    int pendientes = 0,
    Duration? hace = const Duration(minutes: 5),
    bool sinConexion = false,
  }) => evaluarEstado(
    sistema: sistema,
    capturaActiva: capturaActiva,
    pendientes: pendientes,
    ultimoEnvio: hace == null ? null : ahora.subtract(hace),
    sinConexion: sinConexion,
    ahora: ahora,
  );

  test('con todo bien solo dice cuándo fue el último envío', () {
    final c = evaluar();
    expect(c.single.nivel, Nivel.ok);
    expect(c.single.titulo, 'Último envío: hace 5 min');
  });

  test('cada ajuste del sistema que falta trae su acción', () {
    final c = evaluar(
      sistema: const EstadoSistema(
        permisoUso: false,
        sinOptimizacionBateria: false,
        exentaDePausa: false,
      ),
    );
    expect({
      for (final x in c) x.accion,
    }, containsAll([AccionChequeo.permisoUso, AccionChequeo.bateria, AccionChequeo.pausa]));
    expect(c.where((x) => x.nivel == Nivel.problema), hasLength(2));
    expect(c.firstWhere((x) => x.accion == AccionChequeo.pausa).nivel, Nivel.aviso);
  });

  test('en Android 10 no existe «pausar actividad» y no se reclama', () {
    final c = evaluar(
      sistema: const EstadoSistema(
        permisoUso: true,
        sinOptimizacionBateria: true,
        exentaDePausa: null,
      ),
    );
    expect(c.any((x) => x.accion == AccionChequeo.pausa), isFalse);
  });

  test('la ubicación aceptada pero sin «todo el tiempo» es un problema', () {
    final c = evaluar(
      sistema: const EstadoSistema(
        permisoUso: true,
        sinOptimizacionBateria: true,
        exentaDePausa: true,
        ubicacionActiva: true,
        permisoUbicacion: true,
        ubicacionSiempre: false,
      ),
    );
    final ubicacion = c.firstWhere((x) => x.accion == AccionChequeo.ubicacion);
    expect(ubicacion.nivel, Nivel.problema);
    expect(ubicacion.titulo, contains('todo el tiempo'));
  });

  test('sin consentimiento de ubicación ni movimiento no se reclama su permiso', () {
    // EstadoSistema por defecto: no aceptó ninguno de los dos.
    final c = evaluar();
    expect(
      c.any((x) => x.accion == AccionChequeo.ubicacion || x.accion == AccionChequeo.actividad),
      isFalse,
    );
  });

  test('el movimiento aceptado sin permiso de actividad es un aviso', () {
    final c = evaluar(
      sistema: const EstadoSistema(
        permisoUso: true,
        sinOptimizacionBateria: true,
        exentaDePausa: true,
        movimientoActivo: true,
      ),
    );
    expect(c.firstWhere((x) => x.accion == AccionChequeo.actividad).nivel, Nivel.aviso);
  });

  group('autoencendido de Xiaomi (#44)', () {
    EstadoSistema xiaomi({required bool? autoencendido, bool esXiaomi = true}) => EstadoSistema(
      permisoUso: true,
      sinOptimizacionBateria: true,
      exentaDePausa: true,
      esXiaomi: esXiaomi,
      autoencendido: autoencendido,
    );

    test('apagado es un aviso con el botón a su pantalla', () {
      final c = evaluar(sistema: xiaomi(autoencendido: false));
      final aviso = c.firstWhere((x) => x.accion == AccionChequeo.autoencendido);
      expect(aviso.nivel, Nivel.aviso);
      expect(aviso.detalle, contains('reiniciar'));
    });

    test('activado no se reclama', () {
      expect(evaluar(sistema: xiaomi(autoencendido: true)).single.nivel, Nivel.ok);
    });

    test('si MIUI no deja leerlo, se avisa igual y se dice por qué', () {
      final c = evaluar(sistema: xiaomi(autoencendido: null));
      final aviso = c.firstWhere((x) => x.accion == AccionChequeo.autoencendido);
      expect(aviso.detalle, contains('no deja comprobarlo'));
    });

    test('en otras marcas no aparece', () {
      final c = evaluar(sistema: xiaomi(autoencendido: null, esXiaomi: false));
      expect(c.any((x) => x.accion == AccionChequeo.autoencendido), isFalse);
    });
  });

  test('la captura en pausa se puede reanudar desde el estado', () {
    expect(evaluar(capturaActiva: false).first.accion, AccionChequeo.reanudar);
  });

  test('un atraso de más de 2 h con pendientes es un problema', () {
    final c = evaluar(pendientes: 40, hace: const Duration(hours: 3));
    expect(c.single.nivel, Nivel.problema);
    expect(c.single.titulo, 'No se envía desde hace 3 h');
  });

  test('un atraso sin nada pendiente no es un problema', () {
    expect(evaluar(hace: const Duration(hours: 9)).single.nivel, Nivel.ok);
  });

  test('sin conexión es un aviso: se envía solo al volver la red', () {
    final c = evaluar(pendientes: 12, sinConexion: true);
    expect(c.single.nivel, Nivel.aviso);
    expect(c.single.titulo, 'Sin conexión');
  });
}
