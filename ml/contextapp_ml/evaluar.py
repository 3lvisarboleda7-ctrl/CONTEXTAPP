"""Entrena, fija umbrales y mide, por participante y por conjunto de prueba (PLAN §9.5–9.7).

- Umbrales con los días de VALIDACIÓN del dueño. El launcher solo evalúa aperturas
  críticas, así que se calibran con las críticas del dueño: nivel medio en el
  percentil 92 y alto en el 95 (`calibrar`). Con menos de `MINIMO_CRITICAS` se
  usan todas sus aperturas, en el 95 y el 99 (`umbrales`). Así el FRR queda
  acotado por diseño.
- FAR: impostores aceptados como dueño (puntaje por debajo del umbral). FRR:
  dueño rechazado. EER, AUC-ROC y AUC-PR no dependen del umbral.
- La accuracy se reporta porque la pide el profesor, pero NO elige el modelo:
  con clases desbalanceadas puede ser alta aunque el modelo falle (PLAN §9.6).

Uso, con el dataset ya extraído en `ml/datos/`:

    uv run python -m contextapp_ml.evaluar --grupo LTM
"""

import argparse
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve

from contextapp_ml import conjuntos as particion
from contextapp_ml import features
from contextapp_ml.conjuntos import armar_conjuntos, inicios_recoleccion
from contextapp_ml.modelos import ALGORITMOS, crear
from contextapp_ml.paradas import lugares_de
from contextapp_ml.validez import participantes as informe_validez
from contextapp_ml.validez import seleccionar as seleccionar_muestra

PERCENTIL_MEDIO = 95
PERCENTIL_ALTO = 99
PERCENTIL_MEDIO_CRITICAS = 92
PERCENTIL_ALTO_CRITICAS = 95
MINIMO_CRITICAS = 50
CONJUNTOS_PRUEBA = ("prueba_cruzados", "prueba_A", "prueba_B")
REPORTES = Path(__file__).resolve().parents[1] / "reportes"


def umbrales(puntajes_dueno: np.ndarray) -> tuple[float, float]:
    if len(puntajes_dueno) == 0:
        raise ValueError("sin días de validación del dueño no se pueden fijar umbrales")
    return (
        float(np.percentile(puntajes_dueno, PERCENTIL_MEDIO)),
        float(np.percentile(puntajes_dueno, PERCENTIL_ALTO)),
    )


def calibrar(puntajes_dueno: np.ndarray, es_critica: np.ndarray) -> tuple[float, float, str]:
    """(medio, alto, calibración) con los puntajes de validación del dueño.

    Lo que el launcher evalúa son las aperturas críticas, y en ellas el dueño
    puntúa más alto: con el P95 de todas, en el corte del 27/11 recibía PIN en el
    11,9 % de sus críticas de validación, por encima del 10 % que exige la regla
    de la sombra. Con el P92 de sus críticas fue el 8,6 %, y es la política
    con menos impostores aceptados entre las que cumplen (HALLAZGOS, 01/12).
    El alto va en el P95 de sus críticas, no en el P98: un modelo que satura
    en 1,0 dejaba el P98 en 1,0, y como ningún puntaje lo supera, el launcher
    nunca ocultaba (M19). Con el P95 se oculta a más impostores y al dueño
    cerca del 5 % de sus críticas; el PIN, que depende del medio, no cambia.
    Con menos de `MINIMO_CRITICAS` el percentil de las críticas es inestable y se
    vuelve a `umbrales`, sobre todas sus aperturas.
    """
    puntajes_dueno = np.asarray(puntajes_dueno)
    es_critica = np.asarray(es_critica, dtype=bool)
    if puntajes_dueno.shape != es_critica.shape:
        raise ValueError("cada puntaje del dueño necesita su marca de crítica")
    propias = puntajes_dueno[es_critica]
    if len(propias) >= MINIMO_CRITICAS:
        return (
            float(np.percentile(propias, PERCENTIL_MEDIO_CRITICAS)),
            float(np.percentile(propias, PERCENTIL_ALTO_CRITICAS)),
            "criticas",
        )
    return (*umbrales(puntajes_dueno), "todas")


