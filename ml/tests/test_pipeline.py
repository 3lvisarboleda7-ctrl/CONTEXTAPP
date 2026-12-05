"""Cadena S6 con datos inventados; sin conexión a Supabase ni a la PC."""

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from conftest import LUNES
from test_evaluar import PARTICIPANTES, dataset

from contextapp_ml import pipeline
from contextapp_ml.modelos import ALGORITMOS

CORTE = date(2026, 12, 2)
COMMIT = "a" * 40


def tablas(dias=30, cobertura=True):
    t = dataset(dias=dias)
    t["ubicaciones"]["precision_m"] = 5.0
    t["participantes"] = pd.DataFrame([
        {"participante_id": pid, "codigo": codigo, "inicio_recoleccion": LUNES,
         "retirado_en": None} for pid, codigo, _ in PARTICIPANTES
    ])
    if cobertura:
        t["cobertura"] = pd.DataFrame([
            {"participante_id": pid, "dia": (LUNES + timedelta(days=d)).date(), "ventanas": 96}
            for pid, _, _ in PARTICIPANTES for d in range(dias)
        ])
    return t


def candidato(algoritmo="knn", grupo="LTM", auc=.8, eer=.2, far=.1, frr=.1, criticas=.5):
    return {"algoritmo": algoritmo, "grupo": grupo,
            "validacion_criticas": {"auc_roc": criticas, "n_dueno": 50, "n_otros": 200},
            "validacion": {"auc_roc": auc, "eer": eer, "far_medio": far, "frr_medio": frr}}


def ejecutar(t, salida, **kw):
    return pipeline.ejecutar(t, salida, corte=CORTE, commit=COMMIT,
                             codigos=["P01"], algoritmos=("knn",), grupos=("T",), **kw)


def test_elegir_usa_validacion_no_accuracy_ni_prueba():
    a, b = candidato(auc=.9), candidato("arbol", auc=.8)
    a.update(accuracy=0, prueba={"auc_roc": 0})
    b.update(accuracy=1, prueba={"auc_roc": 1})
    assert pipeline.elegir([a, b]) is a
    a["prueba"]["auc_roc"] = 1
    assert pipeline.elegir([a, b]) is a


@pytest.mark.parametrize("clave", ["eer", "far_medio", "frr_medio"])
def test_desempata_con_errores_de_validacion_menores(clave):
    a, b = candidato(), candidato()
    a["validacion"][clave] = .01
    assert pipeline.elegir([b, a]) is a


def test_desempate_fijo_y_candidatos_sin_dos_clases():
    a, b = candidato(grupo="T"), candidato(grupo="LTM")
    assert pipeline.elegir([b, a]) is a
    a, b = candidato("regresion_logistica"), candidato("knn")
    assert pipeline.elegir([b, a]) is a
    with pytest.raises(ValueError, match="sin candidatos"):
        pipeline.elegir([candidato(auc=np.nan)])


@pytest.fixture(scope="module")
def corrida(tmp_path_factory):
    salida = tmp_path_factory.mktemp("pipeline") / "corrida"
    r, s, registro = pipeline.ejecutar(tablas(), salida, corte=CORTE, commit=COMMIT,
                                     codigos=["P01"])
    return salida, r, s, registro


def test_los_siete_algoritmos_en_los_tres_grupos_y_una_sola_entrega(corrida):
    salida, r, s, registro = corrida
    assert set(r["algoritmo"]) == set(ALGORITMOS)
    assert set(r["grupo"]) == {"T", "LT", "LTM"}
    assert len(r[r["conjunto"] == "validacion"]) == 21
    assert len(s) == 1
    assert s["exportado"].all()
    assert registro["modelos_exportados"] == 1
    assert registro["incidencias"] == 0
    assert registro["publicado"] is False
    assert len(list((salida / "modelos").glob("*/manifiesto.json"))) == 1


def test_ganador_y_umbrales_son_los_de_validacion_y_manifiesto_real(corrida):
    salida, r, s, _ = corrida
    v = r[r["conjunto"] == "validacion"].sort_values(
        ["auc_roc", "eer", "far_medio", "frr_medio"], ascending=[False, True, True, True])
    assert s.iloc[0]["auc_validacion"] == v.iloc[0]["auc_roc"]
    m = json.loads((salida / "modelos/P01/manifiesto.json").read_text(encoding="utf8"))
    fila = v[(v["grupo"] == s.iloc[0]["grupo"]) & (v["algoritmo"] == s.iloc[0]["algoritmo"])].iloc[0]
    assert (m["umbralMedio"], m["umbralAlto"]) == (fila.umbral_medio, fila.umbral_alto)
    assert m["metricas"]["calibracion"] == s.iloc[0]["calibracion"] == fila.calibracion
    assert set(r["calibracion"]) <= {"criticas", "todas"}
    assert m["paridad"]["vectores"] == 200
    assert m["paridad"]["errorMaximoAbsoluto"] < 1e-4
    assert m["trazabilidad"] == {"corte": "2026-12-02", "commit": COMMIT}
    assert "validacion" in m["metricas"]
    assert m["metricas"]["paridad_validacion"]["vectores"] > 0
    assert m["metricas"]["paridad_validacion"]["error_maximo_absoluto"] < 1e-4


