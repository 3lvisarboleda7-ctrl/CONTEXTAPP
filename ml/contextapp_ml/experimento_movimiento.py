"""M13: ensayo de actividad persistente. No cambia Python/Kotlin de producción."""

import argparse
from bisect import bisect_right
from pathlib import Path

import pandas as pd

from contextapp_ml import features
from contextapp_ml.evaluar import CONJUNTOS_PRUEBA, _movimiento_vacio, metricas, preparar_dueno
from contextapp_ml.extraccion import DATOS, leer
from contextapp_ml.modelos import ALGORITMOS
from contextapp_ml.pipeline import _datos_al_corte, _puntajes, entrenar_candidato
from contextapp_ml.validez import participantes, seleccionar


def actividad_vigente(uso, movimientos):
    """Última entrada no seguida por salida de ese estado, solo hasta el uso."""
    if uso.actividad is not None:
        return uso.actividad
    ultimos = {}
    for m in sorted(movimientos, key=lambda m: m.cambiado_en):
        if m.cambiado_en <= uso.abierta_en:
            ultimos[m.actividad] = m
    vigentes = [m for m in ultimos.values() if m.transicion == "entro"]
    return max(vigentes, key=lambda m: m.cambiado_en).actividad if vigentes else "desconocida"


def variante(preparados, movimiento):
    conjuntos, matrices = preparados
    movs = {}
    for r in movimiento.sort_values("cambiado_en").itertuples():
        movs.setdefault(str(r.participante_id), []).append(features.Movimiento(
            r.cambiado_en.to_pydatetime(), r.actividad, r.transicion, features._nulo(r.velocidad_ms)))
    tiempos = {p: [m.cambiado_en for m in lista] for p, lista in movs.items()}
    indice = len(features.nombres("LT"))
    salida = {}
    for nombre, (x, y) in matrices.items():
        x = x.copy()
        for i, (pid, uso) in enumerate(zip(conjuntos[nombre]["participante_id"].astype(str),
                                          features.a_usos(conjuntos[nombre]), strict=True)):
            lista = movs.get(pid, [])[:bisect_right(tiempos.get(pid, []), uso.abierta_en)]
            actividad = actividad_vigente(uso, lista)
            # Solo los cuatro indicadores de actividad: velocidad, GPS y T no cambian.
            x[i, indice:indice + len(features.ACTIVIDADES)] = [
                float(actividad == a) for a in features.ACTIVIDADES]
        salida[nombre] = x, y.copy()
    return conjuntos, salida


def comparar(tablas, *, corte, codigos=None, exploratorio=False, algoritmos=ALGORITMOS):
    """Reentrena cada alternativa por separado; calibra solo con validación."""
    tablas = _datos_al_corte(tablas, corte)
    informe = seleccionar(participantes(tablas, corte), codigos)
    if not exploratorio:
        informe = informe[informe["valido"]]
    filas = []
    for persona in informe.itertuples():
        actual = preparar_dueno(tablas, persona.participante_id, "LTM")
        persistente = variante(actual, tablas.get("movimiento", _movimiento_vacio()))
        for regla, preparados in [("ventana_30_min", actual), ("estado_sin_salida", persistente)]:
            for algoritmo in algoritmos:
                c = entrenar_candidato("LTM", algoritmo, preparados)
                for conjunto in CONJUNTOS_PRUEBA:
                    x, y = c["matrices"][conjunto]
                    if not len(x) or not (y == 1).any():
                        continue
                    filas.append({"codigo": persona.codigo, "grupo": "LTM",
                                  "algoritmo": algoritmo, "conjunto": conjunto, "regla": regla,
                                  "estado_muestra": "exploratorio" if exploratorio else "validez_plan",
                                  **metricas(y, _puntajes(c["modelo"], x), c["medio"], c["alto"])})
    return pd.DataFrame(filas, columns=["codigo", "grupo", "algoritmo", "conjunto", "regla",
        "estado_muestra", "n_dueno", "n_otros", "auc_roc", "auc_pr", "eer", "far_medio",
        "frr_medio", "far_alto", "frr_alto", "accuracy"])


def main(argv=None):
    from datetime import date

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=DATOS)
    parser.add_argument("--corte", type=date.fromisoformat, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--codigos", nargs="+")
    parser.add_argument("--exploratorio", action="store_true")
    args = parser.parse_args(argv)
    if args.salida.exists():
        parser.error("La salida ya existe; no se pisa un experimento")
    resultado = comparar(leer(args.datos), corte=args.corte, codigos=args.codigos,
                         exploratorio=args.exploratorio)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    resultado.to_csv(args.salida, index=False)
    print(f"{len(resultado)} métricas agregadas. La regla de producción no cambió.")


if __name__ == "__main__":
    main()