def eer(y: np.ndarray, s: np.ndarray) -> float:
    """Tasa donde FAR = FRR, interpolada sobre la curva ROC."""
    fpr, tpr, _ = roc_curve(y, s)
    fnr = 1 - tpr
    diferencia = fnr - fpr
    # La diferencia baja de positiva a negativa. El punto más cercano a cero
    # puede quedar antes del cruce; interpolar con su anterior extrapolaría
    # otro segmento y daría una EER incorrecta.
    i = int(np.flatnonzero(diferencia <= 0)[0])
    if i == 0 or diferencia[i] == 0:
        return float(fpr[i])
    d0, d1 = diferencia[i - 1], diferencia[i]
    t = d0 / (d0 - d1)
    return float(fpr[i - 1] + t * (fpr[i] - fpr[i - 1]))


def far_frr(y: np.ndarray, s: np.ndarray, umbral: float) -> tuple[float, float]:
    """FAR: impostores con puntaje <= umbral. FRR: dueño con puntaje > umbral."""
    y, s = np.asarray(y), np.asarray(s)
    otros, dueno = s[y == 1], s[y == 0]
    far = float((otros <= umbral).mean()) if len(otros) else float("nan")
    frr = float((dueno > umbral).mean()) if len(dueno) else float("nan")
    return far, frr


def metricas(y: np.ndarray, s: np.ndarray, umbral_medio: float, umbral_alto: float) -> dict:
    y, s = np.asarray(y), np.asarray(s)
    far_m, frr_m = far_frr(y, s, umbral_medio)
    far_a, frr_a = far_frr(y, s, umbral_alto)
    dos_clases = len(np.unique(y)) == 2
    return {
        "n_dueno": int((y == 0).sum()),
        "n_otros": int((y == 1).sum()),
        "auc_roc": float(roc_auc_score(y, s)) if dos_clases else float("nan"),
        "auc_pr": float(average_precision_score(y, s)) if dos_clases else float("nan"),
        "eer": eer(y, s) if dos_clases else float("nan"),
        "far_medio": far_m,
        "frr_medio": frr_m,
        "far_alto": far_a,
        "frr_alto": frr_a,
        "accuracy": float(((s > umbral_medio).astype(int) == y).mean()),
    }


def perfil_del_dueno(
    ubicaciones: pd.DataFrame, usos: pd.DataFrame, dueno_id: str,
    participantes: pd.DataFrame | None = None,
):
    """Lugares e historial del dueño, solo con sus días de entrenamiento."""
    dueno_id = str(dueno_id)
    propios = usos[(usos["participante_id"].astype(str) == dueno_id) & (usos["origen"] == "real")]
    puntos = ubicaciones[
        (ubicaciones["participante_id"].astype(str) == dueno_id) & (ubicaciones["origen"] == "real")
    ]
    if propios.empty or puntos.empty:
        return features.PerfilDueno(lugares=(), historial=())
    inicio = inicios_recoleccion(usos, participantes).get(dueno_id, pd.NaT)
    fin = pd.Timestamp(particion.FIN_ENTRENAMIENTO, tz="America/Lima") + pd.Timedelta(days=1)
    puntos = puntos[(puntos["capturado_en"] >= inicio) & (puntos["capturado_en"] < fin)]
    paradas, _ = lugares_de(puntos)
    return features.construir_perfil(paradas, puntos)


def perfil_de(tablas: dict[str, pd.DataFrame], dueno_id: str):
    """El perfil con el que se entrena y que se exporta junto al modelo (#172)."""
    ubicaciones = tablas.get("ubicaciones", _ubicaciones_vacias())
    usos = features.asociar_ubicaciones(tablas["usos"], ubicaciones)
    return perfil_del_dueno(ubicaciones, usos, dueno_id, tablas.get("participantes"))


