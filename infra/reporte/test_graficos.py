"""Las figuras de movilidad (graficos.py): que se armen con cualquier cantidad de participantes y que no se tapen.

    uv run --no-project --python 3.12 --with "numpy==2.5.4" --with "matplotlib==3.11.2" --with pytest \
        pytest -q infra/reporte/test_graficos.py

En el CI (reporte.yml) corren siempre: una prueba saltada hace fallar el paso.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("matplotlib")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import graficos as g  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import participantes as pa  # noqa: E402


def test_barras_de_validez(monkeypatch, tmp_path):
    monkeypatch.setattr(g, "_guardar", lambda fig, carpeta, nombre: fig)
    fig = g.barras_cobertura(["P01"], [0.7], [20], tmp_path)
    try:
        cobertura, dias = fig.axes
        assert list(cobertura.lines[0].get_xdata()) == [70, 70]
        assert list(dias.lines[0].get_xdata()) == [20, 20]
        assert "meta 20 días" in textos(fig)
    finally:
        plt.close(fig)


@pytest.mark.parametrize("inicio, primero", [(2, 24), (26, 26)])
def test_gantt_inicio_del_rayado(inicio, primero, monkeypatch, tmp_path):
    # Mutación: iniciar el rayado siempre el 24/11 o siempre el día 1.
    monkeypatch.setattr(g, "_guardar", lambda fig, carpeta, nombre: fig)
    ps = [{"codigo": "P01", "inicio": dt.date(2026, 11, inicio)}]
    fig = g.gantt(ps, dt.date(2026, 11, 27), [(pa.TOPE, "tope")], tmp_path)
    try:
        barra, = [b for b in fig.axes[0].patches if b.get_hatch()]
        assert barra.get_x() == mdates.date2num(dt.date(2026, 11, primero))
    finally:
        plt.close(fig)


def ficha_de_noviembre(inicio, monkeypatch, tmp_path):
    monkeypatch.setattr(g, "_guardar", lambda fig, carpeta, nombre: fig)
    dia = dt.date(2026, 11, inicio)
    return g.ficha("P01", [dia], [2], [1], dia, np.zeros(24), np.zeros(24),
                   [], ([], np.empty((0, 24))), tmp_path)


def test_ficha_siete_barras(monkeypatch, tmp_path):
    # Mutación: dibujar 30 días o extender el eje más allá del 02/12.
    fig = ficha_de_noviembre(26, monkeypatch, tmp_path)
    try:
        ax = fig.axes[0]
        assert [len(serie) for serie in ax.containers] == [7, 7]
        assert ax.get_xlim() == pytest.approx((-0.6, 6.6))
    finally:
        plt.close(fig)


def test_ficha_inicio_de_simulacros(monkeypatch, tmp_path):
    # Mutación: iniciar la franja en el centro del día en vez del borde izquierdo.
    fig = ficha_de_noviembre(2, monkeypatch, tmp_path)
    try:
        ax = fig.axes[0]
        barras = {barra for serie in ax.containers for barra in serie}
        franja, = [p for p in ax.patches if p not in barras]
        assert franja.get_x() == 21.5
    finally:
        plt.close(fig)


def test_division_temporal_hasta_el_02_12(monkeypatch, tmp_path):
    # Mutación: acortar el tramo de prueba o cambiar la última fecha.
    monkeypatch.setattr(g, "_guardar", lambda fig, carpeta, nombre: fig)
    fig = g.division_temporal(tmp_path)
    try:
        ax = fig.axes[0]
        prueba, = [b for b in ax.patches if b.get_x() == 23.5 and not b.get_hatch()]
        assert prueba.get_width() == 9
        assert ax.get_xticklabels()[-1].get_text() == "02/12"
        # Los simulacros A y B, del 24/11 al 02/12. Mutación: acortar la franja rayada.
        rayada, = [b for b in ax.patches if b.get_hatch()]
        assert (rayada.get_x(), rayada.get_width()) == (23.5, 9)
    finally:
        plt.close(fig)


def textos(fig) -> list[str]:
    return [t.get_text() for ax in fig.axes for t in ax.texts]


def no_se_tapan(fig):
    """La leyenda queda entera debajo de toda marca y rótulo del eje x."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    leyenda = fig.legends[0].get_window_extent(r)
    vistos = 0
    for ax in fig.axes:
        if not ax.axison:
            continue
        for t in [ax.xaxis.label, *ax.get_xticklabels()]:
            if t.get_visible() and t.get_text():
                assert leyenda.y1 <= t.get_window_extent(r).y0, (ax.get_title(loc="left"), t.get_text())
                vistos += 1
    assert vistos  # hubo algo que revisar


