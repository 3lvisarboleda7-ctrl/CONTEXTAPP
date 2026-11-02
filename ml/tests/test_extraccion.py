from datetime import UTC, datetime

import pandas as pd
import pytest

from contextapp_ml.extraccion import (
    COLUMNAS_HORA,
    CONSULTAS_PC,
    CONSULTAS_SUPABASE,
    a_lima,
    guardar,
    leer,
    normalizar,
)

P = "11111111-1111-1111-1111-111111111111"


def test_utc_pasa_a_hora_de_lima():
    df = pd.DataFrame({"t": [datetime(2026, 10, 13, 2, 0, tzinfo=UTC)]})
    t = a_lima(df, ["t"])["t"].iloc[0]
    assert (t.day, t.hour) == (12, 21)  # issue #17: en UTC el día de Lima se corta a las 19:00


def test_rechaza_horas_sin_zona():
    with pytest.raises(ValueError):
        a_lima(pd.DataFrame({"t": [datetime(2026, 10, 13, 2, 0)]}), ["t"])  # noqa: DTZ001


def test_cada_tabla_se_lee_de_la_base_donde_vive():
    """Plan 2.2 (§8.5): el histórico en la PC, el resto en Supabase."""
    assert set(CONSULTAS_PC) == {"usos", "sesiones", "movimiento"}
    assert set(CONSULTAS_SUPABASE) == {"participantes", "ubicaciones", "simulacros"}
    assert all("from ingesta." in sql for sql in CONSULTAS_PC.values())
    assert all("from public." in sql for sql in CONSULTAS_SUPABASE.values())
    assert set(COLUMNAS_HORA) <= set(CONSULTAS_PC) | set(CONSULTAS_SUPABASE)


def test_una_tabla_vacia_no_rompe_la_extraccion():
    vacia = pd.DataFrame({"t": pd.Series([], dtype=object)})
    assert a_lima(vacia, ["t"]).empty


def test_un_parquet_por_participante_y_se_vuelve_a_leer(tmp_path):
    t = datetime(2026, 10, 28, 15, 0, tzinfo=UTC)
    tablas = {
        "participantes": pd.DataFrame({"participante_id": [P], "codigo": ["P01"]}),
        "ubicaciones": pd.DataFrame(
            {
                "participante_id": [P],
                "evento_id": ["e1"],
                "capturado_en": [t],
                "latitud": [-12.05],
                "longitud": [-77.04],
                "recibido_en": [t],
            }
        ),
    }
    escritos = guardar(normalizar(tablas), tmp_path)
    assert escritos == [tmp_path / "P01" / "ubicaciones.parquet"]
    leido = leer(tmp_path)["ubicaciones"]
    assert leido.loc[0, "codigo"] == "P01"
    assert str(leido["capturado_en"].dt.tz) == "America/Lima"
