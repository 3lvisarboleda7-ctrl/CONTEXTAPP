"""¿Para qué un modelo? El elegido de cada dueño frente a una regla de solo ubicación.

La regla: «fuera de un lugar habitual del dueño → PIN», con la misma variable
`en_lugar_habitual` del modelo (a 65 m o menos de un lugar de su entrenamiento).
Sin ubicación la regla no sabe dónde está el celular, así que se mide en dos
variantes: pedir PIN («pin») o dejar pasar («acepta»). Para el AUC y la EER, la
regla usa la distancia al lugar habitual más cercano (sin ubicación, el tope en
«pin» y 0 en «acepta»).

Se mide sobre la misma prueba, los mismos dueños y las mismas aperturas que la
corrida. El ganador se vuelve a entrenar con su semilla y, antes de comparar,
tiene que reproducir las métricas de `metricas.csv`. Como el launcher solo
evalúa las aperturas críticas, se mide también con ellas solas. Hay dos cruces
con el mismo FRR, uno en cada sentido, para que ningún punto de operación
favorezca a uno de los dos:
- `far_modelo_a_frr_regla`: los impostores que acepta el modelo si rechaza al
  dueño tanto como la regla;
- `far_regla_a_frr_modelo`: los que acepta la regla, moviendo su radio, si
  rechaza al dueño tanto como el modelo con su umbral medio.
Los dos se interpolan sobre la curva ROC, que es lo que se logra mezclando dos
umbrales vecinos.

Solo escribe agregados por Pxx, dentro de la carpeta privada de la corrida.
Uso, desde ml/, con el corte de esa corrida:

    uv run --locked python -m contextapp_ml.regla_ubicacion \
        --datos datos/corte_2026-12-03 --corrida datos/corridas/ensayo_2026-12-03_shap
"""

import argparse
import json
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve

from contextapp_ml import features, pipeline
from contextapp_ml.congelar import sha256_de, trazabilidad
from contextapp_ml.evaluar import CONJUNTOS_PRUEBA, eer, far_frr, metricas, preparar_dueno
from contextapp_ml.extraccion import DATOS, leer

VARIANTES = ("pin", "acepta")
APERTURAS = ("todas", "criticas")
NOMBRES_LT = features.nombres("LT")
REPRODUCIR = ("n_dueno", "n_otros", "auc_roc", "eer", "far_medio", "frr_medio",
              "far_alto", "frr_alto")
TOLERANCIA = 1e-9
CARPETA = "regla_ubicacion"
COLUMNAS = ["codigo", "grupo", "algoritmo", "conjunto", "aperturas", "variante",
            "n_dueno", "n_otros", "sin_ubicacion_dueno", "sin_ubicacion_otros",
            "auc_modelo", "eer_modelo", "far_modelo", "frr_modelo",
            "auc_regla", "eer_regla", "far_regla", "frr_regla",
            "far_modelo_a_frr_regla", "far_regla_a_frr_modelo"]
METRICAS = COLUMNAS[10:]


def regla(x_lt, variante: str):
    """(pide_pin, puntaje) por apertura. Un puntaje mayor es más raro para el dueño."""
    if variante not in VARIANTES:
        raise ValueError(f"variante desconocida: {variante}")
    x = np.asarray(x_lt, dtype=float)
    if x.ndim != 2 or x.shape[1] != len(NOMBRES_LT):
        raise ValueError("la regla necesita la matriz del grupo LT")
    tiene = x[:, NOMBRES_LT.index("tiene_ubicacion")] == 1
    pin = x[:, NOMBRES_LT.index("en_lugar_habitual")] != 1
    puntaje = x[:, NOMBRES_LT.index("log_distancia_lugar")].copy()
    if variante == "acepta":
        pin &= tiene
        puntaje[~tiene] = 0.0
    return pin, puntaje


def tasas(y, pin) -> tuple[float, float]:
    """FAR: impostores sin PIN. FRR: aperturas del dueño con PIN."""
    y, pin = np.asarray(y), np.asarray(pin, dtype=bool)
    otros, dueno = pin[y == 1], pin[y == 0]
    far = float((~otros).mean()) if len(otros) else float("nan")
    frr = float(dueno.mean()) if len(dueno) else float("nan")
    return far, frr


