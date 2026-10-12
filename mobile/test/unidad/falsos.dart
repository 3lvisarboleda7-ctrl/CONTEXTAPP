import 'package:contextapp/datos/remoto/participantes.dart';
import 'package:contextapp/dominio/modelos/consentimiento.dart';
import 'package:contextapp/dominio/modelos/perfil.dart';

/// Supabase en memoria: lo que la app vería con RLS para un solo participante.
class ParticipantesFalsos implements Participantes {
  @override
  bool haySesion = true;
  final vigentes = <TipoConsentimiento, String>{};
  final otorgados = <TipoConsentimiento>[];
  bool perfilEnviado = false;
  Map<String, Object?>? celular;

  @override
  Future<void> iniciarSesion(String correo, String clave) async => haySesion = true;
  @override
  Future<void> cerrarSesion() async => haySesion = false;
  @override
  Future<Map<TipoConsentimiento, String>> consentimientosVigentes() async => Map.of(vigentes);
  @override
  Future<void> otorgar(TipoConsentimiento tipo) async {
    otorgados.add(tipo);
    vigentes[tipo] = versionConsentimiento;
  }

  @override
  Future<bool> tienePerfil() async => perfilEnviado;
  @override
  Future<void> guardarPerfil(Perfil perfil) async => perfilEnviado = true;
  @override
  Future<void> describirCelular({
    required String modelo,
    required int versionAndroid,
    required String flavor,
  }) async => celular = {'modelo': modelo, 'versionAndroid': versionAndroid, 'flavor': flavor};
  @override
  Future<String> codigo() async => 'P01';
}
