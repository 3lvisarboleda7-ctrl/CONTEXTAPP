import json
import sys
from datetime import date
from pathlib import Path

import nbformat
import pandas as pd
import pytest
from nbclient import NotebookClient
from test_pipeline import PARTICIPANTES, tablas

from contextapp_ml import cuadernos
from contextapp_ml.modelos import ALGORITMOS

ML = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def datos_cuadernos(tmp_path_factory):
    destino = tmp_path_factory.mktemp("datos_cuadernos")
    codigos = {pid: codigo for pid, codigo, _ in PARTICIPANTES}
    for nombre, tabla in tablas().items():
        tabla = tabla.assign(codigo=tabla["participante_id"].map(codigos))
        for codigo, parte in tabla.groupby("codigo"):
            carpeta = destino / codigo
            carpeta.mkdir(exist_ok=True)
            parte.to_parquet(carpeta / f"{nombre}.parquet", index=False)
    return destino


def test_siete_cuadernos_versionados_sin_salidas():
    assert {p.stem for p in (ML / "notebooks").glob("*.ipynb")} == set(ALGORITMOS)
    for p in (ML / "notebooks").glob("*.ipynb"):
        nb = nbformat.read(p, as_version=4)
        nbformat.validate(nb)
        for celda in nb.cells:
            if celda.cell_type == "code":
                assert celda.outputs == [] and celda.execution_count is None


@pytest.mark.parametrize("algoritmo", ALGORITMOS)
def test_cada_cuaderno_corre_de_cero_con_datos_sinteticos(
    algoritmo, datos_cuadernos, tmp_path, monkeypatch
):
    kernel = tmp_path / "jupyter/kernels/contextapp-prueba"
    kernel.mkdir(parents=True)
    (kernel / "kernel.json").write_text(json.dumps({
        "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        "display_name": "ContextApp prueba", "language": "python",
    }), encoding="utf8")
    monkeypatch.setenv("JUPYTER_PATH", str(tmp_path / "jupyter"))
    monkeypatch.setenv("JUPYTER_RUNTIME_DIR", str(tmp_path / "runtime"))
    monkeypatch.setenv("IPYTHONDIR", str(tmp_path / "ipython"))
    monkeypatch.setenv("CONTEXTAPP_DATOS", str(datos_cuadernos))
    monkeypatch.setenv("CONTEXTAPP_EXPLORATORIO", "1")
    nb = nbformat.read(ML / "notebooks" / f"{algoritmo}.ipynb", as_version=4)
    ejecutado = NotebookClient(nb, kernel_name="contextapp-prueba", timeout=180,
                              resources={"metadata": {"path": str(ML)}}).execute()
    codigos = {c.id: c for c in ejecutado.cells if c.cell_type == "code"}
    assert all(c.execution_count is not None for c in codigos.values())
    # El display contiene métricas; no se guarda el cuaderno ejecutado.
    assert codigos["medir"].outputs
    imagenes = [s for s in codigos["grafico"].outputs if "image/png" in s.get("data", {})]
    assert len(imagenes) == 1  # Una sola figura, sin texto del objeto que devuelve.
    assert not [s for s in codigos["grafico"].outputs if "text/plain" in s.get("data", {})
                and "image/png" not in s["data"]]


def test_cuadernos_aplican_m3_y_modo_exploratorio(datos_cuadernos, monkeypatch):
    r = cuadernos.evaluar_algoritmo("knn", datos=datos_cuadernos, exploratorio=False)
    assert set(r["estado_muestra"]) == {"validez_plan"}
    assert set(r["algoritmo"]) == {"knn"}
    assert "participante_id" not in r.columns
    monkeypatch.setenv("CONTEXTAPP_EXPLORATORIO", "1")
    r = cuadernos.evaluar_algoritmo("knn", datos=datos_cuadernos)
    assert set(r["estado_muestra"]) == {"exploratorio"}
    assert set(r["grupo"]) == {"T", "LT", "LTM"}


def test_cuadernos_rechazan_datos_ausentes_y_algoritmos_ajenos(tmp_path):
    with pytest.raises(ValueError, match="dataset"):
        cuadernos.evaluar_algoritmo("knn", datos=tmp_path)
    with pytest.raises(ValueError, match="desconocido"):
        cuadernos.evaluar_algoritmo("xgboost", datos=tmp_path)


