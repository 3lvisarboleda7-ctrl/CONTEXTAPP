"""Comparación del modelo elegido con la regla de solo ubicación, con datos inventados."""

import json
import shutil

import numpy as np
import pandas as pd
import pytest
from test_pipeline import COMMIT, CORTE, tablas

from contextapp_ml import pipeline
from contextapp_ml import regla_ubicacion as ru
from contextapp_ml.evaluar import CONJUNTOS_PRUEBA


def matriz_lt(filas):
    """Filas de (tiene_ubicacion, en_lugar_habitual, log_distancia_lugar)."""
    x = np.zeros((len(filas), len(ru.NOMBRES_LT)))
    for i, (tiene, en_lugar, distancia) in enumerate(filas):
        x[i, ru.NOMBRES_LT.index("tiene_ubicacion")] = tiene
        x[i, ru.NOMBRES_LT.index("en_lugar_habitual")] = en_lugar
        x[i, ru.NOMBRES_LT.index("log_distancia_lugar")] = distancia
    return x


TOPE = np.log1p(50_000)
# En un lugar habitual, fuera de todos y sin ubicación.
TRES = matriz_lt([(1, 1, 2.0), (1, 0, 7.0), (0, 0, TOPE)])


def test_sin_ubicacion_pin_pide_pin_y_acepta_deja_pasar():
    pin, puntaje = ru.regla(TRES.copy(), "pin")
    assert pin.tolist() == [False, True, True]
    assert puntaje.tolist() == [2.0, 7.0, TOPE]
    pin, puntaje = ru.regla(TRES.copy(), "acepta")
    assert pin.tolist() == [False, True, False]
    assert puntaje.tolist() == [2.0, 7.0, 0.0]


def test_la_regla_no_modifica_la_matriz_que_recibe():
    x = matriz_lt([(0, 0, TOPE)])
    ru.regla(x, "acepta")
    assert x[0, ru.NOMBRES_LT.index("log_distancia_lugar")] == TOPE


@pytest.mark.parametrize("grupo", ["T", "LTM"])
def test_la_regla_solo_acepta_la_matriz_lt(grupo):
    from contextapp_ml import features

    with pytest.raises(ValueError, match="LT"):
        ru.regla(np.zeros((2, len(features.nombres(grupo)))), "pin")


def test_variante_desconocida():
    with pytest.raises(ValueError, match="variante"):
        ru.regla(TRES, "otra")


def test_tasas_de_una_decision():
    y = np.array([0, 0, 0, 0, 1, 1])
    pin = np.array([False, False, False, True, True, False])
    assert ru.tasas(y, pin) == (0.5, 0.25)
    far, frr = ru.tasas(np.array([0, 0]), np.array([True, False]))
    assert np.isnan(far) and frr == 0.5


def test_far_a_frr_interpola_entre_vertices():
    y = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    s = np.array([0, 1, 2, 3, 2, 3, 4, 5])
    # Sin rechazar al dueño, solo 4 y 5 se detectan: pasa la mitad.
    assert ru.far_a_frr(y, s, 0.0) == pytest.approx(0.5)
    # Entre (FRR 0, detectados 0,5) y (FRR 0,25, detectados 0,75).
    assert ru.far_a_frr(y, s, 0.125) == pytest.approx(0.375)
    assert ru.far_a_frr(y, s, 0.25) == pytest.approx(0.25)
    assert ru.far_a_frr(y, s, 1.0) == pytest.approx(0.0)


def test_far_a_frr_toma_el_borde_superior_de_un_empate():
    # Todo empatado: la ROC salta de (0, 0) a (1, 1), y a mitad se acepta la mitad.
    assert ru.far_a_frr(np.array([0, 1]), np.array([1.0, 1.0]), 0.5) == pytest.approx(0.5)
    # Sin rechazar al dueño, el impostor con 9 ya se detecta: no se lee el 0 del vértice.
    y = np.array([0, 0, 1, 1])
    assert ru.far_a_frr(y, np.array([0.0, 0.0, 0.0, 9.0]), 0.0) == pytest.approx(0.5)


@pytest.mark.parametrize("y,frr", [([0, 0], 0.1), ([1, 1], 0.1), ([0, 1], float("nan"))])
def test_far_a_frr_sin_dos_clases_o_sin_frr_no_inventa(y, frr):
    assert np.isnan(ru.far_a_frr(np.array(y), np.array([0.0, 1.0]), frr))


