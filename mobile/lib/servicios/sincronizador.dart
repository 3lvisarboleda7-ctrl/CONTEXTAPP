import 'dart:convert';
import 'dart:math';

import 'package:drift/drift.dart';
import 'package:flutter/foundation.dart' show debugPrint;

import '../core/entorno.dart';
import '../datos/local/base_local.dart';
import '../datos/nativo/captura_nativa.dart';
import '../datos/remoto/publicador_eventos.dart';
import '../dominio/eventos/conversor.dart';
import '../dominio/modelos/catalogo.dart';
import 'modelo_dueno.dart' show ModeloInvalido;
import 'simulacros.dart';

/// Buffer nativo → outbox → Supabase. Lo usan la app abierta y el worker de
/// 15 min (`servicios/segundo_plano.dart`); pueden coincidir, y está hecho para
/// que eso no duplique nada.
class Sincronizador {
  Sincronizador({
    required this.base,
    required this.captura,
    required this.publicador,
    required this.descargarCatalogo,
    required this.entorno,
    this.prepararSesion,
    this.simulacros,
    required this.modeloDueno,
  });

  final BaseLocal base;
  final CapturaNativa captura;
  final PublicadorEventos publicador;
  final Future<Catalogo> Function() descargarCatalogo;
  final Entorno entorno;

  /// Pone la sesión al día antes de hablar con el servidor (`SesionCompartida`).
  final Future<void> Function()? prepararSesion;

  /// Para cerrar en Supabase el simulacro que llegó al tope aunque nadie abra
  /// la app. Sin él, los periodos se leen igual de la base local.
  final Simulacros? simulacros;

  /// Baja el modelo del dueño para el launcher (`ModeloDueno.alDia`). Solo en
  /// dev: nulo en la APK de los participantes, que no trae launcher. Obligatorio
  /// a propósito: olvidarlo en uno de los dos motores no daría ningún error.
  final Future<void> Function()? modeloDueno;

  static const claveSal = 'sal_hash';
  static const claveCatalogo = 'catalogo';
  static const claveBufferHasta = 'buffer_hasta_id';
  static const claveUltimoEnvio = 'ultimo_envio';

  /// Apps críticas de fuera del catálogo, marcadas solo en este celular.
  static const claveCriticasLocales = 'criticas_locales';

  /// Una sincronización a la vez dentro de este motor de Flutter.
  static Future<void>? _enCurso;

  Future<ResultadoPublicacion> sincronizar({bool capturarAntes = true}) async {
    while (_enCurso != null) {
      await _enCurso;
    }
    final hecho = _sincronizar(capturarAntes);
    _enCurso = hecho.then((_) {}, onError: (_) {});
    try {
      return await hecho;
    } finally {
      _enCurso = null;
    }
  }

  Future<ResultadoPublicacion> _sincronizar(bool capturarAntes) async {
    if (capturarAntes) await captura.capturarAhora();
    try {
      await prepararSesion?.call();
    } catch (_) {
      // Sin red no se puede renovar: el publicador lo reintenta o espera.
    }
    try {
      await simulacros?.alDia();
    } catch (_) {
      // Un fallo aquí no debe frenar el envío de lo capturado.
    }

    final catalogo = await _catalogo();
    // Sin catálogo no se sabe qué nombres pueden salir en claro: se espera.
    // El buffer nativo guarda todo hasta entonces.
    if (catalogo != null) await convertirPendientes(catalogo);

    final resultado = await publicador.publicar();
    if (resultado.retirado) {
      // El servidor ya marcó el retiro: no se captura ni se guarda nada más.
      await captura.vaciar();
      await base.vaciar();
    } else if (resultado.terminada) {
      // Terminaron sus 30 días: el consentimiento promete esa fecha de fin. Se
      // comprueba aquí porque esto también corre en segundo plano, sin abrir la app.
      await captura.pausar();
      await captura.vaciar();
      await base.vaciarPendientes();
    } else if (resultado.enviados > 0) {
      await base.escribirAjuste(claveUltimoEnvio, DateTime.now().toUtc().toIso8601String());
    }
    // Al final: lo capturado ya salió, y una descarga lenta o fallida no lo frena.
    if (!resultado.retirado) await _bajarModelo();
    return resultado;
  }

