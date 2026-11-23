"""Exportación ONNX del puntaje de riesgo, con comprobación numérica previa.

Contrato: entrada float32 [N, d], salida puntaje float64 [N]; un puntaje
mayor significa mayor anomalía. La exportación no selecciona un ganador
ni inventa umbrales: debe recibir un modelo ya ajustado y vectores de control.

Con NaN o infinito en la entrada, varios modelos devuelven NaN, y una comparación
con NaN siempre es falsa: el launcher dejaría pasar sin pedir PIN. Quien lea el
puntaje en el celular tiene que tratar un NaN como riesgo alto, no como bajo.
"""

import json
import math
import re
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType

from contextapp_ml import features
from contextapp_ml.modelos import Autoencoder, BosqueAislamiento, KVecinos, Supervisado

OPSET = 17
TOLERANCIA = 1e-4
TAMANO_MAXIMO = 5 * 1024 * 1024
# `familia` de contracts/eventos/modelo.publicado.v1.json y de public.modelos.
FAMILIA_CONTRATO = {"bosque": "random_forest"}


def familia_contrato(nombre: str) -> str:
    return FAMILIA_CONTRATO.get(nombre, nombre)


def _constante(nombre, valor):
    return numpy_helper.from_array(np.asarray(valor), nombre)


def _escala(modelo, inicializadores, nodos):
    escala = modelo.escala
    dtype = np.float64 if isinstance(modelo, KVecinos) else np.float32
    inicializadores.extend([
        _constante("media", escala.mean_.astype(dtype)),
        _constante("escala", escala.scale_.astype(dtype)),
    ])
    entrada = "entrada"
    if isinstance(modelo, KVecinos):
        # Coincide con KVecinos.puntaje: evita redondeos dependientes del tipo
        # cuando pocas filas de entrenamiento producen distancias grandes.
        entrada = "entrada64"
        nodos.append(helper.make_node("Cast", ["entrada"], [entrada], to=TensorProto.DOUBLE))
    nodos.extend([
        helper.make_node("Sub", [entrada, "media"], ["centrada"]),
        helper.make_node("Div", ["centrada", "escala"], ["normalizada"]),
    ])


def _grafo_propio(modelo, d):
    inicializadores, nodos = [], []
    _escala(modelo, inicializadores, nodos)
    if isinstance(modelo, KVecinos):
        referencias = np.asarray(modelo.vecinos._fit_X, dtype=np.float64)
        inicializadores.extend([
            _constante("referencias", referencias[None, :, :]),
            _constante("eje_uno", np.array([1], dtype=np.int64)),
            _constante("eje_distancia", np.array([2], dtype=np.int64)),
            _constante("k", np.array([modelo.k_real], dtype=np.int64)),
        ])
        nodos.extend([
            helper.make_node("Unsqueeze", ["normalizada", "eje_uno"], ["consulta"]),
            helper.make_node("Sub", ["consulta", "referencias"], ["diferencia"]),
            helper.make_node("Mul", ["diferencia", "diferencia"], ["cuadrados"]),
            helper.make_node("ReduceSum", ["cuadrados", "eje_distancia"],
                             ["distancia2"], keepdims=0),
            helper.make_node("Sqrt", ["distancia2"], ["distancias"]),
            helper.make_node("TopK", ["distancias", "k"], ["cercanas", "indices"],
                             axis=1, largest=0, sorted=1),
            helper.make_node("ReduceMean", ["cercanas"], ["riesgo_base"],
                             axes=[1], keepdims=0),
        ])
    elif isinstance(modelo, Autoencoder):
        import torch

        anterior = "normalizada"
        for i, capa in enumerate(modelo.red):
            siguiente = f"capa_{i}"
            if isinstance(capa, torch.nn.Linear):
                peso, sesgo = f"peso_{i}", f"sesgo_{i}"
                inicializadores.extend([
                    _constante(peso, capa.weight.detach().cpu().numpy().T.copy()),
                    _constante(sesgo, capa.bias.detach().cpu().numpy().copy()),
                ])
                nodos.append(helper.make_node("Gemm", [anterior, peso, sesgo], [siguiente]))
            elif isinstance(capa, torch.nn.ReLU):
                nodos.append(helper.make_node("Relu", [anterior], [siguiente]))
            else:
                raise TypeError(f"Capa no soportada por el exportador: {type(capa).__name__}")
            anterior = siguiente
        nodos.extend([
            helper.make_node("Sub", [anterior, "normalizada"], ["error"]),
            helper.make_node("Mul", ["error", "error"], ["error2"]),
            helper.make_node("ReduceMean", ["error2"], ["riesgo_base"], axes=[1], keepdims=0),
        ])
    else:
        raise TypeError("Modelo no soportado")
    grafo = helper.make_graph(
        nodos, "ContextApp_riesgo",
        [helper.make_tensor_value_info("entrada", TensorProto.FLOAT, [None, d])],
        [helper.make_tensor_value_info("riesgo_base", TensorProto.DOUBLE if isinstance(modelo, KVecinos) else TensorProto.FLOAT, [None])],
        initializer=inicializadores,
    )
    return helper.make_model(
        grafo, producer_name="ContextApp", opset_imports=[helper.make_opsetid("", OPSET)],
        ir_version=8,
    )