# Un caso a mano que distingue cada cruce: dueños y luego impostores.
Y = np.array([0, 0, 0, 0, 1, 1, 1, 1])
S = np.array([0.0, 1, 2, 3, 2, 3, 4, 5])
LT = matriz_lt([(1, 1, np.log1p(10))] * 3 + [(1, 0, np.log1p(100))]
               + [(1, 1, np.log1p(20)), (1, 0, np.log1p(1000)), (0, 0, TOPE),
                  (1, 1, np.log1p(30))])


def test_medir_a_mano():
    from contextapp_ml.evaluar import eer

    pin, acepta = ru._medir(Y, S, 1.5, LT)
    assert (pin["variante"], acepta["variante"]) == ("pin", "acepta")
    for f in (pin, acepta):
        assert (f["n_dueno"], f["n_otros"]) == (4, 4)
        assert (f["sin_ubicacion_dueno"], f["sin_ubicacion_otros"]) == (0.0, 0.25)
        assert f["auc_modelo"] == pytest.approx(14 / 16)
        assert f["eer_modelo"] == pytest.approx(eer(Y, S))
        # Con el umbral 1,5 el modelo pide PIN a dos aperturas del dueño y a todos los impostores.
        assert (f["far_modelo"], f["frr_modelo"]) == (0.0, 0.5)
    assert (pin["far_regla"], pin["frr_regla"]) == (0.5, 0.25)
    assert pin["far_modelo_a_frr_regla"] == pytest.approx(0.25)
    assert pin["far_regla_a_frr_modelo"] == pytest.approx(0.0)
    _, s_pin = ru.regla(LT, "pin")
    assert pin["auc_regla"] == pytest.approx(14 / 16)
    assert pin["eer_regla"] == pytest.approx(eer(Y, s_pin))
    # Con un modelo perfecto, la EER del modelo y la de la regla se separan.
    perfecto, _ = ru._medir(Y, np.arange(8.0), 3.5, LT)
    assert (perfecto["eer_modelo"], perfecto["eer_regla"]) == (0.0, pytest.approx(0.25))
    assert perfecto["auc_modelo"] == 1.0 and perfecto["auc_regla"] == pytest.approx(14 / 16)
    assert (acepta["far_regla"], acepta["frr_regla"]) == (0.75, 0.25)
    assert acepta["auc_regla"] == pytest.approx(10 / 16)
    assert acepta["far_regla_a_frr_modelo"] == pytest.approx(1 / 6)


def test_medir_un_puntaje_igual_al_umbral_es_del_dueno():
    """Como `evaluar.far_frr`: el umbral exacto se acepta como dueño (el bosque empata)."""
    pin, _ = ru._medir(Y, S, 2.0, LT)
    # Dueños 0,1,2,3: solo 3 supera 2. Impostores 2,3,4,5: 2 pasa como dueño.
    assert (pin["far_modelo"], pin["frr_modelo"]) == (0.25, 0.25)


@pytest.fixture(scope="module")
def corrida(tmp_path_factory):
    salida = tmp_path_factory.mktemp("regla") / "corrida"
    pipeline.ejecutar(tablas(), salida, corte=CORTE, commit=COMMIT, codigos=["P01", "P02"],
                      algoritmos=("knn", "bosque"), grupos=("T", "LT"))
    return salida


@pytest.fixture(scope="module")
def comparacion(corrida):
    return ru.comparar(tablas(), corrida)


def test_compara_a_cada_ganador_en_cada_escenario_de_su_corrida(corrida, comparacion):
    seleccion = pd.read_csv(corrida / "seleccion.csv")
    medidas = pd.read_csv(corrida / "metricas.csv")
    assert set(comparacion["codigo"]) == set(seleccion["codigo"]) == {"P01", "P02"}
    for s in seleccion.itertuples():
        propias = comparacion[comparacion["codigo"] == s.codigo]
        assert set(propias["grupo"]) == {s.grupo} and set(propias["algoritmo"]) == {s.algoritmo}
        esperados = medidas[(medidas["codigo"] == s.codigo) & (medidas["grupo"] == s.grupo)
                            & (medidas["algoritmo"] == s.algoritmo)
                            & medidas["conjunto"].isin(CONJUNTOS_PRUEBA)]
        assert set(propias["conjunto"]) == set(esperados["conjunto"])
        todas = propias[propias["aperturas"] == "todas"]
        for e in esperados.itertuples():
            for f in todas[todas["conjunto"] == e.conjunto].itertuples():
                assert f.auc_modelo == pytest.approx(e.auc_roc, abs=1e-12)
                assert f.eer_modelo == pytest.approx(e.eer, abs=1e-12)
                assert f.far_modelo == pytest.approx(e.far_medio, abs=1e-12)
                assert f.frr_modelo == pytest.approx(e.frr_medio, abs=1e-12)
                assert (f.n_dueno, f.n_otros) == (e.n_dueno, e.n_otros)


