// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'base_local.dart';

// ignore_for_file: type=lint
class $OutboxTable extends Outbox with TableInfo<$OutboxTable, OutboxData> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $OutboxTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _seqMeta = const VerificationMeta('seq');
  @override
  late final GeneratedColumn<int> seq = GeneratedColumn<int>(
    'seq',
    aliasedName,
    false,
    hasAutoIncrement: true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways('PRIMARY KEY AUTOINCREMENT'),
  );
  static const VerificationMeta _idEventoMeta = const VerificationMeta('idEvento');
  @override
  late final GeneratedColumn<String> idEvento = GeneratedColumn<String>(
    'id_evento',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways('UNIQUE'),
  );
  static const VerificationMeta _tipoMeta = const VerificationMeta('tipo');
  @override
  late final GeneratedColumn<String> tipo = GeneratedColumn<String>(
    'tipo',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _sobreMeta = const VerificationMeta('sobre');
  @override
  late final GeneratedColumn<String> sobre = GeneratedColumn<String>(
    'sobre',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _creadoEnMeta = const VerificationMeta('creadoEn');
  @override
  late final GeneratedColumn<DateTime> creadoEn = GeneratedColumn<DateTime>(
    'creado_en',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _intentosMeta = const VerificationMeta('intentos');
  @override
  late final GeneratedColumn<int> intentos = GeneratedColumn<int>(
    'intentos',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
    defaultValue: const Constant(0),
  );
  @override
  List<GeneratedColumn> get $columns => [seq, idEvento, tipo, sobre, creadoEn, intentos];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'outbox';
  @override
  VerificationContext validateIntegrity(
    Insertable<OutboxData> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('seq')) {
      context.handle(_seqMeta, seq.isAcceptableOrUnknown(data['seq']!, _seqMeta));
    }
    if (data.containsKey('id_evento')) {
      context.handle(
        _idEventoMeta,
        idEvento.isAcceptableOrUnknown(data['id_evento']!, _idEventoMeta),
      );
    } else if (isInserting) {
      context.missing(_idEventoMeta);
    }
    if (data.containsKey('tipo')) {
      context.handle(_tipoMeta, tipo.isAcceptableOrUnknown(data['tipo']!, _tipoMeta));
    } else if (isInserting) {
      context.missing(_tipoMeta);
    }
    if (data.containsKey('sobre')) {
      context.handle(_sobreMeta, sobre.isAcceptableOrUnknown(data['sobre']!, _sobreMeta));
    } else if (isInserting) {
      context.missing(_sobreMeta);
    }
    if (data.containsKey('creado_en')) {
      context.handle(
        _creadoEnMeta,
        creadoEn.isAcceptableOrUnknown(data['creado_en']!, _creadoEnMeta),
      );
    } else if (isInserting) {
      context.missing(_creadoEnMeta);
    }
    if (data.containsKey('intentos')) {
      context.handle(
        _intentosMeta,
        intentos.isAcceptableOrUnknown(data['intentos']!, _intentosMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {seq};
  @override
  OutboxData map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return OutboxData(
      seq: attachedDatabase.typeMapping.read(DriftSqlType.int, data['${effectivePrefix}seq'])!,
      idEvento: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id_evento'],
      )!,
      tipo: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}tipo'])!,
      sobre: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}sobre'],
      )!,
      creadoEn: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}creado_en'],
      )!,
      intentos: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}intentos'],
      )!,
    );
  }

  @override
  $OutboxTable createAlias(String alias) {
    return $OutboxTable(attachedDatabase, alias);
  }
}

