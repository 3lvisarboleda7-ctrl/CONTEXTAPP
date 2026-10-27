import 'package:flutter/material.dart';

import '../../core/entorno.dart';
import '../../datos/nativo/captura_nativa.dart';
import '../../datos/nativo/permisos_nativos.dart';
import '../../dominio/modelos/chequeos.dart';
import '../../servicios/privacidad.dart';
import '../../servicios/sincronizador.dart';
import '../comun/tema.dart';
import '../privacidad/privacidad_pantalla.dart';

/// "Todo en verde" o qué falta (PLAN §14.1, S7). Es lo que mira el
/// participante cuando el equipo le pregunta si la app funciona.
class EstadoPantalla extends StatefulWidget {
  const EstadoPantalla({
    super.key,
    required this.entorno,
    required this.codigo,
    required this.captura,
    required this.sincronizador,
    required this.privacidad,
    required this.alCerrarSesion,
    required this.alRetirarse,
  });

  final Entorno entorno;
  final Future<String> codigo;
  final CapturaNativa captura;
  final Sincronizador sincronizador;
  final Privacidad privacidad;
  final Future<void> Function() alCerrarSesion;
  final VoidCallback alRetirarse;

  @override
  State<EstadoPantalla> createState() => _EstadoPantallaState();
}

typedef _Lectura = ({bool capturaActiva, List<Chequeo> chequeos});

class _EstadoPantallaState extends State<EstadoPantalla> with WidgetsBindingObserver {
  late Future<_Lectura> _lectura = _leer();
  bool _sinConexion = false;
  bool _enviando = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    // Al abrir la app se envía lo pendiente sin esperar al worker.
    _sincronizar();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  /// Al volver de Ajustes, lo que el participante cambió se ve enseguida.
  @override
  void didChangeAppLifecycleState(AppLifecycleState estado) {
    if (estado == AppLifecycleState.resumed) _refrescar();
  }

  Future<_Lectura> _leer() async {
    final captura = await widget.captura.estado();
    final enOutbox = await widget.sincronizador.enOutbox();
    return (
      capturaActiva: captura.activa,
      chequeos: evaluarEstado(
        sistema: await widget.captura.estadoSistema(),
        capturaActiva: captura.activa,
        pendientes: captura.pendientes + enOutbox,
        ultimoEnvio: await widget.sincronizador.ultimoEnvio(),
        sinConexion: _sinConexion,
        ahora: DateTime.now(),
      ),
    );
  }

  void _refrescar() => setState(() {
    _lectura = _leer();
  });

  Future<void> _sincronizar() async {
    if (_enviando) return;
    setState(() => _enviando = true);
    var sinConexion = false;
    try {
      final r = await widget.sincronizador.sincronizar();
      sinConexion = r.sinConexion;
      if (r.retirado) {
        widget.alRetirarse();
        return;
      }
    } catch (_) {
      sinConexion = true;
    }
    if (!mounted) return;
    setState(() {
      _enviando = false;
      _sinConexion = sinConexion;
      _lectura = _leer();
    });
  }

  Future<void> _resolver(AccionChequeo accion) async {
    switch (accion) {
      case AccionChequeo.permisoUso:
        await widget.captura.abrirAjustes(AjusteSistema.uso);
      case AccionChequeo.ubicacion:
        final permisos = PermisosNativos();
        var r = await permisos.pedir(PermisoSistema.ubicacion);
        if (r == ResultadoPermiso.concedido) {
          r = await permisos.pedir(PermisoSistema.ubicacionSiempre);
        }
        if (r == ResultadoPermiso.bloqueado) await permisos.abrirAjustesApp();
        if (r == ResultadoPermiso.concedido) await widget.captura.muestrearUbicacion();
        _refrescar();
      case AccionChequeo.actividad:
        final permisos = PermisosNativos();
        final r = await permisos.pedir(PermisoSistema.actividad);
        if (r == ResultadoPermiso.bloqueado) await permisos.abrirAjustesApp();
        _refrescar();
      case AccionChequeo.bateria:
        await widget.captura.abrirAjustes(AjusteSistema.bateria);
      case AccionChequeo.pausa:
        await widget.captura.abrirAjustes(AjusteSistema.pausa);
      case AccionChequeo.reanudar:
        await widget.privacidad.reanudar();
        _refrescar();
      case AccionChequeo.enviar:
        await _sincronizar();
    }
  }