def test_las_dos_variantes_y_las_dos_aperturas_por_escenario(comparacion):
    claves = ["codigo", "conjunto", "aperturas"]
    variantes = comparacion.groupby(claves)["variante"].apply(sorted)
    assert all(v == sorted(ru.VARIANTES) for v in variantes)
    assert set(comparacion["aperturas"]) == set(ru.APERTURAS)
    criticas = comparacion[comparacion["aperturas"] == "criticas"]
    todas = comparacion[comparacion["aperturas"] == "todas"].set_index(
        ["codigo", "conjunto", "variante"])
    for f in criticas.itertuples():
        assert f.n_dueno + f.n_otros < todas.loc[(f.codigo, f.conjunto, f.variante)].pipe(
            lambda t: t.n_dueno + t.n_otros)


def test_las_criticas_son_las_aperturas_criticas_del_escenario(comparacion):
    from contextapp_ml.evaluar import preparar_dueno

    t = pipeline._datos_al_corte(tablas(), CORTE)
    pid = dict(zip(t["participantes"]["codigo"], t["participantes"]["participante_id"]))["P01"]
    conjuntos, _ = preparar_dueno(t, pid, "LT")
    criticas = comparacion[(comparacion["codigo"] == "P01")
                           & (comparacion["aperturas"] == "criticas")]
    assert not criticas.empty
    for f in criticas.itertuples():
        c = conjuntos[f.conjunto]
        assert f.n_dueno == (c["es_critica"] & (c["etiqueta"] == 0)).sum()
        assert f.n_otros == (c["es_critica"] & (c["etiqueta"] == 1)).sum()


def test_la_regla_mide_lo_mismo_que_su_decision(corrida, comparacion):
    """Recalcula la regla sobre la matriz LT del mismo escenario."""
    from contextapp_ml.evaluar import preparar_dueno

    t = pipeline._datos_al_corte(tablas(), CORTE)
    pid = dict(zip(t["participantes"]["codigo"], t["participantes"]["participante_id"]))["P01"]
    _, matrices = preparar_dueno(t, pid, "LT")
    fila = comparacion[(comparacion["codigo"] == "P01") & (comparacion["aperturas"] == "todas")
                       & (comparacion["variante"] == "pin")].iloc[0]
    x, y = matrices[fila["conjunto"]]
    pin, _ = ru.regla(x, "pin")
    assert (fila["far_regla"], fila["frr_regla"]) == ru.tasas(y, pin)
    sin = x[:, ru.NOMBRES_LT.index("tiene_ubicacion")] != 1
    assert fila["sin_ubicacion_dueno"] == pytest.approx(sin[y == 0].mean())
    assert fila["sin_ubicacion_otros"] == pytest.approx(sin[y == 1].mean())


def test_las_tasas_cruzadas_estan_entre_cero_y_uno(comparacion):
    for c in ["far_modelo_a_frr_regla", "far_regla_a_frr_modelo", "auc_regla", "eer_regla"]:
        assert comparacion[c].between(0, 1).all()


def test_solo_salen_codigos_y_agregados(comparacion):
    assert list(comparacion.columns) == ru.COLUMNAS
    assert comparacion["codigo"].str.fullmatch(r"P\d{2,}").all()
    texto = comparacion.to_csv()
    assert "11111111-" not in texto and "22222222-" not in texto


def copia(corrida, tmp_path):
    destino = tmp_path / "corrida"
    shutil.copytree(corrida, destino)
    return destino


@pytest.mark.parametrize("campo", ru.REPRODUCIR)
def test_un_ganador_que_no_reproduce_la_corrida_no_se_compara(corrida, tmp_path, campo):
    destino = copia(corrida, tmp_path)
    medidas = pd.read_csv(destino / "metricas.csv")
    s = pd.read_csv(destino / "seleccion.csv").iloc[0]
    fila = ((medidas["codigo"] == s["codigo"]) & (medidas["grupo"] == s["grupo"])
            & (medidas["algoritmo"] == s["algoritmo"]) & (medidas["conjunto"] == "prueba_cruzados"))
    assert fila.sum() == 1
    medidas.loc[fila, campo] += 1 if campo.startswith("n_") else 1e-6
    medidas.to_csv(destino / "metricas.csv", index=False)
    with pytest.raises(ValueError, match=f"no reproduce {campo}$"):
        ru.comparar(tablas(), destino)