def _grafo_sklearn(modelo, d):
    estimador = modelo.tuberia[-1]
    if isinstance(modelo, Supervisado):
        if not np.array_equal(estimador.classes_, np.array([0, 1])):
            raise ValueError("El clasificador debe usar 0=dueño y 1=otra persona")
        opciones = {id(estimador): {"zipmap": False}}
    else:
        opciones = {id(estimador): {"score_samples": True}}
    es_bosque = isinstance(modelo, Supervisado) and modelo.nombre == "bosque"
    proto = convert_sklearn(
        estimador if es_bosque else modelo.tuberia,
        initial_types=[("normalizada" if es_bosque else "entrada",
                        FloatTensorType([None, d]))],
        target_opset={"": OPSET, "ai.onnx.ml": 3}, options=opciones,
    )
    if es_bosque:
        # En la versión de scikit-learn fijada por uv.lock, StandardScaler
        # convierte media y escala al dtype de entrada y hace Sub y Div.
        # ONNX Scaler multiplica por el inverso: un ULP puede cambiar de hoja.
        # Replicamos las operaciones float32, sin cambiar el bosque entrenado.
        escala = modelo.tuberia[0]
        proto.graph.input[0].name = "entrada"
        proto.graph.initializer.extend([
            _constante("contextapp_media32", escala.mean_.astype(np.float32)),
            _constante("contextapp_escala32", escala.scale_.astype(np.float32)),
        ])
        nodos = [
            helper.make_node("Sub", ["entrada", "contextapp_media32"],
                             ["contextapp_centrada32"]),
            helper.make_node("Div", ["contextapp_centrada32", "contextapp_escala32"],
                             ["normalizada"]),
        ]
        originales = list(proto.graph.node)
        del proto.graph.node[:]
        proto.graph.node.extend(nodos + originales)
    if isinstance(modelo, Supervisado):
        probabilidades = proto.graph.output[1].name
        proto.graph.initializer.append(
            _constante("contextapp_clase_uno", np.array(1, dtype=np.int64))
        )
        proto.graph.node.append(helper.make_node(
            "Gather", [probabilidades, "contextapp_clase_uno"], ["riesgo_base"], axis=1
        ))
    else:
        muestras = proto.graph.output[2].name
        proto.graph.initializer.append(
            _constante("contextapp_vector", np.array([-1], dtype=np.int64))
        )
        proto.graph.node.extend([
            helper.make_node("Neg", [muestras], ["contextapp_anomalia"]),
            helper.make_node("Reshape", ["contextapp_anomalia", "contextapp_vector"], ["riesgo_base"]),
        ])
    del proto.graph.output[:]
    proto.graph.output.append(
        helper.make_tensor_value_info("riesgo_base", TensorProto.FLOAT, [None])
    )
    return proto


