"""Datos inventados para las pruebas. Ningún dato real de participantes entra aquí."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from contextapp_ml import conjuntos as _conjuntos

LIMA = ZoneInfo("America/Lima")
# La de la 0024, antes de que la fixture de abajo la cambie.
APERTURA_REAL = _conjuntos.APERTURA_SIMULACROS
# Lunes 02/11/2026, 00:00 en Lima.
LUNES = datetime(2026, 11, 2, tzinfo=LIMA)

CASA = (-12.0500, -77.0400)
UNI = (-12.0230, -77.0480)

DUENO = "11111111-1111-1111-1111-111111111111"
OTRO = "22222222-2222-2222-2222-222222222222"


def puntos(
    desde: datetime, horas: float, lugar: tuple[float, float], cada_min: int = 15
) -> list[dict]:
    n = int(horas * 60 / cada_min) + 1
    return [
        {
            "capturado_en": desde + timedelta(minutes=cada_min * i),
            "latitud": lugar[0],
            "longitud": lugar[1],
        }
        for i in range(n)
    ]


def semana_tipica(dias: int = 5) -> pd.DataFrame:
    """Noches en casa (20:00–08:00) y días en la UNI (09:00–17:00), de lunes en adelante."""
    filas = []
    for d in range(dias):
        dia = LUNES + timedelta(days=d)
        filas += puntos(dia + timedelta(hours=-4), 12, CASA)
        filas += puntos(dia + timedelta(hours=9), 8, UNI)
    df = pd.DataFrame(filas)
    df["capturado_en"] = pd.to_datetime(df["capturado_en"])
    return df


def uso(participante: str, t: datetime, categoria: str = "mensajeria", **otros) -> dict:
    base = {
        "participante_id": participante,
        "evento_id": f"{participante[:4]}-{t.isoformat()}-{categoria}",
        "sesion_id": otros.pop("sesion_id", f"s-{participante[:4]}-{t:%Y%m%d%H}"),
        "categoria": categoria,
        "es_critica": categoria in ("banca", "billetera", "pagos"),
        "abierta_en": t,
        "duracion_s": 60,
        "posicion_en_sesion": 1,
        "segundos_desde_desbloqueo": 5,
        "categoria_anterior": None,
        "latitud": None,
        "longitud": None,
        "actividad": None,
        "origen": "real",
    }
    base.update(otros)
    return base


@pytest.fixture(autouse=True)
def sin_apertura_de_simulacros(monkeypatch):
    """Como `00_ayudas.sql`: con la apertura del 24/11 (0024), los datos de
    noviembre de estas pruebas no verían la regla de los días 24 a 30. Las
    pruebas de la apertura la ponen de vuelta."""
    monkeypatch.setattr(_conjuntos, "APERTURA_SIMULACROS", date(2099, 12, 31))


@pytest.fixture
def semana():
    return semana_tipica()