def test_reportes_solo_tienen_agregados_y_los_escenarios_separados(corrida):
    salida, r, _, _ = corrida
    assert set(r["conjunto"]) == {"validacion", "prueba_cruzados", "prueba_A"}
    for ruta in salida.glob("*.csv"):
        texto = ruta.read_text(encoding="utf8")
        assert "11111111-1111" not in texto
        assert "22222222-2222" not in texto
        assert "latitud" not in texto and "longitud" not in texto
    assert set(r["codigo"]) == {"P01"}  # P02/P03 permanecen como impostores.


def test_m3_por_defecto_y_ensayo_explicito(tmp_path):
    t = tablas(dias=24, cobertura=False)
    _, s, registro = ejecutar(t, tmp_path / "oficial")
    assert s.empty and registro["modelos_exportados"] == 0
    r, s, registro = ejecutar(t, tmp_path / "ensayo", exploratorio=True)
    assert s["exportado"].all()
    assert registro["estado_muestra"] == "exploratorio"
    assert set(r["estado_muestra"]) == {"exploratorio"}
    assert s.iloc[0]["version"].startswith("ensayo-")


def test_no_pisa_una_corrida_previa(tmp_path):
    salida = tmp_path / "previa"
    salida.mkdir()
    (salida / "conservar.txt").write_text("previa")
    with pytest.raises(FileExistsError):
        ejecutar(tablas(), salida)
    assert (salida / "conservar.txt").read_text() == "previa"


def test_un_fallo_de_exportacion_no_elige_otro_modelo(tmp_path, monkeypatch):
    def rechazar(*a, **kw):
        raise ValueError("paridad fallida")
    monkeypatch.setattr(pipeline, "exportar_carpeta", rechazar)
    _, s, registro = ejecutar(tablas(), tmp_path / "corrida")
    assert len(s) == 1 and not s["exportado"].any()
    assert registro["incidencias"] == 1
    assert pd.read_csv(tmp_path / "corrida/incidencias.csv").iloc[0]["etapa"] == "exportacion"


def test_la_paridad_falla_con_validacion_aunque_el_demo_pudiera_pasar(tmp_path, monkeypatch):
    def rechazar(*a, **kw):
        raise ValueError("Paridad fallida con las filas de validación")
    monkeypatch.setattr(pipeline, "comprobar", rechazar)
    _, s, registro = ejecutar(tablas(), tmp_path / "corrida")
    assert not s["exportado"].any() and registro["incidencias"] == 1
    assert not (tmp_path / "corrida/modelos").exists()


def test_umbrales_solo_con_dueno_y_sin_ajustar_con_validacion(tmp_path):
    t = pipeline._datos_al_corte(tablas(), CORTE)
    preparados = pipeline.preparar_dueno(t, PARTICIPANTES[0][0], "T")
    c = pipeline.entrenar_candidato("T", "knn", preparados)
    x, y = c["matrices"]["validacion"]
    criticas = c["conjuntos"]["validacion"]["es_critica"].to_numpy(dtype=bool)
    esperado = pipeline.calibrar(c["modelo"].puntaje(x[y == 0]), criticas[y == 0])
    assert (c["medio"], c["alto"], c["calibracion"]) == esperado
    x_ent, y_ent = c["matrices"]["entrenamiento"]
    np.testing.assert_allclose(c["modelo"].escala.mean_, x_ent[y_ent == 0].mean(axis=0), atol=1e-5)
    assert x.dtype == np.float32


