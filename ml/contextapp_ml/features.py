"""Variables T, L y M de cada apertura de app (PLAN §9.2).

Contrato con `mobile/.../inferencia/Features.kt`: el launcher calcula este mismo
vector en el celular, así que el cálculo por evento es Python puro, sin pandas
ni numpy, y en el orden de `nombres()`. Los vectores de `ml/paridad/` comprueban
la inferencia sobre entradas ya calculadas; todavía no verifican que Kotlin
construya las mismas variables desde los eventos.

Dos reglas que no se negocian:
- **Ninguna variable usa la identidad de la app** (paquete ni hash): solo
  categoría y criticidad.
- **Nada posterior al instante de la apertura.** El launcher decide cuando la
  app se abre, así que la duración de esa misma apertura todavía no existe: se
  usa la de la app anterior de la sesión. Las funciones filtran ellas mismas
  lo posterior, para que pasarles historial de más no cambie el resultado.
"""

import math
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from contextapp_ml.geo import distancia_m

ZONA = ZoneInfo("America/Lima")

CATEGORIAS = (
    "banca", "billetera", "pagos", "correo", "autenticador", "mensajeria", "redes",
    "entretenimiento", "productividad", "navegador", "compras", "transporte", "utilidades", "otro",
)  # fmt: skip
ACTIVIDADES = ("quieto", "a_pie", "en_vehiculo", "desconocida")

RADIO_LUGAR_M = 65.0
DISTANCIA_TOPE_M = 50_000.0
K_VECINOS = 5
MOVIMIENTO_VIGENTE_S = 30 * 60
HORAS_POR_FRANJA = 6
N_FRANJAS = 24 // HORAS_POR_FRANJA
# Las coordenadas del perfil del dueño, como en el servidor.
DECIMALES_COORDENADAS = 4


@dataclass(frozen=True)
class Uso:
    sesion_id: str
    abierta_en: datetime
    categoria: str
    es_critica: bool
    posicion_en_sesion: int
    segundos_desde_desbloqueo: int
    categoria_anterior: str | None
    duracion_s: int
    latitud: float | None = None
    longitud: float | None = None
    actividad: str | None = None


@dataclass(frozen=True)
class Movimiento:
    cambiado_en: datetime
    actividad: str
    transicion: str
    velocidad_ms: float | None = None


@dataclass(frozen=True)
class Lugar:
    latitud: float
    longitud: float
    # Fracción del tiempo del dueño en cada franja de 6 h que pasó en este lugar.
    frecuencia_franja: tuple[float, ...]


@dataclass(frozen=True)
class PerfilDueno:
    """Lo que el modelo sabe del dueño. Se arma SOLO con sus días de entrenamiento."""

    lugares: tuple[Lugar, ...]
    historial: tuple[tuple[float, float], ...]


def franja(hora: int) -> int:
    return hora // HORAS_POR_FRANJA


def _nombres_tiempo() -> list[str]:
    return ["hora_sin", "hora_cos", "dia_sin", "dia_cos", "es_habil"]


def _nombres_app() -> list[str]:
    return (
        [f"cat_{c}" for c in CATEGORIAS]
        + ["es_critica", "posicion_en_sesion", "log_segundos_desde_desbloqueo"]
        + [f"ant_{c}" for c in CATEGORIAS]
        + ["ant_ninguna", "criticas_en_sesion", "log_duracion_anterior"]
    )


def _nombres_ubicacion() -> list[str]:
    return [
        "tiene_ubicacion", "en_lugar_habitual", "log_distancia_lugar",
        "frecuencia_franja_lugar", "log_distancia_knn",
    ]  # fmt: skip


def _nombres_movimiento() -> list[str]:
    return [f"mov_{a}" for a in ACTIVIDADES] + ["velocidad_ms"]


GRUPOS = {
    "T": (_nombres_tiempo, _nombres_app),
    "LT": (_nombres_tiempo, _nombres_app, _nombres_ubicacion),
    "LTM": (_nombres_tiempo, _nombres_app, _nombres_ubicacion, _nombres_movimiento),
}


