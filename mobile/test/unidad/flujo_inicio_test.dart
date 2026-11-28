import 'dart:async';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:contextapp/core/entorno.dart';
import 'package:contextapp/datos/local/base_local.dart';
import 'package:contextapp/datos/nativo/captura_nativa.dart';
import 'package:contextapp/datos/remoto/participantes.dart';
import 'package:contextapp/datos/remoto/publicador_eventos.dart';
import 'package:contextapp/dominio/modelos/catalogo.dart';
import 'package:contextapp/dominio/modelos/consentimiento.dart';
import 'package:contextapp/servicios/onboarding.dart';
import 'package:contextapp/servicios/privacidad.dart';
import 'package:contextapp/servicios/sincronizador.dart';
import 'package:contextapp/ui/onboarding/flujo_inicio.dart';

import 'falsos.dart';

/// Las pantallas se prueban por separado en `pantallas_onboarding_test.dart`.
/// Aquí se prueba lo que las une: que cada paso lleve al siguiente.
void main() {
  testWidgets('del login a la pantalla de estado', (tester) => _flujo(tester));

  testWidgets('Estado identifica la APK de recolección instalada', (tester) async {
    await _flujo(tester, entorno: Entorno.recoleccion);
  });

  testWidgets('si el servidor no responde, la pantalla de estado no lo espera', (tester) async {
    await _flujo(tester, servidorColgado: true);
  });

  testWidgets('reabierta sin internet entra a Estado y luego se pone al día', (tester) async {
    await _flujo(tester, reabrirSinRed: true);
  });
}

Future<void> _flujo(
  WidgetTester tester, {
  bool servidorColgado = false,
  bool reabrirSinRed = false,
  Entorno entorno = Entorno.dev,
}) async {
  {
    tester.view.physicalSize = const Size(1080, 4000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    final participantes = ParticipantesFalsos()..haySesion = false;
    if (servidorColgado) participantes.estadoColgado = Completer();
    var activa = true;
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel(CapturaNativa.nombreCanal),
      (llamada) async => switch (llamada.method) {
        'tienePermisoUso' => true,
        'infoCelular' => {'modelo': 'motorola edge 50', 'versionAndroid': 36},
        'estado' => {'activa': activa, 'pendientes': 0, 'consultadoHastaMs': 1},
        'estadoSistema' => {
          'permisoUso': true,
          'sinOptimizacionBateria': true,
          'exentaDePausa': true,
        },
        'leerPendientes' => <Object?>[],
        'capturarAhora' => 0,
        _ => null,
      },
    );

    driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
    final base = BaseLocal(NativeDatabase.memory());
    addTearDown(base.close);

    // Cada apertura de la app arma todo de nuevo; la base local es la misma.
    Widget app() => MaterialApp(
      home: FlujoInicio(
        onboarding: Onboarding(
          participantes: participantes,
          captura: CapturaNativa(),
          entorno: entorno,
          base: base,
        ),
        sincronizador: Sincronizador(
          base: base,
          captura: CapturaNativa(),
          publicador: PublicadorEventos(base: base, enviar: (_) async {}),
          descargarCatalogo: () async => const Catalogo(apps: {}),
          entorno: entorno,
          modeloDueno: null,
        ),
        privacidad: Privacidad(participantes: participantes, captura: CapturaNativa(), base: base),
      ),
    );
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();

    // Login
    await tester.enterText(find.byKey(const Key('correo')), 'p01@ejemplo.pe');
    await tester.enterText(find.byKey(const Key('clave')), 'clave');
    await tester.pump();
    await tester.tap(find.text('Ingresar'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);

    // Consentimiento
    expect(find.text('Consentimiento informado'), findsOneWidget);
    await tester.tap(find.byKey(const Key('consentimiento_uso_apps')));
    await tester.tap(find.byKey(const Key('declaracion')));
    await tester.pump();
    await tester.tap(find.text('Aceptar'));
    // La base en memoria responde fuera del reloj falso de las pruebas.
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 200)));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);

    // Sin consentimiento de perfil y con el permiso concedido: directo al estado.
    expect(participantes.vigentes.keys, [TipoConsentimiento.usoApps]);
    expect(find.text('Participante P01'), findsOneWidget);
    expect(appBuildName, isNotNull);
    expect(appBuildNumber, isNotNull);
    final esperado = entorno == Entorno.dev
        ? 'Dev · Versión $appBuildName-dev'
        : 'Recolección · Versión $appBuildName';
    final version = find.text('$esperado · Compilación $appBuildNumber');
    expect(version, findsOneWidget);
    expect(find.text('Todo en verde'), findsOneWidget);
    expect(
      find.byKey(const Key('recoleccion_ultimo_dia')),
      findsNothing,
      reason: 'antes del primer envío no hay fecha',
    );

    if (reabrirSinRed) {
      // Se cierra la app y se vuelve a abrir en el micro, sin señal.
      participantes.sinRed = true;
      await tester.pumpWidget(const SizedBox());
      await tester.pumpWidget(app());
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 200)));
      await tester.pumpAndSettle();
      expect(find.textContaining('Sin conexión'), findsNothing);
      expect(find.text('Todo en verde'), findsOneWidget);
      expect(find.text('Participante …'), findsOneWidget, reason: 'el código lo da el servidor');
      expect(version, findsOneWidget);

      // Vuelve la señal y desliza para actualizar: aparece su código.
      participantes.sinRed = false;
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 200)));
      await tester.pumpAndSettle();
      expect(find.text('Participante P01'), findsOneWidget);

      // Mientras tanto salió un texto nuevo del consentimiento. Al volver la
      // señal, la app vuelve a preguntar sola y lo muestra.
      participantes.sinRed = false;
      participantes.vigentes[TipoConsentimiento.usoApps] = '2026-01-viejo';
      await tester.pump(FlujoInicio.cadaCuanto + const Duration(seconds: 1));
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 200)));
      await tester.pumpAndSettle();
      expect(find.text('Consentimiento informado'), findsOneWidget);
      return;
    }

    if (servidorColgado) {
      // Lo del celular ya se ve; la fecha aparece cuando el servidor contesta.
      participantes.estadoColgado!.complete(EstadoRecoleccion(ultimoDia: DateTime(2026, 12, 2)));
      await tester.pumpAndSettle();
      expect(find.text('Tu participación termina el 02/12/2026.'), findsOneWidget);
      // Y si nunca contesta, el límite la suelta sin errores.
      participantes.estadoColgado = Completer();
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pump(EstadoRecoleccion.limite + const Duration(seconds: 1));
      await tester.pumpAndSettle();
      expect(find.text('Todo en verde'), findsOneWidget);
      expect(
        find.text('Tu participación termina el 02/12/2026.'),
        findsOneWidget,
        reason: 'se conserva la última',
      );
      return;
    }

    // El servidor ya fijó el día 1: la pantalla muestra el último día.
    participantes.recoleccion = EstadoRecoleccion(ultimoDia: DateTime(2026, 12, 2));
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 200)));
    await tester.pumpAndSettle();
    expect(find.text('Tu participación termina el 02/12/2026.'), findsOneWidget);

    // Pasado ese día, las gracias y nada que resolver.
    // La captura está parada a propósito: no debe pedirle que la reanude.
    participantes.recoleccion = const EstadoRecoleccion(terminada: true);
    activa = false;
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 200)));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('recoleccion_terminada')), findsOneWidget);
    expect(find.text('Participación terminada'), findsOneWidget);
    expect(find.text('Reanudar'), findsNothing);
    expect(find.textContaining('revisar'), findsNothing);
  }
}