def test_con_suficientes_criticas_los_umbrales_salen_de_las_del_dueno(monkeypatch):
    # Los datos sintéticos tienen 7 críticas del dueño en validación: se baja el mínimo.
    from contextapp_ml import evaluar
    monkeypatch.setattr(evaluar, "MINIMO_CRITICAS", 5)
    t = pipeline._datos_al_corte(tablas(), CORTE)
    c = pipeline.entrenar_candidato("T", "knn", pipeline.preparar_dueno(t, PARTICIPANTES[0][0], "T"))
    x, y = c["matrices"]["validacion"]
    criticas = c["conjuntos"]["validacion"]["es_critica"].to_numpy(dtype=bool)
    propias = c["modelo"].puntaje(x[(y == 0) & criticas])
    assert 5 <= len(propias) < (y == 0).sum()
    assert c["calibracion"] == "criticas"
    assert (c["medio"], c["alto"]) == pytest.approx(
        (np.percentile(propias, 92), np.percentile(propias, 95)))


def test_la_calibracion_viaja_a_metricas_seleccion_y_manifiesto(tmp_path, monkeypatch):
    from contextapp_ml import evaluar
    monkeypatch.setattr(evaluar, "MINIMO_CRITICAS", 5)
    r, s, _ = ejecutar(tablas(), tmp_path / "corrida")
    assert set(r["conjunto"]) > {"validacion"}, "también hay filas de prueba"
    assert set(r["calibracion"]) == {"criticas"}
    assert pd.read_csv(tmp_path / "corrida/metricas.csv")["calibracion"].eq("criticas").all()
    assert pd.read_csv(tmp_path / "corrida/seleccion.csv")["calibracion"].tolist() == ["criticas"]
    m = json.loads((tmp_path / "corrida/modelos/P01/manifiesto.json").read_text(encoding="utf8"))
    assert m["metricas"]["calibracion"] == "criticas"
    assert s.iloc[0]["calibracion"] == "criticas"


def test_corte_y_retiro_tambien_quitan_impostores():
    t = tablas()
    t["participantes"].loc[1, "retirado_en"] = pd.Timestamp(LUNES)
    fuera = t["usos"].iloc[[0]].copy()
    fuera["abierta_en"] = pd.Timestamp("2026-12-02 00:00", tz="America/Lima")
    fuera["evento_id"] = "fuera"
    t["usos"] = pd.concat([t["usos"], fuera], ignore_index=True)
    limpias = pipeline._datos_al_corte(t, CORTE)
    assert PARTICIPANTES[1][0] not in set(limpias["usos"]["participante_id"])
    assert "fuera" not in set(limpias["usos"]["evento_id"])
    assert len(limpias["cobertura"]) == 60


@pytest.mark.parametrize("puntajes", [[np.nan, 1], [-.1, 1], [[1], [2]], [1]])
def test_rechaza_puntajes_invalidos(puntajes):
    class Malo:
        def puntaje(self, x):
            return puntajes
    with pytest.raises(ValueError, match="puntajes"):
        pipeline._puntajes(Malo(), np.ones((2, 3)))


def test_sin_metadatos_no_inventa_inicio_ni_retiros(tmp_path):
    t = tablas()
    del t["participantes"]
    with pytest.raises(ValueError, match="metadatos"):
        ejecutar(t, tmp_path / "no_creada")
    assert not (tmp_path / "no_creada").exists()


def cli(tmp_path, monkeypatch, **cambios):
    valores = {"commit": COMMIT, "arbol_limpio": True}
    valores.update(cambios)
    monkeypatch.setattr(pipeline, "trazabilidad", lambda: valores)
    return ["--datos", str(tmp_path), "--salida", str(tmp_path / "salida"),
            "--corte", str(CORTE)]


def test_cli_no_acepta_un_corte_alterado(tmp_path, monkeypatch):
    args = cli(tmp_path, monkeypatch)
    monkeypatch.setattr(pipeline, "verificar", lambda p: ["cambió usos.parquet"])
    with pytest.raises(SystemExit, match="2"):
        pipeline.main(args)
    assert not (tmp_path / "salida").exists()


@pytest.mark.parametrize("cambio,extras", [
    ({"corte": "2026-12-03", "grupo": {"P01": "2026-12-01"}}, []),
    ({"corte": "2026-12-02", "grupo": {"P01": "2026-12-01"}}, ["--codigos", "P02"]),
])
def test_cli_fecha_y_duenos_son_los_del_corte(tmp_path, monkeypatch, cambio, extras):
    args = cli(tmp_path, monkeypatch)
    monkeypatch.setattr(pipeline, "verificar", lambda p: [])
    (tmp_path / pipeline.REGISTRO).write_text(json.dumps(cambio), encoding="utf8")
    with pytest.raises(SystemExit, match="2"):
        pipeline.main(args + extras)
    assert not (tmp_path / "salida").exists()


def test_cli_exige_codigo_commiteado(tmp_path, monkeypatch):
    args = cli(tmp_path, monkeypatch, arbol_limpio=False)
    with pytest.raises(SystemExit, match="2"):
        pipeline.main(args + ["--exploratorio"])
    assert not (tmp_path / "salida").exists()