def test_un_ganador_que_la_corrida_no_entreno(corrida, tmp_path):
    destino = copia(corrida, tmp_path)
    seleccion = pd.read_csv(destino / "seleccion.csv")
    seleccion.loc[0, "algoritmo"] = "regresion_logistica"
    seleccion.to_csv(destino / "seleccion.csv", index=False)
    with pytest.raises(ValueError, match="no tiene una fila"):
        ru.comparar(tablas(), destino)


def test_un_escenario_que_falta_en_la_corrida(corrida, tmp_path):
    destino = copia(corrida, tmp_path)
    medidas = pd.read_csv(destino / "metricas.csv")
    s = pd.read_csv(destino / "seleccion.csv").iloc[0]
    quitar = ((medidas["codigo"] == s["codigo"]) & (medidas["grupo"] == s["grupo"])
              & (medidas["algoritmo"] == s["algoritmo"]) & (medidas["conjunto"] == "prueba_cruzados"))
    medidas[~quitar].to_csv(destino / "metricas.csv", index=False)
    with pytest.raises(ValueError, match="no tiene una fila"):
        ru.comparar(tablas(), destino)


def test_un_escenario_de_la_corrida_que_la_comparacion_no_mide(corrida, tmp_path):
    destino = copia(corrida, tmp_path)
    medidas = pd.read_csv(destino / "metricas.csv")
    s = pd.read_csv(destino / "seleccion.csv").iloc[0]
    propias = medidas[(medidas["codigo"] == s["codigo"]) & (medidas["grupo"] == s["grupo"])
                      & (medidas["algoritmo"] == s["algoritmo"])]
    falta = [c for c in CONJUNTOS_PRUEBA if c not in set(propias["conjunto"])]
    assert falta, "el escenario sintético ya mide los tres"
    extra = propias[propias["conjunto"] == "prueba_cruzados"].assign(conjunto=falta[0])
    pd.concat([medidas, extra]).to_csv(destino / "metricas.csv", index=False)
    with pytest.raises(ValueError, match="escenarios"):
        ru.comparar(tablas(), destino)


def test_un_codigo_fuera_del_corte(corrida, tmp_path):
    destino = copia(corrida, tmp_path)
    seleccion = pd.read_csv(destino / "seleccion.csv")
    seleccion.loc[0, "codigo"] = "P99"
    seleccion.to_csv(destino / "seleccion.csv", index=False)
    with pytest.raises(ValueError, match="P99"):
        ru.comparar(tablas(), destino)


def test_usa_el_corte_de_la_corrida(corrida, tmp_path):
    """Con otro corte cambian los datos y el ganador ya no reproduce sus métricas."""
    destino = copia(corrida, tmp_path)
    registro = json.loads((destino / "corrida.json").read_text(encoding="utf-8"))
    registro["corte"] = "2026-11-28"
    (destino / "corrida.json").write_text(json.dumps(registro), encoding="utf-8")
    with pytest.raises(ValueError):
        ru.comparar(tablas(), destino)


def test_resumen_entre_duenos_sin_mezclar():
    base = {c: 0.5 for c in ru.METRICAS}
    filas = [
        {**base, "codigo": "P01", "conjunto": "prueba_cruzados", "aperturas": "todas",
         "variante": "pin", "auc_modelo": .9, "auc_regla": .6,
         "far_modelo_a_frr_regla": .1, "far_regla": .4},
        {**base, "codigo": "P02", "conjunto": "prueba_cruzados", "aperturas": "todas",
         "variante": "pin", "auc_modelo": .5, "auc_regla": .7,
         "far_modelo_a_frr_regla": .5, "far_regla": .4},
        {**base, "codigo": "P01", "conjunto": "prueba_cruzados", "aperturas": "criticas",
         "variante": "pin", "auc_modelo": .8, "auc_regla": .6,
         "far_modelo_a_frr_regla": .2, "far_regla": .4},
        {**base, "codigo": "P03", "conjunto": "prueba_cruzados", "aperturas": "todas",
         "variante": "pin", "auc_modelo": .7, "auc_regla": .7,
         "far_modelo_a_frr_regla": .4, "far_regla": .4},
    ]
    tabla = ru.resumen(pd.DataFrame(filas)).set_index("aperturas")
    assert tabla.loc["todas", "participantes"] == 3
    assert tabla.loc["todas", "auc_modelo_mean"] == pytest.approx(.7)
    assert tabla.loc["todas", "modelo_acepta_menos_a_igual_frr"] == 1
    assert tabla.loc["todas", "modelo_mayor_auc"] == 1
    assert tabla.loc["criticas", "participantes"] == 1
    assert tabla.loc["criticas", "modelo_acepta_menos_a_igual_frr"] == 1


