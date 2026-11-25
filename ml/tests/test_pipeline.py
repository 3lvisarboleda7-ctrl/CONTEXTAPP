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


def candidato(algoritmo="knn", grupo="LTM", auc=.8, eer=.2, far=.1, frr=.1):
    return {"algoritmo": algoritmo, "grupo": grupo,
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
    medio, alto = pipeline.umbrales(c["modelo"].puntaje(x[y == 0]))
    assert (c["medio"], c["alto"]) == (medio, alto)
    x_ent, y_ent = c["matrices"]["entrenamiento"]
    np.testing.assert_allclose(c["modelo"].escala.mean_, x_ent[y_ent == 0].mean(axis=0), atol=1e-5)
    assert x.dtype == np.float32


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