def convertir(modelo, grupo="LTM"):
    """Construye el grafo del modelo ajustado, incluyendo su escalado."""
    if grupo not in features.GRUPOS:
        raise ValueError(f"Grupo desconocido: {grupo}")
    if isinstance(modelo, (Supervisado, BosqueAislamiento)):
        if getattr(modelo, "tuberia", None) is None:
            raise ValueError("El modelo debe ajustarse antes de exportarlo")
        escala = modelo.tuberia[0]
    elif isinstance(modelo, (KVecinos, Autoencoder)):
        escala = getattr(modelo, "escala", None)
        if escala is None:
            raise ValueError("El modelo debe ajustarse antes de exportarlo")
    else:
        raise TypeError(f"Modelo no soportado: {type(modelo).__name__}")
    d = len(features.nombres(grupo))
    if escala.n_features_in_ != d:
        raise ValueError("La dimensión del modelo no coincide con el grupo")
    proto = (_grafo_sklearn(modelo, d) if isinstance(modelo, (Supervisado, BosqueAislamiento))
             else _grafo_propio(modelo, d))
    # Un contrato de salida único para todos los algoritmos, también en Android.
    if proto.graph.output[0].type.tensor_type.elem_type == TensorProto.DOUBLE:
        proto.graph.node.append(helper.make_node("Identity", ["riesgo_base"], ["puntaje"]))
    else:
        proto.graph.node.append(helper.make_node(
            "Cast", ["riesgo_base"], ["puntaje"], to=TensorProto.DOUBLE
        ))
    del proto.graph.output[:]
    proto.graph.output.append(
        helper.make_tensor_value_info("puntaje", TensorProto.DOUBLE, [None])
    )
    helper.set_model_props(proto, {
        "contextapp.grupo": grupo,
        "contextapp.algoritmo": modelo.nombre,
        "contextapp.puntaje": "mayor=mas_anomalo",
        "contextapp.escalado": "incluido",
    })
    onnx.checker.check_model(proto)
    return proto


def comprobar(modelo, proto, vectores, tolerancia=TOLERANCIA):
    """Compara Python y ONNX Runtime CPU; no mide rendimiento de autenticación."""
    if not np.isfinite(tolerancia) or tolerancia <= 0:
        raise ValueError("La tolerancia debe ser positiva y finita")
    x = np.asarray(vectores, dtype=np.float32)
    d = proto.graph.input[0].type.tensor_type.shape.dim[1].dim_value
    if x.ndim != 2 or x.shape[0] == 0 or x.shape[1] != d or not np.isfinite(x).all():
        raise ValueError("Los vectores deben ser una matriz finita no vacía del grupo")
    opciones = ort.SessionOptions()
    opciones.intra_op_num_threads = 1
    opciones.inter_op_num_threads = 1
    sesion = ort.InferenceSession(
        proto.SerializeToString(), sess_options=opciones, providers=["CPUExecutionProvider"]
    )
    esperado = np.asarray(modelo.puntaje(x), dtype=float).reshape(-1)
    obtenido = np.asarray(sesion.run(["puntaje"], {"entrada": x})[0], dtype=float).reshape(-1)
    if (esperado.shape != (len(x),) or obtenido.shape != esperado.shape
            or not np.isfinite(esperado).all() or not np.isfinite(obtenido).all()):
        raise ValueError("Python u ONNX devolvió puntajes inválidos")
    error = float(np.max(np.abs(esperado - obtenido)))
    if error >= tolerancia:
        raise ValueError(f"Paridad fallida: error máximo {error:.8g} >= {tolerancia:.8g}")
    return {"vectores": len(x), "error_maximo_absoluto": error}


def exportar(modelo, ruta, vectores, grupo="LTM"):
    """Guarda solo después de validar el grafo, tamaño y sus puntajes."""
    proto = convertir(modelo, grupo)
    control = comprobar(modelo, proto, vectores)
    contenido = proto.SerializeToString()
    if len(contenido) >= TAMANO_MAXIMO:
        raise ValueError("El modelo alcanza o supera la meta de 5 MiB")
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_bytes(contenido)
    temporal.replace(ruta)
    return {
        "algoritmo": modelo.nombre, "familia": familia_contrato(modelo.nombre),
        "grupo": grupo, "entrada": "entrada",
        "salida": "puntaje", "tipo_entrada": "float32", "tipo_salida": "float64", "dimension": len(features.nombres(grupo)),
        "tamano_bytes": len(contenido), "sha256": sha256(contenido).hexdigest(), **control,
    }


