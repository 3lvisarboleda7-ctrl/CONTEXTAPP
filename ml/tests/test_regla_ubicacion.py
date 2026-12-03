"""Control de referencia: la misma prueba, sin entrenamiento de otro clasificador."""

import math
from dataclasses import replace

import pandas as pd
import pytest
from conftest import LUNES
from test_pipeline import COMMIT, CORTE, tablas

from contextapp_ml import features, pipeline, regla_ubicacion


def usos_con_lugares():
    # Cerca, lejos y sin GPS. Duplica el caso lejos para que FAR y FRR difieran.
    puntos = [
        (0, 0),
        (0, 1),
        (None, None),
        (None, None),
        (0, 0),
        (0, 1),
        (0, 1),
        (None, None),
    ]
    return pd.DataFrame(
        [
            {
                "sesion_id": str(i),
                "abierta_en": LUNES,
                "categoria": "productividad",
                "es_critica": True,
                "posicion_en_sesion": 0,
                "segundos_desde_desbloqueo": 0,
                "categoria_anterior": None,
                "duracion_s": 1,
                "latitud": lat,
                "longitud": lon,
                "etiqueta": int(i >= 4),
            }
            for i, (lat, lon) in enumerate(puntos)
        ]
    )


PERFIL = features.PerfilDueno((features.Lugar(0, 0, (0.0,) * 4),), ())


def test_far_y_frr_binarios_incluyen_gps_ausente():
    assert regla_ubicacion.medir(usos_con_lugares(), PERFIL) == {
        "n_dueno_sin_ubicacion": 2,
        "n_otros_sin_ubicacion": 1,
        "far_regla": 1 / 4,
        "frr_regla": 3 / 4,
    }


def test_perfil_sin_lugares_no_otorga_acceso():
    p = replace(PERFIL, lugares=())
    m = regla_ubicacion.medir(usos_con_lugares(), p)
    assert (m["far_regla"], m["frr_regla"]) == (0, 1)
    assert (m["n_dueno_sin_ubicacion"], m["n_otros_sin_ubicacion"]) == (2, 1)


@pytest.mark.parametrize("clase,tasa_nan", [(0, "far_regla"), (1, "frr_regla")])
def test_sin_una_clase_su_tasa_no_se_inventa(clase, tasa_nan):
    usos = usos_con_lugares().query("etiqueta == @clase")
    assert math.isnan(regla_ubicacion.medir(usos, PERFIL)[tasa_nan])


def test_comparacion_pareada_incluso_si_el_ganador_no_usa_ubicacion(tmp_path):
    salida = tmp_path / "corrida"
    r, s, registro = pipeline.ejecutar(
        tablas(),
        salida,
        corte=CORTE,
        commit=COMMIT,
        codigos=["P01"],
        algoritmos=("knn", "arbol"),
        grupos=("T",),
        comparar_ubicacion=True,
    )
    c = pd.read_csv(salida / "comparacion_ubicacion.csv")
    assert set(c["conjunto"]) == {"prueba_cruzados", "prueba_A"}
    assert set(c["codigo"]) == {"P01"}
    assert set(c["grupo"]) == {"T"}
    assert set(c["algoritmo"]) == {s.iloc[0]["algoritmo"]}
    assert set(c["estado_muestra"]) == {"validez_plan"}
    assert len(c) == 2
    claves = ["codigo", "conjunto", "grupo", "algoritmo"]
    pareados = c.merge(r, on=claves, validate="1:1")
    assert len(pareados) == len(c)
    for columna in ("n_dueno", "n_otros"):
        assert (pareados[f"{columna}_x"] == pareados[f"{columna}_y"]).all()
    assert pareados["far_modelo"].to_list() == pytest.approx(pareados["far_medio"].to_list())
    assert pareados["frr_modelo"].to_list() == pytest.approx(pareados["frr_medio"].to_list())
    assert c[["far_regla", "frr_regla"]].notna().all().all()
    assert registro["comparacion_ubicacion"] == {"filas": 2, "sin_ubicacion": "pedir_pin"}
    texto = (salida / "comparacion_ubicacion.csv").read_text()
    assert "latitud" not in texto and "11111111" not in texto


def test_comparacion_no_genera_filas_sin_duenos_validos(tmp_path):
    salida = tmp_path / "corrida"
    _, _, registro = pipeline.ejecutar(
        tablas(cobertura=False),
        salida,
        corte=CORTE,
        commit=COMMIT,
        algoritmos=("knn",),
        grupos=("T",),
        comparar_ubicacion=True,
    )
    assert pd.read_csv(salida / "comparacion_ubicacion.csv").empty
    assert registro["comparacion_ubicacion"]["filas"] == 0


def test_cli_activa_la_comparacion_solo_con_el_flag(tmp_path, monkeypatch):
    llamadas = []

    def ejecutar_falso(*args, **kw):
        llamadas.append(kw["comparar_ubicacion"])
        args[1].mkdir()
        return (
            None,
            None,
            {"estado_muestra": "exploratorio", "incidencias": 0, "modelos_exportados": 1},
        )

    monkeypatch.setattr(pipeline, "ejecutar", ejecutar_falso)
    monkeypatch.setattr(pipeline, "leer", lambda ruta: {})
    monkeypatch.setattr(pipeline, "trazabilidad", lambda: {"commit": COMMIT, "arbol_limpio": True})
    comun = ["--datos", str(tmp_path), "--corte", str(CORTE), "--exploratorio"]
    assert pipeline.main(comun + ["--salida", str(tmp_path / "sin")]) == 0
    assert pipeline.main(comun + ["--salida", str(tmp_path / "con"), "--comparar-ubicacion"]) == 0
    assert llamadas == [False, True]