@pytest.mark.parametrize("n", [1, 2, 3, 4, 7, 11])
def test_estados_hora_sin_taparse(n):
    m = np.full((24, len(pa.ESTADOS)), 1 / len(pa.ESTADOS))
    fig = g.estados_hora_fig([f"P{i:02d}" for i in range(1, n + 1)], [m] * n)
    try:
        no_se_tapan(fig)
        # La hora va en el último panel de cada columna, aunque la última fila esté incompleta.
        con_hora = [ax for ax in fig.axes if ax.axison and ax.get_xlabel() == "Hora (Lima)"]
        assert len(con_hora) == min(3, n)
    finally:
        plt.close(fig)


@pytest.mark.parametrize("n", [1, 3, 11])
def test_aperturas_lugar_sin_taparse(n):
    m = np.full((n, len(pa.LUGAR_APERTURA)), 1 / len(pa.LUGAR_APERTURA))
    fig = g.aperturas_lugar_fig([f"P{i:02d}" for i in range(1, n + 1)], m, m)
    try:
        no_se_tapan(fig)
    finally:
        plt.close(fig)


def test_estados_hora_sin_nadie(tmp_path):
    fig = g.estados_hora_fig([], [])
    try:
        assert "Todavía nadie tiene un día con GPS suficiente" in textos(fig)
    finally:
        plt.close(fig)
    assert g.estados_hora([], [], tmp_path).stat().st_size > 0  # lo llama así el cuaderno sin datos


def test_estados_hora_panel_vacio():
    vacio = np.full((24, len(pa.ESTADOS)), np.nan)
    lleno = np.full((24, len(pa.ESTADOS)), 0.2)
    fig = g.estados_hora_fig(["P01", "P02"], [lleno, vacio])
    try:
        assert textos(fig) == ["sin días con\nGPS suficiente"]
    finally:
        plt.close(fig)


def test_aperturas_lugar_sin_aperturas():
    m = np.array([[0.5, 0.2, 0.2, 0.1], [np.nan] * 4])
    crit = np.array([[np.nan] * 4, [np.nan] * 4])
    fig = g.aperturas_lugar_fig(["P01", "P02"], m, crit)
    try:
        # P02 sin aperturas en los dos paneles; P01 solo en el de críticas.
        assert textos(fig).count("sin aperturas") == 3
    finally:
        plt.close(fig)


def test_aperturas_lugar_sin_cifras_en_tramos_chicos():
    """Un tramo de menos de 12 % no lleva cifra: no cabe y se encimaría con el de al lado."""
    m = np.array([[0.05, 0.05, 0.85, 0.05]])
    fig = g.aperturas_lugar_fig(["P01"], m, m)
    try:
        assert textos(fig) == ["85", "85"]
    finally:
        plt.close(fig)


def test_cada_figura_dice_que_muestra_y_como_leerla():
    """Pedido del profesor (01/12): los gráficos hablan solos. Una figura nueva necesita su leyenda."""
    import re
    import graficos as g

    fuente = (Path(__file__).resolve().parent / "graficos.py").read_text(encoding="utf-8")
    nombres = set(re.findall(r'carpeta, "([a-z_]+)"\)', fuente))
    assert len(nombres) >= 24
    for n in nombres:
        titulo, leer = g.leyenda(n)
        assert titulo and len(leer) > 20, n
    assert g.leyenda("ficha_P07")[0] == "Ficha de P07"
    with pytest.raises(KeyError):
        g.leyenda("una_figura_sin_leyenda")


