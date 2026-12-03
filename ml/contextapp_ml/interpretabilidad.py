"""Importancias agregadas, sin guardar filas, coordenadas ni explicaciones individuales."""

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from contextapp_ml import features


def bloques(grupo):
    nombres = features.nombres(grupo)
    t, lt = len(features.nombres("T")), len(features.nombres("LT"))
    return {k: list(range(a, b)) for k, a, b in
            [("T", 0, t), ("L", t, min(lt, len(nombres))), ("M", lt, len(nombres))] if b > a}


def _matriz(x, grupo):
    x = np.asarray(x, dtype=np.float32)
    if x.ndim != 2 or not len(x) or x.shape[1] != len(features.nombres(grupo)) or not np.isfinite(x).all():
        raise ValueError("Se necesita una matriz finita y no vacía del grupo")
    return x


def _muestra(x, y, maximo, semilla):
    if maximo < 4:
        raise ValueError("La muestra necesita al menos cuatro filas")
    if len(x) <= maximo:
        return x, y
    rng = np.random.default_rng(semilla)
    # Muestreo separado por clase; la selección no usa puntajes ni resultados.
    indices = np.concatenate([rng.choice(np.flatnonzero(y == clase),
                              min(int((y == clase).sum()), maximo // 2), replace=False)
                              for clase in (0, 1)])
    return x[indices], y[indices]


def permutacion(modelo, x, y, grupo, *, repeticiones=5, maximo=1000, semilla=0):
    """Caída de AUC por columna y por bloque permutado conjuntamente, sin reajustar.

    Se usa validación. No implica causalidad; las columnas correlacionadas
    pueden ocultar importancia. La suma de caídas individuales NO es la caída
    del bloque, que se mide aparte conservando sus combinaciones internas.
    """
    if repeticiones < 2:
        raise ValueError("Se necesitan al menos dos permutaciones")
    x = _matriz(x, grupo)
    y = np.asarray(y)
    if y.shape != (len(x),) or set(np.unique(y)) != {0, 1}:
        raise ValueError("AUC necesita etiquetas del dueño y de impostores")
    x, y = _muestra(x, y, maximo, semilla)
    base = float(roc_auc_score(y, modelo.puntaje(x)))
    nombres = features.nombres(grupo)
    columnas = [("variable", nombre, [i]) for i, nombre in enumerate(nombres)]
    columnas += [("bloque", nombre, indices) for nombre, indices in bloques(grupo).items()]
    filas = []
    for nivel, nombre, indices in columnas:
        rng = np.random.default_rng(semilla)
        caidas = []
        for _ in range(repeticiones):
            permutada = x.copy()
            orden = rng.permutation(len(x))
            permutada[:, indices] = x[orden][:, indices]
            caidas.append(base - roc_auc_score(y, modelo.puntaje(permutada)))
        filas.append({"nivel": nivel, "variable": nombre, "auc_base": base,
                      "caida_auc_media": float(np.mean(caidas)),
                      "caida_auc_desviacion": float(np.std(caidas, ddof=1)),
                      "repeticiones": repeticiones, "filas": len(x)})
    return pd.DataFrame(filas)


# TreeSHAP compara con los umbrales redondeados a float32, y sklearn en float64: una fila
# que cae entre los dos sigue otra rama en ese árbol y SHAP explica una predicción un poco
# distinta (03/12: 1 de 500 filas del bosque T, a 6,35e-4). Esas filas se identifican
# recorriendo cada árbol y quedan fuera de la comprobación, que sigue estricta en el resto.
# Si son más del 2 %, algo más está mal y se rechaza.
MAXIMO_BORDES = 0.02


def _bordes_float32(arbol, x):
    """Filas en las que algún nodo de su camino decide distinto con el umbral en float32."""
    x = np.asarray(x, dtype=np.float32)
    bordes = np.zeros(len(x), dtype=bool)
    for estimador in getattr(arbol, "estimators_", [arbol]):
        t = estimador.tree_
        filas, nodos = estimador.decision_path(x).nonzero()
        internos = t.children_left[nodos] != -1
        filas, nodos = filas[internos], nodos[internos]
        valor = x[filas, t.feature[nodos]]
        cambia = (valor.astype(np.float64) <= t.threshold[nodos]) != (
            valor <= t.threshold[nodos].astype(np.float32))
        bordes[filas[cambia]] = True
    return bordes


def shap_arboles(modelo, entrenamiento, validacion, grupo, *, maximo=200, fondo=100):
    """SHAP del puntaje de impostor, con fondo solo de entrenamiento.

    Árbol y bosque supervisados: TreeExplainer en probabilidad de la clase 1.
    Isolation Forest: explicador por permutación sobre puntaje(), porque el
    valor crudo de su árbol no es la escala que expone el modelo de anomalía.
    Solo devuelve medias absolutas; nunca conserva explicaciones por evento.
    """
    if modelo.nombre not in ("arbol", "bosque", "isolation_forest"):
        raise ValueError("SHAP de árboles solo admite arbol, bosque e isolation_forest")
    if maximo < 1 or fondo < 1:
        raise ValueError("El tamaño de muestra y fondo debe ser positivo")
    import shap

    entrenamiento = _matriz(entrenamiento, grupo)
    validacion = _matriz(validacion, grupo)
    rng = np.random.default_rng(0)
    x = validacion[rng.choice(len(validacion), min(maximo, len(validacion)), replace=False)]
    referencia = entrenamiento[rng.choice(len(entrenamiento), min(fondo, len(entrenamiento)),
                                          replace=False)]
    puntaje = np.asarray(modelo.puntaje(x), dtype=float)
    if modelo.nombre == "isolation_forest":
        explicador = shap.Explainer(modelo.puntaje, referencia, algorithm="permutation", seed=0)
        explicacion = explicador(x, max_evals=2 * x.shape[1] + 1)
        valores, base = explicacion.values, explicacion.base_values
        metodo = "permutation_shap_puntaje"
        bordes = np.zeros(len(x), dtype=bool)
        del_arbol = puntaje
        fondo_borde = 0
    else:
        escala, arbol = modelo.tuberia[0], modelo.tuberia[-1]
        # Una fila de borde en el fondo corre la base de SHAP en TODAS las filas explicadas:
        # se saca del fondo (sale del entrenamiento, que es justo de donde salen los umbrales).
        fondo_escalado = escala.transform(referencia)
        limpio = ~_bordes_float32(arbol, fondo_escalado)
        fondo_borde = int((~limpio).sum())
        if not limpio.any():
            raise ValueError("Todo el fondo de SHAP cae en bordes de float32")
        explicador = shap.TreeExplainer(arbol, data=fondo_escalado[limpio],
                                        feature_perturbation="interventional",
                                        model_output="probability")
        escalada = escala.transform(x)
        explicacion = explicador(escalada)
        valores = explicacion.values[:, :, 1]
        base = explicacion.base_values[:, 1]
        metodo = "tree_shap_probabilidad_impostor"
        bordes = _bordes_float32(arbol, escalada)
        # Sin SHAP de por medio: el puntaje del modelo es el del árbol que se explica, en
        # todas las filas, también en las de borde (que solo quedan libres de la suma de SHAP).
        del_arbol = arbol.predict_proba(escalada)[:, 1]
    if (valores.shape != x.shape or not np.isfinite(valores).all()
            or not np.allclose(puntaje, del_arbol, rtol=0, atol=1e-9)
            or bordes.sum() > MAXIMO_BORDES * len(x)
            or not np.allclose((np.asarray(base) + valores.sum(axis=1))[~bordes],
                               puntaje[~bordes], rtol=1e-5, atol=1e-4)):
        raise ValueError("SHAP no reconstruye el puntaje real del modelo")
    importancia = np.abs(valores).mean(axis=0)
    filas = [{"nivel": "variable", "variable": n, "shap_absoluto_medio": float(v)}
             for n, v in zip(features.nombres(grupo), importancia, strict=True)]
    filas += [{"nivel": "bloque", "variable": n,
               "shap_absoluto_medio": float(importancia[indices].sum())}
              for n, indices in bloques(grupo).items()]
    return pd.DataFrame(filas).assign(metodo=metodo, filas=len(x),
                                      fondo=len(referencia) - fondo_borde,
                                      filas_borde_float32=int(bordes.sum()),
                                      fondo_borde_float32=fondo_borde)
