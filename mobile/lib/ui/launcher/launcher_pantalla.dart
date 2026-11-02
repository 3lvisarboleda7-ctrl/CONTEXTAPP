import 'package:flutter/material.dart';

import '../../core/errores.dart';
import '../../dominio/modelos/launcher.dart';
import '../../servicios/launcher.dart';

/// La pantalla de inicio del launcher v2 (solo en dev). Esqueleto: muestra
/// las apps, con las críticas aparte, y abre la que se toque si la política lo
/// permite. El PIN y el ocultamiento llegan después (PLAN §10).
class LauncherPantalla extends StatefulWidget {
  const LauncherPantalla({super.key, required this.launcher, this.elegirInicio});

  final Launcher launcher;

  /// Abre Ajustes → App de inicio. Nulo en las pruebas.
  final Future<void> Function()? elegirInicio;

  @override
  State<LauncherPantalla> createState() => _LauncherPantallaState();
}

class _LauncherPantallaState extends State<LauncherPantalla> with WidgetsBindingObserver {
  late Future<List<AppDelLauncher>> _apps = widget.launcher.apps();
  final _buscador = TextEditingController();
  String _filtro = '';

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _buscador.dispose();
    super.dispose();
  }

  /// Al volver al inicio: pudo instalar o quitar apps, o marcar críticas.
  @override
  void didChangeAppLifecycleState(AppLifecycleState estado) {
    if (estado != AppLifecycleState.resumed) return;
    _buscador.clear();
    setState(() {
      _filtro = '';
      _apps = widget.launcher.apps();
    });
  }

  Future<void> _abrir(AppDelLauncher app) async {
    final nivel = await widget.launcher.abrir(app);
    if (nivel != NivelProteccion.normal && mounted) {
      // Con el esqueleto no pasa: la política siempre responde «normal».
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('${app.nombre} está protegida.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final elegirInicio = widget.elegirInicio;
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
                    if (elegirInicio != null)
                      IconButton(
                        tooltip: 'Cambiar la pantalla de inicio',
                        icon: const Icon(Icons.settings_outlined),
                        onPressed: elegirInicio,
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
      future: _apps,
      builder: (context, s) {
        if (s.hasError) {
          return Center(
            child: Padding(padding: const EdgeInsets.all(24), child: Text(mensajeDeError(s.error!))),
          );
        }
        final apps = s.data;
        if (apps == null) return const Center(child: CircularProgressIndicator());
        final filtro = _filtro.trim().toLowerCase();
        final visibles = filtro.isEmpty
            ? apps
            : apps.where((a) => a.nombre.toLowerCase().contains(filtro)).toList();
        if (visibles.isEmpty) {
          return const Center(child: Text('Ninguna app coincide.', textAlign: TextAlign.center));
        }
        final criticas = visibles.where((a) => a.critica).toList();
        final resto = visibles.where((a) => !a.critica).toList();
        return CustomScrollView(
          slivers: [
            if (criticas.isNotEmpty) ...[
              _titulo('Apps críticas'),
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
