import numpy as np
import pytest

from contextapp_ml.modelos import ALGORITMOS, SUPERVISADOS, UNA_CLASE, crear

rng = np.random.default_rng(0)
DUENO = rng.normal(0, 1, size=(300, 6))
OTROS = rng.normal(3, 1, size=(300, 6))
X = np.vstack([DUENO, OTROS])
Y = np.array([0] * 300 + [1] * 300)


@pytest.mark.parametrize("nombre", ALGORITMOS)
def test_el_puntaje_sube_para_quien_no_es_el_dueno(nombre):
    modelo = crear(nombre).ajustar(X, Y)
    dueno = rng.normal(0, 1, size=(100, 6))
    otro = rng.normal(3, 1, size=(100, 6))
    assert modelo.puntaje(otro).mean() > modelo.puntaje(dueno).mean()
    assert modelo.puntaje(dueno).shape == (100,)


@pytest.mark.parametrize("nombre", UNA_CLASE)
def test_una_clase_no_mira_a_los_impostores(nombre):
    con_impostores = crear(nombre).ajustar(X, Y).puntaje(OTROS[:20])
    solo_dueno = crear(nombre).ajustar(DUENO, np.zeros(300, dtype=int)).puntaje(OTROS[:20])
    np.testing.assert_allclose(con_impostores, solo_dueno, rtol=1e-6)


@pytest.mark.parametrize("nombre", SUPERVISADOS)
def test_supervisado_sin_impostores_avisa(nombre):
    with pytest.raises(ValueError, match="impostores"):
        crear(nombre).ajustar(DUENO, np.zeros(300, dtype=int))


def test_el_escalado_se_ajusta_solo_con_el_entrenamiento():
    modelo = crear("regresion_logistica").ajustar(X, Y)
    escala = modelo.tuberia[0]
    np.testing.assert_allclose(escala.mean_, X.mean(axis=0))
    modelo.puntaje(rng.normal(50, 1, size=(10, 6)))
    np.testing.assert_allclose(escala.mean_, X.mean(axis=0))


def test_mismo_resultado_con_la_misma_semilla():
    a = crear("autoencoder").ajustar(X, Y).puntaje(OTROS[:5])
    b = crear("autoencoder").ajustar(X, Y).puntaje(OTROS[:5])
    np.testing.assert_allclose(a, b)
