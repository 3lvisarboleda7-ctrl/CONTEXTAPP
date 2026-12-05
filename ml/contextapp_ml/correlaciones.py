"""Correlación entre las variables del modelo («definan bien sus variables», profesor, 01/12).

Spearman entre las 49 variables (grupo LTM) con las aperturas de entrenamiento de cada
dueño de la corrida: las suyas y las de sus impostores, que es lo que ve su modelo. Se
calcula por dueño y se resume entre dueños con la media, la desviación, el mínimo y el
máximo. Spearman y no Pearson porque muchas variables son binarias, cíclicas o con
colas largas: mide si suben juntas, sin suponer una recta.

Dos variables muy correlacionadas dicen casi lo mismo: por eso la importancia por
permutación se reparte entre ellas, y el aporte de un bloque no es la suma de sus
variables. Una variable constante para un dueño (por ejemplo, una categoría que no
usa) no tiene correlación con él y no entra en su media.

Solo escribe agregados por par de variables, sin Pxx ni filas, dentro de la carpeta
privada de la corrida. Uso, desde ml/, con el corte de esa corrida:

    uv run --locked python -m contextapp_ml.correlaciones \
        --datos datos/corte_2026-12-03 --corrida datos/corridas/ensayo_2026-12-03_shap
"""

import argparse
import json
import warnings
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from contextapp_ml import features, pipeline
from contextapp_ml.congelar import sha256_de, trazabilidad
from contextapp_ml.evaluar import preparar_dueno
from contextapp_ml.extraccion import DATOS, leer

GRUPO = "LTM"
NOMBRES = features.nombres(GRUPO)
CARPETA = "correlaciones"
COLUMNAS = ["variable_a", "variable_b", "rho_media", "rho_desviacion", "rho_min", "rho_max", "duenos"]
# Con menos aperturas, una correlación de rangos no dice nada.
MINIMO_FILAS = 3


def spearman(x: np.ndarray) -> np.ndarray:
    """La matriz de Spearman entre las columnas de x; NaN donde una columna es constante."""
    if len(x) < MINIMO_FILAS:
        return np.full((x.shape[1], x.shape[1]), np.nan)
    rangos = pd.DataFrame(x).rank(method="average").to_numpy(dtype=float)
    with warnings.catch_warnings(), np.errstate(invalid="ignore", divide="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        # Con una sola columna, corrcoef da un escalar: siempre una matriz (probador, 05/12).
        return np.atleast_2d(np.corrcoef(rangos, rowvar=False))


def agregar(matrices: list[np.ndarray], nombres: list[str] = NOMBRES) -> pd.DataFrame:
    """Una fila por par de variables (a antes que b en `nombres`), con su resumen entre dueños.

    Un par sin ningún dueño con correlación (constante en todos) no sale.
    """
    if not matrices:
        return pd.DataFrame(columns=COLUMNAS)
    i, j = np.triu_indices(len(nombres), 1)
    valores = np.stack([m[i, j] for m in matrices])  # dueños × pares
    finitos = np.isfinite(valores)
    n = finitos.sum(axis=0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        tabla = pd.DataFrame({
            "variable_a": np.asarray(nombres)[i], "variable_b": np.asarray(nombres)[j],
            "rho_media": np.nanmean(valores, axis=0),
            # Entre dueños, como el resto del estudio (ddof=1); con uno solo no hay dispersión.
            "rho_desviacion": np.where(n > 1, np.nanstd(valores, axis=0, ddof=1), np.nan),
            "rho_min": np.nanmin(valores, axis=0), "rho_max": np.nanmax(valores, axis=0),
            "duenos": n,
        })
    return tabla[tabla["duenos"] > 0].reset_index(drop=True)


def correlaciones(tablas, corrida) -> pd.DataFrame:
    """La correlación de cada par de variables entre los dueños con modelo en la corrida."""
    corrida = Path(corrida)
    corte = date.fromisoformat(json.loads(
        (corrida / "corrida.json").read_text(encoding="utf-8"))["corte"])
    codigos = sorted(pd.read_csv(corrida / "seleccion.csv")["codigo"].astype(str))
    tablas = pipeline._datos_al_corte(tablas, corte)
    meta = tablas["participantes"]
    ids = dict(zip(meta["codigo"], meta["participante_id"].astype(str)))
    matrices = []
    for codigo in codigos:
        if codigo not in ids:
            raise ValueError(f"{codigo} no está en el corte de la corrida")
        x, _ = preparar_dueno(tablas, ids[codigo], GRUPO)[1]["entrenamiento"]
        matrices.append(spearman(np.asarray(x, dtype=float)))
    return agregar(matrices)


def huellas(datos: Path) -> dict[str, str]:
    return {p.relative_to(datos).as_posix(): sha256_de(p)
            for p in sorted(datos.glob("*/*.parquet"))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--datos", type=Path, required=True)
    parser.add_argument("--corrida", type=Path, required=True)
    args = parser.parse_args(argv)
    corrida = args.corrida.resolve()
    if not corrida.is_relative_to(DATOS.resolve()) and corrida.is_relative_to(
            DATOS.parent.parent.resolve()):
        parser.error("La corrida debe estar en ml/datos/ o fuera del repositorio")
    procedencia_corrida = json.loads((corrida / "procedencia.json").read_text(encoding="utf-8"))
    destino = corrida / CARPETA
    if destino.exists():
        parser.error(f"Ya existe {destino}; no se pisa un cálculo anterior")
    procedencia = trazabilidad()
    if not procedencia["arbol_limpio"]:
        parser.error("Commitea el código antes de calcular para registrar su versión exacta")
    antes = huellas(args.datos)
    if antes != procedencia_corrida.get("datos_sha256"):
        parser.error("Los datos no son los de la corrida (sus huellas no coinciden)")
    tablas = leer(args.datos)
    if huellas(args.datos) != antes:
        parser.error("El dataset cambió mientras se leía; repetir con una copia estable")
    tabla = correlaciones(tablas, corrida)
    if tabla.empty:
        parser.error("Ningún dueño con suficientes aperturas de entrenamiento: nada que calcular")
    if (set(tabla["variable_a"]) | set(tabla["variable_b"])) - set(NOMBRES):
        parser.error("Salió un nombre que no es una variable del modelo")
    destino.mkdir()
    tabla.to_csv(destino / "por_par.csv", index=False)
    procedencia["corrida"] = corrida.name
    (destino / "procedencia.json").write_text(json.dumps(procedencia, indent=2), encoding="utf-8")
    fuertes = tabla[tabla["rho_media"].abs() >= 0.7].sort_values("rho_media", key=abs, ascending=False)
    print(f"{len(tabla)} pares; {len(fuertes)} con |rho| medio >= 0,7")
    print(fuertes.round(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