def _corte(raiz, fecha, preliminar):
    carpeta = raiz / f"corte_{fecha}"
    (carpeta / "P01").mkdir(parents=True)
    (carpeta / "registro.json").write_text(
        json.dumps({"corte": fecha, "preliminar": preliminar}), encoding="utf8")
    return carpeta


def test_sin_carpeta_declarada_usa_el_corte_mas_reciente(tmp_path, monkeypatch):
    monkeypatch.delenv("CONTEXTAPP_DATOS", raising=False)
    monkeypatch.delenv("CONTEXTAPP_CORTE", raising=False)
    monkeypatch.setattr(cuadernos, "DATOS", tmp_path)
    leidas = []
    cortes = []
    monkeypatch.setattr(cuadernos, "_datos_al_corte", lambda t, c: cortes.append(c) or t)
    # Sin cortes ni dataset suelto: lee ml/datos y lo dice con el error de siempre.
    monkeypatch.setattr(cuadernos, "leer", lambda p: leidas.append(p) or {})
    with pytest.raises(ValueError, match="dataset"):
        cuadernos.evaluar_algoritmo("knn")
    assert leidas[-1] == tmp_path
    monkeypatch.setattr(cuadernos, "leer", lambda p: leidas.append(p) or tablas())
    # Carpetas que no son cortes (sin registro.json) no cuentan.
    (tmp_path / "corridas" / "x").mkdir(parents=True)
    _corte(tmp_path, "2026-11-25", True)
    final = _corte(tmp_path, "2026-12-06", False)
    _corte(tmp_path, "2026-12-03", False)
    cuadernos.evaluar_algoritmo("knn", exploratorio=True)
    assert leidas[-1] == final and cortes == []
    # Un corte preliminar se mide hasta su fecha, salvo que se declare otra.
    preliminar = _corte(tmp_path, "2026-12-10", True)
    cuadernos.evaluar_algoritmo("knn", exploratorio=True)
    assert leidas[-1] == preliminar and cortes == [date(2026, 12, 10)]
    cuadernos.evaluar_algoritmo("knn", exploratorio=True, corte="2026-12-08")
    assert cortes[-1] == date(2026, 12, 8)
    # La carpeta declarada manda sobre el corte por defecto, y no hereda su fecha.
    monkeypatch.setenv("CONTEXTAPP_DATOS", str(final))
    cuadernos.evaluar_algoritmo("knn", exploratorio=True)
    assert leidas[-1] == final and len(cortes) == 2
    monkeypatch.delenv("CONTEXTAPP_DATOS")
    # Un dataset suelto en ml/datos (extraccion.py) manda sobre los cortes.
    (tmp_path / "P02").mkdir()
    (tmp_path / "P02" / "usos.parquet").write_bytes(b"")
    cuadernos.evaluar_algoritmo("knn", exploratorio=True)
    assert leidas[-1] == tmp_path and len(cortes) == 2


def test_cuadernos_no_miden_retirados_ni_los_usan_como_impostores(monkeypatch):
    t = tablas()
    t["participantes"]["retirado_en"] = pd.Timestamp("2026-12-02", tz="America/Lima")
    monkeypatch.setattr(cuadernos, "leer", lambda p: t)
    r = cuadernos.evaluar_algoritmo("knn", datos="inventados", exploratorio=True)
    assert r.empty


@pytest.mark.parametrize("por_entorno", [False, True])
def test_un_corte_preliminar_mide_la_validez_hasta_el_corte(tmp_path, monkeypatch, por_entorno):
    """23 días con 68 ventanas: 70,8 % hasta el corte del 25/11 y 54,3 % de 30 días."""
    t = tablas(dias=23)
    t["cobertura"]["ventanas"] = 68
    codigos = {pid: codigo for pid, codigo, _ in PARTICIPANTES}
    for nombre, tabla in t.items():
        for pid, parte in tabla.groupby("participante_id"):
            (tmp_path / codigos[pid]).mkdir(exist_ok=True)
            parte.assign(codigo=codigos[pid]).to_parquet(
                tmp_path / codigos[pid] / f"{nombre}.parquet", index=False)
    monkeypatch.delenv("CONTEXTAPP_CORTE", raising=False)
    sin = cuadernos.evaluar_algoritmo("knn", datos=tmp_path, exploratorio=False)
    assert sin.empty
    if por_entorno:
        monkeypatch.setenv("CONTEXTAPP_CORTE", "2026-11-25")
        con = cuadernos.evaluar_algoritmo("knn", datos=tmp_path, exploratorio=False)
    else:
        con = cuadernos.evaluar_algoritmo("knn", datos=tmp_path, exploratorio=False,
                                          corte="2026-11-25")
    assert set(con["codigo"]) == {"P01", "P02", "P03"}
    # Y los datos del día del corte en adelante no entran.
    antes = cuadernos.evaluar_algoritmo("knn", datos=tmp_path, exploratorio=True,
                                        corte="2026-11-24")
    assert "prueba_cruzados" not in set(antes.get("conjunto", []))


