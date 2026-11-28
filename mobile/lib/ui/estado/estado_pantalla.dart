import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show appBuildName, appBuildNumber;

import '../../core/entorno.dart';
import '../../datos/nativo/captura_nativa.dart';
import '../../datos/nativo/permisos_nativos.dart';
import '../../datos/remoto/participantes.dart';
import '../../dominio/modelos/chequeos.dart';
import '../../dominio/modelos/consentimiento.dart';
import '../../dominio/modelos/simulacro.dart';
import '../../servicios/privacidad.dart';
import '../../servicios/sincronizador.dart';
import '../comun/guia_visual.dart';
import '../comun/tema.dart';
import '../privacidad/privacidad_pantalla.dart';
import '../simulacro/seccion_simulacro.dart';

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

  /// El código P01…: lo da el servidor. Se pide de nuevo hasta conseguirlo.
  final Future<String> Function() codigo;
  final CapturaNativa captura;
  final Sincronizador sincronizador;
  final Privacidad privacidad;
  final Future<void> Function() alCerrarSesion;
  final VoidCallback alRetirarse;

  @override
  State<EstadoPantalla> createState() => _EstadoPantallaState();
}

typedef _Lectura = ({bool capturaActiva, List<Chequeo> chequeos, PeriodoSimulacro? simulacro});

class _EstadoPantallaState extends State<EstadoPantalla> with WidgetsBindingObserver {
  late Future<_Lectura> _lectura = _leer();

  /// Lo que se le pregunta al servidor, aparte de lo del celular. Nulo: todavía
  /// no se sabe (sin red). Se conserva lo último conocido si una consulta falla.
  String? _codigo;
  bool? _aceptaSimulacros;

  /// El último día lo sabe el servidor: se pide aparte para no frenar lo que
  /// se lee del celular. Se conserva el último conocido mientras llega otro.
  EstadoRecoleccion? _recoleccion;
  bool _sinConexion = false;
  bool _enviando = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    // Al abrir la app se envía lo pendiente sin esperar al worker.
    _sincronizar();
    _leerDelServidor();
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
      simulacro: await widget.sincronizador.simulacros?.enCurso(),
    );
  }

  /// Se llama al abrir y tras cada envío o recarga: si se entró sin red (#106),
  /// así aparecen el código y los simulacros en cuanto vuelve la señal.
  Future<void> _leerDelServidor() async {
    await Future.wait([_leerRecoleccion(), _leerCodigo(), _leerAceptaSimulacros()]);
  }

  Future<void> _leerRecoleccion() async {
    final recoleccion = await widget.privacidad.estadoRecoleccion();
    if (!mounted || recoleccion == null) return;
    setState(() => _recoleccion = recoleccion);
  }

  /// No cambia: basta con conseguirlo una vez.
  Future<void> _leerCodigo() async {
    if (_codigo != null) return;
    try {
      final codigo = await widget.codigo().timeout(EstadoRecoleccion.limite);
      if (mounted) setState(() => _codigo = codigo);
    } catch (_) {
      // Sin red: se queda «…» hasta la próxima recarga.
    }
  }

  /// El consentimiento de simulacros es por tipo de dato: sin él, el modo no
  /// aparece. Sin red no se puede saber, y tampoco se podría abrir uno.
  Future<void> _leerAceptaSimulacros() async {
    if (widget.sincronizador.simulacros == null) return;
    try {
      final vigentes = await widget.privacidad.consentimientos().timeout(EstadoRecoleccion.limite);
      if (!mounted) return;
      setState(() => _aceptaSimulacros = vigentes.containsKey(TipoConsentimiento.simulacros));
    } catch (_) {
      // Se conserva lo último conocido.
    }
  }

  void _refrescar() {
    setState(() {
      _lectura = _leer();
    });
    _leerDelServidor();
  }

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
    _leerDelServidor();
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
      case AccionChequeo.autoencendido:
        await widget.captura.abrirAjustes(AjusteSistema.autoencendido);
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
    if (!mounted) return;
    // Pudo haber quitado o dado el consentimiento de simulacros allí.
    _refrescar();
  }

  @override
  Widget build(BuildContext context) {
    final esDev = widget.entorno == Entorno.dev;
    // Android añade este sufijo al versionName del flavor dev.
    final version = esDev ? '$appBuildName-dev' : appBuildName;
    return FutureBuilder(
      future: _lectura,
      builder: (context, s) {
        final lectura = s.data;
        return Scaffold(
          appBar: AppBar(
            backgroundColor: azulContextApp,
            foregroundColor: Colors.white,
            systemOverlayStyle: barrasSobreAzul,
            titleTextStyle: Theme.of(context).appBarTheme.titleTextStyle
                ?.copyWith(color: Colors.white),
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
              children: [
                _Panel(
                  codigo: _codigo,
                  chequeos: lectura?.chequeos,
                  terminada: _recoleccion?.terminada == true,
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(24, 12, 24, 24),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        '${esDev ? 'Dev' : 'Recolección'} · '
                        'Versión $version · Compilación $appBuildNumber',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                      const SizedBox(height: 12),
                      if (_enviando) const LinearProgressIndicator(),
                      if (_recoleccion case final r?) ...[
                        _AvisoRecoleccion(r),
                        const SizedBox(height: 12),
                      ],
                      // Quien ya terminó no tiene nada que resolver: «reanudar» solo lo confundiría.
                      if (lectura != null && _recoleccion?.terminada != true)
                        for (final (i, c) in _primeroLoPendiente(lectura.chequeos).indexed) ...[
                          if (i > 0) const Divider(),
                          _FilaChequeo(
                            chequeo: c,
                            alResolver: c.accion == null ? null : () => _resolver(c.accion!),
                          ),
                        ],
                      if (lectura != null &&
                          widget.sincronizador.simulacros != null &&
                          (lectura.simulacro != null || _aceptaSimulacros == true))
                        Padding(
                          padding: const EdgeInsets.only(top: 20),
                          child: SeccionSimulacro(
                            simulacros: widget.sincronizador.simulacros!,
                            enCurso: lectura.simulacro,
                            alCambiar: _refrescar,
                          ),
                        ),
                      const SizedBox(height: 12),
                      const NotaAlPie(
                        'Desliza hacia abajo para actualizar. El escudo de arriba sirve para '
                        'pausar, ver tus datos o retirarte.',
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
              ],
            ),
          ),
        );
      },
    );
  }
}