def preparar_dueno(
    tablas: dict[str, pd.DataFrame],
    dueno_id: str,
    grupo: str = "LTM",
):
    """Conjuntos y matrices compartidos por la evaluación y el pipeline final."""
    ubicaciones = tablas.get("ubicaciones", _ubicaciones_vacias())
    usos = features.asociar_ubicaciones(tablas["usos"], ubicaciones)
    movimiento = tablas.get("movimiento", _movimiento_vacio())
    simulacros = tablas.get("simulacros", _simulacros_vacios())
    participantes = tablas.get("participantes")
    conjuntos = armar_conjuntos(usos, simulacros, dueno_id, participantes)
    perfil = perfil_de(tablas, dueno_id)

    def xy(nombre):
        c = conjuntos[nombre]
        if c.empty:
            return np.empty((0, len(features.nombres(grupo)))), np.empty(0, dtype=int)
        return features.matriz(c, movimiento, perfil, grupo), c["etiqueta"].to_numpy()

    return conjuntos, {nombre: xy(nombre) for nombre in conjuntos}


def evaluar_dueno(
    tablas: dict[str, pd.DataFrame],
    dueno_id: str,
    grupo: str = "LTM",
    algoritmos: tuple[str, ...] = ALGORITMOS,
) -> pd.DataFrame:
    conjuntos, matrices = preparar_dueno(tablas, dueno_id, grupo)
    X_ent, y_ent = matrices["entrenamiento"]
    X_val, y_val = matrices["validacion"]
    criticas = conjuntos["validacion"]["es_critica"].to_numpy(dtype=bool)
    pruebas = {n: matrices[n] for n in CONJUNTOS_PRUEBA}

    filas = []
    for nombre in algoritmos:
        modelo = crear(nombre)
        try:
            modelo.ajustar(X_ent, y_ent)
            u_medio, u_alto, calibracion = calibrar(
                modelo.puntaje(X_val[y_val == 0]), criticas[y_val == 0])
        except ValueError as e:
            filas.append({"algoritmo": nombre, "familia": modelo.familia, "error": str(e)})
            continue
        for conjunto, (X, y) in pruebas.items():
            # Sin eventos de otra persona (p. ej., nadie hizo un simulacro B) no hay nada que medir.
            if not (y == 1).any():
                continue
            filas.append(
                {
                    "algoritmo": nombre,
                    "familia": modelo.familia,
                    "conjunto": conjunto,
                    "umbral_medio": u_medio,
                    "umbral_alto": u_alto,
                    "calibracion": calibracion,
                    **metricas(y, modelo.puntaje(X), u_medio, u_alto),
                }
            )
    resultado = pd.DataFrame(filas)
    resultado.insert(0, "grupo", grupo)
    # Los reportes se versionan: el participante va por su código, nunca por su UUID.
    propios = tablas["usos"][tablas["usos"]["participante_id"].astype(str) == str(dueno_id)]
    codigo = propios["codigo"].iloc[0] if "codigo" in propios and not propios.empty else None
    resultado.insert(0, "codigo", codigo)
    return resultado


def evaluar_todos(
    tablas: dict[str, pd.DataFrame], grupo: str = "LTM", exploratorio: bool = False,
    codigos: list[str] | None = None, corte=None, **kw
) -> pd.DataFrame:
    """Solo dueños válidos por defecto; exploratorio permite ensayos identificados.

    Se conservan las otras cuentas como impostores (PLAN §6.2). La validez
    limita qué dueños entran al reporte y, por tanto, a la media entre personas.
    Con [corte], la validez se mide hasta el día anterior; las tablas ya vienen
    recortadas a él (`pipeline._datos_al_corte`).
    """
    informe = seleccionar_muestra(informe_validez(tablas, corte), codigos)
    ids = informe["participante_id"].tolist()
    if not exploratorio:
        ids = informe.loc[informe["valido"], "participante_id"].tolist()
    partes = [
        evaluar_dueno(tablas, p, grupo, **kw)
        for p in ids
    ]
    resultado = pd.concat(partes, ignore_index=True) if partes else pd.DataFrame(
        columns=["codigo", "grupo", "algoritmo", "familia", "conjunto", "error"]
    )
    resultado["estado_muestra"] = "exploratorio" if exploratorio else "validez_plan"
    return resultado


