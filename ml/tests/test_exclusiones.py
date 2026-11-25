import uuid

import pandas as pd
import pytest

from contextapp_ml import exclusiones
from contextapp_ml.conjuntos import asignar_escenario
from contextapp_ml.limpieza import limpiar

ZONA = "America/Lima"


def lima(*textos):
    return pd.to_datetime(list(textos), format="ISO8601").tz_localize(ZONA)


def usos(*filas):
    """Cada fila: (código, hora de Lima)."""
    horas = lima(*(h for _, h in filas))
    return pd.DataFrame({
        "evento_id": range(len(filas)), "participante_id": [f"u-{c}" for c, _ in filas],
        "codigo": [c for c, _ in filas], "abierta_en": horas,
        "recibido_en": horas + pd.Timedelta(minutes=1), "categoria": "banca", "origen": "real",
    })


def quedan(tablas, nombre="usos", columna="abierta_en"):
    df = exclusiones.excluir(tablas)[nombre]
    return list(zip(df["codigo"], df[columna].dt.strftime("%d %H:%M:%S"), strict=True))


def test_quita_el_tramo_de_p02_y_deja_los_bordes():
    t = {"usos": usos(
        ("P02", "2026-11-25 08:43:27"), ("P02", "2026-11-25 08:43:28"),
        ("P02", "2026-11-25 08:45:54"), ("P02", "2026-11-25 08:49:34"),
        ("P02", "2026-11-25 08:49:35"),
    )}
    assert quedan(t) == [("P02", "25 08:43:27"), ("P02", "25 08:49:35")]


def test_de_antes_del_simulacro_solo_quita_el_toque_de_prueba():
    t = {"usos": usos(
        ("P02", "2026-11-25 08:41:52"), ("P02", "2026-11-25 08:41:53.247"),
        ("P02", "2026-11-25 08:41:55"), ("P02", "2026-11-25 08:43:06"),
    )}
    assert quedan(t) == [("P02", "25 08:41:52"), ("P02", "25 08:41:55"), ("P02", "25 08:43:06")]


def test_la_misma_hora_de_otra_persona_u_otro_dia_se_queda():
    filas = [("P04", "2026-11-25 08:45:00"), ("P02", "2026-11-24 08:45:00"),
             ("P02", "2026-11-26 08:45:00"), ("P02", "2026-11-25 20:45:00")]
    assert len(quedan({"usos": usos(*filas)})) == 4


def test_la_hora_en_utc_vale_igual():
    u = usos(("P02", "2026-11-25 08:45:00"), ("P02", "2026-11-25 13:45:00"))
    u["abierta_en"] = u["abierta_en"].dt.tz_convert("UTC")
    assert len(exclusiones.excluir({"usos": u})["usos"]) == 1
    assert exclusiones.excluir({"usos": u})["usos"]["evento_id"].tolist() == [1]


def simulacros(*filas):
    """Cada fila: (código, inicio, fin)."""
    return pd.DataFrame({
        "participante_id": [f"u-{c}" for c, _, _ in filas], "codigo": [c for c, _, _ in filas],
        "escenario": "B", "iniciado_en": lima(*(i for _, i, _ in filas)),
        "terminado_en": lima(*(f for _, _, f in filas)),
    })


def test_quita_el_simulacro_tecnico_de_p04_y_ningun_otro():
    s = simulacros(
        ("P04", "2026-11-25 00:32:11.906646", "2026-11-25 00:33:24"),
        ("P04", "2026-11-25 00:40:00", "2026-11-25 00:45:00"),
        ("P04", "2026-11-25 00:32:10", "2026-11-25 00:33:24"),
        ("P04", "2026-11-25 00:32:13", "2026-11-25 00:33:24"),
        ("P02", "2026-11-25 00:32:11", "2026-11-25 00:33:24"),
        ("P04", "2026-11-26 00:32:11", "2026-11-26 00:33:24"),
    )
    assert quedan({"simulacros": s}, "simulacros", "iniciado_en") == [
        ("P04", "25 00:40:00"), ("P04", "25 00:32:10"), ("P04", "25 00:32:13"),
        ("P02", "25 00:32:11"), ("P04", "26 00:32:11")]


def test_no_se_confunden_las_dos_listas():
    """Un uso en la hora del simulacro técnico se queda, y un simulacro en la del uso, también."""
    t = {"usos": usos(("P04", "2026-11-25 00:32:12")),
         "simulacros": simulacros(("P02", "2026-11-25 08:45:00", "2026-11-25 08:46:00"))}
    s = exclusiones.excluir(t)
    assert (len(s["usos"]), len(s["simulacros"])) == (1, 1)


