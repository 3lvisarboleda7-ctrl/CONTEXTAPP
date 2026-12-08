"""Los siete cuadernos importan esta función; no copian lógica de entrenamiento."""

import json
import os
from datetime import date
from pathlib import Path

import pandas as pd

from contextapp_ml import features
from contextapp_ml.evaluar import evaluar_todos
from contextapp_ml.extraccion import DATOS, leer
from contextapp_ml.limpieza import limpiar
from contextapp_ml.modelos import ALGORITMOS
from contextapp_ml.pipeline import _datos_al_corte, datos_vigentes


def _corte_por_defecto():
    """Sin CONTEXTAPP_DATOS: el corte congelado más reciente de ml/datos (congelar.py).

    Devuelve la carpeta y, si ese corte es preliminar, su fecha (sin ella se
    medirían días que el corte no cubre). Un dataset suelto en ml/datos manda.
    """
    if any(DATOS.glob("*/usos.parquet")):
        return DATOS, None
    registros = sorted(DATOS.glob("corte_*/registro.json"))
    if not registros:
        return DATOS, None
    registro = json.loads(registros[-1].read_text(encoding="utf8"))
    return registros[-1].parent, registro["corte"] if registro.get("preliminar") else None


def evaluar_algoritmo(algoritmo, datos=None, *, exploratorio=None, corte=None):
    """Devuelve solo métricas agregadas por Pxx, algoritmo, escenario y grupo.

    Por defecto aplica M3. Para el ensayo se debe declarar expresamente
    CONTEXTAPP_EXPLORATORIO=1; jamás convierte eventos de prueba en reales.
    En un corte preliminar hace falta su fecha (CONTEXTAPP_CORTE=AAAA-MM-DD).
    Sin `datos` ni CONTEXTAPP_DATOS usa el corte más reciente de ml/datos.
    """
    if algoritmo not in ALGORITMOS:
        raise ValueError("Algoritmo desconocido")
    elegida = datos or os.environ.get("CONTEXTAPP_DATOS")
    ruta, corte_registro = (Path(elegida), None) if elegida else _corte_por_defecto()
    tablas = leer(ruta)
    if "usos" not in tablas:
        raise ValueError("No hay dataset extraído: configura CONTEXTAPP_DATOS con la carpeta privada")
    corte = corte or os.environ.get("CONTEXTAPP_CORTE") or corte_registro
    corte = date.fromisoformat(str(corte)) if corte else None
    tablas = (limpiar(datos_vigentes(tablas)) if corte is None
              else _datos_al_corte(tablas, corte))
    modo = os.environ.get("CONTEXTAPP_EXPLORATORIO") == "1" if exploratorio is None else exploratorio
    partes = [evaluar_todos(tablas, grupo, exploratorio=modo, corte=corte,
                            algoritmos=(algoritmo,))
              for grupo in features.GRUPOS]
    return pd.concat(partes, ignore_index=True)


METRICAS_GRAFICO = (("auc_roc", "AUC-ROC (↑)"), ("eer", "EER (↓)"), ("frr_medio", "FRR medio (↓)"))


def graficar(resultados):
    """Barras T/LT/LTM por métrica y escenario de prueba: media ± desviación entre Pxx.

    Cada escenario va en su propia fila: nunca se promedian entre sí. Sin
    métricas devuelve una figura que lo dice, para que el cuaderno no falle.
    """
    import matplotlib.pyplot as plt

    pruebas = (resultados.dropna(subset=["conjunto"]) if "conjunto" in resultados
               else pd.DataFrame(columns=["conjunto"]))
    pruebas = pruebas[pruebas["conjunto"].astype(str).str.startswith("prueba_")]
    escenarios = sorted(pruebas["conjunto"].unique())
    if not escenarios:
        fig, ax = plt.subplots(figsize=(6, 1.5))
        ax.axis("off")
        ax.text(0.5, 0.5, "Sin métricas de prueba que graficar", ha="center", va="center")
        return fig
    grupos = [g for g in features.GRUPOS if g in set(pruebas["grupo"])]
    fig, ejes = plt.subplots(len(escenarios), len(METRICAS_GRAFICO), squeeze=False,
                             figsize=(4 * len(METRICAS_GRAFICO), 3.2 * len(escenarios)))
    for fila, escenario in zip(ejes, escenarios):
        parte = pruebas[pruebas["conjunto"] == escenario]
        n = parte["codigo"].nunique()
        for ax, (metrica, etiqueta) in zip(fila, METRICAS_GRAFICO):
            valores = pd.to_numeric(parte[metrica], errors="coerce").groupby(parte["grupo"])
            medias = valores.mean().reindex(grupos)
            desviaciones = valores.std().reindex(grupos).fillna(0)
            # Una métrica que no se pudo calcular queda sin barra, no en cero.
            ax.bar(grupos, medias, yerr=desviaciones, capsize=4,
                   color=["#4C78A8", "#F58518", "#54A24B"][:len(grupos)])
            ax.set_ylim(0, 1)
            ax.set_title(f"{escenario} · {etiqueta}\nn = {n} personas", fontsize=10)
    fig.tight_layout()
    return fig
