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


# --- El perfil del dueño (#172) -------------------------------------------------


def test_un_modelo_ltm_trae_su_perfil(tmp_path):
    m = escribir(tmp_path)
    modelo = leer_carpeta(tmp_path)
    assert modelo.perfil == (tmp_path / "perfil.json").read_bytes()
    assert modelo.sha256_perfil == m["perfil"]["sha256"]
    assert modelo.ruta_perfil_en_bucket == f"{P}/2026-12-03-ltm.perfil.json"


@pytest.mark.parametrize("grupo", ["LT", "LTM"])
def test_un_modelo_con_ubicacion_sin_perfil_no_se_publica(tmp_path, grupo):
    """Sin perfil, el celular calcularía la ubicación contra uno vacío y pediría el PIN de más."""
    escribir(tmp_path, perfil=None, grupoVariables=grupo)
    with pytest.raises(ManifiestoInvalido, match="perfil"):
        leer_carpeta(tmp_path)


def test_un_modelo_t_no_necesita_perfil(tmp_path):
    escribir(tmp_path, perfil=None, grupoVariables="T")
    modelo = leer_carpeta(tmp_path)
    assert modelo.perfil is None
    assert modelo.sha256_perfil is None


def test_falta_el_perfil(tmp_path):
    escribir(tmp_path)
    (tmp_path / "perfil.json").unlink()
    with pytest.raises(ManifiestoInvalido, match="falta perfil.json"):
        leer_carpeta(tmp_path)


def test_un_perfil_que_cambio_despues_de_exportarlo(tmp_path):
    escribir(tmp_path)
    (tmp_path / "perfil.json").write_text(json.dumps(PERFIL_OTRO), encoding="utf-8")
    with pytest.raises(ManifiestoInvalido, match="pesa|sha256 del perfil"):
        leer_carpeta(tmp_path)
    m = escribir(tmp_path)
    datos = (tmp_path / "perfil.json").read_bytes()
    (tmp_path / "perfil.json").write_bytes(datos.replace(b"0.9", b"0.8"))  # mismo tamaño
    with pytest.raises(ManifiestoInvalido, match="sha256 del perfil"):
        leer_carpeta(tmp_path)
    m["perfil"]["tamanoBytes"] += 1
    (tmp_path / "manifiesto.json").write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(ManifiestoInvalido, match="el perfil pesa"):
        leer_carpeta(tmp_path)


PERFIL_OTRO = {"lugares": [], "historial": [[-12.0, -77.0]]}


@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        ('{"lugares": [{"latitud": -12.05, "longitud": -77.04,'
         ' "frecuencia_franja": [0.9, 0.3, 0.2]}], "historial": []}', "no cumple el contrato"),
        ('{"lugares": [], "historial": [[-91, -77.04]]}', "no cumple el contrato"),
        ('{"lugares": [], "historial": [], "participanteId": "x"}', "no cumple el contrato"),
        ('{"lugares": [], "historial": [[NaN, -77.04]]}', "no es JSON válido"),
        ('{"lugares": [], "historial": [[-12.05, Infinity]]}', "no es JSON válido"),
        ('{"lugares": [], "historial": [[-12.05, ', "no es JSON"),
    ],
)
def test_lo_que_el_contrato_del_perfil_rechaza(tmp_path, texto, motivo):
    escribir(tmp_path, perfil=texto)
    with pytest.raises(ManifiestoInvalido, match=motivo):
        leer_carpeta(tmp_path)


def test_un_perfil_que_no_es_utf8(tmp_path):
    escribir(tmp_path, perfil=b'{"lugares": [], "historial": [], "x": "\xff"}')
    with pytest.raises(ManifiestoInvalido, match="no es JSON"):
        leer_carpeta(tmp_path)


def test_un_perfil_grande_cumple_el_contrato(tmp_path):
    """500 puntos, el máximo de construir_perfil, caben en el contrato y en 256 KiB."""
    puntos = [[round(-12.0001 - i / 10000, 4), -77.0001] for i in range(500)]
    perfil = {"lugares": [], "historial": puntos}
    escribir(tmp_path, perfil=perfil)
    assert len(leer_carpeta(tmp_path).perfil) < 262144


@pytest.mark.parametrize(
    ("coordenada", "vale"),
    [("-12.0501", True), ("-12.05000", True), ("-12", True), ("-12.05012", False),
     ("-1.2050e1", True), ("-12.050100001", False)],
)
def test_las_coordenadas_del_perfil_van_con_4_decimales(tmp_path, coordenada, vale):
    """Como numeric(6,4) en el servidor: más precisión no se guarda en ningún otro lado."""
    for donde in ("historial", "lugares"):
        if donde == "historial":
            texto = f'{{"lugares": [], "historial": [[{coordenada}, -77.04]]}}'
        else:
            longitud = coordenada.replace("-12", "-77")
            texto = (f'{{"lugares": [{{"latitud": -12.05, "longitud": {longitud},'
                     f' "frecuencia_franja": [0, 0, 0, 0]}}], "historial": []}}')
        escribir(tmp_path, perfil=texto)
        if vale:
            assert leer_carpeta(tmp_path).perfil == texto.encode()
        else:
            with pytest.raises(ManifiestoInvalido, match="4 decimales"):
                leer_carpeta(tmp_path)