class OutboxData extends DataClass implements Insertable<OutboxData> {
  /// Orden de envío: siempre del más antiguo al más nuevo.
  final int seq;
  final String idEvento;
  final String tipo;
  final String sobre;
  final DateTime creadoEn;
  final int intentos;
  const OutboxData({
    required this.seq,
    required this.idEvento,
    required this.tipo,
    required this.sobre,
    required this.creadoEn,
    required this.intentos,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['seq'] = Variable<int>(seq);
    map['id_evento'] = Variable<String>(idEvento);
    map['tipo'] = Variable<String>(tipo);
    map['sobre'] = Variable<String>(sobre);
    map['creado_en'] = Variable<DateTime>(creadoEn);
    map['intentos'] = Variable<int>(intentos);
    return map;
  }

  OutboxCompanion toCompanion(bool nullToAbsent) {
    return OutboxCompanion(
      seq: Value(seq),
      idEvento: Value(idEvento),
      tipo: Value(tipo),
      sobre: Value(sobre),
      creadoEn: Value(creadoEn),
      intentos: Value(intentos),
    );
  }

  factory OutboxData.fromJson(Map<String, dynamic> json, {ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return OutboxData(
      seq: serializer.fromJson<int>(json['seq']),
      idEvento: serializer.fromJson<String>(json['idEvento']),
      tipo: serializer.fromJson<String>(json['tipo']),
      sobre: serializer.fromJson<String>(json['sobre']),
      creadoEn: serializer.fromJson<DateTime>(json['creadoEn']),
      intentos: serializer.fromJson<int>(json['intentos']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'seq': serializer.toJson<int>(seq),
      'idEvento': serializer.toJson<String>(idEvento),
      'tipo': serializer.toJson<String>(tipo),
      'sobre': serializer.toJson<String>(sobre),
      'creadoEn': serializer.toJson<DateTime>(creadoEn),
      'intentos': serializer.toJson<int>(intentos),
    };
  }

  OutboxData copyWith({
    int? seq,
    String? idEvento,
    String? tipo,
    String? sobre,
    DateTime? creadoEn,
    int? intentos,
  }) => OutboxData(
    seq: seq ?? this.seq,
    idEvento: idEvento ?? this.idEvento,
    tipo: tipo ?? this.tipo,
    sobre: sobre ?? this.sobre,
    creadoEn: creadoEn ?? this.creadoEn,
    intentos: intentos ?? this.intentos,
  );
  OutboxData copyWithCompanion(OutboxCompanion data) {
    return OutboxData(
      seq: data.seq.present ? data.seq.value : this.seq,
      idEvento: data.idEvento.present ? data.idEvento.value : this.idEvento,
      tipo: data.tipo.present ? data.tipo.value : this.tipo,
      sobre: data.sobre.present ? data.sobre.value : this.sobre,
      creadoEn: data.creadoEn.present ? data.creadoEn.value : this.creadoEn,
      intentos: data.intentos.present ? data.intentos.value : this.intentos,
    );
  }

  @override
  String toString() {
    return (StringBuffer('OutboxData(')
          ..write('seq: $seq, ')
          ..write('idEvento: $idEvento, ')
          ..write('tipo: $tipo, ')
          ..write('sobre: $sobre, ')
          ..write('creadoEn: $creadoEn, ')
          ..write('intentos: $intentos')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(seq, idEvento, tipo, sobre, creadoEn, intentos);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is OutboxData &&
          other.seq == this.seq &&
          other.idEvento == this.idEvento &&
          other.tipo == this.tipo &&
          other.sobre == this.sobre &&
          other.creadoEn == this.creadoEn &&
          other.intentos == this.intentos);
}

class OutboxCompanion extends UpdateCompanion<OutboxData> {
  final Value<int> seq;
  final Value<String> idEvento;
  final Value<String> tipo;
  final Value<String> sobre;
  final Value<DateTime> creadoEn;
  final Value<int> intentos;
  const OutboxCompanion({
    this.seq = const Value.absent(),
    this.idEvento = const Value.absent(),
    this.tipo = const Value.absent(),
    this.sobre = const Value.absent(),
    this.creadoEn = const Value.absent(),
    this.intentos = const Value.absent(),
  });
  OutboxCompanion.insert({
    this.seq = const Value.absent(),
    required String idEvento,
    required String tipo,
    required String sobre,
    required DateTime creadoEn,
    this.intentos = const Value.absent(),
  }) : idEvento = Value(idEvento),
       tipo = Value(tipo),
       sobre = Value(sobre),
       creadoEn = Value(creadoEn);
  static Insertable<OutboxData> custom({
    Expression<int>? seq,
    Expression<String>? idEvento,
    Expression<String>? tipo,
    Expression<String>? sobre,
    Expression<DateTime>? creadoEn,
    Expression<int>? intentos,
  }) {
    return RawValuesInsertable({
      if (seq != null) 'seq': seq,
      if (idEvento != null) 'id_evento': idEvento,
      if (tipo != null) 'tipo': tipo,
      if (sobre != null) 'sobre': sobre,
      if (creadoEn != null) 'creado_en': creadoEn,
      if (intentos != null) 'intentos': intentos,
    });
  }

  OutboxCompanion copyWith({
    Value<int>? seq,
    Value<String>? idEvento,
    Value<String>? tipo,
    Value<String>? sobre,
    Value<DateTime>? creadoEn,
    Value<int>? intentos,
  }) {
    return OutboxCompanion(
      seq: seq ?? this.seq,
      idEvento: idEvento ?? this.idEvento,
      tipo: tipo ?? this.tipo,
      sobre: sobre ?? this.sobre,
      creadoEn: creadoEn ?? this.creadoEn,
      intentos: intentos ?? this.intentos,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (seq.present) {
      map['seq'] = Variable<int>(seq.value);
    }
    if (idEvento.present) {
      map['id_evento'] = Variable<String>(idEvento.value);
    }
    if (tipo.present) {
      map['tipo'] = Variable<String>(tipo.value);
    }
    if (sobre.present) {
      map['sobre'] = Variable<String>(sobre.value);
    }
    if (creadoEn.present) {
      map['creado_en'] = Variable<DateTime>(creadoEn.value);
    }
    if (intentos.present) {
      map['intentos'] = Variable<int>(intentos.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('OutboxCompanion(')
          ..write('seq: $seq, ')
          ..write('idEvento: $idEvento, ')
          ..write('tipo: $tipo, ')
          ..write('sobre: $sobre, ')
          ..write('creadoEn: $creadoEn, ')
          ..write('intentos: $intentos')
          ..write(')'))
        .toString();
  }
}

class $SesionesEnCursoTable extends SesionesEnCurso
    with TableInfo<$SesionesEnCursoTable, SesionesEnCursoData> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $SesionesEnCursoTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _sesionIdMeta = const VerificationMeta('sesionId');
  @override
  late final GeneratedColumn<String> sesionId = GeneratedColumn<String>(
    'sesion_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _criticasMeta = const VerificationMeta('criticas');
  @override
  late final GeneratedColumn<int> criticas = GeneratedColumn<int>(
    'criticas',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
    defaultValue: const Constant(0),
  );
  static const VerificationMeta _ultimaCategoriaMeta = const VerificationMeta('ultimaCategoria');
  @override
  late final GeneratedColumn<String> ultimaCategoria = GeneratedColumn<String>(
    'ultima_categoria',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [sesionId, criticas, ultimaCategoria];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'sesiones_en_curso';
  @override
  VerificationContext validateIntegrity(
    Insertable<SesionesEnCursoData> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('sesion_id')) {
      context.handle(
        _sesionIdMeta,
        sesionId.isAcceptableOrUnknown(data['sesion_id']!, _sesionIdMeta),
      );
    } else if (isInserting) {
      context.missing(_sesionIdMeta);
    }
    if (data.containsKey('criticas')) {
      context.handle(
        _criticasMeta,
        criticas.isAcceptableOrUnknown(data['criticas']!, _criticasMeta),
      );
    }
    if (data.containsKey('ultima_categoria')) {
      context.handle(
        _ultimaCategoriaMeta,
        ultimaCategoria.isAcceptableOrUnknown(data['ultima_categoria']!, _ultimaCategoriaMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {sesionId};
  @override
  SesionesEnCursoData map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return SesionesEnCursoData(
      sesionId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}sesion_id'],
      )!,
      criticas: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}criticas'],
      )!,
      ultimaCategoria: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}ultima_categoria'],
      ),
    );
  }

  @override
  $SesionesEnCursoTable createAlias(String alias) {
    return $SesionesEnCursoTable(attachedDatabase, alias);
  }
}

class SesionesEnCursoData extends DataClass implements Insertable<SesionesEnCursoData> {
  final String sesionId;
  final int criticas;
  final String? ultimaCategoria;
  const SesionesEnCursoData({required this.sesionId, required this.criticas, this.ultimaCategoria});
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['sesion_id'] = Variable<String>(sesionId);
    map['criticas'] = Variable<int>(criticas);
    if (!nullToAbsent || ultimaCategoria != null) {
      map['ultima_categoria'] = Variable<String>(ultimaCategoria);
    }
    return map;
  }

  SesionesEnCursoCompanion toCompanion(bool nullToAbsent) {
    return SesionesEnCursoCompanion(
      sesionId: Value(sesionId),
      criticas: Value(criticas),
      ultimaCategoria: ultimaCategoria == null && nullToAbsent
          ? const Value.absent()
          : Value(ultimaCategoria),
    );
  }

  factory SesionesEnCursoData.fromJson(Map<String, dynamic> json, {ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return SesionesEnCursoData(
      sesionId: serializer.fromJson<String>(json['sesionId']),
      criticas: serializer.fromJson<int>(json['criticas']),
      ultimaCategoria: serializer.fromJson<String?>(json['ultimaCategoria']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'sesionId': serializer.toJson<String>(sesionId),
      'criticas': serializer.toJson<int>(criticas),
      'ultimaCategoria': serializer.toJson<String?>(ultimaCategoria),
    };
  }

  SesionesEnCursoData copyWith({
    String? sesionId,
    int? criticas,
    Value<String?> ultimaCategoria = const Value.absent(),
  }) => SesionesEnCursoData(
    sesionId: sesionId ?? this.sesionId,
    criticas: criticas ?? this.criticas,
    ultimaCategoria: ultimaCategoria.present ? ultimaCategoria.value : this.ultimaCategoria,
  );
  SesionesEnCursoData copyWithCompanion(SesionesEnCursoCompanion data) {
    return SesionesEnCursoData(
      sesionId: data.sesionId.present ? data.sesionId.value : this.sesionId,
      criticas: data.criticas.present ? data.criticas.value : this.criticas,
      ultimaCategoria: data.ultimaCategoria.present
          ? data.ultimaCategoria.value
          : this.ultimaCategoria,
    );
  }

  @override
  String toString() {
    return (StringBuffer('SesionesEnCursoData(')
          ..write('sesionId: $sesionId, ')
          ..write('criticas: $criticas, ')
          ..write('ultimaCategoria: $ultimaCategoria')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(sesionId, criticas, ultimaCategoria);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is SesionesEnCursoData &&
          other.sesionId == this.sesionId &&
          other.criticas == this.criticas &&
          other.ultimaCategoria == this.ultimaCategoria);
}

class SesionesEnCursoCompanion extends UpdateCompanion<SesionesEnCursoData> {
  final Value<String> sesionId;
  final Value<int> criticas;
  final Value<String?> ultimaCategoria;
  final Value<int> rowid;
  const SesionesEnCursoCompanion({
    this.sesionId = const Value.absent(),
    this.criticas = const Value.absent(),
    this.ultimaCategoria = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  SesionesEnCursoCompanion.insert({
    required String sesionId,
    this.criticas = const Value.absent(),
    this.ultimaCategoria = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : sesionId = Value(sesionId);
  static Insertable<SesionesEnCursoData> custom({
    Expression<String>? sesionId,
    Expression<int>? criticas,
    Expression<String>? ultimaCategoria,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (sesionId != null) 'sesion_id': sesionId,
      if (criticas != null) 'criticas': criticas,
      if (ultimaCategoria != null) 'ultima_categoria': ultimaCategoria,
      if (rowid != null) 'rowid': rowid,
    });
  }

  SesionesEnCursoCompanion copyWith({
    Value<String>? sesionId,
    Value<int>? criticas,
    Value<String?>? ultimaCategoria,
    Value<int>? rowid,
  }) {
    return SesionesEnCursoCompanion(
      sesionId: sesionId ?? this.sesionId,
      criticas: criticas ?? this.criticas,
      ultimaCategoria: ultimaCategoria ?? this.ultimaCategoria,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (sesionId.present) {
      map['sesion_id'] = Variable<String>(sesionId.value);
    }
    if (criticas.present) {
      map['criticas'] = Variable<int>(criticas.value);
    }
    if (ultimaCategoria.present) {
      map['ultima_categoria'] = Variable<String>(ultimaCategoria.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('SesionesEnCursoCompanion(')
          ..write('sesionId: $sesionId, ')
          ..write('criticas: $criticas, ')
          ..write('ultimaCategoria: $ultimaCategoria, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $AjustesTable extends Ajustes with TableInfo<$AjustesTable, Ajuste> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $AjustesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _claveMeta = const VerificationMeta('clave');
  @override
  late final GeneratedColumn<String> clave = GeneratedColumn<String>(
    'clave',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _valorMeta = const VerificationMeta('valor');
  @override
  late final GeneratedColumn<String> valor = GeneratedColumn<String>(
    'valor',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [clave, valor];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'ajustes';
  @override
  VerificationContext validateIntegrity(Insertable<Ajuste> instance, {bool isInserting = false}) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('clave')) {
      context.handle(_claveMeta, clave.isAcceptableOrUnknown(data['clave']!, _claveMeta));
    } else if (isInserting) {
      context.missing(_claveMeta);
    }
    if (data.containsKey('valor')) {
      context.handle(_valorMeta, valor.isAcceptableOrUnknown(data['valor']!, _valorMeta));
    } else if (isInserting) {
      context.missing(_valorMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {clave};
  @override
  Ajuste map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return Ajuste(
      clave: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}clave'],
      )!,
      valor: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}valor'],
      )!,
    );
  }

  @override
  $AjustesTable createAlias(String alias) {
    return $AjustesTable(attachedDatabase, alias);
  }
}

class Ajuste extends DataClass implements Insertable<Ajuste> {
  final String clave;
  final String valor;
  const Ajuste({required this.clave, required this.valor});
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['clave'] = Variable<String>(clave);
    map['valor'] = Variable<String>(valor);
    return map;
  }

  AjustesCompanion toCompanion(bool nullToAbsent) {
    return AjustesCompanion(clave: Value(clave), valor: Value(valor));
  }

  factory Ajuste.fromJson(Map<String, dynamic> json, {ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return Ajuste(
      clave: serializer.fromJson<String>(json['clave']),
      valor: serializer.fromJson<String>(json['valor']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'clave': serializer.toJson<String>(clave),
      'valor': serializer.toJson<String>(valor),
    };
  }

  Ajuste copyWith({String? clave, String? valor}) =>
      Ajuste(clave: clave ?? this.clave, valor: valor ?? this.valor);
  Ajuste copyWithCompanion(AjustesCompanion data) {
    return Ajuste(
      clave: data.clave.present ? data.clave.value : this.clave,
      valor: data.valor.present ? data.valor.value : this.valor,
    );
  }

  @override
  String toString() {
    return (StringBuffer('Ajuste(')
          ..write('clave: $clave, ')
          ..write('valor: $valor')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(clave, valor);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is Ajuste && other.clave == this.clave && other.valor == this.valor);
}

class AjustesCompanion extends UpdateCompanion<Ajuste> {
  final Value<String> clave;
  final Value<String> valor;
  final Value<int> rowid;
  const AjustesCompanion({
    this.clave = const Value.absent(),
    this.valor = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  AjustesCompanion.insert({
    required String clave,
    required String valor,
    this.rowid = const Value.absent(),
  }) : clave = Value(clave),
       valor = Value(valor);
  static Insertable<Ajuste> custom({
    Expression<String>? clave,
    Expression<String>? valor,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (clave != null) 'clave': clave,
      if (valor != null) 'valor': valor,
      if (rowid != null) 'rowid': rowid,
    });
  }

  AjustesCompanion copyWith({Value<String>? clave, Value<String>? valor, Value<int>? rowid}) {
    return AjustesCompanion(
      clave: clave ?? this.clave,
      valor: valor ?? this.valor,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (clave.present) {
      map['clave'] = Variable<String>(clave.value);
    }
    if (valor.present) {
      map['valor'] = Variable<String>(valor.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('AjustesCompanion(')
          ..write('clave: $clave, ')
          ..write('valor: $valor, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

abstract class _$BaseLocal extends GeneratedDatabase {
  _$BaseLocal(QueryExecutor e) : super(e);
  $BaseLocalManager get managers => $BaseLocalManager(this);
  late final $OutboxTable outbox = $OutboxTable(this);
  late final $SesionesEnCursoTable sesionesEnCurso = $SesionesEnCursoTable(this);
  late final $AjustesTable ajustes = $AjustesTable(this);
  @override
  Iterable<TableInfo<Table, Object?>> get allTables =>
      allSchemaEntities.whereType<TableInfo<Table, Object?>>();
  @override
  List<DatabaseSchemaEntity> get allSchemaEntities => [outbox, sesionesEnCurso, ajustes];
}

typedef $$OutboxTableCreateCompanionBuilder = OutboxCompanion Function({
  Value<int> seq,
  required String idEvento,
  required String tipo,
  required String sobre,
  required DateTime creadoEn,
  Value<int> intentos,
});
typedef $$OutboxTableUpdateCompanionBuilder = OutboxCompanion Function({
  Value<int> seq,
  Value<String> idEvento,
  Value<String> tipo,
  Value<String> sobre,
  Value<DateTime> creadoEn,
  Value<int> intentos,
});

class $$OutboxTableFilterComposer extends Composer<_$BaseLocal, $OutboxTable> {
  $$OutboxTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<int> get seq =>
      $composableBuilder(column: $table.seq, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get idEvento =>
      $composableBuilder(column: $table.idEvento, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get tipo =>
      $composableBuilder(column: $table.tipo, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get sobre =>
      $composableBuilder(column: $table.sobre, builder: (column) => ColumnFilters(column));

  ColumnFilters<DateTime> get creadoEn =>
      $composableBuilder(column: $table.creadoEn, builder: (column) => ColumnFilters(column));

  ColumnFilters<int> get intentos =>
      $composableBuilder(column: $table.intentos, builder: (column) => ColumnFilters(column));
}

class $$OutboxTableOrderingComposer extends Composer<_$BaseLocal, $OutboxTable> {
  $$OutboxTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<int> get seq =>
      $composableBuilder(column: $table.seq, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get idEvento =>
      $composableBuilder(column: $table.idEvento, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get tipo =>
      $composableBuilder(column: $table.tipo, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get sobre =>
      $composableBuilder(column: $table.sobre, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<DateTime> get creadoEn =>
      $composableBuilder(column: $table.creadoEn, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<int> get intentos =>
      $composableBuilder(column: $table.intentos, builder: (column) => ColumnOrderings(column));
}

class $$OutboxTableAnnotationComposer extends Composer<_$BaseLocal, $OutboxTable> {
  $$OutboxTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<int> get seq =>
      $composableBuilder(column: $table.seq, builder: (column) => column);

  GeneratedColumn<String> get idEvento =>
      $composableBuilder(column: $table.idEvento, builder: (column) => column);

  GeneratedColumn<String> get tipo =>
      $composableBuilder(column: $table.tipo, builder: (column) => column);

  GeneratedColumn<String> get sobre =>
      $composableBuilder(column: $table.sobre, builder: (column) => column);

  GeneratedColumn<DateTime> get creadoEn =>
      $composableBuilder(column: $table.creadoEn, builder: (column) => column);

  GeneratedColumn<int> get intentos =>
      $composableBuilder(column: $table.intentos, builder: (column) => column);
}

class $$OutboxTableTableManager
    extends
        RootTableManager<
          _$BaseLocal,
          $OutboxTable,
          OutboxData,
          $$OutboxTableFilterComposer,
          $$OutboxTableOrderingComposer,
          $$OutboxTableAnnotationComposer,
          $$OutboxTableCreateCompanionBuilder,
          $$OutboxTableUpdateCompanionBuilder,
          (OutboxData, BaseReferences<_$BaseLocal, $OutboxTable, OutboxData>),
          OutboxData,
          PrefetchHooks Function()
        > {
  $$OutboxTableTableManager(_$BaseLocal db, $OutboxTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () => $$OutboxTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () => $$OutboxTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$OutboxTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<int> seq = const Value.absent(),
                Value<String> idEvento = const Value.absent(),
                Value<String> tipo = const Value.absent(),
                Value<String> sobre = const Value.absent(),
                Value<DateTime> creadoEn = const Value.absent(),
                Value<int> intentos = const Value.absent(),
              }) => OutboxCompanion(
                seq: seq,
                idEvento: idEvento,
                tipo: tipo,
                sobre: sobre,
                creadoEn: creadoEn,
                intentos: intentos,
              ),
          createCompanionCallback:
              ({
                Value<int> seq = const Value.absent(),
                required String idEvento,
                required String tipo,
                required String sobre,
                required DateTime creadoEn,
                Value<int> intentos = const Value.absent(),
              }) => OutboxCompanion.insert(
                seq: seq,
                idEvento: idEvento,
                tipo: tipo,
                sobre: sobre,
                creadoEn: creadoEn,
                intentos: intentos,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$OutboxTable, OutboxData>(table),
                  BaseReferences<_$BaseLocal, $OutboxTable, OutboxData>(db, table, e),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$OutboxTableProcessedTableManager =
    ProcessedTableManager<
      _$BaseLocal,
      $OutboxTable,
      OutboxData,
      $$OutboxTableFilterComposer,
      $$OutboxTableOrderingComposer,
      $$OutboxTableAnnotationComposer,
      $$OutboxTableCreateCompanionBuilder,
      $$OutboxTableUpdateCompanionBuilder,
      (OutboxData, BaseReferences<_$BaseLocal, $OutboxTable, OutboxData>),
      OutboxData,
      PrefetchHooks Function()
    >;
typedef $$SesionesEnCursoTableCreateCompanionBuilder = SesionesEnCursoCompanion Function({
  required String sesionId,
  Value<int> criticas,
  Value<String?> ultimaCategoria,
  Value<int> rowid,
});
typedef $$SesionesEnCursoTableUpdateCompanionBuilder = SesionesEnCursoCompanion Function({
  Value<String> sesionId,
  Value<int> criticas,
  Value<String?> ultimaCategoria,
  Value<int> rowid,
});

class $$SesionesEnCursoTableFilterComposer extends Composer<_$BaseLocal, $SesionesEnCursoTable> {
  $$SesionesEnCursoTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get sesionId =>
      $composableBuilder(column: $table.sesionId, builder: (column) => ColumnFilters(column));

  ColumnFilters<int> get criticas =>
      $composableBuilder(column: $table.criticas, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get ultimaCategoria => $composableBuilder(
    column: $table.ultimaCategoria,
    builder: (column) => ColumnFilters(column),
  );
}

class $$SesionesEnCursoTableOrderingComposer extends Composer<_$BaseLocal, $SesionesEnCursoTable> {
  $$SesionesEnCursoTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get sesionId =>
      $composableBuilder(column: $table.sesionId, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<int> get criticas =>
      $composableBuilder(column: $table.criticas, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get ultimaCategoria => $composableBuilder(
    column: $table.ultimaCategoria,
    builder: (column) => ColumnOrderings(column),
  );
}

class $$SesionesEnCursoTableAnnotationComposer
    extends Composer<_$BaseLocal, $SesionesEnCursoTable> {
  $$SesionesEnCursoTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get sesionId =>
      $composableBuilder(column: $table.sesionId, builder: (column) => column);

  GeneratedColumn<int> get criticas =>
      $composableBuilder(column: $table.criticas, builder: (column) => column);

  GeneratedColumn<String> get ultimaCategoria =>
      $composableBuilder(column: $table.ultimaCategoria, builder: (column) => column);
}

class $$SesionesEnCursoTableTableManager
    extends
        RootTableManager<
          _$BaseLocal,
          $SesionesEnCursoTable,
          SesionesEnCursoData,
          $$SesionesEnCursoTableFilterComposer,
          $$SesionesEnCursoTableOrderingComposer,
          $$SesionesEnCursoTableAnnotationComposer,
          $$SesionesEnCursoTableCreateCompanionBuilder,
          $$SesionesEnCursoTableUpdateCompanionBuilder,
          (
            SesionesEnCursoData,
            BaseReferences<_$BaseLocal, $SesionesEnCursoTable, SesionesEnCursoData>,
          ),
          SesionesEnCursoData,
          PrefetchHooks Function()
        > {
  $$SesionesEnCursoTableTableManager(_$BaseLocal db, $SesionesEnCursoTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$SesionesEnCursoTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$SesionesEnCursoTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$SesionesEnCursoTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<String> sesionId = const Value.absent(),
                Value<int> criticas = const Value.absent(),
                Value<String?> ultimaCategoria = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => SesionesEnCursoCompanion(
                sesionId: sesionId,
                criticas: criticas,
                ultimaCategoria: ultimaCategoria,
                rowid: rowid,
              ),
          createCompanionCallback:
              ({
                required String sesionId,
                Value<int> criticas = const Value.absent(),
                Value<String?> ultimaCategoria = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => SesionesEnCursoCompanion.insert(
                sesionId: sesionId,
                criticas: criticas,
                ultimaCategoria: ultimaCategoria,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$SesionesEnCursoTable, SesionesEnCursoData>(table),
                  BaseReferences<_$BaseLocal, $SesionesEnCursoTable, SesionesEnCursoData>(
                    db,
                    table,
                    e,
                  ),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$SesionesEnCursoTableProcessedTableManager =
    ProcessedTableManager<
      _$BaseLocal,
      $SesionesEnCursoTable,
      SesionesEnCursoData,
      $$SesionesEnCursoTableFilterComposer,
      $$SesionesEnCursoTableOrderingComposer,
      $$SesionesEnCursoTableAnnotationComposer,
      $$SesionesEnCursoTableCreateCompanionBuilder,
      $$SesionesEnCursoTableUpdateCompanionBuilder,
      (
        SesionesEnCursoData,
        BaseReferences<_$BaseLocal, $SesionesEnCursoTable, SesionesEnCursoData>,
      ),
      SesionesEnCursoData,
      PrefetchHooks Function()
    >;
typedef $$AjustesTableCreateCompanionBuilder = AjustesCompanion Function({
  required String clave,
  required String valor,
  Value<int> rowid,
});
typedef $$AjustesTableUpdateCompanionBuilder = AjustesCompanion Function({
  Value<String> clave,
  Value<String> valor,
  Value<int> rowid,
});

class $$AjustesTableFilterComposer extends Composer<_$BaseLocal, $AjustesTable> {
  $$AjustesTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get clave =>
      $composableBuilder(column: $table.clave, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get valor =>
      $composableBuilder(column: $table.valor, builder: (column) => ColumnFilters(column));
}

class $$AjustesTableOrderingComposer extends Composer<_$BaseLocal, $AjustesTable> {
  $$AjustesTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get clave =>
      $composableBuilder(column: $table.clave, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get valor =>
      $composableBuilder(column: $table.valor, builder: (column) => ColumnOrderings(column));
}

class $$AjustesTableAnnotationComposer extends Composer<_$BaseLocal, $AjustesTable> {
  $$AjustesTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get clave =>
      $composableBuilder(column: $table.clave, builder: (column) => column);

  GeneratedColumn<String> get valor =>
      $composableBuilder(column: $table.valor, builder: (column) => column);
}

class $$AjustesTableTableManager
    extends
        RootTableManager<
          _$BaseLocal,
          $AjustesTable,
          Ajuste,
          $$AjustesTableFilterComposer,
          $$AjustesTableOrderingComposer,
          $$AjustesTableAnnotationComposer,
          $$AjustesTableCreateCompanionBuilder,
          $$AjustesTableUpdateCompanionBuilder,
          (Ajuste, BaseReferences<_$BaseLocal, $AjustesTable, Ajuste>),
          Ajuste,
          PrefetchHooks Function()
        > {
  $$AjustesTableTableManager(_$BaseLocal db, $AjustesTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () => $$AjustesTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () => $$AjustesTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$AjustesTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback: ({
            Value<String> clave = const Value.absent(),
            Value<String> valor = const Value.absent(),
            Value<int> rowid = const Value.absent(),
          }) => AjustesCompanion(clave: clave, valor: valor, rowid: rowid),
          createCompanionCallback: ({
            required String clave,
            required String valor,
            Value<int> rowid = const Value.absent(),
          }) => AjustesCompanion.insert(clave: clave, valor: valor, rowid: rowid),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$AjustesTable, Ajuste>(table),
                  BaseReferences<_$BaseLocal, $AjustesTable, Ajuste>(db, table, e),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$AjustesTableProcessedTableManager =
    ProcessedTableManager<
      _$BaseLocal,
      $AjustesTable,
      Ajuste,
      $$AjustesTableFilterComposer,
      $$AjustesTableOrderingComposer,
      $$AjustesTableAnnotationComposer,
      $$AjustesTableCreateCompanionBuilder,
      $$AjustesTableUpdateCompanionBuilder,
      (Ajuste, BaseReferences<_$BaseLocal, $AjustesTable, Ajuste>),
      Ajuste,
      PrefetchHooks Function()
    >;

class $BaseLocalManager {
  final _$BaseLocal _db;
  $BaseLocalManager(this._db);
  $$OutboxTableTableManager get outbox => $$OutboxTableTableManager(_db, _db.outbox);
  $$SesionesEnCursoTableTableManager get sesionesEnCurso =>
      $$SesionesEnCursoTableTableManager(_db, _db.sesionesEnCurso);
  $$AjustesTableTableManager get ajustes => $$AjustesTableTableManager(_db, _db.ajustes);
}
