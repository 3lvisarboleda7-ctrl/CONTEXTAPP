"""Saneamiento antes de paradas y variables (Pereira y Sofia 2023; PLAN §9.2).

Ubicación: duplicados, precisión mala y saltos imposibles. Todas las tablas:
eventos con reloj adelantado (issue #17): si el celular dice que algo pasó
después de que llegó al servidor, su reloj está mal y su hora no sirve para
las variables de tiempo.
"""

import numpy as np
import pandas as pd

from contextapp_ml.geo import distancia_m

PRECISION_MAX_M = 100.0
# ~200 km/h. Más rápido entre dos muestras de 15 min no es un viaje, es un error del GPS.
VELOCIDAD_MAX_MS = 55.0
TOLERANCIA_RELOJ_S = 120
SESION_MAX_S = 24 * 3600


def reloj_adelantado(
    df: pd.DataFrame, col_tiempo: str, tolerancia_s: int = TOLERANCIA_RELOJ_S
) -> pd.Series:
    if "recibido_en" not in df:
        return pd.Series(False, index=df.index)
    return df[col_tiempo] > df["recibido_en"] + pd.Timedelta(seconds=tolerancia_s)


def velocidades_ms(lat: np.ndarray, lon: np.ndarray, tiempos: pd.Series) -> np.ndarray:
    """Velocidad implícita desde el punto anterior; NaN en el primero."""
    v = np.full(len(lat), np.nan)
    segundos = (tiempos - tiempos.iloc[0]).dt.total_seconds().to_numpy() if len(tiempos) else []
    for i in range(1, len(lat)):
        dt = segundos[i] - segundos[i - 1]
        d = distancia_m(lat[i - 1], lon[i - 1], lat[i], lon[i])
        v[i] = np.inf if dt <= 0 and d > 0 else (0.0 if dt <= 0 else d / dt)
    return v


def quitar_saltos(puntos: pd.DataFrame, velocidad_max: float = VELOCIDAD_MAX_MS) -> pd.DataFrame:
    """Quita los picos: un punto al que se llega y del que se sale a velocidad imposible.

    Un salto que no vuelve (un viaje rápido de verdad) tiene una sola velocidad
    alta, así que se conserva.
    """
    puntos = puntos.sort_values("capturado_en").reset_index(drop=True)
    if len(puntos) < 3:
        return puntos
    lat, lon = puntos["latitud"].to_numpy(), puntos["longitud"].to_numpy()
    llegada = velocidades_ms(lat, lon, puntos["capturado_en"])
    salida = np.append(llegada[1:], np.nan)
    pico = (llegada > velocidad_max) & (salida > velocidad_max)
    return puntos[~pico].reset_index(drop=True)


def limpiar_ubicaciones(df: pd.DataFrame) -> pd.DataFrame:
    df = df.drop_duplicates(["participante_id", "capturado_en"])
    df = df[~(df["precision_m"] > PRECISION_MAX_M)]
    df = df[~reloj_adelantado(df, "capturado_en")]
    partes = [quitar_saltos(g) for _, g in df.groupby("participante_id", sort=False)]
    if not partes:
        return df.iloc[0:0]
    return pd.concat(partes, ignore_index=True)


def limpiar_sesiones(df: pd.DataFrame) -> pd.DataFrame:
    """Marca `cerrada`; las sesiones sin cierre se conservan, pero su duración no se usa."""
    df = df.drop_duplicates(["participante_id", "sesion_id"]).copy()
    df = df[~reloj_adelantado(df, "iniciada_en")]
    df["cerrada"] = df["terminada_en"].notna() & ~(df["duracion_s"] > SESION_MAX_S)
    return df.reset_index(drop=True)


def limpiar_usos(df: pd.DataFrame) -> pd.DataFrame:
    df = df.drop_duplicates("evento_id")
    df = df[df["categoria"].notna()]
    df = df[~reloj_adelantado(df, "abierta_en")]
    return df.sort_values(["participante_id", "abierta_en"]).reset_index(drop=True)


def limpiar_movimiento(df: pd.DataFrame) -> pd.DataFrame:
    df = df.drop_duplicates("evento_id")
    df = df[~reloj_adelantado(df, "cambiado_en")]
    return df.sort_values(["participante_id", "cambiado_en"]).reset_index(drop=True)


def limpiar(tablas: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    funciones = {
        "ubicaciones": limpiar_ubicaciones,
        "sesiones": limpiar_sesiones,
        "usos": limpiar_usos,
        "movimiento": limpiar_movimiento,
    }
    return {n: funciones[n](df) if n in funciones else df for n, df in tablas.items()}
