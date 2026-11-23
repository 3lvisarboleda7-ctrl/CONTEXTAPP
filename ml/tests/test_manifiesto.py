"""La carpeta que `ml/` le deja a `registro_svc.publicar` (decisión H)."""

import json
import uuid
from datetime import UTC, date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest
from jsonschema import Draft202012Validator, FormatChecker

from contextapp_ml import features
from contextapp_ml.exportar_onnx import exportar_carpeta
from contextapp_ml.modelos import ALGORITMOS
from contextapp_ml.paridad import modelo_demo, vectores_demo

ESQUEMA = json.loads(
    (Path(__file__).parents[2] / "contracts/archivos/manifiesto_modelo.v1.json").read_text(
        encoding="utf-8"
    )
)
ESQUEMA_PERFIL = json.loads(
    (Path(__file__).parents[2] / "contracts/archivos/perfil_dueno.v1.json").read_text(
        encoding="utf-8"
    )
)
DUENO = "11111111-1111-1111-1111-111111111111"
# Un perfil como el de construir_perfil, con coordenadas que no quedan en 4 decimales.
PERFIL = features.PerfilDueno(
    lugares=(features.Lugar(-12.050012345, -77.040049, (0.9, 0.3, 0.2, 0.8)),),
    historial=((-12.05001, -77.04004), (-12.0501, -77.0402)),
)


def validar(manifiesto):
    errores = list(Draft202012Validator(ESQUEMA, format_checker=FormatChecker())
                   .iter_errors(manifiesto))
    assert not errores, [e.message for e in errores]


def knn():
    x = vectores_demo()
    return modelo_demo("knn", x[:120], np.arange(120) % 2), x


def datos(**cambios):
    base = {"participante_id": DUENO, "version": "2026-12-03-ltm", "grupo": "LTM",
            "umbral_medio": 2.5, "umbral_alto": 5.0,
            "metricas": {"cruzados": {"auc_roc": 0.8, "far": 0.1}},
            "corte": "2026-12-03", "commit": "fd4afc3", "perfil": PERFIL}
    return {**base, **cambios}


@pytest.mark.parametrize("nombre", ALGORITMOS)
def test_cada_algoritmo_deja_un_manifiesto_que_cumple_el_contrato(tmp_path, nombre):
    x = vectores_demo()
    modelo = modelo_demo(nombre, x[:120], np.arange(120) % 2)
    manifiesto = exportar_carpeta(modelo, tmp_path, x, **datos())
    validar(manifiesto)
    assert json.loads((tmp_path / "manifiesto.json").read_text(encoding="utf-8")) == manifiesto


def test_el_manifiesto_describe_el_onnx_que_queda_al_lado(tmp_path):
    modelo, x = knn()
    m = exportar_carpeta(modelo, tmp_path, x, **datos())
    contenido = (tmp_path / "modelo.onnx").read_bytes()
    assert m["archivo"] == "modelo.onnx"
    assert m["sha256"] == sha256(contenido).hexdigest()
    assert m["tamanoBytes"] == len(contenido)
    assert m["paridad"]["vectores"] == 200
    assert 0 <= m["paridad"]["errorMaximoAbsoluto"] < 1e-4
    assert (m["familia"], m["grupoVariables"]) == ("knn", "LTM")
    assert (m["umbralMedio"], m["umbralAlto"]) == (2.5, 5.0)
    assert m["trazabilidad"] == {"corte": "2026-12-03", "commit": "fd4afc3"}
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "manifiesto.json", "modelo.onnx", "perfil.json"]  # LTM: con el perfil del dueño (#172)


def test_el_bosque_se_llama_random_forest_en_el_contrato(tmp_path):
    x = vectores_demo()
    modelo = modelo_demo("bosque", x[:120], np.arange(120) % 2)
    assert exportar_carpeta(modelo, tmp_path, x, **datos())["familia"] == "random_forest"


def test_una_metrica_sin_calcular_queda_en_null_y_numpy_pasa_a_json(tmp_path):
    modelo, x = knn()
    metricas = {"A": {"auc_roc": float("nan"), "far": np.float64(0.25), "n": np.int64(6),
                      "infinito": np.inf, "lista": [np.float32(0.5)]}}
    m = exportar_carpeta(modelo, tmp_path, x, **datos(metricas=metricas))
    validar(m)
    assert m["metricas"] == {"A": {"auc_roc": None, "far": 0.25, "n": 6,
                                   "infinito": None, "lista": [0.5]}}


LIMA = timezone(timedelta(hours=-5))