def test_cli_no_deja_modelos_en_reportes_versionables(tmp_path, monkeypatch):
    args = cli(tmp_path, monkeypatch)
    args[3] = str(pipeline.DATOS.parent / "reportes/no_privado")
    with pytest.raises(SystemExit, match="2"):
        pipeline.main(args)


def test_cli_no_entrena_si_el_dataset_cambia_mientras_se_lee(tmp_path, monkeypatch):
    args = cli(tmp_path, monkeypatch)
    tabla = tmp_path / "P01/usos.parquet"
    tabla.parent.mkdir()
    tabla.write_bytes(b"antes")

    def leer_y_cambiar(ruta):
        tabla.write_bytes(b"despues")
        return {}

    monkeypatch.setattr(pipeline, "leer", leer_y_cambiar)
    with pytest.raises(SystemExit, match="2"):
        pipeline.main(args + ["--exploratorio"])
    assert not (tmp_path / "salida").exists()


def test_un_ganador_ltm_exporta_el_perfil_de_su_propio_entrenamiento(tmp_path):
    """#172: el pipeline le pasa a exportar_carpeta el perfil del dueño, no otro."""
    from contextapp_ml import evaluar
    from contextapp_ml.exportar_onnx import perfil_json

    t = tablas()
    _, s, _ = pipeline.ejecutar(t, tmp_path / "ltm", corte=CORTE, commit=COMMIT,
                                codigos=["P01"], algoritmos=("knn",), grupos=("LTM",))
    assert s["exportado"].all()
    contenido = (tmp_path / "ltm/modelos/P01/perfil.json").read_bytes()
    al_corte = pipeline._datos_al_corte(tablas(), CORTE)
    esperado = evaluar.perfil_de(al_corte, PARTICIPANTES[0][0])
    assert esperado.lugares and esperado.historial
    assert contenido == perfil_json(esperado)
    otro = evaluar.perfil_de(al_corte, PARTICIPANTES[1][0])
    assert contenido != perfil_json(otro)
    m = json.loads((tmp_path / "ltm/modelos/P01/manifiesto.json").read_text(encoding="utf8"))
    assert m["perfil"]["tamanoBytes"] == len(contenido)


def test_la_validez_del_pipeline_cuenta_hasta_el_corte(tmp_path):
    """23 días con 68 ventanas: 70,8 % hasta el corte del 25/11 y 54,3 % de 30 días."""
    t = tablas(dias=30)
    t["cobertura"] = t["cobertura"].groupby("participante_id").head(23).assign(ventanas=68)
    r, s, _ = pipeline.ejecutar(t, tmp_path / "preliminar", corte=date(2026, 11, 25),
                                commit=COMMIT, codigos=["P01"], algoritmos=("knn",), grupos=("T",))
    assert s["exportado"].all()
    informe = pd.read_csv(tmp_path / "preliminar/validez.csv").iloc[0]
    assert informe["valido"] and not informe["cumple_original"]
    # El 24/11 es el único día de prueba antes del corte, aunque haya datos después.
    usos = t["usos"]
    del_24 = usos[(usos["participante_id"] == PARTICIPANTES[0][0]) & usos["origen"].eq("real")
                  & (usos["abierta_en"].dt.date == date(2026, 11, 24))]
    assert r[r["conjunto"] == "prueba_cruzados"].iloc[0]["n_dueno"] == len(del_24) > 0
    _, s, _ = pipeline.ejecutar(t, tmp_path / "final", corte=date(2026, 12, 3),
                                commit=COMMIT, codigos=["P01"], algoritmos=("knn",), grupos=("T",))
    assert s.empty


def test_sin_dias_de_entrenamiento_queda_como_incidencia_y_no_rompe(tmp_path):
    """Quien empezó después del 16/11 no tiene con qué entrenar."""
    t = tablas()
    t["participantes"].loc[0, "inicio_recoleccion"] = pd.Timestamp(LUNES + timedelta(days=16))
    _, s, registro = ejecutar(t, tmp_path / "tarde", exploratorio=True)
    assert s.empty and registro["modelos_exportados"] == 0
    etapas = pd.read_csv(tmp_path / "tarde/incidencias.csv")["etapa"].tolist()
    assert etapas == ["ajuste_validacion", "sin_candidatos"]


# --- Elegir por las aperturas críticas (M18): los modelos de la prueba de campo.


