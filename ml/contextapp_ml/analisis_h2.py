"""H2 descriptiva sobre perfiles autorizados, separados de las variables del modelo.

Salida privada por defecto. Sin contrastes causales ni códigos individuales;
se omiten celdas con menos de cinco personas con métrica válida.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from contextapp_ml.ablacion_h1 import validar_metricas

CAMPOS = ("rango_edad", "estado_civil", "rango_ingresos")
METRICAS = ("auc_roc", "far_medio", "frr_medio", "eer")
COLUMNAS = ["grupo", "algoritmo", "conjunto", "campo", "valor", "metrica",
            "participantes", "media", "desviacion", "estado"]


def describir(metricas, perfiles, minimo=5):
    if minimo < 5:
        raise ValueError("H2 omite celdas con menos de cinco participantes")
    tabla = validar_metricas(metricas)
    if not set(METRICAS).issubset(tabla.columns):
        raise ValueError("Faltan métricas de H2")
    if not {"codigo", *CAMPOS}.issubset(perfiles.columns):
        raise ValueError("El perfil necesita codigo y los tres campos de control")
    if perfiles["codigo"].isna().any() or perfiles.duplicated("codigo").any():
        raise ValueError("Cada código debe tener un único perfil no nulo")
    for metrica in METRICAS:
        tabla[metrica] = pd.to_numeric(tabla[metrica], errors="raise")
        valores = tabla.loc[tabla[metrica].notna(), metrica]
        if not valores.between(0, 1).all():
            raise ValueError(f"{metrica} debe estar entre 0 y 1, o ausente")
    unida = tabla.merge(perfiles[["codigo", *CAMPOS]], on="codigo", how="left",
                        validate="many_to_one")
    filas = []
    for campo in CAMPOS:
        disponibles = unida[unida[campo].notna() & unida[campo].ne("prefiero_no_responder")]
        for claves, parte in disponibles.groupby(["grupo", "algoritmo", "conjunto", campo]):
            for metrica in METRICAS:
                valores = parte[metrica].dropna().to_numpy(dtype=float)
                if len(valores) < minimo:
                    continue
                grupo, algoritmo, conjunto, valor = claves
                filas.append({"grupo": grupo, "algoritmo": algoritmo, "conjunto": conjunto,
                                  "campo": campo, "valor": valor, "metrica": metrica,
                                  "participantes": len(valores), "media": float(np.mean(valores)),
                                  "desviacion": float(np.std(valores, ddof=1)),
                                  "estado": "descriptivo_no_causal"})
    return pd.DataFrame(filas, columns=COLUMNAS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metricas", type=Path, nargs="+", required=True)
    parser.add_argument("--perfiles", type=Path, required=True,
                        help="CSV privado, con consentimiento vigente; no se consulta la base")
    parser.add_argument("--salida", type=Path, default=Path("datos/analisis_h2/resumen.csv"))
    args = parser.parse_args()
    metricas = pd.concat([pd.read_csv(p) for p in args.metricas], ignore_index=True)
    resultado = describir(metricas, pd.read_csv(args.perfiles))
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    resultado.to_csv(args.salida, index=False)
    print("H2 descriptiva guardada en privado; no se imprimen perfiles ni grupos sensibles.")
    print(f"Celdas publicables para revisión: {len(resultado)}; revisar antes de compartir.")


if __name__ == "__main__":
    main()