def test_la_figura_lleva_el_titulo_dentro(tmp_path, monkeypatch):
    import graficos as g

    textos = []
    real = g._rotular

    def rotular(fig, titulo, leer):
        real(fig, titulo, leer)
        textos.extend(t.get_text() for t in fig.texts)

    monkeypatch.setattr(g, "_rotular", rotular)
    g.importancia([("T", 0.04, 1), ("L", 0.35, 1)], [{"etiqueta": "Distancia", "bloque": "L", "caida": 0.12}],
                  tmp_path)
    assert "Cuánto aporta cada variable al modelo" in textos
    assert any("desordena" in t for t in textos)
    assert (tmp_path / "modelos_importancia.png").stat().st_size > 0



def test_el_grafico_del_aporte_es_legible(tmp_path, monkeypatch):
    # F2 y F3: paneles uno sobre otro y la leyenda dentro del de abajo; cada barra, con el color de su bloque.
    import matplotlib.colors as mc
    import graficos as g

    figuras = []
    real = g._guardar
    monkeypatch.setattr(g, "_guardar", lambda fig, carpeta, nombre: (figuras.append(fig), real(fig, carpeta, nombre))[1])
    variables = [{"etiqueta": "Distancia a su historial de ubicaciones", "bloque": "L", "caida": 0.12},
                 {"etiqueta": "Movimiento: en vehículo", "bloque": "M", "caida": 0.005},
                 {"etiqueta": "Hora del día", "bloque": "T", "caida": 0.004}]
    g.importancia([("T", 0.04, 3), ("L", 0.37, 3), ("M", 0.01, 3)], variables, tmp_path)
    a1, a2 = figuras[0].axes
    assert a1.get_position().y0 > a2.get_position().y1  # uno sobre otro, sin compartir la fila
    assert a2.get_legend() is not None and not figuras[0].legends
    colores = [mc.to_hex(b.get_facecolor()) for b in a2.patches[:3]]
    assert colores == [mc.to_hex(g.S[1]), mc.to_hex(g.S[2]), mc.to_hex(g.S[0])]
    assert [t.get_text() for t in a2.get_yticklabels()] == [v["etiqueta"] for v in variables]


def test_el_titulo_va_encima_de_la_linea_de_lectura(tmp_path):
    import graficos as g

    fig, ax = plt.subplots(figsize=(g.ANCHO, 2))
    g._rotular(fig, "Título", "Una línea que explica cómo leer el gráfico, lo bastante larga para ocupar espacio.")
    fig.canvas.draw()
    leer, titulo = fig.texts
    caja_leer = leer.get_window_extent()
    caja_titulo = titulo.get_window_extent()
    assert caja_titulo.y0 >= caja_leer.y1
    plt.close(fig)


GRUPOS_DOS_LINEAS = ["T\ntiempo y app", "LT\n+ lugar", "LTM\n+ movimiento"]


def _rotulada(monkeypatch, dibujar):
    """La figura con su título y su línea de cómo leerla, dibujada y sin cerrar."""
    monkeypatch.setattr(g, "_guardar", lambda fig, carpeta, nombre: (g._rotular(fig, *g.leyenda(nombre)), fig)[1])
    fig = dibujar()
    fig.canvas.draw()
    return fig