/// Hasta cuándo participa, según el servidor. Antes del primer envío no hay fecha.
class _AvisoRecoleccion extends StatelessWidget {
  const _AvisoRecoleccion(this.estado);

  final EstadoRecoleccion estado;

  @override
  Widget build(BuildContext context) {
    final dia = estado.ultimoDia;
    if (estado.terminada) {
      return const Text(
        'Tu participación terminó. La app ya no recoge datos y puedes desinstalarla. ¡Gracias!',
        key: Key('recoleccion_terminada'),
      );
    }
    if (dia == null) return const SizedBox.shrink();
    return Text(
      'Tu participación termina el ${_dosCifras(dia.day)}/${_dosCifras(dia.month)}/${dia.year}.',
      key: const Key('recoleccion_ultimo_dia'),
    );
  }

  static String _dosCifras(int n) => n.toString().padLeft(2, '0');
}

/// Lo que hay que resolver arriba: un participante con prisa ve primero lo rojo.
List<Chequeo> _primeroLoPendiente(List<Chequeo> chequeos) => [
  ...chequeos.where((c) => c.nivel == Nivel.problema),
  ...chequeos.where((c) => c.nivel == Nivel.aviso),
  ...chequeos.where((c) => c.nivel == Nivel.ok),
];

/// La cara de la app: sobre el azul de la guía impresa, el estado en grande y
/// una luz que dice si la captura sigue. Se entiende sin leer el resto.
class _Panel extends StatelessWidget {
  const _Panel({required this.codigo, required this.chequeos, required this.terminada});

  /// Nulo mientras no se sabe.
  final String? codigo;

  /// Nulo mientras se lee el estado.
  final List<Chequeo>? chequeos;

