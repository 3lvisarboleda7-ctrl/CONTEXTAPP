import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/errores.dart';
import '../../dominio/modelos/launcher.dart';
import '../../servicios/launcher.dart';
import '../../servicios/pin_launcher.dart';
import '../../servicios/proteccion.dart';
import '../comun/tema.dart';
import 'pin_dialogos.dart';
import 'reloj_launcher.dart';

/// La pantalla de inicio del launcher v2 (solo en dev, PLAN §10). Muestra las
/// apps por nombre y antes de abrir una pregunta a la política: con nivel medio
/// pide el PIN; con nivel alto las críticas no se muestran hasta ingresarlo.
///
/// Quien tenga el celular en la mano no debe poder saber cuáles son las críticas
/// ni si la protección está en pausa o en observación: no hay secciones ni avisos
/// a la vista, y el estado y los controles están en Ajustes, detrás del PIN. A
/// Ajustes se entra manteniendo presionado el fondo, como en las pantallas de
/// inicio de siempre: no hay un botón a la vista.
class LauncherPantalla extends StatefulWidget {
  const LauncherPantalla({
    super.key,
    required this.launcher,
    required this.pin,
    this.elegirInicio,
    this.abrirApp,
    this.reloj = DateTime.now,
  });

  final Launcher launcher;
  final PinLauncher pin;

  /// Abre Ajustes → App de inicio. Nulo en las pruebas.
  final Future<void> Function()? elegirInicio;

  /// Abre ContextApp. Nulo en las pruebas que no lo usan.
  final Future<bool> Function()? abrirApp;

  /// El de la hora y la fecha de arriba.
  final DateTime Function() reloj;

  @override
  State<LauncherPantalla> createState() => _LauncherPantallaState();
}

typedef _Datos = ({List<AppDelLauncher> apps, Set<String> ocultas, List<String> favoritos});

class _LauncherPantallaState extends State<LauncherPantalla> with WidgetsBindingObserver {
  late Future<_Datos> _datos = _cargar();
  Timer? _espera;
  bool _cargaLenta = false;
  final _buscador = TextEditingController();
  String _filtro = '';

  /// Todas las apps a la vista. Al volver al inicio se cierra, como en cualquier celular.
  bool _cajon = false;

  /// Tras el PIN se ven y se abren las críticas, hasta salir del launcher.
  bool _desbloqueado = false;

  /// Cuántas veces se volvió al launcher. Lo que se empezó antes de salir no
  /// sigue al volver, aunque estuviera esperando a la base: Ajustes no se abre,
  /// el nivel no se fuerza y una app no se abre sola.
  int _vuelta = 0;

  /// Solo una apertura a la vez por visita al inicio, incluido el diálogo de PIN.
  int? _vueltaDeApertura;

  /// Falso si se salió del launcher (o se cerró) desde [vuelta].
  bool _sigue(int vuelta) => mounted && vuelta == _vuelta;