@pytest.mark.parametrize("corte", [
    date(2026, 12, 3),
    datetime(2026, 12, 3, 18, 30, tzinfo=LIMA),
    # 02:00 UTC del 04/12 son las 21:00 del 03/12 en Lima.
    datetime(2026, 12, 4, 2, 0, tzinfo=UTC),
])
def test_el_corte_es_siempre_una_fecha_sin_hora(tmp_path, corte):
    modelo, x = knn()
    m = exportar_carpeta(modelo, tmp_path, x, **datos(corte=corte))
    assert m["trazabilidad"]["corte"] == "2026-12-03"
    validar(m)


def test_umbrales_iguales_valen(tmp_path):
    modelo, x = knn()
    validar(exportar_carpeta(modelo, tmp_path, x, **datos(umbral_medio=3.0, umbral_alto=3.0)))


@pytest.mark.parametrize("medio,alto", [(0.0, 0.0), (0.0, 2.5)])
def test_el_cero_es_un_umbral_valido(tmp_path, medio, alto):
    modelo, x = knn()
    m = exportar_carpeta(modelo, tmp_path, x,
                        **datos(umbral_medio=medio, umbral_alto=alto))
    validar(m)
    assert (m["umbralMedio"], m["umbralAlto"]) == (medio, alto)


def test_umbrales_numpy_se_guardan_como_float(tmp_path):
    modelo, x = knn()
    m = exportar_carpeta(modelo, tmp_path, x,
                        **datos(umbral_medio=np.float32(2.5), umbral_alto=np.float32(5)))
    validar(m)
    guardado = json.loads((tmp_path / "manifiesto.json").read_text(encoding="utf-8"))
    assert type(m["umbralMedio"]) is type(m["umbralAlto"]) is float
    assert (guardado["umbralMedio"], guardado["umbralAlto"]) == (2.5, 5.0)


def test_none_y_tuplas_en_las_metricas_son_json(tmp_path):
    modelo, x = knn()
    m = exportar_carpeta(modelo, tmp_path, x,
                        **datos(metricas={"auc_roc": None, "intervalo": (np.float32(0.5), None)}))
    validar(m)
    guardado = json.loads((tmp_path / "manifiesto.json").read_text(encoding="utf-8"))
    assert m["metricas"] == guardado["metricas"] == {
        "auc_roc": None, "intervalo": [0.5, None],
    }


@pytest.mark.parametrize("corte", [None, 20261203, True, [], object()])
def test_un_corte_de_tipo_invalido_da_un_error_claro_sin_escribir(tmp_path, corte):
    modelo, x = knn()
    with pytest.raises(TypeError, match="corte debe ser una fecha"):
        exportar_carpeta(modelo, tmp_path, x, **datos(corte=corte))
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("cambio", [
    {"participante_id": "11111111-1111-1111-1111-11111111111G"},
    {"participante_id": "11111111-1111-1111-1111-11111111111A"},  # mayúscula
    {"participante_id": "A1111111-1111-1111-1111-111111111111"},
    {"version": "a/b"},
    {"version": "v..1"},
    {"version": ""},
    {"version": "x" * 41},
    {"umbral_medio": 5.0, "umbral_alto": 2.5},
    {"umbral_medio": -0.1},
    {"umbral_alto": float("nan")},
    {"umbral_alto": float("inf")},
    {"commit": "FD4AFC3"},
    {"commit": "fd4af"},
    {"commit": "fd4afc"},
    {"commit": "a" * 41},
    {"corte": datetime(2026, 12, 3, 18, 30)},  # noqa: DTZ001 - sin zona: se rechaza
    {"corte": "2026-12-03T10:00"},
    {"corte": "03/12/2026"},
])
def test_un_dato_invalido_no_deja_ningun_archivo(tmp_path, cambio):
    modelo, x = knn()
    with pytest.raises(ValueError):
        exportar_carpeta(modelo, tmp_path, x, **datos(**cambio))
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("metricas", [{"A": object()}, [0.8], {1: 0.1, "1": 0.9}, {"A": {2: 0.5}}])
def test_metricas_que_no_son_un_diccionario_json_no_dejan_ningun_archivo(tmp_path, metricas):
    modelo, x = knn()
    with pytest.raises(TypeError):
        exportar_carpeta(modelo, tmp_path, x, **datos(metricas=metricas))
    assert list(tmp_path.iterdir()) == []


