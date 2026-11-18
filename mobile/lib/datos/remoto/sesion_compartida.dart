import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'registro_sesion.dart';

/// La sesión de Supabase la usan dos motores de Flutter en el mismo proceso:
/// el de la app y el del worker (`servicios/segundo_plano.dart`).
///
/// Supabase rota el refresh token en cada renovación y, si alguien vuelve a
/// usar uno ya rotado, cierra la sesión entera: lo trata como robado. Con la
/// renovación automática de `supabase_flutter`, cada motor renovaba con la
/// copia que tenía en memoria; el worker rotaba el token, la app seguía con el
/// viejo y en su siguiente renovación la sesión moría. Pasó en el piloto: desde
/// las 04:15 el worker ya no encontraba sesión y la app consultaba como anónima
/// ("permission denied for table consentimientos").
///
/// Por eso la renovación automática está apagada en los dos motores, la sesión
/// se guarda con [AlmacenSesion] (que siempre relee el disco) y antes de hablar
/// con el servidor se llama a [alDia].
class SesionCompartida {
  SesionCompartida([SupabaseClient? cliente]) : _cliente = cliente ?? Supabase.instance.client;

  final SupabaseClient _cliente;

  /// Dentro de un motor, una puesta al día a la vez.
  static Future<void>? _enCurso;

  /// Toma la sesión más reciente del disco y la renueva solo si venció. Si dos
  /// motores renuevan casi a la vez con el mismo token, Supabase lo acepta: el
  /// token inmediatamente anterior al vigente se acepta siempre (comprobado
  /// en GoTrue v2.197.0). Uno de dos o más renovaciones atrás solo dentro del
  /// intervalo de reutilización (300 s en dev desde el 14/11; antes 10 s), y
  /// pasado ese plazo revoca la sesión entera (S16 en docs/HALLAZGOS.md).
  Future<void> alDia() => _enCurso ??= _alDia().whenComplete(() => _enCurso = null);

  Future<void> _alDia() async {
    final auth = _cliente.auth;
    final guardada = await AlmacenSesion.leer(_cliente);
    if (guardada == null) {
      // El otro motor cerró la sesión (retiro, cierre en dev o token revocado).
      // signOut borra primero la sesión local y después avisa al servidor; si
      // ese aviso falla (sin red), lo local ya quedó cerrado, que es lo que importa.
      if (auth.currentSession != null) {
        RegistroSesion.anotar(
          'alDia: disco vacío, memoria '
          '${RegistroSesion.huella(auth.currentSession?.refreshToken)} -> cierra la local',
        );
        try {
          await auth.signOut(scope: SignOutScope.local);
        } on AuthException catch (_) {}
      }
      return;
    }
    final enDisco = Session.fromJson(jsonDecode(guardada) as Map<String, dynamic>);
    final actual = auth.currentSession;
    final token = enDisco?.refreshToken;
    if (enDisco == null || token == null) return;
    final huellas =
        'disco ${RegistroSesion.huella(token)}, memoria ${RegistroSesion.huella(actual?.refreshToken)}';
    if (enDisco.isExpired) {
      RegistroSesion.anotar('alDia: $huellas; el disco venció -> la renueva con el del disco');
      // Vencida: se renueva con el refresh token del disco, el más reciente.
      // No con recoverSession: con autoRefreshToken apagado, recoverSession
      // no renueva una sesión vencida, la CIERRA y la borra del disco (gotrue
      // 2.27, "if (!_autoRefreshToken ...) _signOut"). Así se perdió la sesión
      // a las 11:25 del 12/10. supabase_flutter guarda la nueva en [AlmacenSesion].
      await auth.setSession(token);
    } else if (actual == null || actual.refreshToken != token) {
      // Vigente pero distinta de la de memoria (la renovó el otro motor): se adopta.
      RegistroSesion.anotar('alDia: $huellas; el disco está vigente -> adopta la del disco');
      await auth.recoverSession(guardada);
    }
  }
}

/// Dónde guarda `supabase_flutter` la sesión, con dos cambios:
///
/// 1. Relee el disco en cada lectura: el original cachea `SharedPreferences` en
///    cada motor, y uno no veía lo que escribió el otro.
/// 2. A `supabase_flutter` le dice que no hay sesión guardada. Al arrancar,
///    `Supabase.initialize` restaura la sesión por su cuenta con
///    `recoverSession`, y con la renovación automática apagada, si ya venció,
///    la CIERRA y la borra del disco antes de que [SesionCompartida] pueda
///    renovarla. Así se perdió dos veces el 12/10 (11:25 y 12:43), cada vez que
///    el worker arrancó con el token vencido. La sesión la restaura solo
///    [SesionCompartida.alDia], que lee el disco con [leer].
///
/// Guarda y borra con la misma clave que el original, para no cerrar las
/// sesiones que ya existen.
class AlmacenSesion extends LocalStorage {
  AlmacenSesion(this.clave);

  /// La de `supabase_flutter`: `sb-<ref del proyecto>-auth-token`.
  factory AlmacenSesion.paraUrl(String url) =>
      AlmacenSesion('sb-${Uri.parse(url).host.split('.').first}-auth-token');

  final String clave;

  /// La sesión guardada, tal como está en el disco ahora.
  static Future<String?> leer(SupabaseClient cliente) =>
      AlmacenSesion.paraUrl(cliente.rest.url).guardada();

  Future<String?> guardada() async => (await _preferencias()).getString(clave);

  Future<SharedPreferences> _preferencias() async {
    final p = await SharedPreferences.getInstance();
    await p.reload();
    return p;
  }

  @override
  Future<void> initialize() async {}

  /// Siempre "no hay": ver el punto 2 de arriba.
  @override
  Future<bool> hasAccessToken() async => false;

  @override
  Future<String?> accessToken() async => null;

  @override
  Future<void> removePersistedSession() async {
    final p = await _preferencias();
    if (RegistroSesion.activo) {
      RegistroSesion.anotar('disco: borra la sesión (tenía ${RegistroSesion.huella(_refresh(p.getString(clave)))})');
    }
    await p.remove(clave);
  }

  @override
  Future<void> persistSession(String persistSessionString) async {
    final p = await _preferencias();
    if (RegistroSesion.activo) {
      final antes = _refresh(p.getString(clave));
      final ahora = _refresh(persistSessionString);
      if (antes != ahora) {
        RegistroSesion.anotar(
          'disco: guarda ${RegistroSesion.huella(ahora)} (tenía ${RegistroSesion.huella(antes)})',
        );
      }
    }
    await p.setString(clave, persistSessionString);
  }

  /// El refresh token de una sesión guardada, para la huella del registro.
  static String? _refresh(String? sesion) {
    if (sesion == null) return null;
    try {
      return (jsonDecode(sesion) as Map<String, dynamic>)['refresh_token'] as String?;
    } catch (_) {
      return null;
    }
  }
}
