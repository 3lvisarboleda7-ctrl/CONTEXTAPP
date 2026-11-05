"""Regresión numérica entre el puntaje Python y ONNX Runtime CPU."""

import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import onnxruntime as ort
import pytest

from contextapp_ml import exportar_onnx
from contextapp_ml.exportar_onnx import comprobar, convertir, exportar
from contextapp_ml.modelos import ALGORITMOS, crear
from contextapp_ml.paridad import modelo_demo, vectores_demo


@pytest.mark.parametrize("nombre", ALGORITMOS)
@pytest.mark.parametrize("grupo,dimension", [("T", 39), ("LT", 44), ("LTM", 49)])
def test_puntaje_exportado_coincide_en_200_vectores(tmp_path, nombre, grupo, dimension):
    x = vectores_demo()[:, :dimension].copy()
    y = np.arange(len(x)) % 2
    modelo = modelo_demo(nombre, x[:120], y[:120])
    salida = tmp_path / "modelo.onnx"
    resultado = exportar(modelo, salida, x, grupo)
    assert resultado["vectores"] == 200
    assert resultado["error_maximo_absoluto"] < 1e-4
    assert resultado["tamano_bytes"] == salida.stat().st_size
    # Un lote distinto del de comprobación no debe quedar fijado a 200 filas.
    assert comprobar(modelo, convertir(modelo, grupo), x[:1])["vectores"] == 1
    assert comprobar(modelo, convertir(modelo, grupo), x[:7])["vectores"] == 7


def test_exportacion_invalida_conserva_archivo_existente(tmp_path):
    x = vectores_demo()
    modelo = crear("knn").ajustar(x[:20])
    salida = tmp_path / "modelo.onnx"
    salida.write_bytes(b"anterior")
    with pytest.raises(ValueError, match="matriz"):
        exportar(modelo, salida, x[:, :2], "LTM")
    assert salida.read_bytes() == b"anterior"


def test_rechaza_un_grafo_que_no_da_lo_mismo_que_el_modelo():
    """Es la garantía de paridad: un grafo de otro modelo no se puede publicar."""
    x = vectores_demo()
    modelo = crear("knn").ajustar(x[:20])
    otro = crear("knn").ajustar(x[100:120])
    with pytest.raises(ValueError, match="Paridad fallida"):
        comprobar(modelo, convertir(otro), x)


def test_la_meta_de_tamano_es_la_del_plan():
    assert exportar_onnx.TAMANO_MAXIMO == 5 * 1024 * 1024


def test_rechaza_un_modelo_que_no_cabe_y_no_deja_archivo(tmp_path, monkeypatch):
    x = vectores_demo()
    modelo = crear("knn").ajustar(x[:20])
    monkeypatch.setattr(exportar_onnx, "TAMANO_MAXIMO", 10)
    salida = tmp_path / "modelo.onnx"
    with pytest.raises(ValueError, match="5 MiB"):
        exportar(modelo, salida, x)
    assert not salida.exists()


@pytest.mark.parametrize("nombre", ["regresion_logistica", "knn", "isolation_forest", "autoencoder"])
def test_rechaza_modelos_sin_ajustar(nombre):
    with pytest.raises(ValueError, match="ajustarse"):
        convertir(crear(nombre))


@pytest.mark.parametrize("valor", [np.nan, np.inf])
def test_rechaza_vectores_no_finitos(valor):
    x = vectores_demo()
    modelo = crear("knn").ajustar(x[:20])
    x[0, 0] = valor
    with pytest.raises(ValueError, match="matriz"):
        comprobar(modelo, convertir(modelo), x)


def test_rechaza_dimensiones_de_otro_grupo():
    x = vectores_demo()
    modelo = crear("knn").ajustar(x[:20])
    with pytest.raises(ValueError, match="dimensión"):
        convertir(modelo, "T")


def test_knn_con_pocas_filas_y_distancias_grandes_conserva_precision(tmp_path):
    rng = np.random.default_rng(921)
    entrenamiento = rng.normal(0, 1e-5, (14, 49))
    consultas = rng.normal(0, 0.01, (200, 49)).astype(np.float32)
    modelo = crear("knn").ajustar(entrenamiento)
    control = exportar(modelo, tmp_path / "knn.onnx", consultas)
    assert control["tipo_entrada"] == "float32"
    assert control["tipo_salida"] == "float64"
    assert control["error_maximo_absoluto"] < 1e-6


@pytest.mark.parametrize("nombre", ALGORITMOS)
def test_archivos_de_referencia_congelados_coinciden_con_python(nombre):
    carpeta = Path(__file__).resolve().parents[1] / "paridad"
    lote = json.loads((carpeta / "vectores_demo.json").read_text(encoding="utf8"))
    assert lote["origen"] == "sintetico"
    assert lote["validacion_android"] == "pendiente"
    x = np.asarray(lote["entradas"], dtype=np.float32)
    assert x.shape == (200, 49)
    referencia = lote["modelos"][nombre]
    archivo = carpeta / referencia["archivo"]
    assert sha256(archivo.read_bytes()).hexdigest() == referencia["sha256"]
    opciones = ort.SessionOptions()
    opciones.intra_op_num_threads = 1
    opciones.inter_op_num_threads = 1
    with_expected = np.asarray(referencia["puntajes_python"], dtype=np.float64)
    sesion = ort.InferenceSession(
        str(archivo), sess_options=opciones, providers=["CPUExecutionProvider"]
    )
    observado = sesion.run(["puntaje"], {"entrada": x})[0]
    assert observado.shape == with_expected.shape == (200,)
    assert observado.dtype == np.float64
    assert np.isfinite(observado).all()
    assert np.max(np.abs(observado - with_expected)) < lote["tolerancia_absoluta"]