def test_si_falla_la_paridad_no_queda_ni_onnx_ni_manifiesto(tmp_path):
    """El grafo de otro modelo no da sus puntajes: no se publica nada."""
    from contextapp_ml import exportar_onnx

    modelo, x = knn()
    otro = modelo_demo("knn", x[100:200], np.arange(100) % 2)
    convertir = exportar_onnx.convertir
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(exportar_onnx, "convertir", lambda m, g="LTM": convertir(otro, g))
        with pytest.raises(ValueError, match="Paridad fallida"):
            exportar_carpeta(modelo, tmp_path, x, **datos())
    assert list(tmp_path.iterdir()) == []


def test_vectores_de_otro_grupo_no_dejan_ningun_archivo(tmp_path):
    modelo, x = knn()
    with pytest.raises(ValueError, match="matriz"):
        exportar_carpeta(modelo, tmp_path, x[:, :3], **datos())
    assert list(tmp_path.iterdir()) == []


def test_una_segunda_exportacion_reemplaza_la_pareja(tmp_path):
    modelo, x = knn()
    exportar_carpeta(modelo, tmp_path, x, **datos(version="v1"))
    otro = modelo_demo("regresion_logistica", x[:120], np.arange(120) % 2)
    m = exportar_carpeta(otro, tmp_path, x, **datos(version="v2"))
    assert m["sha256"] == sha256((tmp_path / "modelo.onnx").read_bytes()).hexdigest()
    guardado = json.loads((tmp_path / "manifiesto.json").read_text(encoding="utf-8"))
    assert (guardado["version"], guardado["familia"]) == ("v2", "regresion_logistica")
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "manifiesto.json", "modelo.onnx", "perfil.json"]  # LTM: con el perfil del dueño (#172)


def test_bordes_del_commit_y_uuid_como_objeto(tmp_path):
    modelo, x = knn()
    m = exportar_carpeta(modelo, tmp_path / "a", x, **datos(commit="a" * 40))
    assert m["trazabilidad"]["commit"] == "a" * 40
    m = exportar_carpeta(modelo, tmp_path / "b", x,
                         **datos(commit="fd4afc3", participante_id=uuid.UUID(DUENO)))
    assert m["participanteId"] == DUENO
    validar(m)


def test_los_enteros_y_booleanos_de_numpy_conservan_su_tipo(tmp_path):
    modelo, x = knn()
    exportar_carpeta(modelo, tmp_path, x,
                     **datos(metricas={"n": np.int64(6), "b": np.bool_(True)}))
    guardado = json.loads((tmp_path / "manifiesto.json").read_text(encoding="utf-8"))
    assert type(guardado["metricas"]["n"]) is int
    assert guardado["metricas"]["b"] is True


def test_el_grupo_del_manifiesto_es_el_del_modelo(tmp_path):
    x = vectores_demo()[:, :len(features.nombres("T"))].copy()
    modelo = modelo_demo("knn", x[:120], np.arange(120) % 2)
    m = exportar_carpeta(modelo, tmp_path, x, **datos(grupo="T"))
    assert m["grupoVariables"] == "T"
    validar(m)


# --- El perfil del dueño (#172) -------------------------------------------------


def test_un_modelo_ltm_deja_su_perfil_y_lo_declara(tmp_path):
    modelo, x = knn()
    m = exportar_carpeta(modelo, tmp_path, x, **datos())
    validar(m)
    contenido = (tmp_path / "perfil.json").read_bytes()
    assert m["perfil"] == {"archivo": "perfil.json", "sha256": sha256(contenido).hexdigest(),
                           "tamanoBytes": len(contenido)}
    perfil = json.loads(contenido)
    assert not list(Draft202012Validator(ESQUEMA_PERFIL).iter_errors(perfil))
    # El formato que Features.kt ya lee, con 4 decimales en las coordenadas.
    assert perfil == {"lugares": [{"latitud": -12.05, "longitud": -77.04,
                                   "frecuencia_franja": [0.9, 0.3, 0.2, 0.8]}],
                      "historial": [[-12.05, -77.04], [-12.0501, -77.0402]]}


@pytest.mark.parametrize("grupo", ["LT", "LTM"])
def test_sin_perfil_un_modelo_con_ubicacion_no_se_exporta(tmp_path, grupo):
    modelo, x = knn()
    with pytest.raises(ValueError, match="perfil del dueño"):
        exportar_carpeta(modelo, tmp_path, x[:, :len(features.nombres(grupo))],
                         **datos(grupo=grupo, perfil=None))
    assert not list(tmp_path.iterdir()), "no deja ningún archivo"


def test_un_modelo_t_no_deja_perfil(tmp_path):
    x = vectores_demo()
    d = len(features.nombres("T"))
    modelo_t = modelo_demo("knn", x[:120, :d], np.arange(120) % 2)
    m = exportar_carpeta(modelo_t, tmp_path, x[:, :d], **datos(grupo="T"))
    validar(m)
    assert "perfil" not in m
    assert not (tmp_path / "perfil.json").exists()