def test_un_manifiesto_con_nan_no_se_publica(tmp_path):
    """NaN pasa cualquier mínimo del contrato: un umbral NaN no compara con ningún puntaje."""
    m = escribir(tmp_path)
    texto = json.dumps(m).replace('"umbralMedio": 2.71', '"umbralMedio": NaN')
    (tmp_path / "manifiesto.json").write_text(texto, encoding="utf-8")
    with pytest.raises(ManifiestoInvalido, match="NaN"):
        leer_carpeta(tmp_path)


@pytest.mark.parametrize(
    "texto",
    [
        '{"lugares": [], "historial": [[-12.0473, -77.0312], [-12.0456]]}',
        '{"lugares": [], "historial": [[-12.04731, -77.0312]]}',
        '{"lugares": [{"latitud": -12.0473, "longitud": -77.0312,'
        ' "frecuencia_franja": [1.5, 0, 0, 0]}], "historial": []}',
        '{"lugares": [], "historial": [[-12.0473, -77.0312, 1732300000]]}',
    ],
)
def test_los_errores_del_perfil_no_muestran_coordenadas(tmp_path, texto):
    """Son coordenadas del dueño: el mensaje dice dónde y qué regla, no el valor."""
    escribir(tmp_path, perfil=texto)
    with pytest.raises(ManifiestoInvalido) as e:
        leer_carpeta(tmp_path)
    assert "12.04" not in str(e.value) and "77.03" not in str(e.value)


def test_un_perfil_que_anida_demasiado_no_rompe_el_comando(tmp_path):
    escribir(tmp_path, perfil='{"lugares": [], "historial": ' + "[" * 100_000 + "]" * 100_000 + "}")
    with pytest.raises(ManifiestoInvalido, match="anida demasiados niveles"):
        leer_carpeta(tmp_path)


def test_un_manifiesto_que_anida_demasiado_no_rompe_el_comando(tmp_path):
    escribir(tmp_path)
    (tmp_path / "manifiesto.json").write_text("[" * 100_000 + "]" * 100_000, encoding="utf-8")
    with pytest.raises(ManifiestoInvalido, match="anida demasiados niveles"):
        leer_carpeta(tmp_path)


def test_la_latitud_de_un_lugar_tambien_va_con_4_decimales(tmp_path):
    escribir(tmp_path, perfil='{"lugares": [{"latitud": -12.05012, "longitud": -77.04,'
                              ' "frecuencia_franja": [0, 0, 0, 0]}], "historial": []}')
    with pytest.raises(ManifiestoInvalido, match="4 decimales en lugares/0/latitud"):
        leer_carpeta(tmp_path)


def test_el_perfil_se_sube_tal_cual_esta_en_el_archivo(tmp_path):
    """Con sangría y salto de línea final: el sha256 es el de esos bytes, no el de otros."""
    texto = json.dumps(PERFIL_OTRO, indent=2) + chr(10)
    m = escribir(tmp_path, perfil=texto)
    modelo = leer_carpeta(tmp_path)
    assert modelo.perfil == (tmp_path / "perfil.json").read_bytes() == texto.encode()
    assert modelo.sha256_perfil == m["perfil"]["sha256"]


def test_una_clave_repetida_no_esconde_coordenadas_a_la_validacion(tmp_path):
    """`json` se queda con la última: se validaría un historial vacío y se subiría el otro."""
    escribir(tmp_path, perfil='{"lugares": [], "historial": [[-12.04731, -77.03128]],'
                              ' "historial": []}')
    with pytest.raises(ManifiestoInvalido) as e:
        leer_carpeta(tmp_path)
    assert str(e.value) == "perfil.json no es JSON válido"


def test_una_clave_repetida_en_el_manifiesto_no_se_publica(tmp_path):
    m = escribir(tmp_path)
    texto = json.dumps(m)[:-1] + ', "umbralAlto": 0.1}'
    (tmp_path / "manifiesto.json").write_text(texto, encoding="utf-8")
    with pytest.raises(ManifiestoInvalido, match="repetida"):
        leer_carpeta(tmp_path)


def test_el_error_de_json_del_perfil_no_lleva_el_detalle(tmp_path):
    escribir(tmp_path, perfil='{"lugares": [], "historial": [[NaN, -77.04]]}')
    with pytest.raises(ManifiestoInvalido) as e:
        leer_carpeta(tmp_path)
    assert str(e.value) == "perfil.json no es JSON válido"


def test_el_mensaje_dice_donde_y_que_regla_sin_el_valor(tmp_path):
    escribir(tmp_path, perfil='{"lugares": [], "historial": [[-12.0473]]}')
    with pytest.raises(ManifiestoInvalido) as e:
        leer_carpeta(tmp_path)
    assert str(e.value) == "el perfil no cumple el contrato: historial/0: no cumple minItems"
    escribir(tmp_path, perfil='{"lugares": [], "historial": [[-12.0473, -77.0312],'
                              ' [-12.0473, -77.03121]]}')
    with pytest.raises(ManifiestoInvalido, match="4 decimales en historial/1/1:"):
        leer_carpeta(tmp_path)
