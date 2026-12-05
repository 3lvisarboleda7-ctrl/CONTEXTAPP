import numpy as np
import pytest

from contextapp_ml import features
from contextapp_ml.interpretabilidad import _bordes_float32, bloques, permutacion, shap_arboles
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


class _ArbolDeBorde:
    """Árbol cuyo único corte cae entre dos float32: SHAP lo redondea a float32 y sklearn no.

    Con a y b dos float32 seguidos cerca de 1000 (a con mantisa impar), sklearn corta en
    (a + b) / 2 en float64, y ese umbral redondeado a float32 es b (empate al par). Una fila con b va a la derecha en sklearn
    (b > umbral) y a la izquierda en SHAP (b <= float32(umbral)). Pasó con el bosque T
    en el ensayo del 03/12: 1 fila de 500.
    """
    a = np.nextafter(np.float32(1000), np.float32(2000))
    b = np.nextafter(a, np.float32(2000))

    def __init__(self, nombre="arbol", desvio=0.0):
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.tree import DecisionTreeClassifier
        self.nombre, self.desvio = nombre, desvio
        x = np.zeros((40, len(features.nombres("T"))), dtype=np.float32)
        x[:20, 0], x[20:, 0] = self.a, self.b
        self.entrenamiento = x
        self.tuberia = make_pipeline(StandardScaler(with_mean=False, with_std=False),
                                     DecisionTreeClassifier(random_state=0)).fit(x, np.repeat([0, 1], 20))
        assert self.tuberia[-1].tree_.threshold[0] < self.b.astype(np.float64)
        assert np.float32(self.tuberia[-1].tree_.threshold[0]) == self.b

    def puntaje(self, x):
        return self.tuberia.predict_proba(x)[:, 1] + self.desvio

    @property
    def fondo(self):
        """El fondo de SHAP, sin filas en el borde: si no, corre la base de todas las filas."""
        x = self.entrenamiento.copy()
        x[20:, 0] = 2000
        return x

    def validacion(self, bordes, normales):
        x = np.zeros((bordes + normales, self.entrenamiento.shape[1]), dtype=np.float32)
        x[:bordes, 0] = self.b
        x[bordes:, 0] = np.where(np.arange(normales) % 2, 0.0, 2000.0)
        return x


@pytest.mark.parametrize("bordes, total", [(1, 60), (1, 50), (4, 200)])
def test_shap_tolera_solo_las_filas_que_el_umbral_en_float32_cambia_de_rama(bordes, total):
    pytest.importorskip("shap")
    m = _ArbolDeBorde()
    r = shap_arboles(m, m.fondo, m.validacion(bordes, total - bordes), "T",
                     maximo=total, fondo=40)
    assert (r["filas_borde_float32"] == bordes).all()
    assert (r["filas"] == total).all()
    assert r.set_index("variable").loc["hora_sin", "shap_absoluto_medio"] > 0


def test_las_filas_lejos_del_umbral_no_son_borde():
    m = _ArbolDeBorde()
    x = m.validacion(2, 38)
    x[2:4, 0] = m.a
    assert _bordes_float32(m.tuberia[-1], x).tolist() == [True] * 2 + [False] * 38


def test_shap_sigue_estricto_fuera_de_los_bordes():
    pytest.importorskip("shap")
    m = _ArbolDeBorde(desvio=1e-3)
    with pytest.raises(ValueError, match="no reconstruye"):
        shap_arboles(m, m.fondo, m.validacion(0, 40), "T", maximo=40, fondo=40)


@pytest.mark.parametrize("bordes, total", [(2, 60), (5, 200), (3, 40)])
def test_shap_no_acepta_mas_del_2_por_ciento_de_bordes(bordes, total):
    pytest.importorskip("shap")
    m = _ArbolDeBorde()
    with pytest.raises(ValueError, match="no reconstruye"):
        shap_arboles(m, m.fondo, m.validacion(bordes, total - bordes), "T",
                     maximo=total, fondo=40)


@pytest.mark.parametrize("en_el_borde", [np.nan, 0.999])
def test_shap_exige_el_puntaje_del_arbol_tambien_en_la_fila_de_borde(en_el_borde):
    pytest.importorskip("shap")
    m = _ArbolDeBorde()
    original = m.puntaje
    m.puntaje = lambda z: np.where(z[:, 0] == m.b, en_el_borde, original(z))
    with pytest.raises(ValueError, match="no reconstruye"):
        shap_arboles(m, m.fondo, m.validacion(1, 49), "T", maximo=50, fondo=40)