def nombres(modelo: str = "LTM") -> list[str]:
    return [n for grupo in GRUPOS[modelo] for n in grupo()]


def _una_caliente(valor: str | None, opciones: Sequence[str]) -> list[float]:
    return [1.0 if valor == o else 0.0 for o in opciones]


def variables_tiempo(t: datetime) -> list[float]:
    local = t.astimezone(ZONA)
    hora = local.hour + local.minute / 60 + local.second / 3600
    dia = local.weekday()
    return [
        math.sin(2 * math.pi * hora / 24),
        math.cos(2 * math.pi * hora / 24),
        math.sin(2 * math.pi * dia / 7),
        math.cos(2 * math.pi * dia / 7),
        1.0 if dia < 5 else 0.0,
    ]


def variables_app(uso: Uso, previos: Sequence[Uso]) -> list[float]:
    """`previos` puede traer cualquier uso: solo cuentan los anteriores de la misma sesión."""
    anteriores = [
        p
        for p in previos
        if p.sesion_id == uso.sesion_id
        and p.posicion_en_sesion < uso.posicion_en_sesion
        and p.abierta_en <= uso.abierta_en
    ]
    criticas = sum(1 for p in anteriores if p.es_critica) + (1 if uso.es_critica else 0)
    duracion_anterior = (
        max(anteriores, key=lambda p: p.posicion_en_sesion).duracion_s if anteriores else 0
    )
    return (
        _una_caliente(uso.categoria, CATEGORIAS)
        + [
            1.0 if uso.es_critica else 0.0,
            float(uso.posicion_en_sesion),
            math.log1p(max(0, uso.segundos_desde_desbloqueo)),
        ]
        + _una_caliente(uso.categoria_anterior, CATEGORIAS)
        + [
            1.0 if uso.categoria_anterior is None else 0.0,
            float(criticas),
            math.log1p(max(0, duracion_anterior)),
        ]
    )


def variables_ubicacion(uso: Uso, perfil: PerfilDueno) -> list[float]:
    tope = math.log1p(DISTANCIA_TOPE_M)
    if uso.latitud is None or uso.longitud is None:
        return [0.0, 0.0, tope, 0.0, tope]
    lat, lon = uso.latitud, uso.longitud

    cercano, d_lugar = None, DISTANCIA_TOPE_M
    for lugar in perfil.lugares:
        d = distancia_m(lat, lon, lugar.latitud, lugar.longitud)
        if d < d_lugar:
            cercano, d_lugar = lugar, d
    en_lugar = cercano is not None and d_lugar <= RADIO_LUGAR_M
    hora_local = uso.abierta_en.astimezone(ZONA).hour
    frecuencia = cercano.frecuencia_franja[franja(hora_local)] if en_lugar else 0.0

    distancias = sorted(distancia_m(lat, lon, a, b) for a, b in perfil.historial)[:K_VECINOS]
    d_knn = (
        min(DISTANCIA_TOPE_M, sum(distancias) / len(distancias)) if distancias else DISTANCIA_TOPE_M
    )

    return [
        1.0,
        1.0 if en_lugar else 0.0,
        math.log1p(min(d_lugar, DISTANCIA_TOPE_M)),
        frecuencia,
        math.log1p(d_knn),
    ]


def variables_movimiento(uso: Uso, movimientos: Sequence[Movimiento]) -> list[float]:
    """Estado: el del propio evento; si no trae, la última entrada a un estado en los 30 min previos."""
    vigentes = [
        m
        for m in movimientos
        if m.cambiado_en <= uso.abierta_en
        and (uso.abierta_en - m.cambiado_en).total_seconds() <= MOVIMIENTO_VIGENTE_S
    ]
    entradas = [m for m in vigentes if m.transicion == "entro"]
    actividad = uso.actividad
    if actividad is None and entradas:
        actividad = max(entradas, key=lambda m: m.cambiado_en).actividad
    con_velocidad = [m for m in vigentes if m.velocidad_ms is not None]
    velocidad = (
        max(con_velocidad, key=lambda m: m.cambiado_en).velocidad_ms if con_velocidad else 0.0
    )
    return _una_caliente(actividad or "desconocida", ACTIVIDADES) + [float(velocidad)]