@pytest.mark.parametrize("n", [1, 2, 7])
def test_los_rotulos_del_mapa_de_calor_no_tapan_como_leerlo(n, monkeypatch, tmp_path):
    # Probador, 02/12: con 1 o 2 algoritmos, los rótulos de dos líneas se montaban sobre la
    # línea de cómo leer la figura, que empieza en el borde superior de la figura.
    algoritmos = ["bosque", "mlp", "regresion_logistica", "arbol", "isolation_forest", "knn", "autoencoder"][:n]
    m = np.full((n, 3), 0.8)
    fig = _rotulada(monkeypatch, lambda: g.calor_modelos(algoritmos, GRUPOS_DOS_LINEAS, m, tmp_path))
    try:
        como_leer = fig.texts[0].get_window_extent()
        for rotulo in fig.axes[0].get_xticklabels():
            assert rotulo.get_window_extent().y1 <= como_leer.y0 + 0.5, rotulo.get_text()
    finally:
        plt.close(fig)


def test_la_leyenda_de_h1_queda_bajo_los_rotulos_de_dos_lineas(monkeypatch, tmp_path):
    # Mutación: dejar la leyenda fija en −0,12 la monta sobre «tiempo y app».
    serie = [("Bosque (mejor)", [0.7, 0.9, 0.9]), ("Media", [0.6, 0.8, 0.8])]
    fig = _rotulada(monkeypatch, lambda: g.h1_barras(GRUPOS_DOS_LINEAS, serie, tmp_path))
    try:
        ax = fig.axes[0]
        piso = min(r.get_window_extent().y0 for r in ax.get_xticklabels())
        assert ax.get_legend().get_window_extent().y1 <= piso
    finally:
        plt.close(fig)


def test_t_se_llama_igual_en_las_figuras_y_el_cuaderno():
    # El profesor no encontraba la app en «T»: «tiempo y uso» no debe quedar en ningún rótulo.
    import participantes as pa

    for texto in (g.LEYENDAS["modelos_calor"][1], pa.BLOQUES["T"]):
        assert "tiempo y uso" not in texto.lower() and "aplicación" in texto


@pytest.mark.parametrize("n", [0, 1, 7])
def test_barras_por_algoritmo_cortan_la_raya_en_0_y_1(n, monkeypatch, tmp_path):
    algoritmos = ["bosque", "mlp", "regresion_logistica", "arbol", "isolation_forest", "knn", "autoencoder"][:n]
    medias = np.full((n, 3), 0.95)
    desv = np.full((n, 3), 0.3)
    if n:
        medias[0] = [0.02, np.nan, 0.5]   # cerca de 0, sin dato y en el medio
        desv[0] = [0.3, 0.3, np.nan]      # sin desviación: un solo dueño
    fig = _rotulada(monkeypatch, lambda: g.barras_algoritmos(
        algoritmos, GRUPOS_DOS_LINEAS, [("FRR", medias, desv), ("FAR", medias, desv)], tmp_path,
        "modelos_errores_algoritmos"))
    try:
        assert len(fig.axes) == 2
        assert all(ax.get_ylim() == (0, 1) for ax in fig.axes)  # escala fija, comparable entre figuras
        if n:
            assert fig.axes[0].patches[0].get_width() == pytest.approx(0.8 / 3 - 0.03)
        rayas = [seg for ax in fig.axes for col in ax.collections for seg in col.get_segments()]
        assert len(rayas) == 2 * (3 * n - 2 * (n > 0))  # ni la celda sin dato ni la sin desviación
        for seg in rayas:
            assert 0 <= seg[:, 1].min() and seg[:, 1].max() <= 1 + 1e-9
        barras = [p for p in fig.axes[0].patches]
        assert len(barras) == 3 * n - (n > 0)
        leyenda = [t.get_text() for t in fig.axes[-1].get_legend().get_texts()]
        assert leyenda == ["T: tiempo y app", "LT: + lugar", "LTM: + movimiento"]
    finally:
        plt.close(fig)


@pytest.mark.parametrize("nombre", ["modelos_auc_algoritmos", "modelos_eer_algoritmos",
                                    "modelos_errores_algoritmos"])
def test_las_figuras_por_algoritmo_tienen_titulo_y_como_leerlas(nombre):
    titulo, leer = g.leyenda(nombre)
    assert titulo and leer
