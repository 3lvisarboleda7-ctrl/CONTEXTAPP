"""El bosque de producción debe caber y coincidir también cerca de sus cortes."""

import numpy as np
import pytest

from contextapp_ml.exportar_onnx import exportar
from contextapp_ml.modelos import crear


def _cerca_de_cortes(modelo, x):
    """Tres float32 vecinos de cada frontera, con el resto de una fila que la visita."""
    escala, bosque = modelo.tuberia
    normalizada = escala.transform(x).astype(np.float32)
    consultas = []
    for estimador in bosque.estimators_[:5]:
        camino = estimador.decision_path(normalizada).tocsc()
        for nodo in np.flatnonzero(estimador.tree_.children_left >= 0)[:80]:
            filas = camino.indices[camino.indptr[nodo]:camino.indptr[nodo + 1]]
            if not len(filas):
                continue
            j = estimador.tree_.feature[nodo]
            centro = np.float32(estimador.tree_.threshold[nodo] * escala.scale_[j]
                                + escala.mean_[j])
            for valor in (centro, np.nextafter(centro, np.float32(np.inf)),
                          np.nextafter(centro, np.float32(-np.inf))):
                consulta = x[filas[0]].astype(np.float32)
                consulta[j] = valor
                consultas.append(consulta)
    return np.asarray(consultas, dtype=np.float32)


@pytest.mark.parametrize("grupo,dimension", [("T", 39), ("LT", 44), ("LTM", 49)])
def test_bosque_real_exportable_tambien_en_fronteras(tmp_path, grupo, dimension):
    rng = np.random.default_rng(3)
    x = rng.normal(0, 1, size=(18900, dimension))
    x += rng.normal(0, 0.5, size=(1, dimension))
    y = np.r_[np.zeros(3150), np.ones(15750)].astype(int)
    modelo = crear("bosque").ajustar(x, y)
    # Evita que la inspección del convertidor abra un pool por cada núcleo.
    # Solo cambia el paralelismo, no los árboles ni sus probabilidades.
    modelo.tuberia[-1].n_jobs = 1
    consultas = _cerca_de_cortes(modelo, x)
    assert len(consultas) >= 200
    control = exportar(modelo, tmp_path / "bosque.onnx", consultas, grupo)
    assert control["error_maximo_absoluto"] < 1e-4
    assert control["tamano_bytes"] < 5 * 1024 * 1024
    assert control["familia"] == "random_forest"
