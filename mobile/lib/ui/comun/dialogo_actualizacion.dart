import 'dart:async';

import 'package:flutter/material.dart';

import '../../datos/nativo/instalador.dart';
import '../../datos/remoto/actualizaciones.dart';
import '../../servicios/actualizacion_en_app.dart';
import 'tema.dart';

/// Hojas que suben desde abajo, como la de los simulacros: arriba un panel
/// azul noche (el de la pantalla de estado) y abajo, en blanco, la acción al
/// alcance del pulgar. La oferta y la descarga comparten la misma forma, así
/// que al tocar «Actualizar ahora» parece la misma hoja que cambia.
const _forma = RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(28)));

/// «Hay una versión nueva»: se ofrece una vez por cada vez que se abre la app.
/// Devuelve true si la persona eligió «Actualizar ahora».
Future<bool> ofrecerActualizacion(BuildContext context, ActualizacionDisponible disponible) async {
  final elegido = await showModalBottomSheet<bool>(
    context: context,
    backgroundColor: Colors.white,
    isScrollControlled: true,
    useSafeArea: true,
    shape: _forma,
    clipBehavior: Clip.antiAlias,
    builder: (_) => _HojaOferta(key: const Key('dialogo-ofrecer-actualizacion'), disponible: disponible),
  );
  return elegido ?? false;
}

/// Descarga con barra de progreso y, al terminar, abre el instalador de Android.
/// No se cierra tocando afuera ni deslizando: solo con «Cancelar», o sola
/// cuando el instalador toma el control.
Future<void> mostrarDescarga(BuildContext context, ActualizacionEnApp enApp, String apkUrl) {
  return showModalBottomSheet<void>(
    context: context,
    backgroundColor: Colors.white,
    isScrollControlled: true,
    useSafeArea: true,
    isDismissible: false,
    enableDrag: false,
    shape: _forma,
    clipBehavior: Clip.antiAlias,
    builder: (_) => PopScope(
      canPop: false,
      child: DescargaDialogo(enApp: enApp, apkUrl: apkUrl),
    ),
  );
}

/// «15/11 a las 00:25», en la hora del celular.
String fechaCorta(DateTime fecha) {
  String dos(int n) => n.toString().padLeft(2, '0');
  final f = fecha.toLocal();
  return '${dos(f.day)}/${dos(f.month)} a las ${dos(f.hour)}:${dos(f.minute)}';
}

/// «21,6 MB»: en megabytes, con un decimal y coma.
String megas(int bytes) => '${(bytes / 1000000).toStringAsFixed(1).replaceAll('.', ',')} MB';

/// Con letra grande, la hoja se desplaza para mantener las acciones al alcance.
class _HojaDesplazable extends StatelessWidget {
  const _HojaDesplazable({required this.child, this.asa = false});

  final Widget child;
  final bool asa;

  @override
  Widget build(BuildContext context) => SafeArea(
    top: false,
    child: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Fuera de la zona que se desplaza: el gesto del asa cierra la oferta.
        if (asa)
          ColoredBox(
            key: const Key('asa-oferta-actualizacion'),
            color: azulContextApp,
            child: Padding(
              padding: const EdgeInsets.only(top: 12, bottom: 20),
              child: Center(
                child: Container(
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: const Color(0x40FFFFFF),
                    borderRadius: BorderRadius.circular(99),
                  ),
                ),
              ),
            ),
          ),
        Flexible(child: SingleChildScrollView(child: child)),
      ],
    ),
  );
}

class _HojaOferta extends StatelessWidget {
  const _HojaOferta({super.key, required this.disponible});

