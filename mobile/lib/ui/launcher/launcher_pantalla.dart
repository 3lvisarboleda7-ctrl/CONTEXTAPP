import 'package:flutter/material.dart';

import '../../core/errores.dart';
import '../../dominio/modelos/launcher.dart';
import '../../servicios/launcher.dart';
import '../../servicios/pin_launcher.dart';
import '../../servicios/proteccion.dart';
import 'pin_dialogos.dart';

/// La pantalla de inicio del launcher v2 (solo en dev, PLAN §10). Muestra las
/// apps, con las críticas aparte, y antes de abrir una pregunta a la política:
/// con nivel medio pide el PIN del launcher; con nivel alto las críticas no se
/// muestran hasta ingresarlo.
class LauncherPantalla extends StatefulWidget {
  const LauncherPantalla({super.key, required this.launcher, required this.pin, this.elegirInicio});

  final Launcher launcher;
  final PinLauncher pin;

  /// Abre Ajustes → App de inicio. Nulo en las pruebas.
  final Future<void> Function()? elegirInicio;

  @override
  State<LauncherPantalla> createState() => _LauncherPantallaState();
}

typedef _Datos = ({List<AppDelLauncher> apps, Set<String> ocultas, EstadoProteccion estado, bool conModelo});

class _LauncherPantallaState extends State<LauncherPantalla> with WidgetsBindingObserver {
  late Future<_Datos> _datos = _cargar();
  final _buscador = TextEditingController();
  String _filtro = '';

  /// Lo que ofrece el menú; el aviso de la lista lo dice.
  bool _enPausa = false;

