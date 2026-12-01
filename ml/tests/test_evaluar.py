from datetime import timedelta

import numpy as np
import pandas as pd
import pytest
from conftest import CASA, LUNES, UNI, puntos, uso

from contextapp_ml.evaluar import (
    MINIMO_CRITICAS,
    calibrar,
    eer,
    evaluar_dueno,
    far_frr,
    metricas,
    perfil_del_dueno,
    resumen,
    umbrales,
)

PARTICIPANTES = [
    ("11111111-1111-1111-1111-111111111111", "P01", 8),
    ("22222222-2222-2222-2222-222222222222", "P02", 14),
    ("33333333-3333-3333-3333-333333333333", "P03", 19),
]


def test_far_y_frr_en_el_umbral():
    y = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    s = np.array([0.1, 0.2, 0.3, 0.9, 0.2, 0.7, 0.8, 0.9])
    far, frr = far_frr(y, s, 0.5)
    assert far == 0.25  # un impostor de 4 pasó como dueño
    assert frr == 0.25  # un uso del dueño de 4 fue rechazado


def test_un_puntaje_justo_en_el_umbral_pasa_como_dueno():
    """El límite exacto define el FAR y el FRR: tiene que ser el mismo en todo el proyecto."""
    y = np.array([0, 1])
    s = np.array([0.5, 0.5])
    assert far_frr(y, s, 0.5) == (1.0, 0.0)


def test_el_perfil_del_dueno_no_incluye_las_ubicaciones_de_un_simulacro():
    """El simulacro es la prueba: si entrara al perfil, ese lugar ya sería habitual."""
    pid = "11111111-1111-1111-1111-111111111111"
    inicio = LUNES + timedelta(hours=10)
    usos = pd.DataFrame([uso(pid, inicio)])
    usos["abierta_en"] = pd.to_datetime(usos["abierta_en"])
    filas = [
        {**p, "participante_id": pid, "origen": "real"} for p in puntos(inicio, 2, UNI)
    ] + [
        {**p, "participante_id": pid, "origen": "simulacro"}
        for p in puntos(inicio + timedelta(hours=3), 2, CASA)
    ]
    ubicaciones = pd.DataFrame(filas)
    ubicaciones["capturado_en"] = pd.to_datetime(ubicaciones["capturado_en"])
    perfil = perfil_del_dueno(ubicaciones, usos, pid)
    assert perfil.historial, "tiene que haber historial real"
    assert all(abs(lat - UNI[0]) < 1e-6 for lat, _ in perfil.historial)


def test_eer_cero_si_separa_perfecto_y_medio_si_es_azar():
    y = np.array([0] * 50 + [1] * 50)
    assert eer(y, np.r_[np.zeros(50), np.ones(50)]) == pytest.approx(0.0)
    azar = np.random.default_rng(0).random(20000)
    assert eer(np.r_[np.zeros(10000), np.ones(10000)], azar) == pytest.approx(0.5, abs=0.02)


def test_umbrales_son_percentiles_del_dueno():
    medio, alto = umbrales(np.arange(1, 101, dtype=float))
    assert medio == pytest.approx(95.05)
    assert alto == pytest.approx(99.01)


def test_calibrar_usa_solo_las_criticas_del_dueno_en_p92_y_p95():
    # Las no críticas puntúan muy alto: si entraran al percentil, los umbrales subirían.
    criticas = np.arange(1, 101, dtype=float)
    puntajes = np.r_[criticas, np.full(400, 1e6)]
    marca = np.r_[np.ones(100, bool), np.zeros(400, bool)]
    medio, alto, calibracion = calibrar(puntajes, marca)
    assert calibracion == "criticas"
    assert medio == pytest.approx(np.percentile(criticas, 92)) == pytest.approx(92.08)
    assert alto == pytest.approx(np.percentile(criticas, 95)) == pytest.approx(95.05)


