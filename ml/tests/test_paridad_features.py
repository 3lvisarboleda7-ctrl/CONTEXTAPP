"""Contrato de eventos a variables, con bordes calculados independientemente."""

import copy
import json
import math

import pytest

from contextapp_ml import features as F
from contextapp_ml import geo
from contextapp_ml import paridad_features as P


@pytest.fixture(scope="module")
def referencia():
    return json.loads(P.ARCHIVO.read_text(encoding="utf8"))


def casos(documento, borde):
    return [c for c in documento["casos"] if c["borde"] == borde]


def salida(documento, caso, fila=0):
    return dict(zip(documento["nombres"], caso["variables_esperadas"][fila], strict=True))


def test_referencia_publicada_se_regenera_y_tiene_cobertura(referencia):
    assert referencia == P.generar()
    control = P.comprobar(referencia)
    assert control["casos"] == 100
    assert 100 <= control["vectores"] <= 200
    assert control["dimension"] == 49
    assert control["error_maximo_python"] == 0
    assert {c["borde"] for c in referencia["casos"]} == set(P.FAMILIAS)
    assert {u["categoria"] for c in referencia["casos"] for u in c["usos"]} == set(F.CATEGORIAS)
    for c in referencia["casos"]:
        assert len(c["usos"]) == len(c["variables_esperadas"])
        for vector in c["variables_esperadas"]:
            assert all(math.isfinite(v) and P.float32(v) == v for v in vector)


@pytest.mark.parametrize("borde", ["primer_uso", "sin_ubicacion", "coordenada_parcial"])
def test_sin_gps_y_primer_uso_usan_valores_fijos(referencia, borde):
    for caso in casos(referencia, borde):
        v = salida(referencia, caso)
        assert v["ant_ninguna"] == 1
        assert v["log_duracion_anterior"] == 0
        assert v["tiene_ubicacion"] == 0
        assert v["log_distancia_lugar"] == pytest.approx(math.log1p(50000), abs=1e-6)
        assert v["log_distancia_knn"] == v["log_distancia_lugar"]


def test_dos_criticas_cuentan_hasta_cada_apertura(referencia):
    for caso in casos(referencia, "dos_criticas_seguidas"):
        a, b = [salida(referencia, caso, i) for i in (0, 1)]
        assert (a["criticas_en_sesion"], b["criticas_en_sesion"]) == (1, 2)
        assert b["ant_banca"] == 1
        assert b["log_duracion_anterior"] == pytest.approx(
            math.log1p(caso["usos"][0]["duracion_s"]), abs=1e-6
        )


@pytest.mark.parametrize("borde,habil", [("medianoche_lima", (1, 0)),
                                        ("domingo_a_lunes", (0, 1))])
def test_medianoche_utc_no_es_medianoche_de_lima(referencia, borde, habil):
    for caso in casos(referencia, borde):
        a, b = [salida(referencia, caso, i) for i in (0, 1)]
        assert (a["es_habil"], b["es_habil"]) == habil
        assert b["hora_sin"] == 0
        assert b["hora_cos"] == 1
        assert a["hora_sin"] < 0


@pytest.mark.parametrize("borde,actividad,velocidad", [
    ("sin_movimiento", "desconocida", 0),
    ("movimiento_limite", "en_vehiculo", 12.5),
    ("movimiento_vencido", "desconocida", 0),
    ("movimiento_futuro", "desconocida", 0),
    ("salida_de_actividad", "quieto", 2.5),
    ("actividad_del_uso_prioritaria", "a_pie", 8),
    ("solo_velocidad", "desconocida", 6.25),
    ("movimientos_desordenados", "a_pie", 1.5),
])
def test_estado_y_velocidad_respetan_tiempo_y_prioridad(referencia, borde, actividad, velocidad):
    for caso in casos(referencia, borde):
        v = salida(referencia, caso)
        assert v[f"mov_{actividad}"] == 1
        assert v["velocidad_ms"] == velocidad


def test_lugares_radio_tope_y_frecuencia(referencia):
    for borde, habitual in [("dentro_radio", 1), ("fuera_radio", 0), ("distancia_tope", 0)]:
        for caso in casos(referencia, borde):
            v = salida(referencia, caso)
            assert v["en_lugar_habitual"] == habitual
            if not habitual:
                assert v["frecuencia_franja_lugar"] == 0
    for caso in casos(referencia, "distancia_tope"):
        v = salida(referencia, caso)
        assert v["log_distancia_lugar"] == pytest.approx(math.log1p(50000), abs=1e-6)
        assert v["log_distancia_knn"] == v["log_distancia_lugar"]
    for i, caso in enumerate(casos(referencia, "franjas_horarias")):
        assert salida(referencia, caso)["frecuencia_franja_lugar"] == pytest.approx(
            (0.6, 0.2, 0.1, 0.7)[i]
        )