def test_shap_sigue_comparando_las_filas_normales_aunque_haya_un_borde(monkeypatch):
    shap = pytest.importorskip("shap")
    original = shap.TreeExplainer

    class Corrido:
        """El mismo explicador, con 1e-3 de más en una variable: SHAP ya no suma el puntaje."""
        def __init__(self, *a, **k):
            self.e = original(*a, **k)

        def __call__(self, x):
            r = self.e(x)
            r.values = r.values.copy()
            r.values[:, 0, 1] += 1e-3
            return r
    monkeypatch.setattr(shap, "TreeExplainer", Corrido)
    m = _ArbolDeBorde()
    with pytest.raises(ValueError, match="no reconstruye"):
        shap_arboles(m, m.fondo, m.validacion(1, 49), "T", maximo=50, fondo=40)


def test_el_2_por_ciento_se_cuenta_sobre_la_muestra_explicada():
    pytest.importorskip("shap")
    m = _ArbolDeBorde()
    x = m.validacion(0, 1000)
    # La muestra de 49 la sortea shap_arboles con la semilla 0: se pone el borde en una de ellas.
    x[np.random.default_rng(0).choice(1000, 49, replace=False)[0], 0] = m.b
    with pytest.raises(ValueError, match="no reconstruye"):
        shap_arboles(m, m.fondo, x, "T", maximo=49, fondo=40)


def test_los_bordes_se_buscan_en_todos_los_arboles_del_bosque():
    from types import SimpleNamespace

    from sklearn.tree import DecisionTreeClassifier
    m = _ArbolDeBorde()
    otro = m.entrenamiento.copy()
    otro[:, 0] = 0
    otro[:20, 1], otro[20:, 1] = 0, 5
    sin_borde = DecisionTreeClassifier(random_state=0).fit(otro, np.repeat([0, 1], 20))
    bosque = SimpleNamespace(estimators_=[sin_borde, m.tuberia[-1]])
    assert _bordes_float32(bosque, m.validacion(1, 9)).tolist() == [True] + [False] * 9


def test_las_filas_de_borde_del_fondo_se_sacan_del_fondo():
    pytest.importorskip("shap")
    m = _ArbolDeBorde()
    fondo = np.zeros((100, m.entrenamiento.shape[1]), dtype=np.float32)
    fondo[:50, 0], fondo[50:, 0] = m.a, 2000
    fondo[0, 0] = m.b
    r = shap_arboles(m, fondo, m.validacion(0, 200), "T", maximo=200, fondo=100)
    assert (r["fondo_borde_float32"] == 1).all()
    assert (r["fondo"] == 99).all()
    assert (r["filas_borde_float32"] == 0).all()


def test_shap_busca_los_bordes_del_fondo_despues_de_escalar():
    pytest.importorskip("shap")
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import FunctionTransformer

    m = _ArbolDeBorde()
    fondo = m.validacion(1, 9) / 2
    escala = FunctionTransformer(lambda x: x * 2).fit(fondo)
    m.tuberia = make_pipeline(escala, m.tuberia[-1])
    r = shap_arboles(m, fondo, m.validacion(0, 10) / 2, "T", maximo=10, fondo=10)
    assert (r["fondo_borde_float32"] == 1).all()
    assert (r["fondo"] == 9).all()


def test_un_fondo_todo_en_el_borde_no_se_explica():
    pytest.importorskip("shap")
    m = _ArbolDeBorde()
    fondo = np.zeros((5, m.entrenamiento.shape[1]), dtype=np.float32)
    fondo[:, 0] = m.b
    with pytest.raises(ValueError, match="fondo"):
        shap_arboles(m, fondo, m.validacion(0, 10), "T", maximo=10, fondo=5)


def test_un_valor_float64_que_redondea_al_borde_es_borde():
    """escala.transform devuelve float64 en producción: sklearn lo pasa a float32 antes de comparar."""
    m = _ArbolDeBorde()
    q = np.zeros((1, m.entrenamiento.shape[1]), dtype=np.float64)
    q[0, 0] = 1000.0001220703127
    assert q[0, 0] > m.b and np.float32(q[0, 0]) == m.b
    assert _bordes_float32(m.tuberia[-1], q).tolist() == [True]


def test_un_umbral_que_cabe_en_float32_no_tiene_bordes():
    from sklearn.tree import DecisionTreeClassifier
    x = np.zeros((40, 3), dtype=np.float32)
    x[:20, 0], x[20:, 0] = 1.0, 3.0
    arbol = DecisionTreeClassifier(random_state=0).fit(x, np.repeat([0, 1], 20))
    assert arbol.tree_.threshold[0] == 2.0
    filas = np.zeros((3, 3), dtype=np.float32)
    filas[:, 0] = [2.0, 1.0, 3.0]
    assert _bordes_float32(arbol, filas).tolist() == [False, False, False]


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