def test_con_un_modelo_saturado_el_alto_queda_por_debajo_del_maximo():
    # M19: el 3 % de las críticas del dueño en 1,0 (un MLP saturado). Con el P98
    # el alto quedaba en 1,0 y ningún puntaje lo superaba: el launcher nunca ocultaba.
    criticas = np.r_[np.linspace(0.0, 0.9, 97), np.ones(3)]
    medio, alto, calibracion = calibrar(criticas, np.ones(100, bool))
    assert calibracion == "criticas"
    assert np.percentile(criticas, 98) == 1.0
    assert medio < alto < 1.0
    assert (criticas > alto).sum() == 5


def test_el_minimo_de_criticas_es_50():
    # El acordado con Juan el 01/12 (P02, el válido con menos, tiene 50).
    assert MINIMO_CRITICAS == 50
    marca = np.zeros(100, bool)
    marca[:49] = True
    assert calibrar(np.arange(100.0), marca)[2] == "todas"
    marca[49] = True
    assert calibrar(np.arange(100.0), marca)[2] == "criticas"


def test_calibrar_cambia_de_politica_justo_en_el_minimo_de_criticas():
    rng = np.random.default_rng(1)
    todas = rng.random(300)
    for n, esperada in ((MINIMO_CRITICAS - 1, "todas"), (MINIMO_CRITICAS, "criticas")):
        marca = np.zeros(300, bool)
        marca[:n] = True
        medio, alto, calibracion = calibrar(todas, marca)
        assert calibracion == esperada
        base = todas if esperada == "todas" else todas[:n]
        pm, pa = (95, 99) if esperada == "todas" else (92, 95)
        assert (medio, alto) == pytest.approx((np.percentile(base, pm), np.percentile(base, pa)))


def test_calibrar_sin_criticas_vuelve_a_todas_y_sin_puntajes_falla():
    medio, alto, calibracion = calibrar(np.arange(1, 101, dtype=float), np.zeros(100, bool))
    assert (medio, alto, calibracion) == (pytest.approx(95.05), pytest.approx(99.01), "todas")
    with pytest.raises(ValueError):
        calibrar(np.array([]), np.array([], bool))
    with pytest.raises(ValueError):
        calibrar(np.arange(3.0), np.ones(2, bool))


def test_accuracy_alta_aunque_el_modelo_no_detecte_a_nadie():
    """Por qué la accuracy no elige el modelo (PLAN §9.6)."""
    y = np.array([0] * 95 + [1] * 5)
    m = metricas(y, np.zeros(100), umbral_medio=0.5, umbral_alto=0.9)
    assert m["accuracy"] == 0.95
    assert m["far_medio"] == 1.0


def dataset(dias: int = 30, semilla: int = 1) -> dict[str, pd.DataFrame]:
    """Tres personas con horas y lugares distintos. P01 tiene un simulacro A de madrugada."""
    rng = np.random.default_rng(semilla)
    usos, ubicaciones = [], []
    for k, (pid, codigo, hora) in enumerate(PARTICIPANTES):
        casa = (CASA[0] + 0.02 * k, CASA[1])
        for d in range(dias):
            dia = LUNES + timedelta(days=d, hours=hora, minutes=int(rng.normal(0, 40)))
            for i, cat in enumerate(("mensajeria", "redes", "banca")):
                t = dia + timedelta(minutes=20 * i + int(rng.integers(0, 10)))
                usos.append(
                    uso(pid, t, cat, codigo=codigo, sesion_id=f"{codigo}-{d}", posicion_en_sesion=i + 1,
                        categoria_anterior=None if i == 0 else "mensajeria",
                        duracion_s=int(rng.integers(20, 300)),
                        segundos_desde_desbloqueo=int(rng.integers(2, 900)),
                        latitud=UNI[0] + rng.normal(0, 0.0002), longitud=UNI[1] + rng.normal(0, 0.0002))
                )  # fmt: skip
            dia = LUNES + timedelta(days=d)
            for p in puntos(dia + timedelta(hours=-4), 12, casa) + puntos(
                dia + timedelta(hours=9), 8, UNI
            ):
                ubicaciones.append({**p, "participante_id": pid, "origen": "real"})
    inicio = LUNES + timedelta(days=28, hours=3)
    for i in range(6):
        usos.append(
            uso(PARTICIPANTES[0][0], inicio + timedelta(minutes=5 * i), "banca", codigo="P01",
                sesion_id="sim", posicion_en_sesion=i + 1, origen="simulacro",
                latitud=-12.2, longitud=-76.9)
        )  # fmt: skip
    tablas = {
        "usos": pd.DataFrame(usos),
        "ubicaciones": pd.DataFrame(ubicaciones),
        "simulacros": pd.DataFrame(
            {
                "participante_id": [PARTICIPANTES[0][0]],
                "escenario": ["A"],
                "iniciado_en": [inicio],
                # 60 min justos: el tope con que la app cierra un simulacro olvidado.
                "terminado_en": [inicio + timedelta(hours=1)],
            }
        ),
    }
    tablas["usos"]["abierta_en"] = pd.to_datetime(tablas["usos"]["abierta_en"])
    tablas["ubicaciones"]["capturado_en"] = pd.to_datetime(tablas["ubicaciones"]["capturado_en"])
    tablas["simulacros"]["iniciado_en"] = pd.to_datetime(tablas["simulacros"]["iniciado_en"])
    tablas["simulacros"]["terminado_en"] = pd.to_datetime(tablas["simulacros"]["terminado_en"])
    return tablas


