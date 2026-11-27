"""Pruebas de unidad de los textos de reporte.py que no dependen de armar el PDF.

El PDF completo lo arma el CI en siete escenarios (reporte.yml) y revisar_pdf.py
revisa su texto; aquí van las piezas del texto que conviene fijar sin ese paso.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import reporte as rp  # noqa: E402


def test_texto_validez_informa_las_dos_cuentas():
    texto = rp.texto_validez(3, 1)
    assert "regla vigente: 3." in texto
    assert "regla original: 1." in texto


def km(v: float) -> str:
    return f"{rp.num(v)} km"


def test_rango_con_cifras_distintas():
    assert rp.rango({"P01": 6.0, "P02": 30.0}, km) == ("6,0 km (P01)", "30,0 km (P02)", None)


def test_rango_ordena_por_la_cifra_y_no_por_el_codigo():
    assert rp.rango({"P01": 30.0, "P02": 6.0}, km) == ("6,0 km (P02)", "30,0 km (P01)", None)


def test_rango_con_un_empate_al_redondear_no_arma_un_rango():
    # 6,0 y 6,04 se ven iguales en el PDF: no hay una diferencia que contar.
    assert rp.rango({"P01": 6.0, "P02": 6.04}, km) == ("6,0 km", None, "P01 y P02")


def test_rango_nombra_a_todos_los_de_cada_extremo():
    valores = {"P01": 6.0, "P02": 6.04, "P03": 30.0}
    assert rp.rango(valores, km) == ("6,0 km (P01 y P02)", "30,0 km (P03)", None)


def test_rango_de_uno_solo():
    assert rp.rango({"P05": 2.5}, km) == ("2,5 km", None, "P05")


def test_sin_movilidad_concuerda_en_numero():
    assert rp.sin_movilidad([]) == ""
    assert rp.sin_movilidad(["P02"]) == "; P02 no tiene ninguno todavía"
    assert rp.sin_movilidad(["P02", "P04"]) == "; P02 y P04 no tienen ninguno todavía"