  final ActualizacionDisponible disponible;

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    final fecha = disponible.publicadaEn;
    return _HojaDesplazable(
      asa: true,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _Panel(
            margenSuperior: 0,
            children: [
              const _Etiqueta('ACTUALIZACIÓN'),
              const SizedBox(height: 12),
              Text(
                'Hay una versión nueva',
                style: estilos.headlineMedium?.copyWith(color: Colors.white),
              ),
              if (fecha != null) ...[
                const SizedBox(height: 8),
                Text(
                  'Publicada el ${fechaCorta(fecha)}',
                  style: estilos.bodyMedium?.copyWith(color: _blancoSuave),
                ),
              ],
            ],
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(24, 24, 24, 16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const _Punto(
                  icono: Icons.download_rounded,
                  titulo: 'Se descarga aquí mismo',
                  texto: 'Al terminar, Android te pide confirmar la instalación.',
                ),
                const _Punto(
                  icono: Icons.lock_outline_rounded,
                  titulo: 'Tus datos y tu sesión se conservan',
                  texto: 'Se instala encima de la versión que tienes.',
                ),
                const _Punto(
                  icono: Icons.wifi_rounded,
                  titulo: 'Mejor con wifi',
                  texto: 'Es una descarga grande.',
                ),
                const SizedBox(height: 8),
                FilledButton(
                  onPressed: () => Navigator.of(context).pop(true),
                  child: const Text('Actualizar ahora'),
                ),
                const SizedBox(height: 4),
                TextButton(
                  onPressed: () => Navigator.of(context).pop(false),
                  child: const Text('Más tarde'),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class DescargaDialogo extends StatefulWidget {
  const DescargaDialogo({super.key = const Key('dialogo-descarga'), required this.enApp, required this.apkUrl});

  final ActualizacionEnApp enApp;
  final String apkUrl;

  @override
  State<DescargaDialogo> createState() => _DescargaDialogoState();
}

class _DescargaDialogoState extends State<DescargaDialogo> {
  StreamSubscription<Avance>? _suscripcion;

  /// Nulo hasta el primer aviso de la descarga.
  Avance? _avance;
  String? _error;
  bool _instalando = false;

  @override
  void initState() {
    super.initState();
    _empezar();
  }

  @override
  void dispose() {
    _suscripcion?.cancel();
    super.dispose();
  }

  void _empezar() {
    setState(() {
      _avance = null;
      _error = null;
      _instalando = false;
    });
    _suscripcion?.cancel();
    _suscripcion = widget.enApp
        .descargar(widget.apkUrl)
        .listen(
          (a) {
            if (mounted) setState(() => _avance = a);
          },
          onError: (Object _) {
            if (mounted) {
              setState(
                () => _error =
                    'No se pudo descargar la versión nueva. Revisa tu conexión y vuelve a intentarlo.',
              );
            }
          },
          onDone: _instalar,
          cancelOnError: true,
        );
  }

  Future<void> _instalar() async {
    if (!mounted || _error != null) return;
    setState(() => _instalando = true);
    ResultadoInstalacion resultado;
    try {
      resultado = await widget.enApp.instalar();
    } catch (_) {
      resultado = ResultadoInstalacion.error;
    }
    if (!mounted) return;
    switch (resultado) {
      case ResultadoInstalacion.abierto:
        // Android muestra su instalador encima; esta hoja ya no hace falta.
        Navigator.of(context).pop();
      case ResultadoInstalacion.sinPermiso:
        setState(
          () => _error =
              'Falta un permiso. En la pantalla que se abrió, activa «Permitir de esta fuente» '
              'y vuelve aquí para tocar Reintentar.',
        );
      case ResultadoInstalacion.error:
        setState(() => _error = 'No se pudo abrir el instalador. Vuelve a intentarlo.');
    }
  }

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    final error = _error;
    final avance = _avance;
    final fraccion = avance?.fraccion;
    final total = avance?.total;

    final String cifra;
    final String detalle;
    final double? valor;
    if (error != null) {
      cifra = 'Se detuvo';
      detalle = 'La versión nueva no se instaló';
      valor = fraccion ?? 0;
    } else if (_instalando) {
      cifra = 'Lista';
      detalle = 'Abriendo el instalador…';
      valor = 1;
    } else if (fraccion != null && total != null) {
      cifra = '${(fraccion * 100).round()} %';
      detalle = '${megas(avance!.recibidos)} de ${megas(total)}';
      valor = fraccion;
    } else if (avance != null && avance.recibidos > 0) {
      cifra = megas(avance.recibidos);
      detalle = 'Descargando la versión nueva';
      valor = null;
    } else {
      cifra = '—';
      detalle = 'Preparando la descarga…';
      valor = null;
    }

    return _HojaDesplazable(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _Panel(
            children: [
              const _Etiqueta('ACTUALIZANDO CONTEXTAPP'),
              const SizedBox(height: 12),
              Row(
                children: [
                  if (_instalando && error == null) ...[
                    const Icon(Icons.check_rounded, color: verdeSobreAzul, size: 34),
                    const SizedBox(width: 8),
                  ],
                  Flexible(
                    child: Text(
                      cifra,
                      style: estilos.headlineLarge?.copyWith(
                        color: Colors.white,
                        fontFeatures: const [FontFeature.tabularFigures()],
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              _Barra(valor: valor, color: error != null ? rojoSobreAzul : Colors.white),
              const SizedBox(height: 12),
              Text(
                detalle,
                style: estilos.bodyMedium?.copyWith(
                  color: _blancoSuave,
                  fontFeatures: const [FontFeature.tabularFigures()],
                ),
              ),
            ],
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(24, 20, 24, 16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: error != null
                  ? [
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Padding(
                            padding: EdgeInsets.only(top: 2),
                            child: Icon(Icons.error_outline_rounded, color: rojoEstado, size: 20),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(error, style: estilos.bodyMedium?.copyWith(color: rojoEstado)),
                          ),
                        ],
                      ),
                      const SizedBox(height: 20),
                      FilledButton(onPressed: _empezar, child: const Text('Reintentar')),
                      const SizedBox(height: 4),
                      TextButton(
                        onPressed: () => Navigator.of(context).pop(),
                        child: const Text('Cerrar'),
                      ),
                    ]
                  : [
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Padding(
                            padding: EdgeInsets.only(top: 2),
                            child: Icon(Icons.info_outline_rounded, color: tintaSuave, size: 20),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              'Puedes dejar la app abierta: al terminar se abre el instalador de Android.',
                              style: estilos.bodyMedium?.copyWith(color: tintaSuave),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 20),
                      OutlinedButton(
                        onPressed: _instalando ? null : () => Navigator.of(context).pop(),
                        child: const Text('Cancelar'),
                      ),
                    ],
            ),
          ),
        ],
      ),
    );
  }
}

const _blancoSuave = Color(0xCCFFFFFF);

/// Panel azul noche de arriba.
class _Panel extends StatelessWidget {
  const _Panel({required this.children, this.margenSuperior = 28});

  final List<Widget> children;
  final double margenSuperior;

  @override
  Widget build(BuildContext context) {
    return ColoredBox(
      color: azulContextApp,
      child: Padding(
        padding: EdgeInsets.fromLTRB(24, margenSuperior, 24, 24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: children,
        ),
      ),
    );
  }
}

/// Barra gruesa y redondeada. Con valor, avanza suave hasta él (una animación
/// corta que termina sola); sin valor, se mueve sola mientras se abre la
/// conexión (la única animación en bucle de la app, ver mobile/CLAUDE.md).
class _Barra extends StatelessWidget {
  const _Barra({required this.valor, required this.color});

  final double? valor;
  final Color color;

  @override
  Widget build(BuildContext context) {
    Widget barra(double? v) => ClipRRect(
      borderRadius: BorderRadius.circular(99),
      child: LinearProgressIndicator(
        value: v,
        minHeight: 8,
        backgroundColor: const Color(0x33FFFFFF),
        color: color,
      ),
    );
    final v = valor;
    if (v == null) return barra(null);
    return TweenAnimationBuilder<double>(
      tween: Tween(end: v),
      duration: const Duration(milliseconds: 250),
      curve: Curves.easeOut,
      builder: (_, actual, _) => barra(actual),
    );
  }
}

/// Texto corto en mayúsculas sobre el título.
class _Etiqueta extends StatelessWidget {
  const _Etiqueta(this.texto);

  final String texto;

  @override
  Widget build(BuildContext context) {
    return Text(
      texto,
      style: Theme.of(context).textTheme.labelSmall?.copyWith(
        color: const Color(0xB3FFFFFF),
        fontWeight: FontWeight.w600,
        letterSpacing: 1.2,
      ),
    );
  }
}

/// Una línea con un ícono sin círculo, un título y una frase.
class _Punto extends StatelessWidget {
  const _Punto({required this.icono, required this.titulo, required this.texto});

  final IconData icono;
  final String titulo;
  final String texto;

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.only(top: 1),
            child: Icon(icono, size: 22, color: azulContextApp),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(titulo, style: estilos.titleSmall?.copyWith(color: tinta)),
                const SizedBox(height: 2),
                Text(texto, style: estilos.bodyMedium?.copyWith(color: tintaSuave)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