@pytest.fixture(scope="module")
def resultados():
    return evaluar_dueno(dataset(), PARTICIPANTES[0][0], "LTM")


def test_evalua_los_seis_algoritmos_en_cada_conjunto(resultados):
    assert "error" not in resultados or resultados["error"].isna().all()
    assert set(resultados["conjunto"]) == {"prueba_cruzados", "prueba_A"}  # sin simulacro B
    assert resultados["algoritmo"].nunique() == 7
    assert set(resultados["codigo"]) == {"P01"}
    assert "participante_id" not in resultados


@pytest.fixture(scope="module")
def varias_semillas():
    """Con 7 días de prueba y pocos usos, una sola corrida varía mucho: el FRR del
    autoencoder fue de 0,05 a 0,33 según la semilla (06/11). Se juzga la media."""
    return pd.concat(
        evaluar_dueno(dataset(semilla=s), PARTICIPANTES[0][0], "LTM").assign(semilla=s)
        for s in range(1, 7)
    )


def medias_de_cruzados(resultados: pd.DataFrame) -> pd.DataFrame:
    cruzados = resultados[resultados["conjunto"] == "prueba_cruzados"]
    return cruzados.groupby("algoritmo")[["auc_roc", "far_medio", "frr_medio"]].mean()


def test_con_habitos_distintos_detecta_a_los_impostores(varias_semillas):
    cruzados = medias_de_cruzados(varias_semillas)
    # Isolation Forest corta al azar entre 49 variables y aquí la diferencia está en
    # pocas (la hora): rinde menos, y eso también es un resultado.
    assert (cruzados.drop(index="isolation_forest")["auc_roc"] > 0.9).all(), cruzados["auc_roc"]
    assert cruzados.loc["isolation_forest", "auc_roc"] > 0.7


def test_una_clase_detecta_el_simulacro_de_madrugada(resultados):
    """Los de una clase solo saben cómo es el dueño, así que lo raro se nota. Los
    supervisados pueden fallar aquí: nunca vieron a un impostor a esa hora. Esa
    brecha es un hallazgo que se reporta (PLAN §9.3), no un error que se esconde."""
    a = resultados[resultados["conjunto"] == "prueba_A"].set_index("algoritmo")
    assert (a["n_otros"] == 6).all()
    assert (a.loc[["knn", "isolation_forest", "autoencoder"], "auc_roc"] > 0.9).all(), a["auc_roc"]


def test_umbrales_del_dueno_dejan_pasar_poco_y_rechazan_poco(varias_semillas):
    """Con el umbral en el percentil 95 del dueño en validación, el FRR queda bajo por
    diseño; si el umbral saliera de puntajes de impostores, el FAR se dispararía."""
    cruzados = medias_de_cruzados(varias_semillas)
    claros = cruzados.loc[["regresion_logistica", "bosque", "knn", "autoencoder"]]
    assert (claros["far_medio"] < 0.1).all(), claros["far_medio"]
    assert (claros["frr_medio"] < 0.2).all(), claros["frr_medio"]


