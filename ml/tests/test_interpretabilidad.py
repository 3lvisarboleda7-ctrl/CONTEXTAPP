import numpy as np
import pytest

from contextapp_ml import features
from contextapp_ml.interpretabilidad import bloques, permutacion, shap_arboles
from contextapp_ml.paridad import modelo_demo, vectores_demo


def test_permutacion_detecta_senal_y_deja_ruido_en_cero_sin_mutar():
    rng = np.random.default_rng(0)
    x = np.zeros((200, len(features.nombres("T"))), dtype=np.float32)
    y = np.repeat([0, 1], 100)
    x[:, 0] = y
    x[:, 1] = rng.random(200)
    original = x.copy()

    class SoloHora:
        def puntaje(self, a):
            return a[:, 0]
    r = permutacion(SoloHora(), x, y, "T", repeticiones=5).set_index("variable")
    assert r.loc["hora_sin", "caida_auc_media"] > .4
    assert r.loc["hora_cos", "caida_auc_media"] == 0
    assert r.loc["T", "caida_auc_media"] > .4
    np.testing.assert_array_equal(x, original)
    assert set(bloques("LTM")) == {"T", "L", "M"}
    assert sorted(i for b in bloques("LTM").values() for i in b) == list(range(49))


@pytest.mark.parametrize("nombre", ["regresion_logistica", "arbol", "bosque", "mlp",
                                         "knn", "isolation_forest", "autoencoder"])
def test_importancia_funciona_con_los_siete_sin_reajustar(nombre):
    x = vectores_demo()[:, :len(features.nombres("T"))]
    y = np.arange(len(x)) % 2
    m = modelo_demo(nombre, x[:120], y[:120])
    antes = m.puntaje(x[120:140])
    r = permutacion(m, x[120:140], y[120:140], "T", repeticiones=2)
    assert len(r) == x.shape[1] + 1
    assert r["caida_auc_media"].notna().all()
    np.testing.assert_array_equal(m.puntaje(x[120:140]), antes)


@pytest.mark.parametrize("nombre", ["arbol", "bosque", "isolation_forest"])
def test_shap_explicando_el_puntaje_real_de_cada_modelo_de_arboles(nombre):
    pytest.importorskip("shap")
    x = vectores_demo()[:, :len(features.nombres("T"))]
    y = np.arange(len(x)) % 2
    m = modelo_demo(nombre, x[:120], y[:120])
    r = shap_arboles(m, x[:120], x[120:130], "T", maximo=5, fondo=10)
    assert len(r) == x.shape[1] + 1
    assert np.isfinite(r["shap_absoluto_medio"]).all()
    assert (r["shap_absoluto_medio"] >= 0).all()
    assert r.iloc[-1]["shap_absoluto_medio"] == pytest.approx(
        r.iloc[:-1]["shap_absoluto_medio"].sum())
    assert not {"entrada", "puntaje", "participante_id", "latitud"} & set(r.columns)


def test_shap_no_pretende_explicar_un_modelo_ajeno():
    class NoArbol:
        nombre = "knn"
    with pytest.raises(ValueError, match="solo admite"):
        shap_arboles(NoArbol(), [[0]], [[0]], "T")


@pytest.mark.parametrize("cambio", [{"repeticiones": 1}, {"maximo": 1}])
def test_permutacion_valida_sus_limites(cambio):
    class Constante:
        def puntaje(self, a):
            return np.zeros(len(a))
    x = np.zeros((10, len(features.nombres("T"))))
    with pytest.raises(ValueError):
        permutacion(Constante(), x, np.arange(10) % 2, "T", **cambio)
