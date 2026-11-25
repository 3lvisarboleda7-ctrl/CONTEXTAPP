from datetime import date, timedelta

import numpy as np
import pandas as pd
from conftest import LUNES, uso
from test_pipeline import CORTE, PARTICIPANTES, tablas

from contextapp_ml import features, pipeline
from contextapp_ml.experimento_movimiento import actividad_vigente, comparar, variante


def movimiento(t, actividad="quieto", transicion="entro", **kw):
    return features.Movimiento(t, actividad, transicion, kw.get("velocidad_ms"))


def test_estado_de_mas_de_30_min_sigue_y_una_salida_lo_cierra():
    u = features.a_usos(pd.DataFrame([uso(PARTICIPANTES[0][0], LUNES + timedelta(hours=2))]))[0]
    m = [movimiento(LUNES)]
    assert actividad_vigente(u, m) == "quieto"
    assert features.variables_movimiento(u, m)[:4] == [0, 0, 0, 1]
    m.append(movimiento(LUNES + timedelta(hours=1), transicion="salio"))
    assert actividad_vigente(u, m) == "desconocida"


def test_sin_fuga_y_ultima_entrada_no_cerrada():
    u = features.a_usos(pd.DataFrame([uso(PARTICIPANTES[0][0], LUNES + timedelta(hours=2))]))[0]
    m = [movimiento(LUNES), movimiento(LUNES + timedelta(hours=1), "a_pie")]
    assert actividad_vigente(u, m) == "a_pie"
    m += [movimiento(LUNES + timedelta(hours=3), "en_vehiculo"),
          movimiento(LUNES + timedelta(hours=3), "a_pie", "salio")]
    assert actividad_vigente(u, m) == "a_pie"


def test_variante_solo_cambia_estado_de_su_generador_y_no_toca_original():
    t = pipeline._datos_al_corte(tablas(), CORTE)
    inicio = LUNES + timedelta(hours=5)
    mov = pd.DataFrame([
        {"participante_id": pid, "cambiado_en": inicio,
         "actividad": actividad, "transicion": "entro", "velocidad_ms": None}
        for pid, actividad in [(PARTICIPANTES[0][0], "quieto"), (PARTICIPANTES[1][0], "a_pie")]
    ])
    t["movimiento"] = mov
    base = pipeline.preparar_dueno(t, PARTICIPANTES[0][0], "LTM")
    originales = {n: x.copy() for n, (x, y) in base[1].items()}
    _, otra = variante(base, mov)
    indice = len(features.nombres("LT"))
    for nombre, (x, y) in base[1].items():
        xx, yy = otra[nombre]
        np.testing.assert_array_equal(x, originales[nombre])
        np.testing.assert_array_equal(y, yy)
        np.testing.assert_array_equal(x[:, :indice], xx[:, :indice])
        np.testing.assert_array_equal(x[:, -1], xx[:, -1])
        propios = base[0][nombre]["participante_id"].eq(PARTICIPANTES[0][0]).to_numpy()
        segundo = base[0][nombre]["participante_id"].eq(PARTICIPANTES[1][0]).to_numpy()
        assert xx[propios, indice].sum() == propios.sum()
        assert xx[segundo, indice + 1].sum() == segundo.sum()
        np.testing.assert_array_equal(x[~(propios | segundo)], xx[~(propios | segundo)])


def test_comparacion_entrena_ambas_y_conserva_los_escenarios():
    r = comparar(tablas(), corte=CORTE, codigos=["P01"], algoritmos=("knn",))
    assert set(r["regla"]) == {"ventana_30_min", "estado_sin_salida"}
    assert set(r["conjunto"]) == {"prueba_A", "prueba_cruzados"}
    assert r["auc_roc"].notna().all()
    assert "participante_id" not in r.columns


def test_el_experimento_cuenta_la_validez_hasta_el_corte():
    t = tablas(dias=23)
    t["cobertura"]["ventanas"] = 68  # 70,8 % hasta el corte; 54,3 % de 30 días
    preliminar = comparar(t, corte=date(2026, 11, 25), codigos=["P01"], algoritmos=("knn",))
    assert set(preliminar["codigo"]) == {"P01"}
    assert comparar(t, corte=date(2026, 12, 3), codigos=["P01"], algoritmos=("knn",)).empty