def test_distancias_con_menos_y_mas_de_cinco_vecinos(referencia):
    for borde in ("historial_corto", "cinco_vecinos"):
        for caso in casos(referencia, borde):
            u = caso["usos"][0]
            puntos = referencia["perfiles"][caso["perfil_id"]]["historial"]
            # Fórmula haversine independiente para comprobar el promedio de los 5 menores.
            def metros(p, u=u):
                a, b = map(math.radians, (u["latitud"], p[0]))
                dl = math.radians(p[1] - u["longitud"])
                h = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(dl / 2) ** 2
                return 2 * geo.RADIO_TIERRA_M * math.asin(math.sqrt(h))
            cercanas = sorted(map(metros, puntos))[:5]
            esperado = math.log1p(sum(cercanas) / len(cercanas))
            assert salida(referencia, caso)["log_distancia_knn"] == pytest.approx(esperado, abs=1e-6)


def test_sesiones_posiciones_y_futuro_no_contaminan(referencia):
    for caso in casos(referencia, "sesiones_distintas"):
        assert salida(referencia, caso, 1)["log_duracion_anterior"] == 0
        assert salida(referencia, caso, 1)["criticas_en_sesion"] == int(caso["usos"][1]["es_critica"])
    for caso in casos(referencia, "mismo_instante"):
        assert salida(referencia, caso)["criticas_en_sesion"] == int(caso["usos"][0]["es_critica"])
        assert salida(referencia, caso, 1)["log_duracion_anterior"] > 0
    for caso in casos(referencia, "uso_futuro"):
        assert salida(referencia, caso)["log_duracion_anterior"] == 0
    for caso in casos(referencia, "duracion_anterior"):
        assert salida(referencia, caso, 1)["log_duracion_anterior"] == pytest.approx(
            math.log1p(caso["usos"][0]["duracion_s"]), abs=1e-6
        )


def test_duracion_propia_no_es_variable_y_perfiles_se_serializan(referencia):
    for caso in referencia["casos"]:
        cambio = copy.deepcopy(caso)
        # Solo la duración de la última posición: ninguna apertura posterior la utiliza.
        ultima = max(range(len(cambio["usos"])), key=lambda i: cambio["usos"][i]["posicion_en_sesion"])
        cambio["usos"][ultima]["duracion_s"] += 123456
        original = P.calcular(caso, referencia["perfiles"])
        nueva = P.calcular(cambio, referencia["perfiles"])
        assert nueva[ultima] == original[ultima]


@pytest.mark.parametrize("fallo", ["orden", "dimension", "cantidad", "alterado", "nan", "infinito",
                                  "vacio", "duplicado", "sin_zona", "limite", "parametros",
                                  "huella", "nan_entrada"])
def test_comprobacion_rechaza_referencia_rota(referencia, fallo):
    doc = copy.deepcopy(referencia)
    c = doc["casos"][0]
    if fallo == "orden":
        doc["nombres"].reverse()
    elif fallo == "dimension":
        c["variables_esperadas"][0].pop()
    elif fallo == "cantidad":
        c["variables_esperadas"] = []
    elif fallo == "alterado":
        c["variables_esperadas"][0][0] += 0.01
    elif fallo in ("nan", "infinito"):
        c["variables_esperadas"][0][0] = float("nan" if fallo == "nan" else "inf")
    elif fallo == "vacio":
        doc["casos"] = []
    elif fallo == "duplicado":
        doc["casos"].append(copy.deepcopy(c))
    elif fallo == "limite":
        c["variables_esperadas"][0][-1] = P.TOLERANCIA
    elif fallo == "parametros":
        doc["parametros"]["k_vecinos"] = 6
    elif fallo == "huella":
        doc["sha256_calculo"]["features.py"] = "0" * 64
    elif fallo == "nan_entrada":
        c["movimientos"] = [{"cambiado_en": c["usos"][0]["abierta_en"], "actividad": "quieto",
                             "transicion": "entro", "velocidad_ms": float("nan")}]
    else:
        c["usos"][0]["abierta_en"] = "2026-11-02T10:00:00"
    with pytest.raises(ValueError):
        P.comprobar(doc)