def test_criticas_manda_el_auc_de_las_criticas_y_todas_lo_ignora():
    a, b = candidato(auc=.9, criticas=.6), candidato("arbol", auc=.7, criticas=.95)
    assert pipeline.elegir([a, b], "criticas") is b
    assert pipeline.elegir([a, b], "todas") is a
    assert pipeline.elegir([a, b]) is a, "por defecto, el criterio del estudio"


def test_criticas_empatadas_las_decide_el_criterio_del_estudio():
    a, b = candidato(auc=.9, criticas=.8), candidato("arbol", auc=.7, criticas=.8)
    assert pipeline.elegir([b, a], "criticas") is a


def test_criticas_medio_par_decide_en_ambos_ordenes():
    """Una victoria frente a un empate basta para decidir entre veinte pares."""
    empate = candidato(auc=.9, criticas=9.5 / 20)
    victoria = candidato("arbol", auc=.7, criticas=10 / 20)
    for c in (empate, victoria):
        c["validacion_criticas"].update(n_dueno=1, n_otros=20)
    # Nueve victorias y un empate frente a diez victorias: 2U vale 19 y 20.
    # Sin el * 2, round(9.5) y round(10) dan 10. Con n_dueno al cuadrado,
    # round(0.95) y round(1) dan 1. Ambos empates favorecen al peor por su AUC general.
    assert pipeline.elegir([empate, victoria], "criticas") is victoria
    assert pipeline.elegir([victoria, empate], "criticas") is victoria


def test_criticas_descarta_a_quien_no_tiene_auc_en_ellas():
    a, b = candidato(auc=.9, criticas=np.nan), candidato("arbol", auc=.7, criticas=.6)
    assert pipeline.elegir([a, b], "criticas") is b
    assert pipeline.elegir([a, b]) is a, "para el estudio, las críticas no descartan"
    with pytest.raises(ValueError, match="sin candidatos"):
        pipeline.elegir([a], "criticas")


def test_un_criterio_desconocido_se_rechaza_antes_de_escribir(tmp_path):
    with pytest.raises(ValueError, match="criterio"):
        pipeline.elegir([candidato()], "prueba")
    with pytest.raises(ValueError, match="criterio"):
        ejecutar(tablas(), tmp_path / "no_creada", criterio="prueba")
    assert not (tmp_path / "no_creada").exists()


def test_las_criticas_se_miden_solo_con_ellas_y_con_los_umbrales_de_todas():
    t = pipeline._datos_al_corte(tablas(), CORTE)
    preparados = pipeline.preparar_dueno(t, PARTICIPANTES[0][0], "T")
    c = pipeline.entrenar_candidato("T", "knn", preparados)
    x, y = c["matrices"]["validacion"]
    m = preparados[0]["validacion"]["es_critica"].to_numpy(dtype=bool)
    assert 0 < m.sum() < len(m)
    esperado = pipeline.metricas(y[m], c["modelo"].puntaje(x[m]), c["medio"], c["alto"])
    assert c["validacion_criticas"] == pytest.approx(esperado, nan_ok=True)
    assert c["validacion_criticas"]["n_dueno"] == (m & (y == 0)).sum()


def test_corrida_por_criticas_exporta_su_ganador_y_lo_declara(tmp_path):
    salida = tmp_path / "campo"
    r, s, registro = pipeline.ejecutar(tablas(), salida, corte=CORTE, commit=COMMIT,
        codigos=["P01"], algoritmos=("knn", "arbol", "regresion_logistica"), grupos=("T", "LT"),
        criterio="criticas", analizar=True, repeticiones_importancia=2)
    ganador = s.iloc[0]
    assert ganador["version"] == f"2026-12-02-criticas-{ganador['grupo'].lower()}-{COMMIT[:7]}"
    assert len(f"ensayo-{ganador['version']}") <= 40
    assert ganador["criterio"] == registro["criterio"] == pipeline.CRITERIOS["criticas"]
    seg = pd.read_csv(salida / "segmentos.csv")
    seg = seg[(seg["conjunto"] == "validacion") & (seg["segmento"] == "criticas")]
    assert ganador["auc_roc_criticas"] == pytest.approx(seg["auc_roc"].max())
    suyo = seg[(seg["grupo"] == ganador["grupo"]) & (seg["algoritmo"] == ganador["algoritmo"])].iloc[0]
    for k in ("n_dueno", "far_medio", "frr_medio"):
        assert ganador[f"{k}_criticas"] == pytest.approx(suyo[k])
    m = json.loads((salida / "modelos/P01/manifiesto.json").read_text(encoding="utf8"))
    assert m["grupoVariables"] == ganador["grupo"] and m["version"] == ganador["version"]
    assert m["metricas"]["validacion_criticas"]["n_dueno"] == ganador["n_dueno_criticas"]
    assert set(r["conjunto"]) >= {"validacion", "prueba_cruzados"}


