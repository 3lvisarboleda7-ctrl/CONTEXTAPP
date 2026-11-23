import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest
from conftest import CASA, LUNES, UNI

from contextapp_ml import features as F
from contextapp_ml.paradas import lugares_de

T = LUNES + timedelta(hours=10, minutes=30)


def un_uso(t=T, **otros) -> F.Uso:
    base = {
        "sesion_id": "s1", "abierta_en": t, "categoria": "banca", "es_critica": True, "posicion_en_sesion": 3,
        "segundos_desde_desbloqueo": 40, "categoria_anterior": "mensajeria", "duracion_s": 90,
        "latitud": UNI[0], "longitud": UNI[1], "actividad": None,
    }  # fmt: skip
    base.update(otros)
    return F.Uso(**base)


@pytest.fixture
def perfil(semana):
    paradas, _ = lugares_de(semana)
    return F.construir_perfil(paradas, semana)


def test_no_fuga_lo_posterior_no_cambia_el_vector(perfil):
    """PLAN §9.2: agregar eventos posteriores a t no cambia las variables en t."""
    actual = un_uso()
    previos = [
        un_uso(
            t=T - timedelta(seconds=40),
            posicion_en_sesion=1,
            categoria="mensajeria",
            es_critica=False,
        ),
        un_uso(t=T - timedelta(seconds=20), posicion_en_sesion=2, categoria="billetera"),
    ]
    movs = [F.Movimiento(T - timedelta(minutes=5), "quieto", "entro", 0.0)]
    antes = F.variables(actual, previos + [actual], movs, perfil)

    futuro_sesion = [
        un_uso(
            t=T + timedelta(seconds=30), posicion_en_sesion=4, categoria="banca", duracion_s=999
        ),
        un_uso(t=T + timedelta(seconds=90), posicion_en_sesion=5, categoria="pagos"),
    ]
    futuro_mov = [F.Movimiento(T + timedelta(minutes=1), "en_vehiculo", "entro", 15.0)]
    despues = F.variables(actual, previos + [actual] + futuro_sesion, movs + futuro_mov, perfil)
    assert despues == antes


def test_no_fuga_la_duracion_propia_no_entra(perfil):
    a = F.variables(un_uso(duracion_s=5), [], [], perfil)
    b = F.variables(un_uso(duracion_s=5000), [], [], perfil)
    assert a == b


def test_el_vector_coincide_con_los_nombres(perfil):
    for modelo in ("T", "LT", "LTM"):
        assert len(F.variables(un_uso(), [], [], perfil, modelo)) == len(F.nombres(modelo))
    assert F.nombres("T") == F.nombres("LTM")[: len(F.nombres("T"))]


def test_ninguna_variable_es_la_identidad_de_la_app():
    assert not [n for n in F.nombres() if "paquete" in n or "hash" in n]


def test_la_hora_sale_en_lima_aunque_venga_en_utc():
    en_utc = datetime(2026, 11, 3, 2, 0, tzinfo=UTC)  # lunes 21:00 en Lima
    hora_sin, hora_cos, *_resto, es_habil = F.variables_tiempo(en_utc)
    assert hora_sin == pytest.approx(math.sin(2 * math.pi * 21 / 24))
    assert hora_cos == pytest.approx(math.cos(2 * math.pi * 21 / 24))
    assert es_habil == 1.0


def test_criticas_y_duracion_anterior_solo_de_la_misma_sesion(perfil):
    previos = [
        un_uso(t=T - timedelta(seconds=40), posicion_en_sesion=1, categoria="billetera", duracion_s=30),
        un_uso(t=T - timedelta(seconds=20), posicion_en_sesion=2, categoria="redes", es_critica=False,
               duracion_s=120),
        un_uso(t=T - timedelta(hours=2), sesion_id="otra", posicion_en_sesion=1, categoria="banca"),
    ]  # fmt: skip
    nombres = F.nombres()
    v = dict(zip(nombres, F.variables(un_uso(), previos, [], perfil)))
    assert v["criticas_en_sesion"] == 2  # billetera + esta banca
    assert v["log_duracion_anterior"] == pytest.approx(math.log1p(120))


