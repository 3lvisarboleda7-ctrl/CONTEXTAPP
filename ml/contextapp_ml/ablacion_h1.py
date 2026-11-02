"""H1 sobre métricas ya evaluadas: bootstrap pareado ENTRE participantes.

No remuestrea eventos ni vuelve a entrenar. Nunca mezcla escenarios o algoritmos.
El intervalo percentil es exploratorio y no corrige comparaciones múltiples.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

CLAVES = ["codigo", "algoritmo", "conjunto", "grupo"]
COLUMNAS = ["algoritmo", "conjunto", "base", "comparado", "participantes",
            "delta_auc_media", "ic95_inferior", "ic95_superior", "estado"]


def validar_metricas(metricas):
    requeridas = set(CLAVES + ["auc_roc"])
    if not requeridas.issubset(metricas.columns):
        raise ValueError(f"Faltan columnas: {sorted(requeridas - set(metricas.columns))}")
    tabla = metricas.dropna(subset=CLAVES).copy()
    if tabla.duplicated(CLAVES).any():
        raise ValueError("Hay métricas duplicadas por participante, algoritmo, escenario y grupo")
    tabla["auc_roc"] = pd.to_numeric(tabla["auc_roc"], errors="raise")
    validas = tabla["auc_roc"].notna()
    if not tabla.loc[validas, "auc_roc"].between(0, 1).all():
        raise ValueError("AUC debe estar entre 0 y 1, o ausente")
    return tabla


def comparar(metricas, repeticiones=10000, semilla=20261102, minimo=5):
    """Compara solo pares con AUC finita; cada persona tiene el mismo peso.

    Se requieren cinco pares por defecto para emitir un IC, como resguardo
    operativo, no como garantía de potencia ni regla del plan. Con menos pares
    se devuelve el tamaño y la diferencia descriptiva, sin inventar un IC.
    """
    if repeticiones < 100 or minimo < 2:
        raise ValueError("Usa al menos 100 remuestreos y un mínimo de dos participantes")
    tabla = validar_metricas(metricas)
    filas = []
    for (algoritmo, conjunto), parte in tabla.groupby(["algoritmo", "conjunto"], sort=True):
        ancho = parte.pivot(index="codigo", columns="grupo", values="auc_roc")
        for base, comparado in [("T", "LT"), ("T", "LTM"), ("LT", "LTM")]:
            pares = ancho.reindex(columns=[base, comparado]).dropna().sort_index()
            diferencia = (pares[comparado] - pares[base]).to_numpy(dtype=float)
            n = len(diferencia)
            fila = {"algoritmo": algoritmo, "conjunto": conjunto, "base": base,
                        "comparado": comparado, "participantes": n,
                        "delta_auc_media": float(diferencia.mean()) if n else np.nan,
                        "ic95_inferior": np.nan, "ic95_superior": np.nan,
                        "estado": "pares_insuficientes"}
            if n >= minimo:
                rng = np.random.default_rng(semilla)
                # Lotes acotados: no reservar repeticiones x personas de una vez.
                medias = []
                for inicio in range(0, repeticiones, 256):
                    indices = rng.integers(0, n, (min(256, repeticiones - inicio), n))
                    medias.extend(diferencia[indices].mean(axis=1))
                bajo, alto = np.percentile(medias, [2.5, 97.5])
                fila.update(ic95_inferior=float(bajo), ic95_superior=float(alto),
                            estado="exploratorio")
            filas.append(fila)
    return pd.DataFrame(filas, columns=COLUMNAS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metricas", type=Path, nargs="+", required=True)
    parser.add_argument("--salida", type=Path, default=Path("reportes/ablacion_h1.csv"))
    parser.add_argument("--repeticiones", type=int, default=10000)
    parser.add_argument("--minimo", type=int, default=5)
    args = parser.parse_args()
    metricas = pd.concat([pd.read_csv(p) for p in args.metricas], ignore_index=True)
    resultado = comparar(metricas, args.repeticiones, minimo=args.minimo)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    resultado.to_csv(args.salida, index=False)
    print("H1 exploratoria: no implica causalidad ni confirma la hipótesis por sí sola.")
    print(resultado.to_string(index=False))


if __name__ == "__main__":
    main()