  /// Tras el PIN se ven y se abren las críticas, hasta salir del launcher.
  bool _desbloqueado = false;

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
    super.dispose();
  }

  Future<_Datos> _cargar() async {
    final apps = await widget.launcher.apps();
    final estado = await widget.launcher.proteccion.ahora();
    _enPausa = estado.pausa != null;
    return (
      apps: apps,
      ocultas: await widget.launcher.ocultas(apps),
      estado: estado,
      conModelo: await widget.launcher.tieneModelo(),
    );
  }

  /// Sin PIN no hay protección posible: se crea antes de usar el launcher, y
  /// no a mitad de una apertura, donde lo crearía quien tenga el celular.
  Future<void> _exigirPin() async {
    if (await widget.pin.tienePin() || !mounted) return;
    await crearPin(context, pin: widget.pin, cancelable: false);
  }

  /// Al volver al inicio: pudo instalar o quitar apps, o marcar críticas, y el
  /// desbloqueo termina.
  @override
  void didChangeAppLifecycleState(AppLifecycleState estado) {
    if (estado != AppLifecycleState.resumed) return;
    _buscador.clear();
    setState(() {
      _filtro = '';
      _desbloqueado = false;
      _datos = _cargar();
    });
  }

  Future<void> _abrir(AppDelLauncher app) async {
    if (_desbloqueado && app.critica) {
      await widget.launcher.abrirConPin(app);
      return;
    }
    final apertura = await widget.launcher.abrir(app);
    if (apertura.nivel == NivelProteccion.normal || !mounted) return;
    if (!await _pedir('Abrir ${app.nombre}', falla: apertura.falla)) return;
    // Solo si se envió la evaluación: sin ella no hay nada que responder.
    if (apertura.eventoRiesgoId != null && mounted) {
      final fuiYo = await _preguntarFuiYo();
      if (fuiYo != null) await widget.launcher.confirmar(apertura, fuiYo: fuiYo);
    }
    await widget.launcher.abrirConPin(app);
  }

  /// «Fui yo» (PLAN §10): si se repite mucho, el modelo se equivoca con el
  /// dueño y se recalibran los umbrales. Nulo si cierra sin responder.
  Future<bool?> _preguntarFuiYo() => showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      title: const Text('¿Fuiste tú?'),
      content: const Text(
        'El launcher pidió el PIN porque este uso no se parecía al habitual. '
        'Si eras tú, el modelo aprende que se equivocó.',
      ),
      actions: [
        TextButton(
          key: const Key('no_fui_yo'),
          onPressed: () => Navigator.of(context).pop(false),
          child: const Text('No fui yo'),
        ),
        FilledButton(
          key: const Key('fui_yo'),
          onPressed: () => Navigator.of(context).pop(true),
          child: const Text('Fui yo'),
        ),
      ],
    ),
  );

  Future<bool> _pedir(String titulo, {bool falla = false, String? explicacion}) async {
    final forzado = await widget.launcher.nivelForzado() != null;
    if (!mounted) return false;
    return pedirPin(
      context,
      pin: widget.pin,
      titulo: titulo,
      explicacion:
          explicacion ??
          '${falla ? 'No se pudo comprobar si este uso es del dueño. ' : 'Este uso no se parece al habitual del dueño: el lugar o la hora son poco comunes. '}'
          'Ingresa el PIN del launcher para continuar.'
          '${forzado ? '\n\nNivel forzado para pruebas.' : ''}',
    );
  }

  Future<void> _menu(String opcion) async {
    switch (opcion) {
      case 'desbloquear':
        if (await _pedir('Mostrar las apps protegidas')) setState(() => _desbloqueado = true);
      case 'cambiar_pin':
        if (await _pedir('Cambiar el PIN') && mounted) await crearPin(context, pin: widget.pin);
      case 'forzar':
        await _forzarNivel();
      case 'inicio':
        await widget.elegirInicio?.call();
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
        await _cambiarPausa(
          'Reanudar protección',
          'Vuelve a proteger desde ahora.',
          widget.launcher.proteccion.reanudar,
        );
    }
  }

  Future<void> _pausar(TipoPausa tipo, {required String titulo, required String explicacion}) =>
      _cambiarPausa(titulo, explicacion, () => widget.launcher.proteccion.pausar(tipo));

  /// Con PIN también para reanudar: quien recibió el celular prestado no puede
  /// volver a encender lo que anota.
  Future<void> _cambiarPausa(String titulo, String explicacion, Future<void> Function() hacer) async {
    if (!await _pedir(titulo, explicacion: '$explicacion\n\nIngresa el PIN del launcher.')) return;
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

  /// Qué está haciendo la protección, si no es lo normal. Sin modelo del dueño
  /// solo se avisa la pausa.
  static String? _aviso(_Datos d) => switch ((d.estado.pausa, d.estado.modo)) {
    (TipoPausa.prestado, _) => 'Celular prestado hasta la medianoche: no se calcula ni se anota nada.',
    (TipoPausa.pausado, _) => 'Protección pausada hasta la medianoche.',
    (null, ModoProteccion.sombra) when d.conModelo =>
      'En observación (día ${d.estado.dia}): todavía no pide el PIN.',
    _ => null,
  };

  /// Pide el PIN: sin él, forzar «normal» sería saltarse la protección.
  Future<void> _forzarNivel() async {
    if (!await _pedir('Forzar el nivel') || !mounted) return;
    final actual = await widget.launcher.nivelForzado();
    if (!mounted) return;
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
    setState(() {
      _desbloqueado = false;
      _datos = _cargar();
    });
  }

  @override
  Widget build(BuildContext context) {
    // Una pantalla de inicio no se cierra con Atrás.
    return PopScope(
      canPop: false,
      child: Scaffold(
        body: SafeArea(
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 4, 8),
                child: Row(
                  children: [
                    Expanded(
                      child: TextField(
                        key: const Key('buscar_app'),
                        controller: _buscador,
                        decoration: const InputDecoration(
                          prefixIcon: Icon(Icons.search),
                          hintText: 'Buscar una app',
                        ),
                        onChanged: (v) => setState(() => _filtro = v),
                      ),
                    ),
                    PopupMenuButton<String>(
                      key: const Key('menu_launcher'),
                      icon: const Icon(Icons.more_vert),
                      onSelected: _menu,
                      itemBuilder: (_) => [
                        if (!_desbloqueado)
                          const PopupMenuItem(value: 'desbloquear', child: Text('Desbloquear con PIN')),
                        if (_enPausa)
                          const PopupMenuItem(value: 'reanudar', child: Text('Reanudar protección'))
                        else ...const [
                          PopupMenuItem(value: 'prestar', child: Text('Voy a prestar el celular')),
                          PopupMenuItem(value: 'pausar', child: Text('Pausar protección')),
                        ],
                        const PopupMenuItem(value: 'cambiar_pin', child: Text('Cambiar el PIN')),
                        const PopupMenuItem(value: 'forzar', child: Text('Pruebas: forzar nivel')),
                        if (widget.elegirInicio != null)
                          const PopupMenuItem(value: 'inicio', child: Text('Cambiar la pantalla de inicio')),
                      ],
                    ),
                  ],
                ),
              ),
              Expanded(child: _lista()),
            ],
          ),
        ),
      ),
    );
  }

  Widget _lista() {
    return FutureBuilder(
      future: _datos,
      builder: (context, s) {
        if (s.hasError) {
          return Center(
            child: Padding(padding: const EdgeInsets.all(24), child: Text(mensajeDeError(s.error!))),
          );
        }
        final datos = s.data;
        if (datos == null) return const Center(child: CircularProgressIndicator());
        final filtro = _filtro.trim().toLowerCase();
        // Ocultas quiere decir ocultas: tampoco aparecen al buscarlas.
        final visibles = datos.apps
            .where((a) => _desbloqueado || !datos.ocultas.contains(a.paquete))
            .where((a) => filtro.isEmpty || a.nombre.toLowerCase().contains(filtro))
            .toList();
        if (visibles.isEmpty) {
          return const Center(child: Text('Ninguna app coincide.', textAlign: TextAlign.center));
        }
        final criticas = visibles.where((a) => a.critica).toList();
        final resto = visibles.where((a) => !a.critica).toList();
        final aviso = _aviso(datos);
        return CustomScrollView(
          slivers: [
            if (aviso != null)
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 0),
                sliver: SliverToBoxAdapter(
                  child: Text(aviso, key: const Key('aviso_proteccion'), style: Theme.of(context).textTheme.bodyMedium),
                ),
              ),
            if (criticas.isNotEmpty) ...[
              _titulo(_desbloqueado ? 'Apps críticas (desbloqueadas)' : 'Apps críticas'),
              _cuadricula(criticas),
            ],
            if (resto.isNotEmpty) ...[
              _titulo(criticas.isEmpty ? 'Apps' : 'Otras apps'),
              _cuadricula(resto),
            ],
          ],
        );
      },
    );
  }

  Widget _titulo(String texto) => SliverPadding(
    padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
    sliver: SliverToBoxAdapter(child: Text(texto, style: Theme.of(context).textTheme.titleMedium)),
  );

  Widget _cuadricula(List<AppDelLauncher> apps) => SliverPadding(
    padding: const EdgeInsets.symmetric(horizontal: 8),
    sliver: SliverGrid.builder(
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 4,
        mainAxisExtent: 96,
      ),
      itemCount: apps.length,
      itemBuilder: (context, i) => _Icono(app: apps[i], alTocar: () => _abrir(apps[i])),
    ),
  );
}

class _Icono extends StatelessWidget {
  const _Icono({required this.app, required this.alTocar});

  final AppDelLauncher app;
  final VoidCallback alTocar;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      key: Key('app_${app.paquete}'),
      borderRadius: BorderRadius.circular(12),
      onTap: alTocar,
      child: Padding(
        padding: const EdgeInsets.all(6),
        child: Column(
          children: [
            SizedBox.square(
              dimension: 48,
              child: app.icono.isEmpty
                  ? const Icon(Icons.apps, size: 40)
                  : Image.memory(app.icono, gaplessPlayback: true),
            ),
            const SizedBox(height: 6),
            Text(
              app.nombre,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}
