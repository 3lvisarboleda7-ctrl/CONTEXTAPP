"""Correlación entre las variables del modelo: cálculo, resumen entre dueños y línea de comandos."""

import json

import numpy as np
import pandas as pd
import pytest
from test_evaluar import PARTICIPANTES
from test_pipeline import COMMIT, CORTE, tablas

from contextapp_ml import correlaciones as co
from contextapp_ml import pipeline


def test_spearman_mide_rangos_y_no_rectas():
    x = np.array([[1, 1, 5, 7], [2, 4, 4, 7], [3, 9, 3, 7], [4, 16, 2, 7], [5, 1000, 1, 7]], dtype=float)
    m = co.spearman(x)
    # La segunda crece con la primera aunque no en línea recta: Spearman da 1, Pearson no.
    assert m[0, 1] == pytest.approx(1) and np.corrcoef(x[:, 0], x[:, 1])[0, 1] < 0.8
    assert m[0, 2] == pytest.approx(-1)
    assert np.isnan(m[0, 3]) and np.isnan(m[3, 3])  # una columna constante no tiene correlación
    assert m.shape == (4, 4)


def test_spearman_con_empates_usa_el_rango_medio():
    # Tres niveles con empates desiguales: el rango medio (1,5 1,5 3 4) y el mínimo (1 1 3 4) dan
    # correlaciones distintas; con dos niveles serían la misma (probador, 05/12).
    x = np.array([[0, 1], [0, 3], [1, 2], [2, 4]], dtype=float)
    medio = np.corrcoef([1.5, 1.5, 3, 4], [1, 3, 2, 4])[0, 1]
    assert medio != pytest.approx(np.corrcoef([1, 1, 3, 4], [1, 3, 2, 4])[0, 1])
    assert co.spearman(x)[0, 1] == pytest.approx(medio)


def test_spearman_con_una_sola_columna_es_una_matriz():
    m = co.spearman(np.array([[1.0], [2.0], [3.0]]))
    assert m.shape == (1, 1) and m[0, 0] == pytest.approx(1)


def test_spearman_con_muy_pocas_filas_no_inventa():
    assert np.isnan(co.spearman(np.array([[1.0, 2.0], [2.0, 3.0]]))).all()
    assert not np.isnan(co.spearman(np.array([[1.0, 2.0], [2.0, 3.0], [3.0, 5.0]]))[0, 1])


def test_agregar_resume_cada_par_entre_duenos():
    nombres = ["a", "b", "c"]
    m1 = np.array([[1, 0.8, 0.1], [0.8, 1, np.nan], [0.1, np.nan, 1]])
    m2 = np.array([[1, 0.4, -0.3], [0.4, 1, np.nan], [-0.3, np.nan, 1]])
    t = co.agregar([m1, m2], nombres)
    assert list(t.columns) == co.COLUMNAS
    # (b, c) es NaN en los dos dueños: no sale.
    assert list(zip(t["variable_a"], t["variable_b"])) == [("a", "b"), ("a", "c")]
    ab = t.iloc[0]
    assert (ab["rho_media"], ab["rho_min"], ab["rho_max"], ab["duenos"]) == (
        pytest.approx(0.6), pytest.approx(0.4), pytest.approx(0.8), 2)
    assert ab["rho_desviacion"] == pytest.approx(np.std([0.8, 0.4], ddof=1))


def test_agregar_un_dueno_sin_correlacion_no_baja_la_media():
    m1 = np.array([[1, 0.8], [0.8, 1]])
    m2 = np.array([[1, np.nan], [np.nan, 1]])
    fila = co.agregar([m1, m2], ["a", "b"]).iloc[0]
    assert (fila["rho_media"], fila["duenos"]) == (pytest.approx(0.8), 1)
    assert np.isnan(fila["rho_desviacion"])  # con un solo dueño no hay dispersión


def test_agregar_sin_duenos():
    t = co.agregar([], ["a", "b"])
    assert t.empty and list(t.columns) == co.COLUMNAS


def _corrida(carpeta, codigos=("P01", "P02"), corte=CORTE):
    carpeta.mkdir(parents=True)
    (carpeta / "corrida.json").write_text(json.dumps({"corte": str(corte)}), encoding="utf-8")
    pd.DataFrame({"codigo": list(codigos)}).to_csv(carpeta / "seleccion.csv", index=False)
    return carpeta


