"""Las unidades son personas, no eventos; los perfiles no entran al modelo."""

import numpy as np
import pandas as pd
import pytest

from contextapp_ml.ablacion_h1 import comparar
from contextapp_ml.analisis_h2 import describir


def metricas(n=6):
    return pd.DataFrame([
        {"codigo": f"ficticio-{i}", "algoritmo": "knn", "conjunto": escenario, "grupo": grupo,
             "auc_roc": 0.4 + i * 0.01 + delta, "far_medio": 0.2, "frr_medio": 0.1, "eer": 0.15}
        for i in range(n) for escenario in ("prueba_A", "prueba_B")
        for grupo, delta in (("T", 0), ("LT", 0.1), ("LTM", -0.05))
    ])


def perfiles(n=6):
    return pd.DataFrame([{"codigo": f"ficticio-{i}", "rango_edad": "18-24",
                              "estado_civil": "soltero", "rango_ingresos": "sin_ingresos"}
                         for i in range(n)])


def test_h1_parea_por_persona_conserva_diferencias_negativas_y_escenarios():
    tabla = metricas().sample(frac=1, random_state=42)
    resultado = comparar(tabla, repeticiones=200)
    assert len(resultado) == 6
    assert set(resultado["participantes"]) == {6}
    negativo = resultado.query("base == 'T' and comparado == 'LTM'")
    np.testing.assert_allclose(negativo["delta_auc_media"], -0.05)
    np.testing.assert_allclose(negativo["ic95_inferior"], -0.05)
    pd.testing.assert_frame_equal(resultado, comparar(tabla, repeticiones=200))


def test_h1_no_rellena_pares_ausentes_ni_inventa_intervalos():
    tabla = metricas(3)
    tabla.loc[(tabla.codigo == "ficticio-0") & (tabla.grupo == "LT"), "auc_roc"] = np.nan
    resultado = comparar(tabla, repeticiones=200)
    assert set(resultado.query("comparado == 'LT'")["participantes"]) == {2}
    assert resultado["ic95_inferior"].isna().all()
    assert resultado["ic95_superior"].isna().all()


def test_h1_rechaza_duplicados_en_vez_de_sobreponderar_una_persona():
    tabla = metricas()
    with pytest.raises(ValueError, match="duplicadas"):
        comparar(pd.concat([tabla, tabla.iloc[:1]]))


def test_h1_intervalo_variable_y_peso_igual_por_persona():
    tabla = metricas()
    for i in range(6):
        mascara = tabla.grupo.eq("LT") & tabla.codigo.eq(f"ficticio-{i}")
        tabla.loc[mascara, "auc_roc"] += i * 0.02
    resultado = comparar(tabla, repeticiones=1000)
    pares = resultado.query("base == 'T' and comparado == 'LT'")
    assert (pares.ic95_inferior < pares.ic95_superior).all()
    assert ((pares.ic95_inferior <= pares.delta_auc_media)
            & (pares.delta_auc_media <= pares.ic95_superior)).all()


def test_h2_separa_escenarios_y_grupos_sin_identificadores_individuales():
    resultado = describir(metricas(), perfiles())
    assert len(resultado) == 3 * 2 * 3 * 4
    assert "codigo" not in resultado
    assert set(resultado.participantes) == {6}
    assert set(resultado.estado) == {"descriptivo_no_causal"}


def test_h2_omite_celdas_pequenas_no_respuesta_y_metricas_sin_cobertura():
    tabla = metricas(5)
    tabla.loc[tabla.codigo == "ficticio-0", "far_medio"] = np.nan
    perfil = perfiles(5)
    perfil.loc[0, "rango_ingresos"] = "prefiero_no_responder"
    resultado = describir(tabla, perfil)
    assert "far_medio" not in set(resultado.metrica)
    assert "rango_ingresos" not in set(resultado.campo)
    assert describir(metricas(4), perfiles(4)).empty


def test_h2_rechaza_perfiles_duplicados_y_metricas_invalidas():
    with pytest.raises(ValueError, match="único perfil"):
        describir(metricas(), pd.concat([perfiles(), perfiles().iloc[:1]]))
    tabla = metricas()
    tabla.loc[0, "far_medio"] = np.inf
    with pytest.raises(ValueError, match="far_medio"):
        describir(tabla, perfiles())


def test_analisis_sin_resultados_conserva_cabeceras():
    vacias = metricas().iloc[:0]
    assert comparar(vacias).empty
    assert "ic95_inferior" in comparar(vacias)
    assert describir(vacias, perfiles()).empty
    assert "participantes" in describir(vacias, perfiles())
