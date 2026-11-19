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
    if modelo.nombre == "isolation_forest":
        explicador = shap.Explainer(modelo.puntaje, referencia, algorithm="permutation", seed=0)
        explicacion = explicador(x, max_evals=2 * x.shape[1] + 1)
        valores, base = explicacion.values, explicacion.base_values
        metodo = "permutation_shap_puntaje"
    else:
        escala, arbol = modelo.tuberia[0], modelo.tuberia[-1]
        explicador = shap.TreeExplainer(arbol, data=escala.transform(referencia),
                                        feature_perturbation="interventional",
                                        model_output="probability")
        explicacion = explicador(escala.transform(x))
        valores = explicacion.values[:, :, 1]
        base = explicacion.base_values[:, 1]
        metodo = "tree_shap_probabilidad_impostor"
    if valores.shape != x.shape or not np.isfinite(valores).all() or not np.allclose(
        np.asarray(base) + valores.sum(axis=1), modelo.puntaje(x), rtol=1e-5, atol=1e-4
    ):
        raise ValueError("SHAP no reconstruye el puntaje real del modelo")
    importancia = np.abs(valores).mean(axis=0)
    filas = [{"nivel": "variable", "variable": n, "shap_absoluto_medio": float(v)}
             for n, v in zip(features.nombres(grupo), importancia, strict=True)]
    filas += [{"nivel": "bloque", "variable": n,
               "shap_absoluto_medio": float(importancia[indices].sum())}
              for n, indices in bloques(grupo).items()]
    return pd.DataFrame(filas).assign(metodo=metodo, filas=len(x), fondo=len(referencia))