  /// Pasó su último día: la captura está parada a propósito y no hay nada que revisar.
  final bool terminada;

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    final chequeos = this.chequeos;
    return Container(
      decoration: const BoxDecoration(
        color: azulContextApp,
        borderRadius: BorderRadius.vertical(bottom: Radius.circular(28)),
      ),
      padding: const EdgeInsets.fromLTRB(24, 4, 24, 32),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Participante ${codigo ?? '…'}',
            style: estilos.bodyMedium?.copyWith(color: Colors.white.withValues(alpha: 0.6)),
          ),
          const SizedBox(height: 24),
          if (terminada)
            Text(
              'Participación terminada',
              style: estilos.headlineLarge?.copyWith(color: Colors.white),
            )
          else if (chequeos == null)
            const LinearProgressIndicator(color: Colors.white, backgroundColor: Colors.white24)
          else
            _Resumen(chequeos: chequeos),
        ],
      ),
    );
  }
}

class _Resumen extends StatelessWidget {
  const _Resumen({required this.chequeos});

  final List<Chequeo> chequeos;

  @override
  Widget build(BuildContext context) {
    final problemas = chequeos.where((c) => c.nivel == Nivel.problema).length;
    final avisos = chequeos.where((c) => c.nivel == Nivel.aviso).length;
    final (color, luz, texto, ayuda) = switch ((problemas, avisos)) {
      (0, 0) => (
        verdeSobreAzul,
        'Capturando',
        'Todo en verde',
        'La app trabaja sola en segundo plano. No necesitas abrirla: usa tu celular como siempre.',
      ),
      (0, _) => (
        ambarSobreAzul,
        'Capturando, con avisos',
        'Funciona, con ${avisos == 1 ? 'un aviso' : '$avisos avisos'}',
        'Se están recogiendo datos. Cuando puedas, revisa lo marcado abajo.',
      ),
      _ => (
        rojoSobreAzul,
        'Necesita tu atención',
        problemas == 1 ? 'Hay algo que revisar' : 'Hay $problemas cosas que revisar',
        'Cada punto en rojo tiene abajo un enlace que te lleva directo al ajuste.',
      ),
    };
    final estilos = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _Luz(color: color, texto: luz),
        const SizedBox(height: 16),
        Text(texto, style: estilos.headlineLarge?.copyWith(color: Colors.white)),
        const SizedBox(height: 10),
        Text(
          ayuda,
          style: estilos.bodyLarge?.copyWith(color: Colors.white.withValues(alpha: 0.75)),
        ),
      ],
    );
  }
}

/// Una luz de estado con su texto, como el piloto de un aparato encendido.
class _Luz extends StatelessWidget {
  const _Luz({required this.color, required this.texto});

  final Color color;
  final String texto;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(10, 6, 14, 6),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(100),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 10,
            height: 10,
            decoration: BoxDecoration(
              color: color,
              shape: BoxShape.circle,
              boxShadow: [BoxShadow(color: color.withValues(alpha: 0.6), blurRadius: 8)],
            ),
          ),
          const SizedBox(width: 10),
          Text(
            texto,
            style: Theme.of(context).textTheme.labelLarge
                ?.copyWith(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w500),
          ),
        ],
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
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 14),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.only(top: 1),
            child: Icon(icono, color: color, size: 20),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(chequeo.titulo, style: estilos.titleSmall?.copyWith(fontSize: 15)),
                if (chequeo.detalle != null) ...[
                  const SizedBox(height: 2),
                  Text(
                    chequeo.detalle!,
                    style: estilos.bodyMedium?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
                if (accion != null && alResolver != null)
                  TextButton(
                    onPressed: alResolver,
                    style: TextButton.styleFrom(
                      padding: EdgeInsets.zero,
                      minimumSize: const Size(48, 40),
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                      alignment: Alignment.centerLeft,
                      textStyle: estilos.labelLarge?.copyWith(fontWeight: FontWeight.w600),
                    ),
                    child: Text(_textoAccion(accion)),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  String _textoAccion(AccionChequeo accion) => switch (accion) {
    AccionChequeo.permisoUso ||
    AccionChequeo.bateria ||
    AccionChequeo.pausa ||
    AccionChequeo.autoencendido => 'Ajustes',
    AccionChequeo.ubicacion || AccionChequeo.actividad => 'Permitir',
    AccionChequeo.reanudar => 'Reanudar',
    AccionChequeo.enviar => 'Enviar',
  };
}
