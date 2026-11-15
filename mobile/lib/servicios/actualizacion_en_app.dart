import 'dart:async';
import 'dart:io';

import 'package:http/http.dart' as http;

import '../datos/nativo/instalador.dart';

/// Actualizar la app sin salir de ella (solo en dev): descarga la APK con
/// progreso y se la entrega al instalador de Android. Como la APK nueva está
/// firmada con la misma clave, Android la instala encima y conserva la sesión
/// y los datos.
class ActualizacionEnApp {
  const ActualizacionEnApp({required this.descargar, required this.instalar});

  /// Baja [apkUrl] y emite cuánto lleva, de 0 a 1; nulo mientras el servidor
  /// no dijo el tamaño. Termina cuando el archivo está completo y falla si no.
  final Stream<double?> Function(String apkUrl) descargar;

  final Future<ResultadoInstalacion> Function() instalar;

  /// La de verdad: descarga con [cliente] al archivo que indica Kotlin.
  factory ActualizacionEnApp.nativa({Instalador instalador = const Instalador(), http.Client? cliente}) {
    final c = cliente ?? http.Client();
    return ActualizacionEnApp(
      descargar: (url) async* {
        final ruta = await instalador.rutaDescarga();
        yield* descargarApk(c, Uri.parse(url), File(ruta));
      },
      instalar: instalador.instalar,
    );
  }
}

/// Si pasan [silencio] segundos sin recibir nada, la descarga se da por caída.
const silencioMaximo = Duration(seconds: 30);

/// Descarga [url] en [destino] y emite el avance. Emite un valor por cada
/// punto porcentual (no por trozo, para no redibujar la barra miles de veces).
/// Falla con [HttpException] si el servidor no responde 200 o si la descarga
/// queda incompleta, y con [TimeoutException] si se queda callado.
///
/// Cancelar la suscripción corta la descarga en el acto, también cuando el
/// servidor no dice el tamaño. Por eso no es un `async*`: un `async*` solo se
/// entera de la cancelación en su próximo `yield`, y sin tamaño no hay
/// ninguno, así que la descarga seguía entera escribiendo en el archivo.
Stream<double?> descargarApk(
  http.Client cliente,
  Uri url,
  File destino, {
  Duration silencio = silencioMaximo,
}) {
  late final StreamController<double?> avance;
  StreamSubscription<List<int>>? lectura;
  IOSink? archivo;
  final fin = Completer<void>();
  var cancelada = false;

  Future<void> cerrarArchivo() async {
    final a = archivo;
    archivo = null;
    if (a != null) {
      try {
        await a.close();
      } catch (_) {}
    }
  }

  Future<void> descargar() async {
    try {
      final respuesta = await cliente.send(http.Request('GET', url)).timeout(silencio);
      if (cancelada) return;
      if (respuesta.statusCode != 200) {
        throw HttpException('HTTP ${respuesta.statusCode} al descargar la APK', uri: url);
      }
      final total = respuesta.contentLength;
      final conTamano = total != null && total > 0;
      avance.add(conTamano ? 0.0 : null);

      archivo = destino.openWrite();
      var recibidos = 0;
      var ultimo = 0;
      lectura = respuesta.stream
          .timeout(silencio)
          .listen(
            (trozo) {
              archivo?.add(trozo);
              recibidos += trozo.length;
              if (conTamano) {
                final porcentaje = recibidos * 100 ~/ total;
                if (porcentaje > ultimo) {
                  ultimo = porcentaje;
                  avance.add(recibidos / total);
                }
              }
            },
            onError: (Object e, StackTrace pila) {
              if (!fin.isCompleted) fin.completeError(e, pila);
            },
            onDone: () {
              if (!fin.isCompleted) fin.complete();
            },
            cancelOnError: true,
          );
      await fin.future;
      if (cancelada) return;
      await archivo?.flush();
      await cerrarArchivo();
      if (conTamano && recibidos != total) {
        throw HttpException('Descarga incompleta: $recibidos de $total bytes', uri: url);
      }
      if (recibidos == 0) throw HttpException('La APK llegó vacía', uri: url);
      await avance.close();
    } catch (e, pila) {
      await cerrarArchivo();
      if (!cancelada) {
        avance.addError(e, pila);
        await avance.close();
      }
    }
  }

  avance = StreamController<double?>(
    onListen: descargar,
    onCancel: () async {
      cancelada = true;
      if (!fin.isCompleted) fin.complete();
      await lectura?.cancel();
      await cerrarArchivo();
    },
  );
  return avance.stream;
}