def test_sin_la_columna_codigo_lo_saca_de_los_metadatos():
    u = usos(("P02", "2026-11-25 08:45:00"), ("P04", "2026-11-25 08:45:00"))
    meta = pd.DataFrame({"participante_id": ["u-P02", "u-P04"], "codigo": ["P02", "P04"]})
    t = {"usos": u.drop(columns="codigo"), "participantes": meta}
    assert exclusiones.excluir(t)["usos"]["participante_id"].tolist() == ["u-P04"]
    # Sin ninguna de las dos no se sabe de quién es: no se quita nada.
    assert len(exclusiones.excluir({"usos": u.drop(columns="codigo")})["usos"]) == 2
    sin = {"usos": u.drop(columns="codigo"), "participantes": meta.drop(columns="codigo")}
    assert len(exclusiones.excluir(sin)["usos"]) == 2


def test_lo_demas_no_se_toca_ni_se_cambian_las_tablas_de_entrada():
    u = usos(("P02", "2026-11-25 08:45:00"))
    otras = {n: pd.DataFrame({"codigo": ["P02"], "x": [1]}) for n in ("ubicaciones", "movimiento",
                                                                       "sesiones", "cobertura")}
    entrada = {"usos": u, **otras}
    s = exclusiones.excluir(entrada)
    assert entrada["usos"] is u and len(u) == 1 and s["usos"].empty
    assert all(s[n] is otras[n] for n in otras)


def test_sin_tablas_o_vacias_no_falla():
    assert exclusiones.excluir({}) == {}
    assert exclusiones.excluir({"usos": pd.DataFrame()})["usos"].empty
    vacia = usos(("P02", "2026-11-25 08:45:00")).iloc[0:0]
    assert exclusiones.excluir({"usos": vacia})["usos"].empty


def test_una_segunda_vez_no_quita_nada_mas():
    t = {"usos": usos(("P02", "2026-11-25 08:45:00"), ("P02", "2026-11-25 09:00:00"))}
    una = exclusiones.excluir(t)
    assert len(exclusiones.excluir(una)["usos"]) == len(una["usos"]) == 1


def test_el_indice_queda_seguido():
    u = usos(("P02", "2026-11-25 08:00:00"), ("P02", "2026-11-25 08:45:00"),
             ("P02", "2026-11-25 09:00:00"))
    assert list(exclusiones.excluir({"usos": u})["usos"].index) == [0, 1]


@pytest.mark.parametrize(("en_usos", "en_meta"), [(uuid.UUID, str), (str, uuid.UUID)])
def test_el_identificador_vale_como_uuid_o_como_texto(en_usos, en_meta):
    quien = "212bb5ec-1590-4d20-9188-000000000000"
    u = usos(("P02", "2026-11-25 08:45:00")).drop(columns="codigo")
    u["participante_id"] = pd.Series([en_usos(quien)], dtype="object")
    meta = pd.DataFrame({"participante_id": pd.Series([en_meta(quien)], dtype="object"),
                         "codigo": ["P02"]})
    assert exclusiones.excluir({"usos": u, "participantes": meta})["usos"].empty


def test_limpiar_lo_aplica():
    t = {"usos": usos(("P02", "2026-11-25 08:45:00"), ("P02", "2026-11-25 09:00:00")),
         "simulacros": simulacros(("P04", "2026-11-25 00:32:11.9", "2026-11-25 00:33:24"))}
    s = limpiar(t)
    assert (len(s["usos"]), len(s["simulacros"])) == (1, 0)


def test_lo_del_simulacro_tecnico_no_entra_a_prueba_b():
    """Sus usos (`origen: simulacro`) quedan sin escenario; con él, tendrían el B."""
    u = usos(("P04", "2026-11-25 00:32:30")).assign(origen="simulacro")
    reales = usos(("P04", "2026-10-30 10:00:00"))  # el 25/11 es su día 27
    todos = pd.concat([u, reales], ignore_index=True)
    t = {"usos": todos, "simulacros": simulacros(
        ("P04", "2026-11-25 00:32:11.9", "2026-11-25 00:33:24"))}
    assert asignar_escenario(todos, t["simulacros"])[0] == "B"
    assert asignar_escenario(todos, exclusiones.excluir(t)["simulacros"]).isna().all()


@pytest.mark.parametrize("tramo", exclusiones.USO_INDUCIDO + exclusiones.SIMULACROS_TECNICOS)
def test_cada_tramo_es_corto_y_dice_por_que(tramo):
    duracion = pd.Timestamp(tramo.hasta) - pd.Timestamp(tramo.desde)
    assert pd.Timedelta(0) < duracion <= pd.Timedelta(hours=1)
    assert len(tramo.motivo) > 20