def far_a_frr(y, puntaje, frr: float) -> float:
    """FAR del puntaje cuando rechaza al dueño en la proporción `frr`.

    En la ROC, el falso positivo es el dueño rechazado (FRR) y el verdadero
    positivo, el impostor detectado (1 − FAR). Con puntajes empatados se toma el
    borde superior de cada salto vertical y se interpola entre los vértices.
    """
    y = np.asarray(y)
    if set(np.unique(y)) != {0, 1} or not np.isfinite(frr):
        return float("nan")
    fpr, tpr, _ = roc_curve(y, puntaje, drop_intermediate=False)
    xs = np.unique(fpr)
    ys = np.array([tpr[fpr == v].max() for v in xs])
    return float(1 - np.interp(frr, xs, ys))


def _reproduce(medidas, s, conjunto, m):
    fila = medidas[(medidas["codigo"] == s.codigo) & (medidas["grupo"] == s.grupo)
                   & (medidas["algoritmo"] == s.algoritmo) & (medidas["conjunto"] == conjunto)]
    if len(fila) != 1:
        raise ValueError(f"{s.codigo} {conjunto}: la corrida no tiene una fila de su ganador")
    fila = fila.iloc[0]
    for k in REPRODUCIR:
        if not np.isclose(float(fila[k]), float(m[k]), rtol=0, atol=TOLERANCIA, equal_nan=True):
            raise ValueError(f"{s.codigo} {conjunto}: el ganador reentrenado no reproduce {k}")


def _medir(y, puntaje, umbral_medio, x_lt):
    """Las filas de las dos variantes; el modelo, con su umbral medio como en `metricas`."""
    filas = []
    far_m, frr_m = far_frr(y, puntaje, umbral_medio)
    auc_m = float(roc_auc_score(y, puntaje))
    eer_m = eer(y, puntaje)
    sin_ubicacion = x_lt[:, NOMBRES_LT.index("tiene_ubicacion")] != 1
    for variante in VARIANTES:
        pin, s_regla = regla(x_lt, variante)
        far_r, frr_r = tasas(y, pin)
        filas.append({
            "variante": variante, "n_dueno": int((y == 0).sum()), "n_otros": int((y == 1).sum()),
            "sin_ubicacion_dueno": float(sin_ubicacion[y == 0].mean()),
            "sin_ubicacion_otros": float(sin_ubicacion[y == 1].mean()),
            "auc_modelo": auc_m, "eer_modelo": eer_m, "far_modelo": far_m, "frr_modelo": frr_m,
            "auc_regla": float(roc_auc_score(y, s_regla)), "eer_regla": eer(y, s_regla),
            "far_regla": far_r, "frr_regla": frr_r,
            "far_modelo_a_frr_regla": far_a_frr(y, puntaje, frr_r),
            "far_regla_a_frr_modelo": far_a_frr(y, s_regla, frr_m),
        })
    return filas