def variables(
    uso: Uso,
    previos: Sequence[Uso],
    movimientos: Sequence[Movimiento],
    perfil: PerfilDueno,
    modelo: str = "LTM",
) -> list[float]:
    vector = variables_tiempo(uso.abierta_en) + variables_app(uso, previos)
    if modelo in ("LT", "LTM"):
        vector += variables_ubicacion(uso, perfil)
    if modelo == "LTM":
        vector += variables_movimiento(uso, movimientos)
    return vector


# --- Perfil del dueño y cálculo por lotes (aquí sí pandas: no va al celular) ---


def segundos_por_franja(inicio, fin) -> list[float]:
    """Cuántos segundos de [inicio, fin] caen en cada franja de 6 h, en hora de Lima."""
    import pandas as pd

    inicio, fin = pd.Timestamp(inicio).tz_convert(ZONA), pd.Timestamp(fin).tz_convert(ZONA)
    total = [0.0] * N_FRANJAS
    dia = inicio.normalize()
    while dia <= fin:
        for f in range(N_FRANJAS):
            a = dia + pd.Timedelta(hours=f * HORAS_POR_FRANJA)
            b = a + pd.Timedelta(hours=HORAS_POR_FRANJA)
            total[f] += max(0.0, (min(fin, b) - max(inicio, a)).total_seconds())
        dia += pd.Timedelta(days=1)
    return total


def construir_perfil(paradas, ubicaciones, max_historial: int = 500) -> PerfilDueno:
    """`paradas` (con `lugar_id`, de `paradas.lugares_de`) y `ubicaciones`: SOLO del entrenamiento."""
    import numpy as np

    total = [0.0] * N_FRANJAS
    por_lugar: dict[int, list[float]] = {}
    centros: dict[int, tuple[float, float, float]] = {}
    for p in paradas.itertuples():
        seg = segundos_por_franja(p.inicio, p.fin)
        total = [a + b for a, b in zip(total, seg)]
        if p.lugar_id < 0:
            continue
        acumulado = por_lugar.setdefault(p.lugar_id, [0.0] * N_FRANJAS)
        por_lugar[p.lugar_id] = [a + b for a, b in zip(acumulado, seg)]
        la, lo, w = centros.get(p.lugar_id, (0.0, 0.0, 0.0))
        centros[p.lugar_id] = (
            la + p.latitud * p.duracion_s,
            lo + p.longitud * p.duracion_s,
            w + p.duracion_s,
        )

    # Con los 4 decimales del servidor (numeric(6,4)/(7,4)): es el perfil que
    # viaja al celular (#172), y así el modelo se entrena con el mismo.
    d = DECIMALES_COORDENADAS
    lugares = tuple(
        Lugar(
            latitud=round(centros[i][0] / centros[i][2], d),
            longitud=round(centros[i][1] / centros[i][2], d),
            frecuencia_franja=tuple(s / t if t > 0 else 0.0 for s, t in zip(por_lugar[i], total)),
        )
        for i in sorted(por_lugar)
        if centros[i][2] > 0
    )
    puntos = ubicaciones[["latitud", "longitud"]].dropna().to_numpy()
    if len(puntos) > max_historial:
        puntos = puntos[np.linspace(0, len(puntos) - 1, max_historial).astype(int)]
    return PerfilDueno(lugares=lugares,
                       historial=tuple((round(float(a), d), round(float(b), d)) for a, b in puntos))


def _nulo(v):
    import pandas as pd

    return None if pd.isna(v) else v