  Future<void> _abrirPrivacidad(bool capturaActiva) async {
    await Navigator.push(
      context,
      MaterialPageRoute<void>(
        builder: (_) => PrivacidadPantalla(
          privacidad: widget.privacidad,
          capturaActiva: capturaActiva,
          alRetirarse: () {
            Navigator.pop(context);
            widget.alRetirarse();
          },
        ),
      ),
    );
    if (mounted) _refrescar();
  }

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    return FutureBuilder(
      future: _lectura,
      builder: (context, s) {
        final lectura = s.data;
        return Scaffold(
          appBar: AppBar(
            title: const Text('ContextApp'),
            actions: [
              IconButton(
                key: const Key('abrir_privacidad'),
                tooltip: 'Privacidad',
                icon: const Icon(Icons.shield_outlined),
                onPressed: lectura == null ? null : () => _abrirPrivacidad(lectura.capturaActiva),
              ),
            ],
          ),
          body: RefreshIndicator(
            onRefresh: _sincronizar,
            child: ListView(
              padding: const EdgeInsets.all(20),
              children: [
                FutureBuilder(
                  future: widget.codigo,
                  builder: (context, codigo) => Text(
                    'Participante ${codigo.data ?? '…'}',
                    style: estilos.titleMedium?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                if (lectura == null)
                  const LinearProgressIndicator()
                else ...[
                  _Resumen(chequeos: lectura.chequeos),
                  const SizedBox(height: 16),
                  for (final c in _primeroLoPendiente(lectura.chequeos))
                    Padding(
                      padding: const EdgeInsets.only(bottom: 10),
                      child: _FilaChequeo(
                        chequeo: c,
                        alResolver: c.accion == null ? null : () => _resolver(c.accion!),
                      ),
                    ),
                ],
                if (_enviando) const LinearProgressIndicator(),
                const SizedBox(height: 16),
                Text(
                  'Desliza hacia abajo para actualizar. Toca el escudo para pausar, ver tus '
                  'datos o retirarte.',
                  textAlign: TextAlign.center,
                  style: estilos.bodySmall?.copyWith(
                    color: Theme.of(context).colorScheme.onSurfaceVariant,
                  ),
                ),
                if (widget.entorno == Entorno.dev) ...[
                  const SizedBox(height: 32),
                  OutlinedButton(
                    onPressed: widget.alCerrarSesion,
                    child: const Text('Cerrar sesión (dev)'),
                  ),
                ],
              ],
            ),
          ),
        );
      },
    );
  }
}

/// Lo que hay que resolver arriba: un participante con prisa ve primero lo rojo.
List<Chequeo> _primeroLoPendiente(List<Chequeo> chequeos) => [
  ...chequeos.where((c) => c.nivel == Nivel.problema),
  ...chequeos.where((c) => c.nivel == Nivel.aviso),
  ...chequeos.where((c) => c.nivel == Nivel.ok),
];

class _Resumen extends StatelessWidget {
  const _Resumen({required this.chequeos});

  final List<Chequeo> chequeos;

  @override
  Widget build(BuildContext context) {
    final problemas = chequeos.where((c) => c.nivel == Nivel.problema).length;
    final avisos = chequeos.where((c) => c.nivel == Nivel.aviso).length;
    final (color, icono, texto, ayuda) = switch ((problemas, avisos)) {
      (0, 0) => (
        verdeEstado,
        Icons.check_circle,
        'Todo en verde',
        'La app trabaja sola en segundo plano. No necesitas abrirla: usa tu celular como siempre.',
      ),
      (0, _) => (
        ambarEstado,
        Icons.info,
        'Funciona, con ${avisos == 1 ? 'un aviso' : '$avisos avisos'}',
        'Se están recogiendo datos. Cuando puedas, revisa lo marcado abajo.',
      ),
      _ => (
        rojoEstado,
        Icons.error,
        problemas == 1 ? 'Hay algo que revisar' : 'Hay $problemas cosas que revisar',
        'Toca el botón de cada punto en rojo: te lleva directo al ajuste.',
      ),
    };
    final estilos = Theme.of(context).textTheme;
    return Card(
      color: color.withValues(alpha: 0.10),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(20),
        side: BorderSide(color: color.withValues(alpha: 0.5)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icono, color: color, size: 40),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    texto,
                    style: estilos.titleLarge?.copyWith(fontWeight: FontWeight.w600, color: color),
                  ),
                  const SizedBox(height: 6),
                  Text(ayuda, style: estilos.bodyMedium),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _FilaChequeo extends StatelessWidget {
  const _FilaChequeo({required this.chequeo, required this.alResolver});

  final Chequeo chequeo;
  final Future<void> Function()? alResolver;

  @override
  Widget build(BuildContext context) {
    final (icono, color) = switch (chequeo.nivel) {
      Nivel.ok => (Icons.check_circle, verdeEstado),
      Nivel.aviso => (Icons.warning_amber_rounded, ambarEstado),
      Nivel.problema => (Icons.error, rojoEstado),
    };
    final accion = chequeo.accion;
    final estilos = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(icono, color: color),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        chequeo.titulo,
                        style: estilos.titleSmall?.copyWith(fontWeight: FontWeight.w600),
                      ),
                      if (chequeo.detalle != null) ...[
                        const SizedBox(height: 4),
                        Text(chequeo.detalle!, style: estilos.bodyMedium),
                      ],
                    ],
                  ),
                ),
              ],
            ),
            if (accion != null && alResolver != null) ...[
              const SizedBox(height: 10),
              Align(
                alignment: Alignment.centerRight,
                child: FilledButton.tonal(onPressed: alResolver, child: Text(_textoAccion(accion))),
              ),
            ],
          ],
        ),
      ),
    );
  }

  String _textoAccion(AccionChequeo accion) => switch (accion) {
    AccionChequeo.permisoUso || AccionChequeo.bateria || AccionChequeo.pausa => 'Ajustes',
    AccionChequeo.ubicacion || AccionChequeo.actividad => 'Permitir',
    AccionChequeo.reanudar => 'Reanudar',
    AccionChequeo.enviar => 'Enviar',
  };
}
