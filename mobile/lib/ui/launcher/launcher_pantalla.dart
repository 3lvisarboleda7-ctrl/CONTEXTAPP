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
/// apps, con las críticas aparte, y antes de abrir una pregunta a la política:
/// con nivel medio pide el PIN del launcher; con nivel alto las críticas no se
/// muestran hasta ingresarlo.
class LauncherPantalla extends StatefulWidget {
  const LauncherPantalla({
    super.key,
    required this.launcher,
    required this.pin,
    this.elegirInicio,
    this.reloj = DateTime.now,
  });

  final Launcher launcher;
  final PinLauncher pin;

  /// Abre Ajustes → App de inicio. Nulo en las pruebas.
  final Future<void> Function()? elegirInicio;

  /// El de la hora y la fecha de arriba.
  final DateTime Function() reloj;

  @override
  State<LauncherPantalla> createState() => _LauncherPantallaState();
}

typedef _Datos = ({
  List<AppDelLauncher> apps,
  Set<String> ocultas,
  EstadoProteccion estado,
  bool conModelo,
  List<String> favoritos,
});

class _LauncherPantallaState extends State<LauncherPantalla> with WidgetsBindingObserver {
  late Future<_Datos> _datos = _cargar();
  final _buscador = TextEditingController();
  String _filtro = '';

  /// Todas las apps a la vista. Al volver al inicio se cierra, como en cualquier celular.
  bool _cajon = false;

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

  /// El error lo muestra la lista; `ignore` es porque puede llegar antes del cuadro
  /// en que la lista lo escucha, y sería una excepción suelta.
  Future<_Datos> _cargar() => _leer()..ignore();

  Future<_Datos> _leer() async {
    final apps = await widget.launcher.apps();
    final estado = await widget.launcher.proteccion.ahora();
    _enPausa = estado.pausa != null;
    return (
      apps: apps,
      ocultas: await widget.launcher.ocultas(apps),
      estado: estado,
      conModelo: await widget.launcher.tieneModelo(),
      favoritos: await widget.launcher.favoritos(),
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
      _cajon = false;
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
        if (await _pedir('Mostrar las apps protegidas')) {
          setState(() {
            _desbloqueado = true;
            // Lo que se acaba de desbloquear está en el cajón.
            _cajon = true;
          });
        }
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
    // Una pantalla de inicio no se cierra con Atrás: solo cierra el cajón.
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (_, _) {
        if (_cajon) _cerrarCajon();
      },
      child: AnnotatedRegion(
        value: barrasSobreAzul,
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
              child: GestureDetector(
                key: const Key('inicio_launcher'),
                behavior: HitTestBehavior.opaque,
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
          padding: EdgeInsets.fromLTRB(_cajon ? 0 : 16, 12, 4, 8),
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
                        decoration: const InputDecoration(
                          prefixIcon: Icon(Icons.search),
                          hintText: 'Buscar una app',
                          filled: true,
                          fillColor: Colors.white,
                        ),
                        onChanged: (v) => setState(() => _filtro = v),
                      )
                    : const SizedBox.shrink(),
              ),
              PopupMenuButton<String>(
                key: const Key('menu_launcher'),
                icon: const Icon(Icons.more_vert, color: Colors.white, shadows: sombraTexto),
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
      final aviso = datos == null ? null : _aviso(datos);
      return ListView(
        // No compite con el gesto que abre el cajón.
        physics: const NeverScrollableScrollPhysics(),
        padding: EdgeInsets.zero,
        children: [
          if (s.hasError) Text(mensajeDeError(s.error!), style: _sobreFondo(context)),
          if (aviso != null)
            Text(aviso, key: const Key('aviso_proteccion'), style: _sobreFondo(context)),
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
      if (datos == null) return const SizedBox.shrink();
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
    final nuevo = _datos.then(
      (d) => (
        apps: d.apps,
        ocultas: d.ocultas,
        estado: d.estado,
        conModelo: d.conModelo,
        favoritos: favoritos,
      ),
    );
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
        if (s.hasError) {
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Text(mensajeDeError(s.error!), style: _sobreFondo(context)),
            ),
          );
        }
        final datos = s.data;
        if (datos == null) return const Center(child: CircularProgressIndicator(color: Colors.white));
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
        final criticas = visibles.where((a) => a.critica).toList();
        final resto = visibles.where((a) => !a.critica).toList();
        final aviso = _aviso(datos);
        return CustomScrollView(
          slivers: [
            if (aviso != null)
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 0),
                sliver: SliverToBoxAdapter(
                  child: Text(aviso, key: const Key('aviso_proteccion'), style: _sobreFondo(context)),
                ),
              ),
            if (criticas.isNotEmpty) ...[
              _titulo(_desbloqueado ? 'Apps críticas (desbloqueadas)' : 'Apps críticas'),
              _cuadricula(criticas, datos),
            ],
            if (resto.isNotEmpty) ...[
              _titulo(criticas.isEmpty ? 'Apps' : 'Otras apps'),
              _cuadricula(resto, datos),
            ],
          ],
        );
      },
    );
  }

  Widget _titulo(String texto) => SliverPadding(
    padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
    sliver: SliverToBoxAdapter(
      child: Text(
        texto,
        style: Theme.of(
          context,
        ).textTheme.titleMedium?.copyWith(color: Colors.white, shadows: sombraTexto),
      ),
    ),
  );

  Widget _cuadricula(List<AppDelLauncher> apps, _Datos datos) => SliverPadding(
    padding: const EdgeInsets.symmetric(horizontal: 8),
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
