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