# --- La carpeta que recibe registro_svc.publicar (decisión H) ---------------
# Contrato: contracts/archivos/manifiesto_modelo.v1.json. Lo que sigue repite
# sus reglas para fallar aquí, antes de escribir nada, y no en el registro.
ARCHIVO_MODELO = "modelo.onnx"
ARCHIVO_MANIFIESTO = "manifiesto.json"
# El perfil del dueño (contracts/archivos/perfil_dueno.v1.json, #172): lo necesita
# Features.kt para las variables de ubicación de un modelo LT o LTM.
ARCHIVO_PERFIL = "perfil.json"
GRUPOS_CON_UBICACION = ("LT", "LTM")
TAMANO_MAXIMO_PERFIL = 256 * 1024 - 1
MAXIMO_LUGARES = 200
MAXIMO_HISTORIAL = 500
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_VERSION = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")
_COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
LIMA = ZoneInfo("America/Lima")


def _json_limpio(valor):
    """Las métricas, con tipos de JSON: numpy a Python y NaN o infinito a null.

    Una métrica que no se pudo calcular (p. ej. el AUC con una sola clase) es
    NaN, y NaN no es JSON válido: el registro no podría leer el manifiesto.
    """
    if isinstance(valor, dict):
        # Claves de texto: con str(k), 1 y "1" se pisaban y se perdía una métrica.
        if not all(isinstance(k, str) for k in valor):
            raise TypeError("Las claves de las métricas deben ser texto")
        return {k: _json_limpio(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_json_limpio(v) for v in valor]
    if isinstance(valor, np.generic):
        valor = valor.item()
    if isinstance(valor, bool) or valor is None or isinstance(valor, (int, str)):
        return valor
    if isinstance(valor, float):
        return valor if math.isfinite(valor) else None
    raise TypeError(f"Métrica que no se puede guardar en JSON: {type(valor).__name__}")


def _umbral(nombre, valor):
    valor = float(valor)
    if not math.isfinite(valor) or valor < 0:
        raise ValueError(f"{nombre} debe ser un número finito y no negativo")
    return valor


def perfil_json(perfil: features.PerfilDueno) -> bytes:
    """El perfil en el formato de perfil_dueno.v1, con 4 decimales en las coordenadas.

    `construir_perfil` ya las deja así; se redondea igual por si el perfil vino de
    otro lado: el registro rechaza una coordenada con más precisión que el servidor.
    """
    d = features.DECIMALES_COORDENADAS
    # float(): un np.float32 o un Decimal daría TypeError, que el pipeline no atrapa.
    datos = {
        "lugares": [
            {"latitud": round(float(lugar.latitud), d), "longitud": round(float(lugar.longitud), d),
             "frecuencia_franja": [float(f) for f in lugar.frecuencia_franja]}
            for lugar in perfil.lugares
        ],
        "historial": [[round(float(a), d), round(float(b), d)] for a, b in perfil.historial],
    }
    # allow_nan=False: un NaN no es JSON y pasaría los mínimos del contrato.
    return json.dumps(datos, allow_nan=False, separators=(",", ":")).encode("utf-8")


def _validar_perfil(datos):
    """Las reglas de perfil_dueno.v1 sobre el JSON que se va a escribir.

    Así un perfil que el registro rechazaría falla aquí, sin dejar archivos. Los
    mensajes no muestran coordenadas: son del dueño.
    """
    def coordenada(latitud, longitud):
        if not (-90 <= latitud <= 90 and -180 <= longitud <= 180):
            raise ValueError("el perfil tiene una coordenada fuera de rango")

    if len(datos["lugares"]) > MAXIMO_LUGARES:
        raise ValueError(f"el perfil pasa de {MAXIMO_LUGARES} lugares: el contrato no lo acepta")
    if len(datos["historial"]) > MAXIMO_HISTORIAL:
        raise ValueError(f"el historial pasa de {MAXIMO_HISTORIAL} puntos: el contrato no lo acepta")
    for lugar in datos["lugares"]:
        coordenada(lugar["latitud"], lugar["longitud"])
        franjas = lugar["frecuencia_franja"]
        if len(franjas) != features.N_FRANJAS or not all(0 <= f <= 1 for f in franjas):
            raise ValueError("frecuencia_franja: 4 valores entre 0 y 1")
    for punto in datos["historial"]:
        coordenada(*punto)


def exportar_carpeta(modelo, carpeta, vectores, *, participante_id, version, grupo,
                     umbral_medio, umbral_alto, metricas, corte, commit, perfil=None):
    """Deja en [carpeta] `modelo.onnx`, `manifiesto.json` y, en LT y LTM, `perfil.json`.

    `perfil` es el `PerfilDueno` con el que se entrenó (#172): sin él, el celular
    calcularía la ubicación contra un perfil vacío y pediría el PIN de más.

    Valida todo antes de escribir: con un dato inválido no queda ningún archivo
    nuevo. El manifiesto se escribe al final, así que una carpeta sin él
    (exportación interrumpida) el registro tampoco la publica.
    """
    participante_id = str(participante_id)
    if not _UUID.fullmatch(participante_id):
        raise ValueError("participante_id debe ser un uuid en minúsculas")
    if not _VERSION.fullmatch(version) or ".." in version:
        raise ValueError("version: 1 a 40 letras, números, punto, guion o guion bajo, sin '..'")
    medio = _umbral("umbral_medio", umbral_medio)
    alto = _umbral("umbral_alto", umbral_alto)
    if alto < medio:
        raise ValueError("El umbral alto no puede estar por debajo del medio")
    if not _COMMIT.fullmatch(commit):
        raise ValueError("commit: de 7 a 40 caracteres hexadecimales en minúsculas")
    if isinstance(corte, datetime):
        # Un datetime también es date, y su isoformat lleva la hora. El día del
        # corte es el de Lima: a las 02:00 UTC del 04/12 en Lima todavía es el 03/12.
        if corte.tzinfo is None:
            raise ValueError("Un corte con hora debe llevar zona horaria")
        corte = corte.astimezone(LIMA).date()
    if not isinstance(corte, (date, str)):
        raise TypeError("corte debe ser una fecha ISO, date o datetime con zona horaria")
    corte = (date.fromisoformat(corte) if isinstance(corte, str) else corte).isoformat()
    metricas = _json_limpio(metricas)
    if not isinstance(metricas, dict):
        raise TypeError("Las métricas deben ser un diccionario")
    contenido_perfil = None
    if grupo in GRUPOS_CON_UBICACION:
        if perfil is None:
            raise ValueError(f"un modelo {grupo} necesita el perfil del dueño (#172)")
        contenido_perfil = perfil_json(perfil)
        if len(contenido_perfil) > TAMANO_MAXIMO_PERFIL:
            raise ValueError("el perfil pasa de 256 KiB: el contrato no lo acepta")
        _validar_perfil(json.loads(contenido_perfil))

    carpeta = Path(carpeta)
    resultado = exportar(modelo, carpeta / ARCHIVO_MODELO, vectores, grupo)
    manifiesto = {
        "participanteId": participante_id,
        "version": version,
        "familia": resultado["familia"],
        "grupoVariables": grupo,
        "archivo": ARCHIVO_MODELO,
        "sha256": resultado["sha256"],
        "tamanoBytes": resultado["tamano_bytes"],
        "umbralMedio": medio,
        "umbralAlto": alto,
        "metricas": metricas,
        "paridad": {
            "vectores": resultado["vectores"],
            "errorMaximoAbsoluto": resultado["error_maximo_absoluto"],
        },
        "trazabilidad": {"corte": corte, "commit": commit},
    }
    if contenido_perfil is not None:
        ruta_perfil = carpeta / ARCHIVO_PERFIL
        temporal = ruta_perfil.with_name(ruta_perfil.name + ".tmp")
        temporal.write_bytes(contenido_perfil)
        temporal.replace(ruta_perfil)
        manifiesto["perfil"] = {"archivo": ARCHIVO_PERFIL,
                                "sha256": sha256(contenido_perfil).hexdigest(),
                                "tamanoBytes": len(contenido_perfil)}
    ruta = carpeta / ARCHIVO_MANIFIESTO
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(
        json.dumps(manifiesto, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )
    temporal.replace(ruta)
    if grupo == "T":
        # El manifiesto anterior puede referir al perfil hasta que quede reemplazado.
        (carpeta / ARCHIVO_PERFIL).unlink(missing_ok=True)
    return manifiesto