def test_sin_criticas_en_validacion_no_se_exporta_y_se_mide_igual(tmp_path):
    t = tablas()
    t["usos"]["es_critica"] = False
    r, s, registro = ejecutar(t, tmp_path / "campo", criterio="criticas")
    assert s.empty and registro["modelos_exportados"] == 0
    assert pd.read_csv(tmp_path / "campo/incidencias.csv")["etapa"].tolist() == ["eleccion_criticas"]
    assert "prueba_cruzados" in set(r["conjunto"])
    _, s, _ = ejecutar(t, tmp_path / "estudio")
    assert s["exportado"].all()


@pytest.mark.parametrize("extras,esperado", [([], "todas"), (["--criterio", "criticas"], "criticas")])
def test_la_cli_pasa_el_criterio(tmp_path, monkeypatch, extras, esperado):
    args = cli(tmp_path, monkeypatch)
    vistos = {}

    def falso(tablas_, salida, **kw):
        vistos.update(kw)
        salida.mkdir()
        return None, None, {"estado_muestra": "x", "modelos_exportados": 1, "incidencias": 0}

    monkeypatch.setattr(pipeline, "leer", lambda r: {})
    monkeypatch.setattr(pipeline, "ejecutar", falso)
    assert pipeline.main([*args, "--exploratorio", *extras]) == 0
    assert vistos["criterio"] == esperado


def test_un_empate_exacto_en_criticas_no_lo_rompe_el_ruido_decimal():
    """El mismo AUC (43/60) sale como 0.7166666666666666 y 0.7166666666666667."""
    y = np.array([0] * 5 + [1] * 6)
    sa = np.array([2, 3, 4, 4, 0, 5, 2, 5, 4, 5, 1], dtype=float)
    sb = np.array([4, 0, 2, 4, 0, 5, 5, 2, 4, 3, 1], dtype=float)
    a, b = candidato(auc=.95), candidato("arbol", auc=.6)
    a["validacion_criticas"] = pipeline._metricas_criticas(y, sa, .5, .9)
    b["validacion_criticas"] = pipeline._metricas_criticas(y, sb, .5, .9)
    assert a["validacion_criticas"]["auc_roc"] != b["validacion_criticas"]["auc_roc"]
    assert pipeline.elegir([b, a], "criticas") is a


def test_las_criticas_llevan_cada_umbral_en_su_lugar_y_vacias_no_tienen_tasas():
    m = pipeline._metricas_criticas(np.array([0, 0, 1, 1]), np.array([.1, .6, .6, .95]), .5, .9)
    assert (m["frr_medio"], m["frr_alto"], m["far_medio"], m["far_alto"]) == (.5, 0, 0, .5)
    vacias = pipeline._metricas_criticas(np.array([]), np.array([]), .5, .9)
    assert vacias.pop("n_dueno") == vacias.pop("n_otros") == 0
    assert all(np.isnan(v) for v in vacias.values())


def test_sin_pedir_criterio_todo_queda_como_el_del_estudio(corrida):
    _, _, s, registro = corrida
    ganador = s.iloc[0]
    assert ganador["version"] == f"2026-12-02-{ganador['grupo'].lower()}-{COMMIT[:7]}"
    assert ganador["criterio"] == registro["criterio"] == pipeline.CRITERIO


# 27 críticas del dueño y 123 de otros con el mismo 2U = 3428 (de 2·27·123):
# roc_auc_score da 0.5161096055404998 y 0.5161096055405, a cada lado del
# redondeo a 12 decimales. Los encontró el probador el 25/11.
EMPATE_A = [
    3, 7, 8, 7, 29, 31, 19, 5, 4, 15, 15, 20, 17, 12, 6, 24, 25, 2, 5, 17, 15, 30, 20, 15, 15,
    23, 21, 5, 23, 19, 30, 25, 7, 9, 21, 15, 21, 28, 8, 28, -1, 0, 31, 31, 6, 0, 9, -1, 28,
    20, 18, 4, 11, 6, 24, 11, 1, 7, 18, 16, 10, 6, -1, 20, 20, 17, 28, 29, 5, 17, 19, 7, 5,
    13, 20, 9, 21, 19, 6, 11, 22, 26, 17, -2, 17, 4, 27, 29, 11, 31, 25, 10, 23, 11, 0, 19,
    25, 21, 11, 26, 9, 11, 0, 6, 23, 22, 8, 19, 27, 2, 8, 14, 17, 13, 12, 2, 19, 28, 5, 26, 3,
    0, 22, 4, 23, 8, 17, 28, 27, 13, 2, 6, 25, 19, 5, 29, 30, 30, 18, 29, 16, 15, 31, 18, 22,
    10, 26, 31, 0, 16]