def test_el_resumen_no_mezcla_conjuntos(resultados):
    tabla = resumen(resultados)
    assert set(tabla.index.get_level_values("conjunto")) == {"prueba_cruzados", "prueba_A"}
    assert (tabla["participantes"] == 1).all()


@pytest.mark.parametrize(
    "y,s,esperado",
    [
        ([0, 1, 1, 1, 0, 0, 0, 1, 1, 0], list(range(10, 0, -1)), 0.4),
        ([0, 0, 1, 1], [0.0, 0.0, 0.0, 0.0], 0.5),
        ([0, 0, 1, 1], [0.9, 0.8, 0.2, 0.1], 1.0),
    ],
)
def test_eer_interpola_el_segmento_que_cruza_far_y_frr(y, s, esperado):
    # En el primer caso el cruce está en FAR=FRR=0.4, aunque el punto
    # discreto más cercano quede ANTES de ese segmento.
    assert eer(np.array(y), np.array(s)) == pytest.approx(esperado)


@pytest.mark.parametrize(
    "resultados",
    [
        pd.DataFrame(),
        pd.DataFrame([{"codigo": "P01", "grupo": "T", "algoritmo": "knn",
                       "familia": "una_clase", "error": "sin validación"}]),
    ],
)
def test_resumen_sin_metricas_validas_conserva_las_cabeceras(resultados):
    tabla = resumen(resultados)
    assert tabla.empty
    assert tabla.index.names == ["grupo", "familia", "algoritmo", "conjunto"]
    assert ("auc_roc", "mean") in tabla.columns
    assert ("participantes", "") in tabla.columns


def test_resumen_excluye_errores_sin_borrar_resultados_validos(resultados):
    error = pd.DataFrame([{
        "codigo": "P02", "grupo": "LTM", "algoritmo": "knn",
        "familia": "una_clase", "error": "sin validación",
    }])
    esperado = resumen(resultados)
    pd.testing.assert_frame_equal(resumen(pd.concat([resultados, error], ignore_index=True)), esperado)


def test_evaluar_enlaza_gps_separado_antes_de_calcular_variables(monkeypatch):
    from contextapp_ml import features

    tablas = dataset()
    tablas["usos"][["latitud", "longitud"]] = np.nan
    original = features.matriz
    comprobados = []

    def comprobar(usos, *args, **kwargs):
        comprobados.append(usos[["latitud", "longitud"]].notna().all(axis=1).any())
        return original(usos, *args, **kwargs)

    monkeypatch.setattr(features, "matriz", comprobar)
    evaluar_dueno(tablas, PARTICIPANTES[0][0], "LT", algoritmos=("knn",))
    assert comprobados and all(comprobados)


def test_evaluar_dueno_calibra_con_las_criticas_y_lo_anota(monkeypatch):
    from contextapp_ml import evaluar
    from contextapp_ml.modelos import crear

    tablas = dataset()
    sin_cambio = evaluar_dueno(tablas, PARTICIPANTES[0][0], "LTM", algoritmos=("knn",))
    assert set(sin_cambio["calibracion"]) == {"todas"}  # los datos sintéticos tienen pocas críticas
    monkeypatch.setattr(evaluar, "MINIMO_CRITICAS", 5)
    r = evaluar_dueno(tablas, PARTICIPANTES[0][0], "LTM", algoritmos=("knn",))
    conjuntos, matrices = evaluar.preparar_dueno(tablas, PARTICIPANTES[0][0], "LTM")
    x_ent, y_ent = matrices["entrenamiento"]
    x_val, y_val = matrices["validacion"]
    criticas = conjuntos["validacion"]["es_critica"].to_numpy(dtype=bool)
    propias = crear("knn").ajustar(x_ent, y_ent).puntaje(x_val[(y_val == 0) & criticas])
    assert 5 <= len(propias) < (y_val == 0).sum()
    assert set(r["calibracion"]) == {"criticas"}
    assert r["umbral_medio"].tolist() == pytest.approx([np.percentile(propias, 92)] * len(r))
    assert r["umbral_alto"].tolist() == pytest.approx([np.percentile(propias, 95)] * len(r))