def test_resumen_vacio():
    assert ru.resumen(pd.DataFrame(columns=ru.COLUMNAS)).empty


# --- Línea de comandos ---


def preparar_cli(corrida, tmp_path, monkeypatch, limpio=True, huella=None):
    destino = copia(corrida, tmp_path)
    datos = tmp_path / "datos"
    (datos / "P01").mkdir(parents=True)
    (datos / "P01/usos.parquet").write_bytes(b"corte")
    (destino / "procedencia.json").write_text(json.dumps(
        {"datos_sha256": huella or ru.huellas(datos)}), encoding="utf-8")
    monkeypatch.setattr(ru, "trazabilidad", lambda: {"commit": COMMIT, "arbol_limpio": limpio})
    monkeypatch.setattr(ru, "leer", lambda ruta: tablas())
    return ["--datos", str(datos), "--corrida", str(destino)], destino


def test_cli_escribe_la_comparacion_dentro_de_la_corrida(corrida, tmp_path, monkeypatch):
    args, destino = preparar_cli(corrida, tmp_path, monkeypatch)
    assert ru.main(args) == 0
    salida = destino / ru.CARPETA
    assert pd.read_csv(salida / "por_dueno.csv").shape[0] > 0
    assert pd.read_csv(salida / "resumen.csv").shape[0] > 0
    assert json.loads((salida / "procedencia.json").read_text(encoding="utf-8"))["corrida"] == "corrida"
    # Una segunda vez no pisa la primera.
    with pytest.raises(SystemExit, match="2"):
        ru.main(args)


def test_cli_sin_nada_que_comparar_no_deja_una_salida_a_medias(corrida, tmp_path, monkeypatch):
    args, destino = preparar_cli(corrida, tmp_path, monkeypatch)
    pd.read_csv(destino / "seleccion.csv").iloc[:0].to_csv(destino / "seleccion.csv", index=False)
    with pytest.raises(SystemExit, match="2"):
        ru.main(args)
    assert not (destino / ru.CARPETA).exists()


def test_cli_no_escribe_si_sale_un_codigo_que_no_es_pxx(corrida, tmp_path, monkeypatch):
    args, destino = preparar_cli(corrida, tmp_path, monkeypatch)
    real = ru.comparar

    def con_uuid(tablas_, corrida_):
        return real(tablas_, corrida_).assign(codigo="11111111-aaaa")

    monkeypatch.setattr(ru, "comparar", con_uuid)
    with pytest.raises(SystemExit, match="2"):
        ru.main(args)
    assert not (destino / ru.CARPETA).exists()


def test_cli_rechaza_datos_que_no_son_los_de_la_corrida(corrida, tmp_path, monkeypatch):
    args, destino = preparar_cli(corrida, tmp_path, monkeypatch, huella={"P01/usos.parquet": "0"})
    with pytest.raises(SystemExit, match="2"):
        ru.main(args)
    assert not (destino / ru.CARPETA).exists()


def test_cli_exige_codigo_commiteado(corrida, tmp_path, monkeypatch):
    args, destino = preparar_cli(corrida, tmp_path, monkeypatch, limpio=False)
    with pytest.raises(SystemExit, match="2"):
        ru.main(args)
    assert not (destino / ru.CARPETA).exists()


def test_cli_no_escribe_si_los_datos_cambian_mientras_se_leen(corrida, tmp_path, monkeypatch):
    args, destino = preparar_cli(corrida, tmp_path, monkeypatch)

    def leer_y_cambiar(ruta):
        (ruta / "P01/usos.parquet").write_bytes(b"despues")
        return tablas()

    monkeypatch.setattr(ru, "leer", leer_y_cambiar)
    with pytest.raises(SystemExit, match="2"):
        ru.main(args)
    assert not (destino / ru.CARPETA).exists()


def test_cli_no_escribe_en_una_carpeta_versionable(corrida, tmp_path, monkeypatch):
    args, _ = preparar_cli(corrida, tmp_path, monkeypatch)
    args[3] = str(ru.DATOS.parent / "reportes/no_privado")
    with pytest.raises(SystemExit, match="2"):
        ru.main(args)
