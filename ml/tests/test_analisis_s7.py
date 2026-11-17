import numpy as np
import pandas as pd
import pytest
from test_pipeline import COMMIT, CORTE, tablas

from contextapp_ml import analisis_s7, pipeline
from contextapp_ml.evaluar import metricas


def test_m14_m15_separan_gps_criticas_y_clases_sin_inventar_auc():
    class Puntajes:
        def puntaje(self, x):
            return x[:, 0]
    c = {"modelo": Puntajes(), "medio": .5, "alto": .9,
         "matrices": {"validacion": (np.array([[.5], [.7], [1.], [.2]]), np.array([0, 0, 0, 1]))},
         "conjuntos": {"validacion": pd.DataFrame({"latitud": [0, 0, None, None],
                       "longitud": [0, 0, None, None], "es_critica": [False, True, True, True]})}}
    r = analisis_s7.segmentos(c).set_index("segmento")
    assert r.loc["criticas", "n_dueno"] == 2
    assert r.loc["criticas", "tasa_pin_sugerido"] == .5
    assert r.loc["criticas", "tasa_oculto_sugerido"] == .5
    assert r.loc["todas", "tasa_pin_sugerido"] == pytest.approx(1 / 3)
    assert np.isnan(r.loc["con_gps", "auc_roc"])  # no hay impostores con GPS
    assert r.loc["sin_gps", "n_otros"] == 1
    assert r.loc["criticas_con_gps", "dueno_con_gps"] == 1


def test_h1_h2_y_figuras_solo_desde_prueba_sin_mezclar_escenarios(tmp_path):
    filas = []
    for i in range(5):
        for grupo, auc in [("T", .6), ("LT", .7), ("LTM", .8)]:
            for conjunto in ("validacion", "prueba_cruzados", "prueba_A"):
                filas.append({"codigo": f"P{i:02}", "grupo": grupo, "algoritmo": "knn",
                              "conjunto": conjunto,
                              **metricas(np.array([0, 1]), np.array([0, 1]), .5, .9),
                              "auc_roc": .99 if conjunto == "validacion" else auc,
                              "estado_muestra": "exploratorio"})
    perfiles = pd.DataFrame({"codigo": [f"P{i:02}" for i in range(5)], "rango_edad": "18-24",
                            "estado_civil": "soltero", "rango_ingresos": "bajo"})
    registro = analisis_s7.generar(pd.DataFrame(filas), tmp_path, perfiles=perfiles, repeticiones=100)
    h1 = pd.read_csv(tmp_path / "h1.csv")
    assert set(h1["conjunto"]) == {"prueba_cruzados", "prueba_A"}
    assert set(h1["participantes"]) == {5}
    assert np.allclose(h1.loc[h1["comparado"] == "LT", "delta_auc_media"], .1)
    assert (tmp_path / "h2.csv").is_file()
    assert len(list(tmp_path.glob("*.png"))) == 6
    assert registro["h2"] == "calculado"


def test_pipeline_con_analisis_deja_los_artefactos_reales(tmp_path):
    r, s, registro = pipeline.ejecutar(tablas(), tmp_path / "corrida", corte=CORTE, commit=COMMIT,
        codigos=["P01"], algoritmos=("knn",), analizar=True, repeticiones_importancia=2)
    salida = tmp_path / "corrida"
    assert registro["analisis"] is True and registro["h2"] == "pendiente_perfiles_autorizados"
    assert len(r) > 0 and s["exportado"].all()
    assert (salida / "importancias.csv").is_file()
    assert (salida / "segmentos.csv").is_file()
    assert (salida / "analisis/h1.csv").is_file()
    h1 = pd.read_csv(salida / "analisis/h1.csv")
    assert set(h1["estado"]) == {"pares_insuficientes"}
    assert h1["ic95_inferior"].isna().all()
    assert not (salida / "analisis/h2.csv").exists()


def test_sin_duenos_validos_se_conserva_un_reporte_vacio_claro(tmp_path):
    _, s, registro = pipeline.ejecutar(tablas(dias=5), tmp_path / "vacia", corte=CORTE,
                                       commit=COMMIT, analizar=True)
    assert s.empty and registro["modelos_exportados"] == 0
    assert pd.read_csv(tmp_path / "vacia/analisis/h1.csv").empty