def test_ubicacion_en_la_uni_es_un_lugar_habitual(perfil):
    v = dict(zip(F.nombres(), F.variables(un_uso(), [], [], perfil)))
    assert v["tiene_ubicacion"] == 1.0
    assert v["en_lugar_habitual"] == 1.0
    assert v["frecuencia_franja_lugar"] > 0.5  # entre 06:00 y 12:00 el dueño está casi siempre ahí
    lejos = dict(
        zip(F.nombres(), F.variables(un_uso(latitud=-12.2, longitud=-76.9), [], [], perfil))
    )
    assert lejos["en_lugar_habitual"] == 0.0
    assert lejos["log_distancia_knn"] > v["log_distancia_knn"]


def test_sin_ubicacion_usa_valores_fijos(perfil):
    v = dict(zip(F.nombres(), F.variables(un_uso(latitud=None, longitud=None), [], [], perfil)))
    assert v["tiene_ubicacion"] == 0.0
    assert v["log_distancia_lugar"] == pytest.approx(math.log1p(F.DISTANCIA_TOPE_M))


def test_movimiento_vence_a_los_30_minutos(perfil):
    viejo = [F.Movimiento(T - timedelta(minutes=45), "en_vehiculo", "entro", 12.0)]
    v = dict(zip(F.nombres(), F.variables(un_uso(), [], viejo, perfil)))
    assert v["mov_desconocida"] == 1.0
    assert v["velocidad_ms"] == 0.0
    reciente = [replace(viejo[0], cambiado_en=T - timedelta(minutes=10))]
    v = dict(zip(F.nombres(), F.variables(un_uso(), [], reciente, perfil)))
    assert v["mov_en_vehiculo"] == 1.0
    assert v["velocidad_ms"] == 12.0


def test_casa_domina_la_franja_de_madrugada(perfil):
    casa = min(perfil.lugares, key=lambda lugar: abs(lugar.latitud - CASA[0]))
    assert casa.frecuencia_franja[F.franja(2)] == pytest.approx(1.0)


def test_matriz_por_lotes_da_lo_mismo_que_evento_por_evento(perfil):
    usos = pd.DataFrame(
        [
            {"participante_id": "p", "sesion_id": "s1", "abierta_en": T, "categoria": "mensajeria",
                 "es_critica": False, "posicion_en_sesion": 1, "segundos_desde_desbloqueo": 3,
                 "categoria_anterior": None, "duracion_s": 50, "latitud": UNI[0], "longitud": UNI[1], "actividad": None},
            {"participante_id": "p", "sesion_id": "s1", "abierta_en": T + timedelta(seconds=60),
                 "categoria": "banca", "es_critica": True, "posicion_en_sesion": 2, "segundos_desde_desbloqueo": 63,
                 "categoria_anterior": "mensajeria", "duracion_s": 80, "latitud": UNI[0], "longitud": UNI[1],
                 "actividad": "quieto"},
        ]
    )  # fmt: skip
    usos["abierta_en"] = pd.to_datetime(usos["abierta_en"])
    movimiento = pd.DataFrame(
        columns=["participante_id", "cambiado_en", "actividad", "transicion", "velocidad_ms"]
    ).astype({"cambiado_en": "datetime64[ns, America/Lima]"})
    m = F.matriz(usos, movimiento, perfil)
    objetos = F.a_usos(usos)
    assert m.shape == (2, len(F.nombres()))
    assert list(m[1]) == F.variables(objetos[1], objetos, [], perfil)


def _piloto_usos(filas):
    from conftest import DUENO, uso

    return pd.DataFrame([uso(DUENO, T, **fila) for fila in filas])


def _piloto_gps(*filas):
    from conftest import DUENO

    return pd.DataFrame([
        {"participante_id": DUENO, "capturado_en": T - timedelta(minutes=5),
         "latitud": CASA[0], "longitud": CASA[1], "origen": "real", **fila}
        for fila in filas
    ])


def test_asocia_la_ultima_ubicacion_disponible_en_quince_minutos():
    usos = _piloto_usos([{}])
    gps = _piloto_gps(
        {"capturado_en": T - timedelta(minutes=10)},
        {"capturado_en": T - timedelta(minutes=2), "latitud": UNI[0], "longitud": UNI[1]},
    )
    asociado = F.asociar_ubicaciones(usos, gps)
    assert asociado.loc[0, "latitud"] == UNI[0]
    assert asociado.loc[0, "longitud"] == UNI[1]
    assert usos[["latitud", "longitud"]].isna().all().all()


def test_no_asocia_ubicaciones_futuras_ni_mas_antiguas_de_quince_minutos():
    usos = _piloto_usos([{}])
    gps = _piloto_gps(
        {"capturado_en": T - timedelta(minutes=15, seconds=1)},
        {"capturado_en": T + timedelta(seconds=1)},
    )
    assert F.asociar_ubicaciones(usos, gps)[["latitud", "longitud"]].isna().all().all()