  Future<void> _bajarModelo() async {
    try {
      await modeloDueno?.call();
    } catch (e) {
      // Se queda el que había, y la próxima sincronización lo reintenta. Solo el
      // tipo del error: el mensaje puede llevar la ruta con el id del participante.
      debugPrint('No se pudo actualizar el modelo del dueño (${e is ModeloInvalido ? e : e.runtimeType})');
    }
  }

  /// Pasa del buffer nativo al outbox, en lotes. Cada lote se guarda en una
  /// transacción junto con el último id leído: si la app muere antes de
  /// confirmarle al buffer nativo, el siguiente intento salta lo ya convertido
  /// en vez de convertirlo otra vez con ids nuevos (que el servidor no
  /// reconocería como repetidos).
  Future<void> convertirPendientes(Catalogo catalogo) async {
    final conversor = ConversorEventos(
      catalogo: catalogo,
      sal: await _sal(),
      entorno: entorno,
      simulacros: await Simulacros.leer(base),
    );
    var ultimoLeido = 0;
    while (true) {
      final lote = await captura.leerPendientes(limite: 300);
      // Si el buffer nativo devuelve otra vez lo ya leído (no borró al
      // confirmar), se para: seguir sería un bucle infinito en segundo plano.
      if (lote.isEmpty || lote.last.id <= ultimoLeido) return;
      ultimoLeido = lote.last.id;

      await base.transaction(() async {
        final hasta = int.tryParse(await base.leerAjuste(claveBufferHasta) ?? '') ?? 0;
        final sesiones = {
          for (final s in await base.select(base.sesionesEnCurso).get())
            s.sesionId: SesionEnCurso(criticas: s.criticas, ultimaCategoria: s.ultimaCategoria),
        };

        for (final registro in lote.where((r) => r.id > hasta)) {
          final evento = conversor.convertir(registro, sesiones);
          if (evento == null) continue;
          await base
              .into(base.outbox)
              .insert(
                OutboxCompanion.insert(
                  idEvento: evento.id,
                  tipo: evento.tipo,
                  sobre: jsonEncode(evento.sobre),
                  creadoEn: DateTime.now(),
                ),
              );
        }

        await base.delete(base.sesionesEnCurso).go();
        await base.batch(
          (b) => b.insertAll(base.sesionesEnCurso, [
            for (final MapEntry(key: id, value: s) in sesiones.entries)
              SesionesEnCursoCompanion.insert(
                sesionId: id,
                criticas: Value(s.criticas),
                ultimaCategoria: Value(s.ultimaCategoria),
              ),
          ]),
        );
        await base.escribirAjuste(claveBufferHasta, '${max(hasta, lote.last.id)}');
      });
      await captura.confirmar(lote.last.id);
    }
  }

  /// Para la pantalla de estado: cuándo llegó algo al servidor por última vez.
  Future<DateTime?> ultimoEnvio() async {
    final texto = await base.leerAjuste(claveUltimoEnvio);
    return texto == null ? null : DateTime.parse(texto).toLocal();
  }

  /// Eventos armados que todavía no llegaron al servidor.
  Future<int> enOutbox() => base.outbox.count().getSingle();

  /// El del servidor más las críticas que el participante marcó solo aquí.
  /// Marcar no es retroactivo: vale para lo que se convierta desde entonces.
  Future<Catalogo?> _catalogo() async {
    final catalogo = await _catalogoDelServidor();
    final locales = await base.leerAjuste(claveCriticasLocales);
    if (catalogo == null || locales == null) return catalogo;
    return catalogo.conCriticas({...(jsonDecode(locales) as List<Object?>).cast<String>()});
  }

  /// El catálogo del servidor; si no hay red, el último que se descargó.
  Future<Catalogo?> _catalogoDelServidor() async {
    try {
      final catalogo = await descargarCatalogo();
      await base.escribirAjuste(claveCatalogo, catalogo.aJson());
      return catalogo;
    } catch (_) {
      final guardado = await base.leerAjuste(claveCatalogo);
      return guardado == null ? null : Catalogo.desdeJson(guardado);
    }
  }

  /// Aleatoria, una por instalación, y nunca sale del celular (PLAN §7.2).
  Future<String> _sal() async {
    final guardada = await base.leerAjuste(claveSal);
    if (guardada != null) return guardada;
    final aleatorio = Random.secure();
    final sal = base64UrlEncode([for (var i = 0; i < 32; i++) aleatorio.nextInt(256)]);
    await base.escribirAjuste(claveSal, sal);
    return sal;
  }
}