def resumen(resultados: pd.DataFrame) -> pd.DataFrame:
    """Media ± desviación ENTRE participantes, por algoritmo y conjunto. Nunca mezcla conjuntos."""
    claves = ["grupo", "familia", "algoritmo", "conjunto"]
    columnas = [
        "auc_roc",
        "auc_pr",
        "eer",
        "far_medio",
        "frr_medio",
        "far_alto",
        "frr_alto",
        "accuracy",
    ]
    validos = resultados.dropna(subset=["conjunto"]) if "conjunto" in resultados else pd.DataFrame()
    if validos.empty:
        # Al inicio del estudio puede no haber prueba o validación suficiente.
        # Se conserva el formato del CSV sin inventar métricas ni perder errores.
        indice = pd.MultiIndex.from_arrays([[] for _ in claves], names=claves)
        cabeceras = pd.MultiIndex.from_product([columnas, ["mean", "std"]])
        tabla = pd.DataFrame(index=indice, columns=cabeceras, dtype=float)
        tabla["participantes"] = pd.Series(index=indice, dtype="int64")
        return tabla
    agrupado = validos.groupby(claves)[columnas]
    tabla = agrupado.agg(["mean", "std"])
    tabla["participantes"] = agrupado.size()
    return tabla


def _movimiento_vacio() -> pd.DataFrame:
    return pd.DataFrame(
        columns=["participante_id", "cambiado_en", "actividad", "transicion", "velocidad_ms"]
    ).astype({"cambiado_en": "datetime64[ns, America/Lima]"})


def _simulacros_vacios() -> pd.DataFrame:
    return pd.DataFrame(columns=["participante_id", "escenario", "iniciado_en", "terminado_en"])


def _ubicaciones_vacias() -> pd.DataFrame:
    return pd.DataFrame(
        columns=["participante_id", "capturado_en", "latitud", "longitud", "origen"]
    ).astype({"capturado_en": "datetime64[ns, America/Lima]"})


def main() -> None:
    from contextapp_ml.extraccion import DATOS, leer
    from contextapp_ml.limpieza import limpiar
    from contextapp_ml.pipeline import _datos_al_corte

    parser = argparse.ArgumentParser(description="Evalúa los 6 algoritmos por participante.")
    parser.add_argument("--grupo", choices=list(features.GRUPOS), default="LTM")
    parser.add_argument("--datos", type=Path, default=DATOS)
    parser.add_argument("--salida", type=Path, default=REPORTES)
    parser.add_argument("--exploratorio", action="store_true",
                        help="Incluir dueños sin validez; identifica y separa los reportes")
    parser.add_argument("--codigos", nargs="+",
                        help="Dueños del grupo congelado, por código; el resto sigue como impostores")
    parser.add_argument("--corte", type=date.fromisoformat,
                        help="Fecha del corte: obligatoria en un corte preliminar (AAAA-MM-DD)")
    args = parser.parse_args()

    leidas = leer(args.datos)
    tablas = limpiar(leidas) if args.corte is None else _datos_al_corte(leidas, args.corte)
    informe = seleccionar_muestra(informe_validez(tablas, args.corte), args.codigos)
    resultados = evaluar_todos(tablas, args.grupo, exploratorio=args.exploratorio,
                               codigos=args.codigos, corte=args.corte)
    args.salida.mkdir(parents=True, exist_ok=True)
    prefijo = "exploratorio_" if args.exploratorio else ""
    # Los UUID no se escriben al informe; se usa el código, como en las métricas.
    informe.drop(columns="participante_id").to_csv(
        args.salida / f"{prefijo}validez_{args.grupo}.csv", index=False
    )
    resultados.to_csv(args.salida / f"{prefijo}metricas_{args.grupo}.csv", index=False)
    tabla = resumen(resultados)
    tabla.to_csv(args.salida / f"{prefijo}resumen_{args.grupo}.csv")
    print(f"Dueños válidos: {int(informe['valido'].sum())}/{len(informe)}")
    if args.exploratorio:
        print("EXPLORATORIO: incluye dueños sin validez; no es un resultado final del estudio.")
    if tabla.empty:
        print(
            "Todavía no hay métricas de prueba válidas. Revisa los periodos de datos "
            "y los informes de validez y errores de métricas."
        )
    else:
        print(tabla.round(3).to_string())


if __name__ == "__main__":
    main()
