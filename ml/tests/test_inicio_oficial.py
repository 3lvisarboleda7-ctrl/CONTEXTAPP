"""El día oficial debe llegar desde el parquet al entrenamiento y al perfil."""
import pandas as pd
import pytest
from conftest import UNI, uso

from contextapp_ml import evaluar, features
from contextapp_ml.conjuntos import armar_conjuntos, asignar_division, inicios_recoleccion
from contextapp_ml.extraccion import guardar, leer, normalizar
from contextapp_ml.limpieza import limpiar

PID = "persona_ficticia"
INICIO = pd.Timestamp("2026-11-03 10:00", tz="America/Lima")


def caso(retraso):
    filas = [uso(PID, INICIO + pd.Timedelta(days=d),
                 recibido_en=INICIO + pd.Timedelta(days=d, seconds=10))
             for d in range(retraso, 30)]
    gps = pd.DataFrame([
        {"participante_id": PID, "capturado_en": INICIO + pd.Timedelta(days=d),
         "latitud": UNI[0], "longitud": UNI[1], "origen": "real", "precision_m": 10.0}
        for d in range(30)
    ])
    gps["recibido_en"] = gps["capturado_en"] + pd.Timedelta(seconds=10)
    return {
        "participantes": pd.DataFrame({"participante_id": [PID], "codigo": ["FICTICIO"],
                                       "inicio_recoleccion": [INICIO]}),
        "usos": pd.DataFrame(filas), "ubicaciones": gps,
    }


@pytest.mark.parametrize("retraso", [0, 2])
def test_evaluador_y_perfil_respetan_el_inicio_del_servidor(tmp_path, monkeypatch, retraso):
    guardar(normalizar(caso(retraso)), tmp_path)
    tablas = limpiar(leer(tmp_path))
    ventanas, gps_perfil = [], []
    matriz_original = features.matriz
    perfil_original = features.construir_perfil

    def observar_matriz(usos, *args, **kwargs):
        ventanas.append(usos["abierta_en"].dt.normalize().tolist())
        return matriz_original(usos, *args, **kwargs)

    def observar_perfil(paradas, puntos):
        gps_perfil.extend(puntos["capturado_en"].dt.normalize().tolist())
        return perfil_original(paradas, puntos)

    monkeypatch.setattr(features, "matriz", observar_matriz)
    monkeypatch.setattr(features, "construir_perfil", observar_perfil)
    # Construye los mismos conjuntos y perfil del evaluador sin entrenar modelos:
    # se comprueban los datos que recibirían, no su rendimiento de autenticación.
    evaluar.evaluar_dueno(tablas, PID, algoritmos=())
    assert [len(v) for v in ventanas[:3]] == [14 - retraso, 7, 9]
    assert min(ventanas[2]) == INICIO.normalize() + pd.Timedelta(days=21)
    assert set(gps_perfil) == set(pd.date_range(INICIO.normalize(), periods=14, freq="D"))


@pytest.mark.parametrize("estado", ["sin_tabla", "sin_columna", "nulo", "sin_fila"])
def test_sin_fecha_oficial_se_conserva_el_respaldo_anterior(estado):
    tablas = caso(2)
    participantes = tablas["participantes"]
    if estado == "sin_tabla":
        participantes = None
    elif estado == "sin_columna":
        participantes = participantes.drop(columns="inicio_recoleccion")
    elif estado == "nulo":
        participantes = participantes.assign(inicio_recoleccion=pd.NaT)
    else:
        participantes = participantes.assign(participante_id="otra_persona")
    esperado = asignar_division(tablas["usos"])
    pd.testing.assert_series_equal(asignar_division(tablas["usos"], participantes), esperado)


def test_fecha_utc_se_convierte_al_dia_de_lima_y_cada_persona_tiene_su_inicio():
    usos = pd.DataFrame([
        uso(PID, INICIO), uso("otra_persona", INICIO),
    ])
    participantes = pd.DataFrame({
        "participante_id": [PID, "otra_persona"],
        # 00:55 UTC del 04/11 es todavía el 03/11 en Lima.
        "inicio_recoleccion": [pd.Timestamp("2026-11-04 00:55Z"),
                               pd.Timestamp("2026-11-05 00:55Z")],
    })
    assert asignar_division(usos, participantes).tolist() == ["entrenamiento", "fuera_de_periodo"]


def test_metadatos_duplicados_se_rechazan_en_vez_de_elegir_una_fecha():
    tablas = caso(0)
    repetidos = pd.concat([tablas["participantes"]] * 2, ignore_index=True)
    with pytest.raises(ValueError, match="duplicados"):
        inicios_recoleccion(tablas["usos"], repetidos)


def test_ningun_registro_anterior_al_inicio_entra_a_conjuntos():
    antes = INICIO - pd.Timedelta(days=1)
    usos = pd.DataFrame([
        uso(PID, antes), uso(PID, INICIO + pd.Timedelta(days=1)),
        uso("otra_persona", INICIO + pd.Timedelta(days=1)),
        uso(PID, antes + pd.Timedelta(minutes=1), origen="simulacro"),
    ])
    participantes = pd.DataFrame({
        "participante_id": [PID, "otra_persona"],
        "inicio_recoleccion": [INICIO, INICIO + pd.Timedelta(days=3)],
    })
    sims = pd.DataFrame({"participante_id": [PID], "escenario": ["A"],
                         "iniciado_en": [antes],
                         "terminado_en": [antes + pd.Timedelta(hours=1)]})
    conjuntos = armar_conjuntos(usos, sims, PID, participantes)
    assert len(conjuntos["entrenamiento"]) == 1
    assert conjuntos["entrenamiento"]["etiqueta"].eq(0).all()
    assert conjuntos["prueba_A"].empty


def test_el_perfil_va_del_inicio_al_16_11_en_hora_de_lima(monkeypatch):
    tablas = caso(0)
    horas = {"antes": "2026-11-02 23:30", "primero": "2026-11-03 10:00", "ultimo": "2026-11-16 20:00",
             "despues": "2026-11-17 00:30"}
    gps = pd.DataFrame([{"participante_id": PID, "capturado_en": pd.Timestamp(h, tz="America/Lima"),
                         "latitud": UNI[0], "longitud": UNI[1], "origen": "real"}
                        for h in horas.values()])
    vistos = []
    original = features.construir_perfil
    monkeypatch.setattr(features, "construir_perfil", lambda paradas, puntos: (
        vistos.extend(puntos["capturado_en"].dt.strftime("%Y-%m-%d %H:%M")), original(paradas, puntos))[1])
    evaluar.perfil_del_dueno(gps, tablas["usos"], PID, tablas["participantes"])
    assert vistos == [horas["primero"], horas["ultimo"]]