def a_usos(df) -> list[Uso]:
    return [
        Uso(
            sesion_id=str(r.sesion_id),
            abierta_en=r.abierta_en.to_pydatetime(),
            categoria=r.categoria,
            es_critica=bool(r.es_critica),
            posicion_en_sesion=int(r.posicion_en_sesion),
            segundos_desde_desbloqueo=int(r.segundos_desde_desbloqueo),
            categoria_anterior=_nulo(r.categoria_anterior),
            duracion_s=int(r.duracion_s),
            latitud=_nulo(getattr(r, "latitud", None)),
            longitud=_nulo(getattr(r, "longitud", None)),
            actividad=_nulo(getattr(r, "actividad", None)),
        )
        for r in df.itertuples()
    ]


def asociar_ubicaciones(usos, ubicaciones, max_edad_s: float = 15 * 60):
    """Completa coordenadas ausentes con el último GPS disponible, nunca futuro.

    Se enlaza por participante y, si existe en ambas tablas, también por origen.
    El GPS debe estar limpio y tener como máximo 15 minutos de antigüedad.
    Se conservan las coordenadas que ya trae el uso, su orden y su índice.
    """
    import numpy as np
    import pandas as pd

    salida = usos.copy()
    for columna in ("latitud", "longitud"):
        if columna not in salida:
            salida[columna] = np.nan
    faltan = salida[["latitud", "longitud"]].isna().any(axis=1)
    if salida.empty or ubicaciones.empty or not faltan.any():
        return salida

    claves = ["participante_id"]
    if "origen" in salida and "origen" in ubicaciones:
        claves.append("origen")
    izquierda = salida[claves + ["abierta_en"]].copy()
    izquierda["_fila"] = np.arange(len(salida))
    izquierda = izquierda.loc[faltan]
    derecha = ubicaciones[claves + ["capturado_en", "latitud", "longitud"]].dropna().copy()
    if derecha.empty:
        return salida
    for clave in claves:
        izquierda[clave] = izquierda[clave].astype(str)
        derecha[clave] = derecha[clave].astype(str)
    derecha = derecha.rename(columns={"latitud": "latitud_gps", "longitud": "longitud_gps"})
    enlaces = pd.merge_asof(
        izquierda.sort_values("abierta_en", kind="stable"),
        derecha.sort_values("capturado_en", kind="stable"),
        left_on="abierta_en",
        right_on="capturado_en",
        by=claves,
        direction="backward",
        tolerance=pd.Timedelta(seconds=max_edad_s),
    )
    salida.iloc[
        enlaces["_fila"].to_numpy(),
        salida.columns.get_indexer(["latitud", "longitud"]),
    ] = enlaces[["latitud_gps", "longitud_gps"]].to_numpy()
    return salida


def matriz(usos, movimiento, perfil: PerfilDueno, modelo: str = "LTM"):
    """Una fila por uso, en el orden de `usos`. Las sesiones y el movimiento son los de
    quien generó cada uso (también el impostor); los lugares, siempre los del dueño."""
    import numpy as np

    sesiones: dict[tuple[str, str], list[Uso]] = {}
    objetos = a_usos(usos)
    participantes = [str(p) for p in usos["participante_id"]]
    for p, u in zip(participantes, objetos):
        sesiones.setdefault((p, u.sesion_id), []).append(u)

    movs: dict[str, list[Movimiento]] = {}
    for r in movimiento.sort_values("cambiado_en").itertuples():
        movs.setdefault(str(r.participante_id), []).append(
            Movimiento(
                r.cambiado_en.to_pydatetime(), r.actividad, r.transicion, _nulo(r.velocidad_ms)
            )
        )
    tiempos = {p: [m.cambiado_en for m in lista] for p, lista in movs.items()}

    filas = []
    for p, u in zip(participantes, objetos):
        lista = movs.get(p, [])
        recientes = lista[: bisect_right(tiempos.get(p, []), u.abierta_en)][-20:]
        filas.append(variables(u, sesiones[(p, u.sesion_id)], recientes, perfil, modelo))
    return np.array(filas, dtype=float).reshape(len(filas), len(nombres(modelo)))