def test_reexportar_como_t_elimina_el_perfil_anterior_tras_publicar_el_manifiesto(tmp_path):
    modelo_ltm, x = knn()
    exportar_carpeta(modelo_ltm, tmp_path, x, **datos())
    anterior = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert "perfil.json" in anterior

    d = len(features.nombres("T"))
    modelo_t = modelo_demo("knn", x[:120, :d], np.arange(120) % 2)
    nuevo = datos(grupo="T", version="2026-12-03-t")
    # Una entrada de dimensión equivocada falla en la comprobación del ONNX.
    with pytest.raises(ValueError):
        exportar_carpeta(modelo_t, tmp_path, x, **nuevo)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == anterior

    m = exportar_carpeta(modelo_t, tmp_path, x[:, :d], **nuevo)
    validar(m)
    assert m["grupoVariables"] == "T"
    assert m["version"] == nuevo["version"]
    assert {p.name for p in tmp_path.iterdir()} == {"modelo.onnx", "manifiesto.json"}
    assert m["sha256"] == sha256((tmp_path / "modelo.onnx").read_bytes()).hexdigest()


def test_un_perfil_con_nan_no_se_exporta(tmp_path):
    modelo, x = knn()
    roto = features.PerfilDueno(lugares=(features.Lugar(-12.05, -77.04,
                                                        (float("nan"), 0, 0, 0)),), historial=())
    with pytest.raises(ValueError):
        exportar_carpeta(modelo, tmp_path, x, **datos(perfil=roto))
    assert not list(tmp_path.iterdir())


def test_un_perfil_de_mas_de_256_kib_no_se_exporta(tmp_path):
    modelo, x = knn()
    grande = features.PerfilDueno(
        lugares=tuple(features.Lugar(-12.05, -77.04, (0.25,) * 4) for _ in range(5000)),
        historial=())
    with pytest.raises(ValueError, match="256 KiB"):
        exportar_carpeta(modelo, tmp_path, x, **datos(perfil=grande))
    assert not list(tmp_path.iterdir())


def _lugar(latitud=-12.05, longitud=-77.04, franjas=(0.25,) * 4):
    return features.Lugar(latitud, longitud, franjas)


@pytest.mark.parametrize("perfil", [
    features.PerfilDueno(lugares=tuple(_lugar() for _ in range(201)), historial=()),
    features.PerfilDueno(lugares=(), historial=tuple((-12.05, -77.04) for _ in range(501))),
    features.PerfilDueno(lugares=(_lugar(franjas=(1.5, 0, 0, 0)),), historial=()),
    features.PerfilDueno(lugares=(_lugar(franjas=(-0.1, 0, 0, 0)),), historial=()),
    features.PerfilDueno(lugares=(_lugar(franjas=(0.25,) * 3),), historial=()),
    features.PerfilDueno(lugares=(_lugar(latitud=95.0),), historial=()),
    features.PerfilDueno(lugares=(_lugar(longitud=200.0),), historial=()),
    features.PerfilDueno(lugares=(), historial=((95.0, -77.04),)),
    features.PerfilDueno(lugares=(), historial=((-12.05, -200.0),)),
], ids=["201-lugares", "501-puntos", "franja-1.5", "franja-negativa", "3-franjas",
        "latitud-95", "longitud-200", "historial-latitud", "historial-longitud"])
def test_un_perfil_que_el_contrato_rechaza_no_se_exporta(tmp_path, perfil):
    """Falla aquí y no en el registro, sin dejar archivos ni mostrar coordenadas."""
    modelo, x = knn()
    with pytest.raises(ValueError) as error:
        exportar_carpeta(modelo, tmp_path, x, **datos(perfil=perfil))
    assert not list(tmp_path.iterdir())
    assert "12.05" not in str(error.value) and "77.04" not in str(error.value)


def test_coordenadas_de_numpy_tambien_se_exportan(tmp_path):
    modelo, x = knn()
    perfil = features.PerfilDueno(
        lugares=(_lugar(np.float32(-12.05), np.float64(-77.040049)),),
        historial=((np.float32(-12.05), np.float32(-77.04)),))
    exportar_carpeta(modelo, tmp_path, x, **datos(perfil=perfil))
    contenido = json.loads((tmp_path / "perfil.json").read_bytes())
    assert contenido["lugares"][0]["longitud"] == -77.04
    assert contenido["historial"] == [[-12.05, -77.04]]