def comparar(tablas, corrida) -> pd.DataFrame:
    """Una fila por dueño, escenario de prueba, aperturas (todas o críticas) y variante."""
    corrida = Path(corrida)
    corte = date.fromisoformat(json.loads(
        (corrida / "corrida.json").read_text(encoding="utf-8"))["corte"])
    seleccion = pd.read_csv(corrida / "seleccion.csv")
    medidas = pd.read_csv(corrida / "metricas.csv")
    tablas = pipeline._datos_al_corte(tablas, corte)
    meta = tablas["participantes"]
    ids = dict(zip(meta["codigo"], meta["participante_id"].astype(str)))
    filas = []
    for s in seleccion.itertuples():
        if s.codigo not in ids:
            raise ValueError(f"{s.codigo} no está en el corte de la corrida")
        ganador = pipeline.entrenar_candidato(
            s.grupo, s.algoritmo, preparar_dueno(tablas, ids[s.codigo], s.grupo))
        conjuntos_lt, matrices_lt = preparar_dueno(tablas, ids[s.codigo], "LT")
        medidos = set()
        for nombre in CONJUNTOS_PRUEBA:
            x, y = ganador["matrices"][nombre]
            if not len(x) or not (y == 1).any():
                continue
            puntaje = pipeline._puntajes(ganador["modelo"], x)
            _reproduce(medidas, s, nombre,
                       metricas(y, puntaje, ganador["medio"], ganador["alto"]))
            medidos.add(nombre)
            x_lt, y_lt = matrices_lt[nombre]
            critica = ganador["conjuntos"][nombre]["es_critica"].to_numpy(dtype=bool)
            if not (np.array_equal(y_lt, y) and np.array_equal(
                    conjuntos_lt[nombre]["es_critica"].to_numpy(dtype=bool), critica)):
                raise ValueError(f"{s.codigo} {nombre}: la regla no ve las mismas aperturas")
            for aperturas, m in (("todas", np.ones(len(y), dtype=bool)), ("criticas", critica)):
                if set(np.unique(y[m])) != {0, 1}:
                    continue
                for f in _medir(y[m], puntaje[m], ganador["medio"], np.asarray(x_lt)[m]):
                    filas.append({"codigo": s.codigo, "grupo": s.grupo, "algoritmo": s.algoritmo,
                                  "conjunto": nombre, "aperturas": aperturas, **f})
        esperados = set(medidas.loc[(medidas["codigo"] == s.codigo)
                                    & (medidas["grupo"] == s.grupo)
                                    & (medidas["algoritmo"] == s.algoritmo)
                                    & medidas["conjunto"].isin(CONJUNTOS_PRUEBA), "conjunto"])
        if medidos != esperados:
            raise ValueError(f"{s.codigo}: los escenarios de prueba no son los de la corrida")
    return pd.DataFrame(filas, columns=COLUMNAS)


def resumen(por_dueno: pd.DataFrame) -> pd.DataFrame:
    """Media y desviación ENTRE dueños; nunca mezcla escenarios, aperturas ni variantes."""
    claves = ["conjunto", "aperturas", "variante"]
    if por_dueno.empty:
        return pd.DataFrame(columns=[*claves, "participantes"])
    agrupado = por_dueno.groupby(claves, sort=True)
    tabla = agrupado[METRICAS].agg(["mean", "std"])
    tabla.columns = [f"{m}_{e}" for m, e in tabla.columns]
    tabla["participantes"] = agrupado.size()
    gana = por_dueno["far_modelo_a_frr_regla"] < por_dueno["far_regla"]
    tabla["modelo_acepta_menos_a_igual_frr"] = gana.groupby(
        [por_dueno[c] for c in claves]).sum().astype(int)
    tabla["modelo_mayor_auc"] = (por_dueno["auc_modelo"] > por_dueno["auc_regla"]).groupby(
        [por_dueno[c] for c in claves]).sum().astype(int)
    return tabla.reset_index()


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
        parser.error(f"Ya existe {destino}; no se pisa una comparación anterior")
    procedencia = trazabilidad()
    if not procedencia["arbol_limpio"]:
        parser.error("Commitea el código antes de comparar para registrar su versión exacta")
    antes = huellas(args.datos)
    if antes != procedencia_corrida.get("datos_sha256"):
        parser.error("Los datos no son los de la corrida (sus huellas no coinciden)")
    tablas = leer(args.datos)
    if huellas(args.datos) != antes:
        parser.error("El dataset cambió mientras se leía; repetir con una copia estable")
    por_dueno = comparar(tablas, corrida)
    if por_dueno.empty:
        parser.error("Ningún ganador tiene un escenario de prueba con impostores: nada que comparar")
    if not por_dueno["codigo"].map(lambda c: bool(re.fullmatch(r"P[0-9]{2,}", str(c)))).all():
        parser.error("Se necesitan códigos Pxx para los reportes")
    destino.mkdir()
    por_dueno.to_csv(destino / "por_dueno.csv", index=False)
    tabla = resumen(por_dueno)
    tabla.to_csv(destino / "resumen.csv", index=False)
    procedencia["corrida"] = corrida.name
    (destino / "procedencia.json").write_text(json.dumps(procedencia, indent=2), encoding="utf-8")
    columnas = ["conjunto", "aperturas", "variante", "participantes", "auc_modelo_mean",
                "auc_regla_mean", "far_modelo_mean", "frr_modelo_mean", "far_regla_mean",
                "frr_regla_mean", "far_modelo_a_frr_regla_mean", "far_regla_a_frr_modelo_mean"]
    print(tabla[columnas].round(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
