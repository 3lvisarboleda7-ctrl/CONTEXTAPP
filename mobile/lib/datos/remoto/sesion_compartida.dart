import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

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
  /// motores renuevan casi a la vez, usan el mismo token vigente, y Supabase
  /// acepta eso dentro de su intervalo de reutilización (10 s).
  Future<void> alDia() => _enCurso ??= _alDia().whenComplete(() => _enCurso = null);

  Future<void> _alDia() async {
    final auth = _cliente.auth;
    final guardada = await AlmacenSesion.leer(_cliente);
    if (guardada == null) {
      // El otro motor cerró la sesión (retiro, cierre en dev o token revocado).
      // signOut borra primero la sesión local y después avisa al servidor; si
      // ese aviso falla (sin red), lo local ya quedó cerrado, que es lo que importa.
      if (auth.currentSession != null) {
        try {
          await auth.signOut(scope: SignOutScope.local);
        } on AuthException catch (_) {}
      }
      return;
    }
    final enDisco = Session.fromJson(jsonDecode(guardada) as Map<String, dynamic>);
    final actual = auth.currentSession;
    if (enDisco == null) return;
    if (actual == null || actual.refreshToken != enDisco.refreshToken || enDisco.isExpired) {
      // Vigente: solo la adopta. Vencida: la renueva con el token del disco y
      // supabase_flutter guarda la nueva a través de [AlmacenSesion].
      await auth.recoverSession(guardada);
    }
  }
}

/// El `LocalStorage` de `supabase_flutter` cachea `SharedPreferences` en cada
/// motor, así que uno no ve lo que escribió el otro. Este relee el disco en
/// cada lectura. Usa la misma clave que el original, para no cerrar las
/// sesiones que ya existen.
class AlmacenSesion extends LocalStorage {
  AlmacenSesion(this.clave);

  /// La de `supabase_flutter`: `sb-<ref del proyecto>-auth-token`.
  factory AlmacenSesion.paraUrl(String url) =>
      AlmacenSesion('sb-${Uri.parse(url).host.split('.').first}-auth-token');

  final String clave;

  static Future<String?> leer(SupabaseClient cliente) =>
      AlmacenSesion.paraUrl(cliente.rest.url).accessToken();

  Future<SharedPreferences> _preferencias() async {
    final p = await SharedPreferences.getInstance();
    await p.reload();
    return p;
  }

  @override
  Future<void> initialize() async {}

  @override
  Future<bool> hasAccessToken() async => (await _preferencias()).containsKey(clave);

  @override
  Future<String?> accessToken() async => (await _preferencias()).getString(clave);

  @override
  Future<void> removePersistedSession() async => (await _preferencias()).remove(clave);

  @override
  Future<void> persistSession(String persistSessionString) async =>
      (await _preferencias()).setString(clave, persistSessionString);
}