EMPATE_B = [
    0, 12, 2, 5, 5, 16, 14, 3, 2, 10, 16, 7, 9, 11, 4, 16, 14, 17, 6, 6, 12, 5, 0, 17, 12, 1,
    14, 3, 11, 17, 3, 0, 4, 6, 9, 1, 4, 10, 4, 12, 5, 8, 16, 13, 14, 18, 17, 6, 8, 12, 15, 3,
    16, 15, 17, 1, 12, 13, 9, 8, 19, 15, 9, 10, 9, 8, 7, 0, 5, 0, 14, 7, 7, 14, 5, 9, 17, 3,
    5, 14, 13, 9, 10, 9, 6, 1, 0, 10, 5, 14, 8, 4, 4, 5, 13, 11, 13, 15, 5, 3, 4, 6, 8, 1, 15,
    4, 8, 0, 1, 10, 8, 12, 14, 4, 11, 15, 15, 14, 6, 9, 18, 12, 1, 12, 17, 13, 17, 9, 17, 4,
    16, 10, 16, 7, 5, 17, 9, 8, 9, 15, 15, 7, 12, 1, 10, 0, 10, 3, 1, 15]


def test_ningun_ruido_decimal_rompe_un_empate_exacto_en_criticas():
    y = np.array([0] * 27 + [1] * 123)
    sa, sb = np.array(EMPATE_A) + .5, np.array(EMPATE_B, dtype=float)
    a, b = candidato(auc=.95), candidato("arbol", auc=.6)
    a["validacion_criticas"] = pipeline._metricas_criticas(y, sa, .5, .9)
    b["validacion_criticas"] = pipeline._metricas_criticas(y, sb, .5, .9)
    auc_a, auc_b = a["validacion_criticas"]["auc_roc"], b["validacion_criticas"]["auc_roc"]
    assert round(auc_a, 12) != round(auc_b, 12)
    assert pipeline.elegir([a, b], "criticas") is a
    assert pipeline.elegir([b, a], "criticas") is a


def test_una_diferencia_minima_en_criticas_manda_sobre_el_criterio_del_estudio():
    a = candidato(auc=.9, criticas=.8001)
    b = candidato("arbol", auc=.95, criticas=.8)
    assert pipeline.elegir([a, b], "criticas") is a
    assert pipeline.elegir([b, a], "criticas") is a


# --- tiempos.csv: lo que cuesta cada dueño, para la escala (pedido del profesor, 01/12).


def test_tiempos_cuenta_las_filas_de_entrenamiento_y_el_peso_de_lo_que_baja_el_celular(corrida):
    salida, *_ = corrida
    t = pd.read_csv(salida / "tiempos.csv")
    assert list(t.columns) == pipeline.TIEMPOS
    assert t["codigo"].tolist() == ["P01"]
    fila = t.iloc[0]
    assert fila["candidatos"] == 21
    datos = pipeline._datos_al_corte(tablas(), CORTE)
    pid = PARTICIPANTES[0][0]
    for grupo in ("T", "LT", "LTM"):
        y = pipeline.preparar_dueno(datos, pid, grupo)[1]["entrenamiento"][1]
        assert (fila["filas_dueno"], fila["filas_otros"]) == ((y == 0).sum(), (y == 1).sum())
    assert fila["filas_dueno"] > 0 and fila["filas_otros"] > 0
    # Los impostores son los otros participantes del dataset, aunque solo P01 sea dueño (--codigos).
    assert fila["impostores"] == len(PARTICIPANTES) - 1
    pesos = sum(f.stat().st_size for f in (salida / "modelos/P01").rglob("*") if f.is_file())
    assert fila["bytes_modelo"] == pesos > 0
    assert all(fila[f"segundos_{k}"] >= 0 for k in ("preparar", "entrenar", "analisis", "prueba", "exportar"))


