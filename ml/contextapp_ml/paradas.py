"""Paradas y lugares habituales (PLAN §9.2; Girardini et al.; Wang et al.).

1. Paradas: puntos consecutivos dentro de 65 m de su primer punto durante al
   menos 5 min. La regla del plan de descartar paradas de menos de 120 s queda
   cubierta por ese mínimo.
2. Lugares: DBSCAN sobre los centros de las paradas, en metros reales (haversine).
3. Casa: el lugar con más tiempo entre 20:00 y 04:00 de días hábiles. Trabajo o
   estudio: el que tiene más tiempo entre 09:00 y 17:00, sin contar la casa.

Las horas tienen que venir en America/Lima (`extraccion.py` ya las convierte).
"""

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

from contextapp_ml.geo import RADIO_TIERRA_M, distancia_m

RADIO_M = 65.0
PERMANENCIA_MIN_S = 300
# La captura es cada 15 min: un hueco más largo es celular apagado o sin
# señal, y no se puede afirmar que la persona siguió ahí.
HUECO_MAX_S = 2 * 3600
MIN_PARADAS_POR_LUGAR = 2

VENTANA_CASA = (20, 4)
VENTANA_TRABAJO = (9, 17)

COLUMNAS_PARADA = ["inicio", "fin", "duracion_s", "latitud", "longitud", "n_puntos"]


def detectar_paradas(
    puntos: pd.DataFrame,
    radio_m: float = RADIO_M,
    permanencia_min_s: float = PERMANENCIA_MIN_S,
    hueco_max_s: float = HUECO_MAX_S,
) -> pd.DataFrame:
    """Paradas de un participante a partir de `capturado_en`, `latitud`, `longitud`."""
    puntos = puntos.sort_values("capturado_en").reset_index(drop=True)
    tiempos = list(puntos["capturado_en"])
    lat, lon = puntos["latitud"].to_numpy(), puntos["longitud"].to_numpy()
    paradas, i, n = [], 0, len(puntos)
    while i < n:
        j = i + 1
        while (
            j < n
            and distancia_m(lat[i], lon[i], lat[j], lon[j]) <= radio_m
            and (tiempos[j] - tiempos[j - 1]).total_seconds() <= hueco_max_s
        ):
            j += 1
        duracion = (tiempos[j - 1] - tiempos[i]).total_seconds()
        if duracion >= permanencia_min_s:
            paradas.append(
                (tiempos[i], tiempos[j - 1], duracion, lat[i:j].mean(), lon[i:j].mean(), j - i)
            )
            i = j
        else:
            i += 1
    return pd.DataFrame(paradas, columns=COLUMNAS_PARADA)


def agrupar_lugares(
    paradas: pd.DataFrame, radio_m: float = RADIO_M, min_paradas: int = MIN_PARADAS_POR_LUGAR
) -> pd.DataFrame:
    """Agrega `lugar_id` a cada parada; -1 es una parada que no se repite."""
    paradas = paradas.copy()
    if paradas.empty:
        paradas["lugar_id"] = pd.Series(dtype="int64")
        return paradas
    coords = np.radians(paradas[["latitud", "longitud"]].to_numpy())
    modelo = DBSCAN(
        eps=radio_m / RADIO_TIERRA_M,
        min_samples=min_paradas,
        metric="haversine",
        algorithm="ball_tree",
    )
    paradas["lugar_id"] = modelo.fit_predict(coords)
    return paradas


def segundos_en_ventana(inicio: pd.Timestamp, fin: pd.Timestamp, ventana: tuple[int, int]) -> float:
    """Segundos de [inicio, fin] dentro de la ventana horaria, solo de lunes a viernes.

    Una ventana que cruza la medianoche (20 → 4) pertenece al día en que empieza.
    """
    desde, hasta = ventana
    total = 0.0
    dia = (inicio - pd.Timedelta(days=1)).normalize()
    while dia <= fin.normalize():
        if dia.weekday() < 5:
            a = dia + pd.Timedelta(hours=desde)
            b = (
                dia
                + pd.Timedelta(hours=hasta)
                + (pd.Timedelta(days=1) if hasta <= desde else pd.Timedelta(0))
            )
            solape = (min(fin, b) - max(inicio, a)).total_seconds()
            total += max(0.0, solape)
        dia += pd.Timedelta(days=1)
    return total


def resumir_lugares(paradas: pd.DataFrame) -> pd.DataFrame:
    """Un lugar por fila, con su centro ponderado por tiempo y su tipo (casa, trabajo, otro)."""
    columnas = ["lugar_id", "latitud", "longitud", "tiempo_s", "visitas", "tipo"]
    con_lugar = paradas[paradas["lugar_id"] >= 0]
    if con_lugar.empty:
        return pd.DataFrame(columns=columnas)
    filas = []
    for lugar, g in con_lugar.groupby("lugar_id"):
        peso = g["duracion_s"].to_numpy()
        filas.append(
            {
                "lugar_id": int(lugar),
                "latitud": float(np.average(g["latitud"], weights=peso)),
                "longitud": float(np.average(g["longitud"], weights=peso)),
                "tiempo_s": float(peso.sum()),
                "visitas": len(g),
                "casa_s": sum(
                    segundos_en_ventana(r.inicio, r.fin, VENTANA_CASA) for r in g.itertuples()
                ),
                "trabajo_s": sum(
                    segundos_en_ventana(r.inicio, r.fin, VENTANA_TRABAJO) for r in g.itertuples()
                ),
            }
        )
    lugares = pd.DataFrame(filas)
    lugares["tipo"] = "otro"
    if lugares["casa_s"].max() > 0:
        lugares.loc[lugares["casa_s"].idxmax(), "tipo"] = "casa"
    candidatos = lugares[(lugares["tipo"] != "casa") & (lugares["trabajo_s"] > 0)]
    if not candidatos.empty:
        lugares.loc[candidatos["trabajo_s"].idxmax(), "tipo"] = "trabajo"
    return lugares[columnas]


def lugares_de(ubicaciones: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Paradas (con `lugar_id`) y lugares habituales de un participante."""
    paradas = agrupar_lugares(detectar_paradas(ubicaciones))
    return paradas, resumir_lugares(paradas)
