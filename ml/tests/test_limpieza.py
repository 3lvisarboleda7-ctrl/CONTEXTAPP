from datetime import timedelta

import pandas as pd
from conftest import LUNES, UNI, puntos

from contextapp_ml.limpieza import limpiar_ubicaciones, limpiar_usos, quitar_saltos


def ubicaciones(filas, **extra):
    d = pd.DataFrame(filas).assign(participante_id="p", precision_m=10.0, **extra)
    d["capturado_en"] = pd.to_datetime(d["capturado_en"])
    d["recibido_en"] = d["capturado_en"] + timedelta(minutes=1)
    return d


def test_quita_un_pico_que_va_y_vuelve():
    filas = puntos(LUNES, 1, UNI)
    filas[2] = {**filas[2], "latitud": UNI[0] + 0.5}  # ~55 km en 15 min, y vuelve
    limpio = quitar_saltos(ubicaciones(filas))
    assert len(limpio) == len(filas) - 1
    assert (limpio["latitud"] == UNI[0]).all()


def test_conserva_un_viaje_rapido_que_no_vuelve():
    filas = puntos(LUNES, 0.5, UNI) + puntos(
        LUNES + timedelta(minutes=45), 0.5, (UNI[0] + 0.5, UNI[1])
    )
    assert len(quitar_saltos(ubicaciones(filas))) == len(filas)


def test_descarta_precision_mala_y_duplicados():
    filas = puntos(LUNES, 1, UNI)
    d = ubicaciones(filas)
    d.loc[1, "precision_m"] = 500.0
    d = pd.concat([d, d.iloc[[0]]], ignore_index=True)
    assert len(limpiar_ubicaciones(d)) == len(filas) - 1


def test_descarta_eventos_con_reloj_adelantado():
    usos = pd.DataFrame(
        {
            "participante_id": ["p", "p"],
            "evento_id": ["a", "b"],
            "categoria": ["redes", "banca"],
            "abierta_en": pd.to_datetime([LUNES, LUNES + timedelta(hours=3)]),
            "recibido_en": pd.to_datetime([LUNES + timedelta(minutes=10)] * 2),
        }
    )
    assert list(limpiar_usos(usos)["evento_id"]) == ["a"]
