from datetime import UTC, datetime

import pandas as pd
import pytest

from contextapp_ml.extraccion import (
    COLUMNAS_HORA,
    CONSULTAS_PC,
    CONSULTAS_SUPABASE,
    _sin_retirados,
    a_lima,
    borrar_retirados,
    guardar,
    leer,
    normalizar,
)
from contextapp_ml.limpieza import limpiar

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
    assert set(CONSULTAS_PC) == {"usos", "sesiones", "movimiento", "cobertura"}
    assert set(CONSULTAS_SUPABASE) == {"participantes", "ubicaciones", "simulacros"}
    assert all("from ingesta." in sql for n, sql in CONSULTAS_PC.items() if n != "cobertura")
    assert "from calidad.cobertura_diaria" in CONSULTAS_PC["cobertura"]
    assert "participante as participante_id" in CONSULTAS_PC["cobertura"]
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
    assert escritos == [
        tmp_path / "P01" / "participantes.parquet",
        tmp_path / "P01" / "ubicaciones.parquet",
    ]
    leido = leer(tmp_path)["ubicaciones"]
    assert leido.loc[0, "codigo"] == "P01"
    assert str(leido["capturado_en"].dt.tz) == "America/Lima"


def test_el_dia_1_llega_hasta_limpiar_y_un_nulo_no_rompe(tmp_path):
    """De la extracción al recorte: es lo que hace que P11 cuente desde el 03/11."""
    otro = "22222222-2222-2222-2222-222222222222"
    antes = datetime(2026, 10, 28, 15, 0, tzinfo=UTC)
    despues = datetime(2026, 11, 3, 15, 0, tzinfo=UTC)
    tablas = {
        "participantes": pd.DataFrame(
            {
                "participante_id": [P, otro],
                "codigo": ["P11", "P19"],
                "inicio_recoleccion": [datetime(2026, 11, 4, 0, 55, tzinfo=UTC), None],
            }
        ),
        "usos": pd.DataFrame(
            {
                "participante_id": [P, P, otro],
                "evento_id": ["e1", "e2", "e3"],
                "abierta_en": [antes, despues, antes],
                "categoria": ["redes", "redes", "redes"],
                "recibido_en": [antes, despues, antes],
                "origen": ["real", "real", "real"],
            }
        ),
    }
    guardar(normalizar(tablas), tmp_path)
    limpio = limpiar(leer(tmp_path))["usos"]
    assert set(limpio["evento_id"]) == {"e2", "e3"}, "lo de antes del día 1 se quita; sin día 1, no"


@pytest.mark.parametrize("columna", ["inicio_recoleccion", "retirado_en"])
def test_la_consulta_trae_lo_que_el_recorte_y_el_retiro_necesitan(columna):
    """Sin `inicio_recoleccion`, el recorte se apaga en silencio y nada más falla."""
    assert columna in CONSULTAS_SUPABASE["participantes"]


def _participantes():
    t = datetime(2026, 11, 4, 15, 0, tzinfo=UTC)
    return pd.DataFrame(
        {"participante_id": [P, "otro"], "codigo": ["P01", "P02"], "retirado_en": [t, None]}
    )


def test_borra_la_carpeta_de_quien_se_retiro_y_nada_mas(tmp_path):
    for codigo in ("P01", "P02"):
        (tmp_path / codigo).mkdir()
        (tmp_path / codigo / "usos.parquet").write_bytes(b"x")

    assert borrar_retirados(_participantes(), tmp_path) == ["P01"]

    assert not (tmp_path / "P01").exists()
    assert (tmp_path / "P02" / "usos.parquet").exists()


def test_un_retirado_sin_carpeta_no_es_un_error(tmp_path):
    assert borrar_retirados(_participantes(), tmp_path) == []


def test_lo_de_un_retirado_no_se_vuelve_a_escribir(tmp_path):
    """Si la ingesta aún no procesó el retiro, sus filas siguen en las bases."""
    t = datetime(2026, 10, 28, 15, 0, tzinfo=UTC)
    tablas = {
        "participantes": _participantes(),
        "ubicaciones": pd.DataFrame(
            {
                "participante_id": [P, "otro"],
                "evento_id": ["e1", "e2"],
                "capturado_en": [t, t],
                "recibido_en": [t, t],
            }
        ),
    }
    retirados = _participantes().iloc[[0]]
    escritos = guardar(_sin_retirados(normalizar(tablas), retirados), tmp_path)
    assert escritos == [
        tmp_path / "P02" / "participantes.parquet",
        tmp_path / "P02" / "ubicaciones.parquet",
    ]
    assert not (tmp_path / "P01").exists(), "ni siquiera su fila de participantes"
