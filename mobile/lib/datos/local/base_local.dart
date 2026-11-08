import 'package:drift/drift.dart';
import 'package:drift_flutter/drift_flutter.dart';

part 'base_local.g.dart';

/// Eventos ya armados (sobre CloudEvents completo) que esperan ser enviados.
///
/// El `id` del evento se fija al crearlo: si el envío se corta y se repite,
/// Supabase reconoce el mismo `id` y no lo duplica (`fn_publicar_evento`).
class Outbox extends Table {
  /// Orden de envío: siempre del más antiguo al más nuevo.
  IntColumn get seq => integer().autoIncrement()();
  TextColumn get idEvento => text().unique()();
  TextColumn get tipo => text()();
  TextColumn get sobre => text()();
  DateTimeColumn get creadoEn => dateTime()();
  IntColumn get intentos => integer().withDefault(const Constant(0))();
}

/// Lo que la conversión necesita recordar de una sesión entre un lote y otro.
class SesionesEnCurso extends Table {
  TextColumn get sesionId => text()();
  IntColumn get criticas => integer().withDefault(const Constant(0))();
  TextColumn get ultimaCategoria => text().nullable()();

  @override
  Set<Column> get primaryKey => {sesionId};
}

/// Valores sueltos: la sal del hash, hasta dónde se leyó el buffer nativo,
/// el último envío. Clave → texto.
class Ajustes extends Table {
  TextColumn get clave => text()();
  TextColumn get valor => text()();

  @override
  Set<Column> get primaryKey => {clave};
}

@DriftDatabase(tables: [Outbox, SesionesEnCurso, Ajustes])
class BaseLocal extends _$BaseLocal {
  BaseLocal([QueryExecutor? ejecutor]) : super(ejecutor ?? _abrir());

  @override
  int get schemaVersion => 1;

  /// La app y la sincronización en segundo plano corren en motores de Flutter
  /// distintos dentro del mismo proceso: `shareAcrossIsolates` hace que usen
  /// una sola conexión en vez de pelearse por el archivo.
  static QueryExecutor _abrir() => driftDatabase(
    name: 'contextapp',
    native: const DriftNativeOptions(shareAcrossIsolates: true),
  );

  Future<String?> leerAjuste(String clave) async =>
      (await (select(ajustes)..where((a) => a.clave.equals(clave))).getSingleOrNull())?.valor;

  Future<void> escribirAjuste(String clave, String valor) =>
      into(ajustes).insertOnConflictUpdate(AjustesCompanion.insert(clave: clave, valor: valor));

  Future<void> borrarAjuste(String clave) =>
      (delete(ajustes)..where((a) => a.clave.equals(clave))).go();

  /// Lo que falta enviar, sin tocar los ajustes: la sesión y el catálogo siguen.
  Future<void> vaciarPendientes() => transaction(() async {
    await delete(outbox).go();
    await delete(sesionesEnCurso).go();
  });

  /// Retirarse del estudio: no queda nada pendiente en el celular.
  Future<void> vaciar() => transaction(() async {
    await delete(outbox).go();
    await delete(sesionesEnCurso).go();
    await delete(ajustes).go();
  });
}