  /// La comprobación del primer PIN y sus cuadros se atienden de uno en uno.
  bool _creandoPin = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    WidgetsBinding.instance.addPostFrameCallback((_) => _exigirPin());
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _buscador.dispose();
    _espera?.cancel();
    super.dispose();
  }

  /// El error lo muestra la lista; `ignore` es porque puede llegar antes del cuadro
  /// en que la lista lo escucha, y sería una excepción suelta.
  Future<_Datos> _cargar() {
    _espera?.cancel();
    _cargaLenta = false;
    // Una carga corta no muestra nada: ni el círculo ni la lista anterior, que
    // delataría las críticas que esta vez se ocultan.
    final espera = Timer(const Duration(milliseconds: 300), () {
      if (mounted) setState(() => _cargaLenta = true);
    });
    _espera = espera;
    return _leer().whenComplete(espera.cancel)..ignore();
  }

  Future<_Datos> _leer() async {
    final apps = await widget.launcher.apps();
    return (
      apps: apps,
      ocultas: await widget.launcher.ocultas(apps),
      favoritos: await widget.launcher.favoritos(),
    );
  }

  /// Sin PIN no hay protección posible: se crea antes de usar el launcher, y
  /// no a mitad de una apertura, donde lo crearía quien tenga el celular.
  Future<void> _exigirPin() async {
    if (_creandoPin) return;
    _creandoPin = true;
    try {
      while (mounted) {
        final tienePin = await _leerPin();
        if (!mounted || tienePin == true) return;
        if (tienePin == false) {
          await crearPin(context, pin: widget.pin, cancelable: false);
          return;
        }
        if (!await _reintentarLecturaPin()) return;
      }
    } finally {
      _creandoPin = false;
    }
  }

  /// Si falla la base, no sabemos si hay un PIN y no debemos ofrecer reemplazarlo.
  Future<bool?> _leerPin() async {
    try {
      return await widget.pin.tienePin();
    } catch (e) {
      debugPrint('No se pudo comprobar el PIN (${e.runtimeType})');
      return null;
    }
  }

  Future<bool> _reintentarLecturaPin() async =>
      await showDialog<bool>(
        context: context,
        barrierDismissible: false,
        builder: (context) => PopScope(
          canPop: false,
          child: AlertDialog(
            scrollable: true,
            title: const Text('No se pudo comprobar el PIN'),
            actions: [
              FilledButton(
                key: const Key('pin_reintentar_lectura'),
                onPressed: () {
                  if (ModalRoute.of(context)?.isCurrent == true) {
                    Navigator.of(context).pop(true);
                  }
                },
                child: const Text('Reintentar'),
              ),
            ],
          ),
        ),
      ) ??
      false;

  /// Al volver al inicio: pudo instalar o quitar apps, o marcar críticas, y el
  /// desbloqueo termina. Se cierra todo lo que quedó abierto: Ajustes ya no pide
  /// el PIN para sus opciones, y un cuadro de PIN pudo quedar con el PIN escrito.
  /// Cada cuadro cerrado así devuelve nulo o falso: no se aplica nada.
  @override
  void didChangeAppLifecycleState(AppLifecycleState estado) {
    if (estado != AppLifecycleState.resumed) return;
    _vuelta++;
    Navigator.of(context).popUntil((ruta) => ruta.isFirst);
    // Si se cerró el de crear el primer PIN, se vuelve a pedir.
    WidgetsBinding.instance.addPostFrameCallback((_) => _exigirPin());
    _buscador.clear();
    setState(() {
      _filtro = '';
      _cajon = false;
      _desbloqueado = false;
      _datos = _cargar();
    });
  }

  Future<void> _abrir(AppDelLauncher app) async {
    final vuelta = _vuelta;
    if (_vueltaDeApertura == vuelta) return;
    _vueltaDeApertura = vuelta;
    try {
      if (_desbloqueado && app.critica) {
        await widget.launcher.abrirConPin(app);
        return;
      }
      final apertura = await widget.launcher.abrir(app);
      // Un toque de antes de salir no pide el PIN al volver.
      if (apertura.nivel == NivelProteccion.normal || !_sigue(vuelta)) return;
      if (!await _pedir('Abrir ${app.nombre}', falla: apertura.falla) || !_sigue(vuelta)) return;
      // Solo si se envió la evaluación: sin ella no hay nada que responder.
      if (apertura.eventoRiesgoId != null) {
        final fuiYo = await _preguntarFuiYo();
        // Se salió del launcher con la pregunta abierta: no se abre sola al volver.
        if (!_sigue(vuelta)) return;
        if (fuiYo != null) await widget.launcher.confirmar(apertura, fuiYo: fuiYo);
        // Ni si se salió mientras se guardaba la respuesta.
        if (!_sigue(vuelta)) return;
      }
      await widget.launcher.abrirConPin(app);
    } finally {
      // Una apertura anterior puede terminar mientras la de esta vuelta sigue en curso.
      if (_vueltaDeApertura == vuelta) _vueltaDeApertura = null;
    }
  }

  /// «Fui yo» (PLAN §10): si se repite mucho, el modelo se equivoca con el
  /// dueño y se recalibran los umbrales. Nulo si cierra sin responder.
  Future<bool?> _preguntarFuiYo() => showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      title: const Text('¿Fuiste tú?'),
      content: const Text(
        'Te pedimos el PIN porque este uso no se parecía al habitual. Tu respuesta ayuda a '
        'que se equivoque menos contigo.',
      ),
      // Con el tema, el botón principal ocupa todo el ancho: la otra opción va centrada arriba.
      actionsOverflowAlignment: OverflowBarAlignment.center,
      actions: [
        TextButton(
          key: const Key('no_fui_yo'),
          onPressed: () => Navigator.of(context).pop(false),
          child: const Text('No fui yo'),
        ),
        FilledButton(
          key: const Key('fui_yo'),
          onPressed: () => Navigator.of(context).pop(true),
          child: const Text('Sí, fui yo'),
        ),
      ],
    ),
  );

  /// Lo que lee quien tenga el celular: no dice si el nivel está forzado, ni
  /// nada más que el motivo.
  Future<bool> _pedir(String titulo, {bool falla = false, String? explicacion}) => pedirPin(
    context,
    pin: widget.pin,
    titulo: titulo,
    explicacion:
        explicacion ??
        (falla
            ? 'No pudimos comprobar que seas tú. Ingresa tu PIN para continuar.'
            : 'Confirma que eres tú: el lugar o la hora no se parecen a tu uso habitual.'),
  );

  /// Ajustes, detrás del PIN: el estado de la protección y lo que la cambia.
  /// Quien no lo sepa no ve ni si está en pausa ni qué apps protege.
  Future<void> _ajustes() async {
    if (!await _pedir('Ajustes', explicacion: 'Ingresa tu PIN para ver y cambiar la protección.') ||
        !mounted) {
      return;
    }
    final vuelta = _vuelta;
    final estado = await _estadoActual();
    // Se salió del launcher mientras se leía: al volver no se abre.
    if (!mounted || vuelta != _vuelta) return;
    final enPausa = estado?.proteccion.pausa != null;
    final opcion = await showModalBottomSheet<String>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (context) => SafeArea(
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(24, 0, 24, 8),
                child: Text('Ajustes', style: Theme.of(context).textTheme.titleLarge),
              ),
              ListTile(
                contentPadding: _margenAjustes,
                leading: const Icon(Icons.shield_outlined, color: azulContextApp),
                title: Text(
                  estado == null ? 'No se pudo leer el estado de la protección.' : textoEstado(estado),
                  key: const Key('estado_proteccion'),
                ),
              ),
              const Divider(),
              if (!_desbloqueado)
                _opcion(context, 'desbloquear', Icons.visibility_outlined, 'Mostrar las apps ocultas'),
              // Sin estado legible se ofrece todo: también reanudar un préstamo.
              if (estado == null || enPausa)
                _opcion(context, 'reanudar', Icons.play_circle_outline, 'Reanudar protección'),
              if (!enPausa) ...[
                _opcion(
                  context,
                  'prestar',
                  Icons.people_outline,
                  'Voy a prestar el celular',
                  'Hasta la medianoche no calcula ni anota nada',
                ),
                _opcion(
                  context,
                  'pausar',
                  Icons.pause_circle_outline,
                  'Pausar protección',
                  'Hasta la medianoche no pide el PIN',
                ),
              ],
              if (widget.abrirApp != null)
                _opcion(
                  context,
                  'app',
                  Icons.person_outline,
                  'Abrir ContextApp',
                  'Tu participación, la captura y tus apps críticas',
                ),
              _opcion(context, 'cambiar_pin', Icons.password, 'Cambiar el PIN'),
              _opcion(context, 'forzar', Icons.science_outlined, 'Pruebas: forzar nivel'),
              if (widget.elegirInicio != null)
                _opcion(context, 'inicio', Icons.home_outlined, 'Cambiar la pantalla de inicio'),
            ],
          ),
        ),
      ),
    );
    if (opcion == null || !mounted) return;
    switch (opcion) {
      case 'desbloquear':
        setState(() {
          _desbloqueado = true;
          // Lo que se acaba de desbloquear está en el cajón.
          _cajon = true;
        });
      case 'cambiar_pin':
        await crearPin(context, pin: widget.pin);
      case 'forzar':
        await _forzarNivel();
      case 'inicio':
        await _abrirOAvisar(() async {
          await widget.elegirInicio?.call();
          return true;
        });
      case 'app':
        await _abrirOAvisar(() async => await widget.abrirApp?.call() ?? true);
      case 'prestar':
        await _pausar(
          TipoPausa.prestado,
          titulo: 'Voy a prestar el celular',
          explicacion:
              'Hasta la medianoche, ContextApp Dev no calcula, no anota y no captura nada: quien lo '
              'use no firmó el consentimiento.\n\nLa app de recolección es otra: si sigue '
              'capturando, páusala ahí también.',
        );
      case 'pausar':
        await _pausar(
          TipoPausa.pausado,
          titulo: 'Pausar protección',
          explicacion:
              'Hasta la medianoche no te pedirá el PIN ni ocultará apps. Se sigue anotando lo que '
              'habría hecho.',
        );
      case 'reanudar':
        await _cambiarPausa('Reanudar protección', widget.launcher.proteccion.reanudar);
    }
  }

  /// Si Android no pudo abrir la pantalla (lanzó o respondió falso), lo dice: el launcher
  /// sigue en pie y se puede volver a intentar.
  Future<void> _abrirOAvisar(Future<bool> Function() abrir) async {
    var abrio = false;
    try {
      abrio = await abrir();
    } catch (e) {
      debugPrint('No se pudo abrir desde Ajustes (${e.runtimeType})');
    }
    if (abrio || !mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('No se pudo abrir.')));
  }

  /// El tema quita el margen de las filas; en Ajustes van con el del título.
  static const _margenAjustes = EdgeInsets.symmetric(horizontal: 24);

  Widget _opcion(BuildContext context, String valor, IconData icono, String texto, [String? detalle]) =>
      ListTile(
        key: Key('ajuste_$valor'),
        contentPadding: _margenAjustes,
        leading: Icon(icono),
        title: Text(texto),
        subtitle: detalle == null ? null : Text(detalle),
        onTap: () => Navigator.of(context).pop(valor),
      );

  /// Nulo si no se pudo leer: Ajustes se abre igual, para poder reanudar o cambiar el PIN.
  Future<({EstadoProteccion proteccion, bool conModelo, NivelProteccion? forzado})?> _estadoActual() async {
    try {
      return (
        proteccion: await widget.launcher.proteccion.ahora(),
        conModelo: await widget.launcher.tieneModelo(),
        forzado: await widget.launcher.nivelForzado(),
      );
    } catch (e) {
      debugPrint('No se pudo leer el estado de la protección (${e.runtimeType})');
      return null;
    }
  }

  /// Lo que hace la protección ahora, para el dueño (solo en Ajustes).
  static String textoEstado(({EstadoProteccion proteccion, bool conModelo, NivelProteccion? forzado}) e) {
    final estado = switch ((e.proteccion.pausa, e.proteccion.modo)) {
      (TipoPausa.prestado, _) => 'Celular prestado hasta la medianoche: no se calcula ni se anota nada.',
      (TipoPausa.pausado, _) => 'Protección pausada hasta la medianoche.',
      _ when !e.conModelo => 'Todavía sin tu modelo: no pide el PIN.',
      (null, ModoProteccion.sombra) => 'En observación (día ${e.proteccion.dia}): todavía no pide el PIN.',
      _ => 'Protección activa (día ${e.proteccion.dia}).',
    };
    // Prestado no evalúa nada, ni el nivel forzado (`Launcher.abrir`): no se menciona.
    final forzado = switch (e.proteccion.pausa == TipoPausa.prestado ? null : e.forzado) {
      null => '',
      // Manda sobre el modo (también en observación o en pausa): que no se contradiga.
      NivelProteccion.normal => '\nPero manda el nivel forzado para pruebas: abrir.',
      NivelProteccion.pin => '\nPero manda el nivel forzado para pruebas: pedir el PIN.',
      NivelProteccion.oculta => '\nPero manda el nivel forzado para pruebas: ocultar.',
    };
    return '$estado$forzado';
  }

  /// Ya se ingresó el PIN para entrar a Ajustes: aquí solo se confirma.
  Future<void> _pausar(TipoPausa tipo, {required String titulo, required String explicacion}) async {
    final si = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(titulo),
        content: Text(explicacion),
        actionsOverflowAlignment: OverflowBarAlignment.center,
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Cancelar')),
          FilledButton(
            key: const Key('confirmar_pausa'),
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Confirmar'),
          ),
        ],
      ),
    );
    if (si != true || !mounted) return;
    await _cambiarPausa(titulo, () => widget.launcher.proteccion.pausar(tipo));
  }

  /// Solo desde Ajustes, con PIN también para reanudar: quien recibió el celular
  /// prestado no puede volver a encender lo que anota.
  Future<void> _cambiarPausa(String titulo, Future<void> Function() hacer) async {
    try {
      await hacer();
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('No se pudo: «$titulo». Inténtalo otra vez.')));
    }
    if (!mounted) return;
    setState(() {
      _desbloqueado = false;
      _datos = _cargar();
    });
  }

  /// Solo desde Ajustes, detrás del PIN: sin él, forzar «normal» sería saltarse la protección.
  Future<void> _forzarNivel() async {
    final vuelta = _vuelta;
    final actual = await widget.launcher.nivelForzado();
    // Se salió del launcher mientras se leía: al volver no se ofrece.
    if (!mounted || vuelta != _vuelta) return;
    final elegido = await showDialog<(NivelProteccion?,)>(
      context: context,
      builder: (context) => SimpleDialog(
        title: const Text('Pruebas: forzar nivel'),
        children: [
          for (final (nivel, texto) in const [
            (null, 'Lo que diga el modelo'),
            (NivelProteccion.normal, 'Normal: abrir'),
            (NivelProteccion.pin, 'Medio: pedir PIN'),
            (NivelProteccion.oculta, 'Alto: ocultar las críticas'),
          ])
            SimpleDialogOption(
              key: Key('forzar_${nivel?.name ?? 'modelo'}'),
              onPressed: () => Navigator.of(context).pop((nivel,)),
              child: Row(
                children: [
                  Icon(nivel == actual ? Icons.radio_button_checked : Icons.radio_button_unchecked),
                  const SizedBox(width: 12),
                  Expanded(child: Text(texto)),
                ],
              ),
            ),
        ],
      ),
    );
    if (elegido == null) return;
    await widget.launcher.forzarNivel(elegido.$1);
    if (!mounted) return;
    setState(() {
      _desbloqueado = false;
      _datos = _cargar();
    });
  }

  @override
  Widget build(BuildContext context) {
    // Una pantalla de inicio no se cierra con Atrás: solo cierra el cajón.
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (_, _) {
        if (_cajon) _cerrarCajon();
      },
      child: AnnotatedRegion(
        value: barrasLauncher,
        child: Scaffold(
          // Detrás está el fondo del usuario; el velo lo oscurece para que los
          // nombres se lean sobre cualquiera.
          backgroundColor: veloLauncher,
          body: SafeArea(
            // Con la letra más grande no caben el reloj, el buscador y la lista.
            child: MediaQuery.withClampedTextScaling(
              maxScaleFactor: 1.3,
              // Deslizar hacia arriba desde cualquier parte, también desde los
              // favoritos, donde cae el pulgar. En el cajón no estorba a la lista.
              // Mantener presionado el fondo (no un ícono, que tiene lo suyo) abre
              // Ajustes, con el PIN.
              child: GestureDetector(
                key: const Key('inicio_launcher'),
                behavior: HitTestBehavior.opaque,
                onLongPress: _ajustes,
                onVerticalDragEnd: _cajon
                    ? null
                    : (d) {
                        if ((d.primaryVelocity ?? 0) < -velocidadCajon) _abrirCajon();
                      },
                child: _contenido(escribiendo: MediaQuery.viewInsetsOf(context).bottom > 0),
              ),
            ),
          ),
        ),
      ),
    );
  }

  /// Negro al 55 %: sobre un fondo blanco deja un gris donde el texto blanco
  /// tiene contraste 4,7 a 1.
  static const veloLauncher = Color(0x8C000000);

  /// Inicio limpio (hora, fondo y favoritos) o el cajón con todas las apps, como
  /// las pantallas de inicio de siempre. Con el teclado abierto, el lugar es para
  /// los resultados.
  Widget _contenido({required bool escribiendo}) {
    return Column(
      children: [
        // Con claves: sin ellas, al quitar una fila Flutter tomaría su lugar por el
        // de otra y destruiría el buscador con el foco y el teclado.
        Padding(
          key: const ValueKey('fila_buscador'),
          padding: EdgeInsets.fromLTRB(_cajon ? 0 : 16, 12, 16, 8),
          child: Row(
            children: [
              if (_cajon)
                IconButton(
                  key: const Key('cerrar_cajon'),
                  tooltip: 'Volver al inicio',
                  icon: const Icon(Icons.expand_more, color: Colors.white, shadows: sombraTexto),
                  onPressed: _cerrarCajon,
                ),
              Expanded(
                key: const ValueKey('columna_buscador'),
                child: _cajon
                    ? TextField(
                        key: const Key('buscar_app'),
                        controller: _buscador,
                        textInputAction: TextInputAction.search,
                        decoration: InputDecoration(
                          prefixIcon: const Icon(Icons.search),
                          hintText: 'Buscar una app',
                          filled: true,
                          fillColor: Colors.white,
                          isDense: true,
                          border: OutlineInputBorder(
                            borderRadius: BorderRadius.circular(28),
                            borderSide: BorderSide.none,
                          ),
                          enabledBorder: OutlineInputBorder(
                            borderRadius: BorderRadius.circular(28),
                            borderSide: BorderSide.none,
                          ),
                          focusedBorder: OutlineInputBorder(
                            borderRadius: BorderRadius.circular(28),
                            borderSide: const BorderSide(color: azulContextApp, width: 2),
                          ),
                        ),
                        onChanged: (v) => setState(() => _filtro = v),
                      )
                    : const SizedBox.shrink(),
              ),
            ],
          ),
        ),
        Expanded(key: const ValueKey('fila_lista'), child: _cajon ? _lista() : _inicio(escribiendo: escribiendo)),
        if (!escribiendo) _favoritos(),
      ],
    );
  }

  /// La flecha es para quien no puede deslizar (TalkBack).
  Widget _inicio({required bool escribiendo}) => Padding(
    padding: const EdgeInsets.symmetric(horizontal: 16),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Con el teclado del PIN encima no cabe en un celular chico.
        if (!escribiendo) ...[RelojLauncher(reloj: widget.reloj), const SizedBox(height: 12)],
        Expanded(child: ClipRect(child: _mensajes())),
        Center(
          child: IconButton(
            key: const Key('abrir_cajon'),
            tooltip: 'Todas las apps',
            icon: const Icon(Icons.expand_less, color: Colors.white, shadows: sombraTexto),
            onPressed: _abrirCajon,
          ),
        ),
      ],
    ),
  );

  /// En píxeles por segundo: un gesto claro hacia arriba, no un toque movido.
  static const velocidadCajon = 250.0;

  Widget _mensajes() => FutureBuilder(
    future: _datos,
    builder: (context, s) {
      final datos = s.data;
      return ListView(
        // No compite con el gesto que abre el cajón.
        physics: const NeverScrollableScrollPhysics(),
        padding: EdgeInsets.zero,
        children: [
          if (s.hasError) Text(mensajeDeError(s.error!), style: _sobreFondo(context)),
          if (datos != null && datos.favoritos.isEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Text(
                'Desliza hacia arriba para ver tus apps. Mantén presionada una para dejarla abajo.',
                key: const Key('ayuda_inicio'),
                style: _sobreFondo(context),
              ),
            ),
        ],
      );
    },
  );

  void _abrirCajon() => setState(() => _cajon = true);

  void _cerrarCajon() {
    _buscador.clear();
    setState(() {
      _filtro = '';
      _cajon = false;
    });
  }

  /// Abajo, en el inicio y en el cajón. Una crítica oculta tampoco aparece aquí, y al
  /// tocarla pasa por la misma política que en la lista.
  Widget _favoritos() => FutureBuilder(
    future: _datos,
    builder: (context, s) {
      final datos = s.data;
      if (s.connectionState != ConnectionState.done || datos == null) {
        return const SizedBox.shrink();
      }
      final porPaquete = {for (final a in datos.apps) a.paquete: a};
      final visibles = [
        for (final paquete in datos.favoritos)
          if (porPaquete[paquete] case final app? when _desbloqueado || !datos.ocultas.contains(paquete)) app,
      ];
      if (visibles.isEmpty) return const SizedBox.shrink();
      return Container(
        margin: const EdgeInsets.fromLTRB(8, 4, 8, 8),
        padding: const EdgeInsets.symmetric(vertical: 4),
        // Un panel: sin él, la fila parece una más de la lista. Oscuro, para no
        // quitarle contraste a los nombres.
        decoration: BoxDecoration(
          color: Colors.black.withValues(alpha: 0.25),
          border: Border.all(color: Colors.white.withValues(alpha: 0.3)),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(
          children: [
            for (final app in visibles)
              Expanded(
                child: _Icono(
                  key: Key('favorito_${app.paquete}'),
                  clave: 'fav',
                  app: app,
                  alTocar: () => _abrir(app),
                  alMantener: () => _opciones(app, datos),
                ),
              ),
          ],
        ),
      );
    },
  );

  /// Mantener presionado: agregar o quitar de favoritos.
  Future<void> _opciones(AppDelLauncher app, _Datos datos) async {
    final es = datos.favoritos.contains(app.paquete);
    final si = await showModalBottomSheet<bool>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: ListTile(
          key: const Key('alternar_favorito'),
          leading: Icon(es ? Icons.star : Icons.star_border),
          title: Text(es ? 'Quitar de favoritos' : 'Agregar a favoritos'),
          subtitle: Text(app.nombre),
          onTap: () => Navigator.pop(context, true),
        ),
      ),
    );
    if (si != true) return;
    final cabe = await widget.launcher.alternarFavorito(app.paquete, datos.apps);
    if (!mounted) return;
    if (!cabe) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Ya hay ${Launcher.maximoFavoritos} favoritos. Quita uno primero.'),
        ),
      );
      return;
    }
    final favoritos = await widget.launcher.favoritos();
    if (!mounted) return;
    // Solo cambia la fila: no se vuelve a evaluar ni termina el desbloqueo. Sobre
    // lo último que se cargó: al volver al inicio con la hoja abierta, lo que se
    // veía antes podría mostrar una crítica que ahora está oculta.
    final nuevo = _datos.then((d) => (apps: d.apps, ocultas: d.ocultas, favoritos: favoritos));
    // Si lo último que se cargó falló, ya lo muestra la lista.
    nuevo.ignore();
    setState(() {
      _datos = nuevo;
    });
  }

  Widget _lista() {
    return FutureBuilder(
      future: _datos,
      builder: (context, s) {
        if (s.connectionState != ConnectionState.done) {
          return _cargaLenta
              ? const Center(child: CircularProgressIndicator(color: Colors.white))
              : const SizedBox.shrink();
        }
        if (s.hasError) {
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Text(mensajeDeError(s.error!), style: _sobreFondo(context)),
            ),
          );
        }
        final datos = s.requireData;
        final filtro = _filtro.trim().toLowerCase();
        // Ocultas quiere decir ocultas: tampoco aparecen al buscarlas.
        final visibles = datos.apps
            .where((a) => _desbloqueado || !datos.ocultas.contains(a.paquete))
            .where((a) => filtro.isEmpty || a.nombre.toLowerCase().contains(filtro))
            .toList();
        if (visibles.isEmpty) {
          return Center(
            child: Text('Ninguna app coincide.', textAlign: TextAlign.center, style: _sobreFondo(context)),
          );
        }
        // Una sola cuadrícula por nombre, con las críticas mezcladas: separarlas
        // le diría a quien tenga el celular cuáles protege.
        return CustomScrollView(slivers: [_cuadricula(visibles, datos)]);
      },
    );
  }

  Widget _cuadricula(List<AppDelLauncher> apps, _Datos datos) => SliverPadding(
    padding: const EdgeInsets.fromLTRB(8, 8, 8, 0),
    sliver: SliverGrid.builder(
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 4,
        mainAxisExtent: 96,
      ),
      itemCount: apps.length,
      itemBuilder: (context, i) => _Icono(
        app: apps[i],
        alTocar: () => _abrir(apps[i]),
        alMantener: () => _opciones(apps[i], datos),
      ),
    ),
  );
}

