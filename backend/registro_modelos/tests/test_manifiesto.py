"""La carpeta que deja ml/: lo que el registro acepta y lo que rechaza."""

from __future__ import annotations

import json

import pytest
from ayudas_registro import P, escribir
from registro_svc.manifiesto import ManifiestoInvalido, leer_carpeta


def test_una_carpeta_valida(tmp_path):
    m = escribir(tmp_path)
    modelo = leer_carpeta(tmp_path)
    assert modelo.sha256 == m["sha256"]
    assert modelo.ruta_en_bucket == f"{P}/2026-12-03-ltm.onnx", "la carpeta es la del participante"


def test_un_onnx_que_cambio_despues_de_exportarlo(tmp_path):
    escribir(tmp_path)
    contenido = bytearray((tmp_path / "modelo.onnx").read_bytes())
    contenido[0] ^= 0xFF
    (tmp_path / "modelo.onnx").write_bytes(bytes(contenido))
    with pytest.raises(ManifiestoInvalido, match="sha256"):
        leer_carpeta(tmp_path)


def test_un_tamano_que_no_coincide(tmp_path):
    escribir(tmp_path, tamanoBytes=999)
    with pytest.raises(ManifiestoInvalido, match="pesa"):
        leer_carpeta(tmp_path)


def test_el_umbral_alto_no_va_por_debajo_del_medio(tmp_path):
    escribir(tmp_path, umbralMedio=5.6, umbralAlto=2.71)
    with pytest.raises(ManifiestoInvalido, match="umbral alto"):
        leer_carpeta(tmp_path)


@pytest.mark.parametrize(
    ("cambio", "motivo"),
    [
        ({"paridad": {"vectores": 200, "errorMaximoAbsoluto": 0.003}}, "errorMaximoAbsoluto"),
        ({"version": "../otro"}, "version"),
        ({"version": "v1..x"}, "version"),
        ({"familia": "gradient_boosting"}, "familia"),
        ({"trazabilidad": {"corte": "03/12/2026", "commit": "fd4afc3"}}, "corte"),
    ],
)
def test_lo_que_el_contrato_rechaza(tmp_path, cambio, motivo):
    escribir(tmp_path, **cambio)
    with pytest.raises(ManifiestoInvalido, match=motivo):
        leer_carpeta(tmp_path)


def test_sin_paridad_no_se_publica(tmp_path):
    m = escribir(tmp_path)
    del m["paridad"]
    (tmp_path / "manifiesto.json").write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(ManifiestoInvalido, match="paridad"):
        leer_carpeta(tmp_path)


def test_falta_el_onnx_o_el_manifiesto(tmp_path):
    with pytest.raises(ManifiestoInvalido, match="manifiesto.json"):
        leer_carpeta(tmp_path)
    escribir(tmp_path)
    (tmp_path / "modelo.onnx").unlink()
    with pytest.raises(ManifiestoInvalido, match="falta modelo.onnx"):
        leer_carpeta(tmp_path)
