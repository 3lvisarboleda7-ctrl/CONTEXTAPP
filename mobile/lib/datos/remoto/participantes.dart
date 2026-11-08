import 'package:supabase_flutter/supabase_flutter.dart';

import '../../dominio/modelos/consentimiento.dart';
import '../../dominio/modelos/perfil.dart';
import 'sesion_compartida.dart';

/// Lo que dice el servidor de los 30 días de este participante (0019_fin_recoleccion.sql).
class EstadoRecoleccion {
  const EstadoRecoleccion({this.ultimoDia, this.terminada = false});

  /// Nulo hasta su primer envío, que es el que fija el día 1.
  final DateTime? ultimoDia;
  final bool terminada;

  /// Cuánto se espera al servidor para saberlo. Con señal mala la consulta no
  /// falla: se queda colgada hasta que Android corta la conexión, y ni la
  /// pantalla de estado ni el inicio de la captura deben esperar tanto.
  static const limite = Duration(seconds: 5);
}

/// Lo que la app necesita del participante en Supabase
/// (`supabase/README.md` → Cómo la usa la app).
abstract interface class Participantes {
  /// Sin red lanza una excepción: quien llama decide qué hacer. Puede tardar:
  /// quien llama le pone [EstadoRecoleccion.limite].
  Future<EstadoRecoleccion> estadoRecoleccion();

  bool get haySesion;

  /// El uid de la sesión guardada en el celular. No usa la red.
  String? get uidLocal;

  /// Toma la sesión más reciente (la pudo renovar o cerrar el worker).
  Future<void> prepararSesion();

  Future<void> iniciarSesion(String correo, String clave);

  Future<void> cerrarSesion();

  /// Tipo → versión del texto, solo de los vigentes (`revocado_en` nulo).
  Future<Map<TipoConsentimiento, String>> consentimientosVigentes();

  /// Repetirlo con la misma versión no hace nada.
  Future<void> otorgar(TipoConsentimiento tipo);

  /// El participante no puede leer su perfil: solo saber si ya lo envió.
  Future<bool> tienePerfil();

  /// Se escribe una sola vez.
  Future<void> guardarPerfil(Perfil perfil);

  Future<void> describirCelular({
    required String modelo,
    required int versionAndroid,
    required String flavor,
  });

  /// `P01`, `P02`…: lo asigna el servidor al crear la cuenta.
  Future<String> codigo();

  /// Quitar un solo tipo de dato (CONSENTIMIENTO.md → Tus derechos).
  Future<void> revocar(TipoConsentimiento tipo);

  /// Derecho de acceso: lo que el servidor tiene de este participante.
  Future<Map<String, Object?>> exportarDatos();

  /// Derecho de cancelación. Irreversible: el servidor ya no acepta más eventos.
  Future<void> retirarse();

  /// Cuándo se retiró, o nulo si sigue en el estudio.
  Future<DateTime?> retiradoEn();
}

class ParticipantesSupabase implements Participantes {
  ParticipantesSupabase([SupabaseClient? cliente]) : _cliente = cliente ?? Supabase.instance.client;

  final SupabaseClient _cliente;

  String get _uid => _cliente.auth.currentUser!.id;

  @override
  Future<EstadoRecoleccion> estadoRecoleccion() async {
    await prepararSesion();
    final fila = await _cliente.rpc<Map<String, dynamic>>('fn_estado_recoleccion');
    final ultimoDia = fila['ultimo_dia'] as String?;
    return EstadoRecoleccion(
      ultimoDia: ultimoDia == null ? null : DateTime.parse(ultimoDia),
      terminada: fila['terminada'] as bool,
    );
  }

  @override
  bool get haySesion => _cliente.auth.currentSession != null;

  @override
  String? get uidLocal => _cliente.auth.currentUser?.id;

  @override
  Future<void> prepararSesion() => SesionCompartida(_cliente).alDia();

  /// Con la app abierta más de una hora el token vence, y el worker pudo
  /// renovarlo mientras tanto: cada llamada toma antes la sesión más reciente.
  Future<T> _alDia<T>(Future<T> Function() llamada) async {
    await prepararSesion();
    return llamada();
  }

  @override
  Future<void> iniciarSesion(String correo, String clave) =>
      _cliente.auth.signInWithPassword(email: correo.trim(), password: clave);

  @override
  Future<void> cerrarSesion() => _cliente.auth.signOut();

  @override
  Future<Map<TipoConsentimiento, String>> consentimientosVigentes() async {
    await prepararSesion();
    final filas = await _cliente
        .from('consentimientos')
        .select('tipo, version_texto')
        .isFilter('revocado_en', null);
    return {
      for (final f in filas)
        ?TipoConsentimiento.desdeCodigo(f['tipo'] as String): f['version_texto'] as String,
    };
  }

  @override
  Future<void> otorgar(TipoConsentimiento tipo) => _alDia(
    () => _cliente.rpc<void>(
      'fn_otorgar_consentimiento',
      params: {'tipo': tipo.codigo, 'version_texto': versionConsentimiento},
    ),
  );

  @override
  Future<bool> tienePerfil() => _alDia(() => _cliente.rpc<bool>('fn_tiene_perfil'));

  /// A diferencia de `simulacros` o `apps_criticas_participante`, la columna
  /// `participante_id` de `perfil_participante` no tiene `default auth.uid()`
  /// (0002_perfil.sql), así que va explícita. La RLS rechaza cualquier otro id.
  @override
  Future<void> guardarPerfil(Perfil perfil) => _alDia(
    () => _cliente.from('perfil_participante').insert({'participante_id': _uid, ...perfil.aFila()}),
  );

  @override
  Future<void> describirCelular({
    required String modelo,
    required int versionAndroid,
    required String flavor,
  }) => _alDia(
    () => _cliente
        .from('participantes')
        .update({
          // La columna admite hasta 60 caracteres.
          'modelo_celular': modelo.length > 60 ? modelo.substring(0, 60) : modelo,
          'version_android': versionAndroid,
          'flavor': flavor,
        })
        .eq('id', _uid),
  );

  @override
  Future<void> revocar(TipoConsentimiento tipo) =>
      _alDia(() => _cliente.rpc<void>('fn_revocar_consentimiento', params: {'tipo': tipo.codigo}));

  @override
  Future<Map<String, Object?>> exportarDatos() async {
    await prepararSesion();
    return (await _cliente.rpc<Map<String, dynamic>>('fn_exportar_datos')).cast<String, Object?>();
  }

  @override
  Future<void> retirarse() => _alDia(() => _cliente.rpc<void>('fn_retirar_participante'));

  @override
  Future<DateTime?> retiradoEn() async {
    await prepararSesion();
    final fila = await _cliente.from('participantes').select('retirado_en').eq('id', _uid).single();
    final texto = fila['retirado_en'] as String?;
    return texto == null ? null : DateTime.parse(texto).toLocal();
  }

  @override
  Future<String> codigo() async {
    await prepararSesion();
    final fila = await _cliente.from('participantes').select('codigo').eq('id', _uid).single();
    return fila['codigo'] as String;
  }
}