def _fila(codigo, grupo, conjunto, auc, eer=0.2, frr=0.1):
    return {"codigo": codigo, "grupo": grupo, "algoritmo": "knn", "conjunto": conjunto,
            "auc_roc": auc, "eer": eer, "frr_medio": frr}


def _barras(ax):
    return [round(b.get_height(), 6) for b in ax.patches]


def test_graficar_separa_escenarios_y_promedia_entre_personas():
    import matplotlib.pyplot as plt

    r = pd.DataFrame([
        _fila("P01", "T", "prueba_cruzados", 0.6), _fila("P02", "T", "prueba_cruzados", 0.8),
        _fila("P01", "LTM", "prueba_cruzados", 0.9), _fila("P02", "LTM", "prueba_cruzados", 0.7),
        _fila("P01", "LT", "prueba_cruzados", 0.5), _fila("P01", "LT", "prueba_A", 0.3),
        _fila("P01", "LTM", "validacion", 0.0),  # No es prueba: no se grafica.
        {"codigo": "P03", "grupo": "T", "algoritmo": "knn", "error": "sin datos"},
    ])
    fig = cuadernos.graficar(r)
    ejes = fig.axes
    assert len(ejes) == 2 * 3  # Dos escenarios de prueba × tres métricas.
    titulos = [ax.get_title() for ax in ejes]
    assert titulos[0].startswith("prueba_A") and titulos[3].startswith("prueba_cruzados")
    assert "n = 2 personas" in titulos[3] and "n = 1 personas" in titulos[0]
    # Orden T, LT, LTM y media entre personas de cada grupo.
    assert [t.get_text() for t in ejes[3].get_xticklabels()] == ["T", "LT", "LTM"]
    assert _barras(ejes[3]) == [0.7, 0.5, 0.8]
    assert _barras(ejes[4]) == [0.2, 0.2, 0.2]
    assert _barras(ejes[5]) == [0.1, 0.1, 0.1]
    # prueba_A solo tiene LT: no mezcla el AUC de prueba_cruzados y deja T y LTM sin barra,
    # con el mismo eje que los demás escenarios.
    alturas = _barras(ejes[0])
    assert pd.isna(alturas[0]) and alturas[1] == 0.3 and pd.isna(alturas[2])
    plt.close(fig)


def test_graficar_no_dibuja_en_cero_una_metrica_sin_calcular():
    import matplotlib.pyplot as plt

    r = pd.DataFrame([_fila("P01", "T", "prueba_cruzados", None),
                      _fila("P01", "LTM", "prueba_cruzados", 0.9)])
    fig = cuadernos.graficar(r)
    alturas = [b.get_height() for b in fig.axes[0].patches]
    assert pd.isna(alturas[0]) and alturas[1] == pytest.approx(0.9)
    plt.close(fig)


@pytest.mark.parametrize("resultados", [
    pd.DataFrame(columns=["codigo", "grupo", "algoritmo", "familia", "conjunto", "error"]),
    pd.DataFrame([{"codigo": "P01", "grupo": "T", "algoritmo": "knn", "error": "x"}]),
    pd.DataFrame([_fila("P01", "T", "validacion", 0.5)]),
])
def test_graficar_sin_metricas_de_prueba_lo_dice_sin_fallar(resultados):
    import matplotlib.pyplot as plt

    fig = cuadernos.graficar(resultados)
    assert [t.get_text() for t in fig.axes[0].texts] == ["Sin métricas de prueba que graficar"]
    plt.close(fig)
