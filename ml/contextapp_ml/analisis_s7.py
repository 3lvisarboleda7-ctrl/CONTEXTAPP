"""H1/H2, figuras y diagnósticos M14/M15 sobre agregados, sin decidir el ganador."""

from pathlib import Path

import numpy as np
import pandas as pd

from contextapp_ml.ablacion_h1 import comparar
from contextapp_ml.analisis_h2 import describir
from contextapp_ml.evaluar import metricas


def segmentos(candidato):
    """M14/M15: tasas en críticas y AUC/FAR/FRR con y sin GPS, por escenario.

    Un segmento de una sola clase conserva conteos/FRR o FAR y deja AUC/EER
    ausentes. El GPS no se imputa ni se cambian permisos o variables.
    """
    filas = []
    for conjunto, (x, y) in candidato["matrices"].items():
        if conjunto == "entrenamiento" or not len(x):
            continue
        usos = candidato["conjuntos"][conjunto]
        gps = usos[["latitud", "longitud"]].notna().all(axis=1).to_numpy()
        criticas = usos["es_critica"].to_numpy(dtype=bool)
        s = candidato["modelo"].puntaje(x)
        for nombre, mascara in {"todas": np.ones(len(x), dtype=bool), "criticas": criticas,
                                 "con_gps": gps, "sin_gps": ~gps,
                                 "criticas_con_gps": criticas & gps,
                                 "criticas_sin_gps": criticas & ~gps}.items():
            if not mascara.any():
                continue
            propios = mascara & (y == 0)
            tasa_pin = float(((s[propios] > candidato["medio"]) &
                              (s[propios] <= candidato["alto"])).mean()) if propios.any() else np.nan
            tasa_oculto = float((s[propios] > candidato["alto"]).mean()) if propios.any() else np.nan
            filas.append({"conjunto": conjunto, "segmento": nombre,
                          "tasa_pin_sugerido": tasa_pin, "tasa_oculto_sugerido": tasa_oculto,
                          "dueno_con_gps": int((propios & gps).sum()),
                          **metricas(y[mascara], s[mascara], candidato["medio"], candidato["alto"])})
    return pd.DataFrame(filas)


def generar(resultados, salida, *, perfiles=None, repeticiones=10000):
    """Solo métricas de prueba; cada escenario y algoritmo quedan separados."""
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    pruebas = resultados[resultados["conjunto"].str.startswith("prueba_")].copy()
    h1 = comparar(pruebas, repeticiones=repeticiones)
    h1.to_csv(salida / "h1.csv", index=False)
    if perfiles is not None:
        describir(pruebas, perfiles).to_csv(salida / "h2.csv", index=False)
    _figuras(pruebas, salida)
    return {"comparaciones_h1": len(h1), "h2": "calculado" if perfiles is not None
            else "pendiente_perfiles_autorizados", "interpretacion": "descriptiva"}


def _figuras(pruebas, salida):
    # Agg evita ventanas y no exige un escritorio en el CI.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for conjunto, parte in pruebas.groupby("conjunto"):
        for metrica in ("auc_roc", "eer", "frr_medio"):
            tabla = parte.pivot(index="codigo", columns=["algoritmo", "grupo"], values=metrica)
            medias = tabla.mean().unstack("grupo").dropna(how="all")
            if medias.empty:
                continue
            medias = medias.reindex(columns=[g for g in ("T", "LT", "LTM") if g in medias])
            desviaciones = tabla.std().unstack("grupo").reindex_like(medias).fillna(0)
            fig, ax = plt.subplots(figsize=(10, 4.5))
            medias.plot.bar(ax=ax, yerr=desviaciones, capsize=3)
            ax.set_ylim(0, 1)
            ax.set_ylabel(metrica)
            ax.set_xlabel("Algoritmo")
            estado = (parte["estado_muestra"].iloc[0] if "estado_muestra" in parte
                      else "descriptivo")
            ax.set_title(f"{conjunto} — {estado}; n={parte['codigo'].nunique()} personas")
            fig.tight_layout()
            for extension in ("png", "svg"):
                fig.savefig(salida / f"{conjunto}_{metrica}.{extension}", dpi=150)
            plt.close(fig)
