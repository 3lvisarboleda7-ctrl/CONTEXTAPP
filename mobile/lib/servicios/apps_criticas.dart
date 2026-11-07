import 'dart:convert';

import '../datos/local/base_local.dart';
import '../datos/nativo/captura_nativa.dart';
import '../datos/remoto/apps_criticas_remoto.dart';
import '../dominio/modelos/catalogo.dart';
import 'sincronizador.dart';

/// Una app del celular, tal como se muestra para marcarla.
class OpcionApp {
  const OpcionApp({
    required this.paquete,
    required this.nombre,
    required this.criticaParaTodos,
    required this.marcada,
    required this.enCatalogo,
  });

  final String paquete;
  final String nombre;

  /// Crítica por el catálogo (bancos, billeteras): no se puede desmarcar.
  final bool criticaParaTodos;
  final bool marcada;

  /// Su nombre es público: la marca se guarda en Supabase. Si no, solo aquí.
  final bool enCatalogo;
}

/// «Marcar mis apps críticas» (issue #41, PLAN §11). Una app crítica es la
/// que, abierta por otra persona, preocuparía a su dueño.
///
/// Dónde se guarda cada marca depende de la app, para cumplir el
/// consentimiento («el nombre exacto solo se guarda si está en la lista
/// pública»):
///   - del catálogo: en `apps_criticas_participante`, en Supabase;
///   - de fuera: solo en este celular. El servidor ve `esCritica: true` en sus
///     eventos, pero el nombre sigue saliendo como hash.
class AppsCriticas {
  AppsCriticas({required this.base, required this.captura, required this.remoto});

  final BaseLocal base;
  final CapturaNativa captura;
  final AppsCriticasRemoto remoto;

  Future<Set<String>> _locales() async {
    final texto = await base.leerAjuste(Sincronizador.claveCriticasLocales);
    return texto == null ? {} : {...(jsonDecode(texto) as List<Object?>).cast<String>()};
  }

  Future<void> _guardarLocales(Set<String> paquetes) => base.escribirAjuste(
    Sincronizador.claveCriticasLocales,
    jsonEncode(paquetes.toList()..sort()),
  );

  /// Sin red, el catálogo que guardó la última sincronización.
  Future<Catalogo> _catalogo() async {
    try {
      return await remoto.catalogo();
    } catch (_) {
      final guardado = await base.leerAjuste(Sincronizador.claveCatalogo);
      if (guardado == null) rethrow;
      return Catalogo.desdeJson(guardado);
    }
  }

  /// Las apps del cajón: primero las críticas, después el resto por nombre.
  Future<List<OpcionApp>> opciones() async {
    final apps = await captura.appsLanzables();
    final catalogo = await _catalogo();
    final locales = await _locales();
    final opciones = [
      for (final a in apps)
        OpcionApp(
          paquete: a.paquete,
          nombre: a.nombre,
          criticaParaTodos: catalogo.apps[a.paquete]?.esCritica ?? false,
          marcada: catalogo.criticasPropias.contains(a.paquete) || locales.contains(a.paquete),
          enCatalogo: catalogo.apps.containsKey(a.paquete),
        ),
    ];
    bool critica(OpcionApp o) => o.criticaParaTodos || o.marcada;
    return [...opciones.where(critica), ...opciones.where((o) => !critica(o))];
  }

  Future<void> cambiar(OpcionApp app, {required bool marcada}) async {
    if (app.criticaParaTodos) return;
    if (app.enCatalogo) {
      marcada ? await remoto.marcar(app.paquete) : await remoto.desmarcar(app.paquete);
      // Pudo marcarla en el celular cuando aún no estaba en el catálogo: sin
      // quitarla también de ahí, seguiría marcada para siempre.
      if (!marcada) {
        final locales = await _locales();
        if (locales.remove(app.paquete)) await _guardarLocales(locales);
      }
      return;
    }
    final locales = await _locales();
    marcada ? locales.add(app.paquete) : locales.remove(app.paquete);
    await _guardarLocales(locales);
  }
}