TextStyle? _sobreFondo(BuildContext context) =>
    Theme.of(context).textTheme.bodyMedium?.copyWith(color: Colors.white, shadows: sombraTexto);

class _Icono extends StatelessWidget {
  const _Icono({
    super.key,
    required this.app,
    required this.alTocar,
    required this.alMantener,
    this.clave = 'app',
  });

  final AppDelLauncher app;
  final VoidCallback alTocar;
  final VoidCallback alMantener;

  /// `app` en la lista y `fav` en la fila de favoritos.
  final String clave;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      key: Key('${clave}_${app.paquete}'),
      borderRadius: BorderRadius.circular(12),
      onTap: alTocar,
      onLongPress: alMantener,
      child: Padding(
        padding: const EdgeInsets.all(6),
        child: Column(
          children: [
            SizedBox.square(
              dimension: 48,
              child: app.icono.isEmpty
                  ? const Icon(Icons.apps, size: 40, color: Colors.white)
                  : Image.memory(app.icono, gaplessPlayback: true),
            ),
            const SizedBox(height: 6),
            Text(
              app.nombre,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: Theme.of(
                context,
              ).textTheme.bodySmall?.copyWith(color: Colors.white, shadows: sombraTexto),
            ),
          ],
        ),
      ),
    );
  }
}