def test_correlaciones_de_la_corrida_son_las_de_cada_dueno_promediadas(tmp_path):
    t = co.correlaciones(tablas(), _corrida(tmp_path / "c"))
    datos = pipeline._datos_al_corte(tablas(), CORTE)
    ids = {codigo: pid for pid, codigo, _ in PARTICIPANTES}
    esperadas = []
    for codigo in ("P01", "P02"):
        x, _ = pipeline.preparar_dueno(datos, ids[codigo], "LTM")[1]["entrenamiento"]
        esperadas.append(pd.DataFrame(x, columns=co.NOMBRES).corr(method="spearman"))
    fila = t[(t["variable_a"] == "hora_sin") & (t["variable_b"] == "hora_cos")].iloc[0]
    rhos = [e.loc["hora_sin", "hora_cos"] for e in esperadas]
    assert fila["rho_media"] == pytest.approx(np.mean(rhos)) and fila["duenos"] == 2
    # Todo par sale una sola vez, en el orden de las variables, y dentro de [-1, 1].
    orden = {n: i for i, n in enumerate(co.NOMBRES)}
    assert (t["variable_a"].map(orden) < t["variable_b"].map(orden)).all()
    assert not t.duplicated(["variable_a", "variable_b"]).any()
    assert t[["rho_media", "rho_min", "rho_max"]].abs().le(1 + 1e-12).all().all()
    assert len(t) <= len(co.NOMBRES) * (len(co.NOMBRES) - 1) // 2


def test_correlaciones_solo_de_los_duenos_con_modelo(tmp_path):
    uno = co.correlaciones(tablas(), _corrida(tmp_path / "uno", ("P01",)))
    assert set(uno["duenos"]) == {1}


def test_un_codigo_fuera_del_corte(tmp_path):
    with pytest.raises(ValueError, match="P99"):
        co.correlaciones(tablas(), _corrida(tmp_path / "c", ("P01", "P99")))


def test_solo_salen_agregados_por_par(tmp_path):
    t = co.correlaciones(tablas(), _corrida(tmp_path / "c"))
    assert set(t["variable_a"]) | set(t["variable_b"]) <= set(co.NOMBRES)
    texto = t.to_csv(index=False)
    assert "P01" not in texto and "11111111" not in texto


# --- Línea de comandos ---


def preparar_cli(tmp_path, monkeypatch, limpio=True, huella=None, codigos=("P01", "P02")):
    destino = _corrida(tmp_path / "corrida", codigos)
    datos = tmp_path / "datos"
    (datos / "P01").mkdir(parents=True)
    (datos / "P01/usos.parquet").write_bytes(b"corte")
    (destino / "procedencia.json").write_text(json.dumps(
        {"datos_sha256": huella or co.huellas(datos)}), encoding="utf-8")
    monkeypatch.setattr(co, "trazabilidad", lambda: {"commit": COMMIT, "arbol_limpio": limpio})
    monkeypatch.setattr(co, "leer", lambda ruta: tablas())
    return ["--datos", str(datos), "--corrida", str(destino)], destino


def test_cli_escribe_dentro_de_la_corrida_y_no_pisa(tmp_path, monkeypatch):
    args, destino = preparar_cli(tmp_path, monkeypatch)
    assert co.main(args) == 0
    t = pd.read_csv(destino / co.CARPETA / "por_par.csv")
    assert list(t.columns) == co.COLUMNAS and len(t) > 0
    assert json.loads((destino / co.CARPETA / "procedencia.json").read_text(encoding="utf-8"))["corrida"] == "corrida"
    with pytest.raises(SystemExit, match="2"):
        co.main(args)


@pytest.mark.parametrize("caso", ["sucio", "otros_datos"])
def test_cli_no_escribe_sin_codigo_commiteado_ni_con_otros_datos(tmp_path, monkeypatch, caso):
    args, destino = preparar_cli(tmp_path, monkeypatch, limpio=caso != "sucio",
                                 huella={"P01/usos.parquet": "0"} if caso == "otros_datos" else None)
    with pytest.raises(SystemExit, match="2"):
        co.main(args)
    assert not (destino / co.CARPETA).exists()


def test_cli_no_escribe_si_los_datos_cambian_mientras_se_leen(tmp_path, monkeypatch):
    args, destino = preparar_cli(tmp_path, monkeypatch)

    def leer_y_cambiar(ruta):
        (ruta / "P01/usos.parquet").write_bytes(b"despues")
        return tablas()

    monkeypatch.setattr(co, "leer", leer_y_cambiar)
    with pytest.raises(SystemExit, match="2"):
        co.main(args)
    assert not (destino / co.CARPETA).exists()


def test_cli_sin_duenos_no_deja_una_salida_a_medias(tmp_path, monkeypatch):
    args, destino = preparar_cli(tmp_path, monkeypatch, codigos=())
    with pytest.raises(SystemExit, match="2"):
        co.main(args)
    assert not (destino / co.CARPETA).exists()


def test_cli_no_escribe_un_nombre_que_no_es_variable(tmp_path, monkeypatch):
    args, destino = preparar_cli(tmp_path, monkeypatch)
    real = co.correlaciones
    monkeypatch.setattr(co, "correlaciones",
                        lambda t, c: real(t, c).assign(variable_a="11111111-aaaa"))
    with pytest.raises(SystemExit, match="2"):
        co.main(args)
    assert not (destino / co.CARPETA).exists()


def test_cli_rechaza_una_corrida_dentro_del_repositorio_fuera_de_datos(tmp_path, monkeypatch):
    args, _ = preparar_cli(tmp_path, monkeypatch)
    args[3] = str(co.DATOS.parent.parent / "reportes" / "corrida")
    with pytest.raises(SystemExit, match="2"):
        co.main(args)