def test_asocia_el_limite_exacto_y_respeta_la_ubicacion_que_ya_trae_el_uso():
    usos = _piloto_usos([{}, {"latitud": UNI[0], "longitud": UNI[1]}])
    gps = _piloto_gps({"capturado_en": T - timedelta(minutes=15)})
    asociado = F.asociar_ubicaciones(usos, gps)
    assert asociado["latitud"].tolist() == [CASA[0], UNI[0]]


def test_no_cruza_personas_ni_datos_de_prueba_con_reales():
    from conftest import OTRO

    usos = _piloto_usos([{}])
    gps = _piloto_gps({"participante_id": OTRO}, {"origen": "prueba"})
    assert F.asociar_ubicaciones(usos, gps)[["latitud", "longitud"]].isna().all().all()


def test_asociar_preserva_orden_indices_y_numero_de_usos():
    usos = _piloto_usos([{}, {}])
    usos["abierta_en"] = [T + timedelta(minutes=5), T]
    usos.index = [8, 3]
    gps = _piloto_gps(
        {"capturado_en": T + timedelta(minutes=3), "latitud": UNI[0], "longitud": UNI[1]},
        {"capturado_en": T - timedelta(minutes=2)},
    )
    asociado = F.asociar_ubicaciones(usos, gps)
    assert asociado.index.tolist() == [8, 3]
    assert asociado["latitud"].tolist() == [UNI[0], CASA[0]]


def test_sin_muestras_no_se_inventa_una_ubicacion():
    usos = _piloto_usos([{}])
    gps = _piloto_gps({}).iloc[0:0]
    assert F.asociar_ubicaciones(usos, gps)[["latitud", "longitud"]].isna().all().all()


def test_una_app_posterior_con_la_misma_hora_no_cuenta_como_anterior(perfil):
    """Dos aperturas en el mismo segundo: la posición decide cuál fue primero."""
    actual = un_uso(posicion_en_sesion=2, es_critica=False, categoria="redes")
    posterior = un_uso(posicion_en_sesion=3, es_critica=True, duracion_s=500)
    v = dict(zip(F.nombres(), F.variables(actual, [posterior], [], perfil)))
    assert v["criticas_en_sesion"] == 0.0
    assert v["log_duracion_anterior"] == 0.0


def test_un_lugar_termina_a_los_65_metros(perfil):
    """A unos 200 m de la UNI ya no es el lugar habitual, aunque esté cerca."""
    cerca = dict(
        zip(F.nombres(), F.variables(un_uso(latitud=UNI[0] + 0.0018), [], [], perfil))
    )
    assert cerca["en_lugar_habitual"] == 0.0
    assert cerca["frecuencia_franja_lugar"] == 0.0


def test_es_critica_refleja_la_app_que_se_abre(perfil):
    critica = dict(zip(F.nombres(), F.variables(un_uso(es_critica=True), [], [], perfil)))
    comun = dict(zip(F.nombres(), F.variables(un_uso(es_critica=False), [], [], perfil)))
    assert (critica["es_critica"], comun["es_critica"]) == (1.0, 0.0)


def test_el_perfil_va_con_4_decimales_como_el_servidor(perfil):
    """Es el que viaja al celular (#172): el modelo se entrena con el mismo."""
    coordenadas = [c for lugar in perfil.lugares for c in (lugar.latitud, lugar.longitud)]
    coordenadas += [c for punto in perfil.historial for c in punto]
    assert coordenadas
    assert all(round(c, 4) == c for c in coordenadas)


def test_construir_perfil_redondea_cada_coordenada():
    """Sin depender de la huella de la paridad: con más de 4 decimales en todo."""
    inicio = LUNES + timedelta(hours=9)
    paradas = pd.DataFrame([{"lugar_id": 0, "inicio": inicio, "fin": inicio + timedelta(hours=1),
                             "latitud": -12.050012345, "longitud": -77.040049,
                             "duracion_s": 3600.0}])
    ubicaciones = pd.DataFrame({"latitud": [-12.05001], "longitud": [-77.04004]})
    perfil = F.construir_perfil(paradas, ubicaciones)
    assert [(lugar.latitud, lugar.longitud) for lugar in perfil.lugares] == [(-12.05, -77.04)]
    assert perfil.historial == ((-12.05, -77.04),)