def test_tiempos_atribuye_cada_etapa_a_su_reloj(tmp_path, monkeypatch):
    """Un reloj falso que solo avanza dentro de cada etapa: preparar 100, entrenar 1, exportar 1000."""
    ahora = [0.0]
    monkeypatch.setattr(pipeline.time, "perf_counter", lambda: ahora[0])

    def avanza(f, segundos):
        def envuelta(*a, **kw):
            ahora[0] += segundos
            return f(*a, **kw)
        return envuelta

    monkeypatch.setattr(pipeline, "preparar_dueno", avanza(pipeline.preparar_dueno, 100))
    monkeypatch.setattr(pipeline, "entrenar_candidato", avanza(pipeline.entrenar_candidato, 1))
    monkeypatch.setattr(pipeline, "exportar_carpeta", avanza(pipeline.exportar_carpeta, 1000))
    pipeline.ejecutar(tablas(), tmp_path / "c", corte=CORTE, commit=COMMIT, codigos=["P01"],
                      algoritmos=("knn", "arbol"), grupos=("T", "LT"))
    fila = pd.read_csv(tmp_path / "c/tiempos.csv").iloc[0]
    assert (fila["segundos_preparar"], fila["segundos_entrenar"], fila["segundos_exportar"]) == (200, 4, 1000)
    assert (fila["segundos_analisis"], fila["segundos_prueba"]) == (0, 0)


def test_tiempos_mide_la_prueba_y_el_analisis_aparte(tmp_path, monkeypatch):
    """Prueba: 10 por cada puntaje; análisis: 10000 por cada permutación (2 candidatos)."""
    ahora = [0.0]
    monkeypatch.setattr(pipeline.time, "perf_counter", lambda: ahora[0])
    puntajes = pipeline._puntajes

    def puntajes_lentos(*a, **kw):
        ahora[0] += 10
        return puntajes(*a, **kw)

    from contextapp_ml import interpretabilidad
    permutacion = interpretabilidad.permutacion

    def permutacion_lenta(*a, **kw):
        ahora[0] += 10000
        return permutacion(*a, **kw)

    monkeypatch.setattr(interpretabilidad, "permutacion", permutacion_lenta)
    pipeline.ejecutar(tablas(), tmp_path / "c", corte=CORTE, commit=COMMIT, codigos=["P01"],
                      algoritmos=("knn", "arbol"), grupos=("T",), analizar=True)
    monkeypatch.setattr(pipeline, "_puntajes", puntajes_lentos)
    pipeline.ejecutar(tablas(), tmp_path / "d", corte=CORTE, commit=COMMIT, codigos=["P01"],
                      algoritmos=("knn", "arbol"), grupos=("T",))
    con_analisis = pd.read_csv(tmp_path / "c/tiempos.csv").iloc[0]
    assert con_analisis["segundos_analisis"] == 20000 and con_analisis["segundos_prueba"] == 0
    fila = pd.read_csv(tmp_path / "d/tiempos.csv").iloc[0]
    puntuados = len(pd.read_csv(tmp_path / "d/metricas.csv").query("conjunto != 'validacion'"))
    # Los de validación caen en entrenar; los de prueba, uno por candidato y escenario con impostores.
    assert fila["segundos_prueba"] == 10 * puntuados > 0 and fila["segundos_analisis"] == 0


def test_tiempos_anota_al_dueno_aunque_no_se_pueda_elegir(tmp_path, monkeypatch):
    def sin_eleccion(*a, **kw):
        raise ValueError("sin candidatos con dueño e impostores en validación")
    monkeypatch.setattr(pipeline, "elegir", sin_eleccion)
    _, s, _ = ejecutar(tablas(), tmp_path / "c")
    fila = pd.read_csv(tmp_path / "c/tiempos.csv").iloc[0]
    assert s.empty and fila["codigo"] == "P01" and fila["candidatos"] == 1 and pd.isna(fila["bytes_modelo"])


def test_tiempos_cuenta_tambien_los_candidatos_que_fallan(tmp_path, monkeypatch):
    ahora = [0.0]
    monkeypatch.setattr(pipeline.time, "perf_counter", lambda: ahora[0])

    def falla(*a, **kw):
        ahora[0] += 7
        raise ValueError("sin dos clases")

    monkeypatch.setattr(pipeline, "entrenar_candidato", falla)
    _, s, _ = ejecutar(tablas(), tmp_path / "c")
    fila = pd.read_csv(tmp_path / "c/tiempos.csv").iloc[0]
    assert s.empty and fila["candidatos"] == 0 and fila["segundos_entrenar"] == 7
    assert pd.isna(fila["bytes_modelo"])


def test_tiempos_sin_modelo_exportado_no_le_asigna_peso(tmp_path, monkeypatch):
    def rechazar(*a, **kw):
        raise ValueError("paridad fallida")
    monkeypatch.setattr(pipeline, "exportar_carpeta", rechazar)
    ejecutar(tablas(), tmp_path / "c")
    fila = pd.read_csv(tmp_path / "c/tiempos.csv").iloc[0]
    assert fila["candidatos"] == 1 and pd.isna(fila["bytes_modelo"])
