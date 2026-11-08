import 'dart:async';
import 'dart:io';

import 'package:supabase_flutter/supabase_flutter.dart' show PostgrestException;

import 'package:contextapp/datos/remoto/participantes.dart';
import 'package:contextapp/dominio/modelos/consentimiento.dart';
import 'package:contextapp/dominio/modelos/perfil.dart';

/// Supabase en memoria: lo que la app vería con RLS para un solo participante.
class ParticipantesFalsos implements Participantes {
  @override
  bool haySesion = true;
  @override
  String? uidLocal = 'uid-p01';

  /// El servidor no contesta: las consultas fallan como sin internet.
  var sinRed = false;

  /// El servidor contestó, pero con un error (RLS, permisos…).
  var errorDelServidor = false;

  /// Con señal mala la consulta del retiro no falla: se queda esperando.
  Completer<DateTime?>? retiradoColgado;

  void _alServidor() {
    if (sinRed) throw const SocketException('sin red');
    if (errorDelServidor) throw const PostgrestException(message: 'rechazado');
  }

  final vigentes = <TipoConsentimiento, String>{};
  final otorgados = <TipoConsentimiento>[];
  bool perfilEnviado = false;
  Map<String, Object?>? celular;

  var preparaciones = 0;
  var recoleccion = const EstadoRecoleccion();
  var estadoFalla = false;

  /// Con señal mala la consulta no falla: se queda esperando. Mientras no se
  /// complete, así responde el servidor.
  Completer<EstadoRecoleccion>? estadoColgado;

  @override
  Future<EstadoRecoleccion> estadoRecoleccion() async {
    if (estadoColgado case final c?) return c.future;
    if (estadoFalla) throw Exception('sin red');
    return recoleccion;
  }

  @override
  Future<void> prepararSesion() async => preparaciones++;

  @override
  Future<void> iniciarSesion(String correo, String clave) async => haySesion = true;
  @override
  Future<void> cerrarSesion() async => haySesion = false;
  @override
  Future<Map<TipoConsentimiento, String>> consentimientosVigentes() async {
    _alServidor();
    return Map.of(vigentes);
  }

  @override
  Future<void> otorgar(TipoConsentimiento tipo) async {
    otorgados.add(tipo);
    vigentes[tipo] = versionConsentimiento;
  }

  @override
  Future<bool> tienePerfil() async {
    _alServidor();
    return perfilEnviado;
  }

  @override
  Future<void> guardarPerfil(Perfil perfil) async => perfilEnviado = true;
  @override
  Future<void> describirCelular({
    required String modelo,
    required int versionAndroid,
    required String flavor,
  }) async => celular = {'modelo': modelo, 'versionAndroid': versionAndroid, 'flavor': flavor};
  @override
  Future<String> codigo() async {
    _alServidor();
    return 'P01';
  }

  final revocados = <TipoConsentimiento>[];
  DateTime? retirado;
  var exportaciones = 0;

  @override
  Future<void> revocar(TipoConsentimiento tipo) async {
    revocados.add(tipo);
    vigentes.remove(tipo);
  }

  @override
  Future<Map<String, Object?>> exportarDatos() async {
    exportaciones++;
    return {
      'participante': {'codigo': 'P01'},
      'eventosCapturados': {'pe.uni.contextapp.uso.registrado.v1': 3},
    };
  }

  @override
  Future<void> retirarse() async {
    retirado = DateTime(2026, 10, 12);
    vigentes.clear();
  }

  @override
  Future<DateTime?> retiradoEn() async {
    if (retiradoColgado case final c?) return c.future;
    _alServidor();
    return retirado;
  }
}
